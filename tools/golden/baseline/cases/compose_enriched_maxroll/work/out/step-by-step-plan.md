# PoE 2 Step-by-Step Build Plan: Plan Name

A stage-by-stage **game `.build` plan** from the guide. Each stage file goes into the in-game Build Planner folder (or account upload); the same `.build` files import into **SolvedExile** as guide builds. No separate endgame PoB2 snapshot was supplied, so this plan ends at the guide's final variant.

## Sources (PoE 2 1.0; dates from source snapshots)

- **Guide build — Maxroll `S1`:** [Plan Name](https://maxroll.gg/poe2/build-guides/the-dagger-shadow-leveling-guide) by **Override Author** — updated `2026-12-17` (page-observed date). Variants/profiles used: `01` Leveling, `02` Early Maps, `03a` Endgame. Page description: “Outer planning description.”.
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
| **01** | Leveling | not stated | Assassin (Shadow) | 24 total = 20 main/asc + 2 WS1 + 2 WS2 | 4 | [`shadow-01-leveling-v2.build`](shadow-01-leveling-v2.build) | Import `shadow-01-leveling-v2.build` as a guide build |
| **02** | Early Maps | ~20-40 (derived) | Assassin (Shadow) (no asc. nodes in export) | 9 total = 9 main/asc + 0 WS1 + 0 WS2 | 2 | [`shadow-02-early-maps-v2.build`](shadow-02-early-maps-v2.build) | Import `shadow-02-early-maps-v2.build` as a guide build |
| **03a** | Endgame | ~65+ | Assassin (Shadow) | 28 total = 21 main/asc + 3 WS1 + 3 WS2 + 1 WS3 | 3 | [`shadow-03a-endgame-v2.build`](shadow-03a-endgame-v2.build) | Import `shadow-03a-endgame-v2.build` as a guide build |

### How to import

- **In-game, PC / Steam Deck:** copy the stage `.build` file into `Documents/My Games/Path of Exile 2/BuildPlanner` (Steam Deck: `/home/deck/.local/share/Steam/steamapps/compatdata/2315204395/pfx/drive_c/users/steamuser/Documents/My Games/Path of Exile 2/BuildPlanner`). Put it directly in that folder, not a subfolder. In game open the Passive Skill Tree (`P`), click the Build Planner button at the top-left and pick the stage.
- **In-game, console or account upload:** upload the `.build` at `pathofexile2.com/my-account/builds/upload`; it then syncs to the game.
- **SolvedExile:** `Builds -> Import -> Paste a build` (or `File`), choose Path of Exile 2, paste a PoB code or drop/select a `.build`. Guide `.build` files open as guide builds at the **Character level** set in the import preview (default 100): nothing is equipped and DPS is 0, and gear hints appear only in the **Items** tab as collapsed **Suggested** rows under the **Empty** slots, filtered to the level band that contains that level (set it to your level so the right band's hints show; a Weapon Set 2 hint such as a trap switch shows only with the **II** toggle). Notes embedded in a `.build` render in the **Notes** tab after import. No full PoB code is included in this bundle unless a source provides one.

## How the build plays (from the guide)

**Build Overview**

Welcome to the dagger shadow guide. Bold intro text.

**How it Plays — Act 1 and 2 Skill Rotations**

Use Shroud before bosses. Then drop traps.

### Guide reference: Ascendancy

Take Reaper's Touch first, then Dark Fortune.

### Guide reference: FAQ

Is this league starter viable?
Yes, it starts cheap.

How do I gear?
Cap resistances first.

### More from the guide: End of Act 4: Dropping Traps and Getting Eclipse

Drop traps and get Eclipse at level 52.

### More from the guide: Experiment and Use Skills Situationally

Try skills when gear allows.

### More from the guide: If Things Go Wrong

Adapt your setup.

### More from the guide: What to Cut if you Want to Simplify

Cut extra buttons for simpler play.

### More from the guide: Notes on Gem Changes for 1.0

Gem changes here.

### More from the guide: IMPALE and DPS with SHADOW ASSAULT, Extract Impales with SANDBLAST (Swords)

Endgame rotation notes.

### More from the guide: Passive Skill Tree notes

Tree path notes.

### More from the guide: Guide changelog (recent updates)

2026-12-18: Added Break Posture support.

2026-12-17: Updated endgame gear.

2026-12-16: Added leveling notes.

2026-12-15: Initial guide.

## Stage 01 — Leveling (no character-level band stated) · Assassin (Shadow)

**File for the game:** [`shadow-01-leveling-v2.build`](shadow-01-leveling-v2.build) · **Source variant:** `Leveling` — Maxroll `S1` [Plan Name](https://maxroll.gg/poe2/build-guides/the-dagger-shadow-leveling-guide).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. The source export gives no character-level band for this stage. Point math: **18 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Source-data flags for this stage:**

- **Stale planner note text (cross-checked against 1.0 tree):** Planner widget note(s) mention node names that do not exist in the GGG 1.0 passive tree: 'Veil of Night and Elusive Shade', 'Prospero's Coins' (closest 1.0 nodes: Prospero's Due, Prospero's Pact, Prospero's Blade). The allocated ascendancy notables in this .build are: Reaper's Touch, Soul Collector, Lethal Venom, Marked for Death, Prospero's Blade. Treat the widget note text as stale and follow the allocated nodes/cross-check in game.
- **Support gem missing from bundled gem database:** Support gem id(s) not in the bundled gem database: Metadata/Items/Gems/SupportGemBreakPosture, Metadata/Items/Gem/SupportGemMartialTempo. These ids come straight from Maxroll's export/build data (newer 1.0 gems than the bundled PoB2 gem DB); the validator keeps them and warns. Verify their names/stats in the live client.
- **Campaign ascendancy front-loading:** This non-final 01 export lists 6 ascendancy entries (Reaper's Touch, Soul Collector, Lethal Venom, Marked for Death, Prospero's Blade plus smalls), but only 4 ascendancy points are obtainable during the campaign (first two trials: 2 + 2). Follow the guide's early picks first and add the remaining ascendancy nodes as you complete the later trials; the final endgame stage export carries the full 8/8 set.

**Passive tree (24 total = 20 main/asc + 2 WS1 + 2 WS2 unique passives):**

- Count: **24** unique passives (20 main/ascendancy, 2 WS1, 2 WS2).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: **Reaper's Touch**, **Soul Collector**, **Lethal Venom**, **Marked for Death**, **Prospero's Blade** (6 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**, **Ritual Cadence**.
- Weapon set 1: 2 points. New this stage: 2 points.
- Weapon set 2: 2 points. New this stage: 2 points.

**Passive allocation order (parsed from the export's Allocation Step notes):**

- **Main tree / ascendancy:**
  - Steps 1–10: Efficient Killing → Insightfulness → Zealot's Oath → Ritual Cadence → Attribute → Attribute → Shock Chance → Blind Effect → Physical Damage and Reduced Duration → Assassin
  - Steps 11–15: Reaper's Touch → Soul Collector → Lethal Venom → Marked for Death → Prospero's Blade
- **Weapon set 1:**
  - Steps 1–6: Fast Acting Toxins → Storm Swell → Attribute → Attribute → Freeze Buildup → Minion Damage
- **Weapon set 2:**
  - Step 1: Elemental Damage and Freeze Buildup

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Shroud** | start | Abiding Hex, SupportGemBreakPosture | Abiding Hex, SupportGemBreakPosture |
| **Sandblast** | 16 | Abiding Hex, SupportGemMartialTempo | Abiding Hex, SupportGemMartialTempo |
| **Spark** | 33 | Fire Attunement | Fire Attunement |
| **Dagger Stab** | 54 | SupportGemMartialTempo | SupportGemMartialTempo |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Shroud:** Use Shroud before packs and bosses.
- **Sandblast:** Main clear skill.
- **Spark:** Single target option.
- **Dagger Stab:** Auto attack fallback.

**Guide widget — Skill / rotation notes:**

- **Clear Rotation:** Shroud *(Opener hint)* → Shrapnel Trap *(Clear rotation)* → Sandblast *(Boss)*

**Guide widget — Ascendancy notes:**

Take Veil of Night and Elusive Shade first. Allocate Prospero's Coins.

**Guide widget — Equipment notes:**

Damage Solves Everything. Cap resistances while leveling.

**Guide widget — passives:**

Passive Skill Tree: path to Fast Acting Toxins then Efficient Killing.

**Gear checklist for this stage:**

| Slot | Level band | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|---|
| Weapon (set 1) | Lv 0-9 | RARE - Simple Dagger | +10 to Strength |
| Off-hand (set 1) | Lv 0-9 | RARE - Buckler | +10% Block Chance |
| Helmet | Lv 0-9 | MAGIC - Face Mask | +5 to Dexterity |
| Life flask | Lv 0-9 | NORMAL - Life Flask | Recovers 100 Life |
| Charm 1 | Lv 0-9 | NORMAL - Charm | +2% Fire Resistance |
| Weapon (set 1) | Lv 10-49 | RARE - Simple Dagger | +10 to Strength |
| Off-hand (set 1) | Lv 10-49 | RARE - Buckler | +10% Block Chance |
| Helmet | Lv 10-49 | MAGIC - Face Mask | +5 to Dexterity |
| Life flask | Lv 10-49 | NORMAL - Life Flask | Recovers 100 Life |
| Charm 1 | Lv 10-49 | NORMAL - Charm | +2% Fire Resistance |
| Weapon (set 1) | Lv 50-64 | RARE - Simple Dagger | +10 to Strength |
| Off-hand (set 1) | Lv 50-64 | RARE - Buckler | +10% Block Chance |
| Helmet | Lv 50-64 | MAGIC - Face Mask | +5 to Dexterity |
| Life flask | Lv 50-64 | NORMAL - Life Flask | Recovers 100 Life |
| Charm 1 | Lv 50-64 | NORMAL - Charm | +2% Fire Resistance |
| Weapon (set 1) | Lv 65-100 | RARE - Simple Dagger | +10 to Strength |
| Off-hand (set 1) | Lv 65-100 | RARE - Buckler | +10% Block Chance |
| Helmet | Lv 65-100 | MAGIC - Face Mask | +5 to Dexterity |
| Life flask | Lv 65-100 | NORMAL - Life Flask | Recovers 100 Life |
| Charm 1 | Lv 65-100 | NORMAL - Charm | +2% Fire Resistance |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

Several gear sets are bundled in this `.build`; the Level band column is each entry's `level_interval` from the export (Maxroll exports all gear variants/skill steps with their level bands).

## Stage 02 — Early Maps (derived level target ~20-40) · Assassin (Shadow)

**File for the game:** [`shadow-02-early-maps-v2.build`](shadow-02-early-maps-v2.build) · **Source variant:** `Early Maps` — Maxroll `S1` [Plan Name](https://maxroll.gg/poe2/build-guides/the-dagger-shadow-leveling-guide). Representative level for calculations: 40 (from config).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Target band ~20-40 is **derived/user-configured**, not stated in the variant title — Derived maps band. Point math: **9 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Source-data flags for this stage:**

- **Support gem missing from bundled gem database:** Support gem id(s) not in the bundled gem database: Metadata/Items/Gem/SupportGemMartialTempo. These ids come straight from Maxroll's export/build data (newer 1.0 gems than the bundled PoB2 gem DB); the validator keeps them and warns. Verify their names/stats in the live client.
- **Missing ascendancy in this export:** This export lists 0 ascendancy nodes while 01 (Leveling) lists 6 (Reaper's Touch, Soul Collector, Lethal Venom, Marked for Death, Prospero's Blade). The profile uses the same ascendancy; keep the ascendancy points from that stage and finish the remaining points in the endgame trials. Do not read the omission as a respec.

**Changes vs previous stage (Stage 01 → Stage 02):**

- **Passive tree:** differs from 01 — 9 same, 15 removed, 0 added.
- Removed vs 01: key nodes: Reaper's Touch, Prospero's Blade, Lethal Venom, Soul Collector, Zealot's Oath (keystone), Marked for Death, Ritual Cadence (keystone); filler: Attribute x2, Assassin (asc), Minion Damage, Frenzy Charge Duration, Physical Damage and Reduced Duration, Attack Speed, Elemental Damage and Freeze Buildup.
- **Skill / support differences vs 01:** dropped skill(s): Spark, Dagger Stab; Sandblast: add Fire Attunement; drop SupportGemMartialTempo; Shroud: add SupportGemMartialTempo; drop Abiding Hex, SupportGemBreakPosture.
- **Gear differences vs 01:** Charm 1: NORMAL - Charm → NORMAL - Stone Charm; Helmet: - MAGIC - Face Mask; Off-hand (set 1): - RARE - Buckler; Weapon (set 1): RARE - Simple Dagger → RARE - Maps Dagger.
- **Rotation / skill notes:** differ from 01 (see each stage's widget notes).

**Passive tree (9 total = 9 main/asc + 0 WS1 + 0 WS2 unique passives):**

- Count: **9** unique passives (9 main/ascendancy).
- Attribute picks in this file: Strength 1, Dexterity 1.
- Ascendancy notables: none are listed in this `.build` export. Keep the 6 ascendancy entries from Stage 01 (**Reaper's Touch**, **Soul Collector**, **Lethal Venom**, **Marked for Death**, **Prospero's Blade**) — this export lists 0. Finish the remaining points in the endgame trials.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Sandblast** | 20 | Abiding Hex, Fire Attunement | Fire Attunement |
| **Shroud** | 20 | SupportGemMartialTempo | SupportGemMartialTempo |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Sandblast:** Maps main skill.

**Gear checklist for this stage:**

| Slot | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|
| Weapon (set 1) | RARE - Maps Dagger | +15 to Strength |
| Life flask | NORMAL - Life Flask | Recovers 120 Life |
| Charm 1 | NORMAL - Stone Charm | +5% Stun Threshold |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

## Stage 03a — Endgame (level ~65+) · Assassin (Shadow)

**File for the game:** [`shadow-03a-endgame-v2.build`](shadow-03a-endgame-v2.build) · **Source variant:** `Endgame` — Maxroll `S1` [Plan Name](https://maxroll.gg/poe2/build-guides/the-dagger-shadow-leveling-guide). Representative level for calculations: 65 (from planner profile metadata).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Level range taken from planner profile metadata (buildMetadata.minLevel; Maxroll's export panel labels the profile 'Lv.65+'): ~65+. Point math: **20 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

*Level note:* Maxroll planner profile metadata buildMetadata.minLevel = 65; the planner's export panel labels this profile 'Lv.65+'.

**Source-data flags for this stage:**

- **0 gear hints in the `.build`:** Maxroll's .build export has 0 inventory_slots even though the planner state holds 16 gear item(s). Gear reference extracted (planner_tooltips+planner_state) and kept in the plan/summary — not injected into the .build. Pass --inject-gear only if you want gear hints in the file.
- **Gear tooltip not captured:** No browser tooltip capture for slot(s): Weapon2. Only planner-state internal data is available for them (for Weapon2, click the paperdoll swap button before hovering; see references/browser-recipes.md §3).
- **Stale planner note text (cross-checked against 1.0 tree):** Planner widget note(s) mention node names that do not exist in the GGG 1.0 passive tree: 'Reaper's Contract' (closest 1.0 nodes: Reaper's Touch, Heavy Contact, Clever Construction), 'Elusive Shade and Dark Fortune', 'Prospero's Blade and Reaper's Touch' (closest 1.0 nodes: Prospero's Blade). The allocated ascendancy notables in this .build are: Reaper's Touch, Soul Collector, Lethal Venom, Marked for Death, Prospero's Blade. Treat the widget note text as stale and follow the allocated nodes/cross-check in game.
- **Support gem missing from bundled gem database:** Support gem id(s) not in the bundled gem database: Metadata/Items/Gem/SupportGemMartialTempo. These ids come straight from Maxroll's export/build data (newer 1.0 gems than the bundled PoB2 gem DB); the validator keeps them and warns. Verify their names/stats in the live client.

**Changes vs previous stage (Stage 02 → Stage 03a):**

- **Passive tree:** differs from 02 — 6 same, 3 removed, 22 added.
- Removed vs 02: filler: Shock Chance, Freeze Buildup, Blind Effect.
- Added vs 02: key nodes: Reaper's Touch, Lethal Venom, Ritual Cadence (keystone), Prospero's Blade, Toxic Sludge, Zealot's Oath (keystone), Invocated Limit, Heatproof, Soul Collector, Marked for Death; filler: Attack Speed, Assassin (asc), Critical Hits against Unique Targets (asc), Blind Effect, Attribute x2, Elemental Damage and Freeze Buildup, Freeze Buildup, Physical Damage and Reduced Duration, Minion Damage, Shock Chance, Life and Mana on Kill (asc).
- **Skill / support differences vs 02:** added skill(s): Spark; Sandblast: add SupportGemMartialTempo.
- **Gear differences vs 02:** Amulet: + Rare Amulet (Amulet 1); Belt: + Heavy Belt (Belt Str 1); Body armour: + Sleek Jacket (Body Dex 1); Boots: + Slink Boots (Boots Dex 1); Charm 1: NORMAL - Stone Charm → Charm of Fire (Charm Unique Fire); Charm 2: + Rare Charm (Charm Base 1); Charm 3: + Stone Charm (Charm Base 2); Gloves: + Goldcast Cuffs (Gloves Int 1); Helmet: + Brigand Mask (Helm Str Dex 1); Life flask: NORMAL - Life Flask → Life Flask (Flask Life 1); Mana flask: + Mana Flask (Flask Mana 1); Off-hand (set 1): + Bastion Guard (Shield Str Dex 1); Ring 1: + Rare Ring (Ring 1); Ring 2: + Iron Ring (Ring 2); Weapon (set 1): RARE - Maps Dagger → Winter's Bite (Dagger Unique Winter); Weapon (set 2): + Gothic Sword.
- **Rotation / skill notes:** differ from 02 (see each stage's widget notes).

**Passive tree (28 total = 21 main/asc + 3 WS1 + 3 WS2 + 1 WS3 unique passives):**

- Count: **28** unique passives (21 main/ascendancy, 3 WS1, 3 WS2, 1 WS3).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: **Reaper's Touch**, **Soul Collector**, **Lethal Venom**, **Marked for Death**, **Prospero's Blade** (8 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**, **Ritual Cadence**.
- Weapon set 1: 3 points. New this stage: 3 points.
- Weapon set 2: 3 points. New this stage: 3 points.
- Weapon set 3: 1 points. New this stage: 1 points.

**Passive allocation order (parsed from the export's Allocation Step notes):**

- **Main tree / ascendancy:**
  - Steps 1–10: Fast Acting Toxins → Efficient Killing → Insightfulness → Storm Swell → Toxic Sludge → Invocated Limit → Heatproof → Zealot's Oath → Ritual Cadence → Attribute
  - Steps 11–20: Attribute → Attribute → Attribute → Assassin → Reaper's Touch → Soul Collector → Lethal Venom → Marked for Death → Prospero's Blade → Critical Hits against Unique Targets
  - Step 21: Life and Mana on Kill
- **Weapon set 1:**
  - Steps 1–3: Shock Chance → Blind Effect → Freeze Buildup
- **Weapon set 2:**
  - Steps 1–3: Physical Damage and Reduced Duration → Minion Damage → Attack Speed
- **Weapon set 3:**
  - Step 1: Elemental Damage and Freeze Buildup

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Sandblast** | 65 | Abiding Hex, Fire Attunement, SupportGemMartialTempo | SupportGemMartialTempo |
| **Shroud** | 65 | SupportGemMartialTempo | — |
| **Spark** | 65 | Fire Attunement | Fire Attunement |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Sandblast:** Endgame main skill.
- **Shroud:** Endgame utility.
- **Spark:** Optional spell.

**Guide widget — Skill / rotation notes:**

- **Single Target:** Shroud *(Opener hint)* → Sandblast *(Opener hint)* → Shrapnel Trap *(Clear rotation)* → Dagger Stab *(Boss)*

**Guide widget — Ascendancy notes:**

Reaper's Contract leads to Elusive Shade and Dark Fortune; allocated Prospero's Blade and Reaper's Touch.

**Guide widget — Equipment notes:**

Prospero's Coins fund the build; Swords for Sandblast tech; Mana Sustain.

**Guide widget — passives:**

Passive Skill Tree: red daggers and green swords note.

**Gear reference (NOT in the `.build` — Maxroll's export has 0 `inventory_slots`):** source = `planner_tooltips+planner_state`. Extracted from the planner state and/or browser hover tooltips; the `.build` stays item-less unless `--inject-gear` was used.

| Slot | Item (name · base · iLvl / requirement) | Key mods (hover tooltip) | Stat priority (hover tooltip) |
|---|---|---|---|
| Weapon (set 1) | **Winter's Bite** — Glass Shank (iLvl 80, req Lv 70, Unique, Q20%) | +20% Critical Damage Bonus | 1. Critical Damage Bonus; 2. Added Chaos Damage |
| Off-hand (set 1) | **Bastion Guard** — Shield Base (iLvl 72, req Lv 40, Rare, Q10%) | +20 to maximum Life | 1. Life; 2. Resistances |
| Helmet | **Brigand Mask** — Helmet Base (iLvl 70, req Lv 60, Rare) | +30 to Dexterity | 1. Dexterity |
| Body armour | **Sleek Jacket** — Body Armour Base (iLvl 70, req Lv 60, Rare) | +400 Evasion Rating | 1. Evasion |
| Gloves | **Goldcast Cuffs** — Gloves Base (iLvl 70, req Lv 60, Rare) | +20 to Intelligence | 1. Intelligence |
| Boots | **Slink Boots** — Boots Base (iLvl 70, req Lv 60, Rare) | +25% Movement Speed | 1. Movement Speed |
| Belt | **Heavy Belt** — Belt Base (iLvl 70, req Lv 60, Rare) | +30 to Strength | 1. Strength |
| Amulet | **Rare Amulet** — Amulet Base (iLvl 70, req Lv 60, Rare) | +1 to Level of all Skills | 1. Skill Levels |
| Ring 1 | **Rare Ring** — Ring Base (iLvl 70, req Lv 60, Rare) | +20% Fire Resistance | 1. Resistances |
| Life flask | **Life Flask** — Flask Base (iLvl 60, req Lv 1, Normal) | — | 1. Life |
| Mana flask | **Mana Flask** — Flask Base (iLvl 60, req Lv 1, Magic, Q5%) | — | 1. Mana |
| Charm 1 | **Charm of Fire** — Charm Base (iLvl 70, req Lv 1, Unique) | +10% Fire Resistance | 1. Resistances |
| Charm 2 | **Rare Charm** — Charm Base (iLvl 70, req Lv 1, Rare) | +5% Movement Speed | 1. Movement Speed |
| Charm 3 | **Stone Charm** — Charm Base (iLvl 70, req Lv 1, Normal) | Stun threshold +20 | 1. Stun Threshold |
| Ring 2 | **Iron Ring** — Ring Base (iLvl 70, req Lv 60, Magic) | Adds 1 to 3 Physical Damage | 1. Physical Damage |
| Weapon (set 2) | Gothic Sword — Sword Unique Gothic (planner state only, unique id `Gothic Sword`; Unique, iLvl 80; hover tooltip not captured) | internal stat ids: stat_f=100 | — |

Slots without hover-tooltip capture: **Weapon2**. Resolve them in the planner UI (for `Weapon2`, click the paperdoll swap button `.equipment_SwapButton__JHw3j`, then hover the weapon slot) and re-run with `--gear-json`; see `references/browser-recipes.md` §3.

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
