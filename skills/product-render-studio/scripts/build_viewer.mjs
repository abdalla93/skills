// Build a self-contained offline 3D viewer HTML from a GLB.
// Node stdlib only: the three.js runtime is pinned in assets/viewer/viewer-runtime.min.js.
//
// Usage:
//   node build_viewer.mjs --glb model.glb --out viewer.html --title "Product name"
//     [--provenance approx|supplied] [--badge "..."] [--disclaimer "..."]
//     [--unseen "..."] [--subtitle "..."] [--eyebrow "..."] [--save-name "..."]
//     [--template path] [--runtime path]
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs';
import { dirname, join, resolve, basename } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const skillRoot = resolve(here, '..');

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

function usage() {
  console.error(`Usage: node build_viewer.mjs --glb <model.glb> --out <viewer.html> --title "<name>" [options]
  --provenance approx|supplied   default: approx (honesty label is stronger)
  --badge "<text>"               default: provenance-specific
  --disclaimer "<text>"          default: exact honesty line for the provenance
  --unseen "<text>"              unseen/guessed parts note in the hint card
  --subtitle "<text>"            model descriptor next to the stats
  --eyebrow "<text>"             default: Interactive 3D visualization — not a photograph
  --save-name "<file.png>"       default: <slug>-3d-view.png
  --template <path>              default: assets/viewer/template.html
  --runtime <path>               default: assets/viewer/viewer-runtime.min.js`);
}

function escHtml(text) {
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function slugify(text) {
  return String(text).toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'product';
}

let args;
try {
  args = parseArgs(process.argv.slice(2));
} catch (err) {
  console.error('ERROR:', err.message);
  usage();
  process.exit(2);
}
if (args.help !== undefined) { usage(); process.exit(0); }
if (!args.glb || !args.out || !args.title) {
  console.error('ERROR: --glb, --out and --title are required');
  usage();
  process.exit(2);
}

const provenance = args.provenance || 'approx';
if (!['approx', 'supplied'].includes(provenance)) {
  console.error('ERROR: --provenance must be approx or supplied');
  process.exit(2);
}

const glbPath = resolve(args.glb);
const outPath = resolve(args.out);
const templatePath = resolve(args.template || join(skillRoot, 'assets', 'viewer', 'template.html'));
const runtimePath = resolve(args.runtime || join(skillRoot, 'assets', 'viewer', 'viewer-runtime.min.js'));
for (const [label, p] of [['GLB', glbPath], ['template', templatePath], ['runtime', runtimePath]]) {
  if (!existsSync(p)) { console.error(`ERROR: ${label} not found: ${p}`); process.exit(1); }
}

const glb = readFileSync(glbPath);
if (glb.length < 20 || glb.toString('ascii', 0, 4) !== 'glTF') {
  console.error('ERROR: input is not a binary glTF (.glb) file');
  process.exit(1);
}
const runtime = readFileSync(runtimePath, 'utf8');
const tpl = readFileSync(templatePath, 'utf8');

const defaults = provenance === 'supplied'
  ? {
      badge: 'Supplied 3D model',
      disclaimer: "3D model supplied by the user — geometry and materials are the user's own.",
      subtitle: 'Supplied 3D model',
      unseen: 'Supplied mesh — check materials and scale against the reference photos.',
    }
  : {
      badge: 'Approximate model · not a scan',
      disclaimer: 'Approximate 3D model — built from your reference photos; not a measured replica or scan. Unseen parts are simplified or guessed.',
      subtitle: 'Approximate procedural model',
      unseen: 'Unseen sides are simplified or guessed.',
    };

const title = args.title;
const badge = args.badge || defaults.badge;
const disclaimer = args.disclaimer || defaults.disclaimer;
const subtitle = args.subtitle || defaults.subtitle;
const unseen = args.unseen || defaults.unseen;
const eyebrow = args.eyebrow || 'Interactive 3D visualization — not a photograph';
const saveName = args['save-name'] || `${slugify(title)}-3d-view.png`;

const values = {
  __TITLE__: escHtml(title),
  __BADGE__: escHtml(badge),
  __DISCLAIMER__: escHtml(disclaimer),
  __SUBTITLE__: escHtml(subtitle),
  __UNSEEN_NOTE__: escHtml(unseen),
  __EYEBROW__: escHtml(eyebrow),
  __SAVE_NAME__: escHtml(saveName),
  __GLB_KB__: escHtml(String(Math.round(glb.length / 1024))),
};
const required = [...Object.keys(values), '__GLB_BASE64__', '__VIEWER_JS__'];
const missing = required.filter((p) => !tpl.includes(p));
if (missing.length) {
  console.error('ERROR: template placeholders missing: ' + missing.join(', '));
  process.exit(1);
}

let html = tpl;
for (const [key, value] of Object.entries(values)) html = html.replaceAll(key, value);
html = html.replace('__GLB_BASE64__', () => glb.toString('base64'));
html = html.replace('__VIEWER_JS__', () => runtime);

mkdirSync(dirname(outPath), { recursive: true });
writeFileSync(outPath, html, 'utf8');
console.log(JSON.stringify({
  ok: true,
  html: outPath,
  glb: glbPath,
  glb_bytes: glb.length,
  html_bytes: Buffer.byteLength(html, 'utf8'),
  provenance,
  title,
  badge,
  disclaimer,
  save_name: saveName,
}, null, 2));
