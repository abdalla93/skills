# HTML contract — template anatomy, components, rules

Read this before writing the report HTML. The house template (`assets/report-template.html`) already contains the shell, the complete stylesheet and the enhancement script; you fill the article and copy components from here. Class names below are load-bearing — the stylesheet and validator depend on them.

## 1. Template anatomy

```
<!doctype html>
<html lang="en" dir="ltr">                     ← set lang + dir
<head>
  meta charset / viewport / color-scheme / description / generator / title
  <style id="rr-shell-style"> … page frame only (html/body background, @page, smooth scroll) … </style>
</head>
<body>
  <!-- ═══ REPORT FRAGMENT START ═══ -->
  <style id="rr-fragment-style"> … all report CSS, every selector scoped under .rr-report … </style>
  <article class="rr-report" id="rr-report" lang="en" dir="ltr" aria-labelledby="rr-title">
     toolbar → hero → layout (nav.rr-toc + main.rr-main) → footer → a.rr-toplink
  </article>
  <script id="rr-fragment-script"> … progressive enhancements … </script>
  <!-- ═══ REPORT FRAGMENT END ═══ -->
</body>
</html>
```

- **One shell style, one fragment style, one script, one article.** No other `<style>`/`<script>` blocks, no external files, no `<iframe>`/`<object>`/`<embed>`, no `@import`, no `url(http…)`.
- **Fragment boundary:** everything between the two marker comments is what `scripts/extract_fragment.py` extracts. It must stay self-sufficient: scoped CSS + the article + the script. Never move the toolbar/hero/footer out of the article, and never reference the shell style from inside the fragment.
- **CSS scoping:** every selector in `#rr-fragment-style` must contain `.rr-report`. At-rules allowed: `@media`, `@supports`, `@container`, and `@keyframes` whose name starts with `rr-`. No `@page`, `@import`, `@font-face`, `@property`, `@layer` or `@namespace` inside the fragment. Put extra CSS at the end of the fragment style, scoped like `.rr-report .my-widget { … }`.
- **Do not edit** the shell style, the marker comments, the script's `rr-report` lookup, or the ids `rr-report`, `rr-title`, `rr-top`, `rr-main`, `rr-takeaways`, `rr-method`, `rr-sources`, `rr-fragment-style`, `rr-fragment-script`.
- **JS-only UI** hides unless `rr-js` is on the article. The report must read completely without JS: theme follows `prefers-color-scheme`; TOC is a native `<details open>`; accordions are native `<details>`; citations and TOC links are anchors.
- **Reading order:** `a.rr-skip` → toolbar → `header.rr-hero#rr-top` → `nav.rr-toc` + `main.rr-main#rr-main` → `footer.rr-footer` → `a.rr-toplink`.

## 2. Localisation and direction

Set the language on **both** `<html>` and `<article>`; set `dir="rtl"` on both for Arabic, Hebrew, Persian, Urdu, etc. (`dir="ltr"` otherwise). The validator fails on RTL languages without `dir="rtl"`, warns on mismatch.

Translate these UI strings (they are visible text or accessible names):

| Where | English source string |
| --- | --- |
| Skip link | `Skip to main content` |
| Toolbar brand | `Research Report` |
| Theme toggle `aria-label` / `title` (in the script) | `Switch to dark theme` / `Switch to light theme`; `Dark theme` / `Light theme` |
| Contents summary and TOC `aria-label` | `Contents` |
| Hero meta label | `Report details` |
| Hero meta labels | `As of`, `Reading time`, `Sources`, `cited`; reading-time unit `min` (script: `mins + ' min'`) |
| Takeaways heading | `The short version` |
| Method heading | `How this was researched` |
| Sources heading | `Sources`; meta note and `Accessed` |
| Back-to-top `aria-label` | `Back to top` |
| Footer fine print | `Made with the research-report skill.` |

Durations, dates and numerals: use Western digits for consistency; write dates in the reader's language (`21 ديسمبر 2026`) but keep `<time datetime="2026-12-21">` ISO. Keep the `<meta name="description">` and `<title>` in the report language. `content-language`-style UI strings in the validator messages are English only.

## 3. Required page structure

### Hero

```html
<header class="rr-hero" id="rr-top">
  <p class="rr-kicker">
    <span class="rr-kicker__type">Explainer</span>
    <span class="rr-kicker__dot" aria-hidden="true"></span>
    <time datetime="2026-12-21">21 December 2026</time>
  </p>
  <h1 class="rr-title" id="rr-title">How grid-scale batteries keep the lights on after sunset</h1>
  <p class="rr-deck">One or two sentences: what this report answers, for whom, why it matters.</p>
  <ul class="rr-meta" aria-label="Report details">
    <li><span class="rr-meta__label">As of</span> <time datetime="2026-12-21">21 Dec 2026</time></li>
    <li><span class="rr-meta__label">Reading time</span> <span data-rr-readtime>9 min</span></li>
    <li><span class="rr-meta__label">Sources</span> <span>12 cited</span></li>
  </ul>
</header>
```

`rr-kicker__type` = report type (Explainer, Comparison, How-to, Landscape, Timeline, Decision brief, Profile). The `<time>` in the kicker and the "As of" date are required (the validator checks the hero has a `time[datetime]`). The script updates `[data-rr-readtime]`; the static value is the fallback.

### Table of contents

```html
<nav class="rr-toc" id="rr-toc" aria-label="Contents">
  <details class="rr-toc__details" open>
    <summary class="rr-toc__summary">Contents</summary>
    <ol class="rr-toc__list">
      <li><a href="#rr-takeaways">The short version</a></li>
      <li><a href="#how-it-works"><span class="rr-toc__num">01</span> How a grid battery works</a></li>
      <li><a href="#numbers"><span class="rr-toc__num">02</span> What the numbers say</a></li>
      <li><a href="#rr-method">How this was researched</a></li>
      <li><a href="#rr-sources">Sources</a></li>
    </ol>
  </details>
</nav>
```

Every `<section id>` inside `<main>` must have a TOC entry; TOC order = page order; numbers match `.rr-secnum`. The script collapses the list on narrow containers and highlights the current section.

### Key takeaways (`#rr-takeaways`)

```html
<section class="rr-section rr-takeaways" id="rr-takeaways" aria-labelledby="rr-takeaways-title">
  <div class="rr-takeaways__card">
    <h2 class="rr-h2" id="rr-takeaways-title">The short version</h2>
    <ol class="rr-takeaways__list">
      <li><span class="rr-takeaways__text"><strong>Batteries move cheap midday power into the evening peak.</strong> A grid battery charges when power is abundant and discharges when it is scarce.<a class="rr-cite" href="#src-1">[1]</a></span></li>
      <li><span class="rr-takeaways__text">… 3–6 items …</span></li>
    </ol>
  </div>
</section>
```

**One wrapper `<span class="rr-takeaways__text">` per `<li>`** — extra direct children break the grid layout.

### Body section skeleton

```html
<section class="rr-section" id="how-it-works" aria-labelledby="how-it-works-title">
  <h2 class="rr-h2" id="how-it-works-title"><span class="rr-secnum" aria-hidden="true">01</span>How a grid battery works</h2>
  <p class="rr-lead">Opening paragraph: state this section's point in two or three plain sentences.<a class="rr-cite" href="#src-1">[1]</a></p>
  … paragraphs, figure, h3s, callouts, tables …
  <h3 class="rr-h3" id="cells-to-substation">From cells to a substation</h3>
  <p>…</p>
</section>
```

- `id` on the section = TOC/anchor target; `h2` id = `aria-labelledby`. Headings inside a section start at `h2` then `h3` (never skip a level; the validator fails on skips).
- Use `<p class="rr-lead">` for the opening paragraph of the first sections only.

### Method box (`#rr-method`) and Sources (`#rr-sources`)

```html
<section class="rr-section" id="rr-method" aria-labelledby="rr-method-title">
  <h2 class="rr-h2" id="rr-method-title">How this was researched</h2>
  <div class="rr-method__card">
    <dl class="rr-facts">
      <div><dt>Research date</dt><dd><time datetime="2026-12-21">21 December 2026</time></dd></div>
      <div><dt>Sources</dt><dd>12 cited of 34 reviewed</dd></div>
      <div><dt>Evidence standard</dt><dd>Primary sources first; key claims cross-checked; contested points labelled.</dd></div>
      <div><dt>Language</dt><dd>English</dd></div>
    </dl>
    <p class="rr-method__limits"><strong>Limits.</strong> What is out of scope, where evidence is thin, what would change the picture.</p>
  </div>
</section>

<section class="rr-section" id="rr-sources" aria-labelledby="rr-sources-title">
  <h2 class="rr-h2" id="rr-sources-title">Sources</h2>
  <p class="rr-sources__note">Every source below was opened and checked on 21 December 2026. Numbers match the inline citations.</p>
  <ol class="rr-sources">
    <li id="src-1"><a href="https://example.org/report" target="_blank" rel="noopener noreferrer">Exact page title</a> — Publisher, <time datetime="2026-03-10">10 Mar 2026</time>.<span class="rr-sources__meta">Accessed 21 Dec 2026</span></li>
    <li id="src-2">…</li>
  </ol>
</section>
```

Inline citation: `<a class="rr-cite" href="#src-1">[1]</a>` immediately after the claim (inside the sentence's final punctuation). Keep numbers in first-use order.

### Footer

```html
<footer class="rr-footer">
  <div class="rr-footer__inner">
    <p><strong>Report title</strong> — Research Report. Published <time datetime="2026-12-21">21 December 2026</time>. Facts and figures are as of the research date; re-check live figures before relying on them for decisions.</p>
    <p class="rr-fineprint">Made with the <code>research-report</code> skill.</p>
  </div>
</footer>
```

## 4. Component library

### Stat cards (2–4 per row; every number sourced)

```html
<div class="rr-stats" role="list">
  <div class="rr-stat" role="listitem">
    <p class="rr-stat__num">4<span class="rr-stat__unit">hours</span></p>
    <p class="rr-stat__label">Typical duration of a new utility-scale battery</p>
    <p class="rr-stat__src">Source: <a class="rr-cite" href="#src-6">[6]</a></p>
  </div>
</div>
```

Keep the number short (`1,300`, `−90`, `4`); put units in `.rr-stat__unit`; explain the base in the label.

### Callouts (max one or two per section)

```html
<aside class="rr-callout rr-callout--why" aria-label="Why it matters">
  <p class="rr-callout__label">Why it matters</p>
  <p>One short paragraph with a citation if it makes a factual claim.<a class="rr-cite" href="#src-4">[4]</a></p>
</aside>
```

Variants: `rr-callout--why` (accent, "Why it matters"), `rr-callout--how` (teal, "How it works"), `rr-callout--watch` (amber, "Watch out" / caveats), `rr-callout--myth` (plum, "Common misconception"), `rr-callout--note` (neutral, "Note"). Keep the label text matching the variant.

### Evidence badges

```html
<p>Long-duration storage is improving quickly but remains costly. <span class="rr-badge rr-badge--mixed">Contested</span></p>
```

`rr-badge--strong` Well-established · `rr-badge--mixed` Contested · `rr-badge--early` Early evidence · `rr-badge--unknown` Unknown · `rr-badge--critical` High risk (for warnings, not evidence). Badge text is always visible; never rely on colour alone. The label set comes from `references/research-method.md`.

### Figure with a generated chart

```html
<figure class="rr-fig" id="fig-additions">
  <figcaption class="rr-fig__caption">
    <span class="rr-fig__label">Figure 2</span>
    <span class="rr-fig__title">Annual additions have tripled since 2021</span>
    <span class="rr-fig__sub">New utility-scale battery capacity added each year, gigawatts</span>
  </figcaption>
  <div class="rr-fig__canvas"><!-- paste the <svg class="rr-chart …"> from make_chart.py here --></div>
  <p class="rr-fig__foot"><span class="rr-fig__source">Source: IEA, Batteries and Secure Energy Transitions (2025)</span><a class="rr-cite" href="#src-2">[2]</a></p>
</figure>
```

- The title is the **takeaway** (a claim), the subtitle says **what is plotted** (unit, scope, period). The `.rr-fig__source` line is required on every figure; for conceptual diagrams write `Synthesis based on [2], [5]`.
- Wrap the SVG exactly as emitted (it carries `role="img"`, `<title>`, `<desc>`, `viewBox` and class `rr-chart rr-chart--wide`). The wrapper scrolls wide charts on small screens.

### Figure with a hand-authored diagram

```html
<figure class="rr-fig">
  <figcaption class="rr-fig__caption">
    <span class="rr-fig__label">Figure 1</span>
    <span class="rr-fig__title">One daily loop: charge at noon, discharge at dusk</span>
    <span class="rr-fig__sub">How a four-hour battery links generation, storage and the evening peak</span>
  </figcaption>
  <div class="rr-fig__canvas">
    <svg class="rr-diagram rr-diagram--wide" viewBox="0 0 720 236" role="img" aria-labelledby="diag-loop-t diag-loop-d" xmlns="http://www.w3.org/2000/svg" focusable="false">
      <title id="diag-loop-t">One daily loop of grid battery storage</title>
      <desc id="diag-loop-d">Four steps: generation makes surplus power; the battery charges; it discharges after sunset; the grid balances supply and demand.</desc>
      <defs><marker id="rr-arrow-loop" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path class="rr-arrowhead" d="M0 0 L10 5 L0 10 z"/></marker></defs>
      <rect class="rr-node rr-node--teal" x="8" y="40" width="160" height="76" rx="12"/>
      <text class="rr-label" x="24" y="70">1 · Generation</text>
      <text class="rr-sublabel" x="24" y="91">Solar and wind make more</text>
      <text class="rr-sublabel" x="24" y="106">power than needed</text>
      <line class="rr-link rr-link--teal" x1="172" y1="78" x2="208" y2="78" marker-end="url(#rr-arrow-loop)"/>
      … more nodes/arrows …
    </svg>
  </div>
  <p class="rr-fig__foot"><span class="rr-fig__source">Synthesis based on [1], [5] and [7]</span></p>
</figure>
```

Available `.rr-diagram` classes: `rr-node`, `rr-node--accent`, `rr-node--teal`, `rr-link`, `rr-link--accent`, `rr-link--teal`, `rr-link--dashed`, `rr-arrowhead`, `rr-arrowhead--accent`, `rr-arrowhead--teal`, `rr-label`, `rr-sublabel`, `rr-num`, `rr-axis`, `rr-band`. Every hand-written id must be unique on the page (prefix `diag-…`, marker ids `rr-arrow-…`). Keep node text short: one label line + up to two sublabel lines. 3–5 nodes per diagram.

### Figure with an AI illustration (optional)

```html
<figure class="rr-fig rr-fig--image">
  <img class="rr-img" src="data:image/jpeg;base64,…" alt="AI-generated illustration of battery containers on a sunny grid substation" width="1400" height="788" loading="lazy" decoding="async">
  <figcaption class="rr-fig__caption">
    <span class="rr-fig__label">Cover illustration</span>
    <span class="rr-fig__title">Storing midday sun for the evening peak</span>
    <span class="rr-fig__sub">Conceptual illustration, not a photograph of a specific site. <span class="rr-ai-note">AI-generated illustration</span></span>
  </figcaption>
  <p class="rr-fig__foot"><span class="rr-fig__source">Illustration: AI-generated with [tool], 21 Dec 2026.</span></p>
</figure>
```

The word "AI-generated" must appear in the `<figcaption>` of every `<img>` figure (validator). `width`/`height` must be the real pixel dimensions. Use `references/image-generation.md` for producing and embedding it.

### Comparison table

```html
<div class="rr-table-wrap" role="region" aria-label="Storage technologies compared" tabindex="0">
  <table class="rr-table">
    <caption>How the main grid-storage options compare</caption>
    <thead>
      <tr><th scope="col">Technology</th><th scope="col">Typical duration</th><th scope="col" class="rr-num">Round-trip efficiency</th></tr>
    </thead>
    <tbody>
      <tr class="rr-table__hl"><th scope="row">Lithium-ion</th><td>2–6 hours</td><td class="rr-num">85–92%</td></tr>
      <tr><th scope="row">Pumped hydro</th><td>6–20+ hours</td><td class="rr-num">70–85%</td></tr>
    </tbody>
  </table>
</div>
```

Caption states the takeaway or what is compared. `.rr-table__hl` highlights the recommended/best row (one per table). `.rr-num` right-aligns numbers (flips in RTL). ≤6 columns, ≤12 rows.

### Timeline

```html
<ol class="rr-timeline">
  <li>
    <time class="rr-timeline__date" datetime="2024">2024</time>
    <span class="rr-timeline__title">Battery pack prices hit a record low</span>
    <p>One sentence on what happened and why it mattered.<a class="rr-cite" href="#src-3">[3]</a></p>
  </li>
</ol>
```

### Steps

```html
<ol class="rr-steps">
  <li><span class="rr-steps__title">Check your starting point</span><p>What to do, why, and how to tell it worked.</p></li>
  <li><span class="rr-steps__title">Run the baseline</span><p>…</p></li>
</ol>
```

### Pros / cons split

```html
<div class="rr-split">
  <div class="rr-split__col">
    <p class="rr-split__title">What batteries are good at</p>
    <ul><li>…</li></ul>
  </div>
  <div class="rr-split__col rr-split__col--con">
    <p class="rr-split__title">Where they fall short</p>
    <ul><li>…</li></ul>
  </div>
</div>
```

### Flow diagram (CSS steps with connectors)

```html
<ol class="rr-flow">
  <li><span class="rr-flow__title">Generation</span><p>Solar and wind make more power than needed.</p></li>
  <li><span class="rr-flow__title">Charge</span><p>Surplus tops up the battery.</p></li>
  <li><span class="rr-flow__title">Discharge</span><p>Stored power fills the evening gap.</p></li>
</ol>
```

The CSS adds arrows between items automatically and flips them for RTL.

### Layer stack

```html
<ul class="rr-layers">
  <li><span class="rr-layers__name">Cell</span><span class="rr-layers__desc">Stores charge; thousands are grouped into modules.</span></li>
  <li><span class="rr-layers__name">Rack</span><span class="rr-layers__desc">Modules slot into racks with cooling and monitoring.</span></li>
  <li><span class="rr-layers__name">Container</span><span class="rr-layers__desc">Racks ship inside weatherproof containers.</span></li>
</ul>
```

The first six items pick up palette colours c1…c6 automatically.

### 2×2 matrix

```html
<div class="rr-matrix" role="group" aria-label="Storage options by cost and duration">
  <span class="rr-matrix__axis rr-matrix__axis--corner" aria-hidden="true"></span>
  <span class="rr-matrix__axis">Cheap</span>
  <span class="rr-matrix__axis">Expensive</span>
  <span class="rr-matrix__axis rr-matrix__axis--y">Long duration</span>
  <div class="rr-matrix__cell rr-matrix__cell--hl"><span class="rr-matrix__title">Flow batteries</span><p>Multi-hour pilot projects.</p></div>
  <div class="rr-matrix__cell"><span class="rr-matrix__title">Green hydrogen</span><p>Seasonal backup.</p></div>
  <span class="rr-matrix__axis rr-matrix__axis--y">Short duration</span>
  <div class="rr-matrix__cell"><span class="rr-matrix__title">Lithium-ion</span><p>Daily shifting and frequency response.</p></div>
  <div class="rr-matrix__cell"><span class="rr-matrix__title">Supercapacitors</span><p>Seconds-scale power quality.</p></div>
</div>
```

Read as: top row = long duration, bottom row = short duration, left column = cheap, right column = expensive. Explain the axes in the paragraph or figure caption.

### Card grid

```html
<ul class="rr-cards">
  <li><p class="rr-card__meta">Best for small teams</p><p class="rr-card__title">Option A</p><p>One-line reason and trade-off.</p></li>
  <li><p class="rr-card__meta">Best for scale</p><p class="rr-card__title">Option B</p><p>One-line reason and trade-off.</p></li>
</ul>
```

### Accordion (FAQ / deep dives)

```html
<details class="rr-accordion">
  <summary>Do grid batteries really run out after four hours?</summary>
  <div class="rr-accordion__body"><p>Answer with a citation.<a class="rr-cite" href="#src-8">[8]</a></p></div>
</details>
```

Keep the answer short. Do not hide the report's main argument in accordions. The script opens them when printing.

### Glossary

```html
<dl class="rr-glossary">
  <div><dt>Power capacity</dt><dd>How much electricity the battery can move at any instant, in megawatts (MW).</dd></div>
  <div><dt>Energy capacity</dt><dd>How much it can store in total, in megawatt-hours (MWh).</dd></div>
</dl>
```

### Pull quote, code, facts, utilities

```html
<blockquote class="rr-quote">
  <p>“Storage does not compete with solar. It competes with the evening gas plant.”</p>
  <cite>— Grid operations engineer, quoted in … <a class="rr-cite" href="#src-10">[10]</a></cite>
</blockquote>

<pre class="rr-code"><code>curl -s https://api.example.org/v1/status | jq .status</code></pre>

<dl class="rr-facts">
  <div><dt>Founded</dt><dd>2014, Berlin</dd></div>
  <div><dt>Scale</dt><dd>12 sites, 340 MW</dd></div>
</dl>

<p class="rr-fineprint">Small print.</p>
<span class="rr-sr-only">Screen-reader-only text</span>
```

Escape `<`/`&` inside `<pre><code>`. Inline code uses `<code>`.

## 5. Writing rules the validator and readers care about

- Exactly one `<h1>` (`#rr-title`); heading levels never skip (h1 → h2 → h3). Sections get ids; TOC covers them.
- Every placeholder token is detected: `[REPLACE…]`, `{{…}}`, `TODO`, `TBD`, `lorem ipsum` anywhere in the file fail validation.
- Every `href="#…"` and every `aria-labelledby` reference must resolve to an existing, unique id.
- Links need accessible text. External links: `target="_blank" rel="noopener noreferrer"`.
- No `onclick`/`onload` attributes, no `javascript:` URLs. Behaviour lives in the fragment script.
- Inline `style="…"` is allowed but flagged once over 12 elements — use classes.
- `<details>` starts with `<summary>`; `<img>` has `alt`, numeric `width`/`height` and a `data:image/` src; `<svg>` is `aria-hidden="true"` or `role="img"` with a name; `<table>` has a caption, a wrapper, scoped headers and a thead when it has header cells.
- Dates use `<time datetime="YYYY-MM-DD">` (or `YYYY`, `YYYY-MM`); `aria-label` on landmarks: `<nav aria-label="Contents">`, `.rr-table-wrap role="region" aria-label="…"`, footnote lists.

## 6. Scripts and the validator

From the skill directory (or prefix with the skill path):

```bash
python scripts/make_chart.py --list
python scripts/make_chart.py --example bar > chart.json      # then edit the JSON
python scripts/make_chart.py --spec chart.json --out chart.svg

python scripts/validate_report.py report.html                  # PASS/FAIL + metrics + warnings
python scripts/validate_report.py report.html --json           # machine-readable
python scripts/validate_report.py report.html --strict         # warnings fail too
python scripts/validate_report.py report.html --min-sources 5 --min-visuals 1 --min-body-sections 2   # quick brief

python scripts/extract_fragment.py report.html                 # writes report.fragment.html
python scripts/extract_fragment.py report.html --out share/fragment.html
```

Validator defaults and what triggers what:

| Threshold flag | Default | Quick brief |
| --- | --- | --- |
| `--min-sources` | 10 | 5 |
| `--min-visuals` (figures) | 3 | 1 |
| `--min-body-sections` | 3 | 2 |
| `--min-takeaways` | 3 | 3 |

Error areas: **S** shell/meta (doctype, lang, charset, viewport, title, description) · **F** fragment markers, scoping, CSS rules · **D** document structure (article, main, headings, sections, takeaways, method, TOC, hero date, placeholders) · **T** links/ids/details · **A** language/direction, print/dark/reduced-motion CSS, dates · **V** figures, charts/SVGs, images, tables · **R** sources, citations, access dates · **C** self-containment, CSP-unsafe handlers · **Z** size budgets. Warnings are advisory; fix cheap ones. Common fixes:

| Message | Fix |
| --- | --- |
| `F07 unscoped selector` | Prefix the selector with `.rr-report ` or delete the rule |
| `F01 expected exactly one 'REPORT FRAGMENT START'…` | Restore the two marker comments from the template |
| `V05 chart <svg> needs <title>/<desc>/viewBox` | Regenerate with `make_chart.py`; never hand-edit a chart |
| `V03 figure(s) missing .rr-fig__source` | Add `<p class="rr-fig__foot"><span class="rr-fig__source">…</span></p>` |
| `V08 <img> figure must state AI-generated` | Add `<span class="rr-ai-note">AI-generated illustration</span>` to the figcaption |
| `D13 unfilled placeholder` | Replace every `[REPLACE: …]` / `TODO` / `{{…}}` |
| `R03 source #N must have id="src-N"` | Number source `<li>`s consecutively from 1 in citation order |
| `A05 … RTL: set dir="rtl"` | Add `dir="rtl"` to `<html>` and `<article>` |
| `Z01/Z02 size` | Downscale images (`scripts/embed_image.py --max-width 1400 --quality 72`) or drop one |

## 7. Fragments, sharing and limits

- The full `.html` is the primary deliverable: double-click to open, attach to email/chat, or print to PDF (the `@media print` rules drop the toolbar/TOC and force light colours). Everything is inline, so it works offline and under strict host CSPs; only citation links need the network when clicked.
- `scripts/extract_fragment.py` writes `<name>.fragment.html`: the scoped `<style>`, `<article class="rr-report">` and `<script>` between the markers. Paste it into any HTML page's `<body>` — one report per page (ids are fixed). Hosts that strip `<style>`/`<script>` on paste (some wikis, CMS embeds, email clients) will lose the design or controls; share the full file in that case, or render it in an `<iframe>` from a hosted file. Don't claim a host will render a fragment unless you tested it.
- Scripts are optional by design: theme toggle, progress bar, scroll-spy and anchors are enhancements. Content, citations and figures work with JS disabled.
- Never upload, publish or email the report unless the user asks. If the report embeds local screenshots or private data, say so before the user shares it.
