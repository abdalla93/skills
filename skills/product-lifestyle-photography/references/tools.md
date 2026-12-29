# Prompt formats by tool (handoff guide)

Use when this session has no built-in image tool, or when the user will paste the prompt into their
own tool. The Product Lock and prompt content stay the same across tools; only the packaging changes.
Always give the user: the prompt, which reference photos to attach and in what order, the aspect
ratio, and what to check on the result.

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

## Stable Diffusion / ComfyUI / local pipelines (user's own tool)

- Use the dedicated negative prompt field for the avoid list (short and targeted).
- For product fidelity use inpainting with a mask or reference conditioning (IP-Adapter, ControlNet,
  reference-only) rather than text-only generation.
- Keep the product large in frame; small logos and text will garble — composite them afterwards.
- Open-weight editors take a full descriptive caption, not a short instruction: write the whole scene
  (product, setting, light, camera, quality) and say which reference is which ("Image 1 is the
  product reference …").

## Ideogram

- Strong at rendering lettering; a reasonable choice when a label, tag or sign must be legible — still
  zoom in and verify every character.
- Prefer its inpainting / region-edit tools for local fixes over regenerating the whole image.

## Hand-off checklist

1. Which files to attach and in what order (Image 1: front; Image 2: rear three-quarter).
2. Settings: aspect ratio (4:5, 1:1, 3:2…), highest available resolution.
3. What to check: counts, colours/finish, logos and text, packaging remnants, contact shadows,
   extra or missing parts — plus the platform rules in `references/marketplaces.md`.
