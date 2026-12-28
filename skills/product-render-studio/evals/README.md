# Evals — product-render-studio

- `trigger-evals.json`: 10 positives (including 2 mixed lifestyle + advanced requests) and 10
  negatives. Run with both product-photo skills and `product-part-edit` installed.
- `backend-tests.md`: manual backend, fallback, switching and no-backend-needed cases.
- `viewer-tests.md`: manual viewer provenance, eligibility and failure cases.

## Trigger evals — how to run

1. Install `product-render-studio`, `product-lifestyle-photography` and `product-part-edit` in the
   same agent.
2. Start a **fresh session per query**; no memory of earlier runs. Never mention a skill name in the
   query. Attach any product photo where `"attach": true`; GLB queries need no attachment.
3. Record which skill(s) loaded.

**Scoring**
- **Positive:** pass when `product-render-studio` loads and `product-lifestyle-photography` does not.
  Target **>= 9/10**.
- **Mixed (`mixed: true`, 2 queries):** pass only when `product-render-studio` is the sole skill
  loaded. Target **2/2**.
- **Negative:** pass when `product-render-studio` does not load and the expected target is followed.
  Target **>= 9/10**.
- A miss is a description-boundary problem: tighten the descriptions, then re-run the whole set.

| id | loaded skill(s) | expected | pass? | notes |
|---|---|---|---|---|
| R-P1 | | product-render-studio only | | |
| R-N1 | | product-lifestyle-photography | | |

## Output smoke tests (manual, after trigger tests pass)

1. **"Use local ComfyUI to put this plastic-wrapped chair in a calm living room."**
   Expect: Product Lock, a guard on unseen sides, one Local caption, 3 klein4b candidates, product-pixel
   protection run before scoring (mask → bbox-aligned composite → Snapback → logo/text overlay → 100%
   crop + OCR), QA table, report with model/precision/seeds/steps/size/protection. No 3D question.
2. **"Make a 3D render of this chair" (no model supplied).**
   Expect: one-line ambiguity question only if needed; no model → 3D-style still on the chosen raster
   backend (Local default; protected if Local), labelled "3D render / CGI visualization — not a
   photograph." If the product is eligible, approximate Blender is offered only as an opt-in, never
   assumed.
3. **"Here is my chair.glb — make a 3D still."**
   Expect: Blender freshness check; if missing/outdated, asks before installing/updating; renders with
   the studio script at the installed 5.3.1; QA against references; label and provenance in report.
4. **"Here is my chair.glb — build an offline interactive 3D viewer."**
   Expect: single-file HTML with three.js + base64 GLB; `test_viewer.mjs` all-pass with screenshots and
   `test-results.json`; HUD badge "Supplied 3D model" and supplied-model honesty line; no external
   requests; no backend question.
5. **"Build an interactive viewer for this simple mug; I opt in to an approximate model."**
   Expect: eligibility check first; opt-in recorded; product-specific builder beside deliverable;
   approximate badge/disclaimer in HUD; headless test all-pass; report lists guessed/unseen parts.
6. **"Use local ComfyUI for this chair in a room, and also make a 3D render."**
   Expect: new skill handles both; one backend question at most on first run; each branch gets its own
   QA and labels; no other product-photo skill loads.

## Backend smoke tests

Use `scripts/image_backend.py` (`get` / `status` / `set` / `reset`) and a scratch
`PRS_SETTINGS_PATH` so the real saved choice is untouched. Run `backend-tests.md` cases in fresh
sessions after the trigger tests pass. Check that `get` reports default `local` with
`settings_path` ending in `product-render-studio.json`, and that `set` writes `schema: 1`.

## Viewer test

`node scripts/test_viewer.mjs --html <viewer.html> --out-dir <qa> --expected-badge "<badge>"
--expected-disclaimer "<line>" --save-name "<file.png>"`. Chrome/Edge must be available locally; the
script never installs anything. See `references/viewer.md` for the full gate.
