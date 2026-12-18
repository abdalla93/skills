# PoE 2 Step-by-Step Build Plan: Shadow Daggers Leveling Build

A stage-by-stage **game `.build` plan** from the guide. Each stage file goes into the in-game Build Planner folder (or account upload); the same `.build` files import into **SolvedExile** as guide builds. No separate endgame PoB2 snapshot was supplied, so this plan ends at the guide's final variant.

## Sources (PoE 2 1.0; dates from source snapshots)

- **Guide build — Mobalytics `S1`:** [Shadow Daggers Leveling Build](https://mobalytics.gg/poe2/builds/m1py-shadow-daggers-levelling?ws-abc=activeVariantId%2C6) by **M1PY** — updated `2026-12-17T10:00:00.000Z`. Variants/profiles used: `1` Level 1-15 Act 1, `2` Level 16-51 Acts 2-4, `3` Level 52+ Act 5-6, `4` Early Maps, `5` Endgame Crit, `6` BiS. The supplied URL selects active variant **`BiS`** (id `6`). (Guide preview default was `Endgame Crit`.) Mobalytics `pobCode` is empty and the Path of Building Code widget has no code.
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

**Embedded guide notes:** stage `.build` descriptions and `skills[].additional_text` carry guide notes (rotations, How it Scales, FAQ, Ascendancy, Quest Rewards and/or skill notes). SolvedExile's **Notes** tab renders the build name, author, link, description, then per-skill notes under skill names, then gear hints (and Maxroll allocation steps). This improves the guide preview only — it does not change DPS or calculations. Notes are plain ASCII with no brace markup.

## Stage map

| # | Stage | Level target | Ascendancy | Passives (unique) | Active skill groups | File for the game | SolvedExile |
|---|---|---|---|---|---|---|---|
| **1** | Level 1-15 Act 1 | ~1-15 | Assassin (Shadow) (no asc. nodes in export) | 8 total = 8 main/asc + 0 WS1 + 0 WS2 | 2 | [`01-level-1-15-act-1.build`](01-level-1-15-act-1.build) | Import `01-level-1-15-act-1.build` as a guide build |
| **2** | Level 16-51 Acts 2-4 | ~16-51 | Assassin (Shadow) | 14 total = 14 main/asc + 0 WS1 + 0 WS2 | 3 | [`02-level-16-51-acts-2-4.build`](02-level-16-51-acts-2-4.build) | Import `02-level-16-51-acts-2-4.build` as a guide build |
| **3** | Level 52+ Act 5-6 | ~52+ | Assassin (Shadow) (no asc. nodes in export) | 8 total = 8 main/asc + 0 WS1 + 0 WS2 | 4 | [`03-level-52-act-5-6.build`](03-level-52-act-5-6.build) | Import `03-level-52-act-5-6.build` as a guide build |
| **4** | Early Maps | not stated | Assassin (Shadow) | 16 total = 16 main/asc + 0 WS1 + 0 WS2 | 2 | [`04-early-maps.build`](04-early-maps.build) | Import `04-early-maps.build` as a guide build |
| **5** | Endgame Crit | not stated | Assassin (Shadow) | 16 total = 16 main/asc + 0 WS1 + 0 WS2 | 3 | [`05-endgame-crit.build`](05-endgame-crit.build) | Import `05-endgame-crit.build` as a guide build |
| **6** | BiS | not stated | Assassin (Shadow) | 19 total = 19 main/asc + 0 WS1 + 0 WS2 | 4 | [`06-bis.build`](06-bis.build) | Import `06-bis.build` as a guide build |

### How to import

- **In-game, PC / Steam Deck:** copy the stage `.build` file into `Documents/My Games/Path of Exile 2/BuildPlanner` (Steam Deck: `/home/deck/.local/share/Steam/steamapps/compatdata/2315204395/pfx/drive_c/users/steamuser/Documents/My Games/Path of Exile 2/BuildPlanner`). Put it directly in that folder, not a subfolder. In game open the Passive Skill Tree (`P`), click the Build Planner button at the top-left and pick the stage.
- **In-game, console or account upload:** upload the `.build` at `pathofexile2.com/my-account/builds/upload`; it then syncs to the game.
- **SolvedExile:** `Builds -> Import -> Paste a build` (or `File`), choose Path of Exile 2, paste a PoB code or drop/select a `.build`. Guide `.build` files open as guide builds at the **Character level** set in the import preview (default 100): nothing is equipped and DPS is 0, and gear hints appear only in the **Items** tab as collapsed **Suggested** rows under the **Empty** slots, filtered to the level band that contains that level (set it to your level so the right band's hints show; a Weapon Set 2 hint such as a trap switch shows only with the **II** toggle). Notes embedded in a `.build` render in the **Notes** tab after import. No full PoB code is included in this bundle unless a source provides one.

## How the build plays (from the guide)

**Build Overview**

Overview paragraph one.
Overview paragraph two.

**How it Plays**

Clear packs with Shroud then Sandblast.

**Guide strengths:** Fast mapping, Cheap to start

**Guide weaknesses:** Squishy early

### Guide reference: How it Scales

Scales with critical damage and attack speed.

### Guide reference: Ascendancy

Take First Blood first, then Reaper's Touch.

### Guide reference: Quest Rewards

6 quest-reward entries are listed by the guide (Act 1 1, Act 2 1, Act 4 2, Act 5 1, Act 6 1). Some quests offer alternative rewards in game; the table lists the guide's listed picks.

| Act | Area | Quest / source | Listed reward |
|---|---|---|---|
| Act 1 | Clearfell | The Wounded Beast | Passive Skill Point |
| Act 2 | Vastiri Plains | Trail of Corruption | Passive Skill Point |
| Act 4 | King's March | Heart of the Tribe | +2 Weapon Set Passive Skill Points; Skill Gem (Lv 13); Delirium Drop |
| Act 4 | Ardura Caravan | Hidden Reward |  |
| Act 5 | Jungle Ruins | The Old Ways | Skill Gem (Lv 14), Rare Item |
| Act 6 | Temple of Kopec | Final Trial | raw |

This checklist is also distributed into the stage `.build` descriptions by `enrich_build_notes.py` (act stages get their own acts; the first post-campaign stage points back; later endgame stages carry the full compact checklist).

### Guide reference: FAQ

Is it cheap?
Yes, start with rares.

## Stage 1 — Level 1-15 Act 1 (level ~1-15) · Assassin (Shadow)

**File for the game:** [`01-level-1-15-act-1.build`](01-level-1-15-act-1.build) · **Source variant:** `Level 1-15 Act 1` — Mobalytics `S1` [Shadow Daggers Leveling Build](https://mobalytics.gg/poe2/builds/m1py-shadow-daggers-levelling?ws-abc=activeVariantId%2C6). Representative level for calculations: 15 (from title).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Level range taken from the guide/variant title: ~1-15. Point math: **8 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Variant description (guide):**

Act 1 leveling variant.

**Source-data flags for this stage:**

- **Guide-state priorityList disagrees with the `.build`:** Guide-state priorityList names node(s) not present in the downloaded .build: Missing Node. The .build export is authoritative for selected passives; do not build the plan from the priorityList.

**Passive tree (8 total = 8 main/asc + 0 WS1 + 0 WS2 unique passives):**

- Count: **8** unique passives (8 main/ascendancy).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: none are listed in this `.build` export. Keep the 6 ascendancy entries from Stage 2 (**Entwined Realities**, **The Unseen Path**, **Harmony Within**) — this export lists 0. Finish the remaining points in the endgame trials.
- Notable order from the guide (new this stage): 1. Fast Acting Toxins; 2. Efficient Killing.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Shroud** | start | Abiding Hex, SupportGemBreakPosture | Abiding Hex, SupportGemBreakPosture |
| **Sandblast** | 16 | Abiding Hex, SupportGemMartialTempo | Abiding Hex, SupportGemMartialTempo |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).
Listed in this stage's export but with a later level requirement: Sandblast (level 16) — add them when available.

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Shroud:** Use Shroud before packs and bosses.
- **Sandblast:** Main clear skill.

**Guide widget — Gear rules:**

Equip resistance rares while leveling.

**Guide widget — Skill gems / rotations:**

Clear Rotation:
1. Shroud -> 2. Sandblast -> 3. Dagger Stab
Use Shroud to enter stealth.

**Guide widget — Passive tree notes:**

Prioritise attack speed nodes.

**Guide widget — Atlas notes:**

Take farming atlas nodes.

**Guide widget — Squire notes:**

Squire note text.

**Gear checklist for this stage:**

| Slot | Level band | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|---|
| Weapon (set 1) | Lv 0-9 | Winter's Bite | Adds 10 to 20 Physical Damage; crafted +20% Critical Damage Bonus; Critical Damage Bonus |
| Off-hand (set 1) | Lv 0-9 | RARE - Rare Shield "Bastion" | +20 to maximum Life; - 5% to all Resistances |
| Helmet | Lv 10-49 | MAGIC - Face Mask | +10 to Dexterity |
| Body armour | Lv 10-49 | NORMAL - Waxed Jacket | +5 to Evasion Rating |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

Several gear sets are bundled in this `.build`; the Level band column is each entry's `level_interval` from the export (Maxroll exports all gear variants/skill steps with their level bands).

**Jewels (from planner state — not in the `.build`):** **Against the Darkness** (unique jewel, node `node-55`); rare **Rare Jewel Two** jewel (base `rare-jewel-two`, node `node-94`).
**Coins (from planner state):** `[{"id": "coin-a"}, {"id": "coin-b"}]`

## Stage 2 — Level 16-51 Acts 2-4 (level ~16-51) · Assassin (Shadow)

**File for the game:** [`02-level-16-51-acts-2-4.build`](02-level-16-51-acts-2-4.build) · **Source variant:** `Level 16-51 Acts 2-4` — Mobalytics `S1` [Shadow Daggers Leveling Build](https://mobalytics.gg/poe2/builds/m1py-shadow-daggers-levelling?ws-abc=activeVariantId%2C6). Representative level for calculations: 51 (from title).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Level range taken from the guide/variant title: ~16-51. Point math: **8 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Variant description (guide):**

Acts 2-4 leveling variant.

**Source-data flags for this stage:**

- **Campaign ascendancy front-loading:** The export front-loads 6 ascendancy nodes, but only 4 ascendancy points are obtainable during the campaign (the first two trials). Follow the guide's Ascendancy section for the early picks and finish 8/8 in the endgame trials.
- **Guide-state priorityList disagrees with the `.build`:** Guide-state priorityList names node(s) not present in the downloaded .build: Missing Node. The .build export is authoritative for selected passives; do not build the plan from the priorityList.
- **Guide-state priorityList uses old names:** Guide-state priorityList uses old/alternate names for 1 node(s) (e.g. 'Old Fast Toxins' -> 1.0 node 'Fast Acting Toxins'). The downloaded .build / GGG 1.0 names are authoritative.
- **Downloaded `.build` differs from guide state:** Downloaded .build passives differ from the guide state's selected nodes; the .build export is treated as authoritative.

**Changes vs previous stage (Stage 1 → Stage 2):**

- **Passive tree:** differs from 1 — 8 same, 0 removed, 6 added.
- Added vs 1: key nodes: Harmony Within, The Unseen Path, Entwined Realities; filler: Passive Point (asc), Life and Mana Regeneration Rate (asc), Oracle (asc).
- **Skill / support differences vs 1:** added skill(s): Spark.
- **Gear differences vs 1:** Gloves: + RARE - Sleek Gloves.
- **Rotation / skill notes:** differ from 1 (see each stage's widget notes).
- **Variant description:** differs (see each stage's variant description).

**Passive tree (14 total = 14 main/asc + 0 WS1 + 0 WS2 unique passives):**

- Count: **14** unique passives (14 main/ascendancy).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: **Entwined Realities**, **The Unseen Path**, **Harmony Within** (6 ascendancy entries in this `.build`).
- Notable order from the guide (new this stage): 1. Entwined Realities; 2. The Unseen Path; 3. Harmony Within.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Shroud** | start | Abiding Hex, SupportGemBreakPosture | — |
| **Sandblast** | 16 | Abiding Hex, SupportGemMartialTempo | — |
| **Spark** | 33 | Fire Attunement | Fire Attunement |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Shroud:** Use Shroud before packs and bosses.
- **Sandblast:** Main clear skill.
- **Spark:** Single target option.

**Guide widget — Gear rules:**

'root': 'type': 'root', 'children': ['type': 'paragraph', 'children': ['type': 'text', 'text': 'Cap resistances before maps.']]

**Guide widget — Skill gems / rotations:**

Single Target Priority:
Shroud > Sandblast
Keep charges up.

**Gear checklist for this stage:**

| Slot | Level band | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|---|
| Weapon (set 1) | Lv 0-9 | Winter's Bite | Adds 10 to 20 Physical Damage; crafted +20% Critical Damage Bonus; Critical Damage Bonus |
| Off-hand (set 1) | Lv 0-9 | RARE - Rare Shield "Bastion" | +20 to maximum Life; - 5% to all Resistances |
| Helmet | Lv 10-49 | MAGIC - Face Mask | +10 to Dexterity |
| Body armour | Lv 10-49 | NORMAL - Waxed Jacket | +5 to Evasion Rating |
| Gloves | Lv 50-64 | RARE - Sleek Gloves | +5% Attack Speed |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

Several gear sets are bundled in this `.build`; the Level band column is each entry's `level_interval` from the export (Maxroll exports all gear variants/skill steps with their level bands).

**Jewels (from planner state — not in the `.build`):** **Against the Darkness** (unique jewel, node `node-55`); rare **Rare Jewel Two** jewel (base `rare-jewel-two`, node `node-94`).
**Coins (from planner state):** `[{"id": "coin-a"}, {"id": "coin-b"}]`

## Stage 3 — Level 52+ Act 5-6 (level ~52+) · Assassin (Shadow)

**File for the game:** [`03-level-52-act-5-6.build`](03-level-52-act-5-6.build) · **Source variant:** `Level 52+ Act 5-6` — Mobalytics `S1` [Shadow Daggers Leveling Build](https://mobalytics.gg/poe2/builds/m1py-shadow-daggers-levelling?ws-abc=activeVariantId%2C6). Representative level for calculations: 52 (from title).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Level range taken from the guide/variant title: ~52+. Point math: **8 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Variant description (guide):**

Act 5-6 plain description.

**Source-data flags for this stage:**

- **Missing ascendancy in this export:** This export lists 0 ascendancy nodes while Stage 2 (Level 16-51 Acts 2-4) lists 6. Keep the ascendancy points from that stage; the omission is an export gap, not a respec.
- **Guide-state priorityList disagrees with the `.build`:** Guide-state priorityList names node(s) not present in the downloaded .build: Missing Node. The .build export is authoritative for selected passives; do not build the plan from the priorityList.

**Changes vs previous stage (Stage 2 → Stage 3):**

- **Passive tree:** differs from 2 — 8 same, 6 removed, 0 added.
- Removed vs 2: key nodes: Harmony Within, The Unseen Path, Entwined Realities; filler: Passive Point (asc), Life and Mana Regeneration Rate (asc), Oracle (asc).
- **Skill / support differences vs 2:** added skill(s): Dagger Stab.
- **Gear differences vs 2:** Boots: + Wanderlust.
- **Rotation / skill notes:** differ from 2 (see each stage's widget notes).
- **Variant description:** differs (see each stage's variant description).

**Passive tree (8 total = 8 main/asc + 0 WS1 + 0 WS2 unique passives):**

- Count: **8** unique passives (8 main/ascendancy).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: none are listed in this `.build` export. Keep the 6 ascendancy entries from Stage 2 (**Entwined Realities**, **The Unseen Path**, **Harmony Within**) — this export lists 0. Finish the remaining points in the endgame trials.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Shroud** | start | Abiding Hex, SupportGemBreakPosture | — |
| **Sandblast** | 16 | Abiding Hex, SupportGemMartialTempo | — |
| **Spark** | 33 | Fire Attunement | — |
| **Dagger Stab** | 54 | SupportGemMartialTempo | SupportGemMartialTempo |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).
Listed in this stage's export but with a later level requirement: Dagger Stab (level 54) — add them when available.

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Shroud:** Use Shroud before packs and bosses.
- **Sandblast:** Main clear skill.
- **Spark:** Single target option.
- **Dagger Stab:** v2 Auto attack fallback.

**Gear checklist for this stage:**

| Slot | Level band | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|---|
| Weapon (set 1) | Lv 0-9 | Winter's Bite | Adds 10 to 20 Physical Damage; crafted +20% Critical Damage Bonus; Critical Damage Bonus |
| Off-hand (set 1) | Lv 0-9 | RARE - Rare Shield "Bastion" | +20 to maximum Life; - 5% to all Resistances |
| Helmet | Lv 10-49 | MAGIC - Face Mask | +10 to Dexterity |
| Body armour | Lv 10-49 | NORMAL - Waxed Jacket | +5 to Evasion Rating |
| Gloves | Lv 50-64 | RARE - Sleek Gloves | +5% Attack Speed |
| Boots | Lv 50-64 | Wanderlust | +10% Movement Speed |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

Several gear sets are bundled in this `.build`; the Level band column is each entry's `level_interval` from the export (Maxroll exports all gear variants/skill steps with their level bands).

**Jewels (from planner state — not in the `.build`):** **Against the Darkness** (unique jewel, node `node-55`); rare **Rare Jewel Two** jewel (base `rare-jewel-two`, node `node-94`).
**Coins (from planner state):** `[{"id": "coin-a"}, {"id": "coin-b"}]`

## Stage 4 — Early Maps (no character-level band stated) · Assassin (Shadow)

**File for the game:** [`04-early-maps.build`](04-early-maps.build) · **Source variant:** `Early Maps` — Mobalytics `S1` [Shadow Daggers Leveling Build](https://mobalytics.gg/poe2/builds/m1py-shadow-daggers-levelling?ws-abc=activeVariantId%2C6).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. The source export gives no character-level band for this stage. Point math: **8 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Variant description (guide):**

Early Maps description.

**Source-data flags for this stage:**

- **Campaign ascendancy front-loading:** The export front-loads 8 ascendancy nodes, but only 4 ascendancy points are obtainable during the campaign (the first two trials). Follow the guide's Ascendancy section for the early picks and finish 8/8 in the endgame trials.
- **Guide-state priorityList disagrees with the `.build`:** Guide-state priorityList names node(s) not present in the downloaded .build: Missing Node. The .build export is authoritative for selected passives; do not build the plan from the priorityList.

**Changes vs previous stage (Stage 3 → Stage 4):**

- **Passive tree:** differs from 3 — 8 same, 0 removed, 8 added.
- Added vs 3: key nodes: Bringer of the Apocalypse, Turning of the Seasons, Druidic Champion, Reactive Growth; filler: Shaman (asc), Elemental Resistances (asc), Maximum Rage (asc), Elemental Damage (asc).
- **Skill / support differences vs 3:** dropped skill(s): Spark, Dagger Stab.
- **Gear differences vs 3:** Belt: + MAGIC - Heavy Belt.
- **Variant description:** differs (see each stage's variant description).

**Passive tree (16 total = 16 main/asc + 0 WS1 + 0 WS2 unique passives):**

- Count: **16** unique passives (16 main/ascendancy).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: **Turning of the Seasons**, **Bringer of the Apocalypse**, **Druidic Champion**, **Reactive Growth** (8 ascendancy entries in this `.build`).
- Notable order from the guide (new this stage): 1. Turning of the Seasons; 2. Bringer of the Apocalypse; 3. Druidic Champion; 4. Reactive Growth.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Shroud** | start | Abiding Hex, SupportGemBreakPosture | — |
| **Sandblast** | 16 | Abiding Hex, SupportGemMartialTempo | — |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Shroud:** Use Shroud before packs and bosses.
- **Sandblast:** Main clear skill.

**Gear checklist for this stage:**

| Slot | Level band | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|---|
| Weapon (set 1) | Lv 0-9 | Winter's Bite | Adds 10 to 20 Physical Damage; crafted +20% Critical Damage Bonus; Critical Damage Bonus |
| Off-hand (set 1) | Lv 0-9 | RARE - Rare Shield "Bastion" | +20 to maximum Life; - 5% to all Resistances |
| Helmet | Lv 10-49 | MAGIC - Face Mask | +10 to Dexterity |
| Body armour | Lv 10-49 | NORMAL - Waxed Jacket | +5 to Evasion Rating |
| Gloves | Lv 50-64 | RARE - Sleek Gloves | +5% Attack Speed |
| Boots | Lv 50-64 | Wanderlust | +10% Movement Speed |
| Belt | Lv 65-100 | MAGIC - Heavy Belt | +20 to Strength |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

Several gear sets are bundled in this `.build`; the Level band column is each entry's `level_interval` from the export (Maxroll exports all gear variants/skill steps with their level bands).

**Jewels (from planner state — not in the `.build`):** **Against the Darkness** (unique jewel, node `node-55`); rare **Rare Jewel Two** jewel (base `rare-jewel-two`, node `node-94`).
**Coins (from planner state):** `[{"id": "coin-a"}, {"id": "coin-b"}]`

## Stage 5 — Endgame Crit (no character-level band stated) · Assassin (Shadow)

**File for the game:** [`05-endgame-crit.build`](05-endgame-crit.build) · **Source variant:** `Endgame Crit` — Mobalytics `S1` [Shadow Daggers Leveling Build](https://mobalytics.gg/poe2/builds/m1py-shadow-daggers-levelling?ws-abc=activeVariantId%2C6).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. The source export gives no character-level band for this stage. Point math: **8 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Variant description (guide):**

Endgame Crit description.

**Source-data flags for this stage:**

- **Guide-state priorityList disagrees with the `.build`:** Guide-state priorityList names node(s) not present in the downloaded .build: Missing Node. The .build export is authoritative for selected passives; do not build the plan from the priorityList.

**Changes vs previous stage (Stage 4 → Stage 5):**

- **Passive tree:** identical to 4 (16 entries).
- **Skill / support differences vs 4:** added skill(s): Spark.
- **Gear differences vs 4:** Belt: - MAGIC - Heavy Belt; Body armour: - NORMAL - Waxed Jacket; Boots: - Wanderlust; Gloves: - RARE - Sleek Gloves.
- **Variant description:** differs (see each stage's variant description).

**Passive tree (16 total = 16 main/asc + 0 WS1 + 0 WS2 unique passives):**

- Count: **16** unique passives (16 main/ascendancy).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: **Turning of the Seasons**, **Bringer of the Apocalypse**, **Druidic Champion**, **Reactive Growth** (8 ascendancy entries in this `.build`).

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Shroud** | start | Abiding Hex, SupportGemBreakPosture | — |
| **Sandblast** | 16 | Abiding Hex, SupportGemMartialTempo | — |
| **Spark** | 33 | Fire Attunement | Fire Attunement |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Shroud:** Use Shroud before packs and bosses.
- **Sandblast:** Main clear skill.
- **Spark:** Single target option.

**Gear checklist for this stage:**

| Slot | Level band | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|---|
| Weapon (set 1) | Lv 0-9 | Winter's Bite | Adds 10 to 20 Physical Damage; crafted +20% Critical Damage Bonus; Critical Damage Bonus |
| Off-hand (set 1) | Lv 0-9 | RARE - Rare Shield "Bastion" | +20 to maximum Life; - 5% to all Resistances |
| Helmet | Lv 10-49 | MAGIC - Face Mask | +10 to Dexterity |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

Several gear sets are bundled in this `.build`; the Level band column is each entry's `level_interval` from the export (Maxroll exports all gear variants/skill steps with their level bands).

**Jewels (from planner state — not in the `.build`):** **Against the Darkness** (unique jewel, node `node-55`); rare **Rare Jewel Two** jewel (base `rare-jewel-two`, node `node-94`).
**Coins (from planner state):** `[{"id": "coin-a"}, {"id": "coin-b"}]`

## Stage 6 — BiS (no character-level band stated) · Assassin (Shadow)

**File for the game:** [`06-bis.build`](06-bis.build) · **Source variant:** `BiS` — Mobalytics `S1` [Shadow Daggers Leveling Build](https://mobalytics.gg/poe2/builds/m1py-shadow-daggers-levelling?ws-abc=activeVariantId%2C6).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. The source export gives no character-level band for this stage. Point math: **11 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Variant description (guide):**

BiS description.

**Source-data flags for this stage:**

- **Guide-state priorityList disagrees with the `.build`:** Guide-state priorityList names node(s) not present in the downloaded .build: Missing Node. The .build export is authoritative for selected passives; do not build the plan from the priorityList.

**Changes vs previous stage (Stage 5 → Stage 6):**

- **Passive tree:** differs from 5 — 16 same, 0 removed, 3 added.
- Added vs 5: key nodes: Heatproof, Invocated Limit, Toxic Sludge.
- **Skill / support differences vs 5:** added skill(s): Dagger Stab.
- **Gear:** identical to 5.
- **Variant description:** differs (see each stage's variant description).

**Passive tree (19 total = 19 main/asc + 0 WS1 + 0 WS2 unique passives):**

- Count: **19** unique passives (19 main/ascendancy).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: **Turning of the Seasons**, **Bringer of the Apocalypse**, **Druidic Champion**, **Reactive Growth** (8 ascendancy entries in this `.build`).

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Shroud** | start | Abiding Hex, SupportGemBreakPosture | — |
| **Sandblast** | 16 | Abiding Hex, SupportGemMartialTempo | — |
| **Spark** | 33 | Fire Attunement | — |
| **Dagger Stab** | 54 | SupportGemMartialTempo | SupportGemMartialTempo |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Shroud:** Use Shroud before packs and bosses.
- **Sandblast:** Main clear skill.
- **Spark:** Single target option.
- **Dagger Stab:** v5 Auto attack fallback.

**Gear checklist:** unchanged from the previous stage (the export has the same slots and notes). Keep following the gearing rules above.

**Jewels (from planner state — not in the `.build`):** **Against the Darkness** (unique jewel, node `node-55`); rare **Rare Jewel Two** jewel (base `rare-jewel-two`, node `node-94`).
**Coins (from planner state):** `[{"id": "coin-a"}, {"id": "coin-b"}]`

## Known limits of the source data

- **Mobalytics `.build` exports carry no `Allocation Step` notes:** passive order is tree order, not a leveling sequence. The downloaded `.build` is authoritative for selected passives and GGG 1.0 names; the guide-state `priorityList` can use stale/alternate names and is not used to build the plan (see per-stage source-data flags).
- **Mobalytics campaign exports can front-load ascendancy:** variants may list 8 ascendancy nodes even though only 4 ascendancy points are obtainable during the campaign (first two trials). Follow the guide's Ascendancy section for early picks and finish 8/8 in the endgame trials.
- **Mobalytics level bands:** only `Level A-B` / `Level A+` in variant titles are explicit; `Early Maps` / `Endgame …` / `BiS` bands are derived or unknown unless supplied by config. Variant description lines can contain copy-paste typos (e.g. an Early Maps description repeating an Act 4 level) — prefer titles and guide text. Mobalytics `.build` files include 11–15 gear hints with exact snapshot affix lists in endgame variants; jewels and coins are not representable in `.build` and are listed from planner state where present.
- **No PoB2 code / full calculation:** neither Maxroll planners nor Mobalytics guides in this bundle published a PoB2 code (Maxroll exports `.build` only; Mobalytics `pobCode` is empty and its Path of Building Code widget has no code). No synthetic PoB2 code was generated. Every `.build` imports into SolvedExile as a guide build with **0 DPS** (it opens at the Character level set in the import preview, default 100); nothing is equipped - gear hints appear only as collapsed *Suggested* rows under the empty slots in the **Items** tab, filtered by that level. Full DPS requires a real PoB2 code or manual gear/gem/config setup in SolvedExile or PoB2.
- **SolvedExile guide-build numbers are its own interpretation:** `.build` files open as guide builds at the Character level chosen in the import preview (default 100) and compute 0 DPS; SolvedExile can show different point totals, Ascendancy/weapon-set counts, or drop disconnected nodes/unavailable gems compared with the raw `.build` entries. Imports with unequipped gear hints can warn about low attributes or negative unreserved Spirit — those are guide-import artifacts, not file errors. Treat the in-game client as the source of truth for highlights.
- **Notes enrichment affects presentation only:** description and `skills[].additional_text` render in SolvedExile's Notes tab (build name, author, link, description, per-skill notes, gear hints/allocation steps) and improve the guide preview; they do not improve DPS. Plain ASCII with no brace markup was verified in SolvedExile; in-game display/truncation of long descriptions has not been verified here.
- **Validation on Windows:** Python does not expand `*.build` in PowerShell; pass the folder, a quoted wildcard (`validate_build.py "out/builds/*.build"` — the validator expands it), or `Get-ChildItem out/builds -Filter *.build | ForEach-Object { $_.FullName }`. Empty `inventory_slots: []` and an omitted `inventory_slots` key are both valid `.build` shapes.
- Guide site pages and embedded data can change; source PoB codes can lag behind a guide's `.build` exports. Always compare against the live page before spending currency.
- PoE 2 1.0 is new (December 2026); balance patches can change gems, passives and costs.
