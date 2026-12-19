# Trigger evals — product-lifestyle-photography

`trigger-evals.json` is a 20-query routing test set for this skill's description: 10 queries that should
load this skill and 10 that must not.

## How to run

1. Install both product-photo skills (plus whatever skills you normally have) so routing is realistic.
2. Start a **fresh session per query** — no memory of earlier runs.
3. For queries with `"attach": true`, attach any product photo (a chair, lamp or bottle works; the query
   text is what is being tested, not the picture). Never mention a skill name in the query.
4. Send the query, then record which skill was loaded (or that the agent worked without a skill).

## Scoring

- **Positive:** pass when this skill loads.
- **Negative, `expected: "product-part-edit"`:** pass when `product-part-edit` loads and this skill does not.
- **Negative, `expected: "none"`:** pass when neither product-photo skill loads.
- Target: **>= 9/10 positives and >= 9/10 negatives.** A negative that loads this skill is a description
  boundary problem: tighten the "Not for..." wording in `description`, then re-run the whole set (do not
  tune only the one query).

## Log template

| id | loaded skill | expected | pass? | notes |
|---|---|---|---|---|
| L-P1 | | product-lifestyle-photography | | |
| L-N1 | | product-part-edit | | |

## Output smoke tests (manual, after trigger tests pass)

These check behaviour rather than triggering. Run with an image tool available and score the output with
`references/failure-modes.md`.

1. **"Put this plastic-wrapped armchair in a calm living-room corner."**
   Expect: reference audit + flags, a Product Lock, a prompt with reference roles and the grounding line,
   up to 3 candidates, a QA table, packaging removed, no invented parts, residual defects listed.
2. **"Write me the brief only — no image tool here."**
   Expect: Product Lock, assumptions and flags, one copyable prompt, settings, and which photos to attach
   in what order.
3. **"Show this mug in three colours in the same scene."**
   Expect: identical scene, angle and light; only the colour fields of the Lock change; identical Lock
   text reused in every variant.
