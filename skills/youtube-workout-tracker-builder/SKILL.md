---
name: youtube-workout-tracker-builder
description: Turn YouTube workout playlists into a polished, single-file interactive workout tracker — representative still-frame screenshots, muscle heat maps, multi-set weight/rep logging, last-time stats, session history and JSON backup — for any set of training sessions (Upper/Lower, Push/Pull/Legs, Full body A/B, Session 1/2, a single session). Use when given workout playlist links or when asked to build, restyle or extend an HTML gym log / workout tracker with exercise screenshots and muscle maps.
---

# YouTube Workout Tracker Builder

Builds one portable `workout-tracker.html` from YouTube playlists + a curated `config.json` using the scripts in `scripts/` and the template in `assets/template.html`.

**Sessions are arbitrary.** A "day" is any training session. One session, or 2–6 sessions with any ids, labels and order (e.g. `push`/`pull`/`legs`, `full-a`/`full-b`, `upper`/`lower`, `session-1`/`session-2`). Nothing in the scripts, template or QA assumes upper/lower — drive everything from `config.json`.

## Product contract (non-negotiable)

1. **Single-file HTML** — works from `file://`; no remote images, no iframes, no external scripts. Only Google Fonts and YouTube links use the network.
2. **Editorial training-log design** — light paper background, Archivo + DM Sans, one accent per session (cobalt, ember, moss, plum, teal, graphite), generous spacing, responsive to 320 px with no horizontal overflow. See `references/design-system.md`.
3. **Playlist order preserved** — sections in playlist order (typically Warm-up then Main workout); every row shows index, still, title, tag pill, optional `Form tips` pill, channel · duration, and `Last time: …` once history exists.
4. **Every exercise has a representative, embedded still frame** (480×270 JPEG, base64, taken from its linked video) that is **100% unobstructed**: no overlay, no play badge, no icon, no pseudo-element on top of the image — at rest and on hover.
5. **Play button lives outside the image**, beside the exercise title. Clicking the still *or* the play button opens the in-app **preview dialog**: large still, title, channel · duration · section · session, tags, provenance line and a prominent `Open on YouTube` link (`target="_blank" rel="noopener noreferrer"`, watch URL with `&list=<playlistId>`). **Never embed a YouTube iframe** — players fail on `file://` (error 153 / black box).
6. **Muscle heat map per row** (front + back silhouette, 3 levels) opening a detail dialog: large figure, Low/Medium/High legend, `Primary movers` / `Secondary movers` / `Also worked` groups with contextual labels, estimate disclaimer and `Watch form video` link.
7. **Logging — multi-set** — every exercise (warm-ups included) logs an ordered list of **sets** (weight + reps, both optional: reps-only = bodyweight, weight-only = loaded hold; empty rows are discarded; cap 20 sets). The card's log cell is a **set strip**: one chip per set (`60×10`; `15 reps`; `60 kg`; the unit comes from the top-bar toggle) plus a `+` chip that appends a cloned set; an exercise with no sets shows a dashed `+ Add set` chip. Tapping a chip or `+` opens the **set dialog** (native `<dialog>`, same modal family): rows `Set 1…`, live autosave to `localStorage`, new rows clone the previous set, Enter walks weight → reps → next cloned row, removal is immediate with an Undo toast inside the dialog, a live footer shows `N sets · volume`, blank rows are dropped on close, 20-set cap note. Done stays exercise-level: check button, progress ring and section pills are unchanged; `Log workout` stores checked exercises with their sets to history, clears checks, keeps sets prefilled and updates `Last time`; `Reset checks` clears checks only. `Last time:` and history values use grouped training-log notation (`60 kg × 10, 10 · 62.5 kg × 8`; `15, 12 reps`; `60 kg`; `Done`); the kg/lb toggle converts chips, dialog fields and `Last time` while storage stays kg.
8. **History dialog** — sessions with summary stats (sessions, exercises, total volume summed over every set, per-session split), grouped items using the grouped set notation, delete entry with Undo toast placed inside the open dialog, Export JSON (`version: 2`, sets arrays), Import JSON (v2 and legacy v1 backups; validation + specific errors + confirmation), Reset all data (confirmation, danger button). Storage schema is version 2; v1 local data and v1 backups migrate losslessly to one-set lists on load/import.
9. **Accessibility & robustness** — native `<dialog>`, labelled controls (no unnamed buttons/links/inputs in the a11y tree), no duplicate ids, skip link first in tab order, roving-tabindex day tabs with arrow/Home/End keys, focus return after dialogs, `prefers-reduced-motion`, zero console errors.
10. **Distinct storage key per build** — never ship `dud-log-v1` (reference baseline key); QA asserts the configured key.

## Pipeline

```
playlists ─▶ fetch_playlists.py ─▶ work/playlist-meta.json
                                       │ init_config.py
                                       ▼
                                 config.json  ◀── curate names, tags, blurbs, heat, shot overrides
                                       │
 fetch_stills.py ─▶ work/stills/{clips,candidates/<id>/frame-NN.jpg,sheets/<id>.jpg,stills-index.json}
                                       │ inspect contact sheets, write "shot" overrides in config.json
                                       ▼
 process_stills.py ─▶ screenshots/<videoId>.jpg (480×270) + manifest.json + contact-sheet.jpg
                                       │
 build_app.py ─▶ workout-tracker.html          qa_tracker.mjs ─▶ evidence/*.png + qa-results.json
```

Scripts live in `scripts/` next to this file (resolve relative to the skill directory). Needs Python 3.10+ with Pillow + OpenCV, `yt-dlp` (`python -m yt_dlp`), `ffmpeg` (merging), Node 18+ with `playwright-core` (pass `--playwright <module path>` or set `PLAYWRIGHT_MODULE`).

## Steps

### 1. Write the plan, then fetch playlist metadata

Agree the working directory (`<workspace>/skill-test/` or similar), session ids/labels and storage key. Build and QA in that working directory; the final deliverable `workout-tracker.html` is copied to `H:\SkillsOutput\youtube-workout-tracker-builder\workout-tracker.html` (default output path; if `H:` is unavailable keep it in the working directory) and that path is reported. Then:

```bash
python scripts/fetch_playlists.py \
  --playlist "upper=https://www.youtube.com/playlist?list=PL…" \
  --playlist "lower=https://www.youtube.com/playlist?list=PL…" \
  --out work/playlist-meta.json
```

Reads `ytInitialData` (`lockupViewModel`, legacy `playlistVideoRenderer`), follows `continuationItemViewModel` tokens via `youtubei/v1/browse`. **Done when:** printed video counts/order match what the user expects (open the playlists if unsure) and every entry has id, title, channel, duration.

### 2. Generate a draft config

```bash
python scripts/init_config.py --meta work/playlist-meta.json --out config.json \
  --app-name "Dud Log" --title "Dud Log — Workout Tracker" --description "…" \
  --storage-key "dud-log-skill-test-v1" --export-prefix "dud-log-backup" --export-app "dud-log" \
  --day "upper=Upper day:cobalt" --day "lower=Lower day:ember" \
  --warmup "upper=7,lower=6"
```

Pass one `--day ID=Tab label[:theme]` per session in playlist order, and give explicit warm-up counts per session (the keyword heuristic is only a rough draft). Schema and every optional field: `references/config-schema.md`. **Done when:** the script reports the expected exercises per section for every session.

### 3. Curate the config

Edit `config.json`:
- `tabLabel` (full, e.g. `Push day`), optional `tabShort` (short, e.g. `Push`; auto-derived when omitted), `title`, `heroWord`, `heroSuffix`, `description`, `theme`, section `title`/`blurb`.
- Per exercise: clean `name`, `tag`, optional `"tip": true` (→ `Form tips` pill), `sourceTitle` (real YouTube title, used in tooltips/aria/provenance), `heat` + `heatLabels` (see `references/muscle-mapping.md`).
- Leave `shot` out for now (step 4 fills it).

**Done when:** no `"tag": "General"` placeholders remain, every exercise has 3–6 heat keys with a label per key, and `build_app.py --strict` (step 6) will have nothing to complain about on text fields.

### 4. Fetch stills and curate screenshots

```bash
python scripts/fetch_stills.py --config config.json --work work/stills          # all exercises
python scripts/fetch_stills.py --config config.json --work work/stills --only <id>,<id> --force
```

Downloads a short clip per video with `yt-dlp` (default client, ~480p+; falls back to `android_vr`, then to a thumbnail-only sheet), samples 12–16 frames sequentially with OpenCV into `work/stills/candidates/<id>/frame-NN.jpg`, writes 4×4 timestamped contact sheets `work/stills/sheets/<id>.jpg` and `stills-index.json`. Clips are deleted after sampling unless `--keep-clips`.

**Open every contact sheet** (they are the curation workspace) and give each exercise a `shot` in `config.json`:

```json
"shot": { "source": "frame", "frame": 6, "fit": "crop", "focus": [0.5, 0.44], "zoom": 1.15 }
"shot": { "source": "frame", "frame": 2, "fit": "blur-pad" }
"shot": { "source": "thumbnail", "variant": "maxres", "fit": "crop", "focus": [0.5, 0.425], "zoom": 2.0 }
```

Rules distilled from real builds (details + failure modes in `references/screenshot-curation.md`):
- Pick the frame that clearly shows the movement mid-rep (limbs and equipment visible), never title cards, intros, outros or black frames.
- Prefer frames **without** captions/check marks/arrows; if every frame carries one, choose the least intrusive.
- Portrait clips: use a 16:9 **crop** with `focus` on the subject and `zoom` 1.1–1.3 so the working joint fills the tile. Use `blur-pad` only when full-figure context matters (e.g. a back view, a standing calf raise) and accept the smaller subject.
- Clip blocked (bot-check/403)? Use `{"source":"thumbnail"}` — `maxresdefault` → `sddefault` → `hqdefault`, zoomed for composite thumbnails. Record it in the report.
- `"frame"` is the index shown on the contact sheet (`#3` → `"frame": 3`); `"t"` is informational.

**Done when:** every exercise has a `shot` that you have seen rendered (step 5) and would defend as representative.

### 5. Process stills

```bash
python scripts/process_stills.py --config config.json --work work/stills --out screenshots
```

Renders every still to `screenshots/<videoId>.jpg` (480×270, q82, progressive), writes `screenshots/manifest.json` (source, frame, t, fit, focus, zoom, bytes, sha256) and `screenshots/contact-sheet.jpg` (all final stills with ids).

**Open `screenshots/contact-sheet.jpg`.** Fix any frame that is dark, cut awkwardly, or dominated by text overlays, then re-run with `--only <ids>` while iterating, and a full run at the end. **Done when:** every tile looks clean at 240×135 and representatives are confirmed at 840 px preview width; warnings for files >45 KB are understood.

### 6. Build the single-file app

```bash
python scripts/build_app.py --config config.json --template assets/template.html \
  --screenshots screenshots --out workout-tracker.html \
  --forbid-storage-key dud-log-v1 --strict
```

Injects the config, per-session theme CSS and base64 stills into `assets/template.html`. `--strict` turns warnings (missing 480×270 shot, oversized still, warnings) into errors. **Done when:** the command exits 0, reports `shots embedded: N/N`, and no `__PLACEHOLDER__` remains.

### 7. QA with Playwright

```bash
# PLAYWRIGHT_MODULE=<path to playwright-core>  (or --playwright <path>)
node scripts/qa_tracker.mjs --html workout-tracker.html --config config.json --out evidence
```

Expectations are read from `config.json` (any session count/labels). It checks counts/order, embedded 480×270 stills, unobstructed thumbnails, play button geometry, preview dialog (X/Esc/backdrop/focus/YouTube link), all heat-map dialogs, the multi-set logging flow (set chips, set dialog add/clone/Enter/remove+Undo, bodyweight and weight-only sets, 20-set cap, grouped `Last time`), units, reload persistence, history/stats/volume over sets, delete+undo, v2 export, valid/invalid imports, legacy v1 backup import, v1 local-state migration, reset, keyboard, skip link, reduced motion, six viewports, overflow, tap targets, console/network cleanliness, and writes screenshots + `qa-results.json`.

Then prove genericity (4 synthetic sessions: Push/Pull/Legs/Full body):

```bash
python scripts/selftest_generic.py --out work/generic-selftest --qa
```

**Done when:** both runs exit 0 (`QA PASSED`, 0 failed, 0 console errors). Details and manual review checklist: `references/qa-checklist.md`.

### 8. Deliver and tidy

- Tidy the workspace: remove `work/stills/clips`, `work/generic-selftest` (or keep the tiny config), unused experiments; keep `config.json`, `screenshots/` (needed to rebuild), `workout-tracker.html`, `evidence/`, `PLAN.md`, the comparison report and scripts used.
- In the final message list: HTML path + size, session/exercise counts, QA totals, evidence paths, any thumbnail-only fallback and any known limitations.
- Never overwrite the user's files (or a read-only baseline) unless asked; back up by writing new paths.

## Guardrails

- **No iframes, no remote stills.** Every `<img>` in the app is a base64 still; only `<link>` to Google Fonts and `<a href>` to YouTube are external.
- **Stills are sacred.** The thumbnail is a single `<img>` inside a button; hover/focus feedback uses the button's own `box-shadow`, never an overlay element, gradient, badge or pseudo-element.
- **Play button outside the still.** It sits beside the title; QA asserts no bounding-box intersection at every viewport (desktop min gap 14 px, mobile 9–10 px).
- **Preview is screenshot-first.** The dialog shows the embedded still and links out; never mount a YouTube player.
- **Sessions are config-driven.** Do not hardcode day ids, counts, labels or "upper/lower" copy in scripts, template, QA or docs; history split text and tabs are generated from `config.days`.
- **Heat maps are estimates.** Keep the disclaimer and `heatLabels` contextual; levels 3/2/1 = primary/secondary/also worked.
- **Storage stays in kg**; display rounds kg to 2 decimals and lb to 1; conversions use `0.45359237`.
- **Sets are `{ weightKg, reps }` lists** (schema version 2, cap 20 per exercise, empty sets never persisted). v1 single-pair data and v1 backups must keep importing; exports always write `version: 2`. Exercises log sets, never a single weight/reps pair; Done stays exercise-level.
- **Credits stay.** Muscle geometry is adapted from `react-body-highlighter` (MIT, © 2020 GV79) — keep the template comment, footer credit and `references/muscle-mapping.md` attribution; stills come from the linked YouTube videos.
- **Keep the skill folder light.** No clips, no generated trackers, no `node_modules` inside the skill directory.

## Reference map

| File | Use it when |
|---|---|
| `references/config-schema.md` | writing or debugging `config.json`, `shot` objects, themes, validation rules |
| `references/design-system.md` | changing tokens, layout, breakpoints, dialogs, states, a11y patterns |
| `references/screenshot-curation.md` | choosing frames, crop/zoom/blur-pad, yt-dlp failures, thumbnail fallback |
| `references/muscle-mapping.md` | assigning heat levels + labels, 22-region key table, pattern-by-pattern principles, reference 26-exercise table |
| `references/qa-checklist.md` | running QA, reading results, manual visual review, acceptance thresholds |
| `scripts/` | `fetch_playlists.py`, `init_config.py`, `fetch_stills.py`, `process_stills.py`, `build_app.py`, `qa_tracker.mjs`, `selftest_generic.py` |
| `assets/template.html` | the only UI source; edit here (never inside generated HTML), then rebuild |
