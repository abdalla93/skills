# Visual policy — charts, data visuals, diagrams and fallbacks

Static-first: every visual has a static SVG/HTML form, a visible text/data equivalent, and a source line. No charting library, no canvas, no JS-only values.

## 1. Chart blocks

Charts come only from explicit data blocks. Three input forms normalise to one schema:

### JSON form (canonical)

````markdown
```chart
{
  "type": "bar",
  "title": "Requests per second, Q1 2026",
  "subtitle": "Fixture data, Global, 2026-01-15",
  "unit": "req/s",
  "categories": ["Q1", "Q2", "Q3"],
  "series": [{"name": "Alpha", "values": [10, 20, 30]}],
  "source": {"name": "Fixture data", "url": "https://example.com/data", "asOf": "2026-01-15", "geography": "Global"},
  "alt": "Bar chart of requests per second by quarter.",
  "longDescription": "Alpha rises from 10 to 30 req/s.",
  "generatedByAgent": false
}
```
````

### CSV or Markdown-table form

A `chart` fence may instead contain `key: value` metadata lines followed by optional `---`, then a CSV table or a Markdown pipe table whose first column is the category and remaining columns are series. Keys: `type`, `title`, `subtitle`, `unit`, `source`, `source-url` or `source-file`, `asOf` (`YYYY-MM-DD`), `geography`, `alt`, `longDescription`, `transformation`, `stacked`, `horizontal`, `generatedByAgent`.

```
```chart
type: column
title: Quarterly totals, 2026
subtitle: Demo data, Global, 2026-01-15
unit: units
source: Internal fixture
source-url: https://example.com/source
asOf: 2026-01-15
geography: Global
alt: Column chart of quarterly totals.
longDescription: Q1 is 1, Q2 is 2.
Category,Alpha,Beta
Q1,1,4
Q2,2,5
```
```

### Schema

| Field | Required | Notes |
| --- | --- | --- |
| `type` | yes | `bar`, `column`, `line`, `dot`, `pie`, `donut`, `scatter` |
| `title` | yes | takeaway title (`<figcaption>` title, `<title>`) |
| `subtitle` | yes | data/geography/period |
| `unit` | yes | unit label (may be empty string only if explicitly allowed; prefer a word/unit) |
| `categories` + `series` | series types | `series`: `[{name, values}]`; `values` length = categories; `null` = explicit gap |
| `items` | item types | `[{label, value, low?, high?}]` for `dot`, `pie`, `donut` |
| `source` | yes | `{name, url? | file?, asOf: YYYY-MM-DD, geography, transformation?}` — needs a `url` or `file` |
| `alt` | yes | short alternative text for the SVG |
| `longDescription` | yes | long description (`<desc>`) |
| `stacked`/`horizontal` | no | booleans, `bar`/`column` only |
| `generatedByAgent` | no | boolean; forces the visible "Agent-generated visual" label |

Invalid specs fail the build with exit 1 (missing required field, bad date, series/category length mismatch, bad numeric cells, unknown type, pie/donut with more than 5 parts).

## 2. Chart policy (enforced by review + tests; the build enforces what it can)

- Bars/columns always start at zero. Never break a bar baseline. No dual axes.
- Lines for ordered/time data; explicit gaps are not connected. Scatter for correlation. Dot/range for intervals.
- Pies/donuts only for a meaningful part-to-whole with ≤5 categories and direct labels.
- No 3D, shadows, gradients or chartjunk. Neutral aspect ratios. Sort ranked categories.
- Two-tier title: `title` = the takeaway; `subtitle` = data/geography/period.
- Direct labels and units; visible source line; every figure has `<figcaption>`, short `alt`, `longDescription` and a visible data table with `<caption>`/`<thead>`/scoped headers, inside a labelled keyboard-scrollable wrapper.
- Colour is never the sole encoding; text contrast ≥4.5:1, meaningful graphics ≥3:1.
- Prefer a table when a handful of lookup values is clearer than a chart.

Generated markup: `<figure class="…-figure …-chart" data-mdoc-chart-data="<escaped JSON snapshot>">` containing an accessible `<svg role="img" aria-labelledby="title-id desc-id">`, `<figcaption>` (title, subtitle, source, optional transform, optional agent label), and the visible data table. `data-mdoc-chart-data` holds `{spec, generator, version}` (non-executing). The validator checks the chart figure's internal consistency (an accessible SVG with title/desc is present, the visible data table contains every snapshot value, the agent label is present when `generatedByAgent`), and with `--source` it rebuilds deterministically and requires byte-identical output (so the delivered chart and table values equal the source data block).

## 3. Agent-generated visuals

- Off during plain conversion. Enabled only when the user asks for charts/diagrams/visual enhancement or explicitly accepts an offer.
- Every plotted value is derived by deterministic code from an explicit data block, table, JSON or CSV in the source — never typed independently by the model.
- Each figure carries a data snapshot/table, source name/URL/local file, as-of date, units, geography, any transformation, and a visible "Agent-generated visual" label (`"generatedByAgent": true`).
- With no verifiable data: emit no chart (or a visible data-gap note); never invent numbers, sources, comparisons or citations.

## 4. Mermaid and optional diagram renderers

Fences: `mermaid`, `plantuml`, `dot`/`graphviz`, `d2`, plus inline raw SVG/HTML/CSS (escaped unless a sanitizer is installed).

- **Mermaid**: render only when a local `mermaid` package **≥13** and **Node ≥20** are already present; use the built-in `mermaid render --format svg` CLI at build time with `securityLevel: 'stricter'`, HTML-label/interaction plugins off, and time/output caps. Never use `mmdc`, Puppeteer or Chromium by default. Never run `npx`, install packages or download browsers. (16 historical OSV advisories for npm `mermaid` predate v13; `limits` is not a security boundary.)
- **Graphviz**: `dot` native CLI only if already on PATH; SVG output sanitised; version recorded.
- **PlantUML**: only when `java` and a local PlantUML jar/wrapper are already present; always run with `PLANTUML_SECURITY_PROFILE=SANDBOX` (the default LEGACY profile allows local-file/URL access).
- **D2**: single native CLI only if already installed; SVG output sanitised; version recorded.
- Probe is read-only (`shutil.which`, `--version`) with short timeouts. Record tool versions in the build JSON summary.
- Inline diagrams/diagrams in Markdown raw HTML go through the allowlist sanitizer; they need `<title>`/`<desc>` or `role="img"` plus visible caption/description and a `<figure>`; otherwise they are escaped and shown as source.
- **Failure/absence/timeout**: emit a visible fallback — a `role="note"` container with `data-mdoc-renderer="<kind>" data-mdoc-status="fallback"`, a visible "Diagram renderer unavailable; showing source and summary." note, a short text/edge summary, and the source code block (`<pre dir="ltr"><code class="language-<kind>" dir="ltr">`). Never emit empty/broken SVG, never drop the block, never claim it rendered. The build JSON `renderers` array records `{type, status, reason?, version?}`.

- **Diagram SVG sanitisation** (all adapters): strip `<script>`, `<style>` and `<foreignObject>`, strip quoted/unquoted `on*` handlers and non-local `href`/`src` values, namespace every ID under `mdoc-<hash>-svg-`, remap `url(#…)`/`href`/`aria-*` ID references, and mark `<text>` with `direction="ltr"`. Keep the Mermaid source in a collapsed `<details>`.

Rendered output is wrapped in `<figure>` with a `<figcaption>` and a collapsed source `<details>`; sanitised SVG IDs are namespaced. Chart data-table column headers (`Category`, `Label`, `Value`, `Low`, `High`) and other unsourced UI labels are rendered through the unverified-English fallback in Arabic builds (`<span lang="en" data-mdoc-unverified-ui="true">` plus a human-review comment).

## 5. Validation hooks

`validate.py` checks SVG accessibility, figure captions, table structure/wrappers, chart snapshot/table consistency (including SVG value labels and agent labels), math fallback notes, diagram fallback markup, print CSS presence, token contrast and placeholders. `--source` adds the deterministic rebuild check. Invalid CSV/chart cells fail the build with exit 1.
