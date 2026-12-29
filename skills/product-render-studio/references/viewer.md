# Interactive 3D viewer

A self-contained, offline, single-file HTML viewer around a real GLB, with an honest label in the
HUD and README. It is a visualization, not a photograph.

## Input rules

- **Supplied mesh (preferred):** GLB or glTF. Convert OBJ, FBX, STL or .blend to GLB with Blender
  when available, then inspect geometry, materials, textures and scale against the references.
- **Approximate GLB (opt-in only):** build only for products eligible under
  `references/blender-render.md` (rigid, simple geometric forms, simple materials, no soft/organic
  forms, no fine patterns, exact logos/text or glass), and only after the user explicitly opts in.
  Use `assets/approx-model-template.py` as a starting point, write a product-specific builder, save
  it beside the deliverable, and record guessed/unseen parts.
- **No mesh:** do not make a viewer from a generated picture. Ask for a GLB (or offer a 3D still).
  Never imply an image is a rotatable model.

## Build

```sh
node scripts/build_viewer.mjs \
  --glb <model.glb> --out <viewer.html> \
  --title "<Product name>" --provenance supplied|approx \
  --badge "<short badge>" --disclaimer "<exact honesty line>" \
  --unseen "<unseen or simplified parts note>" --save-name "<name>.png"
```

The build script inlines the pinned runtime `assets/viewer/viewer-runtime.min.js` (three.js r170,
MIT — see `assets/viewer/LICENSE-three.txt`) and embeds the GLB as base64 in the HTML. It uses
Node's standard library only; no `npm install`, no CDN, no network. The resulting HTML opens from
`file://`, shows a loading overlay, a WebGL fallback card if needed, and exposes
`window.__viewer` for the test.

Default labels:
- **Approximate:** badge `Approximate model · not a scan`; disclaimer
  `Approximate 3D model — built from your reference photos; not a measured replica or scan. Unseen parts are simplified or guessed.`
- **Supplied:** badge `Supplied 3D model`; disclaimer
  `3D model supplied by the user — geometry and materials are the user's own.`
- The eyebrow defaults to `Interactive 3D visualization — not a photograph`.

## Controls

Drag (mouse or one finger) rotates and stops auto-rotate; wheel/pinch zooms; right-drag/two-finger
drags pan; double-click or `R`/Reset resets view and resumes auto-rotate; `A` toggles auto-rotate;
`W` toggles wireframe; `S`/Save PNG downloads a snapshot.

## Headless interaction test (must pass)

```sh
node scripts/test_viewer.mjs \
  --html <viewer.html> --out-dir <qa-dir> \
  --expected-badge "<short badge>" --expected-disclaimer "<exact honesty line>" \
  --save-name "<name>.png"
```

The test launches local Chrome/Edge headless (override with `--chrome <path>`), loads the HTML from
`file://`, reloads with the network domain enabled and records every request. It writes
`test-results.json`, `test-log.txt` and screenshots (desktop, close-up, wireframe, mobile) to
`--out-dir`. Must-pass boxes:

1. Loads from `file://`; loading overlay hidden; WebGL fallback hidden.
2. Title, HUD title, stats (triangles, dimensions, GLB size), badge and disclaimer are present;
   badge and disclaimer match the requested honesty lines; badge/disclaimer visible on mobile.
3. Model parsed with at least one mesh, material and triangle; no missing-texture errors.
4. Zero external network requests or resource tags; zero console errors/exceptions across the run.
5. Drag rotates and turns auto-rotate off; wheel zooms; right-drag pans.
6. Wireframe toggles all materials on and off; Reset and double-click restore the camera/target and
   resume auto-rotate.
7. `A`/`W`/`R` shortcuts work; `S`/Save PNG produces a blob over 20 KB and uses the expected filename.
8. Mobile 390×844: title, disclaimer, inline badge and all toolbar buttons are in view; no overlap.

If Chrome/Edge is not installed, ask before installing a browser or report the gate blocked. A
failed test means fix and rerun; do not deliver an untested viewer as complete.

## Delivery

Deliver together: `viewer.html`, the source `model.glb`, the product-specific builder script if the
model is approximate, QA screenshots and `test-results.json`, and a README stating provenance,
what matches the references, what is guessed/simplified, and the honesty labels. Record whether the
mesh was supplied or approximate in the report.
