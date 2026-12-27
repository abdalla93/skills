# HTML contract — standalone page and embeddable fragment

Read this before building or changing HTML/CSS. The build script emits both artifacts from one rendered body; the validator enforces this contract.

## 1. Artifacts and naming

One Markdown input per run; the source file is never modified.

| Run | Outputs |
| --- | --- |
| Untranslated | `<slug>.html` + `<slug>.fragment.html` |
| Translated (English/Arabic) | `<slug>.en.html`, `<slug>.en.fragment.html`, `<slug>.ar.html`, `<slug>.ar.fragment.html`, plus `<slug>.<lang>.audit.json` for the audited target |

Default output directory is next to the input (or `--out-dir`); default slug is the input stem. Existing outputs are never overwritten: the builder picks `-2`, `-3`, … and reports the actual paths. `--out-name STEM` sets a specific stem (use `report.ar` for translated runs). Untranslated runs omit the language suffix.

## 2. Standalone page

```
<!doctype html>
<html lang="en" dir="ltr">
<head>
  meta charset="utf-8"
  meta viewport="width=device-width, initial-scale=1"
  meta name="color-scheme" content="light dark"      (optional, before CSS)
  meta name="description" content="…"                (required, non-empty)
  meta name="generator" content="md-to-html-fragment"
  meta name="mdoc-source-hash" content="<sha256>"    (translated builds only)
  <title>…</title>
  <style id="mdoc-shell-style"> … only html/body/@page rules … </style>
</head>
<body>
<!-- MDOC FRAGMENT START -->
… the fragment exactly as delivered …
<!-- MDOC FRAGMENT END -->
</body>
</html>
```

- Head CSS is **shell CSS only**: `html`, `body`, `@page`, and `@media`/`@supports` wrappers around `html`/`body` rules. No `@import`, no fragment selectors, no remote `url()`.
- `<meta name="color-scheme">` must come before the CSS.
- `<html lang dir>` must match the fragment root's `lang` and `dir`.
- Exactly one `MDOC FRAGMENT START` and one `MDOC FRAGMENT END` marker pair surrounds the fragment. The sibling `.fragment.html` must equal that extracted fragment; the validator reports `fragment-mismatch` otherwise.

## 3. Fragment

```
<article class="mdoc" data-md-fragment="md-<hash>" data-preset="technical|editorial|minimal"
         lang="…" dir="ltr|rtl" [data-theme="light|dark"] [data-md-source-hash="<sha256>"]>
  <style id="mdoc-<hash>-fragment-style"> @scope (.mdoc[data-md-fragment="md-<hash>"]) { :scope { … } … } </style>
  <a class="md-<hash>-skip" id="mdoc-<hash>-skip" href="#mdoc-<hash>-main">…</a>
  <div class="md-<hash>-wrap">
    <nav class="md-<hash>-toc" aria-labelledby="mdoc-<hash>-toc-title">…</nav>   (when 2+ h2+ headings or [TOC])
    <main class="md-<hash>-main" id="mdoc-<hash>-main"> … semantic content … </main>
  </div>
  <script id="mdoc-<hash>-fragment-script"> (function () { … })(); </script>
</article>
```

Required root attributes: `class="mdoc"`, `data-md-fragment="md-<hash>"`, `data-preset`, `lang`, `dir`. Optional: `data-theme` (explicit user choice only), `data-md-source-hash` (translated builds), `data-digits="arabic-indic"` (when the non-default digit system is selected). The fragment must contain exactly one top-level element and no `doctype`, `html`, `head`, `body`, `title`, `meta`, `base` or `link` tags. `<style>` must be the first element child; the single optional classic inline `<script>` must be the last element child. No external `src`, no other `<style>`/`<script>` blocks, no `iframe`/`object`/`embed`/`form`.

### Document hash

`<hash>` is the first 8 lowercase hex characters of SHA-256 over the input Markdown bytes after stripping a UTF-8 BOM. Same input and options → byte-identical output. The full SHA-256 (`--source-file`) is recorded in translated output.

### CSS conformance and scoping

Current HTML requires a `<style>` that is a descendant of `<body>` to wrap **every style rule and every scoped `@scope` rule inside a top-level `@scope (<scope-start>) { … }` rule**. The generated fragment has exactly one top-level `@scope (.mdoc[data-md-fragment="md-<hash>"]) { … }` whose scope start is the fragment root selector. Direct style rules outside it are non-conforming.

Inside the top-level `@scope`:

- Every selector must begin with `:scope` — the fragment root inside the scope. `:scope { … }` styles the root itself (tokens, background, colour, typography); `:scope .md-<hash>-x { … }` and `:scope a { … }` style descendants. Never anchor an in-scope selector with `.mdoc[data-md-fragment="md-<hash>"]` alone: the scoping root is not matched by ordinary selectors inside `@scope`, so such a root rule would silently never apply and every `var(--md-<hash>-…)` reference would collapse. (A real-browser regression test guards this.)
- Every class used in selectors (other than `:scope.mdoc` on the root) must start with `md-<hash>-`.
- No ID selectors, no `html`/`body`/`:root`, no bare `*` reset.
- Nested `@media`, `@supports`, `@container` are allowed.
- Prefixed `@keyframes`, `data:`-only `@font-face`, prefixed `@property`, and prefixed `@layer` (statement form; any `@layer` block containing style rules stays inside the mandatory `@scope`) are allowed.
- Forbidden: `@import`, remote `url()`, `@page`, `@charset`, `@namespace`, unprefixed names.
- Every custom property definition and `var()` reference must start with `--md-<hash>-`.

Custom CSS (`--custom-css FILE`) is either declarations only (wrapped in a `:scope { … }` rule; custom properties are prefixed) or simple `selector { declarations }` rules (each selector scoped with `:scope`; a leading `.mdoc` becomes `:scope`; comma lists handled; custom properties prefixed). `@import`, at-rules, remote `url()`, global selectors (`html`, `body`, `:root`, bare `*`) and nested blocks are rejected with exit 1. Re-run the validator with the same `--custom-css` when validating.

The browser floor: `@scope` became Baseline only in 2026. Pre-2026 browsers drop the fragment styling while the content stays readable. The standalone shell CSS is unaffected. Never emit non-conforming unwrapped rules as a fallback; state the browser floor.

### Host caveats

- Light DOM only. Shadow DOM is rejected: shadow roots break native `#id` anchors and still inherit host properties.
- A static fragment is **one instance per host document**; duplicating the same fragment duplicates IDs.
- Hosts may strip `<style>`/`<script>`, inject via `innerHTML`, or block inline code with CSP. Content stays readable when styling is stripped. Never promise universal embeddability; state these caveats in delivery. The standalone page is the safe share artifact.

## 4. IDs, slugs and references

- One final ID registry is built after parsing and sanitisation. It covers heading IDs (including explicit `{#custom-id}` heading anchors), TOC targets, footnotes/backlinks, `label[for]`, `aria-labelledby`/`aria-describedby`/`aria-controls`, table `headers`, chart `<title>`/`<desc>` IDs and fixed structural IDs.
- All IDs start with `mdoc-<hash>-`.
- Slug bases come from plain heading text: NFKC, lowercase, letters/digits (Unicode letters including Arabic) kept, runs of other characters collapsed to `-`, empty/invalid → `section-N`. Duplicates are resolved against the whole set of base slugs (`Foo`, `Foo`, `Foo 1` → `foo`, `foo-2`, `foo-1`).
- Internal `href="#…"` values are percent-encoded consistently; the validator unquotes fragments when resolving. Every internal link, TOC entry, footnote ref/backlink, ARIA ID reference, label `for` and table `headers` token must resolve. Duplicate IDs are errors.
- Footnote IDs use `mdoc-<hash>-fn-<safe>` and back-reference IDs `mdoc-<hash>-fnref-<safe>` (additional references get `-2`…).

## 5. Markdown coverage

Base: **CommonMark 0.31.2** plus **GFM 0.29-gfm** (tables, task lists, strikethrough, extended autolinks, tagfilter semantics).

Explicit extensions (each has its own fixtures):

- **YAML front matter**: leading `---` block; restricted scalar keys `title`, `language`, `description` (quoted or plain scalars); stripped before block parsing; unknown keys warn. `title` feeds `<title>`; `language` sets default `lang`; `description` feeds meta description.
- **Footnotes** `[^label]` and `[^label]: …` → ordered endnote list with backlinks.
- **TOC and anchors**: `[TOC]`/`[[TOC]]` forces a TOC; otherwise a TOC is generated when there are at least 2 headings of level 2–6. TOC is a `<nav>` labelled by its title element. A heading may end with an explicit anchor `{#custom-id}`; it becomes the heading ID base and internal `#custom-id` links resolve to the namespaced ID.
- **Math**: inline `$…$` (dollar-flanking rules: no space after the opening `$` or before the closing `$`, closing `$` not followed by a digit, single-line, and an opening `$` after a letter/digit like `R$9.9` never opens math — so currency amounts stay literal), display `$$` blocks and `math` fences. Offline build-time rendering to MathML/inline SVG is allowed only with a local offline converter; otherwise the escaped TeX source is shown in `<pre>`/`<code dir="ltr">` with a visible `.…-math-note`. Never load MathJax/KaTeX from a CDN.
- **Code fences**: keep `language-*` classes; static highlighting only (no JS/CDN); plain escaped code otherwise; all `<pre>` and `<code>` carry `dir="ltr"`.
- **Charset and images**: local raster images (png/jpeg/gif/webp) are embedded as `data:` URLs; remote or missing/SVG images become a visible placeholder note (never a network load).
- **Headings**: if the source has no H1, one is added from front matter title/filename; extra H1s are demoted to H2 with a warning. Heading rank skips are validator warnings (downward only).

## 6. Untrusted HTML, sanitisation and offline security

- Markdown rendering is not sanitisation. Raw HTML from Markdown is untrusted.
- Default: raw HTML is **escaped and shown as code/text** (inline raw tags escaped inline; HTML blocks in a `<pre><code>` with `…-raw-html`). It is never passed through.
- Optional: when DOMPurify + jsdom are already installed locally and reachable through a local Node runtime, raw HTML may be sanitised through a strict reduced allowlist (no `script`/`iframe`/`object`/`embed`/`form`/`base`/`meta`/`link`/raw `<style>`, no `on*` attributes, `javascript:`/`vbscript:`/dangerous `data:` URLs or active SVG/MathML). Never install packages, never regex-sanitise, never modify markup after sanitising.
- Emitted JS: one classic IIFE, no globals, inline handlers, `eval`, `new Function`, network APIs (`fetch`, XHR, WebSocket, EventSource, sendBeacon, dynamic import), `innerHTML`, `document.write`, cookies or `src` scripts. Uses `addEventListener`, `root.querySelector`, `textContent`.
- Offline self-containment: zero network requests on load beyond the file. No `<link>`, `@import`, remote `url()`, remote `src`, remote media, refresh meta, frames or dynamic imports. External `<a href>` links are click-only (safe `rel` when opening a new tab). Data URLs expand bytes ~4/3; keep embedded binaries small (the validator warns above 1.5 MB).
- CDN opt-out: only when the user explicitly names a host; record it and validate the allowlist. A standalone CSP meta is defence in depth only; it cannot set `frame-ancestors`/`sandbox`/`report-uri` and applies only after it appears.

## 7. Structure, accessibility, responsive and print

- Root `<article>`, skip link targeting `<main>`, one H1, TOC in `<nav aria-labelledby>`, real headings/lists.
- Tables: `<caption>`, `<thead>`, `scope` on every `<th>`, inside `<div role="region" tabindex="0" aria-label="…">`; table caption defaults to the current heading or `Table N`.
- Figures: every `<figure>` has a non-empty `<figcaption>`; charts also have an accessible SVG (`role="img"`, `aria-labelledby` referencing `<title>`/`<desc>`), visible data table, source line and optional agent label.
- SVGs: either `aria-hidden="true"` or `role="img"` with `<title>`/`aria-labelledby`.
- Images: non-empty `alt`, `src`; no remote `src`.
- Controls (theme toggle) are `hidden` until JS reveals them; only `<button>` elements may be `hidden`; content must be complete with JS off. Optional tabs/filters are rendered visible by default and only enhanced by JS with real buttons, `aria-expanded`/`aria-controls`, and keyboard support. Tooltips are keyboard/focus reachable, Esc-dismissible, and never the only place exact values appear.
- Visible `:focus-visible` (3:1), ≥24×24 px targets, `prefers-reduced-motion` disables non-essential transitions, `prefers-contrast: more` and `forced-colors: active` fallbacks use borders/labels rather than shadows.
- Responsive: fluid single column, no page-level horizontal scroll at 320 CSS px; wide tables/code scroll in labelled wrappers.
- Print: print CSS at the end of the fragment (`@media print`): reset to light tokens, hide JS controls, reset sticky positioning, avoid breaking small blocks (`break-inside`), repeat table headers, wrap long URLs/code, append ` (url)` after external links; `print-color-adjust: exact` is only a request; `@page` and shell rules live only in the standalone shell style.

## 8. Script interfaces

All scripts are Python 3 stdlib only (3.9+), offline, and never install tools. Exit codes: `0` success/pass (warnings allowed), `1` content/validation failure, `2` unreadable/usage error.

### Build

```
python scripts/build.py INPUT.md [--out-dir DIR] [--out-name STEM]
                        [--preset technical|editorial|minimal]
                        [--lang CODE] [--dir ltr|rtl]
                        [--digits western|arabic-indic]
                        [--custom-css FILE] [--source-file SOURCE.md]
                        [--json]
```

Defaults: preset `technical`; `lang` from front matter `language` else `en`; `dir` `rtl` for RTL language tags (`ar`, `he`, `fa`, `ur`, …), else `ltr`; `digits` `western` (optional `arabic-indic` converts only normal prose digits, never code/URLs/IDs, and records `data-digits` on the root). `--source-file` records the SHA-256 of the original source (used for translated builds). `--json` prints outputs, hash, preset, lang, dir, digits, warnings, renderer outcomes, sanitizer mode and counts. Existing outputs get automatic `-2`, `-3` suffixes. A failed build writes no output.

### Validate

```
python scripts/validate.py FILE [FILE ...] [--fragment FRAGMENT.html]
                        [--source SOURCE.md] [--custom-css FILE]
                        [--browser] [--json]
```

- Filenames ending `.fragment.html` are validated as fragments; others as standalone pages (their embedded fragment is validated; a sibling `.fragment.html` must match it or `fragment-mismatch` is reported).
- `--source` against a standalone checks the document hash matches the source, rebuilds deterministically and reports `nondeterministic` if the delivered standalone/embedded fragment differ from the rebuild (this also catches chart data that differs from the source). Pass `--custom-css` too if the build used custom CSS. Translated builds' `data-md-source-hash` is checked by the parity gate against the original source.
- Checks: standalone/fragment skeleton; style-first; document tags in fragment; single top-level `@scope` whose scope start is the root selector, with every selector beginning `:scope`; CSS scoping/class/custom-property/at-rule/URL checks; shell CSS rules; print CSS present (`@media print` required in the fragment); token-contrast check on the light/dark root token sets (ink/bg, muted/bg, accent/bg, accent_ink/accent, code_ink/code_bg, ink/surface); ID uniqueness/prefix/references; banned tags/attributes/URL schemes (`a[href]` limited to http/https/mailto/relative/fragment; unsafe `data:`/`ftp:`/`file:` schemes rejected); script safety; remote resources; hidden content; `lang`/`dir`; RTL rules (`:lang(ar)`, `<pre>`/`<code dir="ltr">`, no `letter-spacing`/justify/`direction`); alt/captions/figures/table scopes; SVG accessibility; math note; chart table/snapshot consistency including SVG value labels and agent label; placeholders (`[REPLACE:`, `{{…}}`, TODO/TBD/FIXME); heading H1/rank warnings; size warning >1.5 MB.
- `--custom-css FILE` is validated too (rejected at build and reported as `custom-css` by the validator); pass the same file with `--source` for the deterministic rebuild.
- `--json` report fields: `schemaVersion`, `ok`, `files` (`[{path, kind: standalone|fragment}]`), `errors`, `warnings` (each `{code, message, file?, detail?}`), `metrics` (`files`, `bytes`, `headings`, `links`, `images`, `tables`, `figures`, `charts`, `diagrams`), `browserChecks` (`{ran, reason, results}`).
- `--browser` probes for a local Playwright installation; when present it runs JS-on/off content, zero-request, 320 px reflow and print-media checks and records `{name, passed, detail?}` results. When absent it reports `ran: false` with a reason. Never fabricate browser, print, screen-reader, RTL or PDF/UA checks.

## 9. Known limits

- No browser, screen-reader, print/PDF or RTL renderer is executed by the deterministic validator; report them as not run unless the user runs a real browser.
- Optional diagram/math/sanitiser tools are only used when already installed; absence produces the documented visible fallbacks.
- The validator never contacts remote services (the W3C Nu validator was unreachable on the research date).
