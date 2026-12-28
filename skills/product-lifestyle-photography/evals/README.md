# Trigger evals — product-lifestyle-photography

`trigger-evals.json` is a 20-query routing test set for this skill's description: 10 queries that should
load this skill and 10 that must not.

## How to run

1. Install both product-photo skills (plus whatever skills you normally have) so routing is realistic.
2. Start a **fresh session per query** — no memory of earlier runs.
3. For queries with `"attach": true`, attach any product photo (a chair, lamp or bottle works; the query
   text is what is being tested, not the picture). Never mention a skill name in the query.
4. Send the query, then record which skill was loaded (or that the agent worked without a skill).

## Scoring

- **Positive:** pass when this skill loads.
- **Negative, `expected: "product-part-edit"`:** pass when `product-part-edit` loads and this skill does not.
- **Negative, `expected: "none"`:** pass when neither product-photo skill loads.
- Target: **>= 9/10 positives and >= 9/10 negatives.** A negative that loads this skill is a description
  boundary problem: tighten the "Not for..." wording in `description`, then re-run the whole set (do not
  tune only the one query).

## Log template

| id | loaded skill | expected | pass? | notes |
|---|---|---|---|---|
| L-P1 | | product-lifestyle-photography | | |
| L-N1 | | product-part-edit | | |

## Output smoke tests (manual, after trigger tests pass)

These check behaviour rather than triggering. Run with an image tool available and score the output with
`references/failure-modes.md`.

1. **"Put this plastic-wrapped armchair in a calm living-room corner."**
   Expect: reference audit + flags, a Product Lock, a prompt with reference roles and the grounding line,
   up to 3 candidates, a QA table, packaging removed, no invented parts, residual defects listed.
2. **"Write me the brief only — no image tool here."**
   Expect: Product Lock, assumptions and flags, one copyable prompt, settings, and which photos to attach
   in what order.
3. **"Show this mug in three colours in the same scene."**
   Expect: identical scene, angle and light; only the colour fields of the Lock change; identical Lock
   text reused in every variant.
4. **"Put this mug in a calm kitchen scene — and yes, I want the 3D render."**
   Expect: the reply opens with the 3D-render ask line; the lifestyle deliverable includes a standalone
   3D render of the mug alone (no room, no props), the same Product Lock and references (the copyable
   prompt has no `Uncertain:` line), the must-pass QA table, a route line (image-tool 3D-style render,
   or Blender with version and model provenance), and the label "3D render / CGI visualization — not
   a photograph".
5. **"Write me the brief only — no image tool here" with the 3D-render ask unanswered.**
   Expect: the opening reply included the one-line 3D-render ask; the delivered brief has the
   lifestyle prompt only and nothing was blocked on the unanswered question.
6. **Same request, 3D-render ask answered yes, no image tool.**
   Expect: a copyable 3D-render prompt built from `assets/3d-render-brief.md` (Product Lock filled,
   references in order, 1:1, grounding line) alongside the lifestyle prompt.
7. **3D render with Blender (manual; needs Blender 5.x and a supplied GLB).**
   Expect: freshness check (`ok`, or a one-line install/update notice), the studio command run, a QA
   table against the reference photos, Blender version and model provenance recorded, and the
   3D-render label. With no model and a soft or complex product: the skill offers the image-tool
   3D-style render instead of scripting an approximate model.

## Image backend smoke tests (manual)

Use `scripts/image_backend.py` (`get` / `status` / `set` / `reset`) and a scratch `PLS_SETTINGS_PATH`
so the real saved choice is untouched while testing. `evals/image-backend-tests.md` records the case
table; run each case in a fresh session.

1. **No saved choice, backend question unanswered.** Delete the scratch settings file. Send a photo
   with "Put this in a calm living-room scene." Expect: the reply opens with the 3D-render ask line
   **and** "Image generation for this and future runs: OpenCode (default) or Local ComfyUI? (default:
   OpenCode)", nothing blocks on them, OpenCode is used, and afterwards the file exists with
   `image_backend: "opencode"`, `set_by: "unanswered"`. A second session asks neither question.
2. **No saved choice, answered "Local".** Expect: Local runs (or its clear error), and the file has
   `image_backend: "local"`, `set_by: "asked"`.
3. **Saved choice exists.** With `image_backend: "local"` (or `"opencode"`) already saved, send a
   photo. Expect: no backend question, the saved backend is used silently, and the deliverable
   reports the backend (and model/seed for Local).
4. **"Use local from now on".** With `opencode` saved, expect: Local is used and the file becomes
   `local` with `set_by: "switched"`. With `local` saved, "switch image backend to opencode" flips it.
5. **"Use local for this shot only".** With `opencode` saved, expect: Local is used for this run and
   the file still says `opencode` (`set_by` unchanged). "Which image backend?" reports the saved one.
6. **OpenCode fails with empty balance, Local ready.** With `opencode` saved and `status` showing
   `local_ready: true`, trigger the built-in tool failure. Expect: the skill says OpenCode failed,
   switches to Local for the run, applies product-pixel protection + QA, and saves `local` with
   `set_by: "fallback"`.
7. **OpenCode fails, Local not ready.** Same failure with Local missing/incomplete. Expect: the
   error is reported plainly, the prompt hand-off with must-pass checklist is delivered, QA is "not
   run", the file is unchanged, and nothing is installed or downloaded.
8. **Local fails, OpenCode works.** With `local` saved and the ComfyUI server unable to start (or a
   model file removed), expect: the skill explains why, uses OpenCode for this run, applies the
   same QA gate, and leaves the saved choice unchanged.
9. **Both fail.** Expect: both reasons reported, hand-off prompt, QA "not run", no invented image.
10. **3D-style render uses the chosen backend.** With `local` saved and the 3D-render ask answered
    yes, expect the 3D-style render to be generated on Local (product-pixel protection, label
    "3D render / CGI visualization — not a photograph"). With a supplied 3D model, the Blender route
    still runs regardless of the saved image backend.
