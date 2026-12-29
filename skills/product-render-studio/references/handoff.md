# Hand-off routes and prompt packaging

When a raster engine is unavailable, or the user runs the final step in their own tool, hand off a
complete package: prompt/brief, reference order, aspect ratio, must-pass checklist and the route
that was attempted.

## Prompt packaging by tool

- **Chat-style reference-image models (ChatGPT/GPT Image, Gemini/Nano Banana, Copilot):** attach
  references in order, keep numbered roles ("Image 1 is the front, Image 2 is the rear — same
  product"), use full sentences, put aspect ratio in the prompt or tool setting, keep the short
  `Avoid:` line.
- **Midjourney:** prompt first, parameters last (`--ar 4:5`, `--no people, watermark, text`,
  optional `--style raw`); compress the Lock to the 6–8 most distinctive details; treat text-to-image
  as concept generation, not exact product fidelity.
- **FLUX reference-edit tools:** describe the change, not the whole picture; no separate negative
  field (describe absence positively); hex colours tied to a specific object; text replacement quotes
  both strings.
- **Stable Diffusion / local pipelines:** use the negative-prompt field; prefer inpainting/control
  or reference conditioning; composite small logos/text; open-weight editors take a full descriptive
  caption and need reference roles stated ("Image 1 is the product reference …").
- **Ideogram:** good for lettering; zoom in and verify every character; prefer region edits.

## 3D-style still hand-off

Use `assets/3d-render-brief.md` with the Product Lock slot filled (no `Uncertain:` line). Attach the
same references in the same order; state 1:1 unless a marketplace main image calls for pure white;
keep the grounding line. Say clearly that this is an image-tool 3D-style render, not a true 3D model.
If local or OpenCode generation failed, give the filled brief plus the must-pass checklist and mark
QA "not run".

## Image-generation MCPs — last resort only

Use a connected image-generation MCP only when both Local and OpenCode are unavailable or failing
**and** the client already has an image-generation MCP server connected. The skill never installs,
configures or authenticates an MCP server and never asks for credentials in a prompt; metered tools
are used only with the user's awareness of cost.

- **fal MCP** (`fal` namespace, hosted relay, OAuth, metered credits): search/recommend an edit model
  that accepts reference images, inspect its schema, check pricing, upload references in order, run
  with the same prompt, then download outputs and apply the full QA gate. If the call fails, report
  it plainly and fall back to hand-off — never pretend an image exists.
- **Replicate MCP:** hosted or local npm package; API key; metered per run.
- **Comfy MCP:** first-party local server for a ComfyUI install; no key, needs ComfyUI and models.

State the route (server + model) in the deliverable. It uses the same Product Lock, reference order,
QA gate and labels.

## Blender hand-off (no shell access)

If the user has Blender and a model (or wants an approximate one) but this client cannot run shell
commands, give them the commands from `references/blender-render.md`. A Blender MCP server is
optional and not part of this skill; check its own page before suggesting one, and keep it on
localhost or stdio.
