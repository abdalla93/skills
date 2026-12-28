# Product Lock, scene and prompt (self-contained core)

The core workflow copy for `product-render-studio`. It does not depend on another skill's files.

## 1. Audit the references

Per image note: angle, visible surfaces, packaging vs. product, lighting and colour cast, quality.
Number them and assign citation roles (Image 1: front; Image 2: rear three-quarter). Flag:

- **Unseen sides** — never invent them; choose a camera angle that hides them or ask for another photo.
- **Colour cast** — warehouse light and plastic film shift colour; judge from the least-affected image.
- **Conflicting images** — if they suggest different variants, stop and ask which is the product.
- **One low-quality reference** — say fidelity risk is higher and stay near the reference angle.
- **Supplied 3D model** — inspect against the references for missing parts, textures or wrong scale;
  list mismatches before rendering.
- **Approximate model / viewer** — list every unseen or guessed part now for the honesty label.

## 2. Product Lock

A short inventory the prompt repeats word for word — except `Uncertain:`. Concrete counts and names
steer models better than "preserve all details".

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

Use supplied counts and measurements; otherwise describe proportions relatively ("arm height about
half the back height"). If a key detail is hidden (for example fabric under plastic wrap), leave it
out of the prompt and ask the user to confirm. Never write a guess as fact.

**`Uncertain:` stays out of the image prompt.** It is for the user-facing Lock and flags only. The
prompt repeats every other Lock line word for word; anything the model must avoid goes into
`Not visible:` or the avoid list.

**Counts must be readable from the photo.** Count seams, columns and rows, legs, casters or buttons
on the reference itself, not from habit (a 3 × 2 stitched grid is 6 panels, not 9). When a soft-goods
count is not clearly readable, describe the pattern without a number ("stitched grid of panels") and
put the number under `Uncertain` until confirmed. Hardware seen through translucent mesh or glass (a
headrest stem, a frame bar) is hardware, not a surface pattern.

### Category extras

Keep only lines that matter (8–12 lines is plenty). Anything unsure goes under `Uncertain`.

- **Apparel/footwear:** type and size shown; fit/cut; closure state; counts (buttons, pockets, zips,
  eyelets); pattern and repeat placement; seams, stitching, ribbing, hem, lining; fabric/finish;
  branding in quotes; not visible (back print, inner label, outsole).
- **Beauty/cosmetics:** container type and shape; state (closed/open, fill level); counts; label
  wording in quotes (volume, font colour, position, embossing); finish (glass/plastic, matte/gloss);
  contents colour/texture if shown; outer carton only if sold with it; never invent claims or marks.
- **Electronics/appliances:** type, colourway, material/finish; buttons, knobs, named ports, vents,
  speakers, lights; screen off or neutral (no invented UI); cable/plug side and routing; in-box vs
  props; branding and icons; proportions; not visible (rear ports, underside label).
- **Food/beverage:** form, count, size; packaging and closure; exact label text in quotes, no made-up
  claims or certifications; contents out of pack and arrangement; true texture/freshness cues;
  props vs. what is included.
- **Bags/accessories:** type and size clue; strap count, width, drop, adjustable/detachable and
  attachment; hardware finish and counts; closure state and visible interior; material/grain and
  pattern placement; branding in quotes; included extras; not visible (back, base, interior).
- **Lighting/rugs:** bulb type/count, shade shape/material, cord length/colour, switch, on/off state
  (on = warm glow, not blown out), placement; rug dimensions, pile, pattern repeat/crop, fringe ends,
  edge binding, corner shape.
- **Text visible but unreadable:** `Text/logos: text present, illegible — keep pattern as in
  reference` and repeat under `Uncertain`.

## 3. Remove temporary packaging

Remove stretch film, bags, corner guards, foam, cardboard, tape, shipping labels, stickers, price and
hang tags, silica packs, warehouse clutter. Keep permanent parts that can look like packaging: clear
acrylic or glass, vinyl/patent upholstery, high-gloss lacquer, built-in covers, included dust bags,
protective feet. If unsure, ask. Film wrinkles and glare can imitate texture: describe the real
finish instead. Never composite a reference area still covered by packaging.

## 4. Scene and prompt (lifestyle raster)

Pick a setting a real buyer would plausibly live in; product style, colour and price tier decide the
scene. Product is the strongest contrast; 2–5 accessories at most, each smaller than the product;
slightly asymmetric and used, not showroom-perfect; light direction matches shadows and contact
shadows; default no people. Ask about target market only if it would change the scene.

**Shot types:** hero lifestyle (default); studio on plain background (marketplace main: pure white
RGB 255,255,255, product once filling ~85%, no props/text); detail close-up (only visible details);
scale and context.

**Honest representation:** never enlarge, recolour or over-finish the product, or show features it
lacks. **Colourway/variants:** keep scene, angle and light identical; change only the Lock's colour
fields; never blend variants.

**Prompt order:** (1) Product Lock as plain description, every line except `Uncertain:`, plus
reference roles ("Image 1 is the front, Image 2 is the rear — same product"); (2) scene; (3) light;
(4) camera angle, framing, visible effect, height, aspect ratio (pair "35mm lens look" with natural
proportions; never bare "35mm"); (5) "photorealistic commercial photograph, natural texture,
true-to-life colour, visible material grain"; (6) short `Avoid:` list for failures actually at risk
(if the product carries a logo/text, say "keep the logo/text exactly as in the references" and keep
"logos" out of the avoid list). Add the grounding line: "Where this description and the reference
images disagree, follow the reference images."

For an exact brand colour, attach a swatch and name the colour in words; a hex code is a
repeatability hint, not colour management. Stay near a reference angle; a new angle forces guessed
geometry. State requirements positively; a separate negative field can hold a longer list.
