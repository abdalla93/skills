---
name: research-report
description: Research a topic from primary sources and deliver a shareable, self-contained HTML report — a plain-language explainer with inline SVG/CSS charts and diagrams, optional AI illustrations, citations, dark mode, and print/PDF support, plus a copy-paste fragment. Use when the user asks for a report, deep dive, explainer, briefing, landscape review, comparison, or "tell me everything about X" as a document they can share with others. Not for quick factual answers, Markdown-only research notes (use research), slide decks (use slides), Word or PDF files, status updates (use manager-update or tech-lead-update), or editing existing web pages.
---

# Research Report

Turn a topic into one self-contained `.html` file that a non-expert can read in 5–15 minutes and pass on: answer first, plain language, a visual in every major section, and a citation behind every claim. A copy-paste fragment (scoped style + article + script) is extracted alongside it. Write the report in the language of the request.

Defaults unless the request says otherwise: **deep research, fixed house style with layouts chosen by topic type, inline SVG/CSS visuals plus optional AI illustrations, progressive enhancement (fully readable with JavaScript off), 10+ cited sources.**

## Non-negotiables

- **One offline file.** No CDN, remote fonts, remote images, `@import`, `fetch`, or extra `<script>`/`<style>` blocks. Everything inline; images as `data:image/…`; system fonts only.
- **Answer first, plainly.** Title and deck state what the reader will learn; "The short version" gives 3–6 takeaway facts; jargon is defined at first use; headings carry the point, not just the topic.
- **Evidence close to claims.** Every number, quote, and non-obvious fact carries an inline citation `<a class="rr-cite" href="#src-N">[N]</a>` that resolves to `#rr-sources` with title, publisher, date, URL and "Accessed" date. The hero carries an "As of" date. Never cite a page you did not open.
- **Visuals carry the argument.** A standard report has at least 3 `<figure>` visuals. Charts come from `scripts/make_chart.py` (never hand-drawn coordinates); diagrams use the house SVG/CSS primitives; tables for multi-criteria comparisons. Every figure has a takeaway title, a subtitle, and a `.rr-fig__source` line.
- **Honest by construction.** Label contested or thin evidence with the house badges. AI images are illustrations only, captioned "AI-generated illustration" — never evidence, never charts.
- **Validated before delivery.** `python scripts/validate_report.py <file>` must pass with 0 errors. Fix warnings you can.

## Files

| File | Read or run it when |
| --- | --- |
| `references/research-method.md` | Before researching: framing, sources, verification, ledger, stopping rules |
| `references/report-types.md` | After classifying the topic: section skeleton and visual kit per type |
| `references/visual-cookbook.md` | When choosing or building visuals: chart chooser, generator spec, SVG diagram patterns |
| `references/html-contract.md` | Before writing the HTML: template anatomy, every component, localisation, RTL, sharing |
| `references/image-generation.md` | Only if generating AI illustrations (optional) |
| `assets/report-template.html` | Starting point for every report; canonical house CSS, JS and fragment markers |
| `scripts/make_chart.py` | Turning a JSON spec into an accessible inline SVG chart (bar, line, dot, donut) |
| `scripts/embed_image.py` | Resizing an image and producing an inline `<img>` snippet (needs Pillow) |
| `scripts/validate_report.py` | QA gate; exits 1 on errors, prints metrics and warnings |
| `scripts/extract_fragment.py` | Writing the copy-paste `.fragment.html` after validation passes |
| `examples/agent-skills-explainer.html` | A complete real report built with this skill (and its `.fragment.html`); open it to see the house style, depth and component usage |

Scripts are stdlib-only Python 3.9+ except `embed_image.py`, which needs Pillow. Run them from the skill directory or use their path relative to it.

## Workflow

### 1. Intake and plan

- Extract: topic and governing question, reader, language, output path (default `H:\SkillsOutput\research-report\<topic-slug>.html`, with its `.fragment.html` written next to it; if `H:` is unavailable use `<cwd>/<topic-slug>.html`; scratch chart JSON/SVG specs and other intermediates can stay in the working directory), explicit depth. Ask only if reader, scope or angle would change the report; otherwise decide and state assumptions in the report. Never interrogate for more than 2–3 questions.
- Classify the report type with `references/report-types.md`: explainer, comparison/decision, how-to, landscape/trends, timeline/history, decision brief, or profile (hybrids are fine — pick a primary).
- Write a one-line brief for yourself: question, reader, type, as-of date (today's date from the environment), and 4–7 sub-questions. Use the as-of date consistently in the hero, method box, source access dates and footer.

### 2. Research deeply

Follow `references/research-method.md`. In short:

- Fan out if subagents are available (2–4 parallel researchers split by sub-question); otherwise run the passes sequentially. Give each researcher the sub-question, the required output fields (claim, figure with unit and date, locator, URL, publisher, publication date, confidence) and the source rules.
- Primary sources first; open and read the page, never cite a snippet. Keep an evidence ledger as you go: claim → type (fact / synthesis / inference / viewpoint / unknown) → sources → confidence → caveat.
- Standard depth target: **12–25+ sources opened, 10+ cited, every load-bearing number cross-checked** against its original source, contradictions and gaps recorded. Stop when two or more new sources stop changing your conclusions.
- Quick brief (only when asked): 5–10 sources, 2+ body sections, 1+ visual. Exhaustive dossier (only when asked): 30+ sources, independent passes, counterarguments.
- Verify before you write. Your own prior knowledge is a lead, not a source.

### 3. Outline and visual plan

- Build the skeleton from `references/report-types.md`. Standard order: hero → "The short version" → body sections → "How this was researched" → "Sources" → footer. The table of contents lists every section in the same order.
- One idea per body section. Give each body section a takeaway heading, an opening paragraph that states its point, and at least one citation. Choose one dominant visual per section from the visual kit (chart, diagram, table, stat cards) so the argument can be read from the visuals alone.
- List each figure now: figure number, takeaway title, subtitle, data or synthesis, source line. Every number in a chart must already be in your ledger.

### 4. Build the visuals

- **Charts:** write a JSON spec, generate with the script, embed the `<svg>` in a figure.
  ```bash
  python scripts/make_chart.py --example bar > chart.json   # starter spec (bar | line | dot | donut)
  python scripts/make_chart.py --spec chart.json --out chart.svg
  ```
  Spec fields and chart-choice rules are in `references/visual-cookbook.md`. If the data changes, regenerate — never edit SVG geometry by hand.
- **Diagrams:** hand-author inline SVG using the `.rr-diagram` classes (flow, loop, layers, 2×2) or use the HTML/CSS components (`.rr-flow`, `.rr-steps`, `.rr-timeline`, `.rr-layers`, `.rr-matrix`) — markup in `references/html-contract.md`, patterns in `references/visual-cookbook.md`.
- **AI illustrations (optional):** follow `references/image-generation.md`. Use at most 1–2, embed as `data:image/…` via `scripts/embed_image.py`, give real `width`/`height` and descriptive `alt`, and put `<span class="rr-ai-note">AI-generated illustration</span>` in the caption. No image tool → skip images and use SVG/CSS instead; never block delivery on them.

### 5. Write the HTML

1. Copy `assets/report-template.html` to the output path. Keep the shell style, the fragment markers, and the ids `rr-fragment-style`, `rr-report`, `rr-fragment-script`, `rr-title`, `rr-main`, `rr-takeaways`, `rr-method`, `rr-sources`.
2. Replace every `[REPLACE: …]` placeholder. Set `lang` and `dir` on **both** `<html>` and `<article class="rr-report">`, and localise the UI strings listed in `references/html-contract.md`.
3. Fill the hero, takeaways, TOC, body sections, method box, sources and footer. Copy component markup from `references/html-contract.md` and keep class names verbatim. Number body sections `01…NN` in `.rr-secnum` and keep the TOC in step.
4. Cite in order of first use: `<a class="rr-cite" href="#src-3">[3]</a>`, with `<li id="src-3">` in the sources list (sequential ids `src-1…N`, every source cited at least once).
5. Add CSS only inside `<style id="rr-fragment-style">`, every selector scoped under `.rr-report`; add JS only inside `<script id="rr-fragment-script">`. Do not use inline event handlers (`onclick=…`), inline `style="…"` beyond a handful of exceptions, or `javascript:` URLs.
6. Write for a smart non-expert: short paragraphs, concrete examples and analogies, numbers with units and dates, definitions for every acronym. No hype, no emoji, no filler.

### 6. QA gate

1. Run the validator and fix every error (warnings are advisory — clear the cheap ones):
   ```bash
   python scripts/validate_report.py report-slug.html
   ```
   It checks self-containment, fragment scoping, structure, TOC and citation integrity, figure/table/SVG accessibility, RTL, placeholders, print/dark/reduced-motion rules and size, and prints metrics (sections, figures, sources, citations, words, KB).
2. If a browser is available, open the file or take screenshots at ≥1280 px and ~390 px, in light and dark if practical, and check: no page-level horizontal scroll, charts legible, no console errors, nothing clipped, theme toggle works, and the page reads completely with JavaScript disabled. Report what you could not check rather than claiming it.
3. Content self-review: answer-first, every body section cited, figure titles are takeaways, every number traceable to a source you opened, contested points labelled, limits and "what would change the conclusion" stated. Re-read as the intended reader and cut anything that does not help them.
4. Extract the fragment:
   ```bash
   python scripts/extract_fragment.py report-slug.html   # writes report-slug.fragment.html
   ```

### 7. Deliver

Reply with: the absolute path of the `.html` (and the `.fragment.html`), a one-sentence statement of what it answers, the type / language / as-of date, the validator's key counts (sections, figures, sources, size), anything contested or unverified, and how to share it (open or attach the file, print to PDF via the browser, or paste the fragment into an HTML page). Give a 3–5 sentence short answer in chat; do not paste the HTML. Never upload or publish unless asked.

## Gotchas

- `.rr-report` is the container for all house styles and container queries. Keep it on the `<article>`; never rename it, and never move CSS or JS outside the fragment markers.
- The fragment CSS is machine-checked: every selector must include `.rr-report`; only `@media`, `@supports`, `@container` and `rr-`-prefixed `@keyframes` at-rules are allowed; `@page` stays in the shell style only.
- The report must read with JavaScript off. `rr-js`-only controls (theme toggle, progress bar, back-to-top) hide themselves without JS; `<details>` handles accordions natively; TOC links and citations are plain anchors.
- Takeaways are a grid: each `<li>` must contain exactly one wrapper `<span class="rr-takeaways__text">…</span>` around its content, or the text collapses into single-word columns.
- `<details>` must have `<summary>` as its first element; accordion bodies go in `<div class="rr-accordion__body">`.
- Every `<svg>` is either decorative (`aria-hidden="true"`) or `role="img"` with `aria-labelledby` pointing at `<title>`/`<desc>` (charts from the generator already do this). Hand-written diagram ids must be unique on the page — prefix them (`diag-…`).
- Every `<figure>` needs a non-empty `.rr-fig__source` line — for conceptual diagrams write "Synthesis based on [2], [5]".
- `<img>` must be a `data:image/…` URI with numeric `width`/`height`, non-empty `alt`, and "AI-generated" in its figure's caption.
- Tables: `<caption>`, `<thead>`, `scope="col"`/`"row"` on headers, wrapped in `<div class="rr-table-wrap" role="region" aria-label="…" tabindex="0">`; numeric cells get class `rr-num`.
- Validator thresholds are `--min-sources 10`, `--min-visuals 3`, `--min-body-sections 3`, `--min-takeaways 3`. For a requested quick brief, pass lower thresholds explicitly (`--min-sources 5 --min-body-sections 2 --min-visuals 1`) rather than gutting the report.
- External links get `target="_blank" rel="noopener noreferrer"`. Use `<time datetime="YYYY-MM-DD">` for every displayed date.
- One report per host page: ids like `rr-report`, `rr-top` and `src-1` are fixed. Some hosts strip `<style>`/`<script>` on paste; share the full `.html` when in doubt and say so.
- Match the request language everywhere, including UI strings and `<html lang>`. For Arabic, Hebrew, Persian or Urdu set `dir="rtl"` on both `<html>` and `<article>`; the house CSS flips layout and arrows automatically.

## Reuse map

- `references/research-method.md` → framing, source hierarchy, verification, ledger, confidence labels, stopping rules, ledger template.
- `references/report-types.md` → classification table, seven section skeletons, visual kits, length and heading guidance.
- `references/visual-cookbook.md` → chart chooser, generator spec reference, diagram patterns, colour rules, tables, visual QA list.
- `references/html-contract.md` → validator rules, template anatomy, component markup, localisation strings, scripts, RTL, sharing, troubleshooting.
- `references/image-generation.md` → when/when not, prompt recipe, embed workflow, alt text, honesty rules.
