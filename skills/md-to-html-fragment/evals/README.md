# Evals — `md-to-html-fragment`

Three layers: **automated CLI tests** (run now), **trigger evals** (manual routing set), and **output evals / smoke tests** (manual fresh-session runs).

## 1. Automated CLI tests (stdlib unittest, offline)

```sh
python -m unittest discover -s skills/md-to-html-fragment/evals -p "test_*.py" -v
```

- `test_build.py` — black-box `build.py` CLI: standalone/fragment contract, `@scope (<root>)` + `:scope` conformance, style-first/script-last, deterministic rebuild, Markdown features (GFM tables/tasks/strikethrough/autolinks, footnotes, front matter, TOC, slug collisions, Unicode/Arabic anchors, explicit `{#anchor}`, RTL title isolate, `--digits arabic-indic`), currency `$` amounts stay literal while `$x^2$`/`$2^n$` still fall back as math, raw-HTML escaping (including the committed `xss-corpus.md` fixture), math fallback + note, chart JSON/CSV/Markdown-table forms + policy errors (invalid numeric cells rejected), diagram fallbacks when optional tools are absent (PATH emptied), custom CSS scoping/rejection + print order, no-overwrite suffixes, translated metadata (`--source-file`, `--lang ar --dir rtl`), local image embedding / remote placeholder, Arabic chart header flags, presets rendering + token contrast ratios, exit codes, a **real-browser regression check** (local Chromium/Chrome/Edge via `--dump-dom`, skipped when none is installed) asserting the root rule actually applies (CSS tokens, palette, h1 size, themed code block, theme toggle, and injected copy buttons with no script errors), a **bidi-grouping regression** (amounts like `50,000`/`(0.368%)`, multi-word Latin names, ranges and Latin-only quotes each stay in one `<bdi dir="ltr">`, skip link uses a direction-independent clip), and an **RTL browser overflow check** (no horizontal scroll at 1280 px).
- `test_validator.py` — black-box `validate.py` CLI with seeded faults: clean JSON report schema/metrics/`files` objects, warnings allowed (heading skips), fragment skeleton/document-tag/style-first/root-attribute faults, CSS scoping/at-rule/@scope/remote-url/custom-property/class-prefix faults (including bare `@scope {` and non-`:scope` root selectors), print-CSS and token-contrast faults, script/security faults (fetch, inline handlers, javascript:/data:/ftp: URLs, remote src, banned tags, hidden content, placeholders), ID/ARIA/table/figure/SVG accessibility faults, chart snapshot/table AND SVG value-label mismatch, math note missing, RTL faults (`dir="ltr"` missing, letter-spacing, `:lang(ar)`, dir), standalone head/shell faults, sibling fragment mismatch, `--custom-css` validation without `--source`, `--source` drift and wrong-source hash detection, optional `--browser` structured result.
- `test_translation_parity.py` — black-box `translation_parity.py` CLI: green parity + JSON schema + deterministic output (including a chart pair, inline-code URL, local image and fenced `#` comment), ordered-list markers, prose `<`/`>` angle brackets across lines, autolinks, reference definitions and adjacent table cells, per-category seeded mismatches (numbers, code blocks, inline code, URLs, footnotes, alt/captions, TOC links, lang/dir, LTR islands, source hash missing/stale, untranslated heading + allowlist, glossary, fragment mismatch), exit codes.

The suites are deterministic and make no network calls. They exercise only the public CLI of the three scripts (the agreed single test seam) — no imports of private helpers.

## 2. Trigger evals

`trigger-evals.json` is a 20-query routing set for the skill description: 10 positives that should load this skill and 10 negatives that must not (belonging to `research-report`, `research`, `slides`, `manager-update`, `tech-lead-update`, `youtube-workout-tracker-builder`, `floorplan-to-realistic-renders`, `code-review`, or no skill).

How to run: install this skill plus the neighbouring skills you normally use; start a fresh session per query; never mention a skill name in the query; send the query unmodified; record which skill loaded. Positives pass when this skill loads; negatives pass when the listed expected skill (or no skill) loads and this skill does not. Target ≥9/10 positives and ≥9/10 negatives. Repeat runs if practical (3×).

## 3. Output evals and manual smoke tests

`evals.json` holds six realistic prompts with observable assertions: plain conversion, Arabic translation audit pass, translation hard block, renderer-absent fallback, raw HTML/XSS, and fragment host caveats. Run each in a fresh session with and without the skill; grade every assertion with quoted evidence and with the mechanical validators:

```sh
python scripts/validate.py delivered.html --source source.md --json
python scripts/translation_parity.py source.en.md delivered.ar.html --fragment delivered.ar.fragment.html --json
```

Manual smoke tests:

1. **Plain conversion** (`fixtures/report.en.md`): both files exist, validator 0 errors, fragment is complete with JS disabled, charts render from data blocks, fallback notices visible when renderers absent, delivery lists paths/counts/unchecked items.
2. **Arabic pair** (`fixtures/report.ar.md` built with `--source-file fixtures/report.en.md`): parity green; audit manifest fields complete; label "LLM-audited"; UI strings sourced/flagged; no unsourced Arabic word presented as authoritative; withheld when subagents unavailable.
3. **No-overwrite:** build twice; second run writes `-2` files and leaves the first untouched.
4. **Custom CSS:** declarations-only and element-rule CSS accepted and prefixed; remote `url()`/`@import`/`body` selector rejected with exit 1.
5. **Host caveat:** asking for an embeddable fragment gets the one-instance/CSP/`@scope` caveats, not a promise of universal embeddability.

Committed fixtures: `fixtures/report.en.md` + `fixtures/report.ar.md` (parity pair), `fixtures/chart.en.md` + `fixtures/chart.ar.md` (chart parity pair), `fixtures/xss-corpus.md` (sanitisation/escaping corpus) and `fixtures/custom.css`.

Current status: automated CLI tests pass (44 tests across build, validator and parity, including the local-browser computed-style and RTL-overflow checks when Chrome/Edge is installed). Trigger evals and output evals have **not** been run in this environment; browser, print, screen-reader, RTL rendering, PDF/UA and optional renderer paths were **not** verified — do not claim them until run.
