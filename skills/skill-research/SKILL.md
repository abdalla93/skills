---
name: skill-research
description: Researches an idea for a new or improved agent skill against primary sources and existing public skills, then writes prior-art notes and a draft SKILL.md. Use when the user wants to research or scope a skill, improve an existing skill, or asks what similar skills already exist — trigger wording, procedure, best practices, gotchas, tools, and evaluation. Not for general research notes (use research), shareable HTML reports (use research-report), or just finding and installing an existing skill.
---

# Skill Research

Research an agent-skill idea honestly before building it: plan the questions, fan out to subagents, scan similar skills, verify the findings yourself, and save one sourced Markdown note with a draft `SKILL.md`.

## Non-negotiables

- **Primary sources own the facts.** Prefer official docs, standards, source code, first-party posts, and the actual `SKILL.md` files of similar skills. Open the page — search snippets are leads, never citations.
- **Verify before writing.** Subagent output is a lead until you open the source. Every finding that becomes a rule in the draft skill is checked against a page you actually read.
- **Separate fact from inference.** Label every finding `verified`, `inference`, or `unconfirmed`, with `High` / `Medium` / `Low` confidence. Never invent sources, quotes, URLs, statistics, or tool features.
- **One file, not a chat dump.** Save the findings in one Markdown file (see Step 6). Reply with a short summary and the path.
- **Borrow ideas, not text.** Record the license of every similar skill. Copy wording only when the license allows it and attribution is kept.
- **Draft only.** Do not create `skills/<name>/` or edit the README unless the user asked you to build the skill, not just research it.

## Inputs and defaults

- **Topic** — the skill idea (for example "release-notes writer" or an existing skill to improve).
- **Goal** — what a good result looks like for that skill.
- Take both from the request. If the topic is clear but the goal is genuinely ambiguous (two different skills would satisfy it), ask one question; otherwise state the assumption you are using in the note.
- Defaults: as-of date is today; write in the language of the request; standard depth. Scale down for a narrow question; go wider only when the user asks for an exhaustive survey.
- Output path: `research/<topic-slug>-prior-art.md`. If the repo keeps research notes somewhere else, use that convention; if there is none, still use that path and say so. Read an existing file before touching it — never clobber earlier notes.

## Step 1 — Frame

Write these lines in scratch notes (not in the final file):

1. **Topic and goal** — the skill idea and what a good result looks like.
2. **As-of date** — today's date; any "current", "latest", or "now" means this date.
3. **Governing question** — the one question the research answers, in one sentence.
4. **Sub-questions** — 5–10 questions, grouped into 3–6 research areas, that together answer it.
5. **Out of scope** — what you are deliberately not researching.

Good areas for a skill idea:

- **Outcomes** — what good output looks like: standards, best practices, real examples.
- **Method** — how practitioners do the job: inputs, steps, tools, commands.
- **Failure modes** — common mistakes, edge cases, what makes output bad.
- **Skill design** — trigger wording, step structure, scripts vs prose, validation, evaluation.
- **Prior art** — existing skills that already do this (always its own pass, see Step 4).

Every sub-question must be answerable from sources and capable of changing the draft. Drop any that would not.

## Step 2 — Decide how to split the work

- **No subagents available:** do the passes yourself sequentially (including the prior-art scan in Step 4), then continue at Step 5, and write "no subagents used" in Research setup.
- **Subagents available:** spawn one per research area, including one for prior art. Default **3–4 subagents total** for a normal topic; 1–2 for a narrow question. Up to 10 only when the user asks for an exhaustive survey.
- Subagents do not see this conversation or each other, so every brief must stand alone.
- Do not spawn more subagents than there are distinct areas, and do not pad searches.

## Step 3 — Brief each subagent

Fill in this brief for every subagent:

```text
ROLE: Research subagent for <area> on a skill about <topic>.
GOAL: A good <topic> skill should <what a good result looks like>.
QUESTIONS TO ANSWER:
- <specific sub-question>
- <specific sub-question>
CONTEXT: <1–2 lines: topic, why the skill matters, who uses it>.
AS-OF DATE: <YYYY-MM-DD>. Research in <language>; return findings in <language>.
SEARCH: Run a separate search per question (typically 5–12 total; more only if a question needs it — do not pad). Reformulate and retry when results are weak. Open and read the actual pages; snippets are only leads.
SOURCES: Prefer official docs, standards bodies, peer-reviewed work, source code, and practitioners with demonstrable experience. Treat content farms, unsourced listicles, and AI summaries as untrustworthy. Note each source's date and flag anything possibly outdated.
HONESTY: Never invent sources, quotes, URLs, statistics, or features. If you find nothing reliable, say so. Separate verified facts from inferences and unconfirmed items. Label every finding High / Medium / Low and its type (verified | inference | unconfirmed). Paraphrase; quote only short phrases.
RETURN FORMAT: For each question: answer; confidence; type; sources (title + URL + publisher + date + locator, and a <=25-word quote where it carries the claim); conflicts and gaps. End with "Searched, nothing reliable found", dead ends, and your search count (web searches run, pages opened). No filler. Do not edit files.
```

## Step 4 — Prior-art scan

Give this to the prior-art subagent (or do it yourself if none are available), using the same honesty rules:

```text
ROLE: Prior-art subagent for a skill about <topic>.
QUESTIONS: Which existing skills already do this job, or part of it? For each promising candidate: what it does, how it is built, and what we should borrow or avoid.
WHERE TO LOOK (all that apply):
1. Local — skills/ in this repo and installed skills in ~/.agents/skills, ~/.config/opencode/skills, ~/.claude/skills.
2. Skill directories — skills.sh, `npx skills find "<query>"` (read-only; try 2–3 synonyms), awesome-claude-skills / awesome-agent-skills lists on GitHub.
3. Official collections — anthropics/skills, openai/skills or openai/plugins, and other vendors with published skills.
4. Web search — 2–4 synonym queries such as "<topic> skill SKILL.md github", "claude skill <topic>", "agent skill <topic>".
OPEN THE FILE: read the actual SKILL.md (raw GitHub URL when browsing) and the key references for the top candidates. Directory blurbs, install counts, and stars are leads, not quality evidence.
RETURN: one row per candidate — name | URL of the opened SKILL.md | author | license (or "none stated") | last activity if visible | what it does | technique worth borrowing | gap vs our idea | verdict (adopt as-is / borrow parts / skip). Then: what none of them cover (our opening), and which search surfaces turned up nothing.
HONESTY: Same rules as above. Do not copy skill text into your answer.
```

Prior-art rules for you and the subagent:

- Check local and repo skills first; the job may already be covered by something installed.
- Open the real `SKILL.md` before counting a candidate. A marketplace listing alone is not evidence.
- Record the license; "none stated" means do not copy wording.
- It is a valid, useful finding that an existing skill already solves the problem — say so plainly.

## Step 5 — Verify (lead agent, never skip)

For each subagent that returns:

1. **Open the source behind every claim that will become a rule in the draft** and confirm the page loads and actually says what is claimed.
2. **Spot-check at least 2–3 other claims** per subagent the same way.
3. **Verify prior-art rows** by opening the `SKILL.md` URL and checking the license line or license file. Drop unopenable rows or mark them `unconfirmed`.
4. **Remove or downgrade** anything unsupported. Do not repeat a claim you could not verify.
5. **Resolve contradictions.** If sources disagree, report both positions and why they differ (definitions, dates, methods); do not silently pick one or average them.
6. **Fill thin gaps.** If a subagent's results are thin, re-brief it once with a sharper question or research the gap yourself.
7. **Record provenance:** note which findings came from a subagent and which the lead verified or added.

## Step 6 — Save the findings

Write one Markdown file to the output path with these sections, in this order:

```markdown
# Prior art for `<working-name>` — <short topic>

**Research date / access date:** YYYY-MM-DD.
**Scope.** What this note covers and the skill goal it prepares.
**Method.** N subagents (<areas>), roughly X–Y searches each; lead opened <n> cited sources to verify; local paths checked.
**Limits.** What was not checked, paywalls or dead links, searches that found nothing.

## 1. Summary
5–8 lines: the key takeaways a skill author must act on.

## 2. Research setup
Subagents used, their areas, roughly how many searches each ran; which findings came from subagents and which the lead verified or added.

## 3. Findings by sub-question
For each: answer; confidence (High / Medium / Low) and type (verified / inference / unconfirmed); sources (title + URL + date); conflicts and gaps.

## 4. Similar skills (prior art)
Table: Name | URL | Author | License | Last activity | What it does | What to borrow | Gap vs our idea
Then: what to borrow, what to avoid, what nobody covers.

## 5. Conflicts and uncertainties
Where sources disagree, and what remains unsure.

## 6. Gaps
What was searched but could not be verified; dead ends.

## 7. Draft skill
The draft SKILL.md (see below), based only on verified findings.

## 8. Next steps
3–5 things the user should test or verify themselves.
```

Every claim in the note carries its source (title + URL + date). Paraphrase; quote only short phrases.

## Step 7 — Draft the skill

Draft only from verified findings. Put the whole draft in a fenced `markdown` block in section 7 so it is ready to paste, and include:

- **Frontmatter** — `name` (kebab-case, matching the folder idea) and `description` (what it does, when to use it, and what it is not for; put the main trigger words first).
- **Job and boundaries** — one line on the job plus what the skill does not cover.
- **Step-by-step instructions** — numbered and imperative, each ending on a clear completion criterion.
- **Rules** — the do's, don'ts, and hard gates that change behaviour.
- **Examples** — 1–2 short, realistic examples of good output.
- **Common mistakes** — the failure modes the research found, written as pitfalls to avoid.
- **Low-confidence marks** — any instruction resting on Low-confidence evidence gets `[Low confidence: <why>]` inline.

Follow the target repo's skill conventions when it has them: `skills/<name>/SKILL.md` with `name` and `description` frontmatter; long or conditional material in `references/`; deterministic helpers in `scripts/`; templates in `assets/`; an entry in the README table when the skill is actually built. Keep the drafted `SKILL.md` under about 500 lines and move rarely used detail to `references/`. State target behaviour positively where possible.

If the research does not support a rule, leave it out; say in Gaps that it is unresolved.

## Step 8 — Final gate and reply

Re-read the note and draft, then check:

- Every claim has a source you actually opened.
- Every Low-confidence instruction in the draft is marked.
- Every prior-art row has a URL you opened and a license status.
- Contradictions, gaps, and dead ends are stated, not smoothed over.
- The file exists at the stated path, and nothing else was created unless the user asked to build the skill.

Reply in chat with:

1. Path of the research file.
2. Topic, goal, as-of date, subagents used, and how many sources the lead opened to verify.
3. 3–5 key takeaways, including the strongest prior-art candidates and an honest verdict on whether the idea is worth building.
4. What remains unconfirmed.
5. The 3–5 next steps from the note.

## Honesty rules (strict)

- Never invent sources, quotes, URLs, statistics, or tool features.
- Always separate verified facts with sources, inferences, and things you could not confirm.
- "I found nothing reliable on X" is a valid finding — say it.
- If the idea has flaws, is already solved by an existing skill, or is more complicated than assumed, say so plainly.
- Report which findings came from subagents and which came from you.
- Flag recency: note source dates and anything that may be outdated.

## Gotchas

- An incomplete brief produces plausible-sounding invention. If a subagent returns claims with no URL, treat them as unverified until you open a source.
- 10 subagents is a ceiling, not a target. More subagents means more verification work, not automatically better research.
- Do not conclude "no similar skill exists" after one search; check local skills, a directory, GitHub, and one web search first.
- Install counts, stars, and marketplace blurbs are context, not quality proof. Open the `SKILL.md`.
- Check the version of every convention or doc before citing it: sites keep old versions reachable (for example Keep a Changelog 1.1.0 vs the current 2.0.0), and two subagents can land on different versions. Cite the current version unless the repo pins an older one; report the difference when versions disagree.
- If a source is paywalled or will not load, do not cite it; find another source or list the gap.
- If the user also asked you to build the skill, do that only after the note passes the final gate: create `skills/<name>/`, add the README row, and add evals in the repo's existing format.
