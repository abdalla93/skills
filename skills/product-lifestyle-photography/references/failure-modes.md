# QA checklist and common failure modes

Run this against any generated image, or give it to the user to use. Compare against the references, not against memory. In 2026 product-fidelity benchmarks, logo and text distortion, missing elements, and pattern or design changes were the most common failures, so check those before anything else.

Every section below is must-pass: one failed box means the candidate fails the gate (Step 6 of SKILL.md). Record it per candidate:

```
QA SCORECARD (copy per candidate)
candidate:         <file>
product fidelity:  pass / fail -> failed box(es): ...
packaging removal: pass / fail -> ...
realism:           pass / fail -> ...
scene:             pass / fail -> ...
decision:          ship / repair <defect> / regenerate / stop and report
```

## Product fidelity (fail any = regenerate)
- [ ] Same silhouette and proportions
- [ ] Same color and finish (no drift toward warmer/cooler, no extra gloss or matte)
- [ ] Same counts: cushions, drawers, doors, legs, shelves, handles, buttons
- [ ] Same state: doors, drawers, lids open or closed as in the reference
- [ ] Logos or text on the product match the reference, or are absent if unreadable
- [ ] Signature details intact (stitching, hardware, pattern, joints)
- [ ] No invented parts, patterns, or text on the product
- [ ] No packaging remnants: wrinkles, film glare, labels, tape, corner guards

## Realism
- [ ] Contact shadows where the product meets the floor or surface; no floating
- [ ] Shadow direction matches the light source
- [ ] Perspective consistent; vertical lines not leaning unless intended
- [ ] Reflections plausible; no impossible mirror content
- [ ] Textures have natural grain and imperfection, not plastic smoothness
- [ ] Scale plausible relative to doors, outlets, books, cups
- [ ] Hands, plants, and small objects not malformed

## Scene
- [ ] Supports the product (palette, style); no competing focal point
- [ ] No text, prices, logos, watermarks, borders, people (unless requested)
- [ ] Product fully in frame with comfortable margin

## Common failures and fixes
| Symptom | Likely cause | Fix |
|---|---|---|
| Color drifts | Warm room light or vague color words | Name the exact color; tone down colored light and large colored surfaces |
| Extra legs or cushions | Counts not stated | Restate counts explicitly in the prompt |
| Plastic-wrap sheen remains | Model copied film glare | Say "matte, natural fabric/wood texture, no sheen" and name the true finish |
| Product looks pasted in | Mismatched light or no shadow | State the light direction and ask for soft contact shadows |
| Too luxurious, fake showroom | Over-styled prompt | Reduce accessories; say "lived-in, natural, slightly imperfect" |
| Distorted geometry | Very wide lens or odd angle | Use 35-50mm look and a three-quarter view close to a reference angle |
| Garbled text/logo | Model cannot render text | Choose an angle with text small or hidden; flag to user |
| Variants do not match each other | Product described differently each time | Reuse the identical Product Lock text in every variant |
| Doors or drawers open/closed differently from reference | State not specified | Add "State shown" to the lock and the prompt |
| Colorway set looks inconsistent | Scene changed along with the color | Keep scene, angle and light identical; change only the color fields |
| Product looks bigger or richer than reality | Oversized room, luxury styling | Use scale anchors and a scene matching the price tier |
| Output contradicts the reference even though the prompt was followed | A wrong or guessed line in the Product Lock overrode the image | Fix the Lock from the references, remove guessed fields, and add "where this description and the reference images disagree, follow the reference images" |
| Logo or label text comes out garbled, even after two prompt fixes | Models cannot reliably hold fine lettering | Composite the real label/logo back from the reference in an editor, choose an angle where it is hidden or tiny, or deliver with the limit flagged |
| One detail keeps drifting after several tries | Model cannot hold that detail at this angle | Stop regenerating: change angle to de-emphasize it, composite the real detail, switch to a mask or reference-edit tool, or tell the user |
