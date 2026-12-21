#!/usr/bin/env node
/**
 * qa_tracker.mjs — end-to-end Playwright QA for a tracker built with
 * youtube-workout-tracker-builder. Expectations (days, sections, exercises, heat
 * labels, playlist links) are read from config.json, so nothing is hardcoded to
 * a particular playlist pair or session naming scheme.
 *
 * Usage:
 *   node qa_tracker.mjs --html workout-tracker.html --config config.json \
 *        --out evidence [--storage-key KEY] [--playwright /path/to/playwright-core] \
 *        [--no-screenshots] [--demo-seed]
 *
 * Writes evidence/qa-results.json + PNG screenshots. Exit code 1 on any failure.
 */
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { execSync } from 'node:child_process';

const require = createRequire(import.meta.url);

/* ------------------------------------------------------------------ */
/* CLI                                                                 */
/* ------------------------------------------------------------------ */

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) continue;
    const key = a.slice(2);
    const next = argv[i + 1];
    if (next === undefined || next.startsWith('--')) out[key] = true;
    else { out[key] = next; i++; }
  }
  return out;
}

const args = parseArgs(process.argv.slice(2));
if (args.help) {
  console.log('Usage: node qa_tracker.mjs --html <tracker.html> --config <config.json> --out <evidence-dir> [--storage-key KEY] [--playwright <module-path>] [--no-screenshots]');
  process.exit(0);
}
const HTML_PATH = path.resolve(String(args.html || ''));
const CONFIG_PATH = path.resolve(String(args.config || ''));
const OUT_DIR = path.resolve(String(args.out || 'evidence'));
const SKIP_SHOTS = args['no-screenshots'] === true;
if (!args.html || !args.config) {
  console.error('Missing --html or --config. Run with --help for usage.');
  process.exit(2);
}
if (!fs.existsSync(HTML_PATH)) { console.error('HTML not found: ' + HTML_PATH); process.exit(2); }
if (!fs.existsSync(CONFIG_PATH)) { console.error('Config not found: ' + CONFIG_PATH); process.exit(2); }
fs.mkdirSync(OUT_DIR, { recursive: true });
fs.mkdirSync(path.join(OUT_DIR, 'downloads'), { recursive: true });
fs.mkdirSync(path.join(OUT_DIR, 'tmp'), { recursive: true });

const FILE_URL = pathToFileURL(HTML_PATH).href;
const cfg = JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf8'));
const APP = cfg.app;
const STORAGE_KEY = args['storage-key'] ? String(args['storage-key']) : APP.storageKey;

function shortTab(d) {
  if (d.tabShort) return d.tabShort;
  const m = /^(.*?)\s+(?:day|session)$/i.exec(d.tabLabel || '');
  return m ? m[1] : String(d.tabLabel || d.id).split(/\s+/)[0];
}

const DAYS = cfg.days.map((d) => ({
  id: d.id,
  tabLabel: d.tabLabel,
  tabShort: shortTab(d),
  title: d.title,
  heroWord: d.heroWord,
  heroSuffix: d.heroSuffix || '',
  playlistId: d.playlistId || String(d.playlistUrl || '').split('list=')[1]?.split('&')[0] || '',
  sections: d.sections.map((s, si) => ({
    id: s.id,
    title: s.title,
    metaLabel: s.metaLabel || (si === 0 ? 'Warm-up' : (s.id === 'main' ? 'Workout' : s.title)),
    exercises: s.exercises.map((e) => ({
      id: e.id, name: e.name, tag: e.tag, tip: !!e.tip, channel: e.channel,
      duration: e.duration, sourceTitle: e.sourceTitle || e.name,
      heat: e.heat || {}, heatLabels: e.heatLabels || {},
    })),
  })),
}));
const TOTAL_EX = DAYS.reduce((n, d) => n + d.sections.reduce((m, s) => m + s.exercises.length, 0), 0);
const ALL_EX = [];
for (const d of DAYS) for (const s of d.sections) for (const e of s.exercises) ALL_EX.push({ ...e, day: d, section: s });

function watchUrl(day, ex) {
  return 'https://www.youtube.com/watch?v=' + encodeURIComponent(ex.id) + (day.playlistId ? '&list=' + encodeURIComponent(day.playlistId) : '');
}

/* ------------------------------------------------------------------ */
/* Playwright loading + launch                                         */
/* ------------------------------------------------------------------ */

function loadPlaywright() {
  const cands = [args.playwright, process.env.PLAYWRIGHT_MODULE, 'playwright-core', 'playwright'].filter(Boolean);
  for (const c of cands) {
    try { return { pw: require(String(c)), from: String(c) }; } catch (e) { /* next */ }
  }
  try {
    const groot = execSync('npm root -g', { encoding: 'utf8' }).trim();
    for (const name of ['playwright-core', 'playwright']) {
      try { return { pw: require(path.join(groot, name)), from: path.join(groot, name) }; } catch (e) { /* next */ }
    }
  } catch (e) { /* ignore */ }
  throw new Error('playwright-core not found. Pass --playwright <path>, set PLAYWRIGHT_MODULE, or install playwright-core.');
}

const { pw, from: pwFrom } = loadPlaywright();
let browser = null;
async function launchBrowser() {
  try { return await pw.chromium.launch({ headless: true }); }
  catch (e) {
    try { return await pw.chromium.launch({ headless: true, channel: 'chrome' }); }
    catch (e2) { throw new Error('Could not launch Chromium: ' + String(e).slice(0, 200) + ' / ' + String(e2).slice(0, 200)); }
  }
}

/* ------------------------------------------------------------------ */
/* Result tracking                                                     */
/* ------------------------------------------------------------------ */

const results = [];
const metrics = {};
let currentGroup = '';
function group(name) { currentGroup = name; }
function record(id, name, ok, detail) {
  const status = ok ? 'pass' : 'fail';
  results.push({ id, group: currentGroup, name, status, detail: detail === undefined ? '' : String(detail) });
  const d = detail === undefined ? '' : String(detail);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${id.padEnd(7)} ${name}${d ? '  — ' + d.slice(0, 170) : ''}`);
  return ok;
}
function fail(id, name, detail) { return record(id, name, false, detail); }
function pass(id, name, detail) { return record(id, name, true, detail); }

const consoleErrors = [];
const pageErrors = [];
const requestFailures = [];
const externalRequests = new Set();

function attachDiagnostics(page, label) {
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push({ label, text: msg.text() });
  });
  page.on('pageerror', (err) => pageErrors.push({ label, text: String(err && err.message ? err.message : err) }));
  page.on('requestfailed', (req) => {
    const u = req.url();
    requestFailures.push({ label, url: u.slice(0, 160), error: (req.failure() && req.failure().errorText) || 'failed' });
  });
  page.on('request', (req) => {
    const u = req.url();
    if (u.startsWith('data:') || u.startsWith('blob:') || u.startsWith('file:') || u.startsWith(FILE_URL)) return;
    if (u.startsWith('https://fonts.googleapis.com') || u.startsWith('https://fonts.gstatic.com')) return;
    externalRequests.add(u.slice(0, 160));
  });
}

async function waitFonts(page) {
  try {
    await page.evaluate(() => Promise.race([
      document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve(),
      new Promise((res) => setTimeout(res, 3500)),
    ]));
  } catch (e) { /* ignore */ }
  await page.waitForTimeout(80);
}

async function freshContext(opts = {}) {
  const ctx = await browser.newContext({ acceptDownloads: true, viewport: opts.viewport || { width: 1440, height: 900 }, reducedMotion: opts.reducedMotion, deviceScaleFactor: 1 });
  if (opts.seed) {
    const payload = JSON.stringify(opts.seed);
    await ctx.addInitScript(`(() => { try { localStorage.setItem(${JSON.stringify(STORAGE_KEY)}, ${JSON.stringify(payload)}); } catch (e) {} })();`);
  }
  return ctx;
}

async function openPage(ctx, label) {
  const page = await ctx.newPage();
  attachDiagnostics(page, label);
  await page.goto(FILE_URL, { waitUntil: 'load' });
  await waitFonts(page);
  return page;
}

async function shot(page, name, opts = {}) {
  if (SKIP_SHOTS) return;
  const file = path.join(OUT_DIR, name + '.png');
  await page.waitForTimeout(opts.wait === undefined ? 160 : opts.wait);
  await page.screenshot({ path: file, fullPage: !!opts.fullPage });
}

async function readState(page) {
  return page.evaluate((k) => { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } }, STORAGE_KEY);
}

async function dialogOpen(page, sel) {
  return page.evaluate((s) => { const d = document.querySelector(s); return !!(d && d.open); }, sel);
}

async function toastText(page) {
  return (await page.locator('#toast').innerText()).replace(/\s+/g, ' ').trim();
}

async function tableRows(page) {
  return page.evaluate(() => Array.from(document.querySelectorAll('#dayPanel .ex-row')).map((r) => ({
    id: r.dataset.ex,
    cls: r.className,
    title: (r.querySelector('h3') || {}).textContent || '',
    thumbSrc: (r.querySelector('.ex-thumb img') || {}).src || '',
    lastTime: (r.querySelector('[data-last-time]') || {}).textContent || '',
    weight: (r.querySelector('input[data-field="weight"]') || {}).value || '',
    reps: (r.querySelector('input[data-field="reps"]') || {}).value || '',
    done: (r.querySelector('[data-check]') || {}).getAttribute ? r.querySelector('[data-check]').getAttribute('aria-pressed') : '',
    section: (r.closest('[data-section]') || { dataset: {} }).dataset.section || '',
  })));
}

/* ------------------------------------------------------------------ */
/* Seeded demo state for screenshots                                   */
/* ------------------------------------------------------------------ */

function buildDemoState() {
  const logs = {};
  const history = [];
  const d0 = DAYS[0];
  const d1 = DAYS[1] || DAYS[0];
  const d0s = d0.sections;
  const d1s = d1.sections;
  const main0 = d0.sections[Math.min(1, d0.sections.length - 1)].exercises;
  const warm0 = d0s[0].exercises;
  const main1 = d1.sections[Math.min(1, d1.sections.length - 1)].exercises;
  const warm1 = d1s[0].exercises;
  if (main0[0]) logs[main0[0].id] = { weightKg: 40, reps: 10, done: false };
  if (main0[1]) logs[main0[1].id] = { weightKg: 25, reps: 12, done: true };
  if (warm0[0]) logs[warm0[0].id] = { weightKg: 4, reps: 15, done: false };
  const now = Date.now();
  const mk = (id, day, daysAgo, items) => ({ id, day: day.id, date: new Date(now - daysAgo * 86400000).toISOString(), items });
  if (main0[0]) {
    history.push(mk('s-demo-1', d0, 3, [
      { id: main0[0].id, weightKg: 35, reps: 10 },
      ...(main0[1] ? [{ id: main0[1].id, weightKg: 22.5, reps: 12 }] : []),
      ...(warm0[0] ? [{ id: warm0[0].id, weightKg: 4, reps: 15 }] : []),
    ].filter((x) => x && x.id)));
  }
  if (main1[0] && d1.id !== d0.id) {
    history.push(mk('s-demo-2', d1, 6, [
      { id: main1[0].id, weightKg: 20, reps: 10 },
      ...(main1[1] ? [{ id: main1[1].id, weightKg: 30, reps: 10 }] : []),
      ...(warm1[0] ? [{ id: warm1[0].id, weightKg: 0, reps: 20 }].filter((x) => x.id) : []),
    ].filter((x) => x && x.id)));
  }
  // keep only valid items
  for (const h of history) h.items = h.items.filter((it) => it.id && it.weightKg >= 0);
  return { version: 1, activeDay: d0.id, unit: 'kg', logs, history };
}

/* ------------------------------------------------------------------ */
/* Groups                                                              */
/* ------------------------------------------------------------------ */

async function groupStructure() {
  group('structure');
  const ctx = await freshContext({ viewport: { width: 1440, height: 900 } });
  const page = await openPage(ctx, 'structure');

  // A1 initial state
  const initState = await page.evaluate((k) => ({
    day: document.body.dataset.day,
    title: document.title,
    selected: Array.from(document.querySelectorAll('[data-day-tab]')).filter((t) => t.getAttribute('aria-selected') === 'true').map((t) => t.dataset.dayTab),
    tabs: Array.from(document.querySelectorAll('[data-day-tab]')).map((t) => t.dataset.dayTab),
    panelLabelledBy: document.getElementById('dayPanel').getAttribute('aria-labelledby'),
    storage: localStorage.getItem(k),
  }), STORAGE_KEY);
  record('A1', 'Initial day matches config defaultDay and tab is selected',
    initState.day === APP.defaultDay && initState.selected.length === 1 && initState.selected[0] === APP.defaultDay && initState.tabs.length === DAYS.length,
    `day=${initState.day} tabs=${initState.tabs.join(',')} selected=${initState.selected.join(',')}`);
  record('A1b', 'Fresh context starts with empty localStorage (no seeded data)',
    initState.storage === null, `storage=${initState.storage === null ? 'null' : 'present'}`);

  // A2 counts/order per day
  let orderOk = true; const orderDetails = [];
  for (const day of DAYS) {
    await page.locator(`[data-day-tab="${day.id}"]`).click();
    await page.waitForTimeout(40);
    const dom = await page.evaluate(() => ({
      day: document.body.dataset.day,
      rows: Array.from(document.querySelectorAll('#dayPanel .ex-row')).map((r) => ({
        id: r.dataset.ex, title: (r.querySelector('h3') || {}).textContent,
        section: (r.closest('[data-section]') || { dataset: {} }).dataset.section,
      })),
      sections: Array.from(document.querySelectorAll('#dayPanel [data-section]')).map((s) => ({
        id: s.dataset.section,
        title: (s.querySelector('.section-title-row h2') || {}).textContent,
        rows: s.querySelectorAll('.ex-row').length,
      })),
    }));
    const expectedRows = [];
    day.sections.forEach((s) => s.exercises.forEach((e) => expectedRows.push({ id: e.id, title: e.name, section: s.id })));
    const idsOk = JSON.stringify(dom.rows.map((r) => r.id)) === JSON.stringify(expectedRows.map((r) => r.id));
    const titlesOk = JSON.stringify(dom.rows.map((r) => r.title)) === JSON.stringify(expectedRows.map((r) => r.title));
    const sectionsOk = dom.sections.length === day.sections.length && day.sections.every((s, i) => dom.sections[i] && dom.sections[i].id === s.id && dom.sections[i].title === s.title && dom.sections[i].rows === s.exercises.length);
    const dayOk = dom.day === day.id && idsOk && titlesOk && sectionsOk;
    if (!dayOk) orderOk = false;
    orderDetails.push(`${day.id}: rows=${dom.rows.length}/${expectedRows.length} ids=${idsOk} titles=${titlesOk} sections=${dom.sections.map((s) => s.id + '=' + s.rows).join('+')}`);
  }
  record('A2', 'Row counts, section split, exercise names and playlist order match config for every day', orderOk, orderDetails.join(' | '));

  // A3 embedded screenshots (all days)
  let shotsOk = true; const shotIssues = []; let shotCount = 0;
  const seenDataUris = new Set();
  for (const day of DAYS) {
    await page.locator(`[data-day-tab="${day.id}"]`).click();
    await page.waitForTimeout(40);
    const imgs = await page.evaluate(async () => {
      const list = Array.from(document.querySelectorAll('#dayPanel .ex-thumb img'));
      return Promise.all(list.map(async (img) => {
        if (!img.complete || !img.naturalWidth) {
          try { await Promise.race([img.decode(), new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), 2500))]); } catch (e) { /* handled below */ }
        }
        const r = img.getBoundingClientRect();
        return { src: img.getAttribute('src') || '', complete: img.complete, nw: img.naturalWidth, nh: img.naturalHeight, w: r.width, h: r.height, alt: img.alt };
      }));
    });
    for (const im of imgs) {
      shotCount++;
      if (!im.src.startsWith('data:image/jpeg;base64,')) shotIssues.push(`${day.id}: non-embedded src`);
      if (im.nw !== 480 || im.nh !== 270) shotIssues.push(`${day.id}: natural ${im.nw}x${im.nh}`);
      if (Math.abs(im.w / Math.max(1, im.h) - 16 / 9) > 0.03) shotIssues.push(`${day.id}: rendered ratio ${im.w.toFixed(1)}x${im.h.toFixed(1)}`);
      seenDataUris.add(im.src);
    }
  }
  if (shotCount !== TOTAL_EX) shotIssues.push(`img count ${shotCount} != ${TOTAL_EX}`);
  if (seenDataUris.size !== TOTAL_EX) shotIssues.push(`unique data URIs ${seenDataUris.size} != ${TOTAL_EX}`);
  const remoteMedia = await page.evaluate(() => ({
    httpImgs: document.querySelectorAll('img[src^="http"]').length,
    iframes: document.querySelectorAll('iframe').length,
    scripts: Array.from(document.querySelectorAll('script[src]')).map((s) => s.src),
    styles: Array.from(document.querySelectorAll('link[rel="stylesheet"]')).map((l) => l.href),
    bgRemote: Array.from(document.querySelectorAll('#dayPanel *')).filter((el) => /url\(["']?https?:/.test(getComputedStyle(el).backgroundImage)).length,
  }));
  if (remoteMedia.httpImgs || remoteMedia.iframes || remoteMedia.scripts.length || remoteMedia.bgRemote) shotIssues.push('remote media/iframes/scripts found: ' + JSON.stringify(remoteMedia));
  shotsOk = shotIssues.length === 0;
  record('A3', `All ${TOTAL_EX} screenshots are embedded 480×270 JPEGs (no remote images, no iframes)`, shotsOk, shotsOk ? `${shotCount} imgs, ${seenDataUris.size} unique` : shotIssues.slice(0, 5).join('; '));
  metrics.embeddedStylesheets = remoteMedia.styles;

  // A4 thumbnails are unobstructed at rest
  await page.locator(`[data-day-tab="${DAYS[0].id}"]`).click();
  await page.waitForTimeout(40);
  await page.mouse.move(5, 5);
  const cleanThumbs = await page.evaluate(() => {
    const issues = [];
    document.querySelectorAll('#dayPanel .ex-thumb').forEach((t) => {
      const img = t.querySelector('img');
      const before = getComputedStyle(t, '::before');
      const after = getComputedStyle(t, '::after');
      const imgCs = img ? getComputedStyle(img) : null;
      if (t.children.length !== 1 || !img) issues.push('thumb has extra children');
      if (before.content !== 'none' && before.content !== 'normal') issues.push('thumb ::before present');
      if (after.content !== 'none' && after.content !== 'normal') issues.push('thumb ::after present');
      if (!imgCs || imgCs.opacity !== '1' || imgCs.filter !== 'none' || imgCs.objectFit !== 'cover') issues.push('img style overlay/filter');
      // no sibling/positioned overlay inside the button
      if (t.querySelectorAll('svg, span, i, b, em, div').length) issues.push('overlay element inside thumb');
    });
    return issues;
  });
  record('A4', 'Thumbnails are 100% unobstructed (single <img>, no overlay/pseudo-element/badge)', cleanThumbs.length === 0, cleanThumbs.slice(0, 4).join('; ') || `${TOTAL_EX} thumbs checked`);
  await page.locator('#dayPanel .ex-thumb').first().hover();
  await page.waitForTimeout(260);
  await shot(page, 'detail-thumb-hover', { wait: 0 });
  await page.mouse.move(5, 5);

  // A5 play button outside thumb
  const geo = await page.evaluate(() => Array.from(document.querySelectorAll('#dayPanel .ex-row')).map((r) => {
    const t = r.querySelector('.ex-thumb').getBoundingClientRect();
    const p = r.querySelector('.play-btn').getBoundingClientRect();
    const overlap = !(t.right <= p.left + 0.01 || p.right <= t.left + 0.01 || t.bottom <= p.top + 0.01 || p.bottom <= t.top + 0.01);
    return { id: r.dataset.ex, overlap, gap: Math.round((p.left - t.right) * 10) / 10 };
  }));
  const overlapRows = geo.filter((g) => g.overlap);
  const minGap = Math.min(...geo.map((g) => g.gap));
  record('A5', 'Play button sits outside the screenshot and never overlaps it', overlapRows.length === 0 && minGap > 0, `min gap ${minGap}px, overlaps ${overlapRows.length}`);

  // A6 unnamed controls (both days)
  const unnamedAll = [];
  for (const day of DAYS) {
    await page.locator(`[data-day-tab="${day.id}"]`).click();
    await page.waitForTimeout(40);
    const unnamed = await page.evaluate(() => {
      const out = [];
      const sel = 'button, a[href], input:not([type="hidden"]), select, textarea';
      document.querySelectorAll(sel).forEach((el) => {
        if (el.closest('[aria-hidden="true"]') || el.getAttribute('aria-hidden') === 'true') return;
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) return;
        const labelledby = el.getAttribute('aria-labelledby');
        let name = (el.getAttribute('aria-label') || '').trim();
        if (!name && labelledby) name = labelledby.split(/\s+/).map((id) => (document.getElementById(id) || {}).textContent || '').join(' ').trim();
        if (!name && el.tagName === 'INPUT') {
          const lab = el.closest('label');
          if (lab) name = (lab.textContent || '').replace(/\s+/g, ' ').trim();
          if (!name) name = (el.getAttribute('placeholder') || el.getAttribute('title') || '').trim();
        }
        if (!name) name = (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
        if (!name) name = (el.getAttribute('title') || '').trim();
        if (!name) out.push({ tag: el.tagName, cls: String(el.className).slice(0, 50), html: el.outerHTML.slice(0, 100) });
      });
      return out;
    });
    unnamed.forEach((u) => unnamedAll.push(`${day.id}: ${u.tag}.${u.cls}`));
  }
  record('A6', 'No unnamed interactive controls (a11y tree, both days)', unnamedAll.length === 0, unnamedAll.slice(0, 4).join('; ') || '0 unnamed');

  // A7 duplicate ids (both days)
  const dupAll = [];
  for (const day of DAYS) {
    await page.locator(`[data-day-tab="${day.id}"]`).click();
    await page.waitForTimeout(40);
    const dups = await page.evaluate(() => {
      const seen = new Map();
      document.querySelectorAll('[id]').forEach((el) => seen.set(el.id, (seen.get(el.id) || 0) + 1));
      return Array.from(seen.entries()).filter(([, n]) => n > 1).map(([id, n]) => id + '×' + n);
    });
    dups.forEach((d) => dupAll.push(`${day.id}: ${d}`));
  }
  record('A7', 'No duplicate DOM ids on any day', dupAll.length === 0, dupAll.slice(0, 5).join(', ') || '0 duplicates');

  // A8 skip link is first tab stop
  const page2 = await openPage(await freshContext({ viewport: { width: 1440, height: 900 } }), 'skip');
  await page2.keyboard.press('Tab');
  const firstFocus = await page2.evaluate(() => ({ cls: (document.activeElement || {}).className || '', text: (document.activeElement || {}).textContent || '' }));
  record('A8', 'First Tab stop is the skip link', /skip-link/.test(firstFocus.cls), `active=${firstFocus.cls} "${firstFocus.text.trim()}"`);

  // A9 day tabs keyboard navigation
  const tabOrder = DAYS.map((d) => d.id);
  const activeTab = page2.locator(`[data-day-tab="${DAYS[0].id}"]`);
  await activeTab.focus();
  const kbd = [];
  for (let i = 0; i < Math.min(3, DAYS.length); i++) {
    await page2.keyboard.press('ArrowRight');
    await page2.waitForTimeout(40);
    kbd.push(await page2.evaluate(() => ({ day: document.body.dataset.day, focused: (document.activeElement || { dataset: {} }).dataset.dayTab || '', selected: Array.from(document.querySelectorAll('[data-day-tab]')).filter((t) => t.getAttribute('aria-selected') === 'true').map((t) => t.dataset.dayTab).join(',') })));
  }
  await page2.keyboard.press('Home');
  await page2.waitForTimeout(40);
  const afterHome = await page2.evaluate(() => document.body.dataset.day);
  const expectedSeq = [];
  for (let i = 1; i <= Math.min(3, DAYS.length); i++) expectedSeq.push(tabOrder[i % tabOrder.length]);
  const kbdOk = kbd.every((k, i) => k.day === expectedSeq[i] && k.focused === expectedSeq[i] && k.selected === expectedSeq[i]) && afterHome === tabOrder[0];
  record('A9', 'Day tabs support ArrowRight (wrapping) and Home keys with roving focus', kbdOk, `seq=${kbd.map((k) => k.day).join('→')} home=${afterHome}`);

  // A10 reduced motion context
  const ctxR = await freshContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
  const pageR = await openPage(ctxR, 'reduced-motion');
  await pageR.locator(`[data-day-tab="${DAYS[DAYS.length - 1].id}"]`).click();
  await pageR.waitForTimeout(120);
  const rm = await pageR.evaluate(() => ({ day: document.body.dataset.day, rows: document.querySelectorAll('#dayPanel .ex-row').length, anim: getComputedStyle(document.querySelector('#dayPanel > *')).animationDuration }));
  record('A10', 'Reduced-motion context: page works, day switch immediate, animations suppressed', rm.day === DAYS[DAYS.length - 1].id && rm.rows > 0 && parseFloat(rm.anim) < 0.01, `day=${rm.day} rows=${rm.rows} anim=${rm.anim}`);
  await ctxR.close();

  await page2.context().close();
  await ctx.close();
}

async function groupPreview() {
  group('preview');
  const ctx = await freshContext({ viewport: { width: 1440, height: 900 } });
  const page = await openPage(ctx, 'preview');
  const day = DAYS[0];
  const featured = day.sections[Math.min(1, day.sections.length - 1)];
  const ex = featured.exercises[0];
  const row = page.locator(`[data-ex="${ex.id}"]`);

  // B1 open via thumbnail click
  await row.locator('.ex-thumb').click();
  await page.waitForTimeout(80);
  const v1 = await page.evaluate(() => {
    const d = document.getElementById('videoDialog');
    const img = document.getElementById('videoShot');
    const link = document.getElementById('videoYoutubeLink');
    return {
      open: d.open, imgOk: img.complete && img.naturalWidth === 480 && img.naturalHeight === 270, src: (img.getAttribute('src') || '').slice(0, 30),
      iframes: d.querySelectorAll('iframe').length, title: document.getElementById('videoTitle').textContent,
      meta: document.getElementById('videoMeta').textContent, extra: document.getElementById('videoExtra').textContent,
      source: document.getElementById('videoSource').textContent,
      sourceLines: Math.round(document.getElementById('videoSource').getBoundingClientRect().height / parseFloat(getComputedStyle(document.getElementById('videoSource')).lineHeight) * 10) / 10,
      href: link.getAttribute('href'), target: link.getAttribute('target'), rel: link.getAttribute('rel') || '',
      active: d.contains(document.activeElement),
    };
  });
  const wantHref = watchUrl(day, ex);
  record('B1', 'Thumbnail click opens preview dialog with loaded 480×270 still, metadata, tags and YouTube link',
    v1.open && v1.imgOk && v1.src.startsWith('data:image/jpeg;base64,') && v1.iframes === 0 && v1.title === ex.name &&
    v1.meta.includes(ex.channel) && v1.meta.includes(ex.duration) && v1.extra.includes(ex.tag) && v1.source.includes(ex.sourceTitle) &&
    v1.href === wantHref && v1.target === '_blank' && /noopener/.test(v1.rel) && v1.sourceLines <= 1.2,
    `open=${v1.open} img=${v1.imgOk} iframes=${v1.iframes} href=${v1.href === wantHref} sourceLines=${v1.sourceLines} meta="${v1.meta}"`);
  await shot(page, 'desktop-1440-preview');

  // B2 close via X and check dialog closed
  await page.locator('#videoCloseBtn').click();
  await page.waitForTimeout(80);
  record('B2', 'Preview closes via the X button', !(await dialogOpen(page, '#videoDialog')));

  // B3 keyboard: focus play button, Enter opens, Esc closes and focus returns
  await row.locator('.play-btn').focus();
  await page.keyboard.press('Enter');
  await page.waitForTimeout(80);
  const openKb = await dialogOpen(page, '#videoDialog');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(100);
  const kbState = await page.evaluate((id) => ({
    open: document.getElementById('videoDialog').open,
    focusIsPlay: !!(document.activeElement && document.activeElement.closest('[data-ex="' + id + '"]') && document.activeElement.classList.contains('play-btn')),
  }), ex.id);
  record('B3', 'Play button opens preview with Enter; Esc closes and focus returns to the play button', openKb && !kbState.open && kbState.focusIsPlay, `open=${openKb} after=${JSON.stringify(kbState)}`);

  // B4 backdrop click closes
  await row.locator('.play-btn').click();
  await page.waitForTimeout(80);
  await page.mouse.click(8, 8);
  await page.waitForTimeout(100);
  record('B4', 'Backdrop click closes the preview dialog', !(await dialogOpen(page, '#videoDialog')));

  // B5 second (last) day last exercise — link uses that day's playlist id
  if (DAYS.length > 1) {
    const day2 = DAYS[DAYS.length - 1];
    const sec2 = day2.sections[day2.sections.length - 1];
    const ex2 = sec2.exercises[sec2.exercises.length - 1];
    await page.locator(`[data-day-tab="${day2.id}"]`).click();
    await page.waitForTimeout(60);
    await page.locator(`[data-ex="${ex2.id}"] .play-btn`).click();
    await page.waitForTimeout(80);
    const v2 = await page.evaluate(() => ({
      open: document.getElementById('videoDialog').open,
      title: document.getElementById('videoTitle').textContent,
      href: document.getElementById('videoYoutubeLink').getAttribute('href'),
      meta: document.getElementById('videoMeta').textContent,
      img: (() => { const i = document.getElementById('videoShot'); return i.complete && i.naturalWidth === 480; })(),
    }));
    const want2 = watchUrl(day2, ex2);
    record('B5', 'Second session exercise opens the right preview (title, playlist-scoped link, still image)',
      v2.open && v2.title === ex2.name && v2.href === want2 && v2.img && v2.meta.includes(day2.title),
      `title="${v2.title}" hrefOk=${v2.href === want2} meta="${v2.meta}"`);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(80);
  } else {
    pass('B5', 'Second session preview (skipped: single-day config)', 'n/a');
  }

  await ctx.close();
}

async function groupHeatMaps() {
  group('heat-maps');
  const ctx = await freshContext({ viewport: { width: 1440, height: 900 } });
  const page = await openPage(ctx, 'heatmaps');
  const issues = [];
  let checked = 0;
  let richestId = ''; let richestN = -1;
  for (const d of DAYS) for (const s of d.sections) for (const e of s.exercises) {
    const n = Object.keys(e.heat || {}).length;
    if (n > richestN) { richestN = n; richestId = e.id; }
  }
  for (const day of DAYS) {
    await page.locator(`[data-day-tab="${day.id}"]`).click();
    await page.waitForTimeout(60);
    let rowIndex = 0;
    for (const section of day.sections) {
      for (const ex of section.exercises) {
        checked++;
        const btn = page.locator('#dayPanel .ex-row').nth(rowIndex).locator('.muscle-map-btn');
        const btnLabel = await btn.getAttribute('aria-label');
        if (!btnLabel || btnLabel.length < 10 || !/heat map/i.test(btnLabel)) issues.push(`${ex.id}: weak muscle button aria-label`);
        await btn.click();
        await page.waitForTimeout(35);
        const dlg = await page.evaluate(() => {
          const d = document.getElementById('muscleDialog');
          const levels = Array.from(d.querySelectorAll('.heat-level')).map((lv) => ({
            lvl: (lv.className.match(/\bl([123])\b/) || [])[1] || '',
            title: (lv.querySelector('h3') || {}).childNodes?.[0]?.textContent || '',
            chips: Array.from(lv.querySelectorAll('.muscle-chip')).map((c) => c.textContent),
          }));
          return {
            open: d.open,
            title: document.getElementById('muscleTitle').textContent,
            sub: document.getElementById('muscleSub').textContent,
            polygons: d.querySelectorAll('#muscleFigure svg polygon').length,
            levels,
            legend: d.querySelector('.muscle-scale').textContent.replace(/\s+/g, ' ').trim(),
            note: d.querySelector('.muscle-note').textContent,
            href: document.getElementById('muscleYoutubeLink').getAttribute('href'),
            frontBack: d.querySelectorAll('#muscleFigure svg > g').length,
          };
        });
        const expLevels = [3, 2, 1].map((lvl) => ({
          lvl: String(lvl),
          chips: Object.keys(ex.heat).filter((k) => ex.heat[k] === lvl).map((k) => ex.heatLabels[k] || k),
        })).filter((l) => l.chips.length);
        const levelsOk = dlg.levels.length === expLevels.length && expLevels.every((el, i) => dlg.levels[i] && dlg.levels[i].lvl === el.lvl && JSON.stringify(dlg.levels[i].chips) === JSON.stringify(el.chips));
        const ok = dlg.open && dlg.title === ex.name && dlg.polygons >= 60 && dlg.frontBack === 2 &&
          /Low/.test(dlg.legend) && /Medium/.test(dlg.legend) && /High/.test(dlg.legend) &&
          /estimate/i.test(dlg.note) && dlg.href === watchUrl(day, ex) && levelsOk && expLevels.length > 0 &&
          dlg.sub.includes(ex.channel);
        if (!ok) issues.push(`${ex.id}: open=${dlg.open} title=${dlg.title === ex.name} polys=${dlg.polygons} groups=${dlg.frontBack} levelsOk=${levelsOk} href=${dlg.href === watchUrl(day, ex)}`);
        // screenshot representative dialogs (richest mapping + first warm-up)
        if (ex.id === richestId && !SKIP_SHOTS) await shot(page, 'desktop-1440-muscle', { wait: 40 });
        if (checked === 1 && !SKIP_SHOTS) await shot(page, 'desktop-1440-muscle-first', { wait: 40 });
        await page.locator('#muscleCloseBtn').click();
        await page.waitForTimeout(25);
        if (await dialogOpen(page, '#muscleDialog')) issues.push(`${ex.id}: dialog did not close`);
        rowIndex++;
      }
    }
  }
  record('C1', `All ${checked} muscle heat-map dialogs open with figure, legend, grouped labels, disclaimer and video link`, issues.length === 0 && checked === TOTAL_EX, issues.slice(0, 4).join('; ') || `${checked}/${TOTAL_EX} passed`);
  await ctx.close();
}

async function groupLogging() {
  group('logging');
  const ctx = await freshContext({ viewport: { width: 1440, height: 900 } });
  const page = await openPage(ctx, 'logging');
  const day = DAYS.find((d) => d.id === APP.defaultDay) || DAYS[0];
  const mainSec = day.sections[Math.min(1, day.sections.length - 1)];
  const warmSec = day.sections[0];
  const exMain = mainSec.exercises[0];
  const exMain2 = mainSec.exercises[1] || exMain;
  const exWarm = warmSec.exercises[0];
  const total = day.sections.reduce((n, s) => n + s.exercises.length, 0);
  const mainTotal = mainSec.exercises.length;

  // D1 weight + reps input saved to localStorage
  await page.locator(`[data-ex="${exMain.id}"] input[data-field="weight"]`).fill('60');
  await page.locator(`[data-ex="${exMain.id}"] input[data-field="reps"]`).fill('10');
  let st = await readState(page);
  record('D1', 'Weight and reps autosave to localStorage on input',
    !!st && st.logs[exMain.id] && st.logs[exMain.id].weightKg === 60 && st.logs[exMain.id].reps === 10,
    `saved=${JSON.stringify(st && st.logs[exMain.id])}`);

  // D2 check warm-up
  await page.locator(`[data-ex="${exWarm.id}"] input[data-field="weight"]`).fill('12.5');
  await page.locator(`[data-ex="${exWarm.id}"] [data-check]`).click();
  await page.locator(`[data-ex="${exMain.id}"] [data-check]`).click();
  await page.waitForTimeout(60);
  const s1 = await page.evaluate(({ mainSecId, exMainId }) => ({
    ringLabel: document.getElementById('progressRing').getAttribute('aria-label'),
    ringDone: document.getElementById('ringDone').textContent,
    headline: document.getElementById('sessionHeadline').textContent,
    sub: document.getElementById('sessionSub').textContent,
    logDisabled: document.getElementById('logWorkoutBtn').disabled,
    resetHidden: document.getElementById('resetChecksBtn').hidden,
    pills: {
      warm: (document.getElementById('pill-' + (document.querySelector('[data-section-index="0"]') || { dataset: {} }).dataset.section) || {}).textContent || '',
      main: (document.getElementById('pill-' + mainSecId) || {}).textContent || '',
    },
    rowDone: document.querySelector(`[data-ex="${exMainId}"]`).classList.contains('is-done'),
    pressed: document.querySelector(`[data-ex="${exMainId}"] [data-check]`).getAttribute('aria-pressed'),
  }), { mainSecId: mainSec.id, exMainId: exMain.id });
  record('D2', 'Checking exercises updates row state, ring, headline, section pills and enables Log workout',
    s1.ringLabel === `2 of ${total} exercises done` && s1.ringDone === '2' && s1.headline === `2 of ${total} done` &&
    s1.logDisabled === false && s1.resetHidden === false && s1.rowDone && s1.pressed === 'true' &&
    s1.pills.main.replace(/\s+/g, ' ').trim() === `1 / ${mainTotal} done` &&
    s1.pills.warm.replace(/\s+/g, ' ').trim().startsWith('1 / '),
    `ring="${s1.ringLabel}" headline="${s1.headline}" sub="${s1.sub}" pills=${JSON.stringify(s1.pills)}`);
  await shot(page, 'desktop-1440-checked', { wait: 120 });

  // D3 Log workout
  await page.locator('#logWorkoutBtn').click();
  await page.waitForTimeout(140);
  st = await readState(page);
  const rowsAfter = await tableRows(page);
  const mainRow = rowsAfter.find((r) => r.id === exMain.id);
  const warmRow = rowsAfter.find((r) => r.id === exWarm.id);
  const d3 = await page.evaluate(() => ({
    count: document.getElementById('historyCount').textContent,
    countHidden: document.getElementById('historyCount').hidden,
    toast: document.getElementById('toast').textContent,
    focusPanel: document.activeElement === document.getElementById('dayPanel'),
    logDisabled: document.getElementById('logWorkoutBtn').disabled,
    anyDone: document.querySelectorAll('#dayPanel .ex-row.is-done').length,
  }));
  const hist = st && st.history && st.history[0];
  record('D3', 'Log workout saves done exercises to history, clears checks, keeps weights and shows Last time',
    !!hist && st.history.length === 1 && hist.items.length === 2 && hist.items.some((i) => i.id === exMain.id && i.weightKg === 60 && i.reps === 10) &&
    d3.anyDone === 0 && d3.logDisabled === true && d3.count === '1' && !d3.countHidden &&
    mainRow.weight === '60' && mainRow.reps === '10' && mainRow.done === 'false' &&
    /Last time: 60 kg × 10/.test(mainRow.lastTime) && /Last time: 12\.5 kg/.test(warmRow.lastTime) &&
    /logged — 2 exercises saved/.test(d3.toast) && d3.focusPanel,
    `history=${hist ? hist.items.length : 0} lastTime="${mainRow.lastTime}" toast="${d3.toast}" focus=${d3.focusPanel}`);
  await shot(page, 'desktop-1440-logged', { wait: 120 });

  // D4 reload persistence
  await page.reload({ waitUntil: 'load' });
  await waitFonts(page);
  const rowsReload = await tableRows(page);
  const rMain = rowsReload.find((r) => r.id === exMain.id);
  const d4 = await page.evaluate(() => ({ count: document.getElementById('historyCount').textContent, day: document.body.dataset.day }));
  record('D4', 'State survives a reload (weights, Last time, history badge, active day)',
    rMain && rMain.weight === '60' && rMain.reps === '10' && /Last time: 60 kg × 10/.test(rMain.lastTime) && d4.count === '1' && d4.day === day.id,
    `weight=${rMain && rMain.weight} lastTime="${rMain && rMain.lastTime}" count=${d4.count}`);

  // D5 Reset checks keeps weights
  await page.locator(`[data-ex="${exMain.id}"] [data-check]`).click();
  await page.locator(`[data-ex="${exMain2.id}"] [data-check]`).click();
  await page.waitForTimeout(40);
  await page.locator('#resetChecksBtn').click();
  await page.waitForTimeout(100);
  const rowsReset = await tableRows(page);
  const d5 = await page.evaluate(() => ({ anyDone: document.querySelectorAll('#dayPanel .ex-row.is-done').length, ring: document.getElementById('progressRing').getAttribute('aria-label'), resetHidden: document.getElementById('resetChecksBtn').hidden, logDisabled: document.getElementById('logWorkoutBtn').disabled }));
  const rm = rowsReset.find((r) => r.id === exMain.id);
  record('D5', 'Reset checks clears all checks for the day but keeps weights and reps',
    d5.anyDone === 0 && d5.ring === `0 of ${total} exercises done` && d5.resetHidden && d5.logDisabled && rm.weight === '60' && rm.reps === '10',
    `ring="${d5.ring}" weight=${rm.weight} reps=${rm.reps}`);

  // D6 switching days keeps weights
  if (DAYS.length > 1) {
    const other = DAYS.find((d) => d.id !== day.id);
    await page.locator(`[data-day-tab="${other.id}"]`).click();
    await page.waitForTimeout(60);
    const otherRows = await tableRows(page);
    await page.locator(`[data-day-tab="${day.id}"]`).click();
    await page.waitForTimeout(60);
    const backRows = await tableRows(page);
    const bm = backRows.find((r) => r.id === exMain.id);
    record('D6', 'Switching sessions preserves weights/reps and active day hash',
      otherRows.length === other.sections.reduce((n, s) => n + s.exercises.length, 0) && bm.weight === '60' && bm.reps === '10' && page.url().endsWith('#' + day.id),
      `other rows=${otherRows.length} back weight=${bm.weight} url=${page.url().split('#')[1]}`);
  } else {
    pass('D6', 'Session switching (single-day config)', 'n/a');
  }

  await ctx.close();
  return { day, exMain, exMain2, exWarm };
}

async function groupUnits() {
  group('units');
  const ctx = await freshContext({ viewport: { width: 1440, height: 900 } });
  const page = await openPage(ctx, 'units');
  const day = DAYS.find((d) => d.id === APP.defaultDay) || DAYS[0];
  const mainSec = day.sections[Math.min(1, day.sections.length - 1)];
  const exA = mainSec.exercises[0];
  const exB = mainSec.exercises[1] || mainSec.exercises[0];
  const exW = day.sections[0].exercises[0];
  // log 60 kg × 10 for exA so Last time exists, then reset checks via UI
  await page.locator(`[data-ex="${exA.id}"] input[data-field="weight"]`).fill('60');
  await page.locator(`[data-ex="${exA.id}"] input[data-field="reps"]`).fill('10');
  await page.locator(`[data-ex="${exA.id}"] [data-check]`).click();
  await page.locator('#logWorkoutBtn').click();
  await page.waitForTimeout(100);

  // E1 toggle to lb
  await page.locator('.unit-toggle [data-unit="lb"]').click();
  await page.waitForTimeout(100);
  const lbRows = await tableRows(page);
  const aLb = lbRows.find((r) => r.id === exA.id);
  const e1 = await page.evaluate((k) => ({
    unit: document.querySelector('.field-unit').textContent,
    pressedKg: document.querySelector('.unit-toggle [data-unit="kg"]').getAttribute('aria-pressed'),
    pressedLb: document.querySelector('.unit-toggle [data-unit="lb"]').getAttribute('aria-pressed'),
    toast: document.getElementById('toast').textContent,
    storageUnit: JSON.parse(localStorage.getItem(k)).unit,
  }), STORAGE_KEY);
  record('E1', 'Switching kg → lb converts displayed weight and Last time without touching stored kg',
    aLb.weight === '132.3' && /Last time: 132\.3 lb × 10/.test(aLb.lastTime) && e1.unit === 'lb' && e1.pressedLb === 'true' && e1.pressedKg === 'false' && e1.storageUnit === 'lb' && /pounds/.test(e1.toast),
    `weight=${aLb.weight} lastTime="${aLb.lastTime}" unitSuffix=${e1.unit}`);

  // E2 enter 100 lb on another row, toggle back to kg
  await page.locator(`[data-ex="${exB.id}"] input[data-field="weight"]`).fill('100');
  await page.locator(`[data-ex="${exB.id}"] input[data-field="reps"]`).fill('5');
  let st = await readState(page);
  const kgStored = st.logs[exB.id].weightKg;
  await page.locator('.unit-toggle [data-unit="kg"]').click();
  await page.waitForTimeout(100);
  const kgRows = await tableRows(page);
  const bKg = kgRows.find((r) => r.id === exB.id);
  const aKg = kgRows.find((r) => r.id === exA.id);
  record('E2', '100 lb is stored as ~45.359 kg and displayed as 45.36 kg after switching to kg',
    Math.abs(kgStored - 45.359237) < 0.001 && bKg.weight === '45.36' && aKg.weight === '60' && /Last time: 60 kg × 10/.test(aKg.lastTime),
    `storedKg=${kgStored} shownKg=${bKg.weight} aKg=${aKg.weight}`);
  await page.locator('.unit-toggle [data-unit="lb"]').click();
  await page.waitForTimeout(100);
  const again = (await tableRows(page)).find((r) => r.id === exB.id);
  await page.locator('.unit-toggle [data-unit="kg"]').click();
  await page.waitForTimeout(80);
  record('E3', 'lb → kg → lb round-trip returns the same entered value (100 lb) and 60 kg stays 60 kg',
    again.weight === '100' && (await tableRows(page)).find((r) => r.id === exA.id).weight === '60',
    `roundTrip=${again.weight}`);

  // E4 warm-up weights included
  await page.locator(`[data-ex="${exW.id}"] input[data-field="weight"]`).fill('7.5');
  st = await readState(page);
  record('E4', 'Warm-up exercises accept and persist weight values', !!st.logs[exW.id] && st.logs[exW.id].weightKg === 7.5, JSON.stringify(st.logs[exW.id]));
  await ctx.close();
}

async function groupHistory() {
  group('history');
  const ctx = await freshContext({ viewport: { width: 1440, height: 900 } });
  const page = await openPage(ctx, 'history');
  const day = DAYS.find((d) => d.id === APP.defaultDay) || DAYS[0];
  const mainSec = day.sections[Math.min(1, day.sections.length - 1)];
  const warmSec = day.sections[0];
  const exMain = mainSec.exercises[0];
  const exWarm = warmSec.exercises[0];

  // empty state first
  await page.locator('#openHistoryBtn').click();
  await page.waitForTimeout(100);
  const emptyTxt = (await page.locator('#historyBody').innerText()).replace(/\s+/g, ' ');
  await shot(page, 'desktop-1440-history-empty', { wait: 40 });
  record('F0', 'History dialog opens with a helpful empty state before any session is logged',
    (await dialogOpen(page, '#historyDialog')) && /Nothing logged yet/i.test(emptyTxt) && /No sessions logged yet/.test(await page.locator('#historySummary').innerText()),
    emptyTxt.slice(0, 80));
  await page.locator('#historyCloseBtn').click();
  await page.waitForTimeout(80);

  // create one session: main 60×10 + warm 12.5 (no reps)
  await page.locator(`[data-ex="${exMain.id}"] input[data-field="weight"]`).fill('60');
  await page.locator(`[data-ex="${exMain.id}"] input[data-field="reps"]`).fill('10');
  await page.locator(`[data-ex="${exWarm.id}"] input[data-field="weight"]`).fill('12.5');
  await page.locator(`[data-ex="${exMain.id}"] [data-check]`).click();
  await page.locator(`[data-ex="${exWarm.id}"] [data-check]`).click();
  await page.locator('#logWorkoutBtn').click();
  await page.waitForTimeout(120);

  // F1 open history, verify entry + stats
  await page.locator('#openHistoryBtn').click();
  await page.waitForTimeout(120);
  const h1 = await page.evaluate(() => ({
    open: document.getElementById('historyDialog').open,
    summary: document.getElementById('historySummary').textContent,
    stats: Array.from(document.querySelectorAll('.hstat')).map((s) => ({ label: (s.querySelector('.hstat-label') || {}).textContent || '', value: (s.querySelector('strong') || {}).textContent || '' })),
    entries: Array.from(document.querySelectorAll('.history-entry')).map((e) => ({ open: e.open, summary: e.querySelector('summary').textContent.replace(/\s+/g, ' ').trim(), body: e.querySelector('.h-body').textContent.replace(/\s+/g, ' ').trim() })),
  }));
  await shot(page, 'desktop-1440-history', { wait: 80 });
  const statMap = (arr) => { const o = {}; arr.forEach((s) => { o[s.label] = s.value; }); return o; };
  const hStats = statMap(h1.stats);
  record('F1', 'History shows the logged session with stats (sessions, exercises, volume, split) and item values',
    h1.open && h1.summary === '1 session logged' && h1.entries.length === 1 && h1.entries[0].open &&
    hStats.Sessions === '1' && hStats.Exercises === '2' && hStats['Total volume'] === '600 kg' && hStats.Split === '1 ' + day.tabShort &&
    h1.entries[0].body.includes(exMain.name) && h1.entries[0].body.includes('60 kg × 10') && h1.entries[0].summary.includes(day.title) && h1.entries[0].summary.includes('2 exercises'),
    `summary="${h1.summary}" stats=${JSON.stringify(hStats)}`);

  // F2 export
  const [download] = await Promise.all([page.waitForEvent('download'), page.locator('#exportBtn').click()]);
  const dlPath = path.join(OUT_DIR, 'downloads', download.suggestedFilename());
  await download.saveAs(dlPath);
  const exported = JSON.parse(fs.readFileSync(dlPath, 'utf8'));
  record('F2', 'Export backup downloads a JSON file with app, unit, logs and history',
    exported.app === APP.exportApp && exported.version === 1 && exported.unit === 'kg' && exported.history.length === 1 && !!exported.logs[exMain.id] && /^.+-\d{4}-\d{2}-\d{2}\.json$/.test(download.suggestedFilename()),
    `file=${download.suggestedFilename()} history=${exported.history.length}`);

  // F3 delete + undo inside dialog
  await page.locator('[data-delete-session]').click();
  await page.waitForTimeout(120);
  let st = await readState(page);
  const del = await page.evaluate(() => ({
    empty: /Nothing logged yet/.test(document.getElementById('historyBody').textContent),
    toastInsideDialog: !!(document.getElementById('toast').closest('dialog') && document.getElementById('toast').closest('dialog').id === 'historyDialog'),
    undoBtn: !!document.querySelector('#toast .toast-action'),
    toastText: document.getElementById('toast').textContent,
    historyOpen: document.getElementById('historyDialog').open,
    countHidden: document.getElementById('historyCount').hidden,
  }));
  await shot(page, 'desktop-1440-history-undo-toast', { wait: 60 });
  const deletedOk = st.history.length === 0 && del.empty && del.toastInsideDialog && del.undoBtn && del.historyOpen && del.countHidden;
  record('F3', 'Delete entry removes the session and shows an Undo toast inside the open dialog', deletedOk, `toastInDialog=${del.toastInsideDialog} undo=${del.undoBtn} toast="${del.toastText}"`);

  await page.locator('#toast .toast-action').click();
  await page.waitForTimeout(140);
  st = await readState(page);
  const restored = await page.evaluate(() => ({ entries: document.querySelectorAll('.history-entry').length, stats: Array.from(document.querySelectorAll('.hstat')).map((s) => ({ label: (s.querySelector('.hstat-label') || {}).textContent || '', value: (s.querySelector('strong') || {}).textContent || '' })), toast: document.getElementById('toast').textContent, count: document.getElementById('historyCount').textContent }));
  record('F4', 'Undo restores the deleted session, stats and history badge',
    st.history.length === 1 && restored.entries === 1 && restored.count === '1' && /restored/.test(restored.toast) && restored.stats.some((s) => s.label === 'Sessions' && s.value === '1'),
    `entries=${restored.entries} toast="${restored.toast}" count=${restored.count}`);

  // F5 import valid modified backup (2 sessions)
  const otherDay = DAYS.find((d) => d.id !== day.id) || day;
  const otherSec = otherDay.sections[Math.min(1, otherDay.sections.length - 1)];
  const otherEx = otherSec.exercises[0];
  const backup = JSON.parse(JSON.stringify(exported));
  backup.history.unshift({
    id: 's-import-2', day: otherDay.id, date: new Date(Date.now() - 2 * 86400000).toISOString(),
    items: [{ id: otherEx.id, weightKg: 20, reps: 8 }],
  });
  const validPath = path.join(OUT_DIR, 'tmp', 'import-valid.json');
  fs.writeFileSync(validPath, JSON.stringify(backup, null, 2));
  await page.locator('#importFile').setInputFiles(validPath);
  await page.waitForTimeout(180);
  const confirm1 = await page.evaluate(() => ({
    open: document.getElementById('confirmDialog').open,
    title: document.getElementById('confirmTitle').textContent,
    text: document.getElementById('confirmText').textContent,
    ok: document.getElementById('confirmOkBtn').textContent,
    okDanger: document.getElementById('confirmOkBtn').classList.contains('btn-danger'),
  }));
  await shot(page, 'desktop-1440-import-confirm', { wait: 60 });
  await page.locator('#confirmOkBtn').click();
  await page.waitForTimeout(200);
  st = await readState(page);
  const afterImport = await page.evaluate((exId) => ({
    confirmOpen: document.getElementById('confirmDialog').open,
    historyOpen: document.getElementById('historyDialog').open,
    count: document.getElementById('historyCount').textContent,
    countHidden: document.getElementById('historyCount').hidden,
    toast: document.getElementById('toast').textContent,
    weight: (document.querySelector(`[data-ex="${exId}"] input[data-field="weight"]`) || {}).value || '',
    lastTime: (document.querySelector(`[data-ex="${exId}"] [data-last-time]`) || {}).textContent || '',
    focusPanel: document.activeElement === document.getElementById('dayPanel'),
  }), exMain.id);
  record('F5', 'Importing a valid backup asks for confirmation, then replaces state, closes dialogs and updates the UI',
    confirm1.open && /Replace your data with this backup\?/.test(confirm1.title) && /2 logged sessions/.test(confirm1.text) && confirm1.ok === 'Import backup' &&
    !afterImport.confirmOpen && !afterImport.historyOpen && st.history.length === 2 && afterImport.count === '2' && !afterImport.countHidden &&
    /Backup restored — 2 sessions loaded/.test(afterImport.toast) && afterImport.weight === '60' && /Last time: 60 kg × 10/.test(afterImport.lastTime) && afterImport.focusPanel,
    `confirm="${confirm1.title}" / "${confirm1.text.slice(0, 70)}…" toast="${afterImport.toast}" history=${st.history.length}`);

  // F6 invalid JSON rejected
  await page.locator('#openHistoryBtn').click();
  await page.waitForTimeout(100);
  const badJson = path.join(OUT_DIR, 'tmp', 'import-invalid-json.json');
  fs.writeFileSync(badJson, '{ this is not json');
  await page.locator('#importFile').setInputFiles(badJson);
  await page.waitForTimeout(220);
  const bad1 = await page.evaluate(() => ({ toast: document.getElementById('toast').textContent, confirmOpen: document.getElementById('confirmDialog').open, historyOpen: document.getElementById('historyDialog').open }));
  record('F6', 'Invalid JSON import is rejected with a specific error and leaves state untouched',
    /isn’t valid JSON/.test(bad1.toast) && !bad1.confirmOpen && bad1.historyOpen && (await readState(page)).history.length === 2, `toast="${bad1.toast}"`);

  // F7 wrong shape rejected
  const wrongShape = path.join(OUT_DIR, 'tmp', 'import-wrong-shape.json');
  fs.writeFileSync(wrongShape, JSON.stringify({ foo: 1 }));
  await page.locator('#importFile').setInputFiles(wrongShape);
  await page.waitForTimeout(220);
  const bad2 = await page.evaluate(() => ({ toast: document.getElementById('toast').textContent, confirmOpen: document.getElementById('confirmDialog').open }));
  record('F7', 'JSON with no logs/history is rejected', /No logs or history found/.test(bad2.toast) && !bad2.confirmOpen && (await readState(page)).history.length === 2, `toast="${bad2.toast}"`);

  // F8 wrong app rejected
  const wrongApp = path.join(OUT_DIR, 'tmp', 'import-wrong-app.json');
  fs.writeFileSync(wrongApp, JSON.stringify({ app: 'some-other-tracker', logs: {}, history: [] }));
  await page.locator('#importFile').setInputFiles(wrongApp);
  await page.waitForTimeout(220);
  const bad3 = await page.evaluate(() => ({ toast: document.getElementById('toast').textContent, confirmOpen: document.getElementById('confirmDialog').open }));
  record('F8', 'Backup from a different tracker app is rejected', /different tracker/.test(bad3.toast) && !bad3.confirmOpen && (await readState(page)).history.length === 2, `toast="${bad3.toast}"`);

  // F9 reset all: cancel then confirm
  await page.locator('#resetAllBtn').click();
  await page.waitForTimeout(80);
  const c2 = await page.evaluate(() => ({ open: document.getElementById('confirmDialog').open, title: document.getElementById('confirmTitle').textContent, danger: document.getElementById('confirmOkBtn').classList.contains('btn-danger'), ok: document.getElementById('confirmOkBtn').textContent }));
  await page.locator('#confirmCancelBtn').click();
  await page.waitForTimeout(100);
  const afterCancel = await readState(page);
  record('F9', 'Reset all asks for confirmation (danger styling); Cancel keeps all data',
    c2.open && c2.title === 'Reset all data?' && c2.danger && afterCancel.history.length === 2 && (await dialogOpen(page, '#historyDialog')),
    `confirm="${c2.title}" ok="${c2.ok}" danger=${c2.danger} historyAfterCancel=${afterCancel.history.length}`);

  await page.locator('#resetAllBtn').click();
  await page.waitForTimeout(80);
  await page.locator('#confirmOkBtn').click();
  await page.waitForTimeout(220);
  st = await readState(page);
  const afterReset = await page.evaluate((exId) => ({
    historyOpen: document.getElementById('historyDialog').open,
    confirmOpen: document.getElementById('confirmDialog').open,
    countHidden: document.getElementById('historyCount').hidden,
    weight: (document.querySelector(`[data-ex="${exId}"] input[data-field="weight"]`) || {}).value || '',
    done: document.querySelectorAll('#dayPanel .ex-row.is-done').length,
    toast: document.getElementById('toast').textContent,
    day: document.body.dataset.day,
    unitKg: document.querySelector('.unit-toggle [data-unit="kg"]').getAttribute('aria-pressed'),
  }), exMain.id);
  record('F10', 'Confirming Reset all clears logs, history and UI back to defaults',
    !afterReset.historyOpen && !afterReset.confirmOpen && afterReset.countHidden && afterReset.weight === '' && afterReset.done === 0 &&
    afterReset.day === APP.defaultDay && afterReset.toast === 'All data reset.' && st.history.length === 0 && Object.keys(st.logs).length === 0,
    `toast="${afterReset.toast}" day=${afterReset.day} logs=${Object.keys(st.logs).length} history=${st.history.length}`);

  await page.reload({ waitUntil: 'load' });
  await waitFonts(page);
  const reloadEmpty = await page.evaluate(() => ({ countHidden: document.getElementById('historyCount').hidden, done: document.querySelectorAll('#dayPanel .ex-row.is-done').length }));
  record('F11', 'Reset persists across reload', reloadEmpty.countHidden && reloadEmpty.done === 0);
  await ctx.close();
}

async function groupResponsive() {
  group('responsive');
  const demo = buildDemoState();
  const viewports = [
    { name: 'desktop-1440', w: 1440, h: 900, shots: true },
    { name: 'laptop-1024', w: 1024, h: 768, shots: false },
    { name: 'tablet-768', w: 768, h: 1024, shots: true },
    { name: 'mobile-390', w: 390, h: 844, shots: true },
    { name: 'mobile-360', w: 360, h: 800, shots: true },
    { name: 'mobile-320', w: 320, h: 640, shots: true },
  ];
  metrics.viewports = {};

  for (const vp of viewports) {
    const ctx = await freshContext({ viewport: { width: vp.w, height: vp.h }, seed: demo });
    const page = await openPage(ctx, vp.name);
    // measure overflow + rows on first day
    const data = await page.evaluate(() => {
      const vw = window.innerWidth;
      const doc = document.documentElement;
      const offenders = [];
      document.querySelectorAll('body *').forEach((el) => {
        if (el.closest('dialog:not([open])')) return;
        if (el.closest('.sr-only') || el.classList.contains('skip-link')) return;
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (r.right > vw + 1 || r.left < -1) offenders.push({ tag: el.tagName, cls: String(el.className).slice(0, 44), left: Math.round(r.left), right: Math.round(r.right) });
      });
      const rows = Array.from(document.querySelectorAll('#dayPanel .ex-row')).map((r) => {
        const q = (s) => r.querySelector(s);
        const rect = (el) => { const b = el.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height, right: b.right, bottom: b.bottom }; };
        const thumb = rect(q('.ex-thumb')); const play = rect(q('.play-btn')); const map = rect(q('.muscle-map-btn'));
        const check = rect(q('.check-btn')); const wi = rect(q('input[data-field="weight"]')); const ri = rect(q('input[data-field="reps"]'));
        const h3 = q('h3');
        const overlap = !(thumb.right <= play.x + 0.01 || play.right <= thumb.x + 0.01 || thumb.bottom <= play.y + 0.01 || play.bottom <= thumb.y + 0.01);
        return {
          id: r.dataset.ex, h: Math.round(r.getBoundingClientRect().height),
          thumbW: Math.round(thumb.w), thumbH: Math.round(thumb.h), gap: Math.round((play.x - thumb.right) * 10) / 10, overlap,
          play: [Math.round(play.w), Math.round(play.h)], check: [Math.round(check.w), Math.round(check.h)], map: [Math.round(map.w), Math.round(map.h)],
          weight: [Math.round(wi.w), Math.round(wi.h)], reps: [Math.round(ri.w), Math.round(ri.h)],
          h3Lines: h3 ? Math.round(h3.getBoundingClientRect().height / parseFloat(getComputedStyle(h3).lineHeight)) : 0,
          rowOverflow: r.scrollWidth > r.clientWidth + 1,
        };
      });
      return { vw, innerW: window.innerWidth, docScrollW: doc.scrollWidth, bodyScrollW: document.body.scrollWidth, offenders: offenders.slice(0, 10), rows, fonts: { h1: getComputedStyle(document.getElementById('dayTitle')).fontFamily, body: getComputedStyle(document.body).fontFamily } };
    });
    const minGap = Math.min(...data.rows.map((r) => r.gap));
    const overlaps = data.rows.filter((r) => r.overlap).length;
    const rowOverflow = data.rows.filter((r) => r.rowOverflow).length;
    const mobile = vp.w <= 900;
    const tapIssues = [];
    if (mobile) {
      data.rows.forEach((r) => {
        if (r.play[0] < 36 || r.play[1] < 36) tapIssues.push(`play ${r.play.join('x')}`);
        if (r.check[0] < 40 || r.check[1] < 40) tapIssues.push(`check ${r.check.join('x')}`);
        if (r.weight[1] < 42 || r.reps[1] < 42) tapIssues.push(`input h ${r.weight[1]}/${r.reps[1]}`);
        if (r.map[0] < 36 || r.map[1] < 36) tapIssues.push(`map ${r.map.join('x')}`);
      });
    }
    const overflowOk = data.docScrollW <= vp.w && data.bodyScrollW <= vp.w && data.offenders.length === 0;
    const heights = data.rows.map((r) => r.h);
    const summary = {
      rows: data.rows.length, docScrollW: data.docScrollW, bodyScrollW: data.bodyScrollW, offenders: data.offenders,
      minGap, overlaps, rowOverflow, tapIssues: Array.from(new Set(tapIssues)), rowHeight: { min: Math.min(...heights), max: Math.max(...heights), avg: Math.round(heights.reduce((a, b) => a + b, 0) / heights.length) },
      sample: data.rows[Math.min(data.rows.length - 1, 8)], fonts: data.fonts,
    };
    metrics.viewports[vp.name] = summary;
    record(`G-${vp.w}`, `No horizontal overflow at ${vp.w}×${vp.h}`, overflowOk,
      overflowOk ? `scrollW=${data.docScrollW}, rows=${data.rows.length}, heights ${summary.rowHeight.min}-${summary.rowHeight.max}px` : `docScrollW=${data.docScrollW} bodyScrollW=${data.bodyScrollW} offenders=${JSON.stringify(data.offenders.slice(0, 3))}`);
    record(`G-${vp.w}-row`, `Play button outside thumb, no row overflow at ${vp.w}px`, overlaps === 0 && minGap > 0 && rowOverflow === 0, `minGap=${minGap}px overlaps=${overlaps} rowOverflow=${rowOverflow}`);
    if (mobile) {
      record(`G-${vp.w}-tap`, `Touch targets ≥ 36px on mobile at ${vp.w}px`, tapIssues.length === 0, tapIssues.length ? Array.from(new Set(tapIssues)).slice(0, 4).join('; ') : 'play 36, check 42+, inputs 44, map 44+');
    }

    // screenshots for this viewport
    if (vp.shots && !SKIP_SHOTS) {
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.waitForTimeout(120);
      await shot(page, `${vp.name}-upper-top`, { wait: 60 });
      if (vp.w >= 768) await shot(page, `${vp.name}-upper-full`, { fullPage: true, wait: 40 });
      // scroll to featured rows
      await page.evaluate(() => { const el = document.querySelector('#dayPanel .ex-row.is-featured') || document.querySelector('#dayPanel .ex-row'); if (el) window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 96); });
      await page.waitForTimeout(140);
      await shot(page, `${vp.name}-upper-rows`, { wait: 60 });
      // lower day top
      if (DAYS.length > 1) {
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.locator(`[data-day-tab="${DAYS[1].id}"]`).click();
        await page.waitForTimeout(140);
        await shot(page, `${vp.name}-lower-top`, { wait: 60 });
        await page.evaluate(() => { const el = document.querySelector('#dayPanel .ex-row.is-featured') || document.querySelector('#dayPanel .ex-row'); if (el) window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 96); });
        await page.waitForTimeout(140);
        await shot(page, `${vp.name}-lower-rows`, { wait: 60 });
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.locator(`[data-day-tab="${DAYS[0].id}"]`).click();
        await page.waitForTimeout(120);
      }
      if (vp.w === 390 || vp.w === 1440) {
        // preview dialog
        const firstFeatured = DAYS[0].sections[Math.min(1, DAYS[0].sections.length - 1)].exercises[0];
        await page.locator(`[data-ex="${firstFeatured.id}"] .play-btn`).click();
        await page.waitForTimeout(160);
        await shot(page, `${vp.name}-preview`, { wait: 60 });
        await page.keyboard.press('Escape');
        await page.waitForTimeout(120);
        // muscle dialog: pick the exercise with the most heat keys
        let rich = null; let best = -1;
        for (const d of DAYS) for (const s of d.sections) for (const e of s.exercises) { const n = Object.keys(e.heat).length; if (n > best) { best = n; rich = { d, e }; } }
        if (rich) {
          if (rich.d.id !== DAYS[0].id) { await page.locator(`[data-day-tab="${rich.d.id}"]`).click(); await page.waitForTimeout(100); }
          await page.locator(`[data-ex="${rich.e.id}"] .muscle-map-btn`).click();
          await page.waitForTimeout(160);
          await shot(page, `${vp.name}-muscle`, { wait: 60 });
          await page.locator('#muscleCloseBtn').click();
          await page.waitForTimeout(100);
          if (rich.d.id !== DAYS[0].id) { await page.locator(`[data-day-tab="${DAYS[0].id}"]`).click(); await page.waitForTimeout(100); }
        }
        // history dialog
        await page.locator('#openHistoryBtn').click();
        await page.waitForTimeout(160);
        const statCheck = await page.evaluate(() => {
          const cells = Array.from(document.querySelectorAll('#historyBody .hstat'));
          const clipped = [];
          cells.forEach((c) => {
            const strong = c.querySelector('strong');
            if (!strong) return;
            if (strong.scrollWidth > strong.clientWidth + 1) clipped.push(strong.textContent);
            if (strong.getBoundingClientRect().right > c.getBoundingClientRect().right + 1) clipped.push('overflows card: ' + strong.textContent);
          });
          return { count: cells.length, clipped, split: (document.querySelector('#historyBody .hstat-split strong') || {}).textContent || '' };
        });
        record(`G-${vp.w}-stats`, `History summary stats render without truncation at ${vp.w}px`, statCheck.clipped.length === 0 && statCheck.count >= 3,
          statCheck.clipped.length ? 'clipped: ' + statCheck.clipped.join(' | ') : `${statCheck.count} stats, split="${statCheck.split}"`);
        await shot(page, `${vp.name}-history`, { wait: 60 });
        await page.locator('#historyCloseBtn').click();
      }
    }
    await ctx.close();
  }
}

async function groupPerf() {
  group('performance');
  const ctx = await freshContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  attachDiagnostics(page, 'performance');
  const t0 = Date.now();
  await page.goto(FILE_URL, { waitUntil: 'load' });
  const loadMs = Date.now() - t0;
  await waitFonts(page);
  const perf = await page.evaluate(() => {
    const nav = performance.getEntriesByType('navigation')[0];
    const res = performance.getEntriesByType('resource');
    return {
      domNodes: document.getElementsByTagName('*').length,
      dcl: nav ? Math.round(nav.domContentLoadedEventEnd) : null,
      load: nav ? Math.round(nav.loadEventEnd) : null,
      resources: res.map((r) => ({ name: r.name.slice(0, 90), ms: Math.round(r.duration), bytes: r.transferSize })),
      fontsLoaded: document.fonts ? document.fonts.size : 0,
      archivo: document.fonts ? document.fonts.check('700 20px Archivo') : null,
    };
  });
  const sizeBytes = fs.statSync(HTML_PATH).size;
  metrics.performance = { sizeBytes, loadMs, ...perf };
  record('H1', 'Page loads without console errors and fonts resolve (Archivo + DM Sans or system fallback)',
    consoleErrors.filter((c) => c.label === 'performance').length === 0 && perf.domNodes > 100,
    `file=${(sizeBytes / 1024).toFixed(1)} KB, load~${loadMs} ms, DOM nodes=${perf.domNodes}, resources=${perf.resources.length}, Archivo ready=${perf.archivo}`);
  await ctx.close();
}

/* ------------------------------------------------------------------ */
/* Main                                                                */
/* ------------------------------------------------------------------ */

const startedAt = new Date().toISOString();
try {
  browser = await launchBrowser();
  console.log(`Playwright: ${pwFrom}`);
  console.log(`HTML: ${HTML_PATH} (${(fs.statSync(HTML_PATH).size / 1024).toFixed(1)} KB)`);
  console.log(`Config: ${CONFIG_PATH} — ${DAYS.length} day(s), ${TOTAL_EX} exercises, storageKey=${STORAGE_KEY}\n`);

  await groupStructure();
  await groupPreview();
  await groupHeatMaps();
  await groupLogging();
  await groupUnits();
  await groupHistory();
  await groupResponsive();
  await groupPerf();

  group('diagnostics');
  record('I1', 'Zero console errors', consoleErrors.length === 0, consoleErrors.slice(0, 3).map((c) => `${c.label}: ${c.text}`).join(' | ') || 'none');
  record('I2', 'Zero uncaught page errors', pageErrors.length === 0, pageErrors.slice(0, 3).map((c) => c.text).join(' | ') || 'none');
  record('I3', 'Zero failed network requests (fonts or otherwise)', requestFailures.length === 0, requestFailures.slice(0, 3).map((c) => `${c.label}: ${c.url} (${c.error})`).join(' | ') || 'none');
  record('I4', 'No unexpected external requests beyond Google Fonts', externalRequests.size === 0, Array.from(externalRequests).slice(0, 4).join(' | ') || 'none');
} catch (err) {
  record('FATAL', 'QA runner completed without crashing', false, String(err && err.stack ? err.stack : err).slice(0, 600));
  console.error(err);
} finally {
  if (browser) await browser.close().catch(() => {});
}

const failed = results.filter((r) => r.status === 'fail');
const summary = {
  artifact: HTML_PATH,
  config: CONFIG_PATH,
  generatedAt: new Date().toISOString(),
  startedAt,
  storageKey: STORAGE_KEY,
  days: DAYS.map((d) => ({ id: d.id, exercises: d.sections.reduce((n, s) => n + s.exercises.length, 0), sections: d.sections.map((s) => `${s.id}=${s.exercises.length}`) })),
  totalExercises: TOTAL_EX,
  totals: { tests: results.length, passed: results.length - failed.length, failed: failed.length },
  results,
  metrics,
  diagnostics: { consoleErrors, pageErrors, requestFailures, externalRequests: Array.from(externalRequests) },
};
const outJson = path.join(OUT_DIR, 'qa-results.json');
fs.writeFileSync(outJson, JSON.stringify(summary, null, 2));

console.log(`\n${'='.repeat(64)}`);
console.log(`QA ${failed.length === 0 ? 'PASSED' : 'FAILED'}: ${summary.totals.passed}/${summary.totals.tests} tests passed, ${failed.length} failed`);
if (failed.length) for (const f of failed) console.log(`  FAIL ${f.id} ${f.name} — ${f.detail}`);
console.log(`Results: ${outJson}`);
console.log(`Screenshots: ${OUT_DIR}`);
process.exit(failed.length === 0 ? 0 : 1);
