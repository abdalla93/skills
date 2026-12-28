# Prompt formats by tool (handoff guide)

Use when this session has no image tool, or when the user will paste the prompt into their own tool.
The Product Lock and prompt content stay the same across tools; only the packaging changes. Always give
the user: the prompt, which reference photos to attach and in what order, the aspect ratio, and what to
check on the result.

## Chat-style reference-image models (ChatGPT / GPT Image, Gemini / Nano Banana, Copilot, etc.)

- Attach the reference photos first, in order, then paste the prompt. Keep the numbered roles
  ("Image 1 is the front, Image 2 is the rear — same product").
- These models read full sentences: one flowing prompt or short labelled sections both work.
- Aspect ratio and orientation go in the prompt ("vertical 4:5") or in the tool's size setting.
- There is no separate negative field: keep the short `Avoid:` line at the end.
- Iterate one change at a time, starting from the original image rather than stacking edits on the output.

## Midjourney

- Put the prompt first, parameters last: `--ar 4:5` (or `1:1`, `3:2`), and `--no people, watermark, text`
  for the avoid list instead of an inline `Avoid:` line. `--style raw` pushes toward a less stylised,
  more photographic look.
- Attach the product photo as an image reference (feature names change between versions — check current
  docs). Keep the prompt shorter than for chat models: compress the Product Lock to the 6–8 most
  distinctive details.
- Text-to-image tools reinterpret the subject; treat them as concept generators. When the product must
  stay exact, prefer a reference-edit model or a mask/composite workflow.

## FLUX (Kontext / FLUX.2 via API, fal, BFL playground, ComfyUI nodes)

- Reference-edit models: describe the change, not the whole picture — "Place the chair from the
  reference in a bright home office corner, keeping the product unchanged", followed by 2–3 scene,
  light and camera details.
- No separate negative field: describe absence positively ("empty, uncluttered room").
- Hex colours work for edits when tied to a specific object ("the armrests in colour #C0C0C0").
- Text replacement: quote both strings — Replace 'OLD' with 'NEW'.

## Stable Diffusion / ComfyUI / local pipelines

- Use the dedicated negative prompt field for the avoid list (short and targeted).
- For product fidelity use inpainting with a mask or reference conditioning (IP-Adapter, ControlNet,
  reference-only) rather than text-only generation.
- Keep the product large in frame; small logos and text will garble — composite them afterwards.
- Open-weight editors take a full descriptive caption, not a short instruction: write the whole scene
  (product, setting, light, camera, quality) and say which reference is which ("Image 1 is the
  product reference …"). The Local backend (`references/local-comfyui.md`) does this for you with
  FLUX.2 klein 4B and FLUX 3 Image Klein on this PC; it is the zero-extra-cost route when the
  built-in image tool is unavailable or the user picks Local.

## Ideogram

- Strong at rendering lettering; a reasonable choice when a label, tag or sign must be legible — still
  zoom in and verify every character.
- Prefer its inpainting / region-edit tools for local fixes over regenerating the whole image.

## 3D render (hand-off when the user asked for one)

The prompt body is `assets/3d-render-brief.md` with the Product Lock slot filled from Step 2. Package
it like any other prompt for the user's tool: attach the same reference photos in the same order,
state the aspect ratio (1:1 default; pure white only if it is for a marketplace main image) and keep
the grounding line "Where this description and the reference images disagree, follow the reference
images." This is an image-tool 3D-style render, not a true 3D model — say so.

## Image-generation MCPs (after both built-in backends are unavailable)

The skill's own backends come first: OpenCode (built-in tool, default) and the Local ComfyUI stack
(`references/local-comfyui.md`) — see the fallback table in `SKILL.md` → **Image backend**. Use an
image-generation MCP only when this session has no built-in image tool (or its call fails and Local
is not ready) **and** the client has an image-generation MCP server connected; it is metered and
never installed or authenticated by the skill. The prompt, reference order, Product Lock, QA gate
and labelling do not change — only the tool that makes the pixels. State the route (server + model)
in the deliverable.

**fal MCP** (`fal` namespace; hosted at `https://mcp.fal.ai/mcp-relay`, OAuth sign-in, no API key;
metered fal credits) — the reference workflow:

1. `recommend_model` or `search_models` for an image-edit model that accepts reference image(s)
   (e.g. "edit a product photo into a lifestyle scene keeping the product unchanged"), or a
   text-to-image model when no reference can be attached.
2. `get_model_schema` to see the exact input names (prompt field, reference-image list or single
   image field, aspect ratio / size, seed, negative prompt) and output shape.
3. `get_pricing` for the model; note the model and estimated cost in the deliverable. If the
   estimate is large, check with the user before running.
4. `upload_file` the reference photo(s) in the order they should be attached (most fal upload tools
   take base64 data or a URL — check the schema; the file is already on disk, so a data URI works
   for photos up to a few MB). Keep "Image 1 / Image 2" numbering in the prompt.
5. `run_model` (bounded wait) with the prompt and uploaded reference(s); if it returns a request
   ID instead of output, `get_job_result` until it finishes (or `check_job`). Download the result
   image(s) from the returned URL(s) into the deliverable folder (`Invoke-WebRequest -OutFile` or
   `curl -L -o`), then run the Step 6 candidate gate and `scripts/qa_sheet.py` on them as usual.
6. `submit_job` / `check_job` / `get_job_result` / `cancel_job` are the long-job tools; `upload_file`,
   `search_models`, `get_model_schema`, `get_pricing` and `run_model` cover single stills.
7. If the fal call itself fails (no credits, auth expired), say so plainly and fall back to the
   prompt hand-off with the must-pass checklist — do not pretend an image exists.

Other first-party options (the user installs and signs in):

| Server | What it is | Auth / cost |
|---|---|---|
| **Replicate MCP** | Hosted (`https://mcp.replicate.com`) or local npm package `replicate-mcp`; runs thousands of models (FLUX Kontext/2, etc.) | Replicate API key; metered per run |
| **Comfy MCP** (`Comfy-Org/comfy-mcp`) | First-party local server for a local ComfyUI install | No key; needs ComfyUI + model files on a GPU machine |

Never install, configure or authenticate an MCP server for the user unasked, and never ask for
credentials to paste into a prompt — installing and signing in are the user's steps. Community
Gemini/"Nano Banana" wrappers are numerous and short-lived; prefer a first-party server or the
user's own tool. Without an MCP, hand off the prompt.

## Blender hand-off (no shell access)

If the user has Blender and a 3D model (or wants an approximate model) but this client cannot run
shell commands, hand them the commands from `references/blender-render.md` instead. A Blender MCP
server is optional, not part of this skill: the community `ahujasid/blender-mcp` drives a running
Blender GUI with an add-on; headless no-add-on servers exist but are young (for example
`nodetool-ai/fast-blender-mcp`). Check the server's own page before suggesting it, and keep it on
localhost or stdio.

## Hand-off checklist

1. Which files to attach and in what order (Image 1: front; Image 2: rear three-quarter).
2. Settings: aspect ratio (4:5, 1:1, 3:2…), highest available resolution.
3. What to check: counts, colours/finish, logos and text, packaging remnants, contact shadows,
   extra or missing parts — plus the platform rules in `references/marketplaces.md`.
4. For a 3D render without an image tool: attach the same references and paste `assets/3d-render-brief.md`.
5. For a true 3D render in Blender: `references/blender-render.md` — model source, freshness check
   and the studio render command.
