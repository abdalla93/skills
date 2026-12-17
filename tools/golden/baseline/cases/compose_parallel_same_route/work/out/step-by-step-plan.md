# PoE 2 Step-by-Step Build Plan: Route A Guide + Route B Guide

A stage-by-stage **game `.build` plan** composed from 2 sources. Each stage file goes into the in-game Build Planner folder (or account upload); the same `.build` files import into **SolvedExile** as guide builds. No separate endgame PoB2 snapshot was supplied, so the plan ends at the supplied guide/planner targets.

**How to read this plan:** parallel/alternative endgame options are labelled with the same stage number and letter suffixes (e.g. 03a / 03b) — pick one option, they are not a sequential chain.

## Sources (PoE 2 1.0; dates from source snapshots)

- **Guide build — Maxroll `S1`:** [Route A Guide](https://maxroll.gg/poe2/planner/route-a) by **Author A** — updated `2026-12-15`. Variants/profiles used: `01` Route A Start, `02` Route A Empty Gear.
- **Guide build — Maxroll `S2`:** [Route B Guide](https://maxroll.gg/poe2/planner/route-b) by **Author B** — updated `2026-12-16`. Variants/profiles used: `03` Route B Same Gear Ref, `04a` Endgame A, `04b` Endgame B, `05` After Options.
- **Tree names / gem IDs:** GGG's 1.0 passive-tree export (`grindinggear/poe2-skilltree-export`) and Path of Building 2's 1.0 gem data.

> **Level-band note:** Only level ranges written in a variant title, in the planner profile metadata (`buildMetadata.minLevel`: Maxroll's export panel shows the profile as `<name> (Lv.N+)`), or marked `explicit` in config are stated by the source. Bands labelled **derived** are estimates from the stage config or passive-point arithmetic; **not stated** means the source export has no character-level label (Maxroll `.build` files typically tag every entry `level_interval: [0, 100]`, though one export can bundle several gear/skill level bands). **Point math:** 99 points from levels 2–100 + 24 standard campaign quest points (26 with the two extra single-point rewards) = up to **123 / 125 regular points**; the **8 ascendancy points are separate** (4 in the campaign + 4 from endgame trials).

## Format reality check

| Thing | What it is | Use it in |
|---|---|---|
| `.build` (JSON) | GGG's official Build Planner format. Highlights passives, ascendancy, gems/supports and gear hints in the game. | Path of Exile 2. Also accepted by SolvedExile as a *guide build* (tree, skills, gear hints; opens at the Character level chosen in the import preview, default Lv 100, with incomplete stats / 0 DPS). |
| `.pob.txt` (PoB2 code) | Path of Building 2 export code (zlib-compressed XML). Full tree, gems, items and config. | Path of Building 2, SolvedExile. Needed for full SolvedExile calculations. |
| SolvedExile share link (`app.solvedexile.com/b/...` or `#b=...`) | SolvedExile's own saved snapshot from Share -> Copy link. | SolvedExile only; the game cannot read it. |

SolvedExile and the in-game Build Planner are **not the same system**. SolvedExile reads raw PoB2 codes/links, XML and `.build` files; the game only reads `.build` files (or account subscriptions).

**No PoB2 code is available from the supplied source(s).** Maxroll planners export `.build` files only, and Mobalytics guides may have an empty `pobCode` / no code in the Path of Building Code widget. No synthetic PoB2 code was generated, so there is **no `.pob.txt`** and **no full-stat SolvedExile calculation** in this bundle. `.build` guide imports compute 0 DPS; full DPS requires a real PoB2 code or manual gear/gem/config setup in SolvedExile or PoB2.

Guide notes can optionally be embedded into stage `.build` descriptions and `skills[].additional_text` with `scripts/enrich_build_notes.py`; SolvedExile's Notes tab displays them automatically after a guide import. Notes improve the guide preview only, not DPS.

## Stage map

### Routes and options

- **Parallel stage options 04a / 04b (endgame):** `04a` Endgame A vs `04b` Endgame B — pick ONE option, they are not sequential steps. They share the same passive tree.

Stages with the same stage number and letter suffix (e.g. `03a` / `03b`) are **parallel/alternative options**, not a sequence: choose one. Sequential stages are played in order.

| # | Source | Stage | Level target | Ascendancy | Passives (unique) | Active skill groups | File for the game | SolvedExile |
|---|---|---|---|---|---|---|---|---|
| **01** | S1 | Route A Start | ~1-10 | Oracle (Druid) | 17 total = 14 main/asc + 2 WS1 + 1 WS2 | 2 | [`builds/01-route-a-start.build`](builds/01-route-a-start.build) | Import `builds/01-route-a-start.build` as a guide build |
| **02** | S1 | Route A Empty Gear | ~40-50 (derived) | Oracle (Druid) | 17 total = 14 main/asc + 2 WS1 + 1 WS2 | 0 | [`builds/02-route-a-empty-gear.build`](builds/02-route-a-empty-gear.build) | Import `builds/02-route-a-empty-gear.build` as a guide build |
| **03** | S2 | Route B Same Gear Ref | ~50-60 (derived) | Oracle (Druid) | 17 total = 14 main/asc + 2 WS1 + 1 WS2 | 0 | [`builds/03-route-b-same-gear-ref.build`](builds/03-route-b-same-gear-ref.build) | Import `builds/03-route-b-same-gear-ref.build` as a guide build |
| **04a** | S2 | Endgame A | ~80-100 (derived) | Shaman (Druid) | 21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 | 1 | [`builds/04a-endgame-a.build`](builds/04a-endgame-a.build) | Import `builds/04a-endgame-a.build` as a guide build |
| **04b** | S2 | Endgame B | ~80-100 (derived) | Shaman (Druid) | 21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 | 1 | [`builds/04b-endgame-b.build`](builds/04b-endgame-b.build) | Import `builds/04b-endgame-b.build` as a guide build |
| **05** | S2 | After Options | ~80-100 (derived) | Shaman (Druid) | 21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 | 0 | [`builds/05-after-options.build`](builds/05-after-options.build) | Import `builds/05-after-options.build` as a guide build |

### How to import

- **In-game, PC / Steam Deck:** copy the stage `.build` file into `Documents/My Games/Path of Exile 2/BuildPlanner` (Steam Deck: `/home/deck/.local/share/Steam/steamapps/compatdata/2315204395/pfx/drive_c/users/steamuser/Documents/My Games/Path of Exile 2/BuildPlanner`). Put it directly in that folder, not a subfolder. In game open the Passive Skill Tree (`P`), click the Build Planner button at the top-left and pick the stage.
- **In-game, console or account upload:** upload the `.build` at `pathofexile2.com/my-account/builds/upload`; it then syncs to the game.
- **SolvedExile:** `Builds -> Import -> Paste a build` (or `File`), choose Path of Exile 2, paste a PoB code or drop/select a `.build`. Guide `.build` files open as guide builds at the **Character level** set in the import preview (default 100): nothing is equipped and DPS is 0, and gear hints appear only in the **Items** tab as collapsed **Suggested** rows under the **Empty** slots, filtered to the level band that contains that level (set it to your level so the right band's hints show; a Weapon Set 2 hint such as a trap switch shows only with the **II** toggle). Notes embedded in a `.build` render in the **Notes** tab after import. No full PoB code is included in this bundle unless a source provides one.

## How the build plays (from the guide)

**How it Plays — S1**

Play style paragraph.

**Guide strengths — S1:** Fast clear, Cheap start

**Guide weaknesses — S1:** Squishy early

**How it Plays — S2**

Play style paragraph.

**Guide strengths — S2:** Fast clear, Cheap start

**Guide weaknesses — S2:** Squishy early

### Guide reference: How it Scales — S1

Scaling paragraph from the guide.

### Guide reference: Ascendancy — S1

Ascendancy paragraph from the guide.

### Guide reference: Ascendancy — S1

Ascendancy overview paragraph.

### Guide reference: Quest Rewards — S1

Quest rewards intro paragraph.

3 quest-reward entries are listed by the guide (Act 1 1, Act 2 1, Act 4 1). Some quests offer alternative rewards in game; the table lists the guide's listed picks.

| Act | Area | Quest / source | Listed reward |
|---|---|---|---|
| Act 1 | Clearfell | Wounded Beast | +1 Passive Skill Point |
| Act 2 | Vastiri | Trail | +1 Passive Skill Point |
| Act 4 | King's March | Heart | +2 Weapon Set Points; Skill Gem (Lv 13) |

### Guide reference: FAQ — S1

Q: Is it cheap?
A: Yes.

### More from the guide: End of Act 4: Dropping Traps and Getting Eclipse — S1

Extra act 4 section.

### More from the guide: Guide changelog (recent updates) — S1

Changelog text.

### Guide reference: How it Scales — S2

Scaling paragraph from the guide.

### Guide reference: Ascendancy — S2

Ascendancy paragraph from the guide.

### Guide reference: Ascendancy — S2

Ascendancy overview paragraph.

### Guide reference: Quest Rewards — S2

Quest rewards intro paragraph.

3 quest-reward entries are listed by the guide (Act 1 1, Act 2 1, Act 4 1). Some quests offer alternative rewards in game; the table lists the guide's listed picks.

| Act | Area | Quest / source | Listed reward |
|---|---|---|---|
| Act 1 | Clearfell | Wounded Beast | +1 Passive Skill Point |
| Act 2 | Vastiri | Trail | +1 Passive Skill Point |
| Act 4 | King's March | Heart | +2 Weapon Set Points; Skill Gem (Lv 13) |

### Guide reference: FAQ — S2

Q: Is it cheap?
A: Yes.

### More from the guide: End of Act 4: Dropping Traps and Getting Eclipse — S2

Extra act 4 section.

### More from the guide: Guide changelog (recent updates) — S2

Changelog text.

## Stage 01 — Route A Start (level ~1-10) · Oracle (Druid)

**File for the game:** [`builds/01-route-a-start.build`](builds/01-route-a-start.build) · **Source variant:** `Route A Start` — Maxroll `S1` [Route A Guide](https://maxroll.gg/poe2/planner/route-a). Representative level for calculations: 10 (from title).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Level range taken from the guide/variant title: ~1-10. Point math: **13 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Passive tree (17 total = 14 main/asc + 2 WS1 + 1 WS2 unique passives):**

- Count: **17** unique passives (14 main/ascendancy, 2 WS1, 1 WS2).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: **Entwined Realities**, **The Unseen Path** (4 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**.
- Weapon set 1: 2 points. New this stage: 2 points.
- Weapon set 2: 1 points. New this stage: 1 points.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Sandblast** | 16 | Abiding Hex, Fire Attunement | Abiding Hex, Fire Attunement |
| **Shroud** | start | Rapid Attacks | Rapid Attacks |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).
Listed in this stage's export but with a later level requirement: Sandblast (level 16) — add them when available.

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Sandblast:** Main skill note.
- **Shroud:** Utility note.

**Guide widget — Skill gems / rotations:**

Shared rotation note.

**Gear checklist for this stage:**

| Slot | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|
| Weapon (set 1) | Winter's Bite | Adds 10 to 20 Physical Damage; crafted +20% Critical Damage Bonus; Critical Damage Bonus |
| Off-hand (set 1) | RARE - Rare Shield "Bastion" | +20 to maximum Life; - 5% to all Resistances |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

## Stage 02 — Route A Empty Gear (derived level target ~40-50) · Oracle (Druid)

**File for the game:** [`builds/02-route-a-empty-gear.build`](builds/02-route-a-empty-gear.build) · **Source variant:** `Route A Empty Gear` — Maxroll `S1` [Route A Guide](https://maxroll.gg/poe2/planner/route-a). Representative level for calculations: 45 (from config).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Target band ~40-50 is **derived/user-configured**, not stated in the variant title. Point math: **13 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Changes vs previous stage (Stage 01 → Stage 02):**

- **Passive tree:** identical to 01 (17 entries).
- **Skill / support differences vs 01:** dropped skill(s): Sandblast, Shroud.
- **Gear differences vs 01:** Off-hand (set 1): - RARE - Rare Shield "Bastion"; Ring 2: + Iron Ring (Ring2); Weapon (set 1): Winter's Bite → Winter's Bite (DaggerUnique); Weapon (set 2): + Gothic Sword.
- **Rotation / skill notes:** differ from 01 (see each stage's widget notes).

**Passive tree (17 total = 14 main/asc + 2 WS1 + 1 WS2 unique passives):**

- Count: **17** unique passives (14 main/ascendancy, 2 WS1, 1 WS2).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: **Entwined Realities**, **The Unseen Path** (4 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**.
- Weapon set 1: 2 points.
- Weapon set 2: 1 points.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Gear reference (NOT in the `.build` — Maxroll's export has 0 `inventory_slots`):** source = `planner_tooltips+planner_state`. Extracted from the planner state and/or browser hover tooltips; the `.build` stays item-less unless `--inject-gear` was used.

| Slot | Item (name · base · iLvl / requirement) | Key mods (hover tooltip) | Stat priority (hover tooltip) |
|---|---|---|---|
| Weapon (set 1) | **Winter's Bite** — Glass Shank (iLvl 80, req Lv 70, Unique, Q20%) | Mod 0; Mod 1; Mod 2; Mod 3; Mod 4; Mod 5; ... | 1. Priority 0; 2. Priority 1; 3. Priority 2; 4. Priority 3; 5. Priority 4; 6. Priority 5; ... |
| Weapon (set 2) | Gothic Sword — SwordBase (planner state only, unique id `Gothic Sword`; Unique, iLvl 80; hover tooltip not captured) | internal stat ids: stat_0=0; stat_1=1; stat_2=2; stat_3=3; stat_4=4; ... | — |
| Ring 2 | **Iron Ring** (iLvl 70, req Lv 60, Magic) | Adds 1 to 3 Physical Damage | 1. Physical Damage |

Slots without hover-tooltip capture: **Weapon2, Gloves**. Resolve them in the planner UI (for `Weapon2`, click the paperdoll swap button `.equipment_SwapButton__JHw3j`, then hover the weapon slot) and re-run with `--gear-json`; see `references/browser-recipes.md` §3.

## Stage 03 — Route B Same Gear Ref (derived level target ~50-60) · Oracle (Druid)

**File for the game:** [`builds/03-route-b-same-gear-ref.build`](builds/03-route-b-same-gear-ref.build) · **Source variant:** `Route B Same Gear Ref` — Maxroll `S2` [Route B Guide](https://maxroll.gg/poe2/planner/route-b). Representative level for calculations: 52 (from config).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Target band ~50-60 is **derived/user-configured**, not stated in the variant title. Point math: **13 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Changes vs previous stage (Stage 02 → Stage 03):**

- **Passive tree:** identical to 02 (17 entries).
- **Skills and supports:** identical to 02.
- **Gear:** identical to 02.

**Passive tree (17 total = 14 main/asc + 2 WS1 + 1 WS2 unique passives):**

- Count: **17** unique passives (14 main/ascendancy, 2 WS1, 1 WS2).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: **Entwined Realities**, **The Unseen Path** (4 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**.
- Weapon set 1: 2 points.
- Weapon set 2: 1 points.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Gear checklist:** identical gear reference to the previous stage; the `.build` export has 0 `inventory_slots`.

## Stage 4 — Parallel options (04a / 04b)

These stages are **parallel/alternative options** — choose ONE path to play; they are not sequential steps. They share the same passive tree; the differences are summarised below and in each option.

| Option | Stage | Level target | Passives | Skills | File |
|---|---|---|---|---:|---|
| `04a` | Endgame A | ~80-100 (derived) | 21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 | 1 | [`builds/04a-endgame-a.build`](builds/04a-endgame-a.build) |
| `04b` | Endgame B | ~80-100 (derived) | 21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 | 1 | [`builds/04b-endgame-b.build`](builds/04b-endgame-b.build) |

### Stage 04a — Endgame A (derived level target ~80-100) · Shaman (Druid)

**File for the game:** [`builds/04a-endgame-a.build`](builds/04a-endgame-a.build) · **Source variant:** `Endgame A` — Maxroll `S2` [Route B Guide](https://maxroll.gg/poe2/planner/route-b). Representative level for calculations: 80 (from config).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Target band ~80-100 is **derived/user-configured**, not stated in the variant title. Point math: **16 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Variant description (guide):**

Variant description 0.

**Changes vs previous stage (Stage 03 → Stage 04a):**

- **Passive tree:** differs from 03 — 8 same, 9 removed, 13 added.
- Removed vs 03: key nodes: The Unseen Path, Entwined Realities; filler: Attribute x2, Passive Point (asc), Freeze Buildup, Frenzy Charge Duration, Attack Speed, Oracle (asc).
- Added vs 03: key nodes: Bringer of the Apocalypse, Insightfulness, Druidic Champion, Turning of the Seasons, Reactive Growth, Storm Swell, Ritual Cadence (keystone); filler: Ambush Damage and Maximum Darkness, Freeze Buildup, Attack Speed, Shaman (asc), Physical Damage and Reduced Duration, Elemental Damage and Freeze Buildup.
- **Skill / support differences vs 03:** added skill(s): Sandblast.
- **Gear differences vs 03:** Ring 2: - Iron Ring (Ring2); Weapon (set 1): Winter's Bite (DaggerUnique) → Variant Dagger 0; Weapon (set 2): - Gothic Sword.
- **Rotation / skill notes:** differ from 03 (see each stage's widget notes).
- **Variant description:** differs (see each stage's variant description).

**Passive tree (21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 unique passives):**

- Count: **21** unique passives (15 main/ascendancy, 3 WS1, 2 WS2, 1 WS3).
- Attribute picks in this file: Strength 1, Dexterity 1.
- Ascendancy notables: **Turning of the Seasons**, **Bringer of the Apocalypse**, **Druidic Champion**, **Reactive Growth** (5 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**, **Ritual Cadence**.
- Weapon set 1: 3 points. New this stage: 2 points.
- Weapon set 2: 2 points. New this stage: 2 points.
- Weapon set 3: 1 points. New this stage: 1 points.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Sandblast** | 65 | Fire Attunement | Fire Attunement |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Sandblast:** Variant 0 note.

**Guide widget — Skill gems / rotations:**

Variant widget note 0.

**Guide widget — Gear rules:**

Same equipment text.

**Gear checklist for this stage:**

| Slot | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|
| Weapon (set 1) | Variant Dagger 0 | +1 mod |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

### Stage 04b — Endgame B (derived level target ~80-100) · Shaman (Druid)

**File for the game:** [`builds/04b-endgame-b.build`](builds/04b-endgame-b.build) · **Source variant:** `Endgame B` — Maxroll `S2` [Route B Guide](https://maxroll.gg/poe2/planner/route-b). Representative level for calculations: 81 (from config).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Target band ~80-100 is **derived/user-configured**, not stated in the variant title. Point math: **16 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Variant description (guide):**

Variant description 1.

**Option comparison (04a vs 04b):**

- **Passive tree:** identical to 04a (21 entries).
- **Skill / support differences vs 04a:** Sandblast: add Rapid Attacks.
- **Gear differences vs 04a:** Weapon (set 1): Variant Dagger 0 → Variant Dagger 1.
- **Rotation / skill notes:** differ from 04a (see each stage's widget notes).
- **Variant description:** differs (see each stage's variant description).

**Passive tree (21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 unique passives):**

- Count: **21** unique passives (15 main/ascendancy, 3 WS1, 2 WS2, 1 WS3).
- Attribute picks in this file: Strength 1, Dexterity 1.
- Ascendancy notables: **Turning of the Seasons**, **Bringer of the Apocalypse**, **Druidic Champion**, **Reactive Growth** (5 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**, **Ritual Cadence**.
- Weapon set 1: 3 points.
- Weapon set 2: 2 points.
- Weapon set 3: 1 points.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Sandblast** | 65 | Fire Attunement, Rapid Attacks | Rapid Attacks |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Sandblast:** Variant 1 note.

**Guide widget — Skill gems / rotations:**

Variant widget note 1.

**Guide widget — Gear rules:**

Same equipment text.

**Gear checklist for this stage:**

| Slot | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|
| Weapon (set 1) | Variant Dagger 1 | +1 mod |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

## Stage 05 — After Options (derived level target ~80-100) · Shaman (Druid)

**File for the game:** [`builds/05-after-options.build`](builds/05-after-options.build) · **Source variant:** `After Options` — Maxroll `S2` [Route B Guide](https://maxroll.gg/poe2/planner/route-b). Representative level for calculations: 90 (from config).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Target band ~80-100 is **derived/user-configured**, not stated in the variant title. Point math: **16 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Changes vs previous stage (Stage 04a → Stage 05):**

- **Passive tree:** identical to 04a (21 entries).
- **Skill / support differences vs 04a:** dropped skill(s): Sandblast.
- **Gear differences vs 04a:** Weapon (set 1): - Variant Dagger 0.
- **Rotation / skill notes:** differ from 04a (see each stage's widget notes).
- **Variant description:** differs (see each stage's variant description).

**Passive tree (21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 unique passives):**

- Count: **21** unique passives (15 main/ascendancy, 3 WS1, 2 WS2, 1 WS3).
- Attribute picks in this file: Strength 1, Dexterity 1.
- Ascendancy notables: **Turning of the Seasons**, **Bringer of the Apocalypse**, **Druidic Champion**, **Reactive Growth** (5 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**, **Ritual Cadence**.
- Weapon set 1: 3 points.
- Weapon set 2: 2 points.
- Weapon set 3: 1 points.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Gear checklist:** the `.build` export contains 0 `inventory_slots` and no gear reference was extracted. Capture planner gear with browser hover tooltips (`references/browser-recipes.md` §3) or use the planner page; the `.build` carries no gear hints.

## Known limits of the source data

- **Maxroll stages** are its own `Export a build file` downloads, one per planner profile; allocation-step notes and weapon-set tags are preserved. Maxroll `.build` files keep Maxroll's slot ids (`Trinket1` x=2–4 for charms, `Flask1` x=0–1 for flasks); other exporters disagree (Mobalytics `Charm1`, PoB2 `Flask1` x=2–4), so verify charm hints in the 1.0 client.
- **Maxroll gear hints are inconsistent across planners:** low-level profiles can export base types + stat-priority text only, while high-level endgame profiles can export **0 `inventory_slots`** even though the planner state has items. When that happens the gear reference above comes from planner state/hover tooltips and stays out of the `.build` unless `--inject-gear` was passed; capture missing swap slots (e.g. `Weapon2`) via the paperdoll swap button.
- **Maxroll exports are item-less for gear calculations even with hints:** Maxroll `.build` files normally set `level_interval` to `[0, 100]` (or `[1, 100]`) on every entry and carry no character-level labels. One export can bundle **all planner equipment variants and skill steps** with distinct level_interval bands (e.g. gear `[0-9]`, `[10-49]`, `[50-64]`, `[65-100]` and gem steps at 16/33/45/54); those level bands are shown in the gear checklist. A profile's `buildMetadata.minLevel` is stated as `<name> (Lv.N+)` in Maxroll's export panel; other bands are unknown or derived (point math). The planner profile timestamp is UTC while the page displays local time and can show the previous day.
- **Maxroll profiles can omit ascendancy and carry stale widget notes:** a profile export with 0 ascendancy nodes while sibling profiles have them is flagged above — keep the ascendancy from the other stage. Widget note names that do not exist in the GGG 1.0 passive tree are flagged (the cross-check is a heuristic and can list prose false positives — keep real stale ascendancy/passive/skill names); follow the allocated `.build` nodes instead. A non-final leveling export that lists all 8 ascendancy entries is flagged as campaign front-loading (only 4 ascendancy points are obtainable in the campaign).
- **No PoB2 code / full calculation:** neither Maxroll planners nor Mobalytics guides in this bundle published a PoB2 code (Maxroll exports `.build` only; Mobalytics `pobCode` is empty and its Path of Building Code widget has no code). No synthetic PoB2 code was generated. Every `.build` imports into SolvedExile as a guide build with **0 DPS** (it opens at the Character level set in the import preview, default 100); nothing is equipped - gear hints appear only as collapsed *Suggested* rows under the empty slots in the **Items** tab, filtered by that level. Full DPS requires a real PoB2 code or manual gear/gem/config setup in SolvedExile or PoB2.
- **SolvedExile guide-build numbers are its own interpretation:** `.build` files open as guide builds at the Character level chosen in the import preview (default 100) and compute 0 DPS; SolvedExile can show different point totals, Ascendancy/weapon-set counts, or drop disconnected nodes/unavailable gems compared with the raw `.build` entries. Imports with unequipped gear hints can warn about low attributes or negative unreserved Spirit — those are guide-import artifacts, not file errors. Treat the in-game client as the source of truth for highlights.
- **Notes enrichment affects presentation only:** description and `skills[].additional_text` render in SolvedExile's Notes tab (build name, author, link, description, per-skill notes, gear hints/allocation steps) and improve the guide preview; they do not improve DPS. Plain ASCII with no brace markup was verified in SolvedExile; in-game display/truncation of long descriptions has not been verified here.
- **Validation on Windows:** Python does not expand `*.build` in PowerShell; pass the folder, a quoted wildcard (`validate_build.py "out/builds/*.build"` — the validator expands it), or `Get-ChildItem out/builds -Filter *.build | ForEach-Object { $_.FullName }`. Empty `inventory_slots: []` and an omitted `inventory_slots` key are both valid `.build` shapes.
- Guide site pages and embedded data can change; source PoB codes can lag behind a guide's `.build` exports. Always compare against the live page before spending currency.
- PoE 2 1.0 is new (December 2026); balance patches can change gems, passives and costs.
