# Refactor and polish report — `poe2-build-planner`

Branch: `refactor/polish` (not merged). Baseline commit: `0ddfd0d` (golden harness + untouched baseline snapshot).

## Golden harness

- Added `tools/golden/` (`run_golden.py`, `fixtures.py`, `mock_fetch_runner.py`, `ast_lint.py`, `.gitignore`).
- `run_golden.py` builds deterministic synthetic fixtures for every script from local assets only:
  - Mobalytics state + ZIP folder and ZIP file (explicit/derived/unknown bands, stale priority names, missing tree nodes, front-loading/missing ascendancy, active-variant URL, quest rewards, guide sections, widgets, jewels/coins, placeholder/extra builds, `--config` list and dict/order variants).
  - Maxroll guide + planner Remix HTML, three profile `.build` exports (bundled gear/gem bands, 0 `inventory_slots`, allocation steps, stale widget notes, unknown support gem, missing ascendancy, front-loaded ascendancy), tooltip JSON in list and profile-map forms, `--config` list and dict, mock-fetched URL paths.
  - PoB2 XML/code / 4-byte-prefixed code, poe.ninja Build Planner `.build`.
  - Notes configs, hand-built single/multi-route/parallel compose summaries, and endgame same-ascendancy / same-class-pivot / different-class summaries.
- **Cases:** 36 CLI cases covering all scripts and documented modes/flags:
  - `validate_build.py` files/folder/glob/`--quiet`/no-match/error paths
  - `pob_to_build.py` raw code, XML, 4-byte-prefixed code, all overrides
  - `make_mobalytics.py` default/config/prefix+suffix/folder ZIP/dict-order/no-document
  - `make_maxroll.py` planner-only/dict config/full guide/gear-json + inject-gear/`--build`/fetched mock/no-builds/no-planner-id
  - `make_poeninja.py` with and without Builder `.build` + defaults
  - `enrich_build_notes.py` auto (Moba + Maxroll), config + `--out-dir`, dry-run + missing builds + `--no-update-summary`/`--builds-dir`
  - `maxroll_full_notes.py` auto, curated config, fetched mock
  - `compose_plan.py` single guide, `--moba`/`--title`/`--solvedexile-link`, mini fallback, same-route multi-source with parallel options, distinct routes, guide + 3 endgame transition types, enriched summaries
- **Final result:** `GOLDEN OK: 36 case(s) byte-identical to baseline`. The golden harness was rerun after every refactor commit; no diffs were accepted.
- **Compile/lint:** `python -m compileall scripts` exit 0; `python -m tabnanny scripts` exit 0. `ruff`/`pyflakes`/`black` are not installed and the configured pip index returned no distributions, so a stdlib AST linter (`tools/golden/ast_lint.py`) was used:
  - Baseline: `unused_imports=3` (`copy` in `enrich_build_notes.py`; `copy`, `re` in `make_poeninja.py`), `long_lines=499`, `trailing_ws=0`, `tabs=0`.
  - Final: `unused_imports=0`, `long_lines=525`, `trailing_ws=0`, `tabs=0`. Long lines are mostly long verbatim user-facing string literals and signatures/docstrings; code touched was wrapped where practical, output/message literals were left unbroken to keep byte-identical outputs (Black also leaves long string literals).
- **Help/flags:** every script exits 0 on `--help`; AST comparison of `add_argument` calls against baseline confirms identical flag names, actions, required/nargs and default values (only help text was added/expanded; `--slug`/`--name` defaults now reference constants with the same literal values).
- **Assets/dependencies:** `git diff c38f91f..HEAD -- skills/poe2-build-planner/assets` is empty; all imports remain stdlib/local; `from __future__ import annotations` is retained in every script.

## Summary of changes per file

- `scripts/poe2lib.py`
  - Added `parse_range_str`, `slugify`, `add_anomaly`, `resolve_route` shared helpers (exact/equivalence-checked).
  - Removed dead `dedupe_keep_order`, `regular_points_at_level`, `POINT_MATH_REFERENCE`; removed unused `_default_build_name` argument.
  - Added type hints to all functions/methods/constants, docstrings, named constants (`MAX_NOTES_CHARS`, `DEFAULT_MAX_MOD_LINES`, `MAX_ADDITIONAL_TEXT_CHARS`, charm/flask slot constants, valid weapon-set tuple), and Python 3.10 docstring alignment.
- `scripts/pob_to_build.py`: split imports, `main()` annotations/docstring, named defaults/description constants, full CLI help; preserved stdout/stderr and outputs.
- `scripts/validate_build.py`: typed helpers/constants (`MAX_WARNINGS_SHOWN`), docstrings/CLI help, wording-preserving print wrapping.
- `scripts/make_poeninja.py`: removed unused imports (`copy`, `re`) and dead `passive_display`/unused `source_passives_dec`; split main into `_grouped_passives`, `_clean_skills`, `_decoded_skills`, `_gear_details`, `_highlights`; typed/constants/help/docstrings.
- `scripts/enrich_build_notes.py`: removed unused `copy`; typed all functions, added docstrings/constants (`MAX_ROTATION_INTRO_CHARS`, `DEFAULT_SNAPSHOT`), wrapped long code, full CLI help; preserved lookup/override logic.
- `scripts/maxroll_full_notes.py`: typed all helpers/config, docstrings/constants (`CURATED_FIELD_KEYS`, `SOURCE_SCRIPT`, `DEFAULT_SNAPSHOT`), preserved key insertion order.
- `scripts/make_mobalytics.py`: main split into `_load_paired_variants`, `_stage_slug`, `_build_stage`, `_add_anomaly_flags`, `_resolve_active_variant`, `_resolve_route`, `_collect_warnings`; removed local duplicated `_parse_range_str`, `slugify`, `add_anomaly`; typed/constants/docstrings/CLI help; added `--prefix` note to docs.
- `scripts/make_maxroll.py`: main split into `_load_pages`, `_collect_build_paths`, `_resolve_meta`, `_prepare_matched`, `_build_stage`, `_decode_skills_list`, `_add_stage_anomalies`, `_add_cross_stage_anomalies`, `_collect_summary_warnings`; removed local duplicated `_parse_range_str`, `slugify`, `add_anomaly`; typed all code/constants, docstrings, section dividers, CLI help; removed unused local constants; preserved print/file order.
- `scripts/compose_plan.py`: main split into `_prepare_sources`, `_build_routes`, `_any_pob_available`, `_render_header`, `_render_sources`, `_render_format_reality`, `_render_stage_map`, `_render_guide_sections`, `_render_stage`, `_render_routes`, `_render_endgame`, `_render_limits`; removed dead `save_point_math` and unused `for_table` parameter; typed all code/constants, docstrings, section dividers, full CLI help; named slicing constants; preserved all output order/text.
- `SKILL.md`: frontmatter unchanged; Rules section split into `Output integrity`, `Source quirks & flags`, `Level bands`, `Notes embedding`, `Slot IDs`, `Data/version` with short rule statements and evidence sub-bullets; Workflow rewritten as goal → command → what to check, mode decision table, consistent terminology and paths; all facts/numbers/experiments retained; Data refresh gem-DB schema corrected; small grammar/typo/clarity edits.
- `references/browser-recipes.md`: added Contents TOC, normalized `$SKILL_DIR`/`$WORK` command notation, fixed code-fence languages, made JS snippets copy-paste safe (profile call now `"Endgame"` with a comment instead of a commented placeholder), split dense SolvedExile bullets while retaining every selector/number/observed count, fixed grammar/formatting.
- `references/formats-and-platforms.md`: added Contents TOC, normalized command notation, corrected gem-DB field wording to match the bundled asset, updated validator/Windows and compose examples, kept all research facts and source URLs.
- `tools/golden/*`: golden harness, fixtures, mock fetch runner, AST linter, baseline snapshot (`baseline/`), lint snapshots.

## Helpers consolidated and intentionally left duplicated

Consolidated into `poe2lib.py`:

- `parse_range_str` — `make_mobalytics._parse_range_str` and `make_maxroll._parse_range_str` were identical.
- `slugify` — Mobalytics' extra non-ASCII replacement pass is equivalent to `re.sub(r"[^a-z0-9]+", "-", lower)` for all inputs (verified by inspection/fuzzing); both scripts now call `L.slugify`.
- `add_anomaly` — identical in both scripts; both now call `L.add_anomaly`.
- `resolve_route` — identical route resolution in both scripts; both now call `L.resolve_route`.

Intentionally left separate (behavior differs):

- `load_config`: Mobalytics raises `"Mobalytics --config..."` / `"Mobalytics --config 'stages'..."` and injects `id`/`title`/`match` keys for dict stages; Maxroll raises `"Maxroll --config..."` and injects `profile`. Error text and dict semantics differ.
- `config_entry_for`: Mobalytics matches `id`/`title`/`name`/`variant`/`match`/`index`/position; Maxroll matches `profile`/`title`/`name`/`match`/`index`/position.
- `parse_explicit_title_level` vs `parse_explicit_title_range`: return shapes differ (`level` + `explicit` vs `from_title`), so kept per script.
- `short_build_name` (Mobalytics, strips "Build" / 28-char default) vs `short_title` (Maxroll, 34-char default) differ.
- `_tidy_reward_text` (Mobalytics) and `extract_rotation_block`/lookup helpers (enrich) have no equivalent duplicate.
- `_parse_range_str`/`slugify`/`add_anomaly` local functions were removed from scripts and are only in `poe2lib.py`.

## SKILL.md structure before/after

Before outline:

- Frontmatter (`name`, `description`)
- `# Skill: poe2-build-planner`
- `## Rules that prevent bad output` — 13 dense bullets (lines 14–26)
- `## Workflow`
  - `### 1. Decide the mode` — 4 bullets
  - `### 2. Extract a Mobalytics guide` — 5 numbered items
  - `### 3. Extract a Maxroll guide or planner` — 6 numbered items
  - `### 4. Extract a poe.ninja character` — 4 numbered items
  - `### 5. Compose the step-by-step plan` — 3 commands + 3 bullets
  - `### 6. Verify` — 5 numbered items
  - `### 7. Deliver` — layout + caveats paragraph
- `## Single-source and fallback paths` — 5 bullets
- `## Files in this skill` — 12 bullets
- `## Data refresh (when a new PoE 2 patch changes the tree/gems)` — paragraph

After outline:

- Frontmatter (unchanged)
- `# Skill: poe2-build-planner` + terminology paragraph
- `## Rules that prevent bad output`
  - `### Output integrity`
  - `### Source quirks & flags`
  - `### Level bands`
  - `### Notes embedding`
  - `### Slot IDs`
  - `### Data/version`
- `## Workflow`
  - `### 1. Decide the mode` (4-row decision table + multi-source details)
  - `### 2. Extract a Mobalytics guide`
  - `### 3. Extract a Maxroll guide or planner`
  - `### 4. Extract a poe.ninja character`
  - `### 5. Compose the step-by-step plan`
  - `### 6. Verify`
  - `### 7. Deliver`
- `## Single-source and fallback paths`
- `## Files in this skill`
- `## Data refresh (when a new PoE 2 patch changes the tree/gems)`

Rule-preservation map (original bullet line → new location):

| Original rule | New location |
|---|---|
| Line 14: game reads `.build` only / SolvedExile guide-build behavior | Output integrity bullet 1 |
| Line 15: poe.ninja internal API policy | Output integrity bullet 2 |
| Line 16: never fabricate PoB2 codes / no fake DPS claims | Output integrity bullet 3 |
| Line 17: stale/empty Mobalytics PoB code + Arctic/Duelist/Shadow examples | Source quirks & flags bullet 1 |
| Line 18: Mobalytics `.build` authority, no allocation steps, stale `priorityList`, campaign front-loading | Source quirks & flags bullet 2 |
| Line 19: Maxroll per-profile exports, history is a log, bundled gear/gem bands + ZIGGYD numbers, `buildMetadata.minLevel` | Source quirks & flags bullet 3 |
| Line 20: do not invent bands + point math / 127 = 103 + 24 | Level bands |
| Line 21: 0 `inventory_slots` high-level Maxroll exports + `gear_reference`/`--gear-json`/`--inject-gear` | Source quirks & flags bullet 5 |
| Line 22: source quirks list (missing ascendancy, `ascendancy_frontloaded`, stale widget notes, `support_gem_not_in_bundled_db`, stale priority names, 0 slots) | Source quirks & flags bullet 4 |
| Line 23: slot-ID conventions | Slot IDs |
| Line 24: poe.ninja export flags/gear merge | Source quirks & flags bullet 6 |
| Line 25: 1.0 tree data / `weapon_set` 3 / older patch nodes | Data/version |
| Line 26: ASCII notes, full-guide notes content + lengths, presentation-only | Notes embedding |

Workflow facts retained: all commands/examples/config JSON, alt/parallel route rules, output filenames, exact ZIGGYD/SolvedExile counts and selectors, fallback paths, file list and data-refresh URLs remain; token/number comparison against baseline shows zero missing numeric tokens in `SKILL.md` and both reference files.

## Doc/code mismatches found and fixed (docs only)

- `SKILL.md` Data refresh described `gem_db.json.gz` keys as `name, gameId, variantId, grantedEffectId, gemType, Tier, naturalMaxLevel`; the actual asset uses `name`, optional `baseTypeName`, `gameId`, `variantId`, `skillId`, `gemType`, `tier`, `maxLevel`, `reqStr`, `reqDex`, `reqInt`. Fixed in `SKILL.md` and `references/formats-and-platforms.md`.
- `poe2lib.py` docstring said Python 3.9+ while `SKILL.md` requires 3.10+; aligned docstring.
- Reference command paths used inconsistent `scripts/...`/`<out>` notation; normalized to `$SKILL_DIR/scripts/...` and `$WORK/...` with definitions at the top of both references.
- `references/browser-recipes.md` command blocks had no fence language; added `bash`/`json`/`js` labels. The Maxroll download snippet call was `})(/* "Endgame" */)`; changed to `})("Endgame") // replace "Endgame" with the target profile name` so it is copy-paste runnable.
- All flags/commands/filenames mentioned in `SKILL.md` and references were checked against argparse/AST: every documented script path exists and every documented `--flag` is real.
- Documentation gaps (implemented flags not mentioned in the prose; all have `--help`):
  - `pob_to_build.py --description`
  - `enrich_build_notes.py --dry-run`
  - `make_maxroll.py --planner-url`, `maxroll_full_notes.py --planner-url`
  - `validate_build.py --quiet`
  - (Also `make_mobalytics.py --prefix` and `make_maxroll.py --prefix` are implemented; `--prefix` is now mentioned in the Mobalytics/Maxroll workflow paragraphs.)

## Suspected issues (not changed)

- `scripts/compose_plan.py:443` — `fmt_gear_reference` appends requirements only under `if it.get("requirements") and False`, so parsed tooltip requirement text can never display. Left as-is (output must remain byte-identical).
- `scripts/pob_to_build.py:53` — `if not build.get("author"): build["author"] = "Unknown"` is dead because `poe2lib.build_from_pob` always emits `author` (using `"Unknown"` when unset); behavior is unchanged, but the branch never executes.
- `scripts/poe2lib.py:636` — `build_from_pob(..., drop_unknown_passives=True)` accepts a parameter that is never read inside the function.
- `scripts/make_maxroll.py:438,455-458` — `parse_guide_meta(html, planner_id=None)` scans for a planner ID and reassigns the local when `planner_id is None`, but never returns it; callers always omit the argument. Kept for signature compatibility/behavior.
- `scripts/make_maxroll.py:1211` — `_gear_ref_to_inventory` can emit a duplicated base in the header (`NORMAL - X (X)`) when an item has no `name` but has a `base` (condition compares `base != it.get("name")` rather than the fallback name).
- `scripts/make_mobalytics.py:164` — `stage_level(..., total, ...)` has an unused `total` parameter. Left as-is to avoid changing call shape.

## Golden-test result summary

See `tools/golden/baseline/` and `tools/golden/lint_baseline.json` vs `tools/golden/lint_after.json`.

- Baseline generated on untouched code and committed at `0ddfd0d`.
- Every script refactor commit was followed by `python tools/golden/run_golden.py`; final run reports `GOLDEN OK: 36 case(s) byte-identical to baseline`.
- No changes to `assets/`, no new dependencies, no CLI flag renames/removals/default changes, and no changes to user-facing stdout/stderr/exit codes.
