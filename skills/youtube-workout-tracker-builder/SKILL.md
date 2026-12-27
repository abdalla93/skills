---
name: youtube-workout-tracker-builder
description: Turn YouTube workout playlists into a polished, single-file interactive workout tracker plus an installable, fully offline PWA (save it to a phone home screen as an app) — representative still-frame screenshots, muscle heat maps, multi-set weight/rep logging, last-time stats, session history and JSON backup — for any set of training sessions (Upper/Lower, Push/Pull/Legs, Full body A/B, Session 1/2, a single session). Use when given workout playlist links or when asked to build, restyle or extend an HTML gym log / workout tracker with exercise screenshots and muscle maps, or to wrap such a tracker as a mobile app / PWA.
---

# YouTube Workout Tracker Builder

Builds one portable `workout-tracker.html` from YouTube playlists + a curated `config.json` using the scripts in `scripts/` and the template in `assets/template.html`, then wraps it into an installable, offline-first **PWA bundle** (`pwa/` + `pwa.zip`) that can be hosted at a stable HTTPS URL and saved to a phone's home screen as an app.

**Sessions are arbitrary.** A "day" is any training session. One session, or 2–6 sessions with any ids, labels and order (e.g. `push`/`pull`/`legs`, `full-a`/`full-b`, `upper`/`lower`, `session-1`/`session-2`). Nothing in the scripts, template or QA assumes upper/lower — drive everything from `config.json`.

## Product contract (non-negotiable)

1. **Single-file HTML** — works from `file://`; no remote images, no iframes, no external scripts, **no network requests at all**: Archivo + DM Sans are embedded (base64 variable woff2 from `assets/fonts/`), so the only thing that leaves the app is a YouTube link the user clicks. The single-file artifact carries no PWA markup.
2. **Editorial training-log design** — light paper background, Archivo + DM Sans, one accent per session (cobalt, ember, moss, plum, teal, graphite), generous spacing, responsive to 320 px with no horizontal overflow. See `references/design-system.md`.
3. **Playlist order preserved** — sections in playlist order (typically Warm-up then Main workout); every row shows index, still, title, tag pill, optional `Form tips` pill, channel · duration, and `Last time: …` once history exists.
4. **Every exercise has a representative, embedded still frame** (480×270 JPEG, base64, taken from its linked video) that is **100% unobstructed**: no overlay, no play badge, no icon, no pseudo-element on top of the image — at rest and on hover.
5. **Play button lives outside the image**, beside the exercise title. Clicking the still *or* the play button opens the in-app **preview dialog**: large still, title, channel · duration · section · session, tags, provenance line and a prominent `Open on YouTube` link (`target="_blank" rel="noopener noreferrer"`, watch URL with `&list=<playlistId>`). **Never embed a YouTube iframe** — players fail on `file://` (error 153 / black box).
6. **Muscle heat map per row** (front + back silhouette, 3 levels) opening a detail dialog: large figure, Low/Medium/High legend, `Primary movers` / `Secondary movers` / `Also worked` groups with contextual labels, estimate disclaimer and `Watch form video` link.
7. **Logging — multi-set** — every exercise (warm-ups included) logs an ordered list of **sets** (weight + reps, both optional: reps-only = bodyweight, weight-only = loaded hold; empty rows are discarded; cap 20 sets). The card's log cell is a **set strip**: one chip per set (`60×10`; `15 reps`; `60 kg`; the unit comes from the top-bar toggle) plus a `+` chip that appends a cloned set; an exercise with no sets shows a dashed `+ Add set` chip. Tapping a chip or `+` opens the **set dialog** (native `<dialog>`, same modal family): rows `Set 1…`, live autosave to `localStorage`, new rows clone the previous set, Enter walks weight → reps → next cloned row, removal is immediate with an Undo toast inside the dialog, a live footer shows `N sets · volume`, blank rows are dropped on close, 20-set cap note. Done stays exercise-level: check button, progress ring and section pills are unchanged; `Log workout` stores checked exercises with their sets to history, clears checks, keeps sets prefilled and updates `Last time`; `Reset checks` clears checks only. `Last time:` and history values use grouped training-log notation (`60 kg × 10, 10 · 62.5 kg × 8`; `15, 12 reps`; `60 kg`; `Done`); the kg/lb toggle converts chips, dialog fields and `Last time` while storage stays kg.
8. **History dialog** — sessions with summary stats (sessions, exercises, total volume summed over every set, per-session split), grouped items using the grouped set notation, delete entry with Undo toast placed inside the open dialog, Export JSON (`version: 2`, sets arrays), Import JSON (v2 and legacy v1 backups; validation + specific errors + confirmation), Reset all data (confirmation, danger button). Storage schema is version 2; v1 local data and v1 backups migrate losslessly to one-set lists on load/import.
9. **Accessibility & robustness** — native `<dialog>`, labelled controls (no unnamed buttons/links/inputs in the a11y tree), no duplicate ids, skip link first in tab order, roving-tabindex day tabs with arrow/Home/End keys, focus return after dialogs, `prefers-reduced-motion`, zero console errors.
10. **Distinct storage key per build** — never ship `dud-log-v1` (reference baseline key); QA asserts the configured key.
11. **Installable PWA bundle** — `build_pwa.py` wraps any built tracker HTML into `pwa/` (`index.html`, `manifest.webmanifest`, `sw.js`, `icons/icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon.png`) plus `pwa.zip`. Identity is read from the built HTML (launcher name = config `app.name`, description = meta description, chrome = meta `theme-color`); manifest URLs are relative (`id`/`start_url`/`scope` = `./`) so the bundle works from any subfolder or host; `display: standalone`; icons are the dumbbell mark rendered white on ink `#131816` (maskable + apple-touch full-bleed). PWA-only head tags, install UI and service-worker registration live between `pwa:*` comment markers in the wrapped copy only — the single-file HTML is never modified by this step.
12. **Fully offline** — the service worker precaches the whole shell (HTML with config, stills and fonts, manifest, icons) under a content-hash cache name and serves navigations stale-while-revalidate: instant launch online or offline, a new build takes over silently on the next launch, old caches are deleted, `localStorage` is untouched. Wrapped older builds that still link Google Fonts get those links replaced by the embedded faces.
13. **Install affordance** — a quiet footer `Install app` button (44 px, labelled) appears only while the browser fires `beforeinstallprompt`; tapping opens the native prompt and hides the button on `appinstalled`. iOS Safari (no prompt API) gets the one-line hint `Tap Share, then Add to Home Screen.`; third-party iOS browsers get nothing. Both are absent in the single-file HTML, in a desktop browser without a prompt, and inside the installed app (`display-mode: standalone` / `navigator.standalone`).
14. **Stable App URL** — the PWA is hosted at a fixed HTTPS address (GitHub Pages, Cloudflare Pages, Netlify…); that URL is the data home (phone history lives in its `localStorage`), so changing it is a new app and needs Export → Import JSON backup. The skill emits the bundle + zip + `references/pwa-hosting.md`; it never hardcodes a deploy provider.
15. **PWA QA** — `qa_pwa.mjs` serves the bundle from a temp copy under a subpath (`/gym/tracker/`) and checks manifest/icons/relative scope, embedded fonts and no external requests, service-worker activation + full precache, Chromium installability (`Page.getInstallabilityErrors`), install UI states (prompt flow, iOS hint, CriOS, standalone), real logging → offline reload → offline edit → offline reload, and the update flow (new build deploys a new worker, next launch serves it, data preserved, old cache removed). `selftest_generic.py --qa` runs both suites.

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
 build_app.py ─▶ workout-tracker.html        qa_tracker.mjs ─▶ evidence/*.png + qa-results.json
                                       │
 build_pwa.py ─▶ pwa/ + pwa.zip              qa_pwa.mjs ─▶ evidence/pwa/pwa-qa-results.json + *.png
```

Scripts live in `scripts/` next to this file (resolve relative to the skill directory). Needs Python 3.10+ with Pillow + OpenCV, `yt-dlp` (`python -m yt_dlp`), `ffmpeg` (merging), Node 18+ with `playwright-core` (pass `--playwright <module path>` or set `PLAYWRIGHT_MODULE`).

## Steps

### 1. Write the plan, then fetch playlist metadata

Agree the working directory (`<workspace>/skill-test/` or similar), session ids/labels and storage key. Then:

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

Injects the config, per-session theme CSS, embedded fonts (`assets/fonts/`, ~215 KB of base64 woff2) and base64 stills into `assets/template.html`. `--strict` turns warnings (missing 480×270 shot, oversized still, warnings) into errors. **Done when:** the command exits 0, reports `shots embedded: N/N`, and no `__PLACEHOLDER__` remains.

### 7. Build the installable PWA bundle

```bash
python scripts/build_pwa.py --html workout-tracker.html --out pwa
```

Reads the app identity (name, description, theme colour) from the built HTML's embedded boot data and meta tags, so it also wraps existing tracker HTML files that have no `config.json` (older builds linking Google Fonts get the embedded faces injected). Writes `pwa/index.html`, `pwa/manifest.webmanifest`, `pwa/sw.js`, `pwa/icons/*.png` and — next to the folder — `pwa.zip` (archive root = bundle root; `--zip <path>` or `--no-zip` to change). Re-running is safe: previous `pwa:*` blocks are replaced. **Done when:** the command exits 0 and prints the launcher name, version hash, file count and sizes. Hosting and phone-install steps: `references/pwa-hosting.md`.

### 8. QA with Playwright

```bash
# PLAYWRIGHT_MODULE=<path to playwright-core>  (or --playwright <path>)
node scripts/qa_tracker.mjs --html workout-tracker.html --config config.json --out evidence
node scripts/qa_pwa.mjs --pwa pwa --out evidence/pwa
```

`qa_tracker.mjs`: expectations are read from `config.json` (any session count/labels). It checks counts/order, embedded 480×270 stills, unobstructed thumbnails, play button geometry, preview dialog (X/Esc/backdrop/focus/YouTube link), all heat-map dialogs, the multi-set logging flow (set chips, set dialog add/clone/Enter/remove+Undo, bodyweight and weight-only sets, 20-set cap, grouped `Last time`), units, reload persistence, history/stats/volume over sets, delete+undo, v2 export, valid/invalid imports, legacy v1 backup import, v1 local-state migration, reset, keyboard, skip link, reduced motion, six viewports, overflow, tap targets, embedded-font resolution, zero external requests, and writes screenshots + `qa-results.json`.

`qa_pwa.mjs`: serves `pwa/` from a temp copy under `/gym/tracker/` and checks the manifest/icons/relative URLs, embedded fonts with zero external requests, service-worker activation + precache list, Chromium installability errors, install UI states (prompt flow, mobile 390 layout, iOS Safari hint, CriOS, standalone), logging → offline reload → offline edit → offline reload with data/fonts/stills intact, and the update flow (new build → new worker → next launch serves it → data preserved → old cache removed), writing screenshots + `pwa-qa-results.json`.

Then prove genericity (4 synthetic sessions: Push/Pull/Legs/Full body — builds the tracker + PWA and runs both suites):

```bash
python scripts/selftest_generic.py --out work/generic-selftest --qa
```

**Done when:** all runs exit 0 (`QA PASSED`, 0 failed, 0 console errors). Details and manual review checklist: `references/qa-checklist.md`.

### 9. Deliver and tidy

- Deliverables under `H:\SkillsOutput\youtube-workout-tracker-builder\` (or the user's named path): `workout-tracker.html`, `pwa/`, `pwa.zip`, plus evidence. For an existing built HTML, wrap it with `build_pwa.py` into the same paths.
- To host: publish the contents of `pwa/` at a stable HTTPS URL (`references/pwa-hosting.md` — GitHub Pages project site, Cloudflare Pages, Netlify). Verify the live URL serves `index.html`, `manifest.webmanifest`, `sw.js` and `icons/`.
- On the phone: open the App URL → tap the footer **Install app** (Chrome/Edge) or browser menu **Install app**; iPhone Safari → **Share → Add to Home Screen**. The app then opens standalone and offline.
- Tidy the workspace: remove `work/stills/clips`, `work/generic-selftest` (or keep the tiny config), `work/debug*`, unused experiments; keep `config.json`, `screenshots/` (needed to rebuild), `workout-tracker.html`, `pwa/`, `evidence/`, `PLAN.md`, the comparison report and scripts used.
- In the final message list: HTML path + size, PWA folder + zip path + size, launcher name, App URL (if hosted), session/exercise counts, QA totals for both suites, evidence paths, any thumbnail-only fallback and any known limitations (real-device install is the user's tap; backups move data between desktop and phone).
- Never overwrite the user's files (or a read-only baseline) unless asked; back up by writing new paths.

## Guardrails

- **No iframes, no remote stills, no remote fonts.** Every `<img>` in the app is a base64 still and the fonts are embedded from `assets/fonts/` (Archivo + DM Sans variable woff2, SIL OFL 1.1); never re-add a Google Fonts `<link>`. Only `<a href>` links to YouTube are external — QA asserts zero network requests.
- **PWA extras stay out of the single-file HTML.** Manifest link, apple meta tags, install UI and SW registration are injected by `build_pwa.py` between `pwa:*` comment markers in the wrapped copy only. Single-file `workout-tracker.html` has no manifest/SW/install markup; its QA runs from `file://`.
- **Manifest + service worker invariants.** Relative `id`/`start_url`/`scope` (`./`), `display: standalone`, icons rendered from the dumbbell geometry (192/512/maskable-512/apple-touch-180), `VERSION` = content hash (any new build ships a new `sw.js`), precache = index + manifest + 4 icons, navigation stale-while-revalidate, never cache cross-origin/YouTube requests, old caches deleted on activate. Install UI only shows on `beforeinstallprompt` (or iOS Safari hint) and hides in standalone.
- **Stills are sacred.** The thumbnail is a single `<img>` inside a button; hover/focus feedback uses the button's own `box-shadow`, never an overlay element, gradient, badge or pseudo-element.
- **Play button outside the still.** It sits beside the title; QA asserts no bounding-box intersection at every viewport (desktop min gap 14 px, mobile 9–10 px).
- **Preview is screenshot-first.** The dialog shows the embedded still and links out; never mount a YouTube player.
- **Sessions are config-driven.** Do not hardcode day ids, counts, labels or "upper/lower" copy in scripts, template, QA or docs; history split text and tabs are generated from `config.days`.
- **Heat maps are estimates.** Keep the disclaimer and `heatLabels` contextual; levels 3/2/1 = primary/secondary/also worked.
- **Storage stays in kg**; display rounds kg to 2 decimals and lb to 1; conversions use `0.45359237`.
- **Sets are `{ weightKg, reps }` lists** (schema version 2, cap 20 per exercise, empty sets never persisted). v1 single-pair data and v1 backups must keep importing; exports always write `version: 2`. Exercises log sets, never a single weight/reps pair; Done stays exercise-level.
- **Credits stay.** Muscle geometry is adapted from `react-body-highlighter` (MIT, © 2020 GV79) — keep the template comment, footer credit and `references/muscle-mapping.md` attribution; stills come from the linked YouTube videos; Archivo + DM Sans are SIL OFL 1.1 (`THIRD_PARTY_NOTICES.md`, `assets/fonts/fonts.json`).
- **Keep the skill folder light.** No clips, no generated trackers, no `node_modules` inside the skill directory.

## Reference map

| File | Use it when |
|---|---|
| `references/config-schema.md` | writing or debugging `config.json`, `shot` objects, themes, validation rules |
| `references/design-system.md` | changing tokens, layout, breakpoints, dialogs, states, a11y patterns |
| `references/screenshot-curation.md` | choosing frames, crop/zoom/blur-pad, yt-dlp failures, thumbnail fallback |
| `references/muscle-mapping.md` | assigning heat levels + labels, 22-region key table, pattern-by-pattern principles, reference 26-exercise table |
| `references/qa-checklist.md` | running QA, reading results, manual visual review, acceptance thresholds |
| `references/pwa-hosting.md` | publishing the PWA bundle at a stable HTTPS URL, phone install steps, updates, backups, troubleshooting |
| `scripts/` | `fetch_playlists.py`, `init_config.py`, `fetch_stills.py`, `process_stills.py`, `build_app.py`, `build_pwa.py`, `qa_tracker.mjs`, `qa_pwa.mjs`, `selftest_generic.py` |
| `assets/template.html` | the only UI source; edit here (never inside generated HTML), then rebuild |
| `assets/fonts/` | embedded Archivo + DM Sans variable woff2 (latin, latin-ext) + `fonts.json` manifest; shared by `build_app.py` and `build_pwa.py` |
