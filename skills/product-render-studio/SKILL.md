---
name: product-render-studio
description: "Advanced product rendering: Local ComfyUI lifestyle shots (FLUX.2 klein 4B primary, FLUX 3 second opinion, mandatory product-pixel protection, optional 4x-ESRGAN upscale), 3D product renders (Blender true-3D from a supplied or opt-in approximate model, or a 3D-style still) and self-contained offline three.js interactive 3D viewers built from a GLB. Use when the user asks for Local/ComfyUI/zero-cost/offline image generation, FLUX models, pixel protection or Snapback, a 3D product render, Blender, a supplied GLB or model, an interactive or rotate-in-browser viewer, or a lifestyle shot combined with any of these. Not for ordinary OpenCode lifestyle photos or brief-only prompt requests (use product-lifestyle-photography), single-part edits (use product-part-edit), or scenes with no product to preserve."
metadata:
  version: "1.0.0"
---

# Product Render Studio

Advanced product rendering beyond the default OpenCode image tool: Local ComfyUI for zero-extra-cost raster shots, true-3D and 3D-style stills, and self-contained offline interactive 3D viewers. The product is a real item customers will buy, so fidelity outranks everything; scene, mood and style are free. For an ordinary lifestyle photo or prompt on OpenCode, use `product-lifestyle-photography` instead.

## Be honest about limits

- **Local output is below paid-frontier quality.** FLUX.2 klein 4B on this 8 GB card drifts on product details more often than frontier tools. Every Local candidate passes mandatory product-pixel protection and the same QA gate; never present it as frontier quality.
- **FLUX 3 Image Klein carries the FLUX Kommunity licence.** Use it only while annual revenue is under US$5M; review every output before use; disclose AI use where required; never train on its outputs; no LoRA on its weights.
- **A 3D render is a visualization, not a photograph.** A 3D-style still is AI-generated and carries the same fidelity risks as any raster candidate. A Blender render is only as faithful as its model: a supplied model is the user's own geometry (check it against the references); an approximate model is a simplification, not a measured replica or scan.
- **Never install or download without asking.** ComfyUI, model weights, Blender, browsers, npm packages and AI 3D services are installed or downloaded only with explicit user consent. Starting the already-installed ComfyUI server is part of a Local run. The viewer runtime is bundled and pinned, so building or opening a viewer needs no network.

## Choose the route

| Request | Route | OpenCode role |
|---|---|---|
| Local/ComfyUI/zero-cost/offline lifestyle shot, variant or restyle | Local workflow (A) | Fallback only |
| "FLUX 3" or second opinion | Local flux3 after klein4b fails, or directly when asked (A) | Fallback only |
| 3D render with a supplied model | Blender true-3D (B) | None |
| "3D render", no model | 3D-style still on the raster backend, or opt-in approximate Blender if eligible (B) | Raster engine if chosen or Local fails |
| Interactive 3D viewer | Real GLB → viewer build and test (C) | None |
| Lifestyle shot combined with any route above | This skill owns the whole request; run each requested branch | Raster engine where its backend is used |

## Opening questions and saved state

State lives in `C:\Users\abdal\.config\opencode\skill-settings\product-render-studio.json` (`PRS_SETTINGS_PATH` overrides). Check it with `python scripts/image_backend.py get` (use `status` for stack readiness) only when a raster engine may be needed. A supplied-GLB viewer or supplied-model Blender render needs no backend. Only the backend and Local paths are remembered; output type and model source are never remembered.

- **No saved choice and a raster output is needed.** Add one line to the opening batch: **"Image engine for this skill: Local ComfyUI (default) or OpenCode? (default: Local)"**. Answered → save `asked`. Unanswered → use Local if ready, otherwise OpenCode, and save whichever ran `unanswered`. Never block; when the whole job is one reply, print the line then proceed with the default.
- **Saved choice.** Do not ask; use it silently and report it in the deliverable.
- **Switching.** "Use OpenCode from now on", "always use Local" → use it now and save `switched`. "Use OpenCode for this run only" / "this once" → one-run override, no write. "Which backend?" → report the saved choice.
- **Opening batch, 3D.** Ask only when the request is under-specified, one line per missing fact, default first:
  - "3D render" with no deliverable named → **"3D still or interactive 3D viewer? (default: 3D still)"**.
  - 3D still or viewer with no model mentioned → **"Do you have a model file (GLB/OBJ/FBX/STL/.blend)? If not, a 3D-style still is the default. I can build an approximate Blender model only for simple hard-surface products and only if you opt in."** Never opt in on the user's behalf.
  - A viewer with no model is possible only for an eligible product with explicit opt-in; otherwise ask for a GLB or offer a 3D still.
- **Do not ask about 3D on every Local lifestyle run.** Act only on what the user requested, or ask the disambiguation line when "3D render" is ambiguous.

## Core workflow (self-contained)

1. **Audit the references.** Per image: angle, visible surfaces, packaging vs. product, lighting/colour cast, quality. Number them with roles for citation. Flag unseen sides (never invent), warehouse/plastic colour cast, conflicting variants (stop and ask), and low quality (say risk is higher). For a supplied model, inspect it now against the references: parts, counts, proportions, materials, missing textures; list mismatches before rendering. For an approximate model or viewer, record unseen/guessed parts now for the label.
2. **Write the Product Lock** with the template and category extras in `references/product-lock.md`: Type, Silhouette, Colour(s), Materials/finish, Countable parts, State shown, Signature detail, Text/logos, Proportions, Not visible, Uncertain. Use supplied measurements; otherwise describe proportions relatively. `Uncertain:` stays out of the prompt — it is for the user-facing Lock and flags only; the prompt repeats every other line and puts anything to avoid in `Not visible:` or the avoid list. Count seams, panels, legs, casters, buttons and rows on the photo itself; when a count is not readable, describe the pattern without a number and put the number under `Uncertain`. Hardware seen through translucent mesh or glass is hardware, not a surface pattern.
3. **Remove temporary packaging**: film, bags, corner guards, foam, cardboard, tape, shipping labels, stickers, tags, silica packs, clutter. Keep permanent glass, acrylic, vinyl, gloss lacquer, built-in covers and protective feet; if unsure, ask. Never composite a reference area still covered by packaging.
4. **Design and prompt.** For a lifestyle shot, follow `references/product-lock.md` and write one full caption: reference roles first, then every Lock line except `Uncertain:`, scene, light, camera, quality, a short avoid list and the grounding line "Where this description and the reference images disagree, follow the reference images." Keep the prompt free of guesses. For 3D, use the studio look below. For a viewer, use the Product Lock to verify the GLB instead of writing a caption.
5. **Gate the result** with `references/qa-gates.md`: product fidelity, packaging removal, realism/scene (for rasters), plus the route checks below. One failed must-pass box fails the candidate. Record the box, repair the best candidate instead of rerolling, composite what generation cannot hold, and stop after two failed repairs on the same detail.

## A. Local ComfyUI raster

Read `references/local-comfyui.md` before the first run. It covers the stack, commands, caption rules, calibration summary and error codes.

1. **Check readiness** with `python scripts/image_backend.py status` / `python scripts/local_image.py status`. If not ready or a run fails, follow the fallback table; never install or download unasked.
2. **Generate with klein4b first**: `local_image.py run --refs <refs...> --prompt-file <caption.txt> --out-dir <dir> --model klein4b --candidates 3 --size 1024 --aspect 4:5`. The script starts the installed server if needed and writes candidates plus `run.json` (model, precision, seeds, steps, timings).
3. **Product-pixel protection is mandatory before scoring.** Restore the product from the reference: product mask → bbox-aligned composite → Snapback → deterministic logo/text overlay → 100% crop + OCR QA. A candidate without it fails Product fidelity. Follow the bbox, same-canvas and packaging caveats in `references/local-comfyui.md`. For a 3D-style still the pose changes, so run Snapback-only on a same-size fitted reference canvas as the mandatory pass, record that it restored nothing, and judge strictly on QA.
4. **Score each protected candidate** with `references/qa-gates.md` and inspect 100% crops. If all klein4b candidates fail on the same product detail (or the user asks), run 1–3 **flux3** candidates, protect and score them the same way. A flux3 output carries the FLUX Kommunity line in the report.
5. **Upscale only after a pass**: optional `--upscale 2048` (or `4096`) with 4x-ESRGAN, then re-check labels, logos and colour at 100%. If it rings or re-invents letters, drop the upscale.
6. **Report** backend `Local — FLUX.2 klein 4B FP8` or `FLUX 3 Image Klein INT8`, seeds, steps, size, upscale, protection applied, QA and any residual defects. Keep `run.json` with the deliverable.

## B. 3D still

**Supplied model (preferred).** Use Blender headless via `scripts/blender_studio_render.py`; read `references/blender-render.md`. Before every render run `python scripts/check_blender.py --json`:

- `ok` → render.
- `missing`, `outdated` or `unaccepted` → **ask the user before installing/updating** (package manager first, official portable archive as fallback). Only install or update on explicit yes; never silently download. If declined or install/update fails, fall back to a 3D-style still if a raster engine works, or hand off the prompt.
- `unverified` (release index unreachable) → say "couldn't verify Blender is current"; proceed only on explicit OK and record `Blender <version> (unverified)`.

Render the supplied model as-is, record the Blender version and supplied file name, run the fidelity gate against the references, label and report mismatches.

**No model: 3D-style still (default).** Generate from `assets/3d-render-brief.md` (Product Lock without `Uncertain:`, references in order, grounding line) on the chosen raster backend. If Local made it, product-pixel protection and the raster gate still apply. Label it as a 3D-style AI render, never as real geometry.

**No model: approximate Blender model (opt-in only).** Eligible only when all hold: rigid single product from basic geometric forms; simple solid/PBR colours or procedural bump; no upholstery, weave, fur, plants or organic forms; no fine pattern, stitching, logo or text that must be exact; no glass, refraction or complex transparency. If eligible, ask the one-line opt-in; only on yes write a product-specific builder (start from `assets/approx-model-template.py`), save the builder beside the deliverable, check silhouette and part counts against the references, then render. Label approximate.

## C. Interactive 3D viewer

The viewer needs a real mesh. Use a supplied GLB/glTF (convert OBJ/FBX/STL/.blend to GLB with Blender when available), or an approximate GLB built under the opt-in rules in B. No model and no opt-in → ask for a GLB, or offer a 3D still instead.

1. **Build** the single-file offline HTML with `node scripts/build_viewer.mjs --glb <file.glb> --out <viewer.html> --title "<name>" --provenance supplied|approx --disclaimer "<honesty line>" --unseen "<unseen parts note>" --save-name <name>.png`. The script inlines the pinned three.js runtime and the GLB as base64; the HTML works from `file://` with no network.
2. **Test headless** with `node scripts/test_viewer.mjs --html <viewer.html> --out-dir <qa-dir> --expected-badge "<badge>" --expected-disclaimer "<line>" --save-name <name>.png`. The gate requires: loads from `file://`; zero console errors or failed resource loads; zero external requests; GLB parses with geometry and materials; drag rotates (and stops auto-rotate), wheel/pinch zooms, right-drag pans, reset and double-click reset, wireframe toggles, PNG snapshot saves, keyboard shortcuts work, mobile layout keeps controls and labels visible. Save screenshots and `test-results.json` with the deliverable. If the test fails, fix and rerun; never call it done untested. If no Chrome/Edge is installed, ask before installing or report the gate blocked.
3. **Label in the HUD and README** (see below), and keep the GLB, builder script (if approximate), HTML, QA screenshots and test results together.

## Fallback rules

| Situation | Action | Saved choice |
|---|---|---|
| Local chosen/requested, not ready or fails, OpenCode works | Say why, use OpenCode for this run, same QA gate | unchanged |
| OpenCode chosen, its call fails, Local ready | Say why, use Local for this run with mandatory protection and QA; save `local` / `fallback` | `local` |
| Either chosen raster engine fails and the other is unavailable | Report the error plainly; deliver the prompt/brief hand-off with the must-pass checklist; QA "not run"; invent no candidate | unchanged |
| Blender missing/outdated/unaccepted | Ask before install/update; if declined or failed → 3D-style still if a raster engine works, else hand-off prompt | — |
| Blender release index unreachable | Proceed only on explicit user OK; mark the render unverified | — |
| Viewer has no mesh, or headless test cannot run | Ask for a GLB / offer 3D still; or ask before installing a browser; an untested viewer is not delivered as complete | — |

A failed image call — billing/balance, quota, safety block, outage, or no file returned — is not a reason to guess, retry blindly or invent a candidate. Report the error, hand off the prompt/brief with the checklist, and mark QA "not run". Never fall back to an unlabelled substitute.

## Quality gates, labels and reporting

**Must-pass by output**
- **Raster (Local or OpenCode 3D-style):** product fidelity (silhouette/proportions, colour/finish, counts, state, signature details, logos/text, no invented parts), packaging removed, realism/contact shadows/perspective, scene supports the product without added text/watermarks. Local adds protection applied + 100% crop/OCR check.
- **Blender still:** product matches references, not just the model; model provenance and Blender version recorded; supplied-model mismatch or approximate simplifications flagged; grounded contact shadow, plausible reflections.
- **Viewer:** all headless-test boxes pass; geometry, materials and part counts checked against references; guessed or unseen parts listed; honesty label visible on desktop and mobile HUD and in the README; no external URL in the HTML.

**Exact honesty wording**
- Every 3D still: **"3D render / CGI visualization — not a photograph."** Never paint the label onto the image; put it in the deliverable text and metadata.
- Approximate model: **"Approximate 3D model — built from your reference photos; not a measured replica or scan. Unseen parts are simplified or guessed."**
- Supplied model: **"3D model supplied by the user — geometry and materials are the user's own."**
- Viewer HUD and README add: **"Interactive 3D visualization — not a photograph."**
- When flux3 made an image: **"FLUX 3 Image Klein — FLUX Kommunity licence: use only while annual revenue is under US$5M; review every output before use; disclose AI use where required; never train on its outputs; no LoRA on its weights."**
- Report **"Product-pixel protection: applied"** with the steps that ran; report **"Product-pixel protection: not applied"** only when no Local candidate was made.

**Marketplace note:** AI/CGI disclosure rules still apply; check the platform's current rules and tell the user what applies where they sell.

**Report every run:** route and output files; backend and model details (precision, seeds, steps, size, upscale) for rasters; Blender version and model provenance for Blender; GLB provenance and headless-test result for viewers; QA table with residuals; honesty labels; licence line when flux3 was used; settings used.

## Reference files

- `references/local-comfyui.md`: Local stack, commands, caption, protection, upscale, models, licences, errors, calibration
- `references/blender-render.md`: supplied vs opt-in approximate models, Blender freshness/consent, studio render, QA and labels
- `references/viewer.md`: viewer build inputs, labels, HUD copy, test gate and delivery checklist
- `references/qa-gates.md`: core scorecard, advanced gates, reporting and marketplace disclosure
- `references/product-lock.md`: compact Product Lock, packaging and scene/prompt rules (self-contained copy)
- `references/handoff.md`: 3D-style brief, MCP last resort, Blender hand-off and prompt packaging
- `assets/3d-render-brief.md`, `assets/comfy/*.json`, `assets/viewer/*`, `assets/approx-model-template.py`
- `scripts/`: `local_image.py`, `image_backend.py`, `check_blender.py`, `blender_studio_render.py`, `build_viewer.mjs`, `test_viewer.mjs`, `qa_sheet.py`
- `GLOSSARY.md`: shared and route-specific terms
- `evals/`: trigger, backend and viewer tests
