# Skill research — prior-art note and draft SKILL.md

Read this when the request is the `skill` result form: researching a new or improved agent skill, scanning prior art or similar skills, or drafting a `SKILL.md`. The main workflow still applies — confirm the output contract in Step 1 (ask depth tier + output shape/delivery first; for skill research recommend `standard` + the saved prior-art note + short chat reply), grill `deep`+ briefs (Step 2), verify and audit (Steps 5–7), and deliver with the short chat reply (Step 8). This file adds the skill-research areas, prior-art scan, note sections, draft rules and final gate.

## Contents

1. Result form and defaults
2. Frame the skill research
3. Split the work and brief subagents
4. Prior-art scan
5. Verify (lead agent, never skip)
6. Close real tool gaps
7. Save the note
8. Draft the skill
9. Final gate and reply
10. Honesty rules and gotchas

## 1. Result form and defaults

- **Ask depth + output first (Step 1, every skill-research request):** at the very start — before any search, subagent, file write or workspace — ask the user in one compact message to choose **(a) the depth tier** and **(b) the output shape/delivery**, recommending **`standard` + the saved prior-art note with the draft `SKILL.md` + a short chat reply** so they can accept with one word ("go", "yes", "default"). Wait for the answer. Explicit depth/output wording in the request counts as the answer — e.g. "deep dive and save the note", "chat only, draft it here", "quick look" — so ask only for what is still unspecified, and skip the question when both are explicit. Non-interactive/unavailable runs take the recommended default and record the contract as inferred (contract line in the note header and chat). `deep`+ then passes the normal grilling gate (`references/grilling.md`); this question never replaces it.
- **Shape:** `skill` — one saved prior-art note with a draft `SKILL.md`, plus a short chat reply. Not a chat dump. A chat-only choice (explicit or at Step 1) delivers the same sections and draft in chat with no file; no file is created unless the user chose one (or auto-promotion applies).
- **Default path:** `H:\SkillsOutput\research\<topic-slug>-prior-art.md` (fallback `research/<topic-slug>-prior-art.md` if `H:` is unavailable). Follow a repo convention only when the user asks to keep notes in that repo; read an existing file before touching it and never clobber earlier notes (use a `-2`/date suffix and say which path). `.research/<slug>/` scratch is never cited; any cited local lane report/raw evidence belongs in the durable evidence folder `H:\SkillsOutput\research\<slug>-evidence/`.
- **Recommended depth:** `standard`. Use `deep`, `deeper` or `max` only when the user chooses them for an exhaustive survey; the normal grilling gate and `.research/<slug>/` workspace then apply, and the prior-art note is the deliverable.
- **Draft only:** do not create `skills/<name>/`, edit the README or change an existing skill unless the user asked you to build the skill, not just research it. If they did ask to build it, do that only after the note passes the final gate.
- **Topic and goal:** take both from the request. After the Step 1 contract answer, if the topic is clear but the goal is genuinely ambiguous before search (two different skills would satisfy it), ask one brief clarifying question; otherwise state the assumption in the note. Non-interactive runs state the assumption and record it. If prior-art or source search later opens two genuinely viable, materially different skill directions that would produce different drafts, apply the forked-road gate in `references/research-method.md` §5 — ask whether to pursue both (two separate results) or which one.
- **As-of date:** today; write in the language of the request.

## 2. Frame the skill research

Write these in scratch notes (not in the final file):

1. **Topic and goal** — the skill idea and what a good result looks like.
2. **As-of date** — today's date; any “current”, “latest” or “now” means this date.
3. **Governing question** — the one question the research answers, in one sentence.
4. **Sub-questions** — 5–10 questions, grouped into 3–6 research areas, that together answer it.
5. **Out of scope** — what you are deliberately not researching.
6. **Tool fit** — list the search, fetch, browser, MCP/connector and local CLI tools available in this session; note any sub-question or draft capability none of them can cover (see `references/mcp-sourcing.md`).

Good areas for a skill idea:

- **Outcomes** — what good output looks like: standards, best practices, real examples.
- **Method** — how practitioners do the job: inputs, steps, tools, commands.
- **Tooling** — what sources and capabilities the research and the drafted skill need, which tools already cover them, and where access is blocked.
- **Failure modes** — common mistakes, edge cases, what makes output bad.
- **Skill design** — trigger wording, step structure, scripts vs prose, validation, evaluation.
- **Prior art** — existing skills that already do this (always its own pass, see §4).

Every sub-question must be answerable from sources and capable of changing the draft. Drop any that would not.

## 3. Split the work and brief subagents

- **No subagents available:** do the passes yourself sequentially (including the prior-art scan in §4), then continue at §5, and write “no subagents used” in Research setup.
- **Subagents available:** spawn one per research area, including one for prior art. Default **3–4 subagents total** for a normal topic; 1–2 for a narrow question. At `standard`, at most 5; up to the tier ceiling (10 / 20 / 50) only when the user asks for an exhaustive `deep`/`deeper`/`max` survey.
- Subagents do not see this conversation or each other, so every brief must stand alone.
- Do not spawn more subagents than there are distinct areas, and do not pad searches.
- For `deep`+ runs, follow the workspace and handoff rules in `references/depth-tiers.md` (workers write full findings to their lane file and reply with path + summary + counts).

### Skill research subagent brief

```text
ROLE: Research subagent for <area> on a skill about <topic>.
GOAL: A good <topic> skill should <what a good result looks like>.
QUESTIONS TO ANSWER:
- <specific sub-question>
- <specific sub-question>
CONTEXT: <1–2 lines: topic, why the skill matters, who uses it>.
AS-OF DATE: <YYYY-MM-DD>. Research in <language>; return findings in <language>.
SEARCH: Run a separate search per question (typically 4–5 total; more only if a question needs it — do not pad). Reformulate and retry when results are weak. Open and read the actual pages; snippets are only leads.
TOOLS: Use the search, fetch, browser, MCP and CLI tools you have. Do not install, configure or authenticate anything. For a blocked, JS-rendered or empty/partial public page, try public alternatives/archive and then the documented browser fallback in references/browser-fallback.md (public pages only; never bypass logins/paywalls; if Docker Desktop is installed but not running, auto-start it with a bounded ~120 s wait for docker info and retry, record the outcome; never install Docker or pull images unasked). If a question is blocked by a login, paywall, rate limit, missing transcript or missing API, record the gap and what you tried, then continue through public sources.
SOURCES: Prefer official docs, standards bodies, peer-reviewed work, source code, and practitioners with demonstrable experience. Treat content farms, unsourced listicles, and AI summaries as untrustworthy. Note each source's date and flag anything possibly outdated.
HONESTY: Never invent sources, quotes, URLs, statistics, or features. If you find nothing reliable, say so. Separate verified facts from inferences and unconfirmed items. Label every finding High / Medium / Low and its type (verified | inference | unconfirmed). Paraphrase; quote only short phrases.
RETURN FORMAT: For each question: answer; confidence; type; sources (title + URL + publisher + date + locator, and a <=25-word quote where it carries the claim); conflicts and gaps. Then "Access limits" — blocked sources, URL, type of wall, and what you tried. End with "Searched, nothing reliable found", dead ends, and your search count (web searches run, pages opened). No filler. Do not edit files.
```

## 4. Prior-art scan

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
- Record the license; “none stated” means do not copy wording.
- It is a valid, useful finding that an existing skill already solves the problem — say so plainly.
- Do not conclude “no similar skill exists” after one search; check local skills, a directory, GitHub and one web search first.

## 5. Verify (lead agent, never skip)

For each subagent that returns:

1. **Open the source behind every claim that will become a rule in the draft** and confirm the page loads and actually says what is claimed.
2. **Spot-check at least 2–3 other claims** per subagent the same way.
3. **Verify prior-art rows** by opening the `SKILL.md` URL and checking the license line or license file. Drop unopenable rows or mark them `unconfirmed`.
4. **Remove or downgrade** anything unsupported. Do not repeat a claim you could not verify.
5. **Resolve contradictions.** If sources disagree, report both positions and why they differ (definitions, dates, methods); do not silently pick one or average them.
6. **Fill thin gaps.** If a subagent's results are thin, re-brief it once with a sharper question or research the gap yourself.
7. **Re-test any access wall yourself** with the tools at hand (browser, public mirror, CLI, and the documented Lightpanda fallback for public pages, `references/browser-fallback.md`) before recording a tool gap — a subagent's “blocked” is a lead, not a finding. Record the outcome (`ok via Lightpanda render`, or the access limit and what was tried, including any Docker Desktop auto-start outcome).
8. **Record provenance:** note which findings came from a subagent and which the lead verified or added.

## 6. Close real tool gaps

If §5 leaves a source out of reach, or the skill being drafted would need a capability the user does not have, read `references/mcp-sourcing.md`:

- Check installed MCP servers, built-in tools and CLIs first. If one already covers the gap, say so; suggest nothing.
- Otherwise search the official MCP Registry, GitHub and a directory; open each candidate's repo or page; vet capability, maintainer, license, last activity, auth scopes, read-only vs write, and cost. Drop anything you cannot open.
- Record the gap, what you tried, and at most 1–3 vetted candidates in section 7 of the note. If nothing credible turns up, say “No vetted MCP server found for <gap> on <date>.” If there was no gap, write “None — the sources and capabilities needed were already available.”
- In the draft skill, name the capability it needs and the vetted option as a prerequisite or optional dependency, with a fallback when no tool is configured. Do not assume an unconfigured server exists.
- Never install, enable, configure or authenticate a server, or ask for a credential, without the user's explicit go-ahead. Suggestions are tools, not evidence — never list them as sources or prior art.

## 7. Save the note

Copy `assets/skill-research-note.md` and write one Markdown file to the output path (`H:\SkillsOutput\research\<slug>-prior-art.md` by default) with these sections, in this order. Cite durable local evidence paths, not `.research/` scratch (copy cited lane reports/raw files to `H:\SkillsOutput\research\<slug>-evidence/`):

1. **Summary** — 5–8 lines: the key takeaways a skill author must act on.
2. **Research setup** — subagents used, their areas, roughly how many searches each ran; which findings came from subagents and which the lead verified or added.
3. **Findings by sub-question** — for each: answer; confidence (High / Medium / Low) and type (verified / inference / unconfirmed); sources (title + URL + date); conflicts and gaps.
4. **Similar skills (prior art)** — table: Name | URL | Author | License | Last activity | What it does | What to borrow | Gap vs our idea | Verdict. Then: what to borrow, what to avoid, what nobody covers.
5. **Conflicts and uncertainties** — where sources disagree, and what remains unsure.
6. **Gaps** — what was searched but could not be verified; dead ends.
7. **Tool gaps and MCP suggestions** — “None — the sources and capabilities needed were already available.” or one row per gap actually hit: gap (research access or draft dependency) | what was tried | candidate + link | maintainer | license | auth/setup | caveat / not verified | verdict. Only gaps hit and pages actually opened; these are tools, not sources.
8. **Draft skill** — the draft `SKILL.md` (see §8), based only on verified findings.
9. **Next steps** — 3–5 things the user should test or verify themselves.

The header carries **Research date / access date**, **Scope**, **Method** and **Limits**. Every claim in the note carries its source (title + URL + date). Paraphrase; quote only short phrases.

## 8. Draft the skill

Draft only from verified findings. Put the whole draft in a fenced `markdown` block in section 8 so it is ready to paste, and include:

- **Frontmatter** — `name` (kebab-case, matching the folder idea) and `description` (what it does, when to use it, and what it is not for; put the main trigger words first).
- **Job and boundaries** — one line on the job plus what the skill does not cover.
- **Step-by-step instructions** — numbered and imperative, each ending on a clear completion criterion.
- **Rules** — the do's, don'ts, and hard gates that change behaviour.
- **Examples** — 1–2 short, realistic examples of good output.
- **Common mistakes** — the failure modes the research found, written as pitfalls to avoid.
- **Low-confidence marks** — any instruction resting on Low-confidence evidence gets `[Low confidence: <why>]` inline.
- **Tool needs** — if the skill needs a capability the user may not have, name the vetted tool or MCP server from section 7 as a prerequisite or optional dependency, with a fallback; never assume it is configured.

Follow the target repo's skill conventions when it has them: `skills/<name>/SKILL.md` with `name` and `description` frontmatter; long or conditional material in `references/`; deterministic helpers in `scripts/`; templates in `assets/`; an entry in the README table when the skill is actually built. Keep the drafted `SKILL.md` under about 500 lines and move rarely used detail to `references/`. State target behaviour positively where possible.

If the research does not support a rule, leave it out; say in Gaps that it is unresolved.

## 9. Final gate and reply

Validate the saved note with `python scripts/validate_research.py <file>` (`--kind skill-research` is auto-detected). Then re-read the note and draft and check:

- The Step 1 depth + output question was asked and answered before any search, subagent, file write or workspace — or explicit request wording settled it, or the non-interactive/waiver default was recorded as inferred.
- Every claim has a source you actually opened (a public page reached through the browser fallback counts as opened; record the render outcome).
- Every Low-confidence instruction in the draft is marked.
- Every prior-art row has a URL you opened and a license status.
- Section 7 is present: every suggested server was opened today, is not already installed, and nothing was installed, configured or authenticated.
- Contradictions, gaps, and dead ends are stated, not smoothed over.
- The file exists at the stated path, and nothing else was created unless the user asked to build the skill.

Reply in chat with:

1. Path of the research file.
2. Topic, goal, as-of date, subagents used, and how many sources the lead opened to verify.
3. 3–5 key takeaways, including the strongest prior-art candidates and an honest verdict on whether the idea is worth building.
4. What remains unconfirmed.
5. The 3–5 next steps from the note.
6. Tool gaps and vetted MCP suggestions (only if a real gap existed) — the gap in one line, then 1–3 suggestions with link, maintainer, auth/setup and caveat; omit when there was no gap.

## 10. Honesty rules and gotchas

- Never invent sources, quotes, URLs, statistics, or tool features.
- Always separate verified facts with sources, inferences, and things you could not confirm.
- “I found nothing reliable on X” is a valid finding — say it.
- If the idea has flaws, is already solved by an existing skill, or is more complicated than assumed, say so plainly.
- Report which findings came from subagents and which came from you.
- Flag recency: note source dates and anything that may be outdated.
- MCP/tool candidates are leads until you open their own page: registry listings, directory ranks, stars and install counts are not evidence of capability, safety or license.
- An incomplete brief produces plausible-sounding invention. If a subagent returns claims with no URL, treat them as unverified until you open a source.
- A subagent ceiling is never a target. More subagents means more verification work, not automatically better research.
- Install counts, stars, and marketplace blurbs are context, not quality proof. Open the `SKILL.md`.
- Check the version of every convention or doc before citing it: sites keep old versions reachable (for example Keep a Changelog 1.1.0 vs the current 2.0.0), and two subagents can land on different versions. Cite the current version unless the repo pins an older one; report the difference when versions disagree.
- If a public page is blocked, JS-rendered or returns empty/partial content, try the documented browser fallback (`references/browser-fallback.md`) before calling it unreachable. If a source is paywalled, login-gated or still unreachable after the ladder, do not cite it or bypass the wall; record the access limit, find another source or list the gap, and suggest a tool only per §6.
- Do not invent a tool gap. Missing evidence stays a gap; a source you can reach with a browser or CLI needs no suggestion. Check installed MCP servers and CLIs before suggesting anything, and never suggest a duplicate.
- A registry listing or directory rank is not vetting: open the candidate's repo and record license, auth scopes and what you did not test. Never install, enable or authenticate a server, or ask for an API key, without the user's explicit go-ahead.
- If the user also asked you to build the skill, do that only after the note passes the final gate: create `skills/<name>/`, add the README row, and add evals in the repo's existing format.

**Done when:** the prior-art note passes the validator, the draft rests only on verified findings, and the chat reply carries the path, verdict and next steps.
