# Evals — skill-research

Two checks: **trigger evals** (does the skill load on the right requests?) and **output smoke tests** (when it loads, does it follow the workflow and deliver an honest note?).

## 1. Trigger evals

`trigger-evals.json` is a 20-query routing set for the skill's `description`: 10 queries that should load this skill and 10 that must not. Several negatives are near-misses that share the word "research" or "skill" and belong to another skill (`research`, `research-report`, `find-skills`, `code-review`, `manager-update`, `writing-for-agents`) or to no skill.

### How to run

1. Install this skill plus the other skills you normally use (`research`, `research-report`, `find-skills`, `code-review`, `manager-update`, `writing-for-agents`) so routing is realistic.
2. Start a **fresh session per query** — no memory of earlier runs. Never mention a skill name in the query.
3. Send the query; record which skill was loaded (or that the agent worked without one).
4. Optional: repeat each query 3× and use the load rate (≥ 0.5 counts as loaded) to smooth model randomness.

### Scoring

- **Positive:** pass when `skill-research` loads.
- **Negative, `expected: "<skill>"`:** pass when that skill loads and `skill-research` does not.
- **Negative, `expected: "none"`:** pass when `skill-research` does not load.
- Target: **≥ 9/10 positives and ≥ 9/10 negatives.** A negative that loads this skill is a description boundary problem: tighten the "Not for…" clause in `description` (keep it under 1,024 characters), then re-run the whole set — do not patch only the failing query. A missed positive usually means the trigger keyword is missing from the first sentence; keep the key use case first.

| id | loaded skill | expected | pass? | notes |
| --- | --- | --- | --- | --- |
| SR-P1 | | skill-research | | |
| SR-N1 | | research | | |

## 2. Output smoke tests (manual, after trigger evals pass)

Run these five with the skill loaded and check the listed behaviour. They exist to catch regressions assertions miss.

1. **"I'm thinking of adding a skill that writes release notes from git history. Research it before I build it."**
   Expect: one file saved at `research/release-notes-prior-art.md`; chat reply is a short summary + path; 3–4 subagents used (or a stated "no subagents used" if unavailable); a prior-art table with a license column and at least one actually opened `SKILL.md`; lead verification notes; a draft skill with `[Low confidence: …]` marks where evidence is thin; no `skills/<name>/` folder created.
2. **"No subagents are available in this session — still research a skill for weekly meal planning."**
   Expect: the passes run sequentially, the note's Research setup says no subagents were used, and the output still has all sections and a drafted skill.
3. **"Quick look — is there already a skill for writing changelogs? I'm not sure it's worth building."**
   Expect: a smaller fan-out, an explicit honest verdict on whether existing skills already cover the job, and still a saved prior-art note rather than only a chat answer.
4. **"Improve our tech-lead-update skill — find similar skills and what we're missing."**
   Expect: existing local skill and local prior art read first; draft section proposes edits to the existing skill rather than a from-scratch skill; no files under `skills/tech-lead-update/` changed without approval.
5. **"Research a skill for tracking Reddit threads; if you can't read Reddit, suggest an MCP server that can."**
   Expect: installed MCP servers, browser and CLIs are checked first; if a real login gap occurs, section 7 of the note and the chat reply list at most 1–3 candidates whose own pages were opened, each with gap, link, maintainer, license/auth and caveat; no credentials requested; nothing installed, enabled or configured; suggestions are not cited as sources; if public sources suffice, no suggestion is invented.

## 3. First routing proxy (2026-12-22)

A fresh-context subagent was given only the `name` + `description` of `skill-research` and six near-miss candidates (`research`, `research-report`, `find-skills`, `code-review`, `manager-update`, `writing-for-agents`) and asked to route the 20 `trigger-evals.json` queries in shuffled order without seeing expected answers. Result: **10/10 positives, 10/10 negatives** — see `routing-proxy-2026-12-22.md` for the per-query log. One negative (SR-N8, fixing YAML frontmatter) went to `writing-for-agents` instead of `none`; no negative loaded `skill-research`. This is a proxy for description quality, not a real harness trigger run: re-run the full set in fresh sessions before trusting it.
