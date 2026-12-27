# Translation and audit — English ↔ Arabic

Translate only on request and only English ↔ Arabic. Never translate silently or offer other languages. Never edit the source `.md`.

## 1. Intake and deliverables

- Ask at intake whenever the source is English or Arabic and the request has not already answered: English source → "Translate to Arabic?"; Arabic source → "Translate to English?". Other source languages: say translation is out of scope. Other requests (preset/custom CSS) are optional and need no interrogation.
- Build **separate per-language documents** from separate Markdown inputs. Never make a combined JS toggle page.
  - `<slug>.en.html`, `<slug>.en.fragment.html`
  - `<slug>.ar.html`, `<slug>.ar.fragment.html`
  - `<slug>.<lang>.audit.json` for the audited target language
- An optional small language-switch link pair is allowed where appropriate, each link labelled in its own language with `lang` (`العربية` with `lang="ar"`, `English` with `lang="en"`). Omit `hreflang` unless the user supplies fully qualified reciprocal URLs.
- Each translated build records the original source SHA-256: pass `--source-file ORIGINAL.md` to `build.py`. It writes `<meta name="mdoc-source-hash">`, `data-md-source-hash` on the fragment root, and the full source hash in the audit manifest. When the source changes, the translation is stale: re-audit before calling it current. The parity gate fails on a missing/mismatched hash.

## 2. What to translate, what to preserve

Translate all human-readable content: prose, headings, TOC, callouts, captions, alt text, chart labels/legends/tooltips, diagram node labels, UI strings, footnotes and display fields.

Preserve verbatim: code blocks and inline code, commands, identifiers, file paths, URLs/hrefs, equations, citations, proper names and verbatim quotes.

Chart data arrays, series order, values and structure stay unchanged; only labels/legends/tooltips/titles/alt/captions are translated. SVG `<text>` gets explicit direction where needed.

## 3. Arabic style sheet (plain, concise Modern Standard Arabic)

- Register: plain, concise MSA, not dialect.
- One term per concept; maintain a glossary (`assets/glossary.starter.json` is the starter). Product/feature names are untranslated; code/commands/identifiers/URLs stay verbatim in code form and uninflected; loanwords only if in the glossary.
- Approved acronyms are expanded at first use (Latin acronym in parentheses; English when space-constrained).
- Punctuation: Arabic comma `،` and question mark `؟`. Diacritics only to disambiguate or mark passive verbs.
- Generic instructions/tooltips use gender-neutral verbal nouns/plurals.
- Dates/units/percentages follow the project style sheet. Default policy choice (overridable): Western/Latin digits, `%` immediately after the number (`25%`), a non-breaking space before units (`12 kg`), digits/units isolated as LTR runs; state any override explicitly.
- Digits: Western `0-9` by default with an explicit optional Arabic-Indic (`٠-٩`) flag; never auto-convert phone numbers, version strings or IDs. (Sources conflict on digit family and register; these are documented choices, not universal rules.)
- RTL/typography rules are in `styling-rtl.md` §3 (logical CSS, bidi isolation for inline code/URLs/numbers/Latin runs, `<pre>`/`<code dir="ltr">`, no letter-spacing/justify, line-height ≥1.5, system Arabic-capable stack).
- UI strings: use only the sourced labels in `styling-rtl.md` §4, a user-supplied glossary, or the visible "unverified UI string — needs Arabic human review" flag. Ten of the 14 checked document-UI labels had no opened source; never present unsourced Arabic wording as authoritative. The sourced table rests on one MIT-licensed practitioner guide (AI-assisted); include its attribution if its wording is bundled.

## 4. Deterministic parity gate

Run before any audit:

```
python scripts/translation_parity.py SOURCE.md TARGET.html \
    [--fragment TARGET.fragment.html] \
    [--glossary FILE] [--allow-untranslated FILE] [--json]
```

Exit `0` = parity green, `1` = mismatch/blocked, `2` = unreadable/usage error. The JSON report is deterministic (no timestamps):

```
{
  "schemaVersion": 1,
  "ok": true,
  "source": {"path": "…", "sha256": "…"},
  "targets": [{"path": "…", "lang": "ar", "sha256": "…"}],
  "categories": {"code_blocks": {"source": 1, "target": 1, "equal": true}, …},
  "mismatches": [{"category": "numbers", "source": 5, "target": 4, "detail": "…"}]
}
```

Categories checked: `code_blocks`, `inline_code`, `commands_identifiers`, `urls`, `numbers` (numeric tokens/ranges/percentages/units/dates), `headings` (count/level sequence; a synthetic H1 added because the source lacked one is tolerated), `structure` (list items, tables including chart data tables, figures, footnotes), `toc_links` (TOC targets ↔ heading IDs), `footnotes` (refs/backlinks resolve), `alt_captions`, `required_untranslated` (source headings left untranslated; `--allow-untranslated` lines exempt), `glossary` (target terms for source terms present), `do_not_translate`, `lang_dir` (target lang differs from source; dir expected RTL/LTR; `<html>` matches root), `ltr_islands` (`<pre>`/`<code dir="ltr">` in RTL targets), `source_hash` (recorded hash matches current source), and `fragment` (when `--fragment` is given: lang/dir/hash and equals the embedded fragment).

Any mismatch blocks the audit: fix and re-run. Keep the report for reviewers. The number extractor is Markdown-aware: ordered-list ordinals (`1.`) are excluded because `<ol>` renders them as markers, only genuine HTML tags on one line are stripped (prose like `< EGP 10mn/week ... p-values >` is kept), autolinks/reference definitions/footnote definitions and adjacent table cells are handled. (Chart-figure content is excluded from the prose number/URL comparisons to avoid double-counting SVG labels and data tables; chart values and sources are covered by `validate.py --source` and the `structure`/`urls` checks.)

`--glossary FILE` accepts `{terms:[{source,target,…}]}`, a list of `{source,target}`, or a `{source: target}` map. `assets/glossary.starter.json` is the starter. `--allow-untranslated FILE` lists one required source string per line that may stay untranslated (e.g. a product name).

## 5. Fresh-subagent audit protocol

Order: build translations → parity green → Reviewer A → adjudication/fixes → re-audit loop → manifest/delivery.

1. **Reviewer A** — a fresh independent subagent with no translator context; receives the source Markdown, source and target standalone + fragment files, glossary, style sheet, rubric and parity report. It audits the whole document across all seven **MQM-Core** dimensions — Terminology, Accuracy, Linguistic conventions, Style, Locale conventions, Audience appropriateness, Design and markup — and returns **findings only (no edits)**. Each finding:
   `id`, `segment_id`, `dimension`, `subtype`, `severity` (`minor|major|critical`), `blocking`, `source_quote` (≤20 words), `target_quote` (≤20 words), `explanation`, `suggested_fix`, `confidence`, plus a coverage count and verdict. Findings lacking both quotes are rejected. Full coverage is required.
2. **Reviewer B** — a second fresh independent subagent on a different model/backbone when available, otherwise a separate fresh context; focused on Accuracy, Terminology and Design & markup (bidi/RTL/HTML parity); blind to Reviewer A's verdict.
3. **Main agent adjudicates** every finding: accept + fix, or reject with a one-line rationale. Every critical and major (blocking) finding must be fixed; critical errors auto-fail regardless of score.
4. After fixes: rerun parity and structural/bidi checks (and `validate.py`). A new fresh reviewer (not the translator, ideally not Reviewer A) re-audits every changed segment, reruns parity and full structural/bidi checks, and spot-checks unchanged areas. New blocking findings repeat the loop, **capped at 3 rounds**.
5. **Pass condition**: parity green, 100% coverage, zero open blocking findings, no unresolved blocking disagreement. Write `<slug>.<lang>.audit.json` (from `assets/audit-manifest.template.json`) with label **"LLM-audited"** — never "certified" or "human-equivalent" — stating residual risk when only one model was available.

Severity guide:

- **critical**: changes meaning/decision (negation, threshold, number/date/unit/currency, who-does-what); omission/addition of a clause/sentence/row; required untranslated text; altered code/identifier/URL/anchor; wrong `lang`/`dir` causing mis-rendering; broken TOC/navigation.
- **major**: wrong glossary term; inaccurate but non-decisive meaning; impeding grammar/punctuation; locale error; cross-section inconsistency; poor RTL layout.
- **minor**: style/diacritic/spacing nits.

### Audit manifest schema (`<slug>.<lang>.audit.json`, pass only)

| Field | Meaning |
| --- | --- |
| `schemaVersion` | `1` |
| `label` | `"LLM-audited"` |
| `verdict` | `"pass"` |
| `date` | `YYYY-MM-DD` |
| `languagePair` | `{source, target}` |
| `hashes` | `{source: sha256, outputs: {path: sha256}}` |
| `versions` | `{glossary, styleSheet, rubric}` |
| `reviewers` | `[{id, role: A|B|re-audit, model, promptVersion, freshContext}]` |
| `coverage` | `{segmentsTotal, segmentsAudited, complete}` |
| `parity` | `{passed, reportHash}` |
| `findings` | `[{id, segmentId, dimension, subtype, severity, blocking, sourceQuote, targetQuote, explanation, suggestedFix, confidence, adjudication, rationale}]` |
| `rounds` | `1`–`3` |

## 6. Hard block and honesty

If fresh subagents are unavailable or fail, coverage is incomplete, the round cap is reached with open blocking findings, parity is not green, or the source changes after the audit: **withhold translated files**, deliver the original-language pair and state why. Never substitute self-review, back-translation or a single LLM score. Escalate legal/medical/security/high-stakes content to a human reviewer.

Evidence status: no direct study validates fresh-subagent or multi-model EN↔AR technical-translation audit; this protocol is evidence-informed policy from MQM/ISO analogies and LLM-judge limits, not an empirically validated guarantee. The honest output label is **LLM-audited**.

Attribution: `assets/glossary.starter.json` and the sourced UI string table draw on the Arabic Content Style Guide (UX Writing بالعربي, https://csg.uxwritingar.com/), MIT licence, single practitioner source with AI-assisted edits. Include the attribution if its wording is bundled.
