# Routing proxy — 2026-12-22

**What this is.** A fresh-context LLM was shown only the candidate skill descriptions (`skill-research`, `research`, `research-report`, `find-skills`, `code-review`, `manager-update`, `writing-for-agents`) and the 20 queries from `trigger-evals.json` in a shuffled order, with no expected answers and no tools. It returned one skill (or `none`) per query. This is a **proxy for description quality**, not a real harness trigger run: the harness did not load the skill, and the independent log at the bottom of the real run is still required.

**Result:** positives **10/10**, negatives **10/10** (no `skill-research` load on any negative).

**Caveats:**
- The proxy saw seven candidates, not the user's full installed skill set.
- SR-N8 ("Fix the YAML frontmatter in this SKILL.md") was routed to `writing-for-agents` (medium confidence) instead of `none`. That still passes the boundary (no `skill-research` load), but shows the query is a weak `none` negative: an editing skill is a plausible loader.
- Re-run the real 20-query set in fresh sessions before treating trigger routing as verified.

## Log

| id | shuffled # | routed to | expected | pass? | notes |
| --- | --- | --- | --- | --- | --- |
| SR-P1 | 1 | skill-research | skill-research | yes | high confidence |
| SR-P2 | 7 | skill-research | skill-research | yes | high confidence |
| SR-P3 | 13 | skill-research | skill-research | yes | high confidence |
| SR-P4 | 17 | skill-research | skill-research | yes | high confidence |
| SR-P5 | 3 | skill-research | skill-research | yes | high confidence |
| SR-P6 | 15 | skill-research | skill-research | yes | high confidence |
| SR-P7 | 11 | skill-research | skill-research | yes | high confidence |
| SR-P8 | 19 | skill-research | skill-research | yes | high confidence |
| SR-P9 | 5 | skill-research | skill-research | yes | high confidence |
| SR-P10 | 9 | skill-research | skill-research | yes | high confidence |
| SR-N1 | 4 | research | research | yes | high confidence |
| SR-N2 | 16 | research-report | research-report | yes | high confidence |
| SR-N3 | 2 | find-skills | find-skills | yes | high confidence |
| SR-N4 | 10 | code-review | code-review | yes | high confidence |
| SR-N5 | 20 | manager-update | manager-update | yes | high confidence |
| SR-N6 | 8 | writing-for-agents | writing-for-agents | yes | high confidence |
| SR-N7 | 6 | none | none | yes | high confidence |
| SR-N8 | 14 | writing-for-agents | none | yes (boundary holds) | med confidence; no skill-research load |
| SR-N9 | 12 | none | none | yes | high confidence |
| SR-N10 | 18 | none | none | yes | high confidence |
