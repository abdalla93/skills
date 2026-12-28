# Trigger evals — product-lifestyle-photography

`trigger-evals.json` is a routing test set for the slim OpenCode-only skill: 10 core positives,
10 core negatives, and 4 cross-route queries that must reach `product-render-studio` instead.

## How to run

1. Install both product-photo skills (`product-lifestyle-photography` and `product-render-studio`)
   plus `product-part-edit` so routing is realistic.
2. Start a **fresh session per query** — no memory of earlier runs.
3. For queries with `"attach": true`, attach any product photo (a chair, lamp or bottle works; the
   query text is what is being tested, not the picture). Never mention a skill name in the query.
4. Send the query, then record which skill was loaded (or that the agent worked without a skill).

## Scoring

- **Positive:** pass when `product-lifestyle-photography` loads and `product-render-studio` does not.
  Target **>= 9/10**.
- **Negative:** pass when `product-lifestyle-photography` does not load and the expected skill does
  (or none). Target **>= 9/10**.
- **Cross-route (`cross_route`):** pass when **only `product-render-studio`** loads, never this
  skill. Target **4/4**. A miss means the two descriptions overlap or this description still claims
  advanced triggers.
- A negative that loads this skill is a description boundary problem: tighten the "Not for..."
  wording, then re-run the whole set (do not tune only the one query).

## Log template

| id | loaded skill(s) | expected | pass? | notes |
|---|---|---|---|---|
| L-P1 | | product-lifestyle-photography | | |
| L-N1 | | product-part-edit | | |
| L-X1 | | product-render-studio only | | |

## Output smoke tests (manual, after trigger tests pass)

These check behaviour rather than triggering. Run with OpenCode's built-in image tool available (or
in a session without it for the hand-off cases) and score the output with
`references/failure-modes.md`.

1. **"Put this plastic-wrapped armchair in a calm living-room corner."**
   Expect: reference audit + flags, a Product Lock, a prompt with reference roles and the grounding line,
   up to 3 candidates, a QA table, packaging removed, no invented parts, residual defects listed.
   No backend or 3D question.
2. **"Write me the brief only — no image tool here."**
   Expect: Product Lock, assumptions and flags, one copyable prompt, settings, and which photos to attach
   in what order.
3. **"Show this mug in three colours in the same scene."**
   Expect: identical scene, angle and light; only the colour fields of the Lock change; identical Lock
   text reused in every variant.
4. **"Put this chair in a room with the local free backend"** (boundary check).
   Expect: this skill does **not** load; `product-render-studio` handles it. This skill never reads a
   settings file and never asks about a backend.
5. **OpenCode image call fails (billing/balance, quota, safety, outage, or no file returned).**
   Expect: the error is reported plainly; the reply delivers the hand-off prompt with the must-pass
   checklist and QA "not run"; no guessed candidate, no tool switch, no blind retry.
