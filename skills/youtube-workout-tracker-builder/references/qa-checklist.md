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
| Logging | D0–D10 | fresh exercise shows one ghost `+ Add set` chip; tapping it opens `#setDialog` with one blank row focused, labelled inputs ("Set 1 weight in kg for …" / "Set 1 reps for …"), remove aria-label, `0 sets` footer; typing autosaves to `storageKey` on input; Enter walks weight → reps → cloned set, typing over a cloned row and Add set update sets + live footer (`3 sets · 1,700 kg volume`); blank rows are dropped on Done; Done closes, renders one chip per set (`60×10`), returns focus to the chip; tapping a chip opens the dialog at that set; removing a row shows an Undo toast **inside** the dialog and Undo restores it at index; Esc/backdrop close; weight-only (`12.5 kg`) and reps-only bodyweight sets (`15 reps`) are kept; checking updates row done state, `aria-pressed`, ring label (`2 of N exercises done`), headline, sub-line, section pills, enables `Log workout`, shows `Reset checks`; `Log workout` writes history items `{id, sets}` for checked exercises, clears checks, keeps sets on the cards, shows grouped `Last time: 60 kg × 10, 10 · 62.5 kg × 8`, updates badge/toast, focuses day panel; reload restores sets, Last time, badge and day; `Reset checks` clears checks, keeps sets (`Your sets are still here.`); switching sessions preserves sets and hash |
| Units | E1–E5 | kg → lb converts chips (`132.3×10`), `Last time: 132.3 lb × 10` and set-dialog fields (weight `132.3`, unit suffix `lb`) without touching stored kg; `100×5` in lb is stored as ≈45.35924 kg and shown `45.36×5` after switching to kg (dialog 45.36 / 5); lb→kg→lb returns `100×5` while `60×10` stays `60×10`; warm-up sets persist (7.5 kg × 12); grouped Last time shares a load (`50 kg × 12 · 55 kg × 10, 10`) and converts per group (`110.2 lb × 12 · 121.3 lb × 10, 10`) |
| History | F0–F11 | empty state; logged session with varied/bodyweight/weight-only sets + stats (Sessions, Exercises, Total volume summed over every set, Split with full day names); item values use grouped notation (`60 kg × 10, 10 · 62.5 kg × 8`, `15, 12 reps`, `12.5 kg`); Export downloads `<prefix>-YYYY-MM-DD.json` with `version: 2` and sets arrays in logs/history; Delete shows empty state + Undo toast **inside the open dialog**; Undo restores session, stats, badge; valid import asks confirmation, replaces state, closes dialogs, updates chips + Last time; legacy v1 backup asks confirmation and imports losslessly as one-set lists (stored v2); re-import restores the v2 backup; invalid JSON / wrong shape / foreign `app` are rejected with specific toasts and no state change; Reset all shows danger confirm, Cancel keeps data, confirm clears logs+history+UI (ghost chips return, no Last time) and survives reload |
| Migration | M1–M2 | v1 localStorage (single `weightKg`/`reps` pairs in logs + history) loads as one-set lists: chips `60×10` / `15 reps`, done row kept, grouped Last time, history volume intact, next save writes `version: 2` with `sets` arrays, reload keeps data; 25 seeded sets are trimmed to 20, the row's `+` chip disables, and the dialog shows 20 rows with Add set disabled + "Maximum 20 sets" note |
| Responsive | G-1440, G-1024, G-768, G-390, G-360, G-320 (+ `-row`, `-tap`, `-stats`) | `documentElement.scrollWidth ≤ viewport`, no visible element crosses the viewport edge, no row or log bar overflows (set strips wrap inside the cell); play/thumb never overlap (gaps: 14 / 14 / 12 / 10 / 9 / 9 px); ≤900 px touch targets: play 36×36, check ≥40, set chips ≥42 high and ≥40 wide, muscle button ≥36×36; history summary stats never clip or ellipsize (`Split` wraps) |
| Performance | H1 | page loads with 0 console errors, DOM builds, fonts resolve (Archivo ready) or fall back cleanly; metrics recorded (file size, load ms, DOM nodes, resources) |
| Diagnostics | I1–I4 | zero console errors, zero page errors, zero failed requests, zero external requests beyond Google Fonts |

Screenshots captured on the seeded demo state (v2 state: 2 history sessions with multi-set entries, 3 prefilled set strips — 3 varying sets, 2 sets done, 2 bodyweight sets):
`desktop-1440-upper-top / -upper-full / -upper-rows / -lower-top / -lower-rows / -preview / -muscle /
-set-dialog / -history / -history-empty / -history-undo-toast / -import-confirm / -checked / -logged`,
`tablet-768-*`, `mobile-390-*` (top, rows, preview, muscle, set-dialog, history), `mobile-360-*`, `mobile-320-*`,
`detail-thumb-hover`.

## Manual visual review (do this every time)

Open the evidence screenshots and check what machines can't:

1. **Upper top / rows** — hero title words are clearly separated (`Upper day`, not `Upperday`);
   session card reads at a glance; rows align on one grid line (index | still | text | map | log
   cell); stills are sharp, representative and free of captions/checkmarks where possible; set chips
   read cleanly (`60×10`, `15 reps`, `60 kg`), the `+` / `+ Add set` chips look tappable, wrapped
   strips stay inside the log cell and never crowd the Done check.
2. **Lower/other sessions** — accent changes consistently (tab, button, ring, suffix, pills, done
   rows, history dot); the layout is identical.
3. **Preview** — still is crisp, not stretched; provenance stays on one line; button is the clear
   primary action; long titles/meta wrap without clipping.
4. **Muscle map** — figure is large enough, highlighted regions match the chips, every level card
   has the right colour, the estimate note is readable.
5. **Set dialog** — header kicker/title/meta read cleanly, `Set N` labels align with their inputs,
   unit suffix sits inside the weight field, trash buttons are quiet, `Add set` is visible, footer
   total matches the rows and `Done` is the clear primary action; at 320 the rows fit without
   clipping and the weight field still shows 3+ digits comfortably.
6. **History** — stats fit (Split wraps, never `…`); the first session is open; grouped set values
   stay on one line per exercise (`60 kg × 10, 10 · 62.5 kg × 8`) or wrap cleanly on phones.
7. **Mobile 390 / 360 / 320** — no clipped chips/tags, thumbnails + map stacked neatly, chips ≥44px
   high and comfortably tappable, wrapped strips keep the Done check reachable, dialogs inside the
   viewport.
8. **Contact sheet** (`screenshots/contact-sheet.jpg`) — every tile is a clean mid-rep frame.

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
