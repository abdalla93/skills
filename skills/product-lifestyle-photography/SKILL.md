---
name: product-lifestyle-photography
description: Turns product reference photos into a realistic commercial lifestyle photograph or hand-off prompt using only OpenCode's built-in image tool: Product Lock, packaging removal, scene and prompt, QA. Use for styled rooms, catalog or ecommerce imagery, colourway sets, unwrapping, or prompts for furniture, home decor, lighting, rugs, appliances, kitchenware, bags and electronics, even if the user only says "make this look professional" or "put this in a nice room". Not for Local ComfyUI, product-pixel protection, FLUX or other image backends, 3D renders, Blender, interactive 3D viewers, simple retouching or background removal, single-part edits (use product-part-edit), or scenes with no product to preserve.
metadata:
  version: "3.0.0"
---

# Product Lifestyle Photography

Turn reference photos of a real product into a brief — and, when this session has OpenCode's built-in image tool, an image — that looks like a premium studio shot of that exact product in a believable setting. If the picture shows something different from what arrives, the seller pays in returns and lost trust: fidelity outranks everything; scene, mood and style are free.

## Be honest about limits

- **A prompt cannot guarantee fidelity.** Image models drift on counts, shape, hardware and text; 2026 product-fidelity benchmarks put frontier models at roughly 1 in 3 generations passing every product check, with logos and label text failing most. Reference-image models do better. Beat the odds with a gate: budget a few candidates, score them against the references, repair the best, composite what must be exact (Step 6). Never promise exactness.
- **Your reading of the photos can be wrong.** Miscounted cushions, colour under warehouse light or a guessed hidden side end up in the Product Lock and the image. Show the Lock to the user: for a quick request, state it and flag uncertainties, then proceed; for batches, confirm first.
- **Use the built-in OpenCode image tool when available; otherwise hand off the prompt.** Generate from the reference photos, then run QA. Without an image tool, deliver the prompt and say which photos to attach in the user's own tool. If the tool cannot take reference images, say fidelity risk is much higher.
- **A failed image call is not a reason to guess.** Billing/balance errors, quota, safety blocks, outages, or a call returning no file: report the error plainly; do not retry blindly, switch tools or invent a candidate. Deliver the hand-off prompt with the must-pass checklist and report QA as "not run".

## Two ways to deliver

1. **Tailored prompt (default):** study the images and write one prompt per shot.
2. **Standing brief:** if the user's tool takes a long instruction plus attached images, fill in `assets/universal-brief.md`, a paste-ready, category-neutral brief with a slot for the Product Lock.

## Reference files

- `references/furniture.md`, `home-goods.md`, `portable-goods.md`: scene guidance for furniture (sofas, beds, tables, storage, desks, outdoor), home goods (lighting, rugs, decor, kitchenware, appliances, textiles) and portable goods (bags, electronics, accessories, small items)
- `references/product-lock-templates.md`: extra Product Lock fields for apparel, beauty, electronics, food, bags, lighting and rugs; read when the product is one of those
- `references/marketplaces.md`: Amazon, Etsy, Google Shopping, eBay, Walmart, TikTok Shop and Shopify image rules, AI disclosure and metadata tags; read when the image is for a specific store
- `references/tools.md`: how to package the prompt for Midjourney, FLUX, chat models, open-weight editors and other tools when the user runs it in their own tool
- `references/failure-modes.md`: QA checklist, scorecard and fixes; read before finalizing
- `assets/universal-brief.md`: paste-ready standing brief
- `scripts/qa_sheet.py`: builds a reference-vs-candidate comparison sheet for QA (optional; Python 3 + Pillow). If it cannot run, compare images side by side.

For an unlisted category, use the closest and apply the same principles.

## Workflow

1. Audit the references
2. Write the Product Lock
3. Remove temporary packaging
4. Design the scene and choose shots
5. Write the prompt
6. QA the result

### 1. Audit the references

Note per image: angle, visible surfaces, what is packaging vs. product, lighting and colour cast, quality. Number the photos and give each a role to cite later (Image 1: front; Image 2: rear three-quarter). Then flag:

- **Unseen sides.** Never invent them. Choose a camera angle that does not show them, or ask for another photo.
- **Colour cast.** Warehouse light and plastic film shift colour. Judge true colour from the least-affected image, and say so.
- **Conflicting images.** If two references seem to show different variants (handles, fabric, legs), stop and ask which is the product.
- **Only one low-quality reference.** Say fidelity risk is higher, and keep the new angle close to it.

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

Use counts and measurements the user supplied; otherwise describe proportions relatively ("arm height about half the back height"). Mark anything unsure as uncertain rather than writing a guess as fact: if a key detail is hidden (for example fabric under plastic wrap), leave it out of the prompt and ask the user to confirm. For the listed categories, swap in the extra fields from `references/product-lock-templates.md` and keep only the lines that matter.

**`Uncertain:` stays out of the image prompt.** It is for the user-facing Lock and flags only: it names guesses, film, tags and open questions the model should not draw. The prompt repeats every other Lock line word for word; anything the model must avoid goes into `Not visible:` or the avoid list.

**Counts must be readable from the photo.** Count seams, columns and rows, legs, casters or buttons on the reference itself, not from habit (a 3 × 2 stitched grid is 6 panels, not 9). When a soft-goods count is not clearly readable, describe the pattern without a number ("stitched grid of panels") and put the number under `Uncertain` until confirmed. Support hardware seen through translucent mesh or glass (a headrest stem, a frame bar) is hardware, not a surface pattern.

### 3. Remove temporary packaging, keep the product

Remove: stretch film, bags, corner guards, foam, cardboard, tape, shipping labels, stickers, price and hang tags, silica packs, warehouse clutter. Reconstruct hidden surfaces only from what the references show.

Keep permanent parts that can look like packaging: clear acrylic or glass components, vinyl or patent upholstery, high-gloss lacquer, built-in covers, included dust bags, protective feet. If unsure, ask. Film wrinkles and glare can imitate texture or sheen; do not carry them into the final material. Describe the real finish instead.

### 4. Design the scene and choose shots

Pick a setting a real buyer would plausibly live in; the product's style, colour and price tier decide the scene. A budget minimalist piece in a marble penthouse looks fake and sets the wrong expectation.

- The product is the strongest contrast in frame, not the weakest.
- Use 2 to 5 accessories at most, each smaller than the product, to explain use or scale.
- Real homes are slightly asymmetric and used; perfect symmetry reads as a render.
- Light direction matches shadows, with contact shadows at the floor and plausible scale.
- Default to no people; add hands or people only on request.
- Ask about target market only if unstated and it would change the scene; otherwise choose a broadly appealing neutral and offer to adapt.

**Shot types.** One request often needs a set. Default to the hero lifestyle shot; offer the others.

| Shot | Purpose | Notes |
|---|---|---|
| Hero lifestyle | Main marketing image | Full product, three-quarter angle, styled scene |
| Studio on plain background | Marketplace main image, catalog grid | Mains usually need pure white RGB 255,255,255, the whole product once filling ~85% of the frame, no props or added text. Check the platform's current rules |
| Detail close-up | Material, stitching, hardware | Only details visible in the references |
| Scale and context | Shows size honestly | Familiar objects, true proportions |

**Honest representation.** Staging may flatter the setting, not the product: never make it look larger, a different colour or better finished than it is, or show features it lacks. Platform rules change (Etsy needs an unedited real photo; Google Shopping needs the IPTC `TrainedAlgorithmicMedia` tag for AI images; Amazon needs `contains-synthetic-performer` for photorealistic AI people). Read `references/marketplaces.md` for the store and tell the user what applies.

**Colourway or variant sets.** To show the same product in several colours, keep the scene, angle and light identical and change only the Product Lock's colour fields. Never blend features between variants.

### 5. Write the prompt

In this order, as one flowing paragraph or short labelled sections (match what the user's tool handles best):

1. Subject: the Product Lock as a plain description, with every line except `Uncertain:`; when several photos are attached, say what each shows ("Image 1 is the front, Image 2 is the rear — same product")
2. Scene: room or setting, surfaces, accessories
3. Light: source, direction, time of day, softness
4. Camera: angle, framing, visible effect (natural interior perspective, or shallow depth of field), height, aspect ratio. Focal length is a weak style hint, not a lens setting: pair it with the effect ("35mm lens look, natural proportions, no wide-angle stretch"); never write bare "35mm", which pulls a film look
5. Quality: "photorealistic commercial photograph, natural texture, true-to-life colour, visible material grain"
6. Avoid: extra or missing parts, changed colour, plastic wrap, added text, watermarks, overlays, people, warped perspective, CGI look. If the product carries a logo or printed text, say "keep the logo/text exactly as in the references" and keep "logos" out of the avoid list

State requirements positively ("exactly 3 seat cushions"), then a short avoid-list naming only the failures at risk; a long generic ban list adds little. A separate negative field can hold more. Add the grounding line: "Where this description and the reference images disagree, follow the reference images." Without it, a wrong prompt word overrides what the model sees.

For an exact brand colour, attach a swatch and name the colour in words. A hex code helps repeatability, not colour management; verify the final colour against the real product.

Camera defaults: three-quarter view at roughly seat or eye height for furniture, straight-on for cabinets and wall items, slightly above for tabletop goods. Show the whole product with breathing room. Stay near a reference angle, because a new angle forces the model to guess hidden geometry. For the user's own tool, adapt packaging with `references/tools.md` and list which photos to attach, in what order.

### 6. QA the result (fidelity gate)

Compare against the references using `references/failure-modes.md`; check logos, printed text and counts first, since they fail most.

**When OpenCode's built-in image tool generates the image, run the gate instead of judging by vibe:**

1. **Budget up to 3 candidates** from the same prompt and references, and stop as soon as one passes. Real candidates are correlated, so treat this as budgeting, not a promise that one must pass.
2. **Score each candidate on the must-pass boxes** (Product fidelity and packaging removal in `references/failure-modes.md`). One failed box = candidate fails; record which box. If `scripts/qa_sheet.py` can run (`python scripts/qa_sheet.py --refs <refs...> --candidates <cands...> --out qa_sheet.jpg`), inspect the sheet side by side; otherwise compare directly.
3. **Repair the best candidate; do not reroll it.** Fix one localized defect at a time with a targeted edit on that candidate (the "change only X, keep everything else identical" pattern from `product-part-edit`), re-checking the boxes that already passed.
4. **Composite what generation cannot hold.** Real logos, labels, printed text and any detail that must be exact go back from the reference photo in an editor, or pick an angle where they are hidden.
5. **Change the prompt only for systematic errors** (restate counts, name the exact colour, correct a wrong Lock line) and keep the grounding line. If a detail keeps drifting, change the angle to make it less prominent and tell the user.
6. **Stop and report honestly.** After two failed repairs or two full rounds on the same detail, stop. Deliver the best candidate with a short QA table (check → pass/fail) and flag every residual defect. Never call a failing image done.

If OpenCode is unavailable or the call fails, do not score a non-existent candidate: report the error plainly, hand off the prompt with the must-pass checklist, and mark QA "not run". If the user generated images in their own tool, run the same scoring on what they send back.

## Output format

1. **Product Lock**
2. **Assumptions and flags** (uncertain details, unseen sides, variant conflicts)
3. **Final prompt** in one copyable block
4. **Shots and variants** only if asked (or one extra at most), each reusing the identical Product Lock text
5. **Settings**: which reference photos to attach and in what order, aspect ratio (4:5 catalog and social, 3:2 or 16:9 banners, 1:1 marketplaces), highest available resolution; state that generation used OpenCode's built-in image tool
6. **QA result** when images were generated: each candidate's pass/fail on the must-pass checks, the chosen candidate, and every residual defect. When the image call failed: the error, the hand-off prompt with checklist, and QA "not run"

Never add text, prices, watermarks, borders or overlays to the image. Markings physically on the product (logos, labels, printed text) stay exactly as in the references.

## Priority order

1. Exact product fidelity
2. Complete packaging removal
3. Photorealism
4. Believable, supportive environment
5. Polish and mood

## Examples (condensed)

**Furniture.** Shrink-wrapped armchair. Lock: barrel-back armchair, cream bouclé, 4 tapered dark-wood legs, 1 loose seat cushion; underside not visible. Prompt: "A cream bouclé barrel armchair with one loose seat cushion and four tapered dark walnut legs, exactly as in the reference, in a calm sunlit living-room corner with a pale plaster wall, jute rug and small oak side table, soft morning light from the left, 35mm-lens perspective, at seat height, three-quarter view, full chair in frame, photorealistic commercial interior photograph, natural fabric texture, true-to-life colour. Avoid: plastic wrap, extra cushions, changed colour, added text, watermarks, people, CGI look."

**Small goods.** Crossbody bag with an embossed flap logo. Lock: tan pebbled leather, 1 flap, brass clasp, adjustable strap, embossed logo (keep as in reference); back not visible. Prompt: "The tan pebbled-leather crossbody bag from the reference, flap closed with brass clasp, on a pale oak entryway bench beside a linen scarf and ceramic dish, soft window light from the right, 85mm look, slightly above eye level, shallow depth of field, photorealistic commercial photograph, visible leather grain, true-to-life colour. Avoid: altered logo, extra hardware, changed colour, extra text, people, CGI look."
