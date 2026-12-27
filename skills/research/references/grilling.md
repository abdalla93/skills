# Grilling the brief — decision tree, rounds and confirmation gate

Read this before any `deep`, `deeper` or `max` run — **after** Step 1's mandatory contract question has confirmed the depth tier and output shape/delivery (`output-contracts.md` §1). Grilling settles the rest of the research brief with the user before the tier's budget is spent. It adapts Matt Pocock's `grill-me` / `grilling` interview: map the decisions as a design tree, ask the whole **frontier** in rounds, give a recommended answer for every question, look up facts yourself, and act only after the user confirms the shared decision sheet.

Every tier — including `quick`, `light` and `standard` — starts with the Step 1 contract question (depth tier + output shape/delivery with a recommended default; wait for the answer before any search, subagent, file write or workspace). `quick`, `light` and `standard` stop there and research, with no further format interrogation (explicit depth/output wording in the request counts as the answer; non-interactive runs fall back to the recommended default and record it as inferred). `deep`, `deeper` and `max` then grill the remaining brief as below once tier + output are confirmed. The mid-research forked-road gate in `research-method.md` §5 applies at every tier regardless.

## Contents

1. The research decision tree
2. Rounds and the frontier
3. Facts are yours; decisions are the user's
4. Confirmation gate
5. Record the outcome
6. Skip, waiver and non-interactive fallback
7. Refresh runs
8. Worked round and decision sheet
9. Anti-patterns

## 1. The research decision tree

Map every material decision about the research as a tree: each decision branches into the decisions that hang off it. Typical branches — use only those that matter for this topic:

| Branch | Decisions to settle |
| --- | --- |
| Purpose | Decision or understanding served; reader; what they will do with the answer |
| Question | Governing question in one sentence; what would change the answer |
| Scope | In/out of scope; time window, geography, population, product versions; explicit exclusions |
| Sub-questions | 3–10 questions in 2–6 areas; must-answer vs nice-to-know; stopping bar |
| Evidence | Source lanes (primary, academic, community, video, regional/non-English, counter-evidence); evidence bar; source types to exclude; criteria and options for a memo or plan |
| Budget | Confirmed tier (`deep`/`deeper`/`max`, from Step 1); whether the tier's wave ceilings, subagent cap, team search cap and cost risk fit the brief; budget-card refinements. For `max`: the mandatory wave-1 research-subagent count question |
| Deliverable | Confirmed shape/delivery/layering (from Step 1); path, length, language; plan/memo fields if any |
| Constraints | Deadlines, access limits, user files, available tools/MCP, privacy limits |

**`max` mandatory subagent-count question:** every `max` run asks the user how many research subagents to use for wave 1 as a frontier question — ceiling 30, recommended 5–10 — for example: “❓ **Qn** — **Wave-1 research subagents**: How many research subagents should wave 1 run? Ceiling 30; recommended 5–10. ➡️ 8”. This is mandatory for `max` even though grilling otherwise avoids asking what the skill can default. Explicit wording in the request or a prior answer naming the number counts as the answer; a waived or non-interactive run records the recommended default as an assumption. Record the answer in the decision sheet (`Budget`) and `run.json` `budget.subagents_requested`; the confirmed number is the user's authorised wave-1 research-subagent budget (`depth-tiers.md` §2 — the fan-out gate, per-worker search caps and search reserve still apply).

**Tier and output shape/delivery were already chosen in Step 1's contract question** (from explicit request wording, the user's reply, or a recorded non-interactive default) — do not re-ask them unless a new answer genuinely changes them; confirm them in the decision sheet and settle the rest of the brief. Ask only decisions that would change the research scope, evidence bar or deliverable, plus the mandatory `max` subagent-count question. Settle trivial choices with your recommended default and list them in the decision sheet as defaults — do not inflate the frontier.

## 2. Rounds and the frontier

The **frontier** is every decision whose prerequisites are settled: the questions you can ask _now_ without guessing at answers you have not heard yet. Work the tree in rounds:

1. Check the request, local files, existing notes/ledgers and available tools for facts the frontier depends on (see §3).
2. Ask the **whole frontier in one message**, numbered continuously across rounds (Q1, Q2, …). Each question gets a short title, a body with options where useful, and your recommended answer. Word the question so "yes" accepts the recommendation.
3. Wait for the user's answers. Never continue past an unanswered round, start research or assume an answer while waiting.
4. Apply the answers, recompute the frontier and ask the next round. A question whose answer depends on another question still open in the current round belongs to a _later_ round, not this one.
5. Repeat until the frontier is empty.

Round format:

```text
❓ **Q1** — **<question title>**: <question body; options where useful>

➡️ <recommended answer>

---

❓ **Q2** — **<question title>**: <question body>

➡️ <recommended answer>
```

- **Only material questions.** If a decision does not change what is researched or delivered, settle it with a recommended default and list it in the decision sheet; don't ask.
- **No drip.** The whole frontier goes in one round — never one question per message. An ordinary research grill is 1–3 rounds of a handful of questions. If the tree keeps growing, propose narrowing the research scope (a smaller first brief) rather than interviewing indefinitely.
- **No re-asking.** Treat answered questions as settled; if the user revises an earlier answer, update the tree and recompute the frontier from there.
- **"I don't know" is an answer.** Record it as an open item, an assumption with a recommended default, or a research sub-question. **"Your call" / "use your recommendations"** adopts your recommendations for those questions and leaves the rest of the frontier open; it is not a go-ahead for research.
- **The user owns scope.** They can push back, revise, skip a branch or end the grilling; record what changed.

## 3. Facts are yours; decisions are the user's

- **Look it up before asking.** If a frontier question needs a fact from the environment (files, repo, existing note/ledger, installed tools) or a quick public lookup, get it yourself. Never ask the user for a fact you can check. Count any web search against the tier's team search cap; deeper fact-finding belongs in the research itself as a sub-question.
- **Do not block the round on a slow lookup.** Ask the rest of the frontier now; questions that depend on the lookup wait for a later round.
- **Decisions go to the user.** Once a decision is on the frontier, ask it and wait. Do not guess and proceed mid-grill.
- **Never ask what the research will find.** "Which option is better?", "What will the data show?", "Is X true?" are empirical questions: they belong in the research brief as sub-questions, not to the user. If a frontier question can only be answered by seeing evidence, don't ask it — record it as a research sub-question or open item and carry it into the brief.
- **Read-only.** Grilling inspects and asks; it does not install, authenticate, message, buy or edit anything.

## 4. Confirmation gate

When the frontier is empty, close the grill in two moves:

1. **Restate the decision sheet** as one message: every question with its chosen answer, flagged open items and assumptions, then the resulting brief — governing question, purpose/reader, sub-questions and areas, out-of-scope, source lanes, stopping bar, proposed tier with the budget line for `deeper`/`max` (`tier · wave ceilings · research-subagent cap · team search cap · output shape/path · cost risk`; for `max` the research-subagent cap is the confirmed wave-1 count), output contract and path, as-of date.
2. **Wait for an explicit go-ahead token** — a standalone "confirmed", "go", "proceed", "research it" or equivalent. A per-question answer (for example "Q3 yes" or "Q2a") answers only its question and never starts the research.

Only after the token: proceed to frame the question, write the decision sheet into the workspace (file runs) and launch research. If the user changes an answer while confirming, update the sheet; if the change opens new frontier questions, ask that round and re-confirm the updated sheet.

**`max`:** proposing `max` in the decision sheet and receiving the go-ahead token counts as the explicit trigger/confirmation `max` requires; never move to `max` without it. The decision sheet for `max` must include the answered wave-1 research-subagent count question (unless waived/non-interactive, where the recommended default is recorded as assumed).

**Mid-research forks:** grilling settles the brief; it cannot pre-answer forks that only evidence reveals. If search later opens two genuinely viable, materially different roads that would lead to different results, stop and ask the user whether to follow both (two separate results) or which road to take — a fresh confirmation for that fork. Record the question and choice in `plan.md`/`run.json` (`forks`) and the method note, and see `research-method.md` §5 for what is (and is not) a fork. A grilling waiver settles the brief only; the fork gate still applies unless the user explicitly waived all further questions or the run is non-interactive.

## 5. Record the outcome

- **File runs (`deep`+ default):** create `.research/<slug>/` only after the gate (or the recorded waiver/skip/unavailable path). `plan.md` starts with `## Decision sheet` — every question, chosen answer, open items and assumptions — then the contract, governing question, sub-questions, lanes and stop conditions. Add `"skill_version"` (read from `SKILL.md` `metadata.version` on disk) and a `grilling` object to `run.json` with `status` (`confirmed` | `waived` | `skipped` | `unavailable`), `rounds`, `questions`, `confirmed` (`YYYY-MM-DD` or empty) and `notes`. For `max`, also record the confirmed wave-1 subagent count in `run.json` `budget.subagents_requested` (the recommended default, noted as assumed, when waived/non-interactive).
- **Method note** (all `deep`+ deliveries, including chat-only): one line, for example:
  - `grilling: 2 rounds, 7 questions | confirmed 2026-12-26`
  - `grilling: skipped — brief fully specified`
  - `grilling: waived by user`
  - `grilling: unavailable — 5 self-answered assumptions recorded`
- **Chat-only (`deep`+ override):** the decision sheet stays in the conversation; no workspace or file is created. Never imply a file exists.
- **Counts are real:** report the rounds and questions actually asked; an assumption-filled self-grill is `unavailable`, not `confirmed`.

## 6. Skip, waiver and non-interactive fallback

- **Frontier empty from the start:** if the request or earlier conversation already settles every material decision — including explicit depth and output wording (which counts as the Step 1 answer) and, for `max`, the wave-1 subagent count — and clearly authorises the research, skip rounds and the separate gate (the request itself is the go-ahead), record `grilling: skipped — brief fully specified`, and proceed with defaults listed in `plan.md` / the method note. A `max` request that names no subagent count still asks the mandatory wave-1 subagent-count question (unless questions are waived or the run is non-interactive).
- **User waives grilling:** "no questions", "skip the grilling", "just research it", "use your judgment" → do not ask rounds. For Step 1, take the recommended tier + output shape/delivery and record the contract as inferred (waived); then infer the brief (for `max`, take the recommended 5–10 wave-1 subagent default and record it as assumed), state the assumptions in the decision sheet (`plan.md` / chat), record `grilling: waived by user`, and proceed. If the waiver comes mid-grill ("enough — use your recommendations and go"), fill the remaining open decisions with your recommendations, label them as assumed, record the outcome and proceed; the user's explicit go-ahead covers the sheet you then show.
- **Non-interactive / single-shot run:** when the run cannot receive another user turn (automated or single-shot harness, background job, tool-triggered task), do not stall. Step 1 first takes the recommended depth tier + output shape/delivery and records the contract as inferred; then run a **self-grill**: walk the same tree, answer each frontier question with your recommended default (for `max`, the recommended wave-1 subagent count, recorded in `budget.subagents_requested`), label every assumed decision, record `grilling: unavailable — N self-answered assumptions recorded`, put the decision sheet in `plan.md` / the method note and proceed. Never claim this in an interactive chat to avoid asking.
- **No subagents needed:** grilling is between lead and user; the lead counts any lookup against the tier cap.

## 7. Refresh runs

Updating an existing note or plan reuses its confirmed brief. Read the note, ledger and existing decision sheet first; grill only the delta (what changed, new scope or sources), recompute the frontier from the delta, confirm the updated sheet and record `grilling: reused existing brief + delta confirmed YYYY-MM-DD`.

## 8. Worked round and decision sheet (illustrative)

Request: "Go deeper on whether we should self-host Postgres or use a managed service, include Reddit and YouTube, and make me a plan."

**Step 1 (before grilling):** the request itself states the depth (`deeper`) and the output (a plan, i.e. note + plan files + short chat answer), so that explicit wording counts as the Step 1 answer — no separate contract question is needed. Grilling starts once the contract is settled.

**Round 1 — the whole frontier is about purpose, criteria and scope; lanes and budget depend on those, so they wait.**

❓ **Q1** — **Decision and reader**: Is this for a six-person engineering team choosing a production primary database for a new product, with the CTO as reader? ➡️ Yes — engineers build from it; the CTO approves cost and risk.

❓ **Q2** — **Criteria**: Should the recommendation weigh three-year total cost and operational burden above peak scale? ➡️ Yes — cost and ops burden first; scalability only has to clear the product's 12-month forecast.

❓ **Q3** — **Scope**: Should we compare self-hosted Postgres on a VM with managed Postgres providers, and exclude Kubernetes operators? ➡️ Yes — exclude Kubernetes; include the major managed Postgres providers.

(Wait for answers. If scope or criteria change, the frontier changes and a second round follows; anything already fixed by the request or settled by default appears in the decision sheet without a question.)

**Decision sheet (after the frontier is empty — wait for "confirmed" / "go")**

| Q | Decision | Answer |
| --- | --- | --- |
| Q1 | Decision and reader | Six-engineer team, CTO approves; production primary DB for a new product |
| Q2 | Criteria | Three-year cost and ops burden first; scalability to 12 months |
| Q3 | Scope | Self-hosted Postgres on a VM vs managed Postgres; no Kubernetes operators |
| Q4 | Lanes (from request; not asked) | Primary docs + Reddit + YouTube + counter-evidence |
| Q5 | Tier and budget (Step 1, from request; not asked) | `deeper` · wave 1 ≤12, wave 2 ≤8 · ≤20 agents · ≤100 searches · note + plan files · cost risk: high |
| Q6 | Deliverables (Step 1, from request; not asked) | `research/postgres-hosting.md` + `research/postgres-hosting-plan.md`; short chat answer |

Governing question: … · Out of scope: … · Stopping bar: … · As of: 2026-12-26
Open items: none.

## 9. Anti-patterns

- Skipping the Step 1 depth + output question (or starting searches, subagents, files or a workspace before its answer or recorded non-interactive/waiver fallback), or re-asking it when the request or the user's answer already settled it.
- Drip-feeding one question per message, or asking a question whose prerequisite is still open.
- Asking the user for facts you can look up, or asking them to predict what the research will find.
- Starting searches, subagents, files or a workspace before the grilling confirmation token (or recorded waiver/skip/unavailable path).
- Skipping the decision sheet, or treating a per-question answer as the go-ahead.
- Re-asking settled decisions; ignoring a revision or a waiver; grinding on decisions that do not change the research.
- Skipping the mandatory `max` wave-1 research-subagent count question when the request or an earlier answer does not name the number and questions are not waived/non-interactive, or starting `max` without recording the answer in the decision sheet and `run.json` `budget.subagents_requested`.
- Silently taking one side of a mid-research fork, blending both, or researching both without asking; treating a source conflict as a fork; or claiming the fork gate was unavailable/waived in an interactive chat to avoid asking.
- Claiming `confirmed` for a self-grill, or `unavailable` in an interactive chat to dodge asking.

**Done when:** the Step 1 depth + output contract is confirmed (explicit wording, user answer, or recorded inferred fallback), the frontier is empty, the decision sheet is restated (or skip/waiver/non-interactive status recorded), an explicit go-ahead token was received unless a skip/waiver/unavailable path applied, and the outcome is recorded in `plan.md` and the method note.
