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
| `run-manifest.json` | `run.json` template for a resumable `deep`+ workspace, including the `contract.decided_by` origin (Step 1 answer, explicit request or inferred), `grilling` outcome, optional `forks` records and `source_outcomes` |

Notes:

- Placeholders use double braces (`{{...}}`); the validator fails if any remain.
- Dates: use `YYYY-MM-DD` (or `undated` with an `accessed` date for source list entries).
- Evidence ledger types: `verified` | `inference` | `unconfirmed`; confidence: `High` | `Medium` | `Low`; source tags: `official` | `independent` | `academic` | `data` | `community` | `video` (combinations allowed with `+`).
- `support_excerpt` must be ≤25 words; for `verified` claims it is required in `claims.jsonl`.
- `deep`/`deeper`/`max` notes require the evidence ledger; `deeper`/`max` also require the Method section with counts and the sufficiency line. `deep`+ notes and workspaces record the grilling outcome (`plan.md` starts with the confirmed `## Decision sheet`; `run.json` has the `grilling` object).
- `forks` is optional: delete the template entry when no two-road fork occurred. When one did, keep one object per fork with `asked` (YYYY-MM-DD), `road_a`, `road_b`, `decision` (`both` | `a` | `b` | `other` | `unavailable` | `waived`) and `notes`; add the matching fork line to the method note and the choice to `plan.md` (`## Fork decisions`).
- `source_outcomes` records one object per source/lane consulted: `source` (non-empty), `outcome` (`ok` | `no-results` | `partial` | `rate-limited` | `auth-failed` | `unreachable` | `timeout` | `schema-drift` | `skipped-unconfigured` | `error`) and optional `notes`. Only `no-results` is a clean zero; mirror the summary in the method note's `Source outcomes:` line. When a load-bearing public page needed the browser fallback, keep the standard outcome value and put `ok via Lightpanda render` (URL + access date) or the access limit in `notes` (`references/browser-fallback.md`).
- `contract.decided_by` records how the Step 1 depth + output contract was settled: `user answer` (reply to the upfront question, including a one-word accept), `explicit request` (depth/output already stated in the request) or `inferred (non-interactive/waiver)` (recommended default taken and recorded as inferred).
- **Honest empty:** if nothing clears the evidence floor, keep the normal sections, state the honest empty in `## Short answer`, list searches and outcomes in Gaps, and mark any weak signal `unconfirmed` / `Low` — never invent a verified row.
