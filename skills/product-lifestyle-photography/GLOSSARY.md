# Product lifestyle photography — glossary

Domain language for the `product-lifestyle-photography` skill. Terms only; the workflow lives in
`SKILL.md`.

## Language

**3D render**:
A standalone CG product visual: the product alone, studio-lit on a plain backdrop in a
three-quarter or isometric view, built from the Product Lock and the reference photos. Not a
lifestyle scene and not a photograph.
_Avoid_: 3D mockup, 3D photo.

**3D-render ask**:
The one-line yes/no question in the opening question batch of every run: "Also want a 3D render of
the product? (default: no)". Default no and never blocking; skipped only when the user already asked
for a 3D render.
_Avoid_: upsell, render question.

**3D-style render**:
A 3D render produced by the image tool from a 3D-render brief. AI-generated, so it passes the same
product-fidelity gate as any candidate.
_Avoid_: calling it a Blender render or a real 3D render.

**Blender render**:
A 3D render produced by Blender headless from an actual mesh — a supplied model or an approximate
model.
_Avoid_: true 3D (as a noun), real render.

**Supplied model**:
A 3D model file of the product provided by the user (GLB/glTF, OBJ, FBX, STL, .blend), used as the
geometry for a Blender render.

**Approximate model**:
A simple hard-surface mesh scripted in Blender Python from the Product Lock for a product with no
supplied model, only when the user opts in. Always labelled approximate in the deliverable.
_Avoid_: procedural model (the technique, not the deliverable term).

**Image backend**:
Which engine makes the pixels for a run: the OpenCode backend or the Local backend. The choice is
remembered per user in a settings file outside the skill folder, so it survives skill updates and
is shared by every session on the PC.
_Avoid_: provider, model (the backend is not a model).

**OpenCode backend**:
The built-in image generation tool, billed to the OpenCode API balance. The default image backend,
also when the backend question goes unanswered.
_Avoid_: cloud, paid backend.

**Local backend**:
ComfyUI Portable v0.50.0 on `H:`, called headlessly at `http://127.0.0.1:8188` through
`scripts/local_image.py`. Uses FLUX.2 klein 4B FP8 as the primary model; no extra cost per image.
_Avoid_: ComfyUI cloud, free model.

**Second-opinion model**:
FLUX 3 Image Klein (distilled INT8) on the Local backend: tried when the primary model's candidates
fail QA, or as a fallback when it is unavailable. Carries FLUX Kommunity licence duties (never
train on its outputs, no LoRA on its weights, review every output, disclose AI use, revenue under
US$5M).
_Avoid_: backup model, better model.

**Product-pixel protection**:
Restoring the real product from the reference photo onto a generated candidate: a product mask
composited back over the generated pixels, a Snapback pass for residual drift, and deterministic
logo/label overlay from the reference — mandatory for Local backend candidates.
_Avoid_: touch-up, retouching.
