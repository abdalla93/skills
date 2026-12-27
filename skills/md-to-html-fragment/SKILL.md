---
name: md-to-html-fragment
description: Convert one Markdown (.md) file into a self-contained standalone HTML page and an embeddable, hash-scoped HTML fragment with theme presets, offline static SVG charts/diagrams, RTL support, and optional English↔Arabic translation audited by fresh subagents. Use when the user asks to convert, render, style, or export Markdown as HTML or as an HTML fragment, or wants a bilingual English/Arabic HTML page or an embeddable HTML snippet from Markdown. Not for researching or writing content (use research or research-report), slide decks (use slides), Markdown-only notes, multi-page static sites, or PDF/Word output.
---

# Markdown → HTML + Fragment

Turn one Markdown file into two offline artifacts — a standalone page and an embeddable scoped fragment — and, when requested, separate English/Arabic HTML pairs whose translation is checked by fresh independent subagents. This skill converts and renders faithfully: it does not research, rewrite, summarise or fact-check content, and it never installs tools.

## Non-negotiables

- One `.md` input per run; never edit the source; never overwrite an existing output (the builder suffixes `-2`, `-3`, …).
- Offline by default: zero network requests on load. Inline CSS, JS and SVG; `data:` URIs only for essential embedded fonts/images; system fonts by default. External `<a href>` links are click-only. CDN or remote assets are allowed only when the user explicitly opts in for a named host; record the departure from offline mode.
- Fragment: no doctype/html/head/body/title/meta/base/link; one root `<article class="mdoc" data-md-fragment="md-<hash>" data-preset="…" lang="…" dir="…">`; `<style>` as first child holding one top-level `@scope (.mdoc[data-md-fragment="md-<hash>"]) { … }` whose scope start is the fragment root and where every selector begins with `:scope` (`:scope { … }` defines the tokens and styles the root; `:scope .md-<hash>-x { … }` styles descendants — a plain `.mdoc[...]` selector inside `@scope` does not match the root and silently leaves the page unstyled); every class/custom property/keyframe/`@property`/`@layer`/font name/ID hash-prefixed; optional root-scoped classic IIFE last; fully readable with JavaScript off.
- Never promise host survival: hosts may strip `<style>`/`<script>`, inject via `innerHTML`, or enforce CSP. State this when delivering a fragment. A static fragment is one instance per host document. `@scope` is newly Baseline (2026): pre-2026 browsers drop fragment styles while content stays readable.
- Raw HTML from Markdown is untrusted: escaped and shown as code unless a locally installed maintained sanitizer (DOMPurify) is available; never regex-sanitise.
- Translate only on request and only English↔Arabic. Translated output requires a green parity gate and a fresh independent subagent audit; if subagents are unavailable/fail, coverage is incomplete, parity fails or the source changes after audit, withhold translated files and deliver the original-language pair.
- Never run `npx`, npm/pip installs, browser downloads or network fetches for tools. Use only what is already installed; fall back visibly and record what was not run.

## Files

| File | Read or run it when |
| --- | --- |
| `references/html-contract.md` | Before building/changing HTML or CSS: artifacts, fragment root, `@scope` rules, IDs/slugs, Markdown coverage, sanitisation, CLI reference, validator checks |
| `references/styling-rtl.md` | Choosing a preset or custom CSS, component markup, RTL/Arabic typography, UI strings |
| `references/visual-policy.md` | Chart blocks, visual rules, agent-generated visuals, Mermaid/Graphviz/PlantUML/D2 rendering and fallbacks |
| `references/translation-audit.md` | Translation intake, MSA style sheet, parity categories, MQM-Core rubric, finding/manifest schemas, hard block |
| `scripts/build.py` | Build standalone + fragment: `python scripts/build.py INPUT.md [flags]` |
| `scripts/validate.py` | Deterministic static QA + optional `--source` rebuild: `python scripts/validate.py FILE [flags]` |
| `scripts/translation_parity.py` | Deterministic source↔target parity check for translated runs |
| `assets/presets.json` | Token sets for `technical` (default), `editorial`, `minimal` |
| `assets/base.template.html` | Standalone shell template used by the builder |
| `assets/glossary.starter.json` | Sourced/unverified Arabic UI labels + starter glossary |
| `assets/audit-manifest.template.json` | Audit manifest shape (label "LLM-audited") |
| `evals/README.md` | Test/eval instructions and current status |

## Steps

1. **Intake.** Read the source and detect its language. If the source is English or Arabic and the request does not already answer translation, ask one clear question: English source → "Translate to Arabic?"; Arabic source → "Translate to English?". Other source languages: say translation is out of scope. Choose the preset from the request (default `technical`); default output next to the source (or the user's path). Fix output names: untranslated → `<slug>.html` + `<slug>.fragment.html`; translated → `<slug>.en.html/.en.fragment.html` + `<slug>.ar.html/.ar.fragment.html` + `<slug>.<lang>.audit.json`. Done when the translation decision, preset, `--custom-css` (if any) and output paths are fixed.

2. **Inventory the Markdown.** Read the source: front matter (`title`, `language`, `description`; other keys ignored with a warning), headings, tables, task lists, footnotes, fenced blocks (`chart`, `mermaid`, `plantuml`, `dot`/`graphviz`, `d2`, `math`, code), math, images and raw HTML. Note unsupported/unsafe content and missing assets. Done when every block has a disposition.

3. **Build the document.** Run `build.py` (add `--custom-css FILE` if requested, and `--digits arabic-indic` only when the project explicitly chooses Arabic-Indic digits). It parses CommonMark + GFM plus the extensions in `html-contract.md` (including `{#anchor}` explicit heading anchors), escapes raw HTML, builds one ID registry (hash-prefixed slugs, dedupe, `section-N` fallback, Unicode/Arabic anchors), renders semantic HTML with TOC/footnotes/tables/figures, generates inline SVG charts and data tables from explicit `chart` blocks, renders Mermaid/Graphviz/PlantUML/D2 only when the eligible local tool is already installed and otherwise emits visible fallbacks, applies a preset, and emits one standalone page plus one fragment from the same body. If a chart spec is invalid the build exits 1 with a message (fix the source data block; never invent values). Done when both files exist and the build summary (`--json`) lists paths, hash, warnings, renderer outcomes and counts.

4. **Charts, diagrams, progressive JS.** Apply `references/visual-policy.md`: explicit data only; zero baseline, no dual axes, direct labels, source line, alt + long description + visible data table; pies ≤5 parts; agent-generated visuals off unless requested, then data-bound and visibly labelled "Agent-generated visual". Diagram fences keep a visible fallback (note + short summary + source block) when the tool is absent/fails/times out; never claim a renderer rendered if it did not. Optional JS is a single classic IIFE at the end of the root; controls are hidden until JS reveals them; all content works with JS off. Done when every visual has a static form and text/data equivalent and the fragment is complete without JS.

5. **Validate.** Run `python scripts/validate.py <standalone.html> --source <input.md> [--custom-css FILE] --json` (auto-pairs the sibling `.fragment.html`; or pass a `.fragment.html` directly) for every language. Fix every error; warnings are advisory. If `--source` is used, the validator checks the hash and rebuilds deterministically (which also verifies chart values match the source block). The report lists metrics and browser checks as not run (no local browser hook is installed here). Done when the validator exits 0 with 0 errors.

6. **Translate when requested.** Skip to step 9 on "no". Build separate per-language Markdown inputs (never a toggle page): translate all human-readable content, preserve code/commands/identifiers/URLs/equations/citations/proper names/quotes, keep chart data arrays/order/values intact, apply the MSA style sheet and the sourced-only Arabic UI labels flags in `references/translation-audit.md` and `styling-rtl.md` §4. Build the source-language pair and the target-language pair; for the target pass `--lang ar --dir rtl --source-file ORIGINAL.md --out-name <slug>.ar`. Done when both language pairs exist, each has its own `lang`/`dir`/content, and translated metadata records the source hash.

7. **Run the parity gate.** `python scripts/translation_parity.py ORIGINAL.md <slug>.<lang>.html --fragment <slug>.<lang>.fragment.html --glossary <file> --json` (add `--allow-untranslated FILE` if a product name must stay untranslated). Any mismatch blocks the audit: fix and re-run. Save the report. Done when exit 0 (`ok: true`).

8. **Run the fresh-subagent audit.** Only if parity is green. If the host has no subagent capability, withhold translated files and deliver the original-language pair, explaining why. Otherwise give fresh independent subagents (no translator context) the source Markdown, source and target standalone + fragment files, glossary, style sheet, rubric and parity report. Reviewer A audits the whole document across all seven MQM-Core dimensions and returns findings only with bounded source/target quotes, dimension, subtype, severity, blocking, explanation, suggested fix, confidence, coverage count and verdict. Reviewer B is a second fresh independent subagent (different model/backbone when available, otherwise a separate fresh context) focused on Accuracy, Terminology and Design & markup, blind to A's verdict. Main agent adjudicates every finding (accept + fix, or reject with one-line rationale); all critical/major blocking findings are fixed; critical errors auto-fail. Rerun parity/validation, have a new fresh reviewer re-audit every changed segment and spot-check unchanged areas; cap at 3 rounds. Pass requires parity green, 100% coverage, zero open blocking findings and no unresolved blocking disagreement. Write `<slug>.<lang>.audit.json` from `assets/audit-manifest.template.json` with label "LLM-audited" (never "certified" or human-equivalent); record residual risk when only one model was available. On any failure or source change, withhold translated files. Escalate legal/medical/security/high-stakes content to a human. Done when a pass is recorded or the block is executed.

9. **Deliver.** Reply with: output paths; a one-line summary; validator counts/errors/warnings and key metrics; translation verdict + manifest path if translated; and exactly what was not checked (browser, print, screen-reader, RTL rendering, PDF/UA, optional renderers). When delivering a fragment, state the host/CSP/`@scope` caveats and that it is one instance per host document. Never dump HTML into chat, upload, publish, or claim checks you did not run.

## Rules

- Ask the translation question whenever an English/Arabic source is converted and the request has not already answered it; never translate silently or offer other languages.
- Do not rewrite, summarise, reorder or add claims to source content; agent-generated visuals are off by default and data-bound when enabled.
- Offline is the default and only mode unless the user explicitly opts into CDN-hosted assets for a named host; then record the opt-out and validate the allowed origins. Never install tools or fetch tool downloads.
- The fragment contract is machine-checked: one root, `<style>` first inside one top-level `@scope` whose scope start is the fragment root and whose selectors all begin with `:scope`, hash-prefixed selectors/classes/custom properties/keyframes/IDs, no global selectors, one instance per host document; optional JS is a classic IIFE; hosts may strip style/script or block inline code.
- Untrusted Markdown-derived HTML is escaped unless a locally installed maintained sanitizer is available; never regex-sanitise or trust Markdown rendering.
- Static-first: every visual has a static SVG/HTML form plus a data table or long description and source line; no canvas-only charts, no JS-only content, no hover-only values.
- Translated output: separate per-language files; plain concise MSA style sheet; parity gate first; two fresh independent reviewer passes; full coverage; fix and re-audit every blocking finding; label "LLM-audited"; withhold if subagents are unavailable or any gate fails. Never substitute self-review, back-translation or one LLM score.
- Arabic UI strings: only sourced labels (Copy, Dark mode, Light mode, Next, Skip to main content, Skip, Back, Close, Cancel), a user glossary, or a visible flagged English fallback; 10 of 14 checked labels are unsourced; keep the style guide's MIT attribution if its wording is bundled.
- Never claim checks you did not run (browser, print, screen reader, RTL rendering, PDF/UA) or that a fragment works in every host.

## Examples

**Example 1 — plain conversion.** User: "Turn `docs/guide.md` into HTML I can paste into our docs site." Intake asks "Translate to Arabic?" → no; preset default `technical`. Run `build.py docs/guide.md`; it writes `docs/guide.html` and `docs/guide.fragment.html` (or `-2` variants if they exist); two `chart` blocks become inline SVG + data tables; a `mermaid` block has no local Mermaid ≥13, so it stays as source in a visible fallback with a short summary. Run `validate.py docs/guide.html --source docs/guide.md --json` → 0 errors. Delivery lists both paths, counts, fallbacks, and that no browser/print check was run; it notes some hosts strip `<style>`/`<script>`.

**Example 2 — with Arabic translation.** User: "Convert `report.md` and translate it to Arabic." Intake needs no question. Build `report.en.html/.fragment.html` and `report.ar.html/.fragment.html` (with `--source-file report.md --out-name report.ar`). Parity gate green (code, URLs, numbers, headings, table/footnote counts, TOC, lang/dir, source hash). Reviewer A and Reviewer B (fresh subagents) return one major terminology finding and one critical dropped negation; the main agent fixes both, reruns parity, and a new fresh reviewer re-audits changed segments. PASS → `report.ar.audit.json` with label "LLM-audited". If no subagents were available, only the English pair is delivered and the Arabic files are withheld with the reason.

## Common mistakes

- Running `npx`, installing packages, downloading Chromium/Puppeteer, or inlining Mermaid/Chart.js from a CDN; using Chart.js/canvas instead of static SVG + data table.
- Forgetting CSS prefix scoping; putting style rules outside the top-level `@scope`; anchoring the root rule with `.mdoc[...]` inside `@scope` instead of `:scope` (the tokens never apply and the page renders unstyled); using `:root`/`body`/bare `*` in the fragment; fixed/unprefixed IDs; duplicate heading/footnote IDs; claiming a fragment works in every host.
- Trusting raw HTML from Markdown, regex-sanitising, allowing `on*` handlers/`javascript:` URLs, or passing unsanitised Mermaid/SVG output through.
- Adding charts from prose without a data block/source; inventing values; dual axes; non-zero bar baselines; missing alt/long description/data table/source line; missing "Agent-generated visual" label when the model generated the visual.
- Translating code/identifiers/URLs/quotes; globally converting digits; applying `letter-spacing`/justification to Arabic; forgetting `lang`/`dir` on `<html>` and the fragment root; leaving `<pre>`/`<code>` without `dir="ltr"`; leaving English headings untranslated; skipping the parity gate or the independent re-audit; calling a pass "certified" or human-equivalent.
- Claiming accessibility/print/offline-host checks that were not run; relying on remote validators; delivering with placeholders; editing the source `.md`; overwriting existing outputs.

## Tool needs

- Required: Python 3 (stdlib only; 3.9+). No network access or extra packages needed for the core build, validation and parity gate. If Python is unavailable, say the deterministic build/validation cannot run — do not fake it.
- Optional, only if already installed locally: `mermaid` ≥13 with Node ≥20 (built-in `mermaid render --format svg` CLI), Graphviz `dot`, PlantUML (Java + jar; always `PLANTUML_SECURITY_PROFILE=SANDBOX`), D2, a maintained sanitizer such as DOMPurify + jsdom via local Node, and a local headless browser for optional QA. Never download or install them; fall back visibly and report what was not checked.
