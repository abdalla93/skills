---
name: product-lifestyle-photography
description: Turns product reference photos (raw, cluttered, plastic-wrapped, or white-background shots) into a precise brief or image-generation prompt for a photorealistic commercial lifestyle photograph that keeps the exact product unchanged. Use whenever the user wants product photos placed in a styled real-world scene, ecommerce or catalog imagery, lifestyle or in-situ shots, colourway or variant sets of the same product, unpacking or de-wrapping product photos, or an image prompt for furniture, home decor, lighting, rugs, appliances, kitchenware, bags, electronics, or similar goods, even if they only say "make this look professional" or "put this in a nice room" with product images attached. Not for simple retouching or background removal of one photo, editing a single part of an existing image (use product-part-edit), or scenes with no specific product to preserve.
---

# Product Lifestyle Photography

Turn reference photos of a real product into a brief (and, if an image tool is available, an image) that looks like a premium studio shot of that exact product in a believable setting.

The product is a real item customers will buy. If the picture shows something different from what arrives, the seller pays in returns and lost trust. So fidelity to the product outranks everything; scene, mood and style are free.

## Be honest about limits

- **A prompt cannot guarantee fidelity.** Image models drift on small details (counts, leg shape, hardware, text). Independent 2026 product-fidelity benchmarks put frontier models at roughly 1 in 3 generations passing every product check, with logo and label text the most common failure. Models that take reference images do better than text-only ones. Beat those odds with a gate, not a better prompt: generate a few candidates, score them against the references, repair the best one, and composite what must be exact (Step 6). Never promise the output will be exact.
- **Your reading of the photos can be wrong.** Miscounted cushions, a misjudged color under warehouse light, or a hidden side guessed wrong all end up in the Product Lock and then in the image. Show the Product Lock to the user so they can correct it. For a single quick request, state it and flag anything uncertain, then proceed. For batches, confirm it first.
- **Use an image tool if you have one; otherwise hand off the prompt.** If this session has an image generation or editing tool, generate the shot yourself from the reference photos, then run the QA pass on the result. If it has none, deliver the prompt and say which reference photos to attach in the user's own tool. If the tool cannot take reference images, say the fidelity risk is much higher.

## Two ways to deliver

1. **Tailored prompt (default):** you study the images and write one prompt per shot.
2. **Standing brief:** if the user's tool takes a long instruction plus attached images, fill in and give them `assets/universal-brief.md`, a paste-ready, category-neutral brief with a slot for the Product Lock.

## Reference files

- `references/furniture.md`: sofas, beds, tables, storage, desks, outdoor
- `references/home-goods.md`: lighting, rugs, decor, kitchenware, appliances, textiles
- `references/portable-goods.md`: bags, electronics, accessories, small items
- `references/product-lock-templates.md`: extra Product Lock fields for apparel, beauty, electronics, food, bags, lighting and rugs; read when the product is one of those
- `references/marketplaces.md`: Amazon, Etsy, Google Shopping, eBay, Walmart, TikTok Shop, Shopify image rules, AI disclosure and metadata tags; read when the image is for a specific store
- `references/tools.md`: how to package the prompt for Midjourney, FLUX, chat models, local pipelines, etc., when the user runs it in their own tool
- `references/failure-modes.md`: QA checklist, candidate scorecard and fixes; read before finalizing
- `scripts/qa_sheet.py`: builds a labelled reference-vs-candidate comparison sheet for QA (optional; needs Python 3 + Pillow). If it cannot run, put the references and candidates next to each other in any image viewer.

For a category not listed, use the closest one and apply the same principles.

## Workflow

1. Audit the references
2. Write the Product Lock
3. Remove temporary packaging
4. Design the scene and choose shots
5. Write the prompt
6. QA the result

### 1. Audit the references

Note per image: angle, visible surfaces, what is packaging vs. product, lighting and color cast, quality. Number the photos and give each a role to cite later (Image 1: front; Image 2: rear three-quarter). Then flag:

- **Unseen sides.** Never invent them. Choose a camera angle that does not show them, or ask for another photo.
- **Color cast.** Warehouse light and plastic film shift color. Judge true color from the least-affected image, and say so.
- **Conflicting images.** If two references seem to show different variants (handles, fabric, legs), stop and ask which is the product.
- **Only one low-quality reference.** Say fidelity risk is higher, and keep the new angle close to the reference angle.

### 2. Write the Product Lock

A short inventory the prompt repeats word for word. Concrete counts and names steer an image model better than "preserve all details".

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

**Honest representation.** Staging may flatter the setting, not the product. Do not make the product look larger, a different color, or better finished than it is, and do not show features it lacks. Platform rules differ and change: Etsy requires at least one unedited real photo of the actual item; AI images on Google Shopping need the IPTC `TrainedAlgorithmicMedia` tag; images of photorealistic AI-generated people on Amazon need the keyword `contains-synthetic-performer`. Read `references/marketplaces.md` when the image is for a specific store, and tell the user what applies where they sell.

**Colorway or variant sets.** To show the same product in several colors, keep the scene, angle and light identical and change only the Product Lock's color fields. Never blend features between variants.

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

If you did not generate the images yourself, hand the user the must-pass checklist and run the same scoring on whatever they send back.

## Output format

1. **Product Lock**
2. **Assumptions and flags** (uncertain details, unseen sides, variant conflicts)
3. **Final prompt** in one copyable block
4. **Shots and variants** only if asked (or one extra at most), each reusing the identical Product Lock text
5. **Settings**: which reference photos to attach and in what order, aspect ratio (4:5 catalog and social, 3:2 or 16:9 banners, 1:1 marketplaces), highest available resolution
6. **QA result** when you generated images: each candidate's pass/fail on the must-pass checks, the chosen candidate, and every residual defect

Never add text, prices, watermarks, borders or overlays to the image. Markings that are physically on the product (logos, labels, printed text) stay exactly as in the references.

## Priority order

1. Exact product fidelity
2. Complete packaging removal
3. Photorealism
4. Believable, supportive environment
5. Polish and mood

## Examples (condensed)

**Furniture.** Three shrink-wrapped photos of a bouclé armchair. Product Lock: single-seat barrel-back armchair, cream bouclé, 4 tapered dark-wood legs, 1 loose seat cushion, no armrest pads; underside not visible. Prompt: "A cream bouclé barrel armchair with one loose seat cushion and four tapered dark walnut legs, exactly as in the reference, in a calm sunlit living-room corner with a pale plaster wall, a woven jute rug, a small oak side table with a mug and two books, soft morning window light from the left, 35mm-lens perspective with natural proportions, at seat height, three-quarter view, full chair in frame, photorealistic commercial interior photograph, natural fabric texture, true-to-life color. Avoid: plastic wrap, extra cushions, changed color, added text, watermarks, people, CGI look."

**Small goods.** One photo of a tan leather crossbody bag with an embossed logo on the flap. Product Lock: tan pebbled leather, 1 flap, brass clasp, adjustable strap, embossed logo on flap (keep as in reference), back not visible. Prompt: "The tan pebbled-leather crossbody bag from the reference, flap closed with brass clasp, resting on a pale oak entryway bench beside a folded linen scarf and a small ceramic dish, soft window light from the right, 85mm look, slightly above eye level, shallow depth of field, photorealistic commercial photograph, visible leather grain, true-to-life color. Avoid: altered logo, extra hardware, changed color, extra text, people, CGI look."
