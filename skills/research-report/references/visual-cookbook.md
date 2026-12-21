# Visual cookbook — choose the form, build it accurately

Read this when planning or building figures. A visual earns its space only if it answers one question faster than the paragraph would. Every figure in the report needs: a takeaway title, a subtitle saying what is plotted, a source line, readable labels on a phone, and a description for screen readers.

## 1. Pick the form from the reader's question

| Reader's question | Form | Build with | Use when / avoid when |
| --- | --- | --- | --- |
| How do these categories compare in size? | Vertical bar (few categories) or horizontal bar (long labels, many categories) | `make_chart.py` `type: bar` | 1–12 categories vertical, up to 16 horizontal; always start at zero |
| How has something changed over time? | Line (many points or several series) or bar (few discrete periods) | `make_chart.py` `line` / `bar` | Lines are standard for time series; bar for 2–8 periods when magnitude matters |
| What share does each part hold? | Stacked bar (few periods/categories) or donut (≤5 shares, only when shares are the story) | `make_chart.py` `bar` + `stacked: true` / `donut` | Never use a 3D pie; never use a donut to compare many close values; label percentages' base |
| How big is the range of estimates? | Dot / range plot | `make_chart.py` `dot` | Ranges (low–high) or point estimates across models, studies, options; axis may start above zero if you say so |
| Which option ranks best? | Sorted horizontal bar | `make_chart.py` `bar` + `horizontal: true` | Sort by value and highlight the leader in the text; do not sort alphabetically |
| How do options compare on criteria? | Table | `.rr-table` (see `html-contract.md`) | 2–4 options × 3–6 criteria; numbers right-aligned with `.rr-num`; mark the best row |
| How does a process or cause work? | Flow, loop, or steps | `.rr-flow`, `.rr-steps`, or hand-authored `.rr-diagram` SVG | 3–6 stages; text in nodes stays short; one diagram = one question |
| What happened, in what order? | Timeline | `.rr-timeline` | 5–10 dated events, one line each; put dates in `<time>` |
| How is something layered or structured? | Layer stack or cards | `.rr-layers`, `.rr-cards` | 3–6 layers, ordered from bottom to top or outer to inner |
| Which trade-offs sit where? | 2×2 matrix | `.rr-matrix` (4 cells, axis labels) | Only when two criteria genuinely separate four options/positions |
| What are the headline numbers? | Stat cards | `.rr-stats` | 2–4 numbers max, each with a label stating the base and a source; never filler KPIs |
| What does it look like? | AI illustration | `<img>` data URI + "AI-generated" caption | Optional cover/concept only; never evidence, never charts, never fake product/people photos |

If two forms fit, choose the one with fewer encodings and more direct labels. Prefer a table over a chart when there are only 3–5 numbers or precise values matter.

## 2. Chart rules that make the generator output look designed

1. **Title = the takeaway, not the axis label.** Put the claim in the figure's `.rr-fig__title` ("Annual additions tripled since 2021"); put units and scope in `.rr-fig__sub`. The SVG's own `title`/`desc` are for screen readers.
2. **Zero-based bars; honest lines.** `make_chart.py` forces zero for bars. Lines may start above zero; say so if the truncation matters. Dot plot axes default to zero for positive data — set `axisMin` only when the narrow range is the point, and state it in the subtitle.
3. **One data source per chart, one ledger entry per number.** Use exactly the values from your evidence ledger; do not round a number in the caption differently from the chart. If two sources are combined, say so in the source line ("Author's calculation from [3] and [7]").
4. **No fabricated data.** If you lack real numbers, do not make a chart: use a diagram, table, or prose. Never pad a chart with invented categories or placeholder values.
5. **Colour is never the only channel.** Legends are always drawn by the generator; label key points directly in prose or with annotations in the caption. Series order is fixed: c1 orange, c2 teal, c3 blue, c4 plum, c5 ochre, c6 slate — colour-blind-aware and ≥ 4.5:1 contrast on the light background, stronger on dark. Do not add custom colours.
6. **Cap the number of series/slices.** Max 6 series (bar/line), 6 slices (donut), 6 groups (dot), 20 bar categories and 60 line points. Beyond that, group small categories into "Other", aggregate the period, or switch to a table. More than 3 series in a bar chart gets crowded — prefer a line chart, small multiples via separate charts, or a table.
7. **Label the units and the denominator.** `valueSuffix: "%"` shows 48%, but the subtitle must say "share of global electricity generation, 2024". If a percentage is a share, name the base.
8. **Keep captions self-sufficient.** A reader who only looks at the figure should get the point, the unit, the period and the source. The paragraph around it adds interpretation, not missing facts.

## 3. Using `scripts/make_chart.py`

```bash
python scripts/make_chart.py --list                       # types + examples
python scripts/make_chart.py --example bar > chart.json   # starter spec for bar | line | dot | donut
# edit chart.json with your ledger data
python scripts/make_chart.py --spec chart.json --out chart.svg
```

Output is one `<svg class="rr-chart …">` element: `role="img"`, `<title>`, `<desc>`, `viewBox`, colours via house CSS variables (so it adapts to dark mode and print), value labels, nice ticks, collision-nudged end labels, wrapped category labels. Errors are user-facing (`error: series[0].values must have 6 entries…`) and exit 2.

Paste the SVG into `<div class="rr-fig__canvas">` inside a `<figure class="rr-fig">` and wrap as shown in `html-contract.md`. **Never edit generated geometry by hand** — change the JSON and regenerate. You may rewrite `<title>`/`<desc>` text after generation only if the auto description misses a key caveat; keep both present.

### Spec reference

Common fields: `type` (required), `title` (required — accessible title, usually the full takeaway + unit), `desc` (optional long description; auto-generated with values if omitted — provide it when nuance matters), `valuePrefix`, `valueSuffix`, `valueDecimals` (integer 0–6; default trims trailing zeros).

**`bar`** — categories × series.
```json
{
  "type": "bar",
  "title": "Global passenger EV sales by region, 2020–2025 (millions)",
  "categories": ["2020", "2021", "2022", "2023", "2024", "2025"],
  "series": [
    {"name": "China", "values": [1.1, 3.3, 5.9, 8.1, 11.0, 12.4]},
    {"name": "Europe", "values": [1.3, 2.3, 2.7, 3.3, 3.3, 3.9]}
  ],
  "stacked": true,
  "horizontal": false,
  "showValues": true,
  "valueSuffix": ""
}
```
`stacked` stacks series per category and labels totals (`showValues` defaults true); `horizontal: true` puts categories on the left (for long names or >8 categories, max 16); grouped bars with multiple series default `showValues: false` because labels collide; up to 6 series, 20 categories vertical. Negative values are supported (bars grow below the zero line).

**`line`** — change over time; `null` breaks a series.
```json
{
  "type": "line",
  "title": "Share of electricity from renewables, 2015–2025 (%)",
  "categories": ["2015", "2017", "2019", "2021", "2023", "2025"],
  "series": [
    {"name": "European Union", "values": [29, 31, 34, 37.5, 44, 48]},
    {"name": "World", "values": [23, 25, 26.5, 28, 30.5, 33]}
  ],
  "valueSuffix": "%",
  "yMin": 0
}
```
Auto y-domain starts at zero when the range is small relative to the maximum (≤40%), otherwise fits the data; set `yMin`/`yMax` explicitly when the baseline matters (values outside explicit bounds are rejected). X labels thin automatically when crowded; series names come from the top legend and coloured end-value labels. Keep ≤4 series for readability; up to 60 points per series (aggregate longer series to months, quarters or years).

**`dot`** — point estimates with optional low–high ranges, horizontal rows.
```json
{
  "type": "dot",
  "title": "Reported accuracy across five independent evaluations (%, range)",
  "items": [
    {"label": "Model A", "value": 82, "low": 78, "high": 86, "group": "Open weights"},
    {"label": "Model B", "value": 74, "low": 69, "high": 79, "group": "Open weights"},
    {"label": "Model C", "value": 88, "low": 85, "high": 91, "group": "Proprietary"}
  ],
  "valueSuffix": "%",
  "axisMin": 0,
  "axisMax": 100
}
```
1–16 rows. `value` alone draws a dot; `low`/`high` add a thick range line (if `value` is omitted it sits at the midpoint). `group` assigns colours (≤6 groups) and adds a legend. Axis defaults to zero for non-negative data; set `axisMin`/`axisMax` for narrow ranges. Labels wrap to two lines; values print to the right of the range (or left near the edge).

**`donut`** — few shares, legend with exact percentages.
```json
{
  "type": "donut",
  "title": "Where the world's electricity came from, 2024",
  "items": [
    {"label": "Coal", "value": 34},
    {"label": "Gas", "value": 22},
    {"label": "Hydro", "value": 14},
    {"label": "Nuclear", "value": 9},
    {"label": "Wind & solar", "value": 14},
    {"label": "Other", "value": 7}
  ],
  "centerValue": "41%",
  "centerLabel": "low-carbon"
}
```
1–6 items, values ≥ 0. Shares are computed and printed in the legend (one decimal only when needed). `centerValue`/`centerLabel` are optional — keep the centre number traceable (e.g. sum of two slices) and explained in the subtitle. Use a donut only when one or two shares are the message; otherwise use a bar.

Output sizes: bar/line/dot `viewBox` 720 wide; donut 420 wide. Charts carry `.rr-chart--wide` (min-width 620 px inside the scroll wrapper) or fit naturally (donut). On a 390 px screen wide charts scroll horizontally inside `.rr-fig__canvas` — that is intended, so labels stay legible.

## 4. Hand-authored diagrams (when no chart fits)

Use the `.rr-diagram` SVG classes (`html-contract.md` has the full markup and class list). Patterns that work:

- **Linear flow / pipeline** — 3–5 rounded nodes left to right with arrows (`rr-link` + marker). Put the step number + short verb in `.rr-label` (e.g. "1 · Collect"), two short lines in `.rr-sublabel`.
- **Loop** — same nodes, with a dashed return path beneath and a small caption ("Tomorrow: the curve starts again").
- **Inputs → process → outputs** — one left column of 2–3 source nodes, a central process node (`rr-node--accent`), right column of 2–3 outputs. Connect with straight or elbow links.
- **Two-sided comparison** — two large nodes (`rr-node--teal` vs `rr-node--accent`) separated by a labelled "vs" divider with 2–3 attribute rows.
- **Stack / pyramid** — avoid 3D; use the `.rr-layers` HTML component instead, which reads better and reflows on mobile.
- **Annotated timeline band** — use `.rr-timeline` HTML; reserve SVG for non-linear maps or cycles.

Diagram rules: 3–5 nodes per diagram (more → split into two figures or a table); text sits inside the node with 12–16 px padding; no text smaller than 12 units in a 720-wide viewBox; labels are plain words, not abbreviations; every node fill/stroke comes from a house class so dark mode works; give the SVG a unique `aria-labelledby` pair and a `<desc>` that reads the diagram as steps; wrap in a `<figure>` with a takeaway title and `Synthesis based on [N]` source line.

HTML/CSS diagrams (no SVG needed) for common structures: `.rr-flow` (linear steps with arrows), `.rr-steps` (vertical numbered procedure), `.rr-timeline` (dated events), `.rr-layers` (stack), `.rr-matrix` (2×2), `.rr-split` (pros/cons), `.rr-cards` (peer options). These reflow on mobile, adapt to RTL automatically, and are faster to author — prefer them.

## 5. Tables

- Use for multi-criteria comparisons and precise numbers. 2–6 columns, ≤12 rows (split or summarise beyond that).
- `<caption>` states the takeaway ("How the main storage options compare"), not "Table 1".
- Right-align numeric columns (`.rr-num`), keep units in the header ("Round-trip efficiency (%)") or in every cell consistently.
- Highlight at most one recommended/best row with `.rr-table__hl`, and say in the prose why it is highlighted.
- Put the source in a sentence under the table with citations, or in the section prose.

## 6. Colour, accessibility and print checks

- House palette is fixed: accent `#a33c12` (burnt orange), teal `#0b5f5a`, ink `#1a1c20`, paper `#f6f3ec`, chart series c1–c6. Never introduce new hex colours inline; if you need a tinted block use the house tokens/classes. Dark and print variants are defined in the template — do not override tokens inside figures.
- Graphics contrast is ≥ 4.5:1 on the light background for every series colour; text pairs pass WCAG AA in both themes (verified for the house tokens).
- Every chart: `role="img"`, `<title>`, `<desc>` (generator does this) plus the visible figure title, subtitle, source line. Hand diagrams: same. Decorative icons: `aria-hidden="true"`.
- Redundant encoding: legends + direct labels; range plots show dots and line; highlighted table rows also carry a badge/label in text where possible.
- Print: figures avoid page breaks (`.rr-fig` break-inside: avoid), the chart's values must remain readable in grayscale — series colours also differ in lightness. The print CSS forces light tokens.
- Structure: every `<figure>` appears inside a section next to the paragraph that interprets it; figure numbers run in order (`Figure 1`, `Figure 2`, …); each figure is referenced in the text ("Figure 2 shows…") where it helps.

## 7. Visual QA checklist (after the validator passes)

- [ ] Every body section has its dominant visual or table, and every figure is referenced or explained nearby.
- [ ] Titles are takeaways; subtitles carry unit + scope + period; source lines name the real source and cite the source id.
- [ ] Numbers on the chart match the ledger exactly; percentages name their base; axes start at zero where they should.
- [ ] At 390 px width, nothing is clipped: wide charts scroll inside their card, donut and tables fit or scroll, labels stay legible.
- [ ] Light and dark both render (toggle the theme or use OS dark mode): no black-on-black text, chart legends coloured, callouts readable.
- [ ] Grayscale/print sanity: the series remain distinguishable; no chart relies on colour alone.
- [ ] No visual is decorative filler (no fake dashboards, no rainbow gradients, no emoji, no icons without purpose).
