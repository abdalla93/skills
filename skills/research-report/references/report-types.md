# Report types — pick the skeleton by the reader's question

Read this after framing the question and before outlining. Reports feel templated when every topic gets the same sections; readers feel served when the structure follows the question they came with. Choose **one primary type** from the table, then use the matching skeleton. Hybrids are common — take sections from a secondary type when they answer a real sub-question, not for symmetry.

## Choose the type

| The request sounds like… | Type | Reader's question | Dominant visual |
| --- | --- | --- | --- |
| "Explain X", "What is X?", "How does X work?", "Tell me about X" | **1. Concept explainer** | "Help me understand this." | How-it-works diagram / flow |
| "X vs Y", "Which should I choose?", "Is X better than Y?", "Best X for Y" | **2. Comparison / decision guide** | "Which option fits my situation?" | Criteria table + dot/range plot |
| "How do I do X?", "Give me a step-by-step", "Playbook for X" | **3. How-to / playbook** | "What do I do, in what order?" | Flow / steps + checklist |
| "State of X", "What's happening in X in 2026?", "The X landscape", "Who are the players?" | **4. Landscape / trends** | "What is going on and who matters?" | Trend line/bar chart + 2×2 or cards |
| "History of X", "How did we get here?", "Timeline of X" | **5. Timeline / history** | "What happened, in what order, and why?" | Timeline + turning-point chart |
| "Should we do X?", "Write a brief on X", "Options for X", "Recommend X or Y for us" | **6. Decision brief / memo** | "What should we choose, and why?" | Options table, trade-off split, decision flow |
| "Deep dive on company/person X", "Profile of X", "What makes X work?" | **7. Profile / deep dive** | "What is this entity and is it sound?" | Snapshot stats, timeline, strengths/risks |

Signals win over wording: "compare the top 5 EV batteries" names a comparison even if the word "explain" appears. If two types genuinely apply, pick the one matching the reader's decision ("comparison" for buyers, "explainer" for newcomers).

**Length by type (standard depth):** explainer 1,200–2,200 words; comparison 1,200–2,200; how-to 1,000–2,000; landscape 1,500–2,800; timeline 1,000–2,000; decision brief 900–1,800; profile 1,200–2,500. A standard report has 3–6 body sections, 3–6 figures, 1–2 tables. Short topics should stay short — a 700-word explainer with two strong figures beats 2,500 padded words. Quick briefs: half the length, 2+ body sections, 1+ figure.

## Universal rules for any skeleton

- **Hero:** type label, date, title that answers the governing question or names the subject with a twist of specificity, deck in 1–2 sentences, meta (as of, reading time, sources).
- **"The short version"** (always first, `#rr-takeaways`): 3–6 complete takeaway facts with numbers, each a sentence a busy reader could quote.
- **Body sections** (`01…NN`): takeaway headings (not "Introduction" or "Background" — say what the section establishes), one idea each, opening paragraph states the point, and at least one `.rr-cite` per section. Put definitions near first use or in the glossary.
- **End matter:** "How this was researched" (`#rr-method`) then "Sources" (`#rr-sources`) then the footer. Do not put sources before the method box.
- **No "Introduction", "Background", "Conclusion" sections.** The hero and short version introduce; the last body section can end on outlook or next steps.
- **Every section that makes a quantitative claim gets its numbers in a visual or a table** when a visual does the job better than prose.

## 1. Concept explainer

*Use for "What is X?", "How does X work?", "Tell me about X" for a smart non-expert.*

**Skeleton (4–6 body sections):**

1. **The big picture** — what X is in one paragraph, plus the one analogy you will reuse all report. One hero visual: the how-it-works diagram or a simple stat strip.
2. **How it works** — the mechanism, broken into 3–5 stages or layers. Visual: flow diagram, layer stack, or annotated SVG. Define every term here.
3. **A concrete example** — one real case walked through with numbers; makes the abstraction land. Visual: step cards or a small table.
4. **Why it matters / what it changes** — consequences and stakes. Callout "Why it matters"; stat cards or one chart.
5. **Misconceptions and limits** — 2–3 things people get wrong (use the myth callout) and what the approach cannot do. Badge evidence levels.
6. *(Optional)* **What to watch next** — open questions, with dates or signals to track.

**Visual kit:** flow/loop diagram, layer stack, one concrete chart, stat cards (3), myth callout, glossary. **Pitfall:** turning into a jargon dump — every technical term needs a plain sentence; no section without a concrete example or number.

## 2. Comparison / decision guide

*Use for "X vs Y", "Best X for Y", "Should I pick A or B?".*

**Skeleton (3–5 body sections):**

1. **The verdict first** — the short version names the winner(s) by use case, not one universal winner. Include a one-line rationale per pick.
2. **What actually matters** — the 3–5 criteria that separate the options, and why others were excluded. Tie criteria to the reader's situation.
3. **Head to head** — the criteria table (options × criteria, numbers right-aligned, winner marked with a badge or highlight) plus 2–3 short subsections for the criteria that need prose. Dot/range chart for numbers with ranges.
4. **When to choose which** — scenario cards (.rr-cards) or a small decision list: "If you need X → option A, because…". Address the strongest counterargument.
5. **Costs, risks and what would change the verdict** — hidden costs, lock-in, what new information would flip the recommendation.

**Visual kit:** criteria table, dot/range plot, scenario cards, pros/cons split, stat cards. **Pitfall:** a feature dump with no verdict, or a universal winner when the honest answer is "depends on X". If nothing separates the options, say so and say why.

## 3. How-to / playbook

*Use for "How do I do X?", "Give me a step-by-step", operational guides.*

**Skeleton (3–5 body sections):**

1. **Outcome and prerequisites** — what you will end up with, who it is for, what you need before starting (time, tools, access, cost). Callout "Before you start".
2. **The path at a glance** — a flow of the 4–8 steps (`.rr-flow` or `.rr-steps`), one line each.
3. **The steps in detail** — each step: what to do, why, how to tell it worked, common failure and fix. Use `.rr-steps` or numbered h3s. Code or commands in `<pre class="rr-code">`.
4. **Troubleshooting / common mistakes** — accordions or a table of symptom → cause → fix. Cite the official docs that own each rule.
5. **Verify it worked and where to go next** — checklist, limits, what changes over time.

**Visual kit:** flow/steps, checklist, decision table, callouts, code blocks. **Pitfall:** steps that skip the "why" and the verification; commands that were never checked against current docs — cite the official page and its date.

## 4. Landscape / trends

*Use for "State of X", "The X market in 2026", "Who are the players?".*

**Skeleton (4–6 body sections):**

1. **Where things stand** — the one-paragraph state of play, with 3–4 headline stats (each dated and sourced).
2. **How we got here** — the 2–3 shifts that created today's landscape; one trend chart (line or bar) showing change over time.
3. **The map** — the main categories or camps of players and what separates them. Visual: 2×2 matrix or card grid; a table of key players with the single number that matters for each.
4. **What is changing now** — drivers, technology shifts, policy, money; stack-rank by importance; one chart or table.
5. **Who wins and who is exposed** — implications per group; steelman the bull and bear case.
6. **Open questions and signals to watch** — dates, thresholds, indicators.

**Visual kit:** trend chart, 2×2 matrix, player cards, player table, stat cards. **Pitfall:** press-release parroting and unsourced market-size numbers. Only use market sizes you can trace to a named methodology, and say what the number counts.

## 5. Timeline / history

*Use for "History of X", "How did we get here?".*

**Skeleton (3–5 body sections):**

1. **The short version** — the arc in 3–4 sentences (not a list of dates).
2. **Before the beginning** — the conditions that made the change possible; 1–2 paragraphs.
3. **The turning points** — chronological `.rr-timeline` with 5–10 dated events, each one line on what happened and why it mattered. The most important events get a paragraph after the timeline.
4. **Cause and effect** — what actually drove the change (not just sequence), with evidence and a diagram if causal chains are involved. Label inference explicitly.
5. **Where it left us / what's next** — how the past explains the present; open questions.

**Visual kit:** `.rr-timeline`, one trend chart, cause/flow diagram, before/after table. **Pitfall:** date lists with no argument; mistaking sequence for causation; relying on anniversary journalism instead of primary records.

## 6. Decision brief / memo

*Use for "Should we do X?", options memos, recommendation briefs.*

**Skeleton (3–5 body sections):**

1. **Recommendation** — first sentence: what to do, by when, at what cost, and the confidence level. Short version = the conditions and key reasons.
2. **The situation** — only the facts needed to judge the decision; what changed that makes this a decision now.
3. **Options compared** — 2–4 real options including "do nothing" or a smaller step. Table: option × cost × benefit × risk × reversibility; rate fit against criteria.
4. **Risks and mitigations** — pre-mortem: top 3–5 risks with likelihood, impact, early warning signal, mitigation. Callout "Watch out".
5. **Decision criteria and next steps** — what must be true to proceed, who owns what, checkpoints, and what would change the recommendation.

**Visual kit:** options table, trade-off split, dot/range plot for cost estimates, risk table, stat cards. **Pitfall:** advocacy disguised as analysis; missing "do nothing"; costs without a range; recommendation with no falsifiable trigger to revisit.

## 7. Profile / deep dive

*Use for a company, person, institution, technology or product deep dive.*

**Skeleton (4–5 body sections):**

1. **Snapshot** — what/who it is in one paragraph; 3–4 key figures (founded, size, revenue, reach — as available and dated). Callout "At a glance".
2. **How it got here** — short timeline of 4–6 turning points.
3. **How it works / what makes it work** — the mechanism, model or method, with a diagram or layer stack; separate the stated story from the evidence.
4. **The numbers** — 1–2 charts showing the trend that matters; define each metric and its period.
5. **Strengths, weaknesses, open questions** — pros/cons split; what is contested; what to watch.

**Visual kit:** stat strip, timeline, diagram, trend chart, pros/cons split. **Pitfall:** repeating the subject's own story as fact; uncritical acceptance of self-reported numbers — cite them as self-reported and look for independent data.

## Assigning section structure in the HTML

- TOC: "The short version" first, body sections in order, then "How this was researched" and "Sources". Every section listed; no TOC entry without a section.
- Body section ids: short kebab-case slugs (`how-it-works`, `numbers`, `limits`) — not `section-1`.
- `.rr-secnum` runs `01…NN` across body sections only (not takeaways/method/sources).
- Takeaway headings should read as sentences or noun phrases with a point: "Battery costs fell 90% in a decade", not "Costs". Questions work when the report is a guide ("Which option fits a small team?").
- Use `h3`s inside sections to break long sections; never skip a level. If a section has more than three `h3` groups, split it into two sections.
