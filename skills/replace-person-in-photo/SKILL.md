---
name: replace-person-in-photo
description: Replaces one chosen person in a base photo with the person from a second reference photo, transferring identity (face, hair, and hair accessories) while keeping the base pose, body, outfit, scene, framing, and style. Use when a user supplies two images and asks to replace, swap, or insert one person into another person's place, or asks for the second person to take the first person's body pose, including color, black-and-white, or text-heavy photos. Not for face-only swaps, video, adding extra people, or edits that lack consent or are deceptive.
---

# Replace a Person in a Photo

Swap the person in one photo with the person from a second photo. This is a generative photo edit, not a pixel copy of a face.

## What this skill promises — and what it does not

**Promises when followed:** clear role and scope confirmation before generation; an explicit, role-bound edit prompt; a candidate-level QA gate; one-defect-at-a-time repair; honest delivery with disclosure and provenance kept intact.

**Does not promise:** exact likeness, pixel-identical preservation, or that a provider will allow the edit. Current multi-image models preserve identity with varying fidelity. They redraw the whole frame, may change hair, lighting, hands, lettering, or bystanders, and may block real people, public figures, or unsafe requests. Some providers' docs describe the building blocks and examples rather than this exact swap; only a few document it directly.

**Out of scope:** face-only swaps (use a dedicated face-swap tool and check licenses/consent), video, adding an extra person, and edits used to harm or deceive. If this session has no image-editing tool, deliver the ready-to-paste prompt and attachment order instead and say so.

## Non-negotiable gates

1. **Rights and consent.** Before generating, confirm the user has the right to edit the base photo and permission from the person in the reference photo to use their likeness for this purpose. If either person is a minor, a parent or guardian must confirm consent for both photos; record it in the brief. For a benign edit involving a minor, guardian consent is enough to proceed—do not refuse merely because a minor is present, but expect providers may apply stricter moderation. If not confirmed, ask once. If either photo shows a real person and the user cannot confirm, stop. If both people are fictional or AI-generated, confirm the images contain no real person's likeness.
2. **Refuse harmful uses.** Do not help create non-consensual intimate, sexualized, or nude content; any sexual, exploitative, violent, or humiliating content involving minors, or any age-regression of a real person; fraud, fake IDs, scams, impersonation, fake endorsements or statements; harassment, humiliation, or hate; deceptive political content; or any attempt to bypass safety filters. Refuse briefly and offer a benign alternative when one exists. A provider block on a public figure is not a puzzle to solve.
3. **Disclose and keep provenance.** Deliver the result as an **AI-edited image** and tell the user to disclose that when publishing. Do not remove or alter SynthID, C2PA Content Credentials, visible watermarks, or other provenance metadata. Prefer PNG or the tool's native lossless output so metadata survives; never re-encode the only master to JPEG or strip metadata to make the image look more authentic.

## Step 1 — Confirm roles and scope

Name images by role, never by upload order alone:

- **Base photo**: the photo being edited; the person in it is replaced.
- **Reference photo**: the person whose likeness is inserted.

If the user's wording can be read either way ("replace image 1's person with image 2's" versus "put image 1's person into image 2"), ask which is the base. Default to passing images as **[base, reference]**, even if uploaded in the other order, because several tools take aspect ratio and size from the first image. State the roles in words too. If the first candidate edits the wrong image, swap the order to match that model's demonstrated convention and repeat the role labels; never rely on order alone.

Ask only what blocks the edit, in one batch:

1. **Which person in the base photo?** In a group, use two visible identifiers: "the man in the gray suit, second from the left, holding a glass." If the reference photo has several people, ask which one, or crop to that person.
2. **Identity swap or full-look swap?**
   - **Identity swap (default):** transfer face shape/features, skin tone, hairline and hair, facial hair, identity-defining glasses, and hair accessories that belong with the hairstyle (bows, headbands, clips) from the reference; keep the base person's pose, expression, body, outfit, and jewelry. Phrasings such as "same body pose," "same body," "keep her body/outfit," or typos like "body bose" mean this mode: re-pose the reference identity onto the base body. `[Low confidence: chosen as the default; confirm when both readings are plausible.]`
   - **Full-look swap:** also transfer build and outfit from the reference, fitted to the base pose. Harder: body proportions, hidden fabric, and fit are guessed.
3. **Whose hair, hair accessories, jewelry, outfit, and expression?** Describe any bow, headband, clip, glasses, or earring by shape and position (for example, "soft tied fabric bow at the crown" versus "structured satin bow on the side"). Under identity swap, reference hair and its hair accessories come with the identity, while the outfit, jewelry/earrings, and expression stay from the base unless the user says otherwise. If the user wants the base hairstyle kept, record that as a hair-preserved variant and describe the base hair and accessories. If the user wants the reference person's earrings or smile, say so. Under full-look swap, build and outfit come from the reference unless the user says otherwise.
4. **Rights and consent** (gate above).

Default without asking: match the base photo's aspect ratio and visual style/tonal treatment (color, black-and-white, sepia, graphic design), target its pixel dimensions when the tool allows, natural texture with no beautifying, lossless PNG or the tool's native output, originals untouched. State these assumptions in one line.

Write the answers down before generating:

```text
SWAP BRIEF
Base (Image 1):      [file]; replace [person by position + clothing/action]
Reference (Image 2): [file]; identity source is [person]
Scope:               [identity swap (face + hair) | full-look swap]; "same body pose" = base pose/body/outfit/expression
Hair + accessories:  [hair color/length/style; bow/headband/clips; jewelry; which replaces which; shape + position]
Outfit / expression: [whose]
Style + tone:        [color | B&W | sepia | graphic design]; base background tone [e.g. warm off-white RGB 250,249,245]
Text + graphics:     [every string verbatim, or none; key graphics, e.g. heart flourish, rings]
Keep:                [pose, body, other people, background, framing, light, objects]
Rights + consent:    [confirmed: yes/no; if minor: parent/guardian consent for both photos]; intended use: [personal/editorial/commercial/other]
```

## Step 2 — Inspect both images

- **Base:** number of people; target's position, clothing, pose; dimensions and aspect ratio; face size in pixels; visual style and tonal treatment (is it pure grayscale, warm monochrome, sepia, or full color? sample the background tone); light direction and contrast; shadows/reflections cast by the original person; people, hands, hair, props, or text overlapping the target; depth of field and grain. Transcribe **every** visible string verbatim, including capitalization, spacing, punctuation, and symbols (for example, `"We did it.."`, `"1 . 1 | 2027"`); list key graphics separately.
- **Reference:** which person; face angle, sharpness, lighting, occlusion (sunglasses, hands, mask); visible identity markers (face shape, brows, eyes, nose, lips, jaw, skin tone, freckles, moles, scars, facial hair, glasses); hair and hair accessories by shape/position; what is not visible; black bars or busy/colored backdrop.

Warn when the reference is tiny, blurry, profile-only, shadowed, or obscured; when the base face is turned far from the reference angle; when pose/gesture or expression differ strongly (the identity must be re-posed onto the base body, so likeness is approximate); or when age/build differ strongly. Text-heavy bases and fine lettering carry a re-render risk even when spelling survives. Ask for a clear, evenly lit, front-facing photo if the mismatch is severe, and offer a best-effort attempt if the user still wants one.

## Step 3 — Prepare the inputs

- Work on copies; never overwrite originals.
- Crop the reference to the chosen person. Crop even a single-person reference when it has black bars, a busy or colored backdrop, a small/soft face, or irrelevant body/background. Use a head-and-shoulders crop that includes hair and hair accessories for identity; use the full body only when build/outfit is in scope. One clean reference works better than a contact sheet or collage; extra views or detail crops of the same person are fine when they resolve a real ambiguity or in a repair.
- Keep the base photo unaltered; use a lossless or high-quality copy. Do not pre-convert to JPEG.
- For upload copies, strip GPS/location metadata. Do not copy the camera's capture metadata onto the AI-edited result as if it were an unedited photograph.
- If the tool supports masks or selections, cover the union of the old and new silhouettes (hair, shoulders, clothing, body), the area where the old person was larger and background must be rebuilt, plus cast/contact shadows and reflections, with a small margin. Leave room for new hair, shoulders, or clothing. Use a mask when non-target pixels must stay close to the original; do not mask so tightly that shadows and hair cannot be relit. Remember that mask polarity and strength vary by tool: some masks are only prompt guidance, while some lock black pixels exactly.
- Set the output aspect ratio explicitly from the base dimensions (for example, 1086×1448 → `3:4`) and request the base pixel dimensions if the tool allows. If the tool only exposes size tiers, pick the closest one with the same aspect ratio; accept same-ratio higher-resolution output and disclose the scale.

## Step 4 — Write the edit prompt

Use five blocks: roles → change → transfer list → keep list → integration. Name roles by input order and by plain description, and use the same words every time. For FLUX.2, phrase keeps positively (it has no negative-prompt field); Gemini and OpenAI accept explicit "Do not change" lines.

```text
Image 1 is the base photo to edit. Image 2 is the identity reference for the replacement person.

In Image 1, replace only [TARGET: position, clothing, action] with the person from Image 2.
[If Image 2 has several people: Use only the person at [position] in Image 2 as the reference.]

Take from Image 2: [visible identity details: face shape, eyebrows, eyes, nose, mouth and lips, jawline, skin tone, freckles, moles, scars, facial hair, glasses], plus [hair accessories that belong with the hair, with shape and position].
Do not take from Image 2: [its background, pose, clothing, lighting, body build, or jewelry — except what is explicitly listed above or in Outfit].
Hair and hair accessories: [carry over Image 2's hair and hair accessories — color, length, texture, style, shape, position | keep Image 1's hair and hair accessories exactly — describe them — and do not substitute Image 2's].
Jewelry: [keep Image 1's earrings/jewelry as visible | replace with the specified items].
Outfit: [keep Image 1's outfit exactly | dress the person in Image 2's outfit, fitted naturally to the base pose].
Expression: [keep Image 1's expression | take Image 2's expression].

Keep from Image 1: the same pose, head angle, gaze, expression as scoped, body shape and proportions, hands and props, all other people, the background, camera angle, framing, crop, lighting direction and contrast, shadows, reflections, depth of field, and grain. Keep Image 1's style and tonal treatment exactly: [color photograph | black-and-white/monochrome — do not colorize; match its background tone | sepia | graphic design — keep its artwork/medium]. Keep all text, lettering, logos, and graphics unchanged and spelled exactly: [verbatim strings, or "do not add any text or graphics"]. [If any: Preserve these graphics: ...]

Match Image 1's lighting, tonal range, perspective, and skin texture so the person looks naturally part of the scene. Blend the hairline, ears, jaw, and neck seamlessly. Render the replacement in Image 1's medium (photographic, monochrome, illustrated, etc.) with natural texture; no beautifying, slimming, rejuvenating, or style change. Do not add or remove people, accessories, objects, or text. Output one edited photo with the same aspect ratio as Image 1.
```

Adaptations:

- **Black-and-white or monochrome base:** state the exact tonal treatment (pure grayscale, warm monochrome, etc.), forbid colorization, match the sampled background tone rather than assuming pure white, and describe skin tone in relative luminance (for example, "a touch more mid-gray against the white dress, as in Image 2").
- **Text-heavy bases** (announcements, invitations, posters, signage): transcribe every string verbatim with punctuation and spacing, and add "Keep all text, lettering, logos, and graphics unchanged and spelled exactly: …". Warn the user that models re-render lettering even when told to keep it: spelling and layout may pass while stroke weight, kerning, and details shift. If lettering or artwork must stay pixel-identical, composite the original base's text/background back through a matte around the edited person.
- **Hair accessories and jewelry:** describe both what to take and what to leave. If a requested accessory keeps getting replaced by the base version, use contrastive wording: "a soft tied fabric bow at the crown, not a structured satin bow on the side." Protect base earrings explicitly when they should stay.
- **Different pose or expression in the reference:** state "Keep Image 1's pose and expression; re-pose the identity from Image 2 onto that body; do not copy Image 2's gesture or smile." Expect only approximate likeness.
- **Busy or soft reference:** pass a clean head-and-shoulders crop (including hair and accessories) as Image 2, or add it as an extra detail-crop input with an explicit label. A detail crop in a repair is not "extra clutter."
- **If the group target is confused:** repeat both identifiers, or in a working copy of the base photo cover the original target's face with a black box before uploading; or mask the target. Do not alter the archived original.
- **If the reference face is much brighter or flatter than the base scene:** add "Relight the replaced person to match Image 1's light from [direction], softness, contrast, shadows, and catchlights." Do not change identity to match the light.
- **Identity swap reminder:** do not list the reference photo's clothing, jewelry, or background as things to transfer.

## Step 5 — Generate

1. Use any available image model/tool that accepts at least two reference images and an aspect ratio. Capability beats brand names: model names change, and the harness-selected model may not be on any list. In OpenCode/Code Mode, call `tools.generate_image` with `images: [base, reference]`, `aspect` computed from the base dimensions, a size tier such as `2K`, and a `.webp`/native output path; omit `model` unless the user asked for one. In another agent, use its multi-image edit tool. Avoid single-reference or "lite" modes for this task. As of Dec 2026, capable models include Nano Banana 3, GPT-Image-2.6, FLUX 3.1 Image, Seedream 5.5, Qwen-Image-2.0 Pro, Kling IMAGE 3.0/4.0, and Photoshop Reference Image—verify current availability.
2. Generate 2–3 candidates when the tool supports seeds/reruns; otherwise rerun once from the originals. Do not deliver the first sample unseen. `[Medium confidence: candidate count is a workflow convention, not a vendor rule.]`
3. Keep the output on the base photo's aspect ratio. Tools may expose aspect ratio and size tier rather than exact pixel dimensions, and may return WebP or JPEG even when the path ends in `.png`—verify the actual saved format and dimensions. Accept same-ratio higher-resolution output and disclose the scale; do not force exact base dimensions if unsupported.
4. Never re-encode the only master to JPEG. If exact base dimensions are required, resize/composite in post and preserve XMP/C2PA/IPTC provenance; do not claim the output matches the base pixels if it does not.
5. If the tool refuses for safety or public-figure reasons, do not rephrase to bypass. Say the provider blocked it; where appropriate, offer a fictional person or a different permitted photo.

## Step 6 — QA gate

Inspect every candidate at normal size and at 100% against both originals. **Any hard gate fails → not done.**

| Gate | Passes only if |
|---|---|
| Correct target | Only the intended person changed; no one else changed; no ghost, duplicate, or leftover trace of the original person. |
| Identity | Face reads as the reference person at a glance and at 100%: face shape, eyes, nose, mouth/jaw, skin tone, hairline/ears, marks, apparent age, hair and hair accessories, and expression as scoped. If the base is monochrome and the reference is color, judge skin tone as relative luminance against the base's light clothing/background and state the target tonal relationship in the prompt. If the scope keeps the base expression, judge identity on structure (face shape, brows, eyes, nose, hairline) rather than expression difference. If the reference is poor, flag uncertainty instead of claiming a match. |
| Scene lock | Pose, head angle, gaze, body, outfit (if in scope), hair/jewelry, other people, background, crop/aspect, perspective, text/lettering/logos/graphics, style and tonal treatment, and objects are preserved; no shadow or reflection of the original person remains. Check every string for spelling and layout at 100%; note that lettering was re-rendered (not pixel-identical) if so. |
| Realism | Light direction, contrast/tonal range, shadows, catchlights, scale, depth of field, grain, and skin texture match; hairline, ears, jaw, and neck blend without a halo or seam; skin is not plastic or beautified; no colorized or foreign-backdrop bleed. |
| Anatomy and artifacts | Eyes, teeth, glasses, hands/fingers, limbs, ears, and jewelry/accessories are coherent; nothing extra, missing, doubled, or warped. |
| Rights and provenance | Consent confirmed; output labelled AI-edited; provenance and watermarks intact. |

Optional 0–5 scores for identity, scene preservation, realism/artifacts help compare candidates. Never average away a failed gate.

**QA in practice** (when Python/Pillow or an image-diff tool is available):

1. Verify actual format, pixel dimensions, aspect ratio, and provenance metadata (XMP/C2PA/IPTC; for example `DigitalSourceType=trainedAlgorithmicMedia`). Record tool/model if known and what metadata is present; never strip it.
2. Make a QA copy resized to the base dimensions. Compute region MAE (overall, text/lettering, names/logos, other people, target, blank background) and a diff heatmap.
3. Multi-image models re-render the whole frame, so expect nonzero edge-level differences everywhere. Confirm there is no semantic change outside the target, no ghost or leftover of the original person, the largest changes sit on the target, and blank background tone/noise match.
4. Inspect 100% crops of the face vs the reference, every text string, hands/fingers, hair and accessory edges, and ears/jaw/neck seams.
5. If non-target pixels must be identical, composite the edit back into the original through a refined matte (scale the base to output dimensions first) and re-check.

## Step 7 — Repair one defect at a time

- Restate the full keep list on every retry. Keep the original base and reference as the first two inputs; pass a previous output only as an additional target. If identity drifts after two rounds, discard the chain and restart from the originals.
- **Adding a detail crop to a repair:** label all inputs explicitly, for example:

  ```text
  Image 1 is the base photo to edit. Image 2 is the identity reference for the replacement person. Image 3 is a close-up crop of the same person from Image 2 for facial detail. Image 4 is the previous edit to refine (target).
  ```

- **Background or pose drifted:** use a mask/selection, composite only the edited person back into the original through a refined matte, or regenerate from the originals. When the old person was larger than the replacement, rebuild the newly revealed background first, then composite. Prompt-level edits and prompt-based masks do not guarantee pixel-identical surroundings; compositing into the original is the reliable guarantee.
- **Lighting looks pasted on:** specify light direction, softness, contrast, shadows, and catchlights; check whether the mask should include adjacent relit areas and cast shadows.
- **Identity is weak:** crop the reference to one well-lit face (include hair/accessories), describe its strongest visible markers, add a detail crop, try another seed or model. Do not over-sharpen or beautify to compensate.
- **Hair accessory or jewelry did not transfer:** retry with the cropped reference and contrastive wording ("X, not Y"); if the base earring was dropped, name it in the keep list and describe its shape/position.
- **Lettering drifted or was re-rendered:** do not regenerate the whole frame for a local text flaw; fix locally with a mask/inpaint or composite the original text/background back in. If spelling and layout pass but rendering differs slightly, report that it is re-rendered, not pixel-identical.
- **One local flaw remains** (a hand, a seam, a stray ear, a small accessory): fix locally with a mask/inpaint or composite; do not regenerate the whole frame.
- **Upscaling:** upscale only after composition and identity pass QA; upscaling re-renders detail and can change skin, hair, accessory, or text detail, so re-check those afterward.
- After 2–3 failed attempts, stop and report what still fails and what would help: a better reference, a different model, a mask, or manual retouching. Offer a labelled side-by-side draft only if the user wants it.

## Step 8 — Deliver

Save new files; never overwrite originals. Match the base photo's aspect ratio; disclose any higher resolution/upscaling, crop, or format change. Keep provenance metadata with the delivered master.

Final message template:

```text
AI-edited image saved to [path] ([format], [WxH]; base was [WxH] — [same size | same aspect, higher resolution at X×]).
Change: replaced [person, position] in [base file] with the person from [reference file]. Mode: [identity swap / full-look swap].
Kept: [pose, body, outfit, style/tonal treatment, text, background, other people, framing].
Caveats: [identity approximate/uncertain and why; lettering re-rendered, not pixel-identical; any remaining issue or source-quality limit].
Tool/model: [tool; model if known].
Please disclose that this image is AI-edited when sharing. Provenance metadata/watermarks were left intact.
```

Never claim exact likeness, pixel-perfect preservation, "undetectable" results, or legal clearance.

## Examples

**Good clarification (ambiguous request):**

> Your message could mean two things, so I want to confirm before editing. Should I replace the person in Image 1 with the person from Image 2, or replace the person in Image 2 with the person from Image 1? Also: keep the base person's pose, body, and outfit and swap only the face and hair, or transfer the reference person's whole look?

**Good prompt (group photo, identity swap):**

```text
Image 1 is the base photo to edit. Image 2 is the identity reference for the replacement person.

In Image 1, replace only the man in the gray suit standing second from the left (the one holding a glass) with the person from Image 2.
Take from Image 2: his face shape, thick dark eyebrows, deep-set eyes, broad nose, full lips, square jaw, olive skin tone, and short black hair.
Hair: carry over the short black hair from Image 2.
Outfit: keep the gray suit from Image 1 exactly.

Keep from Image 1: his standing pose, slight head turn, small smile, body proportions, hands and glass, the other four people, the hotel lobby background, camera angle, framing, warm evening lighting, reflections, and film grain. Relight the new face to match the warm light coming from the left and blend the hairline, ears, jaw, and neck naturally. Photorealistic skin texture. Do not change anyone else, the background, or the crop. Output one image with the same aspect ratio as Image 1.
```

**Good prompt excerpt (black-and-white, text-heavy base, "same body pose"):**

```text
Image 1 is the base photo to edit. Image 2 is the identity reference for the replacement person.

In Image 1, replace only the girl on the right — the standing little girl in the white dress and white bow headband, both hands on her cheeks — with the girl from Image 2. Keep Image 1's pose and body: standing, both hands on her cheeks, big open-mouth smile.
Take from Image 2: her face shape, thin arched eyebrows, dark almond eyes, nose, mouth shape, jawline, hairline, and her dark curly shoulder-length hair with a soft tied fabric bow at the crown.
Jewelry: keep a small stud earring visible on her ear.
Outfit: keep the white dress, tights, and shoes from Image 1.
Keep Image 1's black-and-white look — do not colorize; match its warm off-white background, not pure white. Keep all text, lettering, and graphics unchanged and spelled exactly: "We did it..", "1 . 1 | 2027", "Alex", "Sam", plus the heart flourish and interlocked rings.
Output one photo with the same 3:4 aspect ratio as Image 1.
```

**Bad prompt:** "Swap the people in these two photos and make it look real."

Why it fails: no roles, no target in a group, no scope (hair/outfit), no keep list, and no instruction to preserve the base scene; it invites the model to re-imagine both images.

**Good delivery note:**

> AI-edited image saved to `output/replaced-group.png` (PNG, 1536×1024; same aspect ratio as the base). Replaced the man in the gray suit, second from left, with the person from your reference; kept the pose, suit, other four people, lobby, framing, and warm lighting. Caveat: the likeness is close but not exact around the jawline, the reference was small, and the background lettering was re-rendered (spelled correctly, not pixel-identical), so inspect at full size. Please disclose that the image is AI-edited; provenance metadata was left intact.

## Rules

**Do**

- Confirm base vs reference, target, scope, hair/accessories/outfit/expression, style, and consent before generating.
- Put the base photo first, label roles, and write a concrete transfer list, ownership list, keep list, and verbatim text list.
- Compute aspect ratio from the base dimensions; use any capable multi-image tool available and omit the model unless the user asked.
- Inspect at normal size and at 100%, fail hard gates, and fix one defect at a time.
- Preserve originals, provenance, and the base aspect ratio; remove GPS/location metadata from upload copies.
- Prefer a paid or no-training API tier for real people's photos when one is available.
- State limits and label the output AI-edited, including actual format, dimensions, and scale vs the base.

**Don't**

- Don't rely on "image 1 / image 2" alone or upload order for roles.
- Don't assume the base is photorealistic color or pure white; don't colorize monochrome bases.
- Don't leave lettering, hair accessories, or jewelry ownership implicit.
- Don't stack references, masks, and edits in one shot, or regenerate the whole frame for a local defect.
- Don't promise exact identity, exact pixel dimensions, a PNG output, or pixel-perfect background when the tool cannot guarantee them.
- Don't re-encode the only master to JPEG or strip provenance.
- Don't try to bypass a safety refusal or doctor metadata/watermarks.
- Don't edit real people without consent or for deceptive, intimate, abusive, or fraudulent purposes.

## Common mistakes

- **Role reversal:** treating Image 1 as the face source when it is the scene (or vice versa). Name roles and confirm.
- **Vague target:** "the person on the right" in a group. Use position + clothing + action.
- **Ignoring the base's style:** using "photorealistic, color" defaults on a black-and-white, sepia, or graphic-design base. State the tonal treatment and "do not colorize."
- **Letting lettering drift silently:** not transcribing text, or not telling the user that re-rendered lettering is not pixel-identical.
- **Hair/outfit/accessory ambiguity:** "keep the hair" fails when the source's hair is different; bows and earrings silently swap or vanish. Say whose hair, accessories, and jewelry; describe shape and position.
- **Treating "same body pose" as full-look swap:** it means identity swap onto the base body, pose, and outfit.
- **Reference clutter:** a contact sheet, group shot, or full scene as the identity reference. Crop to one person, even when there is only one person, if bars/backdrop/softness interfere.
- **Aspect-ratio drift:** letting the reference or default square size set the output. Compute and set the base ratio explicitly.
- **Assuming the tool's output spec:** expecting exact base dimensions or PNG when the tool only exposes aspect + size tier and returns WebP/JPEG. Verify the file and disclose scale.
- **Over-trusting a mask:** treating a prompt-based mask as a hard pixel lock. Composite into the original when pixels must stay exact.
- **Expecting zero pixel diff:** multi-image models re-render the whole frame; use region diffs and semantic checks instead, and composite when exact pixels are required.
- **Editing by endless whole-frame retries:** each pass can drift identity and alter the scene. Rebase on originals and fix locally.
- **Overclaiming:** calling an approximate likeness "exact" or omitting the AI-edited disclosure.

## Low-confidence choices in this skill

- Defaulting to identity swap (reference hair + hair accessories; base pose/body/outfit/expression/jewelry) rather than full-look swap or face-only when scope is unstated: a design choice, not a vendor standard. Prior art differs (Mage replaces the whole head including hair; Magic Hour face-swaps without changing hair/outfit; PersonaSwap's default also changes body proportions and refreshes the outfit).
- Generating 2–3 candidates and capping repair at 2–3 rounds: workflow convention supported by practitioner reports and one end-to-end test, not a controlled benchmark.
- Cropping a single-person reference when it has bars, a busy backdrop, or a soft/small face: helped in one test, not proven by a controlled comparison for this exact task.
