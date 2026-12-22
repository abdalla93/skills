# Routing proxy — 2026-12-22

**What this is.** A fresh-context LLM was shown only the candidate skill descriptions (`research`, `skill-research`, `research-report`, `slides`, `manager-update`, `tech-lead-update`, `find-skills`, `code-review`, `writing-for-agents`) and the 20 queries from `trigger-evals.json` in a shuffled order, with no expected answers and no tools. It returned one skill (or `none`) per query. This is a **proxy for description quality**, not a real harness trigger run: the harness did not load the skill, and a fresh real run is still required before treating routing as verified.

**Result:** positives **10/10**, negatives **10/10**; no negative loaded `research`.

**Caveats:**
- The proxy saw nine candidate descriptions, not the user's full installed skill set.
- Queries Q1 (`slides`), Q14 (`research-report`), Q6 (`skill-research`), and Q16/Q20 (`manager-update`/`tech-lead-update`) all routed correctly on this sample; `research` stayed out of the HTML report, slide deck, skill-research and status-update requests.
- A real harness run of `trigger-evals.json` and the output evals in `evals.json` have not been recorded yet.

## Log

| id | shuffled # | routed to | expected | pass? | notes |
| --- | --- | --- | --- | --- | --- |
| RS-P1 | 3 | research | research | yes | saved Markdown note |
| RS-P2 | 7 | research | research | yes | quick sourced answer |
| RS-P3 | 17 | research | research | yes | research + plan file |
| RS-P4 | 2 | research | research | yes | short plus long |
| RS-P5 | 11 | research | research | yes | comparison/recommendation in chat |
| RS-P6 | 15 | research | research | yes | deeper + Reddit/YouTube |
| RS-P7 | 5 | research | research | yes | max + multiple community/video lanes |
| RS-P8 | 19 | research | research | yes | fact-check + short answer |
| RS-P9 | 9 | research | research | yes | long answer in chat |
| RS-P10 | 13 | research | research | yes | non-technical plan file |
| RS-N1 | 6 | skill-research | skill-research | yes | skill idea + draft SKILL.md |
| RS-N2 | 14 | research-report | research-report | yes | shareable HTML report |
| RS-N3 | 1 | slides | slides | yes | 10-slide presentation |
| RS-N4 | 16 | manager-update | manager-update | yes | manager update |
| RS-N5 | 20 | tech-lead-update | tech-lead-update | yes | technical update |
| RS-N6 | 12 | find-skills | find-skills | yes | find/install a skill |
| RS-N7 | 8 | code-review | code-review | yes | branch review |
| RS-N8 | 4 | none | none | yes | simple fact, no research |
| RS-N9 | 10 | none | none | yes | summarize pasted text |
| RS-N10 | 18 | writing-for-agents | writing-for-agents | yes | AGENTS.md edit |
