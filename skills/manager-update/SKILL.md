---
name: manager-update
description: Write the 2-3 sentence update the user sends their manager about what this session did. Use when the user asks for a manager update, an update to send their manager, or a summary of this session for their manager, or invokes @manager-update.
---

# Manager update

Write one ready-to-paste update telling the user's manager what this session accomplished. The user pastes it into a message to their manager, so write a status update about the work, not a process log. The default reader is the user's direct manager: they know the project, not the technical detail.

## Steps

1. Establish what this session actually did. Start from the conversation. When the session is long or compacted, or a claim is uncertain, check the workspace: `git status --short`, `git diff --stat`, and recent commits for what changed; rely on check results you actually saw run. Done when every fact you plan to use is backed by the conversation, a diff or commit, or an observed result — and anything unfinished, unverified, or failed is known as such.

2. Pick what the manager needs to know. A manager wants to know what changed for users or the business, whether it can be trusted, and whether anything needs their attention. After a research or investigation session, the outcome is what is now known or decided and what it means for the work. For each outcome, ask "so what?" until you reach something a manager cares about: a customer, revenue, time saved, risk reduced, a decision unblocked. Done when you have the outcome, that consequence, and — only if real — what was verified or what remains open.

3. Write the update. Reply with only the heading `Manager update:` followed by 2-3 sentences in one paragraph, ready to paste. Read `references/examples.md` for calibration before writing. Default sentence jobs:
   - Sentence 1: what changed and why it matters.
   - Sentence 2: how we know it works (what was checked, any real numbers), or what is still open.
   - Sentence 3, only if needed: what is next, or the ask.

   Two sentences is often enough. Done when the reply contains nothing besides the update.

## Rules

- Lead with the outcome, then why it matters.
- Write in plain language for a manager who does not follow the technical details. Leave out file names, function names, branch names, tool names, and library names.
- Describe what changed, not how it was produced. Report results, not activities: "discussed X" or "started Y" is not an outcome unless it produced a decision or a change.
- Name a feature or component only where it helps the reader place the work.
- Match the verb to the real stage: implemented, tested, merged, deployed, or live for users. Say "customers can now..." only when it is actually released; otherwise say it is ready for review, or built but not yet released.
- Claim only what is done and verified. Use "verified", "checked", or "passing" only for checks whose result you saw in this session; say "fully tested" or "production ready" only when that is literally true. State checks that were not run or that failed just as plainly.
- When something failed, slipped, or is blocked, lead with that fact and what happens next. Put a caveat beside the claim it qualifies, not after a positive sentence.
- Use concrete facts you actually observed — counts, dates, scope, before-and-after behaviour. Never invent a metric or turn an estimate into a fact.
- Make the wording exactly as good as the work is. Strip hype and filler ("successfully", "seamless", "robust", "major", "various", hedging) unless literally true; a small fix is described as a small fix.
- State an ask only when the manager needs to decide, approve, unblock, or know something: what is needed, from whom, and by when if known. A risk, decision, or follow-up earns a mention only when the manager should know about it; most updates have none.
- If the session has not produced anything yet, say what is in progress and the next step.

## Self-check

Before replying, reread the draft against these questions and fix any failure:

1. Would a manager reading only sentence 1 know whether to care?
2. Is every file name, function name, branch name, tool name, and piece of process narration gone?
3. Is every claim backed by what you saw in this session — with failed, skipped, or unverified checks stated, and no invented numbers?
4. Is every sentence doing a job, with filler, hype, and hedging removed — and is the wording no stronger than the work?
5. Is the reply only the heading and 2-3 sentences (4-5 for a final update)?

## Longer updates

When the user asks for a final or overall update covering a whole piece of work, write 4-5 sentences under `Manager update (final):` instead: what the work delivered, why it matters, what was verified, and any remaining risk or follow-up.
