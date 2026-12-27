---
name: poe2-build-planner
description: Turn Path of Exile 2 build links (Mobalytics guides, Maxroll guides/planners, poe.ninja characters, PoB2 codes) into a step-by-step leveling-to-endgame build plan with importable in-game `.build` files for GGG's Build Planner and SolvedExile/PoB2-ready codes. Use when the user gives one or more PoE 2 build links and asks for a planner, build steps, `.build` exports, or says they want it to work in the game and/or SolvedExile.
---

# Skill: poe2-build-planner

Build a complete, stage-by-stage Path of Exile 2 build from the links the user supplies. Supported inputs: **Mobalytics guides, Maxroll guides/planners, poe.ninja characters, and raw PoB2 codes/XML** — either an early guide + endgame link, a single source, or **multiple sources** (e.g. two Maxroll planner URLs, or a Mobalytics guide plus a Maxroll planner as alternative endgame options). Output a Markdown plan, game-ready `.build` files for every stage, and a SolvedExile/PoB2 code when a source provides one.

Read `references/formats-and-platforms.md` once before acting if you are unfamiliar with `.build` files, PoB2 codes, Mobalytics, Maxroll, poe.ninja, or SolvedExile. `references/browser-recipes.md` has copy-paste browser snippets for extracting data and verifying imports.

Terminology used below: a **stage** is one output `.build` file/step (with a code such as `01` or `03a`); a Mobalytics **variant** is one of the guide's `buildVariants`; a Maxroll **profile** is one of the planner's profiles. A **level band** is the character-level range attached to a stage; a **level range** is the literal text written in a source title or config.

## Rules that prevent bad output

### Output integrity

- **The game only reads `.build` JSON.** SolvedExile is not the same thing:
  - SolvedExile accepts raw PoB2 codes/links, PoB2 XML, and `.build` files.
  - SolvedExile opens `.build` files as **guide builds** at the Character level chosen in the import preview (default 100), with **0 DPS** and incomplete stats — nothing is equipped.
  - Gear hints appear only as collapsed *Suggested* rows under the empty slots in SolvedExile's Items tab.
  - Never call a SolvedExile link a game import, or a `.build` file a PoB code.
- **Do not call poe.ninja internal APIs.** Its docs say the builds/profiles API is internal and not for third-party use. Open the user's page in a browser, read the on-page PoB code field, and use the page's own Build Planner download.
- **Never fabricate synthetic PoB2 codes.**
  - Maxroll planners export `.build` files only; Mobalytics `pobCode` can be empty (and the Path of Building Code widget can have no code).
  - Keep `pob_code: null`, say plainly no PoB2 code is available, and do not present notes enrichment or gear hints as improving SolvedExile DPS.
  - Full DPS requires a real PoB2 code or manual items/gems/config in SolvedExile/PoB2.

### Source quirks & flags

- **Mobalytics' page PoB code can be stale or empty — guide-specific, not universal.** Evidence:
  - On one Arctic Druid guide it was `treeVersion 0_5` while the variant `.build` ZIP was 1.0.
  - On a Duelist guide it was valid 1.0.
  - On the 2026-12-17 Shadow Assassin guide `pobCode` was empty.
  - Prefer the ZIP `.build` files + `window.__PRELOADED_STATE__`; ignore or flag an old/empty embedded PoB code.
- **Mobalytics `.build` exports are authoritative for passives/skills/gear.**
  - They have **no `Allocation Step` notes** (passive order is tree order, not a levelling sequence).
  - Guide-state `priorityList` can use old/alternate node names (same IDs) and must not drive the plan; the script flags stale/missing priority names and tree mismatches.
  - Early exports can front-load all 8 ascendancy nodes even though only 4 ascendancy points are obtainable in the campaign — flag it in the plan.
- **Maxroll exports its own per-profile `.build` files.**
  - Use Maxroll's **In-game Build Planner → Export a build file** downloads (Campaign / Maps / Endgame, …) instead of re-deriving stage files from planner JSON.
  - The `.build` export is the resolved stage (passive `history` is an operation log, not the tree).
  - Maxroll `.build` files already include allocation-step notes and weapon-set tags.
  - **One export can bundle all planner steps:** the ZIGGYD `Leveling` profile exported 4 equipment variants as 57 `inventory_slots` with `level_interval` bands `[0-9]` / `[10-49]` / `[50-64]` / `[65-100]` and 5 skill steps as 51 gem groups with bands `[0,15]` / `[16,32]` / `[33,44]` / `[45,53]` / `[54,100]`. Keep those bands; `compose_plan.py` shows a Level band column when several exist, and stage notes should explain the bundled sets.
  - A profile's `buildMetadata.minLevel` (e.g. 65) is shown by Maxroll's export panel as `Endgame (Lv.65+)` and is treated as an explicit `N+` band.
- **Detect and flag source quirks instead of blindly following them.** Examples:
  - A Maxroll profile export omitting all ascendancy nodes while siblings have them (keep ascendancy from the other stage).
  - Non-final leveling exports that list all 8 ascendancy entries although only 4 ascendancy points are obtainable in the campaign (`ascendancy_frontloaded`; the ZIGGYD `Leveling` export lists all 8 in allocation steps 5–15, the Endgame export legitimately has 8/8).
  - Planner widget notes naming nodes absent from GGG 1.0 (cross-checked against bundled tree data — the heuristic still flags prose, so curate: the ZIGGYD note names `Veil of Night` / `Elusive Shade`, neither in the 1.0 tree, and recommends `Soul Collector`, while both trees allocate `Into the Shadows, Reaper's Touch, Dark Fortune, Prospero's Blade`).
  - **Support gem IDs absent from the bundled PoB2 gem DB** (`validate_build.py` warning `support gem id not in bundled gem database: ...` + `support_gem_not_in_bundled_db` anomaly, e.g. `Metadata/Items/Gems/SupportGemBreakPosture` "Break Posture" added to Sandblast) — keep the ID; this is a warning, not an error, and note it in the plan.
  - Stale priority names.
  - 0 inventory slots.
  - All of these appear as `Source-data flags` in the plan.
- **Maxroll high-level planner exports can have 0 `inventory_slots`** even though the planner state holds gear (`equipment.variants[active].items` + `outer.items`).
  - `make_maxroll.py` warns, extracts a separate `gear_reference` for the plan (planner state + optional browser tooltip JSON via `--gear-json`), and injects hints into `.build` files only when `--inject-gear` is explicitly passed.
  - Low-level Maxroll exports usually carry base + stat-priority hints only; treat low- and high-level planner exports separately.
- **poe.ninja's Build Planner export has no items and carries quest-flag pseudo-passives.** Strip `QuestFlagRewardPassive*` IDs and merge gear hints from the PoB2 code.

### Level bands

- **Do not invent level bands.** Only these are explicit:
  - Ranges written in a variant/profile title (e.g. `Lvl 1-30`, `Level 16-51`).
  - Maxroll profile metadata `buildMetadata.minLevel` (export panel `<profile> (Lv.N+)`).
  - Ranges marked explicit in config.
- Maxroll profile names like `Leveling`, `Endgame`, `Until Eclipse`, `Rare Daggers`, `Belmund's Bane version` and Mobalytics titles like `Early Maps`, `Endgame Crit`, `BiS` carry no level band: leave them `unknown` or supply derived bands via `--config` (labelled derived).
- Never bake a heuristic/derived band into a `.build` description; neutral text is used unless the range is explicit or config-marked explicit.
- `compose_plan.py` prints passive-point math for unknown/derived bands:
  - 99 level-up points + 24/26 campaign points = 123/125 regular points; 8 ascendancy points are separate; weapon-set nodes are a separate pool.
  - A raw total over 125 that includes WS nodes is not automatically unreachable: the Endgame ZIGGYD export is 127 = 103 main-tree regular + 24 WS.

### Notes embedding

- **Notes are plain ASCII with no brace markup — embed the complete guide, not only a brief.**
  - SolvedExile's guide-build **Notes** tab renders `description` + each skill's `additional_text` (then gear hints / allocation steps).
  - `enrich_build_notes.py` embeds guide notes.
  - For finished Maxroll guides use `maxroll_full_notes.py` (+ curated `--config` for briefs/ascendancy/skill notes) so stage `.build` descriptions carry every guide part: skill rotations + step explanations, gearing (damage, defence & utility, trap in weapon set 2, crafting), campaign progression, optional leveling uniques, End of Act 4, extra tips / What to Cut / 1.0 gem changes, ascendancy, full FAQ, and endgame coins/swords/mana/point-math/validator notes.
  - A condensed brief alone is incomplete — verify the `.build` files themselves, not only the Markdown plan.
  - SolvedExile rendered full-guide descriptions of 30,134 / 13,669 chars (44,964 / 29,268-char Notes text); in-game display of such long notes is untested.
  - This improves the guide preview only, never DPS; keep passives/skill IDs/supports/inventory identical when enriching.

### Slot IDs

- **Slot-ID conventions differ by exporter and are not verified in the 1.0 client:**
  - Mobalytics writes charms as `Charm1` x=0–2.
  - Maxroll writes them as `Trinket1` x=2–4.
  - PoB2 writes them as `Flask1` x=2–4.
- Preserve Maxroll's IDs for Maxroll stages; Mobalytics stages are normalised to `Flask1` x=2–4; the endgame `.build` merged from PoB2 uses `Flask1`.
- Say this plainly rather than claiming one convention is confirmed in-game.

### Data/version

- **1.0 tree data only.** Passives are validated against GGG's 1.0 skill-tree export (latest upstream commit is still labelled "1.0.0 preview"; IDs matched live Mobalytics samples; PoB2 v0.26 switched to the same GGG string IDs).
- `weapon_set` 3 is accepted and PoB `<WeaponSet3>` is read, although GGG's docs still say 0–2.
- If a link is for an older patch, say which nodes are missing instead of guessing.

## Workflow

Let `$SKILL_DIR` be this skill's directory and `$WORK` a fresh folder in the user's workspace. Final deliverables are saved under `H:\SkillsOutput\poe2-build-planner\` (see step 7), or `$WORK/out` if `H:` is unavailable; `$WORK` and other intermediates stay in the workspace. Use `python` (3.10+, stdlib only). On Windows, PowerShell paths with `\` are fine; Python does not expand `*.build` on its own, so pass **files, a folder, or a quoted glob** to `validate_build.py` (it expands folders/globs), e.g. `python "$SKILL_DIR/scripts/validate_build.py" "$WORK/out/builds"` or `Get-ChildItem "$WORK/out/builds" -Filter *.build | ForEach-Object { $_.FullName }`.

### 1. Decide the mode

| Situation | Mode | What to run |
|---|---|---|
| Mobalytics or Maxroll guide only | Guide-only | Run step 2 or 3, then `compose_plan.py --guide <summary.json>` without `--endgame`. Optionally run `enrich_build_notes.py` before composing. The plan ends at the guide's final variant. |
| Multiple guide/planner sources | Multi-source | Run step 2/3 for each source, then pass every summary with repeated `--guide` (see below). |
| Early guide link + poe.ninja endgame link | Guide + endgame | Run the guide step, then `compose_plan.py --guide <guide-summary.json> --endgame poeninja_summary.json` for a full staged plan with a transition/pivot section. |
| Only a poe.ninja character or a PoB2 code | Single endgame source | Run step 4 (or `pob_to_build.py` for a raw PoB code), validate, and deliver the `.build` + `.pob.txt` + a short summary. Explain that a single endgame snapshot has no leveling stages; ask for a leveling guide link if the user wants a low-level-to-endgame path. |

Multiple guide/planner sources:

- Two Maxroll planner URLs (e.g. a low-level planner with leveling profiles + a high-level planner with endgame profiles):
  - Run step 3 for each and give them the **same `route_name`** (primary) in their `--config`.
  - Mark alternative endgame profiles with `code` like `03a` / `03b`, `variant_type: "endgame"` and a shared `parallel_group`.
  - Pass both summaries to `compose_plan.py` with repeated `--guide`.
  - Stages concatenate along the route; the `03a`/`03b` pair renders as parallel options, not a sequence.
- Genuinely different endgame builds (e.g. Mobalytics cold-crit route vs Maxroll physical/impale route): give each summary a distinct `route_name` (use `route_role`: `primary` / `alternative`) and pass both `--guide` summaries. `compose_plan.py` renders separate route sections and does not force them into one chain.

### 2. Extract a Mobalytics guide

1. **Goal:** open the guide URL in the browser (keep the exact URL — a `?ws-…=activeVariantId%2C6` style query selects the active variant and is captured by the script). Save `window.__PRELOADED_STATE__` and download the **Download Build File** ZIP using the snippets in `references/browser-recipes.md` §1. Copy both files from the browser downloads folder into `$WORK`.
2. **Optional stage config (`--config`):** use for derived level bands, labels/codes/order/variant types/route — do not put guessed bands in the `.build` files themselves:

   ```json
   {"route_name": "Mobalytics cold-crit route", "route_role": "primary",
    "stages": [{"title": "Early Maps", "code": "M04", "level_range": "~65-78", "level": 78,
                "level_source": "derived", "level_note": "guide transitions to Endgame Crit at Lv 78+"}]}
   ```

3. **Run:**

   ```bash
   python "$SKILL_DIR/scripts/make_mobalytics.py" \
     --state "$WORK/mobalytics-state.json" --zip "$WORK/guide-builds.zip" \
     --url "<guide url>" --out "$WORK/out/builds" --suffix oracle \
     [--config "$WORK/moba-config.json"]
   ```

4. **Check:** the script writes one normalized `.build` per non-empty variant, skipping placeholder variants (`My Character`), **preserving the actual guide variant order** (`buildVariants.values` / `childrenVariants`), parsing only explicit `Level A-B` / `Level A+` title ranges, and writing `mobalytics_summary.json`.
   - It extracts guide sections (`Build Overview`, `How it Plays`, `How it Scales`, `FAQ`, `Ascendancy`), Quest Rewards (`data.questRewards.quests`, sorted and tidied), variant descriptions/widget notes, jewels from planner state, active variant from the URL, and per-stage anomaly flags.
   - Check the printed stage lines (order, flags) and `tree_matches_guide_state` in the summary.
   - Optional filename flags: `--prefix` prepends a prefix and `--suffix` appends a suffix.
5. **Optional notes enrichment (recommended once builds validate):** embeds a plain-ASCII stage brief, How it Scales, rotations/priorities, FAQ, Ascendancy and distributed Quest Rewards into `description`; add `--notes-config` for custom per-stage/per-skill notes. It keeps a clean backup and does not touch passives/skills/inventory:

   ```bash
   python "$SKILL_DIR/scripts/enrich_build_notes.py" \
     --summary "$WORK/out/builds/mobalytics_summary.json" --backup-dir "$WORK/clean-builds" \
     [--notes-config "$WORK/notes-config.json"]
   ```

### 3. Extract a Maxroll guide or planner

Maxroll pages are Remix apps and are fetchable with a normal browser UA; the planner state is in `window.__remixContext`. The `.build` exports come from the page's own UI.

1. **Goal:** open the guide URL (or the planner URL directly, e.g. `https://maxroll.gg/poe2/planner/<id>`). `make_maxroll.py` can fetch both pages itself; if fetching is blocked, save the HTML from a browser and pass `--guide-html` / `--planner-html`.
2. On the planner page click **In-game Build Planner** → **Export a build file**, then click each profile button (`Campaign`, `Maps`, `Endgame`, …). Each click downloads `<Guide> - <Profile>.build` and closes the export panel — reopen the menu for the next profile. See `references/browser-recipes.md` §3 for the exact JS snippet.
   - Profile rows show the level from `buildMetadata.minLevel` when present (e.g. `Leveling 1 variant Leveling`, `Endgame 1 variant Endgame (Lv.65+)`).
   - Collect the downloaded `.build` files in `$WORK/maxroll-builds/` (preview-browser download paths have no extension — copy each to `*.build`).
3. If the planner's `.build` exports have **0 `inventory_slots`** (common for high-level planners), optionally capture paperdoll hover tooltips (item image at `rect.left+8, rect.top+8` inside `.poe2-PaperdollSlot`; for `Weapon2` first click `.equipment_SwapButton__JHw3j`, which adds `.equipment_swapped__AWZd6`) into a JSON file per profile and pass it with `--gear-json`. See `references/browser-recipes.md` §3 step 5 for the JSON shape.
4. **Optional stage config (`--config`)** for labels, stage codes (`01`, `03a`, `03b`), order, level bands (`level_source: "derived"`), variant type (`leveling`/`endgame`/`alternative`), `parallel_group`, route name/role, author. Example:

   ```json
   {"author": "skryah", "route_name": "Maxroll physical/impale route", "route_role": "primary",
    "stages": [
      {"profile": "Until Eclipse", "code": "01", "label": "Until Eclipse", "order": 1, "level_range": "1-51", "level_source": "derived", "level_note": "Take Eclipse at Lv 52."},
      {"profile": "After Eclipse", "code": "02", "label": "After Eclipse", "order": 2, "level_range": "52-80", "level_source": "derived", "level_note": "97-point tree ~Lv 74 with all campaign points."},
      {"profile": "Rare Daggers", "code": "03a", "label": "Endgame A: Rare Daggers", "order": 3, "level_range": "90-100", "level_source": "derived", "variant_type": "endgame", "parallel_group": "endgame"},
      {"profile": "Belmund's Bane version", "code": "03b", "label": "Endgame B: Belmund's Bane version", "order": 4, "level_range": "90-100", "level_source": "derived", "variant_type": "endgame", "parallel_group": "endgame", "is_default": true}
    ]}
   ```

   The endgame profiles must share the same `parallel_group` value to render as `03a` / `03b` options. Without `--config`, profiles with no explicit `Lvl A-B` title range get `level: null` and a neutral `.build` description (no invented target level).

5. **Run:**

   ```bash
   python "$SKILL_DIR/scripts/make_maxroll.py" \
     --url "<guide or planner url>" --out "$WORK/out/builds" \
     --builds-dir "$WORK/maxroll-builds" \
     [--config "$WORK/maxroll-config.json"] \
     [--gear-json "$WORK/gear-profile1.json" --gear-json "$WORK/gear-profile2.json"] \
     [--page-updated YYYY-MM-DD] [--author name] [--name "Build name"] [--inject-gear]
   ```

   Or pass individual `--build` files. `--prefix` / `--suffix` adjust output filenames.

6. **Check:** outputs are `<code>-<label>.build` per matched profile (validated, renamed, with Maxroll's allocation-step notes and gear priorities preserved) + `maxroll_summary.json`. Maxroll `.build` files keep Maxroll's slot IDs (`Trinket1` for charms, `Flask1` 0/1 for flasks).
   - The script resolves the author correctly (page metadata → profile user → outer author user nickname → contentCreator → "Maxroll") and records both the planner UTC timestamp and display/updated date.
   - It extracts widget notes/rotations and cleans the guide article sections (dropping the embedded interactive rotation-canvas DOM; adds cleaned rotation sections, `Ascendancy Overview`, `FAQ` from `noteLists.faqs`, extra narrative sections such as End of Act 4 / Extra Tips / What to Cut / Notes on Gem Changes / endgame skill overview / Passive Skill Tree notes, and recent changelog).
   - It treats profile `buildMetadata.minLevel` as an explicit `N+` band (`level_range_origin: "planner profile metadata"`).
   - It flags missing ascendancy vs sibling profiles, campaign ascendancy front-loading, unknown support gems (not in the bundled gem DB), and stale widget-note node names against the 1.0 tree (curate the heuristic list; follow allocated nodes).
   - It warns on 0 `inventory_slots` and builds a gear reference for the plan (not the `.build` unless `--inject-gear` is explicitly passed).

7. **Complete guide notes (recommended for finished guides):** generate a full-notes config from the summary + guide/planner HTML (rotations, gearing/defence/traps/crafting, campaign progression, uniques, extra tips/What to Cut/gem changes, ascendancy, FAQ, endgame coins/swords/mana, point-math/validator notes) and apply it; `--config` merges curated briefs/ascendancy/skill notes over the auto blocks:

   ```bash
   python "$SKILL_DIR/scripts/maxroll_full_notes.py" \
     --summary "$WORK/out/builds/maxroll_summary.json" \
     --guide-html "$WORK/guide.html" --planner-html "$WORK/planner.html" \
     [--config "$WORK/curated-notes.json"] --out "$WORK/notes-config.json"
   python "$SKILL_DIR/scripts/enrich_build_notes.py" \
     --summary "$WORK/out/builds/maxroll_summary.json" --notes-config "$WORK/notes-config.json" \
     --backup-dir "$WORK/clean-builds"
   ```

   This replaces the condensed brief with the guide's full content in each `.build` description (plain ASCII) and applies per-skill `additional_text` from your config; passives, skill IDs, supports and inventory stay identical to the clean backups (compare before composing). Only then run `compose_plan.py` — it detects `notes_embedded` and mentions the embedded notes. If the guide is short you may skip this and rely on `enrich_build_notes.py` auto mode, but remember to audit every guide section against both the plan and the `.build` files.

### 4. Extract a poe.ninja character

1. Open the user's character URL in the browser; wait past Cloudflare (`Just a moment...`) until the title is `Builds - <name> - Path of Exile 2 - poe.ninja`.
2. Save the value of `input[aria-label="Import code for Path of Building"]` as `$WORK/poeninja-pob.txt` (it is the full PoB2 code).
3. Click **Build Planner**, then **Download .build** in its dialog; save the downloaded `.build` as `$WORK/poeninja.build`. See `references/browser-recipes.md` §2.
4. **Run:**

   ```bash
   python "$SKILL_DIR/scripts/make_poeninja.py" \
     --pob "$WORK/poeninja-pob.txt" --build "$WORK/poeninja.build" \
     --url "<character url>" --out "$WORK/out/builds" \
     --slug 05-endgame-shaman --name "Shred Shaman Endgame" \
     --author "<Character> via poe.ninja"
   ```

   Outputs `05-endgame-shaman.build` (cleaned passives, skills, merged gear hints) + `05-endgame-shaman.pob.txt` (exact source PoB2 code; full stats/config) + `poeninja_summary.json`. Confirm the script reports the expected number of removed non-tree quest flags and 0 validation errors.

### 5. Compose the step-by-step plan

Single guide (guide-only):

```bash
python "$SKILL_DIR/scripts/compose_plan.py" \
  --guide "$WORK/out/builds/maxroll_summary.json" \
  --out "$WORK/out" --builds-subdir "builds/" --filename "step-by-step-plan.md"
```

Multiple sources (e.g. low-level + high-level Maxroll planners, or Mobalytics + Maxroll alternative routes):

```bash
python "$SKILL_DIR/scripts/compose_plan.py" \
  --guide "$WORK/out-low/builds/maxroll_summary.json" \
  --guide "$WORK/out-high/builds/maxroll_summary.json" \
  --out "$WORK/out" --builds-subdir "builds/" --filename "step-by-step-plan.md"
```

Guide + poe.ninja endgame:

```bash
python "$SKILL_DIR/scripts/compose_plan.py" \
  --guide "$WORK/out/builds/mobalytics_summary.json" \
  --endgame "$WORK/out/builds/poeninja_summary.json" \
  --out "$WORK/out" --builds-subdir "builds/" --filename "step-by-step-plan.md"
```

- `--moba` is kept as an alias of `--guide`; `--guide` is repeatable.
- Sources sharing `route.name` merge into one route (sequential); distinct route names become alternative routes.
- Stages sharing `parallel_group` render as parallel options (e.g. `03a` / `03b`) with an options table and per-option comparison, never as a sequential chain.
- Use `--title` to override the composed plan title.
- The plan includes:
  - source links with author/date notes and active-variant capture;
  - format reality check (no PoB2 code when absent);
  - stage map, routes/options summary, import instructions;
  - guide reference sections (How it Plays with cleaned rotation text, Ascendancy, FAQ, plus "More from the guide" for extra narrative sections such as End of Act 4, Extra Tips, What to Cut, Notes on Gem Changes, endgame skill overview, Passive Skill Tree notes and recent changelog);
  - per-stage variant descriptions, source-data flags, passive diff vs previous stage, same-tree variant comparisons (support/gear/rotation differences), allocation steps, gem tables, skill usage notes when embedded, guide widget notes/rotations when new;
  - gear checklists (with a **Level band** column when one export bundles several gear sets) or extracted gear references, jewels from planner state, and point math for unknown/derived level bands.
  - Level-band wording distinguishes ranges from a guide title, from planner profile metadata (`buildMetadata.minLevel`), and from config.
- With `--endgame` it adds endgame stats, gear, skills and a transition/pivot section (same ascendancy → no respec; same base class + different ascendancy → ascendancy-change steps + tree/skill/gear diffs; different base class → warns a new character is required).
- Add `--solvedexile-link "<url>"` once you have verified a SolvedExile snapshot link for the endgame build (step 6).

### 6. Verify

1. **Files:** run `python "$SKILL_DIR/scripts/validate_build.py" "$WORK/out/builds"` (folder), or list files, or quote a glob. The validator expands folders/globs. Expect **0 errors** for cleaned outputs; the only expected warning is `support gem id not in bundled gem database: <id>` for a gem newer than the bundled PoB2 v0.26.0 gem DB (e.g. `SupportGemBreakPosture` "Break Posture") — keep the exported ID, record the warning in the plan, and treat any other warning as something that needs fixing. `inventory_slots: []` and omitting the key are both valid.
2. **Notes enrichment check (if used):** `enrich_build_notes.py` prints description lengths and validation per stage; compare passives, skill IDs/supports/level_interval and inventory against the clean backups in `clean-builds` (must be identical), confirm ASCII-only is true, and check the `.build` descriptions actually carry the complete guide parts (rotations, gearing/defence/trap-in-second-weapon-set/crafting, campaign progression, optional uniques, extra tips/What to Cut/gem changes, ascendancy, FAQ, endgame coins/swords/mana/point math). Re-run the enrichment after any summary or notes-config change.
3. **SolvedExile, endgame PoB2 code (do this when browser tools exist):** open `https://app.solvedexile.com/poe2` → `Builds` → `Import` → paste `05-endgame-shaman.pob.txt` → `Import as new build` → confirm the title becomes `Lv.<level> <MainSkill> <Ascendancy> (<DPS> DPS) — Solved Exile` and stats are populated. Optionally click `Share` → `Copy link` and pass that URL to `compose_plan.py --solvedexile-link` (see `references/browser-recipes.md` §4). Anonymous links are snapshots; keep the `.pob.txt`.
4. **SolvedExile, stage `.build` files:** click `[data-testid="desk-builds-button"]`, wait and verify `input[data-testid="build-import-file-input"]` exists, upload via `preview_act` (or paste the raw `.build` JSON into `textarea[data-testid="build-import-textarea"]` and click `build-import-analyze`), wait for the preview, click `[data-testid="poe2-planner-import-confirm"]` (Open guide build), and `Discard` (`unsaved-gate-discard`) if replacing a build.
   - The preview has a **Character level** field `input[data-testid="poe2-planner-import-level"]` (min 1, max 100, default **100**; caption "Opens a separate build at this level."): setting it opens the guide build at that level and filters `level_interval`-banded gear/gem hints to it.
   - Verified 2026-12-17 ZIGGYD `01-leveling.build`: Lv 5 → 11 hints [0,9]; Lv 10/20 → 14 visible of 15 [10,49]; Lv 50 → 15 visible of 16 [50,64]; Lv 65/100 → 15 [65,100]. A Lv 100 import of a leveling file therefore shows only the top "Early Endgame" band — tell users to set their level.
   - Preview tabs may switch to a 472 px mobile layout (`header-more-button` → `header-more-import`) or vanish — reopen if needed.
   - **Expect every `.build` to open with 0 DPS**, nothing equipped — gear hints appear only in the **Items** tab as collapsed *Suggested* rows under the `Empty` slots (click to expand; `Weapon2` swap hints such as Clamping Trap / Snare Trap / Gothic Sword show only with the Items-tab **II** weapon-set toggle; Stash stays empty).
   - Guide-import point/set counts can differ from raw entries (SolvedExile's own interpretation — e.g. ZIGGYD `01-leveling.build` raw 110 → `102/123 +21`, Asc 8/8, Set I/II 0/24 with title `Lv.100 Shroud Assassin (0 DPS)`; `02-endgame.build` raw 135 → `115/123 +8`, Asc 8/8, Set I 12/24, Set II 12/24 with title `Lv.100 Sandblast Assassin (0 DPS)`).
   - Warnings like "Dropped N passives disconnected by the 1.0 passive tree", "Gem unavailable in the current data: …", and attribute/Spirit warnings from unequipped gear hints are normal guide-import artifacts.
   - Open the **Notes** tab and confirm embedded notes render (name, author, link, description, per-skill `additional_text`, then gear hints/allocation steps) — check keywords from both the start and the end of the description (e.g. rotations, gearing sections, `FAQ (from the guide)`, `Source: Maxroll guide`, `Allocation Step #1`, `Stat Priority`); SolvedExile has rendered 30k-char descriptions fully (44,964-char Notes text).
   - Do not present this as a full calculation.
5. **In-game:** the environment usually has no PoE 2 client. Validate the JSON and state clearly in your reply that in-game loading was not run in this environment (unless the user confirms it).

### 7. Deliver

Final folder layout (multi-route/multi-source plans may use route prefixes or subfolders; `<out>` defaults to `H:\SkillsOutput\poe2-build-planner\<build-slug>\` — copy the verified `$WORK/out` there if you composed in the workspace):

```text
<out>/
  step-by-step-plan.md
  manifest.json
  builds/
    01-<stage>.build              (one .build per guide variant / Maxroll profile; 03a/03b for parallel options)
    ...
    05-endgame-shaman.build
    05-endgame-shaman.pob.txt     (exact poe.ninja PoB2 code, when an endgame link was supplied)
    <mobalytics|maxroll|poeninja>_summary.json   (working data; keep or omit)
```

In the reply, give the plan path, the stage files, the verified SolvedExile result/link (or say plainly what could not be tested), and the source-specific caveats:

- an ascendancy switch within the same base class is a respec;
- a different base class needs a new character;
- `.build` has no structured gem levels/quality or rolled items (a real PoB2 `.pob.txt` is the full-stat import);
- sources without a PoB2 code produce guide-build previews only (0 DPS);
- derived/unknown level bands are estimates;
- notes enrichment changes presentation only.

## Single-source and fallback paths

- **Raw PoB2 code / pobb.in raw text / XML file only:**

  ```bash
  python "$SKILL_DIR/scripts/pob_to_build.py" --pob "$WORK/code.txt" --out "$WORK/out/builds" \
    --slug 01-endgame --name "My Build" --link "<source url>"
  ```

  This decodes the code, maps tree/skills/items, writes `.build` + `.pob.txt` + `pob_summary.json`. For pobb.in use `https://pobb.in/<id>/raw` with a normal browser UA; if a link is unsupported, ask the user to paste the raw PoB code.
- **Only a Mobalytics or Maxroll guide (no endgame link):** run `make_mobalytics.py` or `make_maxroll.py`, optionally `enrich_build_notes.py`, then call `compose_plan.py --guide <summary.json>` **without** `--endgame`. It produces a guide-only plan with every stage and no invented endgame section.
- **Missing data / private page:** poe.ninja profiles can be private and Cloudflare may block headless fetch; Maxroll pages usually fetch with a browser UA. If a page fails, ask the user to copy the needed fields/downloads from their own browser. Never guess values.
- **Mobalytics page structure changed:** the script locates the document anywhere in `__PRELOADED_STATE__` (`data.buildVariants` + `data.pobCode` + `content`); if pairing fails, inspect the downloaded ZIP names and pass the extracted folder as `--zip`.
- **Maxroll export panel changed:** the export buttons are the `<button>` elements inside the panel whose text starts with the profile name and contains `variant` (e.g. `Endgame 1 variant Endgame (Lv.1+)`). They download a `.build` via a blob; after each click the panel closes, so reopen `In-game Build Planner → Export a build file`.
- **Path of Building codes/links:** raw PoB2 codes, `pob_to_build.py` for a single build; `pobb.in/<id>/raw`, `poe.ninja/poe2/pob/...` and Maxroll PoB links can be opened in a browser and their generated code copied. No structured leveling stages exist in a single code unless it contains multiple loadouts.

## Files in this skill

- `scripts/poe2lib.py` — shared library: GGG tree/gem lookups, PoB2 codec/parser (including Weapon Set III), PoB→`.build`, `.build` normaliser/validator, `plain_note_text` ASCII/brace sanitiser, `point_math` helpers, and shared range/slug/anomaly/route helpers.
- `scripts/make_mobalytics.py` — Mobalytics state + ZIP → normalized stage `.build` files + summary (actual variant order, explicit vs derived/unknown level metadata, guide sections, quest rewards, variant descriptions/widget notes, jewels, active variant from URL, anomaly flags, `--config`).
- `scripts/make_maxroll.py` — Maxroll guide/planner pages + `Export a build file` downloads → cleaned per-profile `.build` files + summary + cleaned guide sections (correct author/date handling, profile `buildMetadata.minLevel` explicit bands, no heuristic bands in `.build`, `--config` stage metadata, rotation/widget notes, stale note-node heuristic + missing-ascendancy + ascendancy front-loading + unknown support gem flags, gear-reference extraction with `--gear-json` and opt-in `--inject-gear`).
- `scripts/maxroll_full_notes.py` — generates a complete-guide notes config for `enrich_build_notes.py` from a Maxroll summary + guide/planner HTML (rotations, gearing/defence/trap/crafting, campaign progression, uniques, extra tips/What to Cut/gem changes, ascendancy, FAQ, endgame coins/swords/mana, point-math/validator notes, bundled level bands); `--config` merges curated briefs/ascendancy/skill notes.
- `scripts/enrich_build_notes.py` — embed plain-ASCII guide notes (description + `skills[].additional_text`) into stage `.build` files for SolvedExile's Notes tab / game tooltips; auto-composes from the summary or uses `--notes-config` (generate a complete-guide config with `maxroll_full_notes.py`, optionally merged with curated skill notes); backs up clean builds; never changes passives/skills/inventory.
- `scripts/make_poeninja.py` — poe.ninja PoB2 code + Build Planner `.build` → cleaned/merged endgame `.build` + `.pob.txt` + summary.
- `scripts/compose_plan.py` — one or more guide summaries (+ optional endgame summary) → step-by-step Markdown plan + manifest; multi-source routes, parallel options (03a/03b), guide reference + "More from the guide" sections, gear references and gear checklists with Level band column, variant comparisons, point math, anomaly labels.
- `scripts/pob_to_build.py` — generic PoB2 code/XML → `.build` converter (fallback).
- `scripts/validate_build.py` — validator CLI (accepts files, folders, or glob patterns).
- `assets/ggg_skilltree.json.gz` — GGG 1.0 passive-tree export (fetched 2026-12-16).
- `assets/gem_db.json.gz` — compact gem metadata derived from Path of Building 2 v0.26.0 `Data/Gems.lua`.
- `references/formats-and-platforms.md`, `references/browser-recipes.md` — format facts, site quirks, config schemas, browser snippets, sources.

## Data refresh (when a new PoE 2 patch changes the tree/gems)

Replace `assets/ggg_skilltree.json.gz` from `https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/main/data.json` and regenerate `assets/gem_db.json.gz` from PoB2's `src/Data/Gems.lua` (format: blocks keyed by metadata path with `name`, optional `baseTypeName`, `gameId`, `variantId`, `skillId`, `gemType`, `tier`, `maxLevel`, `reqStr`, `reqDex`, `reqInt`). Then update the "Checked" date in `references/formats-and-platforms.md` and re-validate the sample outputs. Until refreshed, gems newer than the PoB2 v0.26.0 snapshot (e.g. `Metadata/Items/Gems/SupportGemBreakPosture` "Break Posture") validate with a warning and are flagged `support_gem_not_in_bundled_db` — keep the exported ID and note it.
