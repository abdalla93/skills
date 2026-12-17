---
name: poe2-build-planner
description: Turn Path of Exile 2 build links (Mobalytics guides, Maxroll guides/planners, poe.ninja characters, PoB2 codes) into a step-by-step leveling-to-endgame build plan with importable in-game `.build` files for GGG's Build Planner and SolvedExile/PoB2-ready codes. Use when the user gives one or more PoE 2 build links and asks for a planner, build steps, `.build` exports, or says they want it to work in the game and/or SolvedExile.
---

# Skill: poe2-build-planner

Build a complete, stage-by-stage Path of Exile 2 build from the links the user supplies. Supported inputs: **Mobalytics guides, Maxroll guides/planners, poe.ninja characters, and raw PoB2 codes/XML** — either an early guide + endgame link, a single source, or **multiple sources** (e.g. two Maxroll planner URLs, or a Mobalytics guide plus a Maxroll planner as alternative endgame options). Output a Markdown plan, game-ready `.build` files for every stage, and a SolvedExile/PoB2 code when a source provides one.

Read `references/formats-and-platforms.md` once before acting if you are unfamiliar with `.build`, PoB2 codes, Mobalytics, Maxroll, poe.ninja, or SolvedExile. `references/browser-recipes.md` has copy-paste browser snippets for extracting data and verifying imports.

## Rules that prevent bad output

- **The game only reads `.build` JSON.** SolvedExile is not the same thing: it accepts raw PoB2 codes/links, PoB2 XML, and `.build` files (which it opens as **guide builds** at Lv 100 with **0 DPS** and incomplete stats — even when gear hints are present, they are only *Suggested* items). Never call a SolvedExile link a game import, or a `.build` file a PoB code.
- **Do not call poe.ninja internal APIs.** Its docs say the builds/profiles API is internal and not for third-party use. Open the user's page in a browser, read the on-page PoB code field, and use the page's own Build Planner download.
- **Never fabricate synthetic PoB2 codes.** Maxroll planners export `.build` only; Mobalytics `pobCode` can be empty (and the Path of Building Code widget can have no code). Keep `pob_code: null`, say plainly no PoB2 code is available, and do not present notes enrichment or gear hints as improving SolvedExile DPS. Full DPS requires a real PoB2 code or manual items/gems/config in SolvedExile/PoB2.
- **Mobalytics' page PoB code can be stale or empty — guide-specific, not universal.** On one Arctic Druid guide it was `treeVersion 0_5` while the variant `.build` ZIP was 1.0; on a Duelist guide it was valid 1.0; on the 2026-12-17 Shadow Assassin guide `pobCode` was empty. Prefer the ZIP `.build` files + `window.__PRELOADED_STATE__`; ignore or flag an old/empty embedded PoB code.
- **Mobalytics `.build` exports are authoritative for passives/skills/gear.** They have **no `Allocation Step` notes** (passive order is tree order, not a levelling sequence). Guide-state `priorityList` can use old/alternate node names (same IDs) and must not drive the plan; the script flags stale/missing priority names and tree mismatches. Early exports can front-load all 8 ascendancy nodes even though only 4 ascendancy points are obtainable in the campaign — flag it in the plan.
- **Maxroll exports its own per-profile `.build` files.** Use Maxroll's **In-game Build Planner → Export a build file** downloads (Campaign / Maps / Endgame, …) instead of re-deriving stage files from planner JSON. The `.build` export is the resolved stage (passive `history` is an operation log, not the tree). Maxroll `.build` files already include allocation-step notes and weapon-set tags.
- **Do not invent level bands.** Only ranges written in a variant/profile title (e.g. `Lvl 1-30`, `Level 16-51`) are explicit. Maxroll profile names like `Until Eclipse`, `Rare Daggers`, `Belmund's Bane version` and Mobalytics titles like `Early Maps`, `Endgame Crit`, `BiS` carry no level band: leave them `unknown` or supply derived bands via `--config` (labelled derived). Never bake a heuristic/derived band into a `.build` description; neutral text is used unless the range is explicit or config-marked explicit. `compose_plan.py` prints passive-point math for unknown/derived bands (99 level-up points + 24/26 campaign points = 123/125 regular points; 8 ascendancy points separate).
- **Maxroll high-level planner exports can have 0 `inventory_slots`** even though the planner state holds gear (`equipment.variants[active].items` + `outer.items`). `make_maxroll.py` warns, extracts a separate `gear_reference` for the plan (planner state + optional browser tooltip JSON via `--gear-json`), and injects hints into `.build` only when `--inject-gear` is explicitly passed. Low-level Maxroll exports usually carry base + stat-priority hints only; treat low- and high-level planner exports separately.
- **Detect and flag source quirks instead of blindly following them:** a Maxroll profile export omitting all ascendancy nodes while siblings have them (keep ascendancy from the other stage); planner widget notes naming nodes absent from GGG 1.0 (cross-checked against bundled tree data); stale priority names; campaign front-loading; 0 inventory slots. All appear as `Source-data flags` in the plan.
- **Slot-id conventions differ by exporter and are not verified in the 1.0 client:** Mobalytics writes charms as `Charm1` x=0–2, Maxroll writes them as `Trinket1` x=2–4, PoB2 writes them as `Flask1` x=2–4. Preserve Maxroll's ids for Maxroll stages; Mobalytics stages are normalised to `Flask1` x=2–4; endgame `.build` merged from PoB2 uses `Flask1`. Say this plainly rather than claiming one convention is confirmed in-game.
- **poe.ninja's Build Planner export has no items and carries quest-flag pseudo-passives.** Strip `QuestFlagRewardPassive*` ids and merge gear hints from the PoB2 code.
- **1.0 tree data only.** Passives are validated against GGG's 1.0 skill-tree export (latest upstream commit is still labelled "1.0.0 preview"; IDs matched live Mobalytics samples; PoB2 v0.26 switched to the same GGG string IDs). `weapon_set` 3 is accepted and PoB `<WeaponSet3>` is read, although GGG's docs still say 0–2. If a link is for an older patch, say which nodes are missing instead of guessing.
- **Notes are plain ASCII with no brace markup.** SolvedExile's guide-build **Notes** tab renders `description` + each skill's `additional_text` (then gear hints / allocation steps). `enrich_build_notes.py` embeds guide sections/rotations/quest rewards into those fields; this improves the guide preview only, never DPS. Keep passives/skill ids/supports/inventory identical when enriching.

## Workflow

Let `SKILL_DIR` be this skill's directory and `WORK` a fresh folder in the user's workspace. Use `python` (3.10+, stdlib only). On Windows, PowerShell paths with `\` are fine; Python does not expand `*.build` on its own, so pass **files, a folder, or a quoted glob** to `validate_build.py` (it expands folders/globs), e.g. `python "$SKILL_DIR/scripts/validate_build.py" "$WORK/out/builds"` or `Get-ChildItem "$WORK/out/builds" -Filter *.build | ForEach-Object { $_.FullName }`.

### 1. Decide the mode

- **Guide only (Mobalytics or Maxroll):** run step 2 or 3, then compose in **guide-only mode** (`compose_plan.py --guide <summary.json>` without `--endgame`). The plan ends at the guide's final variant. You can optionally run `enrich_build_notes.py` before composing.
- **Multiple guide/planner sources (common):**
  - Two Maxroll planner URLs (e.g. a low-level planner with leveling profiles + a high-level planner with endgame profiles): run step 3 for each, give them the **same `route_name`** (primary) in their `--config`, mark alternative endgame profiles with `code` like `03a` / `03b`, `variant_type: "endgame"` and a shared `parallel_group`; then pass both summaries to `compose_plan.py` with repeated `--guide`. Stages concatenate along the route; the `03a`/`03b` pair renders as parallel options, not a sequence.
  - Genuinely different endgame builds (e.g. Mobalytics cold-crit route vs Maxroll physical/impale route): give each summary a distinct `route_name` (use `route_role`: `primary` / `alternative`) and pass both `--guide` summaries. `compose_plan.py` renders separate route sections and does not force them into one chain.
- **Early guide link + poe.ninja endgame link:** guide summary + `--endgame poeninja_summary.json` → full staged plan with transition/pivot section.
- **Only a poe.ninja character or a PoB2 code:** run step 4 (or `pob_to_build.py` for a raw PoB code), validate, and deliver the `.build` + `.pob.txt` + a short summary. Explain that a single endgame snapshot has no leveling stages; ask for a leveling guide link if the user wants a low-level-to-endgame path.

### 2. Extract a Mobalytics guide

1. Open the guide URL in the browser (keep the exact URL — a `?ws-…=activeVariantId%2C6` style query selects the active variant and is captured by the script). Save `window.__PRELOADED_STATE__` and download the **Download Build File** ZIP using the snippets in `references/browser-recipes.md` §1. Copy both files from the browser downloads folder into `WORK`.
2. Optional stage config (`--config`) for derived level bands, labels/codes/order/variant types/route — do not put guessed bands in the `.build` files themselves:
   ```json
   {"route_name": "Mobalytics cold-crit route", "route_role": "primary",
    "stages": [{"title": "Early Maps", "code": "M04", "level_range": "~65-78", "level": 78,
                "level_source": "derived", "level_note": "guide transitions to Endgame Crit at Lv 78+"}]}
   ```
3. Run:

```bash
python "$SKILL_DIR/scripts/make_mobalytics.py" \
  --state "$WORK/mobalytics-state.json" --zip "$WORK/guide-builds.zip" \
  --url "<guide url>" --out "$WORK/out/builds" --suffix oracle \
  [--config "$WORK/moba-config.json"]
```

   The script writes one normalized `.build` per non-empty variant, skipping placeholder variants (`My Character`), **preserving the actual guide variant order** (`buildVariants.values` / `childrenVariants`), parsing only explicit `Level A-B` / `Level A+` title ranges, and writing `mobalytics_summary.json`. It extracts guide sections (`Build Overview`, `How it Plays`, `How it Scales`, `FAQ`, `Ascendancy`), Quest Rewards (`data.questRewards.quests`, sorted and tidied), variant descriptions/widget notes, jewels from planner state, active variant from the URL, and per-stage anomaly flags. Check the printed stage lines (order, flags) and `tree_matches_guide_state` in the summary.
4. Optional notes enrichment (recommended once builds validate): embeds plain-ASCII stage brief, How it Scales, rotations/priorities, FAQ, Ascendancy and distributed Quest Rewards into `description`; add `--notes-config` for custom per-stage/per-skill notes. It keeps a clean backup and does not touch passives/skills/inventory:

```bash
python "$SKILL_DIR/scripts/enrich_build_notes.py" \
  --summary "$WORK/out/builds/mobalytics_summary.json" --backup-dir "$WORK/clean-builds" \
  [--notes-config "$WORK/notes-config.json"]
```

### 3. Extract a Maxroll guide or planner

Maxroll pages are Remix apps and are fetchable with a normal browser UA; the planner state is in `window.__remixContext`. The `.build` exports come from the page's own UI.

1. Open the guide URL (or the planner URL directly, e.g. `https://maxroll.gg/poe2/planner/<id>`). `make_maxroll.py` can fetch both pages itself; if fetching is blocked, save the HTML from a browser and pass `--guide-html` / `--planner-html`.
2. On the planner page click **In-game Build Planner** → **Export a build file**, then click each profile button (`Campaign`, `Maps`, `Endgame`, …). Each click downloads `<Guide> - <Profile>.build` and closes the export panel — reopen the menu for the next profile. See `references/browser-recipes.md` §3 for the exact JS snippet. Collect the downloaded `.build` files in `WORK/maxroll-builds/`.
3. If the planner's `.build` exports have **0 `inventory_slots`** (common for high-level planners), optionally capture paperdoll hover tooltips (item image at `rect.left+8, rect.top+8` inside `.poe2-PaperdollSlot`; for `Weapon2` first click `.equipment_SwapButton__JHw3j`, which adds `.equipment_swapped__AWZd6`) into a JSON file per profile and pass it with `--gear-json`. See `references/browser-recipes.md` §3 step 5 for the JSON shape.
4. Optional stage config (`--config`) for labels, stage codes (`01`, `03a`, `03b`), order, level bands (`level_source: "derived"`), variant type (`leveling`/`endgame`/`alternative`), `parallel_group`, route name/role, author. Example:
   ```json
   {"author": "skryah", "route_name": "Maxroll physical/impale route", "route_role": "primary",
    "stages": [
      {"profile": "Until Eclipse", "code": "01", "label": "Until Eclipse", "order": 1, "level_range": "1-51", "level_source": "derived", "level_note": "Take Eclipse at Lv 52."},
      {"profile": "After Eclipse", "code": "02", "label": "After Eclipse", "order": 2, "level_range": "52-80", "level_source": "derived", "level_note": "97-point tree ~Lv 74 with all campaign points."},
      {"profile": "Rare Daggers", "code": "03a", "label": "Endgame A: Rare Daggers", "order": 3, "level_range": "90-100", "level_source": "derived", "variant_type": "endgame", "parallel_group": "endgame"},
      {"profile": "Belmund's Bane version", "code": "03b", "label": "Endgame B: Belmund's Bane version", "order": 4, "level_range": "90-100", "level_source": "derived", "variant_type": "endgame", "parallel_group": "endgame", "is_default": true}
    ]}
   ```
   The endgame profiles must share the same `parallel_group` value to render as `03a` / `03b` options.
   Without `--config`, profiles with no explicit `Lvl A-B` title range get `level: null` and a neutral `.build` description (no invented target level).
5. Run:

```bash
python "$SKILL_DIR/scripts/make_maxroll.py" \
  --url "<guide or planner url>" --out "$WORK/out/builds" \
  --builds-dir "$WORK/maxroll-builds" \
  [--config "$WORK/maxroll-config.json"] \
  [--gear-json "$WORK/gear-profile1.json" --gear-json "$WORK/gear-profile2.json"] \
  [--page-updated YYYY-MM-DD] [--author name] [--name "Build name"] [--inject-gear]
```

   Or pass individual `--build` files. Outputs `<code>-<label>.build` per matched profile (validated, renamed, with Maxroll's allocation-step notes and gear priorities preserved) + `maxroll_summary.json`. Maxroll `.build` files keep Maxroll's slot ids (`Trinket1` for charms, `Flask1` 0/1 for flasks). The script resolves author correctly (page metadata → profile user → outer author user nickname → contentCreator → "Maxroll"), records both the planner UTC timestamp and display/updated date, extracts widget notes/rotations, flags missing ascendancy vs sibling profiles, flags stale widget-note node names against the 1.0 tree, warns on 0 inventory_slots and builds a gear reference for the plan (not the `.build` unless `--inject-gear` is explicitly passed).

### 4. Extract a poe.ninja character

1. Open the user's character URL in the browser; wait past Cloudflare (`Just a moment...`) until the title is `Builds - <name> - Path of Exile 2 - poe.ninja`.
2. Save the value of `input[aria-label="Import code for Path of Building"]` as `poeninja-pob.txt` (it is the full PoB2 code).
3. Click **Build Planner**, then **Download .build** in its dialog; save the downloaded `.build` as `poeninja.build`. See `references/browser-recipes.md` §2.
4. Run:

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

- `--moba` is kept as an alias of `--guide`; `--guide` is repeatable. Sources sharing `route.name` merge into one route (sequential); distinct route names become alternative routes. Stages sharing `parallel_group` render as parallel options (e.g. `03a` / `03b`) with an options table and per-option comparison, never as a sequential chain. Use `--title` to override the composed plan title.
- The plan includes source links with author/date notes and active-variant capture, format reality check (no PoB2 code when absent), stage map, routes/options summary, import instructions, guide reference sections (How it Plays, How it Scales, Ascendancy, Quest Rewards table, FAQ), per-stage variant descriptions, source-data flags, passive diff vs previous stage, same-tree variant comparisons (support/gear/rotation differences), allocation steps, gem tables, skill usage notes when embedded, guide widget notes/rotations when new, gear checklists or extracted gear references, jewels from planner state, and point math for unknown/derived level bands.
- With `--endgame` it adds endgame stats, gear, skills and a transition/pivot section (same ascendancy → no respec; same base class + different ascendancy → ascendancy-change steps + tree/skill/gear diffs; different base class → warns a new character is required).
- Add `--solvedexile-link "<url>"` once you have verified a SolvedExile snapshot link for the endgame build (step 6).

### 6. Verify

1. **Files:** run `python "$SKILL_DIR/scripts/validate_build.py" "$WORK/out/builds"` (folder), or list files, or quote a glob. The validator expands folders/globs. Expect 0 errors and 0 warnings for cleaned outputs (the validator knows about legacy ids, so warnings here mean something needs fixing). `inventory_slots: []` and omitting the key are both valid.
2. **Notes enrichment check (if used):** `enrich_build_notes.py` prints description lengths and validation per stage; confirm passives/skills/inventory counts are unchanged versus the backup and ASCII-only is true.
3. **SolvedExile, endgame PoB2 code (do this when browser tools exist):** open `https://app.solvedexile.com/poe2` → `Builds` → `Import` → paste `05-endgame-shaman.pob.txt` → `Import as new build` → confirm the title becomes `Lv.<level> <MainSkill> <Ascendancy> (<DPS> DPS) — Solved Exile` and stats are populated. Optionally click `Share` → `Copy link` and pass that URL to `compose_plan.py --solvedexile-link` (see `references/browser-recipes.md` §4). Anonymous links are snapshots; keep the `.pob.txt`.
4. **SolvedExile, stage `.build` files:** click `[data-testid="desk-builds-button"]`, wait and verify `input[data-testid="build-import-file-input"]` exists, upload via `preview_act`, wait for the preview, click `[data-testid="poe2-planner-import-confirm"]` (Open guide build), and `Discard` if replacing a build. Preview tabs may switch to a 472 px mobile layout (`header-more-button` → `header-more-import`) or vanish — reopen if needed. **Expect every `.build` to open at Lv 100 with 0 DPS**, gear hints shown only as *Suggested* items, and guide-import point/set counts that can differ from raw entries (SolvedExile's own interpretation). Warnings like "Dropped N passives disconnected by the 1.0 passive tree", "Gem unavailable in the current data: …", and attribute/Spirit warnings from unequipped gear hints (e.g. Strength 17/40, Intelligence 21/85, unreserved Spirit −100/163) are normal guide-import artifacts. Open the **Notes** tab to confirm embedded notes render (name, author, link, description, per-skill `additional_text`, then gear hints/allocation steps). Do not present this as a full calculation.
5. **In-game:** the environment usually has no PoE 2 client. Validate the JSON and state clearly in your reply that in-game loading was not run in this environment (unless the user confirms it).

### 7. Deliver

Final folder layout (multi-route/multi-source plans may use route prefixes or subfolders):

```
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

In the reply, give the plan path, the stage files, the verified SolvedExile result/link (or say plainly what could not be tested), and the source-specific caveats: an ascendancy switch within the same base class is a respec; a different base class needs a new character; `.build` has no structured gem levels/quality or rolled items (a real PoB2 `.pob.txt` is the full-stat import); sources without a PoB2 code produce guide-build previews only (0 DPS); derived/unknown level bands are estimates; notes enrichment changes presentation only.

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

- `scripts/poe2lib.py` — shared library: GGG tree/gem lookups, PoB2 codec/parser (including Weapon Set III), PoB→`.build`, `.build` normaliser/validator, `plain_note_text` ASCII/brace sanitiser, `point_math` helpers.
- `scripts/make_mobalytics.py` — Mobalytics state + ZIP → normalized stage `.build` files + summary (actual variant order, explicit vs derived/unknown level metadata, guide sections, quest rewards, variant descriptions/widget notes, jewels, active variant from URL, anomaly flags, `--config`).
- `scripts/make_maxroll.py` — Maxroll guide/planner pages + `Export a build file` downloads → cleaned per-profile `.build` files + summary + guide sections (correct author/date handling, no heuristic level bands in `.build`, `--config` stage metadata, rotation/widget notes, stale note-node and missing-ascendancy flags, gear-reference extraction with `--gear-json` and opt-in `--inject-gear`).
- `scripts/enrich_build_notes.py` — embed plain-ASCII guide notes (description + `skills[].additional_text`) into stage `.build` files for SolvedExile's Notes tab / game tooltips; auto-composes from the summary or uses `--notes-config`; backs up clean builds; never changes passives/skills/inventory.
- `scripts/make_poeninja.py` — poe.ninja PoB2 code + Build Planner `.build` → cleaned/merged endgame `.build` + `.pob.txt` + summary.
- `scripts/compose_plan.py` — one or more guide summaries (+ optional endgame summary) → step-by-step Markdown plan + manifest; multi-source routes, parallel options (03a/03b), guide reference sections, gear references, variant comparisons, point math.
- `scripts/pob_to_build.py` — generic PoB2 code/XML → `.build` converter (fallback).
- `scripts/validate_build.py` — validator CLI (accepts files, folders, or glob patterns).
- `assets/ggg_skilltree.json.gz` — GGG 1.0 passive-tree export (fetched 2026-12-16).
- `assets/gem_db.json.gz` — compact gem metadata derived from Path of Building 2 v0.26.0 `Data/Gems.lua`.
- `references/formats-and-platforms.md`, `references/browser-recipes.md` — format facts, site quirks, config schemas, browser snippets, sources.

## Data refresh (when a new PoE 2 patch changes the tree/gems)

Replace `assets/ggg_skilltree.json.gz` from `https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/main/data.json` and regenerate `assets/gem_db.json.gz` from PoB2's `src/Data/Gems.lua` (format: blocks keyed by metadata path with `name`, `gameId`, `variantId`, `grantedEffectId`, `gemType`, `Tier`, `naturalMaxLevel`). Then update the "Checked" date in `references/formats-and-platforms.md` and re-validate the sample outputs.
