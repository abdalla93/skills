// Headless-Chrome CDP interaction + offline audit test for a self-contained 3D viewer HTML.
// Node 22+ stdlib only. Usage:
//   node test_viewer.mjs --html <viewer.html> --out-dir <qa-dir>
//     [--expected-badge "<text>"] [--expected-disclaimer "<text>"]
//     [--save-name "<file.png>"] [--chrome <path>] [--port 9347]
import { spawn, spawnSync } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';
import { rmSync, writeFileSync, existsSync, mkdirSync, mkdtempSync } from 'node:fs';
import { dirname, join, basename, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { pathToFileURL } from 'node:url';

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) throw new Error(`unexpected argument: ${a}`);
    const key = a.slice(2);
    const val = argv[i + 1];
    if (val === undefined || val.startsWith('--')) throw new Error(`missing value for --${key}`);
    args[key] = val;
    i++;
  }
  return args;
}

let args;
try {
  args = parseArgs(process.argv.slice(2));
} catch (err) {
  console.error('ERROR:', err.message);
  process.exit(2);
}
if (!args.html) {
  console.error('Usage: node test_viewer.mjs --html <viewer.html> --out-dir <qa-dir> [--expected-badge ...] [--expected-disclaimer ...] [--save-name ...] [--chrome ...] [--port N]');
  process.exit(2);
}
const htmlPath = resolve(args.html);
if (!existsSync(htmlPath)) { console.error('ERROR: HTML not found:', htmlPath); process.exit(1); }
const qaDir = resolve(args['out-dir'] || join(dirname(htmlPath), 'qa'));
mkdirSync(qaDir, { recursive: true });
const htmlUrl = pathToFileURL(htmlPath).href;
const pageName = basename(htmlPath);

function findChrome() {
  if (args.chrome) return resolve(args.chrome);
  if (process.env.CHROME_PATH && existsSync(process.env.CHROME_PATH)) return process.env.CHROME_PATH;
  const candidates = process.platform === 'win32'
    ? [
        'C:/Program Files/Google/Chrome/Application/chrome.exe',
        'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
        'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
        'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
      ]
    : process.platform === 'darwin'
      ? ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge']
      : ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/microsoft-edge'];
  return candidates.find((p) => existsSync(p));
}
const chrome = findChrome();
if (!chrome) {
  console.error('ERROR: no local Chrome/Edge found; pass --chrome <path> or install a browser with the user\'s consent');
  process.exit(2);
}

const port = Number(args.port || 9347);
const ud = mkdtempSync(join(tmpdir(), 'product-viewer-test-'));
const proc = spawn(
  chrome,
  [
    '--headless=new',
    `--remote-debugging-port=${port}`,
    `--user-data-dir=${ud}`,
    '--enable-unsafe-swiftshader',
    '--window-size=1440,900',
    '--hide-scrollbars',
    '--no-first-run',
    '--no-default-browser-check',
    '--disable-extensions',
    htmlUrl,
  ],
  { stdio: 'ignore' }
);

const results = [];
const lines = [];
function log(line) {
  console.log(line);
  lines.push(line);
}
function record(name, pass, details) {
  results.push({ name, pass: !!pass, details });
  log(`${pass ? 'PASS' : 'FAIL'}  ${name}  ${JSON.stringify(details)}`);
}

async function getTarget() {
  for (let i = 0; i < 80; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${port}/json`);
      const list = await r.json();
      const page = list.find((t) => t.type === 'page' && decodeURIComponent(t.url).includes(pageName));
      if (page) return page;
    } catch {}
    await sleep(300);
  }
  throw new Error('no page target');
}

let ws;
try {
  const target = await getTarget();
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let id = 0;
  const pending = new Map();
  const events = [];
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
    else if (m.method) events.push(m);
  };
  const send = (method, params = {}) => new Promise((res) => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
  const evalJs = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.result && r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 500));
    return r.result.result.value;
  };
  const shot = async (name) => {
    const s = await send('Page.captureScreenshot', { format: 'png' });
    const p = join(qaDir, name);
    writeFileSync(p, Buffer.from(s.result.data, 'base64'));
    return p;
  };
  const waitReady = async () => {
    for (let i = 0; i < 120; i++) {
      const ready = await evalJs('!!(window.__viewer && document.getElementById("stats").textContent.length > 8 && document.getElementById("loading").hidden)');
      if (ready) return true;
      await sleep(250);
    }
    return false;
  };

  await send('Runtime.enable');
  await send('Log.enable');
  await send('Page.enable');
  await send('Network.enable');

  // Reload once now that Network is enabled so every request is captured from the start.
  await send('Page.reload', { ignoreCache: true });
  await sleep(600);
  const ready = await waitReady();
  if (!ready) throw new Error('viewer did not become ready after reload');
  await sleep(300);

  // ---------- 0) load + HUD + offline audit
  const info = await evalJs(`(() => {
    const v = window.__viewer;
    const styles = (el) => el ? getComputedStyle(el) : null;
    return {
      title: document.title,
      protocol: location.protocol,
      url: location.href,
      h1: document.querySelector('h1').textContent.trim(),
      eyebrow: document.querySelector('.eyebrow').textContent.trim(),
      stats: document.getElementById('stats').textContent,
      loadingHidden: document.getElementById('loading').hidden,
      fallbackHidden: document.getElementById('fallback').hidden,
      auto: document.getElementById('btn-auto').getAttribute('aria-pressed'),
      meshes: v.root.getObjectsByProperty('isMesh', true).length,
      materials: v.materials.length,
      triangles: v.triangles,
      cam: v.camera.position.toArray().map(n => +n.toFixed(3)),
      target: v.controls.target.toArray().map(n => +n.toFixed(3)),
      homePos: v.homePos.toArray().map(n => +n.toFixed(3)),
      modelRadius: +v.modelRadius.toFixed(3),
      canvas: [v.renderer.domElement.width, v.renderer.domElement.height],
      badge: document.querySelector('.badge').textContent.trim(),
      badgeVisible: styles(document.querySelector('.badge')).display !== 'none',
      disclaimer: document.querySelector('.disclaimer').textContent.trim(),
      saveName: document.getElementById('view').dataset.saveName,
      externalTags: document.querySelectorAll('script[src], link[href], img[src], iframe[src]').length,
      resourceEntries: performance.getEntriesByType('resource').map(e => e.name),
      controls: { enableDamping: v.controls.enableDamping, enableZoom: v.controls.enableZoom, enablePan: v.controls.enablePan, autoRotate: v.controls.autoRotate },
    };
  })()`);
  const expectedBadge = args['expected-badge'] || info.badge;
  const expectedDisclaimer = args['expected-disclaimer'] || info.disclaimer;
  log('LOAD ' + JSON.stringify(info));

  const requests = events.filter((e) => e.method === 'Network.requestWillBeSent').map((e) => e.params.request.url);
  // file:// = the HTML document itself; blob: = in-page object URLs created by GLTFLoader for the
  // embedded GLB textures and by the Save PNG button. Anything else is an external request.
  const blobRequests = requests.filter((u) => u.startsWith('blob:'));
  const externalRequests = requests.filter((u) => !u.startsWith('file:') && !u.startsWith('blob:'));
  record('loads from file:// with loading overlay hidden', info.protocol === 'file:' && info.loadingHidden && info.fallbackHidden, {
    protocol: info.protocol, loadingHidden: info.loadingHidden, fallbackHidden: info.fallbackHidden,
  });
  record('HUD: title, stats, honesty eyebrow, badge and disclaimer present', (
    info.title === `${info.h1} — interactive 3D preview` &&
    info.h1.length > 0 &&
    info.eyebrow.toLowerCase().includes('not a photograph') &&
    info.stats.includes('triangles') && info.stats.includes('GLB') &&
    info.badge === expectedBadge && info.badgeVisible &&
    info.disclaimer === expectedDisclaimer
  ), { title: info.title, h1: info.h1, eyebrow: info.eyebrow, stats: info.stats, badge: info.badge, expectedBadge, disclaimer: info.disclaimer, expectedDisclaimer });
  record('model loaded: meshes, materials and triangles present', info.meshes >= 1 && info.materials >= 1 && info.triangles > 0, {
    meshes: info.meshes, materials: info.materials, triangles: info.triangles,
  });
  record('offline: no external network requests or resource tags', externalRequests.length === 0 && info.externalTags === 0 && info.resourceEntries.length === 0, {
    requests, externalRequests, blobRequests: blobRequests.length, externalTags: info.externalTags, resourceEntries: info.resourceEntries,
  });
  record('starts with auto-rotate on, damped controls', info.auto === 'true' && info.controls.enableDamping && info.controls.enableZoom && info.controls.enablePan && info.controls.autoRotate, info.controls);

  await shot('viewer-screenshot.png');

  // zoomed close-up, then reset
  await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 742, y: 250, deltaX: 0, deltaY: -900 });
  await sleep(250);
  await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 742, y: 250, deltaX: 0, deltaY: -900 });
  await sleep(700);
  await shot('viewer-closeup.png');
  await evalJs(`document.getElementById('btn-reset').click()`);
  await sleep(450);

  // ---------- 1) drag to rotate + auto-rotate stops
  const before = await evalJs('window.__viewer.camera.position.toArray()');
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: 720, y: 450, button: 'left', buttons: 1, clickCount: 1 });
  for (let s = 1; s <= 12; s++) {
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 720 - s * 16, y: 450 + s * 3, button: 'left', buttons: 1 });
    await sleep(18);
  }
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: 528, y: 486, button: 'left', buttons: 0, clickCount: 1 });
  await sleep(800);
  const afterDrag = await evalJs(`({ cam: window.__viewer.camera.position.toArray(), auto: document.getElementById('btn-auto').getAttribute('aria-pressed') })`);
  const moved = Math.hypot(...afterDrag.cam.map((v, i) => v - before[i]));
  record('drag rotates the model and stops auto-rotate', moved > 0.05 && afterDrag.auto === 'false', {
    moved: +moved.toFixed(3), autoAfterDrag: afterDrag.auto,
  });

  // ---------- 2) wheel zooms in
  const distBefore = await evalJs('(() => { const v = window.__viewer; return v.camera.position.distanceTo(v.controls.target); })()');
  await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 720, y: 440, deltaX: 0, deltaY: -320 });
  await sleep(650);
  const distAfter = await evalJs('(() => { const v = window.__viewer; return v.camera.position.distanceTo(v.controls.target); })()');
  record('wheel zooms in', distAfter < distBefore - 0.05, { distBefore: +distBefore.toFixed(3), distAfter: +distAfter.toFixed(3) });

  // ---------- 3) right-drag pans
  const tBefore = await evalJs('window.__viewer.controls.target.toArray()');
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: 720, y: 450, button: 'right', buttons: 2, clickCount: 1 });
  for (let s = 1; s <= 8; s++) {
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 720 + s * 14, y: 450 + s * 5, button: 'right', buttons: 2 });
    await sleep(18);
  }
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: 832, y: 490, button: 'right', buttons: 0, clickCount: 1 });
  await sleep(650);
  const tAfter = await evalJs('window.__viewer.controls.target.toArray()');
  const panned = Math.hypot(...tAfter.map((v, i) => v - tBefore[i]));
  record('right-drag pans the view target', panned > 0.01, { panned: +panned.toFixed(3) });

  // ---------- 4) wireframe toggles every material
  await evalJs(`document.getElementById('btn-wire').click()`);
  await sleep(220);
  const wire = await evalJs(`({ pressed: document.getElementById('btn-wire').getAttribute('aria-pressed'), all: window.__viewer.materials.every(m => m.wireframe === true), count: window.__viewer.materials.length })`);
  record('wireframe button turns on all materials', wire.pressed === 'true' && wire.all && wire.count === info.materials, wire);
  await evalJs(`document.getElementById('btn-reset').click()`);
  await sleep(350);
  await shot('viewer-wireframe.png');
  await evalJs(`document.getElementById('btn-wire').click()`);
  await sleep(150);
  const wireOff = await evalJs(`({ pressed: document.getElementById('btn-wire').getAttribute('aria-pressed'), none: window.__viewer.materials.every(m => m.wireframe === false) })`);
  record('wireframe button turns off all materials', wireOff.pressed === 'false' && wireOff.none, wireOff);

  // ---------- 5) Reset view button
  const afterReset = await evalJs(`(() => { document.getElementById('btn-reset').click(); const v = window.__viewer; return { cam: v.camera.position.toArray(), target: v.controls.target.toArray(), auto: document.getElementById('btn-auto').getAttribute('aria-pressed'), home: v.homePos.toArray(), homeTarget: v.homeTarget.toArray() }; })()`);
  const homeDist = Math.hypot(...afterReset.cam.map((v, i) => v - afterReset.home[i]));
  const tgtDist = Math.hypot(...afterReset.target.map((v, i) => v - afterReset.homeTarget[i]));
  await sleep(650);
  const autoResumed = await evalJs(`(() => { const v = window.__viewer; return { fromHome: v.camera.position.distanceTo(v.homePos), auto: document.getElementById('btn-auto').getAttribute('aria-pressed') }; })()`);
  record('Reset view restores camera, target and auto-rotate', afterReset.auto === 'true' && homeDist < 0.01 && tgtDist < 0.005 && autoResumed.fromHome > 0.05 && autoResumed.auto === 'true', {
    homeDist: +homeDist.toFixed(4), targetDist: +tgtDist.toFixed(4), movedAfterReset: +autoResumed.fromHome.toFixed(3),
  });

  // ---------- 6) double-click resets the view
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: 760, y: 470, button: 'left', buttons: 1, clickCount: 1 });
  for (let s = 1; s <= 8; s++) {
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 760 + s * 20, y: 470, button: 'left', buttons: 1 });
    await sleep(18);
  }
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: 920, y: 470, button: 'left', buttons: 0, clickCount: 1 });
  await sleep(800);
  const rotatedAgain = await evalJs('window.__viewer.camera.position.toArray()');
  const movedAgain = Math.hypot(...rotatedAgain.map((v, i) => v - afterReset.home[i]));
  await shot('viewer-rotated.png');
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: 720, y: 450, button: 'left', buttons: 1, clickCount: 1 });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: 720, y: 450, button: 'left', buttons: 0, clickCount: 1 });
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: 720, y: 450, button: 'left', buttons: 1, clickCount: 2 });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: 720, y: 450, button: 'left', buttons: 0, clickCount: 2 });
  await sleep(220);
  const afterDbl = await evalJs(`(() => { const v = window.__viewer; const homeDir = v.homePos.clone().sub(v.homeTarget); const curDir = v.camera.position.clone().sub(v.controls.target); return { angleRad: homeDir.angleTo(curDir), distErr: Math.abs(v.camera.position.distanceTo(v.controls.target) - v.homePos.distanceTo(v.homeTarget)), auto: document.getElementById('btn-auto').getAttribute('aria-pressed') }; })()`);
  record('double-click resets the view', movedAgain > 0.1 && afterDbl.angleRad < 0.12 && afterDbl.distErr < 0.02 && afterDbl.auto === 'true', {
    movedBeforeDbl: +movedAgain.toFixed(3), angleFromHomeRad: +afterDbl.angleRad.toFixed(4), distErr: +afterDbl.distErr.toFixed(4), auto: afterDbl.auto,
  });

  // ---------- 7) PNG snapshot via canvas.toBlob
  const snapBytes = await evalJs(`new Promise(r => window.__viewer.renderer.domElement.toBlob(b => r(b ? b.size : 0), 'image/png'))`);
  record('PNG snapshot blob > 20 KB', snapBytes > 20000, { bytes: snapBytes });

  // ---------- 8) keyboard shortcuts A / W / R / S
  const keyState = async (key) => {
    await evalJs(`window.dispatchEvent(new KeyboardEvent('keydown', { key: ${JSON.stringify(key)}, bubbles: true }))`);
    await sleep(120);
    return evalJs(`({ auto: document.getElementById('btn-auto').getAttribute('aria-pressed'), wire: document.getElementById('btn-wire').getAttribute('aria-pressed') })`);
  };
  const kA1 = await keyState('a');
  const kA2 = await keyState('a');
  const kW1 = await keyState('w');
  const kWAll = await evalJs(`window.__viewer.materials.every(m => m.wireframe === true)`);
  const kW2 = await keyState('w');
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: 700, y: 460, button: 'left', buttons: 1, clickCount: 1 });
  for (let s = 1; s <= 8; s++) {
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 700 + s * 18, y: 460 + s * 4, button: 'left', buttons: 1 });
    await sleep(18);
  }
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: 844, y: 492, button: 'left', buttons: 0, clickCount: 1 });
  await sleep(500);
  const beforeR = await evalJs('window.__viewer.camera.position.toArray()');
  const movedBeforeR = Math.hypot(...beforeR.map((v, i) => v - afterReset.home[i]));
  const kR = await evalJs(`(() => { window.dispatchEvent(new KeyboardEvent('keydown', { key: 'r', bubbles: true })); const v = window.__viewer; return { cam: v.camera.position.toArray(), target: v.controls.target.toArray(), home: v.homePos.toArray(), homeTarget: v.homeTarget.toArray(), auto: document.getElementById('btn-auto').getAttribute('aria-pressed') }; })()`);
  const distAfterR = Math.hypot(...kR.cam.map((v, i) => v - kR.home[i]));
  const tgtAfterR = Math.hypot(...kR.target.map((v, i) => v - kR.homeTarget[i]));
  record('keyboard: A toggles auto-rotate', kA1.auto === 'false' && kA2.auto === 'true', { afterFirstA: kA1.auto, afterSecondA: kA2.auto });
  record('keyboard: W toggles wireframe on all materials', kW1.wire === 'true' && kWAll === true && kW2.wire === 'false', { afterFirstW: kW1.wire, allWireframe: kWAll, afterSecondW: kW2.wire });
  record('keyboard: R resets the view', movedBeforeR > 0.1 && kR.auto === 'true' && distAfterR < 0.01 && tgtAfterR < 0.005, { movedBeforeR: +movedBeforeR.toFixed(3), distAfterR: +distAfterR.toFixed(4), targetDist: +tgtAfterR.toFixed(4), auto: kR.auto });

  // S = Save PNG: capture the download anchor click and the blob it points to
  const expectedSaveName = args['save-name'] || info.saveName || 'product-3d-view.png';
  await evalJs(`(() => {
    window.__dl = null;
    if (!window.__origClick) window.__origClick = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function () { window.__dl = { download: this.download, href: this.href }; };
  })()`);
  await evalJs(`window.dispatchEvent(new KeyboardEvent('keydown', { key: 's', bubbles: true }))`);
  let dl = null;
  for (let i = 0; i < 30; i++) {
    dl = await evalJs('window.__dl');
    if (dl) break;
    await sleep(100);
  }
  let dlBytes = 0;
  if (dl && dl.href && dl.href.startsWith('blob:')) {
    dlBytes = await evalJs(`fetch(window.__dl.href).then(r => r.blob()).then(b => b.size).catch(() => 0)`);
  }
  await evalJs(`HTMLAnchorElement.prototype.click = window.__origClick`);
  record(`keyboard: S saves PNG (${expectedSaveName}, blob > 20 KB)`, !!dl && dl.download === expectedSaveName && dlBytes > 20000, { download: dl && dl.download, expectedSaveName, hrefScheme: dl && dl.href ? dl.href.split(':')[0] : null, bytes: dlBytes });

  // reset for the desktop screenshot
  await evalJs(`document.getElementById('btn-reset').click()`);
  await sleep(200);
  await shot('viewer-screenshot.png');

  // ---------- 9) mobile layout (390 x 844)
  await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
  await sleep(750);
  const mobile = await evalJs(`(() => {
    const rects = [...document.querySelectorAll('.toolbar .btn')].map(b => { const r = b.getBoundingClientRect(); return { id: b.id, left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom), w: Math.round(r.width) }; });
    const tc = document.querySelector('.title-card').getBoundingClientRect();
    return {
      inner: [window.innerWidth, window.innerHeight],
      buttonsInView: rects.every(r => r.left >= 0 && r.right <= window.innerWidth && r.top >= 0 && r.bottom <= window.innerHeight && r.w >= 60),
      noOverlapTitleButtons: rects.every(r => r.top > tc.bottom),
      titleInView: tc.left >= 0 && tc.right <= window.innerWidth && tc.top >= 0,
      disclaimerVisible: getComputedStyle(document.querySelector('.disclaimer')).display !== 'none',
      badgeInlineVisible: getComputedStyle(document.querySelector('.badge-inline')).display !== 'none',
      badgeInlineText: document.querySelector('.badge-inline').textContent.trim(),
      hintHidden: getComputedStyle(document.querySelector('.hint-card')).display === 'none',
    };
  })()`);
  log('MOBILE ' + JSON.stringify(mobile));
  await shot('viewer-mobile.png');
  record('mobile 390x844: responsive layout, honesty labels visible, controls in view', (
    mobile.inner[0] === 390 && mobile.buttonsInView && mobile.noOverlapTitleButtons && mobile.titleInView &&
    mobile.disclaimerVisible && mobile.badgeInlineVisible && mobile.badgeInlineText === expectedBadge && mobile.hintHidden
  ), { inner: mobile.inner, buttonsInView: mobile.buttonsInView, titleInView: mobile.titleInView, badgeInlineVisible: mobile.badgeInlineVisible, disclaimerVisible: mobile.disclaimerVisible, hintHidden: mobile.hintHidden });
  await send('Emulation.clearDeviceMetricsOverride');

  // ---------- 10) console errors (collected across the whole run)
  const errors = events.filter((e) =>
    e.method === 'Runtime.exceptionThrown' ||
    (e.method === 'Log.entryAdded' && e.params.entry.level === 'error') ||
    (e.method === 'Runtime.consoleAPICalled' && e.params.type === 'error')
  );
  const failedRequests = events.filter((e) => e.method === 'Network.loadingFailed').map((e) => {
    const req = events.find((r) => r.method === 'Network.requestWillBeSent' && r.params.requestId === e.params.requestId);
    return {
      url: req ? req.params.request.url : null,
      type: req ? req.params.type : null,
      errorText: e.params.errorText,
      canceled: !!e.params.canceled,
      afterReload: events.indexOf(e) > events.findIndex((r) => r.method === 'Page.loadEventFired'),
    };
  });
  const realFailures = failedRequests.filter((f) => !f.canceled && f.errorText !== 'net::ERR_ABORTED');
  record('0 console errors / exceptions / failed resource loads during the whole run', errors.length === 0 && realFailures.length === 0, {
    errorCount: errors.length, failedRequests, sample: errors.slice(0, 3).map((e) => JSON.stringify(e.params).slice(0, 240)),
  });

  // ---------- summary
  const failed = results.filter((r) => !r.pass);
  const summary = {
    html: htmlPath,
    htmlUrl,
    when: new Date().toISOString(),
    chrome,
    passed: results.length - failed.length,
    total: results.length,
    allPassed: failed.length === 0,
    load: info,
    networkRequests: requests,
    externalRequests,
    consoleErrors: errors.length,
    results,
  };
  writeFileSync(join(qaDir, 'test-results.json'), JSON.stringify(summary, null, 2), 'utf8');
  writeFileSync(join(qaDir, 'test-log.txt'), lines.join('\n') + '\n', 'utf8');
  log(`SUMMARY ${results.length - failed.length}/${results.length} passed; console errors: ${errors.length}; requests: ${requests.length}`);
  log(failed.length === 0 ? 'ALL_TESTS_PASSED' : 'SOME_TESTS_FAILED');
  if (failed.length) process.exitCode = 1;
} catch (err) {
  console.error('TEST FAILED:', err && err.stack ? err.stack : err);
  lines.push('TEST FAILED: ' + (err && err.stack ? err.stack : err));
  try {
    writeFileSync(join(qaDir, 'test-log.txt'), lines.join('\n') + '\n', 'utf8');
  } catch {}
  process.exitCode = 1;
} finally {
  try { if (ws) ws.close(); } catch {}
  try {
    if (process.platform === 'win32') spawnSync('taskkill', ['/PID', String(proc.pid), '/T', '/F'], { stdio: 'ignore' });
    else proc.kill();
  } catch {}
  try { rmSync(ud, { recursive: true, force: true }); } catch {}
}
