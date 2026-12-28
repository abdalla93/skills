---
name: product-lifestyle-photography
description: Turns product reference photos (raw, cluttered, plastic-wrapped, or white-background shots) into a precise brief or image-generation prompt for a photorealistic commercial lifestyle photograph that keeps the exact product unchanged, and offers an optional standalone 3D product render every run (a true 3D Blender render when a model is supplied or a simple product can be approximated, otherwise a 3D-style AI render). Two image backends: OpenCode (built-in image tool, default) or an optional local ComfyUI stack on this PC with a remembered choice and zero extra cost per image. Use whenever the user wants product photos placed in a styled real-world scene, ecommerce or catalog imagery, lifestyle or in-situ shots, colourway or variant sets of the same product, unpacking or de-wrapping product photos, a 3D product render, or an image prompt for furniture, home decor, lighting, rugs, appliances, kitchenware, bags, electronics, or similar goods, even if they only say "make this look professional" or "put this in a nice room" with product images attached. Not for simple retouching or background removal of one photo, editing a single part of an existing image (use product-part-edit), or scenes with no specific product to preserve.
metadata:
  version: "2.2.1"
---

# Product Lifestyle Photography

Turn reference photos of a real product into a brief (and, if an image tool is available, an image) that looks like a premium studio shot of that exact product in a believable setting.

The product is a real item customers will buy. If the picture shows something different from what arrives, the seller pays in returns and lost trust. So fidelity to the product outranks everything; scene, mood and style are free.

Every run also asks whether the user wants a standalone **3D render** of the product (see **3D render (optional)** under Step 4). It is optional and never assumed.

An **image backend** decides which engine makes the pixels: the built-in OpenCode image tool (default) or the local ComfyUI stack on this PC (zero extra cost). The choice is remembered between runs — see **Image backend** below.

## Be honest about limits

- **A prompt cannot guarantee fidelity.** Image models drift on small details (counts, leg shape, hardware, text). Independent 2026 product-fidelity benchmarks put frontier models at roughly 1 in 3 generations passing every product check, with logo and label text the most common failure. Models that take reference images do better than text-only ones. Beat those odds with a gate, not a better prompt: generate a few candidates, score them against the references, repair the best one, and composite what must be exact (Step 6). Never promise the output will be exact.
- **Your reading of the photos can be wrong.** Miscounted cushions, a misjudged color under warehouse light, or a hidden side guessed wrong all end up in the Product Lock and then in the image. Show the Product Lock to the user so they can correct it. For a single quick request, state it and flag anything uncertain, then proceed. For batches, confirm it first.
- **Generate with the chosen image backend; otherwise hand off the prompt.** Follow the **Image backend** rules to pick OpenCode or Local. Generate the shot yourself from the reference photos, then run the QA pass on the result. If neither backend is usable — no image tool, and Local not installed or ready — deliver the prompt and say which reference photos to attach in the user's own tool. If the tool cannot take reference images, say the fidelity risk is much higher.
- **If the chosen backend fails, follow the Image backend fallback table, then hand off.** Billing or balance errors, quota limits, safety blocks, outages, or a call that returns no file are not a reason to guess, retry the same dead call blindly, or switch to a backend the user did not ask for: the saved choice or the fallback table decides. When a connected image-generation MCP exists (for example fal or Replicate — see `references/tools.md`), it is the route of last resort after both built-in backends are unavailable, used with the same prompt, the reference photos as inputs and the same QA gate, saying which route made the image (for example "fal MCP — fal-ai/nano-banana-3"). If it fails too, report the error plainly, deliver the prompt hand-off with the must-pass checklist, and report QA as "not run" — never invent a candidate.
- **The Local backend is below paid-frontier quality.** On this 8 GB card the small local model drifts on product details more often than paid tools, and render time varies. Local candidates always go through product-pixel protection and the same QA gate; never present a Local candidate as frontier quality. FLUX 3 Image Klein (the second-opinion model) is under the FLUX Kommunity licence: never train on its outputs, no LoRA on its weights, review every output before use, disclose AI use where required, and only while annual revenue stays under US$5M.
- **A 3D render is a visualization, not a photograph.** The image-tool 3D render is AI-generated and carries the same fidelity risks as any candidate. A Blender render is only as faithful as the model it renders: a supplied model is the user's own geometry (check it against the references), and an approximate model is a simplification. Label every 3D render as a 3D render / CGI visualization and check the marketplace notes.

## Two ways to deliver

1. **Tailored prompt (default):** you study the images and write one prompt per shot.
2. **Standing brief:** if the user's tool takes a long instruction plus attached images, fill in and give them `assets/universal-brief.md`, a paste-ready, category-neutral brief with a slot for the Product Lock.

## Image backend

Which engine makes the pixels:

- **OpenCode** (default): the built-in image generation tool, billed to the OpenCode API balance. No setup.
- **Local**: ComfyUI Portable v0.50.0 on `H:` driven through `scripts/local_image.py`; zero extra cost per image (uses this PC's GPU). FLUX.2 klein 4B FP8 is the primary model, FLUX 3 Image Klein INT8 the second opinion. Details, limits and the pixel-protection workflow: `references/local-comfyui.md`.

A Blender true-3D render does not use either backend; it is unaffected. The current backend is saved per user, outside the skill folder, and shared by every session on this PC:

`C:\Users\abdal\.config\opencode\skill-settings\product-lifestyle-photography.json` (set `PLS_SETTINGS_PATH` to override)

Check it before writing the opening reply: `python scripts/image_backend.py get` (add `status` for local stack readiness: `local_installed`, `models`, `server_running`, `local_ready`).

**No saved choice (`configured: false`).** Add one line to the opening question batch next to the 3D-render ask: **"Image generation for this and future runs: OpenCode (default) or Local ComfyUI? (default: OpenCode)"**.

- Answered → use that backend and save it: `python scripts/image_backend.py set opencode|local --by asked`.
- Unanswered → use OpenCode for this run and save it **silently**: `... set opencode --by unanswered`. Never block or add a separate turn for the backend question.
- Whole job in one reply (nothing can be answered mid-run)? Still print the backend line at the top of that reply next to the 3D-render line, then continue with OpenCode and save it `--by unanswered`. A reply that shows only the 3D-render line while a backend question was due is incomplete.

**Saved choice (`configured: true`).** Do not ask; use it silently and report the backend in the deliverable.

**Switching, in plain language.**

- "use local from now on", "switch image backend to opencode", "always use …" → use the new backend now and save it: `set <backend> --by switched`.
- "use local for this shot only", "this time only" → use that backend for this run only; do not write the settings file.
- "which image backend?" → run `get` and report the saved choice (and that none is saved yet if that is the case).

**Fallback for this run.**

| Chosen backend | What happened | Do this | Saved choice after |
|---|---|---|---|
| OpenCode | the call fails (empty balance, quota, no tool in this session) **and** `status` says `local_ready: true` | switch to Local for this run, say why, then `set local --by fallback` | `local` |
| OpenCode | the call fails and Local is not ready | report the error, deliver the prompt hand-off with the must-pass checklist, QA "not run" | unchanged |
| Local | stack not installed, model missing, or ComfyUI/script fails, **and** OpenCode works | say why, use OpenCode for this run, same QA gate | unchanged |
| Local | fails and OpenCode also fails or is absent | say why for both, deliver the hand-off prompt | unchanged |
| either | fails on a 3D-style render | same rules; never deliver an unlabelled or substitute render | — |

Never install ComfyUI, download models, or change the saved backend unasked. Starting the already-installed ComfyUI server is part of using Local (`scripts/local_image.py` starts it; `status --start` does too); a failed start follows the Local failure row.

**Running a backend.**

- **OpenCode:** the built-in image tool with the usual prompt and reference photos; note the model it reports.
- **Local:** `python scripts/local_image.py run --refs <ref1> <ref2> … --prompt-file <caption.txt> --out-dir <dir> --model klein4b --candidates 3 --size 1024 --aspect 4:5 [--upscale 2048]`. It writes `candidate-01.png` …, and `run.json` (model, precision, seeds, steps, timings), and returns clear errors (`local_not_installed`, `model_not_downloaded`, `server_start_failed`, `generation_failed`). Read `references/local-comfyui.md` before the first Local run.
- **Product-pixel protection is mandatory on Local candidates.** Before scoring, restore the product from the reference onto each candidate (product mask → composite → Snapback → deterministic logo/text overlay → 100% crop + OCR QA; `references/local-comfyui.md`). A Local candidate without it fails the Product fidelity box.
- **Report the backend in the deliverable** (Settings and QA result): "Backend: OpenCode" or "Backend: Local — FLUX.2 klein 4B FP8, seed …, steps …, size …, upscale …". For a second-opinion run or a fallback, name the model and why. A FLUX 3 output also carries the licence line from `references/local-comfyui.md`.

## Reference files

- `references/furniture.md`: sofas, beds, tables, storage, desks, outdoor
- `references/home-goods.md`: lighting, rugs, decor, kitchenware, appliances, textiles
- `references/portable-goods.md`: bags, electronics, accessories, small items
- `references/product-lock-templates.md`: extra Product Lock fields for apparel, beauty, electronics, food, bags, lighting and rugs; read when the product is one of those
- `references/marketplaces.md`: Amazon, Etsy, Google Shopping, eBay, Walmart, TikTok Shop, Shopify image rules, AI disclosure and metadata tags; read when the image is for a specific store
- `references/tools.md`: how to package the prompt for Midjourney, FLUX, chat models, local pipelines, etc., when the user runs it in their own tool; optional image-generation MCPs for clients with no image tool; 3D-render hand-off
- `references/local-comfyui.md`: the Local backend: stack paths, models and licences, workflow steps, mandatory product-pixel protection, upscale, failure handling, health check, calibration results; read before the first Local run
- `references/blender-render.md`: the optional true-3D route (Blender headless): freshness check, install/update, supplied vs approximate model, studio render script; read when a 3D render is going to be made in Blender
- `references/failure-modes.md`: QA checklist, candidate scorecard and fixes; read before finalizing
- `assets/3d-render-brief.md`: paste-ready studio brief for the image-tool 3D render
- `assets/comfy/`: API-format ComfyUI workflow templates for the Local backend (`klein4b-edit.api.json` is the primary graph; `flux3-edit.api.json` is the second-opinion graph; both validated on the local weights)
- `GLOSSARY.md`: terms for this skill (3D render, 3D-render ask, 3D-style render, Blender render, supplied model, approximate model, image backend, local backend, second-opinion model, product-pixel protection)
- `scripts/qa_sheet.py`: builds a labelled reference-vs-candidate comparison sheet for QA (optional; needs Python 3 + Pillow). If it cannot run, put the references and candidates next to each other in any image viewer.
- `scripts/image_backend.py`: reads/writes the saved image backend choice and reports Local stack readiness (`get`, `status`, `set`, `reset`; stdlib only)
- `scripts/local_image.py`: drives the Local ComfyUI stack (`status`, `run`, `mask`, `protect`, `upscale`, `export-template`, `free`; stdlib only)
- `scripts/check_blender.py`: checks the installed Blender against the official release list and installs the official portable build (Windows/Linux) as a fallback
- `scripts/blender_studio_render.py`: renders the studio 3D shot headlessly in Blender (`blender -b --factory-startup --python …`)

For a category not listed, use the closest one and apply the same principles.

## Workflow

1. Audit the references
2. Write the Product Lock
3. Remove temporary packaging
4. Design the scene and choose shots
5. Write the prompt
6. QA the result

**The opening question batch — every run.** Open your reply with one line per question, together, before anything else:

1. **"Also want a 3D render of the product? (default: no)"** — every run (prompt-only runs too; on yes, deliver a 3D-render prompt). Skip it only when the user already asked for a 3D render. Do not block on it: without an answer, continue with no 3D render.
2. **"Image generation for this and future runs: OpenCode (default) or Local ComfyUI? (default: OpenCode)"** — only when `scripts/image_backend.py get` says `configured: false`; see **Image backend**. Never ask it once a choice is saved.

When the whole job happens in one reply, put every applicable line at the top of that reply before the deliverable (both lines on a first run with no saved backend), then proceed without waiting: no 3D render unless asked; for the backend, use whatever the user already wrote in the request, else OpenCode saved `--by unanswered`. When the answer to the 3D-render ask is yes, follow **3D render (optional)** under Step 4.

### 1. Audit the references

Note per image: angle, visible surfaces, what is packaging vs. product, lighting and color cast, quality. Number the photos and give each a role to cite later (Image 1: front; Image 2: rear three-quarter). Then flag:

- **Unseen sides.** Never invent them. Choose a camera angle that does not show them, or ask for another photo.
- **Color cast.** Warehouse light and plastic film shift color. Judge true color from the least-affected image, and say so.
- **Conflicting images.** If two references seem to show different variants (handles, fabric, legs), stop and ask which is the product.
- **Only one low-quality reference.** Say fidelity risk is higher, and keep the new angle close to the reference angle.

### 2. Write the Product Lock

A short inventory the prompt repeats word for word — except `Uncertain:`. Concrete counts and names steer an image model better than "preserve all details".

```
PRODUCT LOCK
Type:             e.g. 3-seat sofa
Silhouette:       e.g. low back, rolled arms, tight seat
Color(s):         e.g. warm oat beige body, dark walnut legs
Materials/finish: e.g. bouclé fabric, matte wood
Countable parts:  e.g. 3 seat cushions, 2 back cushions, 4 legs, 0 drawers
State shown:      e.g. doors closed, drawers closed, lid down
Signature detail: e.g. brass cap on each leg, piping on arms
Text/logos:       e.g. embossed logo on front flap (keep) / none
Proportions:      e.g. width about 210 cm, seat height about 40 cm (if given)
Not visible:      e.g. back panel, underside: do not show
Uncertain:        anything guessed, listed here
```

Use counts and measurements the user supplied. Otherwise describe proportions relatively ("arm height about half the back height"). Mark anything unsure as uncertain instead of guessing, and never write a guess into the Lock as fact: if a key detail is genuinely hidden (for example fabric under plastic wrap), leave it out of the prompt, describe only what the references show, and ask the user to confirm. For apparel, beauty, electronics, food, bags or lighting/rugs, swap in the category fields from `references/product-lock-templates.md` and keep only the lines that matter.

**`Uncertain:` stays out of the image prompt.** That line is for the user-facing Lock and flags only: it names guesses, film, tags and open questions the image model should not draw. The prompt repeats the other Lock lines word for word; anything the model must avoid goes into `Not visible:` or the avoid list instead.

**Counts must be readable from the photo.** Count the seams, columns and rows, legs, casters or buttons on the reference itself — not what similar products usually have (a 3 × 2 stitched grid is 6 panels, not 9). Soft-goods stitching and tufting are easy to over-count on a phone photo: when a count is not clearly readable, describe the pattern without a number ("stitched grid of panels") and put the number under `Uncertain` until the user confirms. Support hardware seen through translucent mesh or glass (a headrest stem, a frame bar) is hardware, not a stripe or pattern on the surface.

### 3. Remove temporary packaging, keep the product

Remove: stretch film, bags, corner guards, foam, cardboard, tape, shipping labels, stickers, price and hang tags, silica packs, warehouse clutter. Reconstruct hidden surfaces only from what the references show.

Keep permanent parts that can look like packaging: clear acrylic or glass components, vinyl or patent upholstery, high-gloss lacquer, built-in covers, included dust bags, protective feet. If unsure, ask. Film wrinkles and glare can imitate texture or sheen; do not carry them into the final material. Describe the real finish instead.

### 4. Design the scene and choose shots

Pick a setting a real buyer of this product would plausibly live in. Style, color and price tier decide the scene; a budget minimalist piece in a marble penthouse looks fake and sets the wrong expectation.

- The product should be the strongest contrast in frame, not the weakest.
- Use 2 to 5 accessories at most, each smaller than the product, chosen to explain use or scale.
- Real homes are slightly asymmetric and used. Perfect symmetry and empty surfaces read as renders.
- Keep it physically consistent: light direction matches shadows, contact shadows at the floor, scale matches nearby objects.
- Default to no people. Add hands or people only on request.
- Ask about target market only if unstated and it would change the scene (regional taste, local architecture). Otherwise choose a broadly appealing neutral and offer to adapt.

**Shot types.** One request often needs a set. Default to the hero lifestyle shot; offer the others.

| Shot | Purpose | Notes |
|---|---|---|
| Hero lifestyle | Main marketing image | Full product, three-quarter angle, styled scene |
| Studio on plain background | Marketplace main image, catalog grid | Marketplace mains usually need pure white RGB 255,255,255, the whole product shown once filling ~85% of the frame, no props or added text. Amazon: 500–10,000 px longest side, 1,000+ px for zoom, JPEG preferred. Check the platform's current rules |
| Detail close-up | Material, stitching, hardware | Only details visible in the references |
| Scale and context | Shows size honestly | Familiar objects, true proportions |
| 3D render (optional) | Clean CG product visual for listings and lookbooks | Only on a yes to the 3D-render ask: product alone, studio-lit, plain backdrop. See **3D render (optional)** below |

**Honest representation.** Staging may flatter the setting, not the product. Do not make the product look larger, a different color, or better finished than it is, and do not show features it lacks. Platform rules differ and change: Etsy requires at least one unedited real photo of the actual item; AI images on Google Shopping need the IPTC `TrainedAlgorithmicMedia` tag; images of photorealistic AI-generated people on Amazon need the keyword `contains-synthetic-performer`. Read `references/marketplaces.md` when the image is for a specific store, and tell the user what applies where they sell.

**Colorway or variant sets.** To show the same product in several colors, keep the scene, angle and light identical and change only the Product Lock's color fields. Never blend features between variants.

**3D render (optional).** Only on a yes to the 3D-render ask (or an explicit request). A standalone studio visual of the product alone — no room, props or people. Route it in this order:

1. **Blender render (true 3D)** — when the user supplied a 3D model of the product (GLB/glTF, OBJ, FBX, STL, .blend), or explicitly opts in to an approximate model for a simple hard-surface product. Read `references/blender-render.md`; run its freshness check and install/update rules before every render, and post a one-line notice when installing or updating Blender.
2. **Image-tool 3D-style render** — otherwise, if the chosen image backend (OpenCode or Local, following the **Image backend** fallback table; a connected image-generation MCP only after both are unavailable) is available: generate with `assets/3d-render-brief.md` (Product Lock + the same references in order), then run the Step 6 candidate gate on it.
3. **Hand-off prompt** — with neither, deliver a copy-ready 3D-render prompt (packaging per `references/tools.md`).

Default look: three-quarter hero angle at product mid-height, whole product with comfortable margin (isometric optional); soft light-neutral seamless backdrop with a soft contact shadow — pure white RGB 255,255,255 only when the render is meant as a marketplace main image; 1:1 unless the request says otherwise. The brief swaps the scene/photography block for studio instructions and drops "CGI look" from the avoid list; keep the Product Lock (without the `Uncertain:` line), grounding line and the rest of the avoid list. Label and gate every 3D render: same must-pass product-fidelity checks as any candidate, record route + model provenance (+ Blender version for Blender) in the QA result, and call it a **3D render / CGI visualization — not a photograph** (never paint the label onto the image).

### 5. Write the prompt

In this order, as one flowing paragraph or short labeled sections (match what the user's tool handles best):

1. Subject: the Product Lock as a plain description; when several photos are attached, say what each shows ("Image 1 is the front, Image 2 is the rear — same product")
2. Scene: room or setting, surfaces, accessories
3. Light: source, direction, time of day, softness
4. Camera: angle, framing, the visible effect you want (natural interior perspective, or shallow depth of field with a soft background), height, aspect ratio. Focal length in mm is a weak style hint, not a lens setting: pair it with the effect ("35mm lens look, natural proportions, no wide-angle stretch") and never write bare "35mm", which pulls a film look
5. Quality: "photorealistic commercial photograph, natural texture, true-to-life color, visible material grain"
6. Avoid: extra or missing parts, changed color, plastic wrap, added text, watermarks, overlays, people, warped perspective, CGI look. If the product itself carries a logo or printed text, say "keep the logo/text exactly as in the references" and keep "logos" out of the avoid list

State requirements positively ("exactly 3 seat cushions"), then end with a short avoid-list naming only the failures actually at risk: modern models follow simple negatives, but a long generic ban list adds little. If the tool has a separate negative-prompt field, a longer list is fine there. Add one grounding line: "Where this description and the reference images disagree, follow the reference images." Without it, a wrong word in the prompt overrides what the model can see.

For an exact brand color, attach a color swatch image and name the color in words. A hex code is a useful hint that improves repeatability, not color management: models are not color-managed, so verify the final color against the real product.

Camera defaults: three-quarter view at roughly seat or eye height for furniture, straight-on for cabinets and wall items, slightly above for tabletop goods. Show the whole product with breathing room. Stay near a reference angle, because a new angle forces the model to guess hidden geometry. When the user will paste the prompt into their own tool, adapt its packaging with `references/tools.md` (aspect ratio, negative field, reference attachment) and tell them which photos to attach, in what order.

### 6. QA the result (fidelity gate)

Compare against the references using `references/failure-modes.md`; check logos, printed text, and counts first, since they fail most.

**When you have an image tool, run the gate instead of judging by vibe:**

1. **Budget up to 3 candidates** from the same prompt and references, and stop early as soon as one passes. At roughly 1 in 3 passes per candidate, 3 independent candidates give about a 2 in 3 chance that at least one passes every check (4 gives about 3 in 4). Real candidates are correlated, so treat this as budgeting, not a promise.
2. **Score each candidate on the must-pass boxes** (Product fidelity and packaging removal in `references/failure-modes.md`). One failed box = candidate fails; record which box. If `scripts/qa_sheet.py` can run (`python scripts/qa_sheet.py --refs <refs...> --candidates <cands...> --out qa_sheet.jpg`), look at the sheet side by side against the references; otherwise compare the images directly.
3. **Repair the best candidate; do not reroll it.** Fix one localized defect at a time with a targeted edit on that candidate (the "change only X, keep everything else identical" pattern from `product-part-edit`), re-checking the boxes that already passed.
4. **Composite what generation cannot hold.** Real logos, labels, printed text, and any detail that must be exact go back from the reference photo in an editor, or pick an angle where they are hidden.
5. **Change the prompt only for systematic errors** (restate counts, name the exact color, correct a wrong Lock line) and keep the grounding line. If a detail keeps drifting, change the angle to make it less prominent and tell the user.
6. **Stop and report honestly.** After two failed repairs or two full rounds on the same detail, stop. Deliver the best candidate with a short QA table (check → pass/fail) and flag every residual defect. Never call a failing image done.

If you did not generate the images yourself, hand the user the must-pass checklist and run the same scoring on whatever they send back. A 3D render goes through the same gate; for a Blender render also record the model provenance and Blender version (`references/blender-render.md`).

## Output format

1. **Product Lock**
2. **Assumptions and flags** (uncertain details, unseen sides, variant conflicts)
3. **Final prompt** in one copyable block
4. **Shots and variants** only if asked (or one extra at most), each reusing the identical Product Lock text
5. **Settings**: which reference photos to attach and in what order, aspect ratio (4:5 catalog and social, 3:2 or 16:9 banners, 1:1 marketplaces), highest available resolution, and the image backend (OpenCode, or Local with model, seed(s) and whether upscale ran)
6. **QA result** when you generated images: each candidate's pass/fail on the must-pass checks, the chosen candidate, the backend + model + seed(s) used, and every residual defect
7. **3D render** (only when requested): the 3D-render prompt for hand-off, or the image(s) with the QA result, the route used (`image-tool 3D-style render`, `Blender render — supplied model`, or `Blender render — approximate model`), the Blender version when used, and the label **"3D render / CGI visualization — not a photograph"**. When the Blender route was blocked (install or update failed, product not eligible, version unverified), say so and name the fallback used.

Never add text, prices, watermarks, borders or overlays to the image — including a "3D render" label; the label goes in the deliverable text and metadata, not on the picture. Markings that are physically on the product (logos, labels, printed text) stay exactly as in the references.

## Priority order

1. Exact product fidelity
2. Complete packaging removal
3. Photorealism
4. Believable, supportive environment
5. Polish and mood

## Examples (condensed)

**Furniture.** Three shrink-wrapped photos of a bouclé armchair. Product Lock: single-seat barrel-back armchair, cream bouclé, 4 tapered dark-wood legs, 1 loose seat cushion, no armrest pads; underside not visible. Prompt: "A cream bouclé barrel armchair with one loose seat cushion and four tapered dark walnut legs, exactly as in the reference, in a calm sunlit living-room corner with a pale plaster wall, a woven jute rug, a small oak side table with a mug and two books, soft morning window light from the left, 35mm-lens perspective with natural proportions, at seat height, three-quarter view, full chair in frame, photorealistic commercial interior photograph, natural fabric texture, true-to-life color. Avoid: plastic wrap, extra cushions, changed color, added text, watermarks, people, CGI look."

**Small goods.** One photo of a tan leather crossbody bag with an embossed logo on the flap. Product Lock: tan pebbled leather, 1 flap, brass clasp, adjustable strap, embossed logo on flap (keep as in reference), back not visible. Prompt: "The tan pebbled-leather crossbody bag from the reference, flap closed with brass clasp, resting on a pale oak entryway bench beside a folded linen scarf and a small ceramic dish, soft window light from the right, 85mm look, slightly above eye level, shallow depth of field, photorealistic commercial photograph, visible leather grain, true-to-life color. Avoid: altered logo, extra hardware, changed color, extra text, people, CGI look."

**3D render.** User answers yes to the 3D-render ask on a stoneware mug (no 3D model supplied, image tool available). Brief addition: "Clean CG product render of the mug alone on a soft light-grey seamless studio backdrop, three-quarter view at mid-height, soft key light from the upper left with a soft contact shadow, whole mug in frame with margin, 1:1, product-visualization render, true-to-life glaze colour, no props or environment." Same Product Lock, references and grounding line; same QA gate; delivered as "3D render / CGI visualization — not a photograph".
