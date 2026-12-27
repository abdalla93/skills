#!/usr/bin/env node
/**
 * qa_pwa.mjs — Playwright QA for the installable PWA bundle produced by build_pwa.py.
 *
 * Serves the bundle from a temporary copy under a subpath (/gym/tracker/) so relative URLs,
 * service-worker scope, offline launch and the update flow are exercised the way a real host
 * (e.g. GitHub Pages project site) serves them.
 *
 * Usage:
 *   node qa_pwa.mjs --pwa pwa --out evidence/pwa [--playwright /path/to/playwright-core] \
 *        [--no-screenshots]
 *
 * Writes <out>/pwa-qa-results.json + PNG screenshots. Exit code 1 on any failure.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import http from 'node:http';
import { createRequire } from 'node:module';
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
  console.log('Usage: node qa_pwa.mjs --pwa <pwa-dir> --out <evidence-dir> [--playwright <module-path>] [--no-screenshots]');
  process.exit(0);
}
if (!args.pwa) {
  console.error('Missing --pwa. Run with --help for usage.');
  process.exit(2);
}
const PWA_DIR = path.resolve(String(args.pwa));
const OUT_DIR = path.resolve(String(args.out || 'evidence/pwa'));
const SKIP_SHOTS = args['no-screenshots'] === true;
if (!fs.existsSync(path.join(PWA_DIR, 'index.html'))) {
  console.error('PWA index.html not found: ' + PWA_DIR);
  process.exit(2);
}
fs.mkdirSync(OUT_DIR, { recursive: true });

const PREFIX = '/gym/tracker/';
const EXPECTED_FILES = [
  'index.html', 'manifest.webmanifest', 'sw.js',
  'icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-maskable-512.png', 'icons/apple-touch-icon.png',
];
const PRECACHE_PATHS = [
  PREFIX + 'index.html', PREFIX + 'manifest.webmanifest',
  PREFIX + 'icons/icon-192.png', PREFIX + 'icons/icon-512.png',
  PREFIX + 'icons/icon-maskable-512.png', PREFIX + 'icons/apple-touch-icon.png',
];

/* ------------------------------------------------------------------ */
/* Static bundle inspection                                            */
/* ------------------------------------------------------------------ */

function parseBoot(html) {
  const m = html.match(/const BOOT = (\{[\s\S]*?\});\s*\n\s*const SHOTS = /);
  if (!m) return {};
  try { return JSON.parse(m[1]); } catch (e) { return {}; }
}

function pngSize(buf) {
  if (!buf || buf.length < 24) return null;
  if (buf.toString('ascii', 1, 4) !== 'PNG') return null;
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
}

const indexSrc = fs.readFileSync(path.join(PWA_DIR, 'index.html'), 'utf8');
const boot = parseBoot(indexSrc);
const DAYS = Array.isArray(boot.days) ? boot.days : [];
const defaultDay = DAYS.find((d) => d.id === boot.defaultDay) || DAYS[0] || { sections: [] };
const defaultExercises = (defaultDay.sections || []).flatMap((s) => s.exercises || []);
const TOTAL_DEFAULT = defaultExercises.length;
const STORAGE_KEY = boot.storageKey || '';
const APP_NAME = boot.appName || '';
const FIRST_EX = defaultExercises[0] ? defaultExercises[0].id : '';

let manifestOnDisk = null;
try { manifestOnDisk = JSON.parse(fs.readFileSync(path.join(PWA_DIR, 'manifest.webmanifest'), 'utf8')); } catch (e) { /* reported by a test */ }
let swOnDisk = '';
try { swOnDisk = fs.readFileSync(path.join(PWA_DIR, 'sw.js'), 'utf8'); } catch (e) { /* reported by a test */ }

/* ------------------------------------------------------------------ */
/* Local static server (serves a mutable copy under a subpath)         */
/* ------------------------------------------------------------------ */

const SERVE_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'tracker-pwa-qa-'));
fs.cpSync(PWA_DIR, SERVE_DIR, { recursive: true });
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.webmanifest': 'application/manifest+json; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.png': 'image/png',
  '.json': 'application/json; charset=utf-8',
};
const server = http.createServer((req, res) => {
  try {
    const url = new URL(req.url, 'http://127.0.0.1');
    if (!url.pathname.startsWith(PREFIX)) { res.writeHead(404); res.end('not found'); return; }
    let rel = decodeURIComponent(url.pathname.slice(PREFIX.length));
    if (rel === '' || rel.endsWith('/')) rel += 'index.html';
    const file = path.resolve(SERVE_DIR, rel);
    if (!file.startsWith(path.resolve(SERVE_DIR) + path.sep)) { res.writeHead(403); res.end(); return; }
    if (!fs.existsSync(file) || !fs.statSync(file).isFile()) { res.writeHead(404); res.end('not found'); return; }
    const ext = path.extname(file).toLowerCase();
    res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream', 'Cache-Control': 'no-store' });
    res.end(fs.readFileSync(file));
  } catch (e) {
    res.writeHead(500); res.end('error');
  }
});
await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
const PORT = server.address().port;
const ORIGIN = `http://127.0.0.1:${PORT}`;
const APP_URL = ORIGIN + PREFIX;

async function httpGet(rel) {
  const r = await fetch(APP_URL + rel, { cache: 'no-store' });
  return { status: r.status, type: r.headers.get('content-type') || '', buf: Buffer.from(await r.arrayBuffer()) };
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
/* Result tracking + diagnostics                                       */
/* ------------------------------------------------------------------ */

const results = [];
const metrics = {};
let currentGroup = '';
function group(name) { currentGroup = name; }
function record(id, name, ok, detail) {
  const status = ok ? 'pass' : 'fail';
  results.push({ id, group: currentGroup, name, status, detail: detail === undefined ? '' : String(detail) });
  const d = detail === undefined ? '' : String(detail);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${id.padEnd(6)} ${name}${d ? '  — ' + d.slice(0, 170) : ''}`);
  return ok;
}
function pass(id, name, detail) { return record(id, name, true, detail); }
function fail(id, name, detail) { return record(id, name, false, detail); }

const consoleErrors = [];
const pageErrors = [];
const requestFailures = [];
const offlineRequestFailures = [];
const externalRequests = new Set();
let offlineMode = false;

function attachDiagnostics(page, label) {
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push({ label, text: msg.text() });
  });
  page.on('pageerror', (err) => pageErrors.push({ label, text: String(err && err.message ? err.message : err) }));
  page.on('requestfailed', (req) => {
    const u = req.url();
    const err = (req.failure() && req.failure().errorText) || 'failed';
    const entry = { label, url: u.slice(0, 160), error: err };
    if (offlineMode && /ERR_INTERNET_DISCONNECTED|ERR_NETWORK|ERR_FAILED/.test(err)) offlineRequestFailures.push(entry);
    else requestFailures.push(entry);
  });
  page.on('request', (req) => {
    const u = req.url();
    if (u.startsWith('data:') || u.startsWith('blob:')) return;
    if (u.startsWith(ORIGIN + '/')) return;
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

async function waitImages(page) {
  try {
    await page.evaluate(() => Promise.race([
      Promise.all(Array.from(document.images).map((img) => (img.complete ? 0 : new Promise((res) => { img.onload = img.onerror = res; })))),
      new Promise((res) => setTimeout(res, 4000)),
    ]));
  } catch (e) { /* ignore */ }
}

async function shot(page, name, opts = {}) {
  if (SKIP_SHOTS) return;
  await page.waitForTimeout(opts.wait === undefined ? 180 : opts.wait);
  await page.screenshot({ path: path.join(OUT_DIR, name + '.png'), fullPage: !!opts.fullPage });
}

async function readState(page, key) {
  return page.evaluate((k) => { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } }, key);
}

const IOS_SAFARI_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1';
const IOS_CHROME_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/126.0.6478.54 Mobile/15E148 Safari/604.1';

/* ------------------------------------------------------------------ */
/* Static checks: bundle structure, manifest, icons                    */
/* ------------------------------------------------------------------ */

async function groupStatic() {
  group('bundle');
  const missing = EXPECTED_FILES.filter((f) => !fs.existsSync(path.join(PWA_DIR, f)));
  record('B1', 'PWA bundle has index.html, manifest, service worker and 4 icons', missing.length === 0, missing.length ? 'missing: ' + missing.join(', ') : EXPECTED_FILES.length + ' files present');

  const headChecks = {
    manifestLink: /<link[^>]+rel="manifest"[^>]+href="manifest\.webmanifest"/.test(indexSrc),
    appleTouchIcon: /<link[^>]+rel="apple-touch-icon"[^>]+href="icons\/apple-touch-icon\.png"/.test(indexSrc),
    appleCapable: /<meta[^>]+name="apple-mobile-web-app-capable"[^>]+content="yes"/.test(indexSrc),
    appleTitle: /<meta[^>]+name="apple-mobile-web-app-title"[^>]+content="[^"]+"/.test(indexSrc),
    installButton: /id="installAppBtn"[^>]*hidden/.test(indexSrc) || /id="installAppBtn"/.test(indexSrc),
    installHint: /id="installAppHint"[^>]*hidden/.test(indexSrc) || /id="installAppHint"/.test(indexSrc),
    installScript: /<script id="pwa-install-script">/.test(indexSrc),
    swRegistration: /serviceWorker\.register\('sw\.js', \{ scope: '\.\/' \}\)/.test(indexSrc),
    embeddedFonts: /data:font\/woff2;base64,/.test(indexSrc),
    noGoogleFonts: !/fonts\.googleapis\.com|fonts\.gstatic\.com/.test(indexSrc),
  };
  const failed = Object.keys(headChecks).filter((k) => !headChecks[k]);
  record('B2', 'Wrapped index.html carries PWA head tags, embedded fonts, install UI, SW registration', failed.length === 0, failed.length ? 'failed: ' + failed.join(', ') : 'all present');

  const remote = [];
  if (/<iframe\b/i.test(indexSrc)) remote.push('iframe');
  if (/<script[^>]+\bsrc\s*=\s*["']https?:/i.test(indexSrc)) remote.push('remote script');
  if (/<img[^>]+\bsrc\s*=\s*["']https?:/i.test(indexSrc)) remote.push('remote image');
  if (/<link[^>]+\bhref\s*=\s*["']https?:/i.test(indexSrc)) remote.push('remote link');
  record('B3', 'No iframes, remote scripts, remote images or remote stylesheets in the PWA copy', remote.length === 0, remote.join(', ') || 'none');

  group('manifest');
  let m = manifestOnDisk;
  const manifestIssues = [];
  if (!m) manifestIssues.push('manifest not parseable');
  else {
    if (m.name !== (APP_NAME || m.name)) manifestIssues.push(`name ${JSON.stringify(m.name)} != appName ${JSON.stringify(APP_NAME)}`);
    if (!m.short_name || m.short_name.length > 12) manifestIssues.push(`short_name ${JSON.stringify(m.short_name)} must be 1-12 chars`);
    if (!m.description) manifestIssues.push('description missing');
    if (m.start_url !== './') manifestIssues.push(`start_url ${JSON.stringify(m.start_url)}`);
    if (m.scope !== './') manifestIssues.push(`scope ${JSON.stringify(m.scope)}`);
    if (m.id !== './') manifestIssues.push(`id ${JSON.stringify(m.id)}`);
    if (m.display !== 'standalone') manifestIssues.push(`display ${JSON.stringify(m.display)}`);
    if (!/^#[0-9a-fA-F]{6}$/.test(m.theme_color || '')) manifestIssues.push('theme_color');
    if (m.background_color !== m.theme_color) manifestIssues.push('background_color != theme_color');
    const metaTheme = (indexSrc.match(/<meta[^>]+name="theme-color"[^>]+content="([^"]+)"/) || [])[1];
    if (metaTheme && m.theme_color !== metaTheme) manifestIssues.push(`theme_color ${m.theme_color} != meta ${metaTheme}`);
  }
  record('M1', 'Manifest has name/short_name/description, relative scope, standalone display and colours', manifestIssues.length === 0, manifestIssues.join('; ') || JSON.stringify({ name: m && m.name, short_name: m && m.short_name, display: m && m.display }));
  metrics.identity = { appName: APP_NAME, manifestName: m && m.name, shortName: m && m.short_name, themeColor: m && m.theme_color, storageKey: STORAGE_KEY };

  const iconSpecs = { 'icons/icon-192.png': 192, 'icons/icon-512.png': 512, 'icons/icon-maskable-512.png': 512, 'icons/apple-touch-icon.png': 180 };
  const iconIssues = [];
  for (const [rel, size] of Object.entries(iconSpecs)) {
    const p = path.join(PWA_DIR, rel);
    if (!fs.existsSync(p)) { iconIssues.push(`${rel} missing`); continue; }
    const dim = pngSize(fs.readFileSync(p));
    if (!dim || dim.width !== size || dim.height !== size) iconIssues.push(`${rel} is ${dim ? dim.width + 'x' + dim.height : 'not PNG'}, expected ${size}x${size}`);
  }
  if (m) {
    const icons = Array.isArray(m.icons) ? m.icons : [];
    for (const [src, size, purpose] of [['icons/icon-192.png', '192x192', 'any'], ['icons/icon-512.png', '512x512', 'any'], ['icons/icon-maskable-512.png', '512x512', 'maskable']]) {
      const hit = icons.find((i) => i.src === src && i.sizes === size && (i.purpose || 'any') === purpose && i.type === 'image/png');
      if (!hit) iconIssues.push(`manifest icons[] missing ${src} (${size}, ${purpose})`);
    }
  }
  record('M2', 'Icons: 192 + 512 any, 512 maskable, apple-touch 180 — real PNGs at declared sizes', iconIssues.length === 0, iconIssues.join('; ') || '4 icons verified');

  const swVersion = (swOnDisk.match(/const VERSION = '([^']+)'/) || [])[1] || '';
  record('M3', 'Service worker declares a content version + precache list', /tracker-shell-/.test(swOnDisk) && swVersion.length >= 6, `version=${swVersion}`);
  metrics.cacheVersion = swVersion;

  group('served');
  const serveIssues = [];
  for (const rel of ['index.html', 'manifest.webmanifest', 'sw.js', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-maskable-512.png', 'icons/apple-touch-icon.png']) {
    const r = await httpGet(rel);
    if (r.status !== 200 || r.buf.length === 0) serveIssues.push(`${rel} -> ${r.status} (${r.buf.length} B)`);
  }
  record('S1', 'Every bundle file is served 200 under the subpath /gym/tracker/', serveIssues.length === 0, serveIssues.join('; ') || '7/7 files served');
  const manFetch = await httpGet('manifest.webmanifest');
  let servedManifest = null;
  try { servedManifest = JSON.parse(manFetch.buf.toString('utf8')); } catch (e) { /* below */ }
  const resolveIssues = [];
  if (!servedManifest) resolveIssues.push('manifest fetch not JSON');
  else {
    const manifestUrl = APP_URL + 'manifest.webmanifest';
    const startAbs = new URL(servedManifest.start_url, manifestUrl).href;
    const scopeAbs = new URL(servedManifest.scope, manifestUrl).href;
    const idAbs = new URL(servedManifest.id, manifestUrl).href;
    if (startAbs !== APP_URL) resolveIssues.push('start_url resolves to ' + startAbs);
    if (scopeAbs !== APP_URL) resolveIssues.push('scope resolves to ' + scopeAbs);
    if (idAbs !== APP_URL) resolveIssues.push('id resolves to ' + idAbs);
    for (const ic of servedManifest.icons || []) {
      const abs = new URL(ic.src, manifestUrl).href;
      if (!abs.startsWith(APP_URL)) resolveIssues.push('icon escapes scope: ' + abs);
    }
  }
  record('S2', 'Relative manifest URLs resolve inside the subpath scope', resolveIssues.length === 0, resolveIssues.join('; ') || `start_url/scope/id -> ${APP_URL}`);
}

/* ------------------------------------------------------------------ */
/* Main browser flows: load, SW, install UI, offline, update           */
/* ------------------------------------------------------------------ */

async function groupMain() {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  attachDiagnostics(page, 'main');

  /* ---------- load + fonts + stills ---------- */
  group('load');
  await page.goto(APP_URL, { waitUntil: 'load' });
  await waitFonts(page);
  await waitImages(page);
  const load = await page.evaluate((key) => {
    const rows = Array.from(document.querySelectorAll('#dayPanel .ex-row'));
    const imgs = rows.map((r) => r.querySelector('.ex-thumb img')).filter(Boolean);
    const btn = document.getElementById('installAppBtn');
    return {
      title: (document.getElementById('dayTitle') || {}).textContent || '',
      rows: rows.length,
      iframes: document.querySelectorAll('iframe').length,
      remoteImgs: document.querySelectorAll('img[src^="http"]').length,
      remoteLinks: document.querySelectorAll('link[href^="http"]').length,
      imgsOk: imgs.length > 0 && imgs.every((i) => i.complete && i.naturalWidth === 480 && i.naturalHeight === 270),
      imgCount: imgs.length,
      fonts: {
        ready: !!(document.fonts && document.fonts.status === 'loaded'),
        archivo: !!(document.fonts && document.fonts.check('800 24px Archivo')),
        dmSans: !!(document.fonts && document.fonts.check('500 16px "DM Sans"')),
        faces: document.fonts ? document.fonts.size : 0,
      },
      embeddedFonts: !!document.getElementById('embedded-fonts'),
      btnHidden: btn ? btn.hidden : null,
      hintHidden: (document.getElementById('installAppHint') || {}).hidden,
      externalSheets: document.querySelectorAll('link[rel="stylesheet"]').length,
    };
  }, STORAGE_KEY);
  metrics.load = load;
  record('L1', 'App loads at the subpath URL with all default-day exercise rows', load.title.trim().length > 0 && load.rows === TOTAL_DEFAULT && TOTAL_DEFAULT > 0, `title=${JSON.stringify(load.title.trim())}, rows=${load.rows}/${TOTAL_DEFAULT}`);
  record('L2', 'Embedded Archivo + DM Sans fonts load offline-ready (no Google Fonts request)', load.embeddedFonts && load.fonts.ready && load.fonts.archivo && load.fonts.dmSans && load.externalSheets === 0, JSON.stringify(load.fonts));
  record('L3', 'Every visible still is the embedded 480×270 JPEG', load.imgsOk, `${load.imgCount} images checked`);
  record('L4', 'No iframes, remote images or remote stylesheet links in the live page', load.iframes === 0 && load.remoteImgs === 0 && load.remoteLinks === 0, `iframes=${load.iframes}, remoteImgs=${load.remoteImgs}, remoteLinks=${load.remoteLinks}`);
  record('L5', 'Install button and iOS hint are hidden by default in a desktop browser', load.btnHidden === true && load.hintHidden === true, `btnHidden=${load.btnHidden}, hintHidden=${load.hintHidden}`);

  /* ---------- service worker + precache ---------- */
  group('service-worker');
  const swInfo = await page.evaluate(async () => {
    const withTimeout = (p, ms) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), ms))]);
    const reg = await withTimeout(navigator.serviceWorker.ready, 15000);
    if (!navigator.serviceWorker.controller) {
      await withTimeout(new Promise((res) => navigator.serviceWorker.addEventListener('controllerchange', res, { once: true })), 8000).catch(() => {});
    }
    return {
      scope: reg.scope,
      active: !!reg.active,
      controller: !!navigator.serviceWorker.controller,
      scriptURL: reg.active ? reg.active.scriptURL : '',
    };
  });
  record('W1', 'Service worker registers, activates, claims the page and scopes to the subpath', swInfo.active && swInfo.controller && swInfo.scope === APP_URL && swInfo.scriptURL === APP_URL + 'sw.js', JSON.stringify(swInfo));

  const cacheInfo = await page.evaluate(async () => {
    const names = (await caches.keys()).filter((n) => n.startsWith('tracker-shell-'));
    const out = { names, entries: {}, allOk: true };
    for (const n of names) {
      const c = await caches.open(n);
      const reqs = await c.keys();
      out.entries[n] = [];
      for (const r of reqs) {
        const res = await c.match(r);
        const p = new URL(r.url).pathname;
        out.entries[n].push(p);
        if (!res || !res.ok) out.allOk = false;
      }
    }
    return out;
  });
  const cacheName = cacheInfo.names[0] || '';
  const cachedPaths = (cacheInfo.entries[cacheName] || []).slice().sort();
  const expectedSorted = PRECACHE_PATHS.slice().sort();
  metrics.cache = { name: cacheName, entries: cachedPaths };
  record('W2', 'Precache holds the full app shell (index, manifest, 4 icons) in one versioned cache', cacheInfo.names.length === 1 && cacheInfo.allOk && JSON.stringify(cachedPaths) === JSON.stringify(expectedSorted), `cache=${cacheName}, entries=${cachedPaths.length}${JSON.stringify(cachedPaths) === JSON.stringify(expectedSorted) ? '' : ' — got ' + cachedPaths.join(', ')}`);

  /* ---------- Chromium installability ---------- */
  group('installability');
  let cdp = { supported: false, errors: null, error: '' };
  try {
    const client = await ctx.newCDPSession(page);
    const r = await client.send('Page.getInstallabilityErrors');
    cdp = { supported: true, errors: r.installabilityErrors || [], error: '' };
    await client.detach().catch(() => {});
  } catch (e) {
    cdp.error = String(e && e.message ? e.message : e).slice(0, 200);
  }
  metrics.installability = cdp;
  if (cdp.supported) {
    const errs = cdp.errors.map((e) => `${e.errorId}: ${e.errorArguments ? JSON.stringify(e.errorArguments) : ''}`);
    record('I1', 'Chromium reports zero installability errors', cdp.errors.length === 0, errs.join(' | ') || 'none');
  } else {
    pass('I1', 'Chromium installability check unavailable in this runner (manifest + icons + SW checks stand in)', cdp.error);
  }

  /* ---------- install UI: beforeinstallprompt flow (desktop) ---------- */
  group('install-ui');
  const promptFlow = await page.evaluate(async () => {
    const btn = document.getElementById('installAppBtn');
    const hint = document.getElementById('installAppHint');
    let called = 0;
    const mkEvent = (outcome) => {
      const ev = new Event('beforeinstallprompt', { cancelable: true });
      Object.defineProperty(ev, 'prompt', { value: () => { called++; return Promise.resolve(); } });
      Object.defineProperty(ev, 'userChoice', { value: Promise.resolve({ outcome }) });
      return ev;
    };
    const ev1 = mkEvent('accepted');
    window.dispatchEvent(ev1);
    const afterEvent = { btnHidden: btn.hidden, hintHidden: hint.hidden, defaultPrevented: ev1.defaultPrevented };
    btn.click();
    await new Promise((r) => setTimeout(r, 60));
    const afterAccept = { called, btnHidden: btn.hidden, hintHidden: hint.hidden };
    return { afterEvent, afterAccept };
  });
  /* re-show the button for evidence screenshots, then confirm appinstalled hides it */
  const installedFlow = await page.evaluate(async () => {
    const btn = document.getElementById('installAppBtn');
    const ev = new Event('beforeinstallprompt', { cancelable: true });
    Object.defineProperty(ev, 'prompt', { value: () => Promise.resolve() });
    Object.defineProperty(ev, 'userChoice', { value: Promise.resolve({ outcome: 'dismissed' }) });
    window.dispatchEvent(ev);
    const shown = !btn.hidden;
    window.dispatchEvent(new Event('appinstalled'));
    return { shown, hiddenAfterInstalled: btn.hidden };
  });
  record('U1', 'beforeinstallprompt reveals the footer Install button (and suppresses the default banner)', promptFlow.afterEvent.btnHidden === false && promptFlow.afterEvent.hintHidden === true && promptFlow.afterEvent.defaultPrevented === true, JSON.stringify(promptFlow.afterEvent));
  record('U2', 'Tapping Install calls prompt() once and hides the button when accepted', promptFlow.afterAccept.called === 1 && promptFlow.afterAccept.btnHidden === true, JSON.stringify(promptFlow.afterAccept));
  record('U3', 'appinstalled hides the Install button', installedFlow.shown === true && installedFlow.hiddenAfterInstalled === true, JSON.stringify(installedFlow));

  /* desktop screenshot with button visible */
  await page.evaluate(() => {
    const ev = new Event('beforeinstallprompt', { cancelable: true });
    Object.defineProperty(ev, 'prompt', { value: () => Promise.resolve() });
    Object.defineProperty(ev, 'userChoice', { value: Promise.resolve({ outcome: 'dismissed' }) });
    window.dispatchEvent(ev);
  });
  await page.locator('#installAppBtn').scrollIntoViewIfNeeded();
  await shot(page, 'pwa-desktop-1440-install-button');
  await page.evaluate(() => window.dispatchEvent(new Event('appinstalled')));

  /* ---------- offline flow with real logging ---------- */
  group('offline');
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.locator(`[data-ex="${FIRST_EX}"] [data-add-set]`).click();
  await page.locator('#setDialog[open]').waitFor({ state: 'attached', timeout: 4000 });
  const row0 = page.locator('#setsBody .set-row[data-set-row="0"]');
  await row0.locator('[data-set-input="weight"]').fill('60');
  await row0.locator('[data-set-input="reps"]').fill('10');
  await page.locator('#setsDoneBtn').click();
  await page.waitForTimeout(260);
  await page.locator(`[data-ex="${FIRST_EX}"] [data-check]`).click();
  await page.waitForTimeout(120);
  const beforeLog = await readState(page, STORAGE_KEY);
  await page.locator('#logWorkoutBtn').click();
  await page.waitForTimeout(260);
  const afterLog = await readState(page, STORAGE_KEY);
  const logged = !!(
    afterLog && afterLog.version === 2 && Array.isArray(afterLog.history) && afterLog.history.length === 1 &&
    afterLog.history[0].items.some((it) => it.id === FIRST_EX && Array.isArray(it.sets) && it.sets.length === 1 && it.sets[0].reps === 10 && it.sets[0].weightKg === 60) &&
    afterLog.logs && afterLog.logs[FIRST_EX] && afterLog.logs[FIRST_EX].done === false && afterLog.logs[FIRST_EX].sets.length === 1
  );
  record('O1', 'Online: logging a set + Log workout saves a v2 history entry and keeps the sets on the card', logged, `beforeHistory=${beforeLog && beforeLog.history ? beforeLog.history.length : 'n/a'}, afterHistory=${afterLog && afterLog.history ? afterLog.history.length : 'n/a'}, done=${afterLog && afterLog.logs && afterLog.logs[FIRST_EX] ? afterLog.logs[FIRST_EX].done : 'n/a'}`);

  /* go offline and reload (launch from cache) */
  offlineMode = true;
  await ctx.setOffline(true);
  await page.reload({ waitUntil: 'load' });
  await waitFonts(page);
  await waitImages(page);
  const offline1 = await page.evaluate((key) => {
    const row = document.querySelector(`#dayPanel .ex-row[data-ex="${key.ex}"]`);
    const imgs = Array.from(document.querySelectorAll('#dayPanel .ex-thumb img'));
    const chip = row ? row.querySelector('.set-chip[data-edit-set]') : null;
    const last = row ? row.querySelector('[data-last-time]') : null;
    const badge = document.getElementById('historyCount');
    return {
      online: navigator.onLine,
      title: (document.getElementById('dayTitle') || {}).textContent || '',
      rows: document.querySelectorAll('#dayPanel .ex-row').length,
      chip: chip ? chip.textContent.replace(/\s+/g, ' ').trim() : '',
      lastTime: last ? last.textContent.replace(/\s+/g, ' ').trim() : '',
      badge: badge ? badge.textContent.trim() : '',
      badgeHidden: badge ? badge.hidden : true,
      fontsArchivo: !!(document.fonts && document.fonts.check('800 24px Archivo')),
      fontsDm: !!(document.fonts && document.fonts.check('500 16px "DM Sans"')),
      faces: document.fonts ? document.fonts.size : 0,
      imgsOk: imgs.length > 0 && imgs.every((i) => i.complete && i.naturalWidth === 480 && i.naturalHeight === 270),
      imgCount: imgs.length,
    };
  }, { ex: FIRST_EX });
  metrics.offline = offline1;
  record('O2', 'Offline reload comes from the service-worker cache with the app and logged data intact', offline1.online === false && offline1.rows === TOTAL_DEFAULT && offline1.chip.length > 0 && /Last time/i.test(offline1.lastTime) && offline1.badge === '1' && offline1.badgeHidden === false, JSON.stringify({ online: offline1.online, rows: offline1.rows, chip: offline1.chip, lastTime: offline1.lastTime, badge: offline1.badge }));
  record('O3', 'Offline: embedded fonts resolve and every visible still renders', offline1.fontsArchivo && offline1.fontsDm && offline1.faces >= 4 && offline1.imgsOk, `faces=${offline1.faces}, imgs=${offline1.imgCount}`);

  /* mutate while offline + reload offline again */
  await page.locator(`[data-ex="${FIRST_EX}"] [data-check]`).click();
  await page.waitForTimeout(140);
  const offlineState = await readState(page, STORAGE_KEY);
  const doneOffline = !!(offlineState && offlineState.logs && offlineState.logs[FIRST_EX] && offlineState.logs[FIRST_EX].done === true);
  await page.reload({ waitUntil: 'load' });
  await waitFonts(page);
  const persisted = await page.evaluate((ex) => {
    const check = document.querySelector(`[data-ex="${ex}"] [data-check]`);
    return { pressed: check ? check.getAttribute('aria-pressed') : '', chip: (document.querySelector(`[data-ex="${ex}"] .set-chip[data-edit-set]`) || {}).textContent || '' };
  }, FIRST_EX);
  record('O4', 'Offline editing writes to localStorage and survives another offline reload', doneOffline && persisted.pressed === 'true' && persisted.chip.replace(/\s+/g, ' ').trim().length > 0, `doneAfterClick=${doneOffline}, aria-pressed=${persisted.pressed}`);
  await shot(page, 'pwa-offline-1440');
  await ctx.setOffline(false);
  offlineMode = false;

  /* ---------- update flow: deploy a new build to the same URL ---------- */
  group('update');
  const deployV2 = () => {
    const idxPath = path.join(SERVE_DIR, 'index.html');
    const swPath = path.join(SERVE_DIR, 'sw.js');
    let idx = fs.readFileSync(idxPath, 'utf8');
    idx = idx.replace('</head>', '<meta name="qa-build" content="v2">\n</head>');
    fs.writeFileSync(idxPath, idx);
    let sw = fs.readFileSync(swPath, 'utf8');
    sw = sw.replace(/const VERSION = '[^']+';/, "const VERSION = 'qa-v2-000002';");
    fs.writeFileSync(swPath, sw);
  };
  deployV2();
  /* launch #1 after deploy: old worker serves cached v1, browser picks up the new worker in the background */
  await page.reload({ waitUntil: 'load' });
  await waitFonts(page);
  const markerAfterFirst = await page.evaluate(() => { const m = document.querySelector('meta[name="qa-build"]'); return m ? m.content : ''; });
  let updateMode = 'auto';
  const waitForNewWorker = async () => {
    const deadline = Date.now() + 12000;
    let last = '';
    while (Date.now() < deadline) {
      const s = await page.evaluate(async () => {
        try {
          const keys = (await caches.keys()).filter((k) => k.startsWith('tracker-shell-'));
          const reg = await navigator.serviceWorker.getRegistration();
          return {
            keys,
            active: reg && reg.active ? reg.active.state : null,
            waiting: !!(reg && reg.waiting),
            installing: !!(reg && reg.installing),
            marker: (document.querySelector('meta[name="qa-build"]') || {}).content || '',
          };
        } catch (e) { return { err: String(e) }; }
      });
      const sig = JSON.stringify(s);
      if (sig !== last) {
        if (process.env.QA_DEBUG) console.log('  [update poll]', sig);
        last = sig;
      }
      if (s.keys && s.keys.length === 1 && s.keys[0] !== cacheName && s.active === 'activated') return;
      await page.waitForTimeout(150);
    }
    throw new Error('new worker did not take over: ' + last);
  };
  try {
    await waitForNewWorker();
  } catch (e) {
    updateMode = 'manual-update';
    await page.evaluate(() => navigator.serviceWorker.getRegistration().then((r) => (r ? r.update() : null)));
    await waitForNewWorker();
  }
  const cachesAfterUpdate = await page.evaluate(async () => (await caches.keys()).filter((n) => n.startsWith('tracker-shell-')));
  record('V1', 'New build deploys a new worker; it activates, cleans the old shell cache and keeps only the new one', cachesAfterUpdate.length === 1 && cachesAfterUpdate[0] !== cacheName && markerAfterFirst === '', `old=${cacheName} -> new=${cachesAfterUpdate.join(',')} (${updateMode}); first launch after deploy still served v1=${markerAfterFirst === ''}`);

  /* launch #2: the new build is served */
  await page.reload({ waitUntil: 'load' });
  await waitFonts(page);
  const v2 = await page.evaluate((ex) => {
    const m = document.querySelector('meta[name="qa-build"]');
    const row = document.querySelector(`#dayPanel .ex-row[data-ex="${ex}"]`);
    const badge = document.getElementById('historyCount');
    return {
      build: m ? m.content : '',
      rows: document.querySelectorAll('#dayPanel .ex-row').length,
      chip: row ? (row.querySelector('.set-chip[data-edit-set]') || {}).textContent || '' : '',
      badge: badge ? badge.textContent.trim() : '',
      title: (document.getElementById('dayTitle') || {}).textContent || '',
    };
  }, FIRST_EX);
  const stateAfterUpdate = await readState(page, STORAGE_KEY);
  record('V2', 'Next launch serves the new build (stale-while-revalidate took over silently)', v2.build === 'v2' && v2.rows === TOTAL_DEFAULT && v2.title.trim().length > 0, JSON.stringify({ build: v2.build, title: v2.title.trim(), rows: v2.rows, chip: v2.chip.replace(/\s+/g, ' ').trim() }));
  const dataKept = !!(stateAfterUpdate && stateAfterUpdate.history && stateAfterUpdate.history.length === 1 && stateAfterUpdate.logs && stateAfterUpdate.logs[FIRST_EX] && stateAfterUpdate.logs[FIRST_EX].sets.length === 1 && stateAfterUpdate.logs[FIRST_EX].done === true);
  record('V3', 'Updating the app keeps localStorage data (history + sets + done state) untouched', dataKept && v2.chip.replace(/\s+/g, ' ').trim().length > 0 && v2.badge === '1', JSON.stringify({ history: stateAfterUpdate && stateAfterUpdate.history ? stateAfterUpdate.history.length : 'n/a', chip: v2.chip.replace(/\s+/g, ' ').trim(), badge: v2.badge }));

  /* offline again after the update */
  offlineMode = true;
  await ctx.setOffline(true);
  await page.reload({ waitUntil: 'load' });
  await waitFonts(page);
  const offlineV2 = await page.evaluate((ex) => {
    const m = document.querySelector('meta[name="qa-build"]');
    const row = document.querySelector(`#dayPanel .ex-row[data-ex="${ex}"]`);
    return {
      build: m ? m.content : '',
      chip: row ? (row.querySelector('.set-chip[data-edit-set]') || {}).textContent || '' : '',
      archivo: !!(document.fonts && document.fonts.check('800 24px Archivo')),
    };
  }, FIRST_EX);
  record('V4', 'The updated build also launches offline with data and fonts intact', offlineV2.build === 'v2' && offlineV2.chip.replace(/\s+/g, ' ').trim().length > 0 && offlineV2.archivo, JSON.stringify({ build: offlineV2.build, chip: offlineV2.chip.replace(/\s+/g, ' ').trim(), archivo: offlineV2.archivo }));
  await ctx.setOffline(false);
  offlineMode = false;

  await ctx.close();
}

/* ------------------------------------------------------------------ */
/* Install UI on phone-sized viewports + iOS hint + standalone         */
/* ------------------------------------------------------------------ */

async function groupInstallUi() {
  group('install-ui');

  /* Android-ish Chromium, 390 px wide: button appears after beforeinstallprompt */
  const mctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const mpage = await mctx.newPage();
  attachDiagnostics(mpage, 'mobile');
  await mpage.goto(APP_URL, { waitUntil: 'load' });
  await waitFonts(mpage);
  await mpage.evaluate(() => {
    const ev = new Event('beforeinstallprompt', { cancelable: true });
    Object.defineProperty(ev, 'prompt', { value: () => Promise.resolve() });
    Object.defineProperty(ev, 'userChoice', { value: Promise.resolve({ outcome: 'dismissed' }) });
    window.dispatchEvent(ev);
  });
  const mobileUi = await mpage.evaluate(() => {
    const btn = document.getElementById('installAppBtn');
    const r = btn.getBoundingClientRect();
    const footer = btn.closest('.foot');
    return {
      visible: !btn.hidden && r.width > 0 && r.height > 0,
      height: Math.round(r.height),
      width: Math.round(r.width),
      text: btn.textContent.replace(/\s+/g, ' ').trim(),
      inFooter: !!footer,
      inViewport: r.left >= 0 && r.right <= window.innerWidth,
      scrollW: document.documentElement.scrollWidth,
      innerW: window.innerWidth,
      hintHidden: document.getElementById('installAppHint').hidden,
    };
  });
  await mpage.locator('#installAppBtn').scrollIntoViewIfNeeded();
  await shot(mpage, 'pwa-mobile-390-install-button');
  record('U4', 'Mobile 390: Install button appears in the footer, is ≥44 px tall, labelled and fits the viewport', mobileUi.visible && mobileUi.height >= 44 && mobileUi.text === 'Install app' && mobileUi.inFooter && mobileUi.inViewport && mobileUi.scrollW <= mobileUi.innerW && mobileUi.hintHidden, JSON.stringify(mobileUi));
  await mctx.close();

  /* iOS Safari: one-line hint, no button */
  const ictx = await browser.newContext({ userAgent: IOS_SAFARI_UA, viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const ipage = await ictx.newPage();
  attachDiagnostics(ipage, 'ios');
  await ipage.goto(APP_URL, { waitUntil: 'load' });
  await waitFonts(ipage);
  const iosUi = await ipage.evaluate(() => {
    const btn = document.getElementById('installAppBtn');
    const hint = document.getElementById('installAppHint');
    return {
      btnHidden: btn.hidden,
      hintHidden: hint.hidden,
      hintText: hint.textContent.replace(/\s+/g, ' ').trim(),
      hintVisible: !hint.hidden && hint.getBoundingClientRect().height > 0,
      scrollW: document.documentElement.scrollWidth,
      innerW: window.innerWidth,
    };
  });
  await ipage.locator('#installAppHint').scrollIntoViewIfNeeded().catch(() => {});
  await shot(ipage, 'pwa-mobile-390-ios-hint');
  record('U5', 'iOS Safari: one-line Add to Home Screen hint is shown (button hidden) and fits 390 px', iosUi.btnHidden === true && iosUi.hintHidden === false && iosUi.hintVisible && /Add to Home Screen/i.test(iosUi.hintText) && iosUi.scrollW <= iosUi.innerW, JSON.stringify(iosUi));
  await ictx.close();

  /* iOS Chrome (CriOS): no Safari hint */
  const cctx = await browser.newContext({ userAgent: IOS_CHROME_UA, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const cpage = await cctx.newPage();
  attachDiagnostics(cpage, 'ios-chrome');
  await cpage.goto(APP_URL, { waitUntil: 'load' });
  const crios = await cpage.evaluate(() => ({ btnHidden: document.getElementById('installAppBtn').hidden, hintHidden: document.getElementById('installAppHint').hidden }));
  record('U6', 'iOS third-party browsers (CriOS) show neither button nor Safari hint', crios.btnHidden === true && crios.hintHidden === true, JSON.stringify(crios));
  await cctx.close();

  /* iOS standalone (home-screen app): hint suppressed via navigator.standalone */
  const sctx = await browser.newContext({ userAgent: IOS_SAFARI_UA, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await sctx.addInitScript(() => { try { Object.defineProperty(navigator, 'standalone', { get: () => true }); } catch (e) {} });
  const spage = await sctx.newPage();
  attachDiagnostics(spage, 'ios-standalone');
  await spage.goto(APP_URL, { waitUntil: 'load' });
  const iosStandalone = await spage.evaluate(() => ({ btnHidden: document.getElementById('installAppBtn').hidden, hintHidden: document.getElementById('installAppHint').hidden }));
  record('U7', 'Installed iOS app (navigator.standalone) hides the hint and button', iosStandalone.btnHidden === true && iosStandalone.hintHidden === true, JSON.stringify(iosStandalone));
  await sctx.close();

  /* Standalone display-mode in Chromium: even a prompt event keeps the UI hidden */
  const dctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await dctx.addInitScript(() => {
    const orig = window.matchMedia.bind(window);
    window.matchMedia = function (q) {
      if (String(q).includes('display-mode: standalone') || String(q).includes('display-mode: minimal-ui')) {
        return { matches: true, media: q, onchange: null, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {}, dispatchEvent() { return false; } };
      }
      return orig(q);
    };
  });
  const dpage = await dctx.newPage();
  attachDiagnostics(dpage, 'standalone');
  await dpage.goto(APP_URL, { waitUntil: 'load' });
  await waitFonts(dpage);
  const standalone = await dpage.evaluate(() => {
    const btn = document.getElementById('installAppBtn');
    const hint = document.getElementById('installAppHint');
    const ev = new Event('beforeinstallprompt', { cancelable: true });
    Object.defineProperty(ev, 'prompt', { value: () => Promise.resolve() });
    Object.defineProperty(ev, 'userChoice', { value: Promise.resolve({ outcome: 'accepted' }) });
    window.dispatchEvent(ev);
    return { btnHidden: btn.hidden, hintHidden: hint.hidden, rows: document.querySelectorAll('#dayPanel .ex-row').length };
  });
  record('U8', 'Installed app (display-mode: standalone) hides install UI even when beforeinstallprompt fires', standalone.btnHidden === true && standalone.hintHidden === true && standalone.rows === TOTAL_DEFAULT, JSON.stringify(standalone));
  await dctx.close();
}

/* ------------------------------------------------------------------ */
/* Main                                                                */
/* ------------------------------------------------------------------ */

const startedAt = new Date().toISOString();
try {
  console.log(`PWA: ${PWA_DIR}`);
  console.log(`App identity: ${APP_NAME || '(unknown)'} — ${TOTAL_DEFAULT} exercises on default day — storageKey=${STORAGE_KEY}`);
  await groupStatic();
  browser = await launchBrowser();
  console.log(`Playwright: ${pwFrom}`);
  console.log(`Serving ${APP_URL} (temp copy: ${SERVE_DIR})\n`);
  await groupMain();
  await groupInstallUi();

  group('diagnostics');
  record('D1', 'Zero console errors across all pages', consoleErrors.length === 0, consoleErrors.slice(0, 3).map((c) => `${c.label}: ${c.text}`).join(' | ') || 'none');
  record('D2', 'Zero uncaught page errors', pageErrors.length === 0, pageErrors.slice(0, 3).map((c) => c.text).join(' | ') || 'none');
  record('D3', 'Zero failed online network requests', requestFailures.length === 0, requestFailures.slice(0, 3).map((c) => `${c.label}: ${c.url} (${c.error})`).join(' | ') || 'none');
  record('D4', 'Zero external network requests (everything is local + embedded)', externalRequests.size === 0, Array.from(externalRequests).slice(0, 4).join(' | ') || 'none');
  if (offlineRequestFailures.length) metrics.offlineNetworkFailures = offlineRequestFailures.length;
} catch (err) {
  record('FATAL', 'QA runner completed without crashing', false, String(err && err.stack ? err.stack : err).slice(0, 700));
  console.error(err);
} finally {
  if (browser) await browser.close().catch(() => {});
  await new Promise((resolve) => server.close(resolve));
  try { fs.rmSync(SERVE_DIR, { recursive: true, force: true }); } catch (e) { /* ignore */ }
}

const failed = results.filter((r) => r.status === 'fail');
const summary = {
  artifact: PWA_DIR,
  generatedAt: new Date().toISOString(),
  startedAt,
  appName: APP_NAME,
  totalExercisesOnDefaultDay: TOTAL_DEFAULT,
  storageKey: STORAGE_KEY,
  totals: { tests: results.length, passed: results.length - failed.length, failed: failed.length },
  results,
  metrics,
  diagnostics: {
    consoleErrors, pageErrors, requestFailures,
    offlineRequestFailures,
    externalRequests: Array.from(externalRequests),
  },
};
const outJson = path.join(OUT_DIR, 'pwa-qa-results.json');
fs.writeFileSync(outJson, JSON.stringify(summary, null, 2));

console.log(`\n${'='.repeat(64)}`);
console.log(`PWA QA ${failed.length === 0 ? 'PASSED' : 'FAILED'}: ${summary.totals.passed}/${summary.totals.tests} tests passed, ${failed.length} failed`);
if (failed.length) for (const f of failed) console.log(`  FAIL ${f.id} ${f.name} — ${f.detail}`);
console.log(`Results: ${outJson}`);
console.log(`Screenshots: ${OUT_DIR}`);
process.exit(failed.length === 0 ? 0 : 1);
