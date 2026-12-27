# Styling, presets, components, RTL and Arabic

The build script owns the CSS. You pick a preset (default `technical`), optionally pass scoped custom CSS/tokens, and set `lang`/`dir`. Preset tokens live in `assets/presets.json`.

## 1. Token architecture

Three layers:

1. **Primitive/semantic values** in `assets/presets.json` per preset, per mode (`light`, `dark`). Keys:
   `bg`, `surface`, `surface2`, `ink`, `muted`, `line`, `accent`, `accent_ink`, `accent_soft`, `code_bg`, `code_ink`, `focus`, `note_bg`, `note_border`, `warn_bg`, `warn_border`, `c1`–`c6`.
2. **Semantic CSS custom properties** emitted on the fragment root as `--md-<hash>-<key>`; components consume these variables only.
3. **Optional component overrides** via `--custom-css` (declarations or rules scoped under the root).

Presets: `technical` (default), `editorial`, `minimal`. Every preset supplies complete light and dark sets and passes WCAG 2.2 AA: normal text ≥4.5:1, large text/UI/focus/meaningful graphics ≥3:1; `ink`/`bg` ≥7:1 and `code_ink`/`code_bg` ≥7:1 in this implementation (tests enforce the pairs).

Colour scheme: root sets `color-scheme: light dark`; dark tokens apply through `@media (prefers-color-scheme: dark)` and `[data-theme="dark"]`; explicit `[data-theme="light"]`/`[data-theme="dark"]` set `color-scheme` and must not be overridden. The standalone head puts `<meta name="color-scheme" content="light dark">` before CSS. The theme toggle (JS) sets `data-theme` and the `color-scheme` style on the root; without JS the system preference applies.

Custom CSS/tokens (`--custom-css FILE`):

- Declaration form: `--accent: #114488; --radius: 6px;` → wrapped in a `:scope { … }` rule; custom properties are prefixed to `--md-<hash>-…`.
- Rule form: `a { text-decoration: underline; }` → `:scope a { text-decoration: underline; }` (a leading `.mdoc` becomes `:scope`).
- Rejected: `@import`, at-rules, remote `url()`, global selectors (`html`, `body`, `:root`, bare `*`), nested blocks, malformed declarations. Re-run the validator with the same `--custom-css`.

## 2. Components and class names

All generated classes (other than root `mdoc`) are `md-<hash>-<name>`; `language-*` on code is the only other class. Main names: `skip`, `wrap`, `toc`, `toc-title`, `toc-list`, `toc-item`, `main`, `toolbar`, `theme`, `copy`, `h1`–`h6`, `p`, `li`, `list`, `task-list`, `task-item`, `task-check`, `quote`, `pre`, `hr`, `table-wrap`, `table`, `th`, `td`, `align-*`, `figure`, `figcap`, `fig-title`, `fig-sub`, `fig-source`, `fig-transform`, `agent-label`, `chart-svg`, `chart-grid`, `chart-axis`, `chart-text`, `chart-value`, `chart-line`, `chart-dot`, `chart-range`, `c1`–`c6`, `footnotes`, `footnotes-title`, `fnref`, `fn-backref`, `math`, `math-note`, `math-block`, `math-fallback`, `diagram-fallback`, `diagram-note`, `diagram-summary`, `raw-html`, `img-missing`, `diagram-source`.

Semantic markup the validator expects:

- `<article class="mdoc">` root → skip link → wrapper → `<nav>` TOC and `<main id="mdoc-<hash>-main">`.
- One `<h1>`; heading rank skips are warnings (closing subsections may go up).
- Tables: `<caption>` (current heading or `Table N`), `<thead>`, every `<th>` has `scope="col|row"`, inside `<div class="…-table-wrap" role="region" aria-label="…" tabindex="0">`.
- Figures: `<figure>` + `<figcaption>`; charts: SVG `role="img"` labelled by `<title>`/`<desc>`, visible data table, source line.
- Callouts: use a `role="note"` container (not one `<aside>` landmark per callout). Cards as `<article>`/`<section aria-labelledby>`. Steps/timelines as `<ol>` with `<time datetime>`. Footnotes as an ordered endnote list.
- Native `<button>` for controls; visible `:focus-visible` outline at 3:1; targets ≥24×24 px; `aria-label`/`aria-labelledby` localised (sourced or flagged; see §4).

## 3. RTL and Arabic typography

- Put `lang="ar"` and `dir="rtl"` on **both** `<html>` and the fragment root. `lang` and `dir` are independent; never use CSS `direction` as the base direction (no `direction:` property in the CSS).
- Use logical properties throughout (`margin-inline`, `padding-inline`, `border-inline-start`, `text-align: start`, …). Never hide content with direction-dependent off-screen offsets such as `inset-inline-start: -9999px` (in RTL that overflows horizontally and creates a huge scroll range); use a clip/clip-path visually-hidden pattern that works in both directions.
- Isolate opposite-direction runs: inline code gets `<code dir="ltr">`; bare URLs and Latin/number runs in Arabic text get one `<bdi dir="ltr">` per **maximal** LTR run (signs, thousands separators, `%`, ranges, multi-word Latin names and Latin-only quotations stay together in a single isolate — splitting them into separate bdis makes RTL browsers reverse words/amounts); external link labels that are URLs are wrapped; `<pre>` and `<code>` always carry `dir="ltr"`. Put a leading RLM/LRI isolate in `<title>`/attributes starting with Latin (the builder prefixes the document title and description with U+200F when they start with Latin/numeric text); never use `bidi-override` on prose; SVG `<text>` elements get explicit `direction="ltr"` (chart text and sanitised renderer SVG).
- Arabic typography: system stack `system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", "Noto Sans Arabic", Arial, sans-serif`; no network fonts. Optional embedding: WOFF2 with Arabic shaping tables, explicit byte budget, OFL 1.1 notices (`IBM Plex Sans Arabic` carries the Reserved Font Name "Plex"; `Noto Sans Arabic` is OFL 1.1). No `letter-spacing`, no justification, no fixed text heights; line-height ≥1.5 (the CSS uses 1.7 for `:lang(ar)`).
- Digits: default Western `0-9`; an explicit optional Arabic-Indic (`٠-٩`) flag is a project choice (`build.py --digits arabic-indic`, recorded as `data-digits="arabic-indic"` on the root). The flag converts only normal prose text; code, URLs, IDs, phone numbers, version strings and data values stay unchanged. Never auto-convert digits. Arabic comma `،`, question mark `؟`; diacritics only to disambiguate or mark passive verbs. Generic instructions use gender-neutral verbal nouns/plurals.
- Dates/units/percentages follow the style sheet. Default convention (a documented policy choice, overridable per project): Latin/Western digits with `%` immediately after the number (`25%`), units after a non-breaking space (`12 kg`), digits/units isolated as LTR runs. State any override explicitly.

## 4. UI strings (sourced vs unverified)

The builder emits a small set of visible UI strings. Only these have an opened Arabic source (Arabic Content Style Guide, UX Writing بالعربي, https://csg.uxwritingar.com/, MIT licence, single practitioner source with AI-assisted edits; include attribution if its wording is bundled):

| Key | English | Arabic | Status |
| --- | --- | --- | --- |
| `copy` | Copy | نسخ | sourced |
| `dark_mode` | Dark mode | الوضع الداكن | sourced |
| `light_mode` | Light mode | الوضع الفاتح | sourced (named as opposite in the Dark mode entry) |
| `next` | Next | التالي | sourced |
| `skip` (skip link) | Skip to main content | الانتقال إلى المحتوى الرئيسي | sourced close variant |
| — | Skip | تخطي | sourced |
| — | Back | رجوع | sourced (used for footnote backlink) |
| — | Close | إغلاق | sourced |
| — | Cancel | إلغاء | sourced |

Everything else is **unverified** (10 of 14 checked document-UI labels had no opened source): Contents, Print, Back to top, Note, Warning, Figure, Table, Source, On this page, Previous, Footnotes, Data table, Agent-generated visual, Copied, Diagram, Page tools. In Arabic builds these render as English text wrapped in `<span lang="en" data-mdoc-unverified-ui="true">…</span>` with an HTML comment `<!-- unverified UI string — needs Arabic human review: … -->`; never present unsourced Arabic wording as authoritative. With a user-supplied glossary, replace them in the translated Markdown/build inputs accordingly.

`assets/glossary.starter.json` contains the sourced entries, warnings, and the unverified label list.

## 5. Print, contrast and motion

- `@media print` is emitted at the end of the fragment: light tokens are forced, the toolbar/theme/copy controls hidden, layout unconstrained, external `http` links get ` (url)` appended, pre/table/figure/quote/fallback blocks avoid breaking, big tables can fragment with repeating `<thead>`, long code/URLs wrap.
- `prefers-contrast: more` strengthens lines and underlines links; `forced-colors: active` adds `1px solid ButtonText` borders to controls/containers and underlines links (no state relies on shadows alone); `prefers-reduced-motion: reduce` disables transitions/animations.
- Print-to-PDF (`@page` margin boxes, PDF/UA) was not verified; report as not run unless checked in a real browser.
