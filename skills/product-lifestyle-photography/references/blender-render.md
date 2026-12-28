# Blender render route (true 3D)

Read when the user said yes to the 3D-render ask (or asked for a 3D render) and the product has a
real mesh to render: one the user supplied, or an approved approximate model for a simple
hard-surface product. This is route 1 of **3D render (optional)** in `SKILL.md`; use the
image-tool 3D-style render (`assets/3d-render-brief.md`) or the hand-off prompt in every other case.

## 1. Source of the 3D model

### Supplied model (preferred)

Accept GLB/glTF, OBJ, FBX, STL or .blend. Before rendering:

- Import it once and report anything missing — textures, materials, parts, an unexpected scale or
  orientation. If a part visible in the reference photos is absent from the model, tell the user;
  never silently model around it.
- You render the model as supplied. It is the user's geometry, but the final image is still checked
  against the reference photos and any difference is flagged.

### Approximate model (only with explicit opt-in)

Eligible only when **all** of these hold:

- a rigid single product built from basic geometric forms (lathe/turned profiles, boxes with
  bevels, cylinders, extrusions, simple sweeps);
- simple surfaces: 1–3 solid colours or PBR roughness/metallic values, optional procedural
  noise/bump;
- no upholstery, fabric weave, fur, plants or organic forms;
- no fine pattern, print, stitching or logo/text that must appear exactly;
- no glass, refraction or complex transparency.

If any line fails, do not attempt it: say why and offer the image-tool 3D-style render or the
hand-off prompt.

Ask before building, in one line:

> No 3D model was supplied. I can script an approximate hard-surface model of \<product\> from your
> photos and render it — it will be a simplification, not an exact replica. Or I can make the
> 3D-style render instead.

Only on yes, write the model builder in the working folder (for example `work/<slug>/model.py`),
run it to save a `.blend` or export a `.glb`, render that with the studio script, and keep the
builder script beside the deliverable. Pull dimensions or proportions only from Product Lock values
the user gave; otherwise pick a plausible size, say so, and never present it as measured. Label
the result **"approximate model from the reference photos"**.

Minimal builder starting point (lathe profile; adapt or replace it per product):

```python
# blender -b --factory-startup --python model.py
import bpy, bmesh, math
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
profile = [(0.0, 0.0), (0.045, 0.0), (0.050, 0.006), (0.054, 0.092),
           (0.050, 0.092), (0.046, 0.010), (0.0, 0.010)]           # (radius, height), metres
segments = 64
verts = [(r * math.cos(2 * math.pi * s / segments), r * math.sin(2 * math.pi * s / segments), z)
         for r, z in profile for s in range(segments)]
faces = []
for i in range(len(profile) - 1):
    for s in range(segments):
        a = i * segments + s
        b = i * segments + (s + 1) % segments
        faces.append((a, b, b + segments, a + segments))
mesh = bpy.data.meshes.new("ProductMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()
obj = bpy.data.objects.new("Product", mesh)
bpy.context.scene.collection.objects.link(obj)
bm = bmesh.new(); bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh); bm.free()
mat = bpy.data.materials.new("Glaze")
mat.use_nodes = True
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Base Color"].default_value = (0.72, 0.69, 0.63, 1.0)   # linear colour from the Lock
bsdf.inputs["Roughness"].default_value = 0.35
mesh.materials.append(mat)
bpy.ops.wm.save_as_mainfile(filepath="work/product-model.blend")
```

Check the model's silhouette and part counts against the references before rendering — a wrong
procedural model is a failed render.

## 2. Freshness check — before every Blender render

Run `scripts/check_blender.py --json` (or the equivalent steps by hand):

1. Find Blender: `BLENDER` env var, `blender` on PATH, or the portable tools folder
   (`%LOCALAPPDATA%\product-skill-tools\blender\<version>\` on Windows,
   `~/.local/share/product-skill-tools/blender/<version>/` on Linux,
   `~/Library/Application Support/product-skill-tools/blender/<version>/` on macOS).
2. Read the official release index at `https://download.blender.org/release/`:
   the newest `Blender<major>.<minor>/` series gives the current **stable** release (newest file
   version in that folder); the newest LTS series gives the current **LTS** release (the script
   knows the LTS lines; add a new line to `KNOWN_LTS_SERIES` in `check_blender.py` when Blender
   announces one). Checked 27 Dec 2026: stable **5.3.1**, LTS **5.2.6**.
3. Accept the installed version when it equals the current stable **or** the current LTS.
   - `outdated` (older than both, including an older patch of an accepted series) → **update
     before rendering** (section 3). Never render with an outdated build.
   - `unaccepted` (not the current stable or LTS, e.g. a pre-release) → replace it with an
     accepted release before rendering.
   - `unverified` (release index unreachable) → say *"couldn't verify Blender is current"*; proceed
     only on the user's explicit OK and record `Blender <version> (unverified)`.
   - `missing` → install it (section 3).

The check runs only on a run that actually uses this route.

## 3. Install / update

Post a one-line notice in the reply before doing it: *"Blender 5.3.1 not found — installing…"* or
*"Blender 5.2.5 is older than 5.2.6 — updating…"*.

Method, in order:

1. **Package manager** — Windows:
   `winget install --id BlenderFoundation.Blender --exact --source winget`
   (update: `winget upgrade --id BlenderFoundation.Blender --exact --source winget`);
   macOS: `brew install --cask blender` (`brew upgrade --cask blender`);
   Linux: the distro package, flatpak or snap.
2. **Portable fallback** — when no package manager is available or it fails (no admin rights,
   UAC, offline): `python scripts/check_blender.py portable-install` downloads the official
   archive for Windows x64 or Linux x64, verifies the published SHA-256 and extracts it into the
   user-local tools folder; the check step then finds it. Do not edit the user's PATH.
   macOS has no portable archive — use Homebrew or the official `.dmg`.

Version target: a fresh install gets the **current stable**; an update moves to the newest release
on the installed line (LTS → newest LTS, stable → newest stable) unless that line is end-of-life,
then the current stable. Record the exact version used (`blender --version`).

If the install or update fails, stop this route, say what failed, and fall back to the image-tool
3D-style render or the hand-off prompt if one is available — labelled as that, never as a Blender
render.

## 4. Render the studio shot

```sh
blender -b --factory-startup --python scripts/blender_studio_render.py -- \
  --model <model.glb|blend|obj|fbx|stl> --out <deliverable>/3d-render.png \
  [--size 2048|2048x2048] [--backdrop neutral|white] \
  [--view three-quarter|front|side|back|iso] [--samples 128] \
  [--engine cycles|eevee] [--margin 1.14] [--seed 7] [--exposure 0] [--json result.json]
```

What the script sets up (stock Blender, no add-ons): imports or opens the model, centres it on the
floor, builds a seamless cyclorama behind it, adds soft key/fill/rim area lights and a 50 mm
camera framed from the model's bounding box with margin, renders one PNG (Cycles with denoise by
default; GPU if available, CPU otherwise) and prints a `RESULT {...}` JSON line with the Blender
version, bounds, engine and any warnings. It adds no props, text, overlays or people.

- **Backdrop:** `neutral` (default) is a soft light-grey seamless backdrop with a grounded contact
  shadow; `white` is for a render meant as a marketplace main image — verify the corners are pure
  RGB 255,255,255 and the product fills the frame per `references/marketplaces.md`.
- **Views:** `three-quarter` (default) at mid-height; `iso` is orthographic; use `front`, `side`
  or `back` only for views the references actually support.
- **Aspect:** square 1:1 by default; pass `--size WxH` to match the request (e.g. `2048x2560` for 4:5).
- **Lighting/exposure:** the studio preset is a sensible default, not a measurement. If the render
  is clearly dark or blown out, re-run with `--exposure 0.5` / `--exposure -0.5` (or edit the
  script) rather than accepting a bad frame.
- **Framing:** too tight or an odd angle → adjust `--margin`, `--view` or `--size` and re-render.

Verified 28 Dec 2026 on this PC (Blender 5.3.1 portable, RTX 3060 Ti): a sample GLB and `.blend` both
rendered, Cycles selected OPTIX automatically, 1024×1024 at 64 samples took 5.9–8.5 s with
`warnings: []`, and the `iso` view worked. Default exposure is high-key — a pale glaze read
near-white at 0 and better at `--exposure -0.7`. Harmless on 5.3.1: `Material.use_nodes` /
`World.use_nodes` deprecation warnings (expected removal in Blender 6.0 — update the script then).

## 5. QA, label and report

Run the same must-pass product-fidelity checks as any candidate (`references/failure-modes.md`),
against the reference photos:

- silhouette and proportions match the product (not just the model);
- colour and finish, counts, state, signature details, logos/text;
- no invented parts, no packaging; contact shadow grounded, nothing floating, reflections plausible.

Record the result in the QA table and deliver:

- image path, **route** (`Blender render — supplied model` or `Blender render — approximate model from the reference photos`), **Blender version** and, for supplied models, the file name the user gave;
- `3D render / CGI visualization — not a photograph` as the label (in the deliverable text and metadata, never painted on the image);
- any residual defects and the marketplace notes that apply (`references/marketplaces.md` — e.g. Etsy still needs one unedited real photo; Google Shopping needs the `TrainedAlgorithmicMedia` tag).
