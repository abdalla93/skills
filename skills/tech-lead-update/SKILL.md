---
name: tech-lead-update
description: Write the short update the user sends their tech lead about what this session did. Use when the user asks for a tech lead update or TL update, an update to send their tech lead, a summary of this session for their tech lead, or invokes @tech-lead-update.
---

# Tech lead update

Write one ready-to-paste update telling the user's tech lead what this session accomplished. The user pastes it into a message to their tech lead, so write a status update about the work, not a process log. The default reader is the user's tech lead: a senior engineer who knows the codebase and owns its technical direction, but did not watch this session. They care about what changed and where, whether it is sound and verified, what it affects or could break, and what they need to decide or review.

## Steps

1. Establish what this session actually did. Start from the conversation. When the session is long or compacted, or a claim is uncertain, check the workspace: `git status --short`, `git diff --stat`, `git diff`, and recent commits for what changed; rely on check results you actually saw run. Done when every fact you plan to use is backed by the conversation, a diff or commit, or an observed result — and anything unfinished, unverified, or failed is known as such.

2. Pick what the tech lead needs to know. A tech lead wants to know what changed in the code or design and where, how it was verified, what it affects or could break, and what needs their decision, review, or follow-up. After a research or investigation session, the outcome is the root cause or decision now known, the evidence for it, the options and their tradeoffs, and what it implies for the work. For each outcome, ask "so what?" until you reach something a tech lead cares about: a contract other teams depend on, a design choice that is hard to reverse, a risk that could surface in production, a system that got simpler or safer to change. Done when you have the outcome, its technical consequence, and — only if real — what was verified or what remains open.

3. Write the update. Reply with only the heading `Tech lead update:` followed by 2-3 sentences in one paragraph, ready to paste. Read `references/examples.md` for calibration before writing. Default sentence jobs:
   - Sentence 1: what changed, where it lives, and why it matters technically.
   - Sentence 2: how we know it works (what was checked, real numbers), what it affects, or what is still open.
   - Sentence 3, only if needed: what is next, or the decision, review, or unblock the tech lead needs to give.

   Two sentences is often enough. Done when the reply contains nothing besides the update.

## Rules

- Lead with the outcome, then why it matters technically.
- Name the real thing: modules, services, endpoints, tables, flags, migrations, or file paths may appear where they help a tech lead place the change and judge its risk. For a technical reader, the specific component name is often clearer than a generic description. Leave out incidental detail (test file names, generated files, command logs) and anything that narrates how the work was produced (worktrees, subagents, tool names, branch names). A PR number or link is welcome when it locates the change the tech lead is asked to review.
- Describe what changed, not how it was produced. Report results, not activities: "discussed X" or "started Y" is not an outcome unless it produced a decision or a change.
- Match the verb to the real stage: implemented, tested, merged, deployed, or live for users. Say "customers can now..." only when it is actually released; otherwise say it is ready for review, merged but not deployed, behind a flag, or built but not yet released, and say what remains if it matters.
- Claim only what is done and verified. Use "verified", "checked", or "passing" only for checks whose result you saw in this session; say "fully tested" or "production ready" only when that is literally true. State checks that were not run or that failed just as plainly, and say what a check covered when it matters (unit tests, a specific environment, a benchmark).
- When something failed, slipped, or is blocked, lead with that fact and what happens next. Put a caveat beside the claim it qualifies, not after a positive sentence.
- Use concrete facts you actually observed — counts, dates, scope, before-and-after behaviour, latency or memory numbers. Never invent a metric or turn an estimate into a fact.
- Make the wording exactly as good as the work is. Strip hype and filler ("successfully", "seamless", "robust", "major", "various", hedging) unless literally true; a small fix is described as a small fix.
- State an ask only when the tech lead needs to decide, approve, review, unblock, or know something: what is needed, from whom, and by when if known. Call out breaking changes, migrations, and rollout steps the tech lead must know about; most updates need no ask beyond a review.
- If the session has not produced anything yet, say what is in progress and the next step.

## Self-check

Before replying, reread the draft against these questions and fix any failure:

1. Would a tech lead reading only sentence 1 know whether to care?
2. Is every technical detail either needed to place the change or judge its risk, with no incidental file names, command logs, branch names, tool names, or process narration?
3. Is every claim backed by what you saw in this session — with failed, skipped, or unverified checks stated, and no invented numbers?
4. Is every sentence doing a job, with filler, hype, and hedging removed — and is the wording no stronger than the work?
5. Is the reply only the heading and 2-3 sentences (4-5 for a final update)?

## Longer updates

When the user asks for a final or overall update covering a whole piece of work, write 4-5 sentences under `Tech lead update (final):` instead: what the work delivered, why it matters technically, what was verified, and any remaining risk, follow-up, or rollout step.
