# Product render studio — glossary

Domain language for the `product-render-studio` skill. Terms only; the workflow lives in `SKILL.md`.

## Language

**3D render**:
A standalone CG product visual: the product alone, studio-lit on a plain backdrop in a
three-quarter or isometric view, built from the Product Lock and the reference photos. Not a
lifestyle scene and not a photograph.
_Avoid_: 3D mockup, 3D photo.

**3D-style render**:
A 3D render produced by an image tool from `assets/3d-render-brief.md`. AI-generated, so it passes
the same product-fidelity gate as any raster candidate; when Local makes it, product-pixel
protection also applies.
_Avoid_: calling it a Blender render or a real 3D model.

**Blender render**:
A 3D render produced by Blender headless from an actual mesh — a supplied model or an approximate
model.
_Avoid_: true 3D (as a noun), real render.

**Supplied model**:
A 3D model file of the product provided by the user (GLB/glTF, OBJ, FBX, STL, .blend), used as the
geometry for a Blender render or converted to GLB for the viewer.

**Approximate model / approximate GLB**:
A simple hard-surface mesh scripted in Blender Python from the Product Lock for a product with no
supplied model, only when the user opts in and the product is eligible. Always labelled approximate
in the deliverable and viewer HUD.
_Avoid_: procedural model (the technique, not the deliverable term).

**Image backend**:
Which raster engine makes the pixels for a run: the Local backend or OpenCode's built-in image tool.
The choice is remembered per user in `product-render-studio.json` outside the skill folder; it
survives skill updates and is shared by every session on the PC. Default when nothing is saved:
Local.
_Avoid_: provider, model (the backend is not a model).

**Local backend**:
ComfyUI Portable v0.50.0 on `H:`, called headlessly at `http://127.0.0.1:8188` through
`scripts/local_image.py`. Uses FLUX.2 klein 4B FP8 as the primary model; no extra cost per image.
_Avoid_: ComfyUI cloud, free model.

**OpenCode backend**:
The built-in OpenCode image generation tool, billed to the OpenCode API balance. Fallback raster
engine inside this skill when Local is unavailable or fails; not used for Blender or viewers.
_Avoid_: cloud, paid backend.

**Second-opinion model**:
FLUX 3 Image Klein (distilled INT8) on the Local backend: tried when the primary model's candidates
fail QA on the same detail, or directly when the user asks. Carries FLUX Kommunity licence duties
(never train on its outputs, no LoRA on its weights, review every output, disclose AI use, revenue
under US$5M).
_Avoid_: backup model, better model.

**Product-pixel protection**:
Restoring the real product from the reference photo onto a generated candidate: a product mask
composited back over the generated pixels, a Snapback pass for residual drift, and deterministic
logo/label overlay from the reference — mandatory for Local candidates.
_Avoid_: touch-up, retouching.

**Interactive 3D viewer**:
A self-contained offline HTML file that embeds a GLB and a pinned three.js runtime, so the user can
rotate, zoom, pan, reset, toggle wireframe and save a PNG with no server or network. Always labelled
a 3D visualization, not a photograph.
_Avoid_: 3D photo, product viewer (unqualified).

**GLB**:
Binary glTF 2.0 model file. The viewer's only model input: a supplied mesh (converted with Blender
if needed) or an approximate GLB built after opt-in.

**Honesty label**:
The route-specific wording required in deliverable text, metadata, viewer HUD and README (for
example `3D render / CGI visualization — not a photograph.`). Never painted onto the image.
