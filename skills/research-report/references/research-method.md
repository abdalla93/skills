# Research method — deep, sourced, fact-checked

Read this before researching. The goal is a report whose every load-bearing claim a reader could check by following a link. Your memory is a lead, never a source: verify every important claim against the page that owns it.

## 1. Frame the question

Write these five lines in your scratch notes (not in the report):

1. **Governing question** — the one question the report answers, in one sentence.
2. **Reader** — who they are and what they already know (default: a smart non-expert with no domain jargon).
3. **As-of date** — today's date; every "latest", "currently" and "as of" means this date.
4. **Sub-questions** — 4–7 questions whose answers together answer the governing question.
5. **Out of scope** — what the report deliberately does not cover; this becomes the "Limits" line in the method box.

Then classify each sub-question by evidence type so you know where to look:

| Sub-question is about… | Go first to… |
| --- | --- |
| A statistic, trend or size | Official statistics, regulator filings, primary datasets, first-party reports with methodology |
| How something works, a spec or API | Official documentation, source code, standards, first-party engineering posts |
| What happened / when | Archives, court or regulator records, contemporaneous reports, first-party statements |
| What experts think | Peer-reviewed reviews, first-party statements, named practitioners; not anonymous listicles |
| A market or competitive landscape | Filings, investor materials, regulator data, priced primary research; press only as leads |
| A recommendation or decision | The above, plus explicit trade-offs and pre-mortem risks — never a vibe |

## 2. Source hierarchy

1. **Primary** — the entity that owns the fact: dataset, spec, official docs, filing, paper, standard, first-party announcement, source code, original interview.
2. **Authoritative secondary** — reputable outlets with named authors and correction policies, systematic reviews, established research institutes. Use for context and for finding primary sources; cite it for its own analysis, not for facts a primary source owns.
3. **Useful but weak** — general press, vendor blogs, encyclopedias, conference slides. Good for orientation and keywords; verify anything load-bearing elsewhere.
4. **Do not cite** — content farms, SEO listicles, unattributed "top 10" posts, AI-generated summaries, search-result snippets, social reposts, dead or unreachable links, pages that only cite another secondary source. If it cites a primary source, open that source instead.

Search snippets are leads. **Open the page.** If a page will not load or is paywalled beyond the claim, do not cite it — find another source or report the gap.

## 3. Gather and log

**Fan out when you can.** If your environment supports subagents, launch 2–4 background researchers in parallel, one per sub-question cluster (or one for primary data, one for official docs, one for independent analysis). Give each: the sub-question, the reader, the as-of date, the source rules above, and the return format below. Otherwise run the same passes sequentially. You — the lead — open the load-bearing primary sources yourself before writing, regardless of what the researchers return.

**Return format for every claim a researcher collects:**

```
claim:        one sentence, plain language
figure:       number + unit + time period + geography (if numeric)
locator:      exact section/table/page/line where it appears
quote:        ≤25 words copied exactly from the source (for numbers: the surrounding sentence)
url:          the URL you opened (not a redirect or snippet link)
publisher:    who published it; date published or updated
accessed:     today's date
confidence:   strong | mixed | early | unknown  (see §5)
caveat:       what would make this misleading (base rate, definition, sample, funding, date)
```

**Evidence ledger.** Keep a table in scratch notes, not in the report:

| ID | Claim | Type | Sources | Direct support | Confidence | Caveat |
| --- | --- | --- | --- | --- | --- | --- |
| C1 | EV sales rose from X to Y (2020–2025) | fact | S2, S5 | table p.14; annual series matches | strong | excludes two-wheelers |

Type is one of: **fact** (directly stated by a primary source), **synthesis** (your summary of several sources), **inference** (follows from evidence but not stated), **viewpoint** (someone's opinion), **unknown** (not established). Never dress an inference or viewpoint up as a fact.

## 4. Verify before you write

A claim is **load-bearing** if a reader might repeat it, act on it, or quote it. For each load-bearing claim:

- **Numbers:** open the original table/report (not a news write-up of it). Check unit, currency, base year, geography, whether the figure is a stock or a flow, and whether it is a projection. Percentages must show their base ("X% of Y").
- **Cross-check:** a contested or surprising number needs a second **independent** source (not quoting the same press release). If only one source exists, say so and mark confidence accordingly.
- **Quotes and dates:** copy exactly, keep the speaker's role and date, and open the context. A quote mined from another article is not verified until you find the original.
- **Specs and rules:** cite the current official document and say when it was last checked; standards change.
- **Causation:** a sequence or correlation is not a cause. Write "followed", "coincided with", or "the sources attribute" unless evidence supports causation.
- **Conflicts:** when sources disagree, report the disagreement, both figures, and why they differ (different definitions, dates or methods are the usual reasons). Do not average them.
- **Settle or flag:** if you cannot verify a claim, drop it or mark it explicitly as an open question in the report. Never write "it is said" or "many believe" without a named who.

Never upgrade confidence because a claim appears in many places: ten articles quoting one press release are one source. Check the trail back to the origin.

## 5. Calibrated confidence

Use these labels in the report (via `<span class="rr-badge rr-badge--…">`) and as the ledger's confidence field. Use plain words in prose; reserve numbers for actual estimates with units and dates.

| Ledger confidence | Badge class | Badge text | Meaning |
| --- | --- | --- | --- |
| strong | `rr-badge--strong` | Well-established | Primary source or several independent sources agree; definitions clear |
| mixed | `rr-badge--mixed` | Contested | Credible sources disagree, or definitions/methods differ |
| early | `rr-badge--early` | Early evidence | Plausible but small, new, single-source or unreplicated |
| unknown | `rr-badge--unknown` | Unknown | Not established by the evidence found; say what is missing |
| (critical risk) | `rr-badge--critical` | High risk | Used for warnings (e.g. a decision's downside), not for evidence strength |

Phrase uncertainty plainly: "likely", "unclear", "the evidence does not establish…", "an estimate from X suggests…". Avoid "very likely" unless you can tie it to a defined probability range; do not invent precision. Add a sentence on **what would change the conclusion** (new data, a policy change, a different assumption).

## 6. Synthesize

- **Answer first.** Rank findings by how much they change the reader's understanding, not by the order you found them. The short version holds the 3–6 facts everything else supports.
- **Steelman both sides** of any real disagreement before recommending. Name who holds each view and why.
- **Show the trade-off**, not a single number: ranges, base cases, and what the best counterargument is.
- **Gaps are findings.** If a question cannot be answered from available evidence, say so and say why; that is more useful than filler.
- **Let sources do the arguing.** Attribute views ("according to X…") and keep your own synthesis labelled as synthesis (figure source lines like "Synthesis based on [2], [5]").
- **No fabricated precision.** Round consistently, keep units identical across a comparison, and never invent a data point, quote, source, or URL.

## 7. Stopping rules

Stop researching when all of these hold:

1. Every sub-question is answered, or explicitly marked unknown with the reason.
2. Each load-bearing claim has an opened primary source (or a second independent source where contested).
3. Two new sources in a row have stopped changing your conclusions or your confidence labels.
4. You can write the short version straight from the ledger without checking memory.

If a sub-question is taking more than about a third of your research time, cap it, mark it unknown, and move on. Depth budgets (standard report: 12–25+ sources opened, 10+ cited; quick brief: 5–10 opened, 5+ cited; exhaustive: 30+ opened) are guards against rabbit holes, not quotas to pad.

## 8. Record sources for the report

- Cite in **order of first appearance**: the first source cited in the body is `[1]` (`id="src-1"`), and so on. Every source listed must be cited at least once inline; every inline citation must resolve to a listed source.
- Each source entry carries: linked title (the page's real title, not "click here"), publisher or author, publication or last-update date when known, and `Accessed <date>` in `.rr-sources__meta`. For datasets, name the dataset and version/date.
- The "How this was researched" box states research date, how many sources were reviewed and cited, the evidence standard in one line, the language, and a sentence starting **Limits.** that names what is out of scope, where evidence is thin, and what would change the picture.
- Sources list note: "Every source below was opened and checked on <date>." Only write this if true.

## 9. Language and tone

Research in whatever language the sources are in; **write the report in the language of the request**. Translate claims faithfully and keep proper nouns in their original form with a readable gloss on first use. Define every acronym and technical term at first use in a sentence ("storage duration — how long a battery can deliver its full power"). No hype adjectives, no emoji, no second-person sales copy ("you'll love…"), no cliffhangers. Short sentences; one idea per paragraph.

## 10. Failure modes to catch in review

- A number with no link, or a link that does not contain the number.
- A citation to a news article for a fact the underlying report owns.
- Confidence inflated by repetition of one origin.
- "Studies show" with no study named; "experts say" with no expert.
- A chart whose data is not in the text or ledger; a chart title that describes the axes rather than the takeaway.
- A recommendation with no trade-off, or a comparison that picks one criterion silently.
- A stale "latest" figure presented without its date.
