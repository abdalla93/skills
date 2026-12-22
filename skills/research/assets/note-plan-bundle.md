# Note + plan bundle — assembly guide

Use when the user wants research **and** a plan derived from it. Write two files from the same evidence; do not duplicate a second independent research pass.

## Files

1. `research/{{slug}}.md` — full research note from `assets/research-note.md` (short answer, findings, conflicts, gaps, evidence ledger, sources, method).
2. `research/{{slug}}-plan.md` — action plan from `assets/action-plan.md`, with:
   - `**Evidence base:** [research/{{slug}}.md]({{slug}}.md)` plus the key source(s) `[1]`
   - steps whose assumptions trace to the note's ledger and gaps.

## Shared chat reply

- One standalone short answer (≤150 words) covering the bottom line, the biggest caveat and what the plan does first.
- Both paths.
- Headline uncertainty or open decision.
- No contradictory wording between the two files; the plan's assumptions must name any claim that is still `inference` or `unconfirmed`.

## Refresh

If updating an existing bundle, keep stable claim IDs and step numbers where possible; record a `## What changed` section in the note and update dependent steps in the plan.
