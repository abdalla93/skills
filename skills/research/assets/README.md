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
| `sources-registry.example.json` | Example source registry for `scripts/build_ledgers.py` (`[[source-key]]` markers → numbered `[n]` citations, Sources list, `sources.jsonl`, `claims.jsonl`) |
| `run-manifest.json` | `run.json` template for a resumable `deep`+ workspace, including `skill_version` (from `SKILL.md` `metadata.version` read on disk), the `contract.decided_by` origin (Step 1 answer, explicit request or inferred), `grilling` outcome, `budget.subagents_requested`, optional `forks` records and `source_outcomes` |

Notes:

- Placeholders use double braces (`{{...}}`); the validator fails if any remain.
- **Durable evidence:** deliverable files go under `H:\SkillsOutput\research\` (fallback `research/` if `H:` is unavailable). Copy any cited local lane report or raw evidence file (`.db`, PDF/HTML, worker `wave-*` report) into `H:\SkillsOutput\research\<slug>-evidence/` and cite that path; `.research/<slug>/` scratch is never cited or delivered (the validator warns on Sources pointing into `.research/`).
- **Skill version:** `run.json` records `"skill_version"` from the `SKILL.md` `metadata.version` read off disk; `validate_research.py --run` requires a semantic version there, and `validate_research.py <note> --run <workspace>` cross-checks the note's Method/Sources against the manifest (confirmed grilling → `Grilling:` line, forks → `Forks:` line, started audit → non-pending `Audit:` line, `counts.sources_cited` and `cited` count match Sources). Drafting/self-correction artifacts (`Hmm`, `? no`, `put in Gaps]`, `TBD`, self-review brackets) fail validation.
- Dates: use `YYYY-MM-DD` (a qualifier such as `(approx.)` is allowed); `undated` or `n.d.` — optionally followed by a note such as `undated (law of 1992)` — is accepted for source dates with an `accessed` date.
- Source entries accept HTTP(S) URLs, `file://` URIs and absolute/relative local paths including `.db` files (e.g. durable evidence); each needs a date and a title/description, and source list entries are cited inline by `[n]`.
- Evidence ledger types: `verified` | `inference` | `unconfirmed`; confidence: `High` | `Medium` | `Low` (a qualified prefix such as `High (exclusion)` or `Medium-High` is accepted and normalised to its leading level with a warning); source tags: `official` | `independent` | `academic` | `data` | `community` | `video` (combinations allowed with `+`).
- `support_excerpt` must be ≤25 words; for `verified` claims it is required in `claims.jsonl`. `scripts/build_ledgers.py` emits both ledgers and pre-checks these limits before `validate_research.py`.
- `budget.subagents_requested` records the answer to the mandatory `max` wave-1 research-subagent count question (ceiling 30; recommended 5–10; recommended default, noted as assumed, when waived/non-interactive). Delete the `budget` object for `deep`/`deeper`; a missing value on a `max` run is a validator warning.
- `deep`/`deeper`/`max` notes require the evidence ledger; `deeper`/`max` also require the Method section with counts and the sufficiency line. `deep`+ notes and workspaces record the grilling outcome (`plan.md` starts with the confirmed `## Decision sheet`; `run.json` has the `grilling` object).
- `forks` is optional: delete the template entry when no two-road fork occurred. When one did, keep one object per fork with `asked` (YYYY-MM-DD), `road_a`, `road_b`, `decision` (`both` | `a` | `b` | `other` | `unavailable` | `waived`) and `notes`; add the matching fork line to the method note and the choice to `plan.md` (`## Fork decisions`).
- `source_outcomes` records one object per source/lane consulted: `source` (non-empty), `outcome` (`ok` | `no-results` | `partial` | `rate-limited` | `auth-failed` | `unreachable` | `timeout` | `schema-drift` | `skipped-unconfigured` | `error`) and optional `notes`. Only `no-results` is a clean zero; mirror the summary in the method note's `Source outcomes:` line. When a load-bearing public page needed the browser fallback, keep the standard outcome value and put `ok via Lightpanda render` (URL + access date) or the access limit in `notes` (`references/browser-fallback.md`).
- `contract.decided_by` records how the Step 1 depth + output contract was settled: `user answer` (reply to the upfront question, including a one-word accept), `explicit request` (depth/output already stated in the request) or `inferred (non-interactive/waiver)` (recommended default taken and recorded as inferred).
- **Honest empty:** if nothing clears the evidence floor, keep the normal sections, state the honest empty in `## Short answer`, list searches and outcomes in Gaps, and mark any weak signal `unconfirmed` / `Low` — never invent a verified row.
