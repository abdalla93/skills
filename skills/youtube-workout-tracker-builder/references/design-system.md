# Design system — editorial training log

The look is a calm, light "training log": paper background, strong Archivo display type, DM Sans
body, one saturated accent per session, white cards with hairline borders and soft shadows, and
unobstructed video stills. All of it lives in `assets/template.html`; change it there, then rebuild.

## Tokens (`:root`)

| Token | Value | Use |
|---|---|---|
| `--bg` | `#F3F4F0` | page background (warm grey-green paper) |
| `--surface` / `--surface-soft` / `--surface-sunk` | `#FFFFFF` / `#F8F9F6` / `#E8EAE4` | cards / inset panels, figure card, history open / segmented-control track |
| `--ink` / `--ink-2` / `--muted` | `#131816` / `#3F4943` / `#66706A` | headings+controls / body copy / meta text |
| `--line` / `--line-strong` / `--field-border` | `#E1E3DD` / `#CBD0C9` / `#A6AFA8` | hairline borders / stronger borders / input outlines |
| `--danger` / `--danger-deep` | `#B42318` / `#941B12` | destructive actions |
| `--heat-0` … `--heat-3` | `#DDE2DA`, `#FFD166` (low), `#FF8D3F` (medium), `#DC371C` (high) | muscle fills + legends |
| `--radius-xl/lg/md` | `22px / 16px / 12px` | lists / dialog blocks / controls |
| `--shadow-card` | `0 1px 2px rgba(15,23,18,.035), 0 14px 34px -22px rgba(15,23,18,.22)` | exercise cards, session card |
| `--accent*`, `--done-bg`, `--on-dark-accent` | generated per session from `theme` | buttons, active tab, ring, pills, done rows |

Fonts: **Archivo** (variable 500–900) for display/headings/numbers; **DM Sans** (variable
opsz 9–40, 400–700) for body/UI. Both are **embedded** in every artifact as base64 woff2
`@font-face` rules in `<style id="embedded-fonts">` (latin + latin-ext subsets from
`assets/fonts/`, injected by `build_app.py`; `build_pwa.py` injects the same faces into wrapped
older builds). No Google Fonts `<link>`, no network request — fonts resolve on `file://`, offline
and in the installed app. System fallbacks (`Segoe UI`, `system-ui`) stay in the stack. Cost:
roughly +215 KB per HTML file (the PWA `index.html` for a typical tracker is ~0.5–0.7 MB).

## Type scale

| Element | Font | Size / weight |
|---|---|---|
| Hero title | Archivo 900, tracking −.05em, line-height .92 | `clamp(56px, 7.4vw, 88px)`; ≤860px `clamp(50px, 12vw, 72px)`; ≤560px `clamp(46px, 14.5vw, 60px)` |
| Hero suffix (`day`) | Archivo 500, accent colour, **`margin-left: .07em`** so the two words never fuse | inherits |
| Hero kicker | DM Sans 700, uppercase, tracking .11em, accent dash before | 12px |
| Section title | Archivo 800, tracking −.03em | 26px (23px ≤560) |
| Featured row title | Archivo 700, tracking −.022em | 19px (17.5px ≤900, 16.5px ≤360) |
| Compact row title | DM Sans 600, tracking −.012em | 15.5px |
| Session headline / dialog headings | Archivo 700–800 | 19px / 25px (22px mobile) |
| Body / meta / tags | DM Sans 400–600 | 17px hero desc, 14px blurbs, 13px meta, 11.5px tags |
| Inputs | Archivo 600, tabular numerals | 16px |

## Layout

- **Page**: `max-width: 1180px`, padding `26px 28px 56px` (≤860px: `22px 16px 48px`; ≤380px: 12px sides).
- **Top bar**: sticky 74px, blurred `rgba(243,244,240,.88)`; 3-column grid `1fr auto 1fr` (brand,
  segmented switch, actions). ≤860px: static, two rows `brand actions` / `switch` full width.
- **Day switch**: CSS vars `--tab-count`, `--active-index`; equal columns; sliding thumb
  `width: calc((100% - 8px) / var(--tab-count))`, `translateX(active * 100%)`.
  Width `min(calc(var(--tab-count) * 168px), calc(100vw - 560px))`, `min-width: calc(var(--tab-count) * 104px)`.
  **Never use `100%` inside `min()` here** — the auto top-bar track collapses it (observed 203px instead of 336px).
  Tabs show full label (`tabLabel`) on desktop and `tabShort` (`display:none` toggled ≤860px) on small screens.
- **Hero**: grid `minmax(0,1fr) 372px`, bottom-aligned, 40px gap (≤1020px single column). Left:
  kicker, title, description, playlist pill + heat legend. Right: session card.
- **Session card**: grid `auto minmax(0,1fr)`; 64px ring (58px ≤560) + info (`Session progress`,
  headline, live sub-line) + full-width action row (`Log workout` accent button flex:1, `Reset checks`
  text button hidden until something is checked).
- **Sections**: `.block` margin-top 34px (28px mobile), heading row (title + done pill + Hide/Show
  button) and blurb, then the rounded list card.

## Exercise rows

Grid columns, desktop (>900px):

- compact (`sections[0]`): `26px 92px minmax(0,1fr) auto auto`, gap 14px, padding `12px 16px 12px 12px`
- featured (later sections): `26px 132px minmax(0,1fr) auto auto`, gap 16px, padding `16px 18px 16px 12px`

Cells: index (Archivo 700, tabular, hidden ≤900px) · still button (16:9, radius 10/12px) · info
(title line: 28px play button — 30px featured, `h3`, optional `Form tips` pill, tag pill; meta line:
channel · duration · grouped `Last time: …`) · muscle-map button (54px silhouette, 68px featured) · log cell
(a set strip + the 42px round Done check button).

**Set strip (multi-set logging).** `.row-log` holds `.set-strip` + `.check-btn`. The strip shows one
`.set-chip` per set, never collapsed: weight + reps `60×10` (`.x` = muted `×`), reps-only `15 reps`
and load-only `60 kg` (smaller DM Sans `.u` suffix). Archivo 600 13px tabular, 42px high (44px
≤900px), padding `0 8px`, radius 11px, `#EFF2ED` fill with a `#D7DCD5` hairline; hover turns
`--accent-soft` / `--accent-deep`. Done rows use white chips with a `--accent-ring` border.
Trailing `.set-chip.is-add` is a 42px dashed `+` chip that opens the dialog with a cloned set; an
exercise with no sets shows one dashed `.is-ghost` `+ Add set` chip instead. Strip max-width 316px,
right-aligned on desktop; flexible and left-aligned ≤900px. Chips wrap inside the log cell so the
card never widens and the 42/44px check stays on the right (4 sets fit one line on desktop in kg,
3 in lb; 3 fit at 390px, 2 at 320px). At 20 sets the `+` chip disables with a title. Each chip is a
button with `data-edit-set` / `data-set-index` and an aria-label like "Set 2 of Hammer Strength
incline press: 60 kg for 10 reps. Edit sets".

**Still rule:** `.ex-thumb` contains exactly one `<img>`; hover scales the image 1.04 and moves the
ring to the *button's own* `box-shadow` (`0 0 0 2px var(--accent)`). No `::before`/`::after`, badge,
gradient or icon may ever sit over the image.

**Done state:** row background `--done-bg`, 3px accent bar on the left (inset 10px, 8px on mobile),
check button filled with accent and white tick.

## Responsive breakpoints

| Breakpoint | Behaviour |
|---|---|
| ≤1020px | hero stacks to one column; session card spans width, Reset checks pushed right |
| ≤900px | rows become two-line cards: `"thumb info map" / "log log log"` (76px thumbs compact, 96px featured); log cell right-aligned above a dashed divider — set strip flexes across the width left-aligned with 44px chips, `+` chip 44px wide, check 44px pushed right; play buttons 36px; muscle silhouettes 48/62px |
| ≤860px | top bar un-sticks and wraps; day tabs show `tabShort`; page padding shrinks; hero title clamps |
| ≤560px | mobile spacing, session card tighter, row meta stacked vertically (channel line then Last time), dialog footers become 2-col grids, history stats 2×2, muscle dialog single column (figure max 280px), preview info stacks with full-width YouTube button, set dialog goes `max-width: calc(100vw - 20px)` with `38px 1fr 64px 42px` rows and 44px Done |
| ≤430px | **all** rows use `"thumb info" / "map info" / "log log"` (84px featured / 76px compact thumbs, map under the thumb, info spans both rows); silhouettes 44px |
| ≤380px | page padding 12px, tighter row padding/gaps |
| ≤360px | set chip padding 0 7px, check 42px, smaller tags/titles; History label hides (icon + badge only) |

Verification targets (enforced by QA): no horizontal overflow at 1440/1024/768/390/360/320 px; play
button never intersects the still (min gap 14 / 12 / 10 / 9 px); tap targets on ≤900px: play
36×36, check 42–44, set chips ≥42px high and ≥40px wide, muscle button ≥36×36. The set dialog fits
at 320px (weight input ≥ 60px wide).

## Dialogs, toast, states

- Native `<dialog>` + `showModal()`; backdrop `rgba(11,16,13,.58)` + 4px blur; `html.modal-open`
  locks page scroll. Backdrop click (`e.target === dialog`), X button and Esc close; browsers restore
  focus to the trigger. `placeToast()` re-parents the toast into the top-most open dialog so it is
  never inert behind a modal.
- **Preview** (`#videoDialog`): dark `#0F1412` shell, width `min(840px, 100vw - 28px)`, radius 22px;
  16:9 still; info panel: kicker `Form video preview` (peach), title (19px Archivo), meta
  `channel · duration · section · session`, tag chips, source line clamped to **one line**
  (`-webkit-line-clamp: 1`, full text in `title`), white `Open on YouTube` button with external icon.
- **Muscle map** (`#muscleDialog`): 760px modal; figure card (286px) with front/back SVG, Front/Back
  labels and Low/Medium/High legend; right column of level cards (`.heat-level.l3/l2/l1`) each with
  a colour swatch, title + `N regions · High|Medium|Low` hint and `.muscle-chip` pills; footer note
  + `Watch form video`.
- **History** (`#historyDialog`): 640px flex column, header + summary, scroll body, footer
  (Export backup · Import backup · Reset all data pushed right). Stats strip: 4 `.hstat` cards in
  `repeat(3, 1fr) minmax(0, 1.5fr)`; the 4th (`Split`, e.g. `2 Push · 1 Pull · 1 Legs`) wraps via
  `.hstat-split strong` instead of ellipsizing — other values stay single-line. Item values use the
  grouped set formatter (`60 kg × 10, 10 · 62.5 kg × 8`; `15, 12 reps`; `60 kg`; `Done`); volume sums
  every set. Empty state with accent icon tile.
- **Set editor** (`#setDialog`, `.sets-dialog`): 580px modal in the same family, radius 24px,
  `max-height: min(86vh, 760px)`. Header: accent-dash kicker `Sets`, exercise name (25px Archivo
  800), meta `section · day`, X. Scrollable `.sets-body` holds one `.set-row` grid per set —
  `46px minmax(0,1fr) 108px 42px`: `Set N` label, weight field with in-field unit suffix, reps
  field, 42px ghost trash button (`.remove-set`); inputs 44px high. Below: dashed `.sets-add`
  `+ Add set` button (42px) plus `.sets-cap` note at 20 sets. Footer `.sets-foot`: live
  `.sets-total` (`3 sets · 1,700 kg volume`, bold count; volume only when a set has weight + reps)
  and the accent `Done` button. Live autosave on input; new rows clone the previous set; Enter
  walks weight → reps → new cloned row; removing a row shows the shared Undo toast inside the
  dialog; blank rows are dropped on close; focus returns to the originating chip (or `+ Add set` /
  check). ≤560px: rows `38px minmax(0,1fr) 64px 42px`, 15px inputs, 44px Done.
- **Confirm** (`#confirmDialog`): 420px; Cancel + confirm button (`.btn-accent` or `.btn-danger`).
- **Toast** (`#toast`): dark pill, bottom-centre, `role=status aria-live=polite`; optional action
  button (Undo, 8 s); re-parented on every dialog open/close.
- **Focus**: global `:focus-visible { outline: 3px solid var(--accent-ring); outline-offset: 2px }`;
  inputs swap border + 3px ring on focus; skip link slides in on focus.
- **Motion**: 160–260 ms ease transitions; `@keyframes rise` entrance on day switch (staggered
  0/.05/.09s); all animations/transitions collapse under `prefers-reduced-motion: reduce`.

## PWA install UI (wrapped copy only)

Injected by `build_pwa.py` between `pwa:*` comment markers plus `<style id="pwa-style">`; never
present in the single-file `workout-tracker.html`. CSS is self-contained (uses the theme tokens
with literal fallbacks) so wrapped older builds match too.

- **Install button** (`#installAppBtn`, `.foot .install-app-btn`): quiet pill at the end of the
  footer — `min-height: 44px`, padding `8px 16px 8px 12px`, `1px solid var(--line-strong)`,
  `border-radius: 999px`, `var(--surface)` on `var(--ink-2)`, 13px/600, 15px download icon. Hover:
  accent border + `--accent-soft` fill + `--accent-deep` text. Carries `hidden` until Chrome/Edge
  fires `beforeinstallprompt`; clicking calls `prompt()`, hides itself, and is hidden for good on
  `appinstalled`. Never rendered in the single-file HTML, in a browser tab without a pending
  prompt, or inside the installed app.
- **iOS hint** (`#installAppHint`, `.foot .install-app-hint`): one line on its own footer row —
  `Tap Share, then Add to Home Screen.` — 12.5px, `var(--ink-2)`. Shown only on iOS Safari (not
  CriOS/FxiOS/EdgiOS/OPiOS) when not standalone.
- **Standalone app**: manifest `display: standalone`, `theme_color`/`background_color` =
  `#F3F4F0` (splash + Android status bar), icons = the dumbbell mark white on ink `#131816`
  (`192`, `512`, maskable `512` with the mark at 72% inside the safe zone, apple-touch `180` at
  82% full-bleed). In `@media (display-mode: standalone)` the top bar takes
  `env(safe-area-inset-top)` padding and `body` takes `env(safe-area-inset-bottom)` so content
  clears the notch/status bar and home indicator.
- **Footer at 320–390 px**: button and hint sit below the footer note and credit; QA checks no
  horizontal overflow and the 44 px tap height at 390 px.

## Accessibility notes

- Landmarks: `header`, `main`, `footer`; skip link is the first tab stop (`#dayPanel`, `tabindex=-1`).
- Day switch: `role=tablist`, tabs `role=tab` + `aria-selected` + roving `tabindex`, panel
  `role=tabpanel` + `aria-labelledby="tab-<id>"` updated on switch; Arrow keys/Home/End work for any
  number of tabs.
- The clickable still is a pointer convenience with `aria-hidden="true" tabindex="-1"`; the labelled
  play button beside the title is the keyboard/AT path to the same preview. Play, muscle map, set
  chips, check, dialog controls and the file input each have an accessible name. Set chips read
  "Set N of <exercise>: <weight> for <reps> reps. Edit sets"; set-dialog inputs read "Set N weight in
  <unit> for <exercise>" / "Set N reps for <exercise>" and trashes "Remove set N".
- Ring: `role=img` with `aria-label="N of M exercises done"`; session sub-line is an `aria-live`
  region; toasts are polite live regions.
- Avoid duplicate ids: only one day renders at a time; ids are namespaced (`ex-title-<videoId>`,
  `pill-<sectionId>`, `list-<sectionId>`).
- `title` attributes mirror key labels (play source title, truncated provenance, stat tooltips).
