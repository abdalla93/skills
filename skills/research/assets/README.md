# Assets — standalone templates and schemas

Copy the matching file for the output shape; replace every `{{PLACEHOLDER}}` marker (including `{{YYYY-MM-DD}}`), delete sections marked “delete for …”, and run `python scripts/validate_research.py <file>` before the independent audit.

| File | Output |
| --- | --- |
| `research-note.md` | Research note (full layout; delete Evidence ledger and Method for quick/light/standard) |
| `action-plan.md` | Action/implementation plan |
| `research-plan.md` | Plan for doing research (not the research itself) |
| `decision-memo.md` | Decision memo |
| `skill-research-note.md` | Prior-art note + draft `SKILL.md` (the `skill` result form) |
| `note-plan-bundle.md` | Assembly guide for a research note + derived plan pair |
| `claims-ledger.csv` | CSV header/example for the structured claim ledger |
| `claims-ledger.schema.json` | Field/enum documentation for `claims.jsonl` and `sources.jsonl` |
| `run-manifest.json` | `run.json` template for a resumable `deep`+ workspace, including the `grilling` outcome and optional `forks` records |

Notes:

- Placeholders use double braces (`{{...}}`); the validator fails if any remain.
- Dates: use `YYYY-MM-DD` (or `undated` with an `accessed` date for source list entries).
- Evidence ledger types: `verified` | `inference` | `unconfirmed`; confidence: `High` | `Medium` | `Low`; source tags: `official` | `independent` | `academic` | `data` | `community` | `video` (combinations allowed with `+`).
- `support_excerpt` must be ≤25 words; for `verified` claims it is required in `claims.jsonl`.
- `deep`/`deeper`/`max` notes require the evidence ledger; `deeper`/`max` also require the Method section with counts and the sufficiency line. `deep`+ notes and workspaces record the grilling outcome (`plan.md` starts with the confirmed `## Decision sheet`; `run.json` has the `grilling` object).
- `forks` is optional: delete the template entry when no two-road fork occurred. When one did, keep one object per fork with `asked` (YYYY-MM-DD), `road_a`, `road_b`, `decision` (`both` | `a` | `b` | `other` | `unavailable` | `waived`) and `notes`; add the matching fork line to the method note and the choice to `plan.md` (`## Fork decisions`).
