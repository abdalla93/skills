# QA checklist & acceptance criteria

QA is config-driven: `qa_tracker.mjs` reads `config.json` for session ids/labels, section titles,
exercise order/names/tags/heat labels and watch URLs, so the same suite works for any playlist pair
or number of sessions. It launches headless Chromium through `playwright-core`.

## Run

```bash
# Playwright resolution: --playwright <path>, PLAYWRIGHT_MODULE=<path>, local node_modules, or global npm root
node scripts/qa_tracker.mjs --html workout-tracker.html --config config.json --out evidence

# Genericity check: synthetic 4-session build (Push / Pull / Legs / Full body, 13 exercises) + QA
python scripts/selftest_generic.py --out work/generic-selftest --qa
```

Useful flags: `--no-screenshots` (fast logic-only runs), `--storage-key KEY` (override),
`--playwright PATH`. Exit code 0 means every test passed.

Outputs in `--out`: `qa-results.json` (totals, per-test status/detail, metrics, diagnostics),
PNG screenshots (`desktop-1440-*`, `tablet-768-*`, `mobile-390/360/320-*`,
`detail-thumb-hover`), `downloads/` (exported backup), `tmp/` (import fixtures).

## Automated test matrix

| Group | IDs | What must pass |
|---|---|---|
| Structure | A1, A1b, A2, A3, A4, A5, A6, A7, A8, A9, A10 | default day + selected tab match config; fresh context has empty storage; every day has the config's sections, row counts, names and order; all N stills are embedded JPEG **480×270** (unique, 16:9 rendered), **zero remote images / iframes / external scripts / remote backgrounds**; thumbnails contain exactly one `<img>`, no pseudo-elements, no overlays, filters or opacity; play button never intersects a still (min gap > 0); **0 unnamed interactive controls** on either day; **0 duplicate ids**; first Tab stop is the skip link; day tabs respond to ArrowRight (wrapping) + Home with roving focus; reduced-motion context switches days immediately with animations ≤0.01 s |
| Preview | B1, B2, B3, B4, B5 | thumbnail click opens `#videoDialog` with the loaded embedded 480×270 still, **no iframe**, title, `channel · duration · section · session` meta, tag/form-tips/playlist chips, provenance string clamped to one line, watch URL `https://www.youtube.com/watch?v=<id>&list=<playlistId>`, `target=_blank`, `rel` includes `noopener`; X closes; Enter on the play button opens, Esc closes and **focus returns to the play button**; backdrop click closes; the last exercise of the last session opens the right title/link |
| Heat maps | C1 | for **every** exercise: muscle button has a descriptive aria-label; dialog opens with the exercise title, sub-line, 2 SVG groups and ≥60 polygons, Low/Medium/High legend, estimate disclaimer, `Watch form video` link, and level groups + chips that exactly match the config's `heat`/`heatLabels` (levels 3/2/1, order, text); closes via X |
| Logging | D1–D6 | weight/reps autosave to `storageKey` on input; checking updates row done state, `aria-pressed`, ring label (`2 of N exercises done`), headline, sub-line, section pills, enables `Log workout`, shows `Reset checks`; `Log workout` writes history (done items + weight/reps), clears checks, keeps weight/reps prefilled, shows `Last time: 60 kg × 10`, updates badge/aria-live toast, moves focus to the day panel; reload restores everything; `Reset checks` clears checks and keeps weights; switching sessions keeps values and hash |
| Units | E1–E4 | 60 kg → lb shows `132.3` and `Last time: 132.3 lb × 10` with unit suffix/chips updated; 100 lb stored as ≈45.35924 kg and shown `45.36` in kg; lb→kg→lb returns `100`; warm-up weights persist |
| History | F0–F11 | empty state; logged session + stats (Sessions, Exercises, Total volume, Split with full day names); Export downloads `<prefix>-YYYY-MM-DD.json` with `app/version/unit/logs/history`; Delete shows empty state + Undo toast **inside the open dialog**; Undo restores session, stats, badge; valid import asks confirmation, replaces state, closes dialogs, updates UI; invalid JSON / wrong shape / foreign `app` are rejected with specific toasts and no state change; Reset all shows danger confirm, Cancel keeps data, confirm clears logs+history+UI and survives reload |
| Responsive | G-1440, G-1024, G-768, G-390, G-360, G-320 (+ `-row`, `-tap`, `-stats`) | `documentElement.scrollWidth ≤ viewport`, no visible element crosses the viewport edge, no row overflows; play/thumb never overlap (gaps: 14 / 14 / 12 / 10 / 9 / 9 px); ≤900 px touch targets: play 36×36, check ≥40, inputs ≥42 high, muscle button ≥36×36; history summary stats never clip or ellipsize (`Split` wraps) |
| Performance | H1 | page loads with 0 console errors, DOM builds, fonts resolve (Archivo ready) or fall back cleanly; metrics recorded (file size, load ms, DOM nodes, resources) |
| Diagnostics | I1–I4 | zero console errors, zero page errors, zero failed requests, zero external requests beyond Google Fonts |

Screenshots captured on the seeded demo state (2 history sessions, 3 prefilled rows, 1 done):
`desktop-1440-upper-top / -upper-full / -upper-rows / -lower-top / -lower-rows / -preview / -muscle /
-history / -history-empty / -history-undo-toast / -import-confirm / -checked / -logged`,
`tablet-768-*`, `mobile-390-*` (top, rows, preview, muscle, history), `mobile-360-*`,
`mobile-320-*`, `detail-thumb-hover`.

## Manual visual review (do this every time)

Open the evidence screenshots and check what machines can't:

1. **Upper top / rows** — hero title words are clearly separated (`Upper day`, not `Upperday`);
   session card reads at a glance; rows align on one grid line (index | still | text | map | log
   bar); stills are sharp, representative and free of captions/checkmarks where possible.
2. **Lower/other sessions** — accent changes consistently (tab, button, ring, suffix, pills, done
   rows, history dot); the layout is identical.
3. **Preview** — still is crisp, not stretched; provenance stays on one line; button is the clear
   primary action; long titles/meta wrap without clipping.
4. **Muscle map** — figure is large enough, highlighted regions match the chips, every level card
   has the right colour, the estimate note is readable.
5. **History** — stats fit (Split wraps, never `…`); the first session is open; values are aligned.
6. **Mobile 390 / 360 / 320** — no clipped chips/tags, thumbnails + map stacked neatly, inputs
   comfortably tappable, dialogs inside the viewport.
7. **Contact sheet** (`screenshots/contact-sheet.jpg`) — every tile is a clean mid-rep frame.

## Acceptance criteria

- `qa_tracker.mjs` exits 0 with **0 failed** tests and 0 console/page errors, on the final build.
- `selftest_generic.py --qa` exits 0 (proves the pipeline is not tied to one playlist pair or to
  2 sessions / upper-lower naming).
- `build_app.py --strict --forbid-storage-key dud-log-v1` exits 0; `shots embedded: N/N`.
- All N stills are 480×270, ≤60 KB each (target ≤40 KB), visually checked in the contact sheet.
- No horizontal overflow at 320/360/390/768/1024/1440; play button outside the still at all widths.
- Baseline/reference files untouched (hash before/after when building alongside an existing artifact).
- Workspace tidy: no clips, no `node_modules`, no generated tracker inside the skill folder.

## Known acceptable exceptions

- **Google Fonts unreachable** (offline QA): layout falls back to Segoe UI/system fonts; the only
  related noise is the stylesheet request failure — record it rather than failing typography checks
  that depend on Archivo metrics.
- **Thumbnail-only stills** for bot-checked videos: documented in the manifest (`source:
  "thumbnail"`, `variant`), visually reviewed like any other still.
- **Fonts/emoji in source titles**: provenance text keeps the raw source title (clamped to one line,
  full text in `title`); do not strip it from `config.json`.
- **Small viewports with 5–6 sessions**: tab labels ellipsize; provide `tabShort` values.

## Re-run loop after changes

| Changed | Minimum rerun |
|---|---|
| `shot` / stills | `process_stills.py --only <ids>` → `build_app.py --strict` → `qa_tracker.mjs` (A3/A4/A5 + screenshots) |
| `heat` / `heatLabels` | `build_app.py --strict` → `qa_tracker.mjs` (C1) |
| names/tags/days/blurbs | `build_app.py --strict` → `qa_tracker.mjs` |
| `assets/template.html` | `build_app.py --strict` → full `qa_tracker.mjs` → `selftest_generic.py --qa` → visual review |
| scripts | full QA + genericity selftest |
