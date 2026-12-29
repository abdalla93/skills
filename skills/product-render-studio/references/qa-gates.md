# Quality gates, labels and reporting

Run these against every output. Compare against the reference photos, not memory. One failed
must-pass box fails the candidate; record the failed box.

## Core scorecard (every raster image)

```
QA SCORECARD (copy per candidate)
candidate:         <file>
product fidelity:  pass / fail -> failed box(es): ...
packaging removal: pass / fail -> ...
realism:           pass / fail -> ...
scene:             pass / fail -> ...
decision:          ship / repair <defect> / regenerate / stop and report
```

**Product fidelity** — all must pass:
- [ ] Same silhouette and proportions
- [ ] Same colour and finish (no drift warmer/cooler, no extra gloss or matte)
- [ ] Same counts: cushions, drawers, doors, legs, shelves, handles, buttons, casters
- [ ] Same state: doors, drawers, lids open or closed as in the reference
- [ ] Logos or text on the product match the reference, or are absent if unreadable
- [ ] Signature details intact (stitching, hardware, pattern, joints)
- [ ] No invented parts, patterns or text
- [ ] No packaging remnants (film wrinkles, glare, labels, tape, corner guards)

**Packaging removal:** every temporary film, tag, guard, label and piece of clutter is gone; permanent
glass/acrylic/gloss/vinyl stays.

**Realism:** contact shadows at the contact surface (no floating); shadow direction matches light;
perspective consistent; plausible reflections; natural textures; plausible scale; hands/plants
not malformed.

**Scene:** supports the product without competing focus; no added text, price, watermark, border or
unrequested people; product fully in frame with margin.

## Local ComfyUI gate (adds to the core scorecard)

- [ ] **Product-pixel protection applied before scoring**: product mask → bbox-aligned composite →
      Snapback → deterministic logo/text overlay → 100% crop + OCR QA. A candidate without it fails
      Product fidelity.
- [ ] Reference and candidate are on the same canvas for Snapback; product bbox scale/position
      compared before compositing (an in-place prompt can rescale the product ~12%).
- [ ] No packaging-covered reference area pasted back by the composite.
- [ ] For a 3D-style still: Snapback-only on a same-size fitted reference canvas was run as the
      mandatory pass and the report says it restored nothing; the candidate is judged on QA.
- [ ] Logos/labels checked at 100% crop (OCR where present); generated lettering is not trusted.
- [ ] Upscale, if run, happened after a pass and was re-checked at 100% for ringing/letter changes.
- [ ] Report: `Local — FLUX.2 klein 4B FP8` or `FLUX 3 Image Klein INT8`; seeds, steps, size,
      upscale, protection steps, `run.json` kept.

**klein4b → flux3 rule:** run flux3 when all klein4b candidates fail QA on the same product detail or
the user asks for it. Run 1–3 flux3 candidates with the same caption/reference order; protect and
score them identically. If flux3 made the chosen image, attach the FLUX Kommunity line.

**Local quality statement:** Local candidates are below paid-frontier quality; never describe them as
frontier quality.

## Blender true-3D gate

- [ ] Model source recorded: supplied file name, or **approximate model from the reference photos**.
- [ ] Supplied model inspected against references; missing parts/textures/scale mismatches listed.
- [ ] Approximate model built only after explicit opt-in and eligibility check; builder script kept
      beside the deliverable; not presented as measured or a scan.
- [ ] Blender freshness checked; version recorded. Missing/outdated/unaccepted build was installed or
      updated only after explicit consent. Release index unreachable → explicit OK, marked unverified.
- [ ] Studio render passes the product-fidelity boxes against the references (not merely against the
      model): silhouette, proportion, colour/finish, counts, state, signature details, logos/text.
- [ ] Contact shadow grounded, nothing floating, reflections plausible, product alone.
- [ ] Labels in deliverable text and metadata, never painted on the image.

## 3D-style still gate

- [ ] Generated from `assets/3d-render-brief.md` with the Product Lock (without `Uncertain:`),
      references in order and the grounding line.
- [ ] Passes the core scorecard; when Local generated it, passes the Local ComfyUI gate too.
- [ ] Labelled a 3D-style AI render / CGI visualization, never a Blender render or real geometry.

## Interactive viewer gate

- [ ] Input is a real GLB: user-supplied mesh (converted to GLB with Blender if needed) or an
      approximate GLB built under the opt-in eligibility rules.
- [ ] Single self-contained HTML: three.js runtime and GLB embedded; works from `file://`; no CDN,
      external script, font, image or network request.
- [ ] `node scripts/test_viewer.mjs` passes every box and `test-results.json` is saved: loads without
      console errors, model geometry/materials parse, zero external requests, drag rotates and stops
      auto-rotate, wheel/pinch zooms, right-drag pans, reset and double-click reset, wireframe toggles,
      PNG snapshot saves, keyboard shortcuts work, mobile controls and honesty labels stay visible.
- [ ] Geometry, part counts, colours and materials checked against references and Product Lock;
      unseen or guessed parts listed.
- [ ] Honesty labels visible in the desktop and mobile HUD and in the README.
- [ ] Deliver HTML + GLB + builder (if approximate) + QA screenshots/results together.

If the headless test fails, fix and rerun. An untested viewer is not delivered as complete; if no
Chrome/Edge exists, ask before installing a browser or report the gate blocked.

## Exact labels

Use these verbatim in the deliverable text, metadata and README:

- 3D still: **"3D render / CGI visualization — not a photograph."**
- Approximate model: **"Approximate 3D model — built from your reference photos; not a measured
  replica or scan. Unseen parts are simplified or guessed."**
- Supplied model: **"3D model supplied by the user — geometry and materials are the user's own."**
- Viewer HUD and README add: **"Interactive 3D visualization — not a photograph."**
- FLUX 3 output: **"FLUX 3 Image Klein — FLUX Kommunity licence: use only while annual revenue is
  under US$5M; review every output before use; disclose AI use where required; never train on its
  outputs; no LoRA on its weights."**
- Local raster: **"Product-pixel protection: applied"** with the steps that ran.

## Reporting checklist

1. Route and output file paths.
2. Backend and model (precision, seeds, steps, size, upscale) for rasters; Blender version and model
   provenance for Blender; GLB provenance and headless-test summary for viewers.
3. QA table per candidate/output, including residual defects and failed boxes.
4. Honesty labels and licence line where triggered.
5. Settings used (backend, references in order, aspect ratio).
6. Fallback or blocker: which route was originally requested, why it changed, what the user must do.

## Marketplace disclosure

Marketplace rules change and differ by platform. Remind the user that AI/CGI disclosure and metadata
requirements may apply (for example, some platforms require an unedited real photo alongside AI/CGI
images, or AI-disclosure metadata tags), and tell them to check the current rules for the store they
sell on. Never paint a label onto the image itself: labels go in the deliverable text and metadata.
