# PoE 2 Step-by-Step Build Plan: Synthetic Dagger Build -> Endgame Oracle

A complete, stage-by-stage path from character creation to the endgame snapshot. Each stage has a **game `.build` file** for the in-game Build Planner; the guide stages import into **SolvedExile** as guide builds, and the final stage includes the exact **PoB2 code** for full SolvedExile/PoB2 calculations.

## Sources (PoE 2 1.0; dates from source snapshots)

- **Guide build — Maxroll `S1`:** [Synthetic Dagger Build](https://maxroll.gg/poe2/build-guides/the-dagger-shadow-leveling-guide) by **Fixture Author** — updated `2026-12-17T10:00:00Z` (page-observed date) (planner profile timestamp `2026-12-17 14:47:28 UTC` UTC; Maxroll displays dates in the viewer's local timezone, so the page can show the previous day). Variants/profiles used: `01` Act 1, `02` Maps, `03` Endgame, `04` Optional Push. The supplied URL selects active variant **`BiS`** (id `6`). (Guide preview default was `Endgame Crit`.) Page description: “Page description text.”.
- **Endgame target:** [Tester via poe.ninja — poe.ninja snapshot](https://poe.ninja/poe2/builds/standard/character/TestAcct/ShredShaman) — **Level 95 Oracle** (Druid), gear/links/passive tree taken from poe.ninja's PoB2 export.
- **Tree names / gem IDs:** GGG's 1.0 passive-tree export (`grindinggear/poe2-skilltree-export`) and Path of Building 2's 1.0 gem data.

> **Level-band note:** Only level ranges written in a variant title, in the planner profile metadata (`buildMetadata.minLevel`: Maxroll's export panel shows the profile as `<name> (Lv.N+)`), or marked `explicit` in config are stated by the source. Bands labelled **derived** are estimates from the stage config or passive-point arithmetic; **not stated** means the source export has no character-level label (Maxroll `.build` files typically tag every entry `level_interval: [0, 100]`, though one export can bundle several gear/skill level bands). **Point math:** 99 points from levels 2–100 + 24 standard campaign quest points (26 with the two extra single-point rewards) = up to **123 / 125 regular points**; the **8 ascendancy points are separate** (4 in the campaign + 4 from endgame trials).

## Format reality check

| Thing | What it is | Use it in |
|---|---|---|
| `.build` (JSON) | GGG's official Build Planner format. Highlights passives, ascendancy, gems/supports and gear hints in the game. | Path of Exile 2. Also accepted by SolvedExile as a *guide build* (tree, skills, gear hints; opens at the Character level chosen in the import preview, default Lv 100, with incomplete stats / 0 DPS). |
| `.pob.txt` (PoB2 code) | Path of Building 2 export code (zlib-compressed XML). Full tree, gems, items and config. | Path of Building 2, SolvedExile. Needed for full SolvedExile calculations. |
| SolvedExile share link (`app.solvedexile.com/b/...` or `#b=...`) | SolvedExile's own saved snapshot from Share -> Copy link. | SolvedExile only; the game cannot read it. |

SolvedExile and the in-game Build Planner are **not the same system**. SolvedExile reads raw PoB2 codes/links, XML and `.build` files; the game only reads `.build` files (or account subscriptions).

Guide notes can optionally be embedded into stage `.build` descriptions and `skills[].additional_text` with `scripts/enrich_build_notes.py`; SolvedExile's Notes tab displays them automatically after a guide import. Notes improve the guide preview only, not DPS.

## Stage map

| # | Stage | Level target | Ascendancy | Passives (unique) | Active skill groups | File for the game | SolvedExile |
|---|---|---|---|---|---|---|---|
| **01** | Act 1 | ~1-15 | Oracle (Druid) | 17 total = 14 main/asc + 2 WS1 + 1 WS2 | 2 | [`01-act-1.build`](01-act-1.build) | Import `01-act-1.build` as a guide build |
| **02** | Maps | ~52-70 (derived) | Shaman (Druid) | 21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 | 2 | [`02-maps.build`](02-maps.build) | Import `02-maps.build` as a guide build |
| **03** | Endgame | ~65+ | Shaman (Druid) | 21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 | 2 | [`03-endgame.build`](03-endgame.build) | Import `03-endgame.build` as a guide build |
| **04** | Optional Push | not stated | Shaman (Druid) | 138 total = 122 main/asc + 8 WS1 + 8 WS2 | 0 | [`04-optional-push.build`](04-optional-push.build) | Import `04-optional-push.build` as a guide build |
| **5** | Endgame target — Oracle | 95 (snapshot) | Oracle | 6 total = 3 main/asc + 2 WS1 + 1 WS2 | 3 | [`05-endgame-shaman.build`](05-endgame-shaman.build) | Paste [`05-endgame-shaman.pob.txt`](05-endgame-shaman.pob.txt) (full build) or import the `.build` as a guide build |

### How to import

- **In-game, PC / Steam Deck:** copy the stage `.build` file into `Documents/My Games/Path of Exile 2/BuildPlanner` (Steam Deck: `/home/deck/.local/share/Steam/steamapps/compatdata/2315204395/pfx/drive_c/users/steamuser/Documents/My Games/Path of Exile 2/BuildPlanner`). Put it directly in that folder, not a subfolder. In game open the Passive Skill Tree (`P`), click the Build Planner button at the top-left and pick the stage.
- **In-game, console or account upload:** upload the `.build` at `pathofexile2.com/my-account/builds/upload`; it then syncs to the game.
- **SolvedExile:** `Builds -> Import -> Paste a build` (or `File`), choose Path of Exile 2, paste a PoB code or drop/select a `.build`. Guide `.build` files open as guide builds at the **Character level** set in the import preview (default 100): nothing is equipped and DPS is 0, and gear hints appear only in the **Items** tab as collapsed **Suggested** rows under the **Empty** slots, filtered to the level band that contains that level (set it to your level so the right band's hints show; a Weapon Set 2 hint such as a trap switch shows only with the **II** toggle). The endgame `.pob.txt` gives the full calculation.

## How the build plays (from the guide)

**How it Plays**

Play style paragraph.

**Guide strengths:** Fast clear, Cheap start

**Guide weaknesses:** Squishy early

### Guide reference: How it Scales

Scaling paragraph from the guide.

### Guide reference: Ascendancy

Ascendancy paragraph from the guide.

### Guide reference: Ascendancy

Ascendancy overview paragraph.

### Guide reference: Quest Rewards

Quest rewards intro paragraph.

3 quest-reward entries are listed by the guide (Act 1 1, Act 2 1, Act 4 1). Some quests offer alternative rewards in game; the table lists the guide's listed picks.

| Act | Area | Quest / source | Listed reward |
|---|---|---|---|
| Act 1 | Clearfell | Wounded Beast | +1 Passive Skill Point |
| Act 2 | Vastiri | Trail | +1 Passive Skill Point |
| Act 4 | King's March | Heart | +2 Weapon Set Points; Skill Gem (Lv 13) |

### Guide reference: FAQ

Q: Is it cheap?
A: Yes.

### More from the guide: End of Act 4: Dropping Traps and Getting Eclipse

Extra act 4 section.

### More from the guide: Guide changelog (recent updates)

Changelog text.

## Stage 01 — Act 1 (level ~1-15) · Oracle (Druid)

**File for the game:** [`01-act-1.build`](01-act-1.build) · **Source variant:** `Act 1` — Maxroll `S1` [Synthetic Dagger Build](https://maxroll.gg/poe2/build-guides/the-dagger-shadow-leveling-guide). Representative level for calculations: 15 (from title).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Level range taken from the guide/variant title: ~1-15. Point math: **13 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

*Level note:* Title note for Act 1.

**Source-data flags for this stage:**

- **Missing ascendancy in this export:** Missing asc message.
- **Campaign ascendancy front-loading:** Front-loaded message.
- **Stale planner note text (cross-checked against 1.0 tree):** Stale note message.
- **0 gear hints in the `.build`:** Gear missing message.
- **Gear tooltip not captured:** Tooltip missing message.
- **Guide-state priorityList disagrees with the `.build`:** Priority mismatch message.
- **Guide-state priorityList uses old names:** Priority stale message.
- **Downloaded `.build` differs from guide state:** Tree mismatch message.
- **Support gem missing from bundled gem database:** Support gem message.
- **Unknown custom flag:** Custom anomaly message.

**Passive tree (17 total = 14 main/asc + 2 WS1 + 1 WS2 unique passives):**

- Count: **17** unique passives (14 main/ascendancy, 2 WS1, 1 WS2).
- Attribute picks in this file: Strength 1, Dexterity 1, Intelligence 1, Any 1.
- Ascendancy notables: **Entwined Realities**, **The Unseen Path** (4 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**.
- Notable order from the guide (new this stage): 1. Fast Acting Toxins; 2. Efficient Killing *(keystone)*; 3. Entwined Realities.
- Weapon set 1: 2 points. New this stage: 2 points.
- Weapon set 2: 1 points. New this stage: 1 points.

**Passive allocation order (parsed from the export's Allocation Step notes):**

- **Main tree / ascendancy:**
  - Steps 1–10: Fast Acting Toxins → Efficient Killing → Attribute → Attribute → Attribute → Attribute → Zealot's Oath → Shock Chance → Blind Effect → Freeze Buildup
  - Steps 11–12: Oracle → Entwined Realities
- **Weapon set 1:**
  - Step 1: WS1 step
- **Weapon set 2:**
  - Step 1: WS2 step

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

Rotation note: 1. Shroud -> 2. Sandblast. keep braces plain

**Guide widget — Gear rules:**

Equipment notes for Act 1.

**Gear checklist for this stage:**

| Slot | Level band | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|---|
| Weapon (set 1) | Lv 0-9 | Winter's Bite | Adds 10 to 20 Physical Damage; crafted +20% Critical Damage Bonus; Critical Damage Bonus |
| Off-hand (set 1) | Lv 0-9 | RARE - Rare Shield "Bastion" | +20 to maximum Life; - 5% to all Resistances |
| Life flask | Lv 0-9 | NORMAL - Life Flask | Recovers 100 Life |
| Weapon (set 1) | Lv 10-49 | MAGIC - Simple Dagger | +5 to Strength |
| Charm 1 | Lv 10-49 | Charm of Fire | +10% Fire Resistance |
| Charm 2 | Lv 50-64 | RARE - Rare Charm | +5% Movement Speed |
| Charm 3 | Lv 65-100 | NORMAL - Stone Charm | Stun threshold +20 |
| Charm 1 | Lv 0-100 | NORMAL - Legacy Charm | legacy id |
| Charm 1 | Lv 0-100 | NORMAL - Charm as Flask1 | slot 2 |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

Several gear sets are bundled in this `.build`; the Level band column is each entry's `level_interval` from the export (Maxroll exports all gear variants/skill steps with their level bands).

**Jewels (from planner state — not in the `.build`):** **Against the Darkness** (unique jewel, node `node-55`); rare **Rare Jewel** jewel (base `rare jewel`, node `node-94`); rare **no-name** jewel.
**Coins (from planner state):** `[{"id": "coin-a"}, {"id": "coin-b"}]`

## Stage 02 — Maps (derived level target ~52-70) · Shaman (Druid)

**File for the game:** [`02-maps.build`](02-maps.build) · **Source variant:** `Maps` — Maxroll `S1` [Synthetic Dagger Build](https://maxroll.gg/poe2/build-guides/the-dagger-shadow-leveling-guide). Representative level for calculations: 70 (from config).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Target band ~52-70 is **derived/user-configured**, not stated in the variant title — Derived from guide's Lv 70 pivot. Point math: **16 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

**Changes vs previous stage (Stage 01 → Stage 02):**

- **Passive tree:** differs from 01 — 8 same, 9 removed, 13 added.
- Removed vs 01: key nodes: The Unseen Path, Entwined Realities; filler: Attribute x2, Passive Point (asc), Freeze Buildup, Frenzy Charge Duration, Attack Speed, Oracle (asc).
- Added vs 01: key nodes: Bringer of the Apocalypse, Insightfulness, Druidic Champion, Turning of the Seasons, Reactive Growth, Storm Swell, Ritual Cadence (keystone); filler: Ambush Damage and Maximum Darkness, Freeze Buildup, Attack Speed, Shaman (asc), Physical Damage and Reduced Duration, Elemental Damage and Freeze Buildup.
- **Skills and supports:** identical to 01.
- **Gear:** identical to 01.
- **Rotation / skill notes:** identical to 01.
- **Variant description:** differs (see each stage's variant description).

**Passive tree (21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 unique passives):**

- Count: **21** unique passives (15 main/ascendancy, 3 WS1, 2 WS2, 1 WS3).
- Attribute picks in this file: Strength 1, Dexterity 1.
- Ascendancy notables: **Turning of the Seasons**, **Bringer of the Apocalypse**, **Druidic Champion**, **Reactive Growth** (5 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**, **Ritual Cadence**.
- Weapon set 1: 3 points. New this stage: 2 points.
- Weapon set 2: 2 points. New this stage: 2 points.
- Weapon set 3: 1 points. New this stage: 1 points.

**Passive allocation order (parsed from the export's Allocation Step notes):**

- **Main tree / ascendancy:**
  - Steps 1–10: Fast Acting Toxins → Efficient Killing → Insightfulness → Storm Swell → Zealot's Oath → Ritual Cadence → Attribute → Attribute → Shock Chance → Blind Effect
  - Steps 11–12: Shaman → Turning of the Seasons
- **Weapon set 1:**
  - Step 1: WS1 step
- **Weapon set 2:**
  - Step 1: WS2 step
- **Weapon set 3:**
  - Step 1: WS3 step

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Sandblast** | 16 | Abiding Hex, Fire Attunement | — |
| **Shroud** | start | Rapid Attacks | — |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Sandblast:** Main skill note.
- **Shroud:** Utility note.

**Guide widget — Gear rules:**

New equipment notes for Maps.

*Guide widget notes unchanged from Stage 01: Skill gems / rotations.*

**Gear checklist:** unchanged from the previous stage (the export has the same slots and notes). Keep following the gearing rules above.

## Stage 03 — Endgame (level ~65+) · Shaman (Druid)

**File for the game:** [`03-endgame.build`](03-endgame.build) · **Source variant:** `Endgame` — Maxroll `S1` [Synthetic Dagger Build](https://maxroll.gg/poe2/build-guides/the-dagger-shadow-leveling-guide). Representative level for calculations: 65 (from planner profile metadata).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Level range taken from planner profile metadata (buildMetadata.minLevel; Maxroll's export panel labels the profile 'Lv.65+'): ~65+. Point math: **16 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total.

*Level note:* Metadata note.

**Changes vs previous stage (Stage 02 → Stage 03):**

- **Passive tree:** identical to 02 (21 entries).
- **Skill / support differences vs 02:** added skill(s): Spark; dropped skill(s): Shroud; Sandblast: add Rapid Attacks; drop Abiding Hex.
- **Gear differences vs 02:** Charm 1: - NORMAL - Charm as Flask1; Charm 2: - RARE - Rare Charm; Charm 3: - NORMAL - Stone Charm; Helmet: + RARE - Brigand Mask; Weapon (set 1): MAGIC - Simple Dagger → Winter's Bite.
- **Rotation / skill notes:** differ from 02 (see each stage's widget notes).
- **Variant description:** differs (see each stage's variant description).

**Passive tree (21 total = 15 main/asc + 3 WS1 + 2 WS2 + 1 WS3 unique passives):**

- Count: **21** unique passives (15 main/ascendancy, 3 WS1, 2 WS2, 1 WS3).
- Attribute picks in this file: Strength 1, Dexterity 1.
- Ascendancy notables: **Turning of the Seasons**, **Bringer of the Apocalypse**, **Druidic Champion**, **Reactive Growth** (5 ascendancy entries in this `.build`).
- Keystones: **Zealot's Oath**, **Ritual Cadence**.
- Weapon set 1: 3 points.
- Weapon set 2: 2 points.
- Weapon set 3: 1 points.

**Passive allocation order (parsed from the export's Allocation Step notes):**

- **Main tree / ascendancy:**
  - Steps 1–10: Fast Acting Toxins → Efficient Killing → Insightfulness → Storm Swell → Zealot's Oath → Ritual Cadence → Attribute → Attribute → Shock Chance → Blind Effect
  - Steps 11–12: Shaman → Turning of the Seasons
- **Weapon set 1:**
  - Step 1: WS1 step
- **Weapon set 2:**
  - Step 1: WS2 step
- **Weapon set 3:**
  - Step 1: WS3 step

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|
| **Sandblast** | 65 | Fire Attunement, Rapid Attacks | Rapid Attacks |
| **Spark** | 65 | Abiding Hex | Abiding Hex |

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Skill usage notes (embedded in the `.build` `additional_text`):**

- **Sandblast:** Endgame main note.

**Guide widget — Skill gems / rotations:**

Changed rotation note.

**Guide widget — Skill / rotation notes:**

- **Boss Rotation:** Shroud → Sandblast *(Burst)*

**Gear checklist for this stage:**

| Slot | Base / unique | Key mods / stat priorities (first few) |
|---|---|---|
| Weapon (set 1) | Winter's Bite | New mod line |
| Off-hand (set 1) | RARE - Rare Shield "Bastion" | +20 to maximum Life |
| Life flask | NORMAL - Life Flask | Recovers 150 Life |
| Helmet | RARE - Brigand Mask | +30 to Dexterity |

Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.

## Stage 04 — Optional Push (no character-level band stated) · Shaman (Druid)

**File for the game:** [`04-optional-push.build`](04-optional-push.build) · **Source variant:** `Optional Push` — Maxroll `S1` [Synthetic Dagger Build](https://maxroll.gg/poe2/build-guides/the-dagger-shadow-leveling-guide).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. The source export gives no character-level band for this stage (No band stated in export.). Point math: **130 non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). 99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards). This total exceeds the 125-point maximum — the export may double-count points or treat weapon-set points separately; treat any level estimate as unreachable as written.

**Changes vs previous stage (Stage 03 → Stage 04):**

- **Passive tree:** differs from 03 — 0 same, 21 removed, 0 added.
- Removed vs 03: key nodes: Bringer of the Apocalypse, Insightfulness, Fast Acting Toxins, Druidic Champion, Turning of the Seasons, Reactive Growth, Storm Swell, Zealot's Oath (keystone), Ritual Cadence (keystone), Efficient Killing; filler: Ambush Damage and Maximum Darkness, Minion Damage, Attack Speed, Blind Effect, Shaman (asc), Attribute x2, Physical Damage and Reduced Duration, Shock Chance, Freeze Buildup, Elemental Damage and Freeze Buildup.
- **Skill / support differences vs 03:** dropped skill(s): Sandblast, Spark.
- **Gear differences vs 03:** Helmet: - RARE - Brigand Mask; Life flask: - NORMAL - Life Flask; Off-hand (set 1): - RARE - Rare Shield "Bastion"; Ring 2: + Iron Ring (Ring2); Weapon (set 1): Winter's Bite → Winter's Bite (DaggerUnique); Weapon (set 2): + Gothic Sword.
- **Rotation / skill notes:** differ from 03 (see each stage's widget notes).
- **Variant description:** differs (see each stage's variant description).

**Passive tree (138 total = 122 main/asc + 8 WS1 + 8 WS2 unique passives):**

- Count: **138** unique passives (122 main/ascendancy, 8 WS1, 8 WS2).
- Ascendancy notables: none are listed in this `.build` export. Keep the 4 ascendancy entries from Stage 01 (**Entwined Realities**, **The Unseen Path**) — this export lists 0. Finish the remaining points in the endgame trials.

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

## Stage 5 — Endgame target: Level 95 Oracle (poe.ninja snapshot)

**Files:** [`05-endgame-shaman.build`](05-endgame-shaman.build) for the game planner · [`05-endgame-shaman.pob.txt`](05-endgame-shaman.pob.txt) for SolvedExile / Path of Building 2 (full build with items and config).

### Snapshot stats (from the poe.ninja PoB2 export)

| Life | Energy shield | Mana | Spirit | Armour | Evasion | Str / Dex / Int | Fire / Cold / Lightning / Chaos res | Main DPS |
|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2,135 | 3,681 | 831 | 163 | 12,000 | 500 | 120 / 80 / 250 | 75% / 75% / 75% / 10% | 762,000 |

These are Path of Building numbers from the poe.ninja export; SolvedExile recalculates with its own engine and may show different DPS/Spirit values. Treat them as snapshot targets, not guarantees.

### Passive tree

- Cleaned total: **6 passives** — 3 main/ascendancy + 2 WS1 + 1 WS2. Raw poe.ninja export: 12 entries; removed **5 non-tree `QuestFlagRewardPassive*` entries** (character quest flags, not passive nodes).
- Ascendancy notables (8/8 points, plus the start node): .
- Keystone: .
- Main-tree notables (2): Fast Acting Toxins, Efficient Killing.
- Weapon set 1 (2 points) notables: .
- Weapon set 2 (1 points) notables: .

### Skill links

| Active skill | Gem Lv / Quality | Supports |
|---|---|---|
| **Sandblast** | 20 | Abiding Hex, SupportGemBreakPosture |
| **Shroud** | 20 / 10% | SupportGemMartialTempo |
| **Spark** | — | — (granted by gear / weapon swap) |

Skills with no supports in the table are granted by gear or weapon-swap items listed below. The `.pob.txt` preserves gem levels, quality, item mods and config.

### Gear checklist (merged from the PoB2 export)

| Slot | Rarity / item | Base | Key mods (first few) |
|---|---|---|---|
| Weapon 1 | Unique — Winter's Bite | Glass Shank | Physical Damage: 10-20; Adds 10 to 20 Physical Damage; +20% Critical Damage Bonus; Notable Note: ignored? no; +5 to Strength; ...; Runes: Rune of Testing |
| Weapon 2 | Rare — Bastion Guard | Shield Base | +20 to maximum Life; +10% to all Resistances |
| Weapon 1 Swap | Unique — Winter's Bite | Glass Shank | Physical Damage: 10-20; Adds 10 to 20 Physical Damage; +20% Critical Damage Bonus; Notable Note: ignored? no; +5 to Strength; ...; Runes: Rune of Testing |
| Helmet | Rare — Bastion Guard | Shield Base | +20 to maximum Life; +10% to all Resistances |
| Body Armour | Rare — Bastion Guard | Shield Base | +20 to maximum Life; +10% to all Resistances |
| Gloves | Rare — Bastion Guard | Shield Base | +20 to maximum Life; +10% to all Resistances |
| Boots | Rare — Bastion Guard | Shield Base | +20 to maximum Life; +10% to all Resistances |
| Amulet | Unique — Winter's Bite | Glass Shank | Physical Damage: 10-20; Adds 10 to 20 Physical Damage; +20% Critical Damage Bonus; Notable Note: ignored? no; +5 to Strength; ...; Runes: Rune of Testing |
| Ring 1 | Unique — Winter's Bite | Glass Shank | Physical Damage: 10-20; Adds 10 to 20 Physical Damage; +20% Critical Damage Bonus; Notable Note: ignored? no; +5 to Strength; ...; Runes: Rune of Testing |
| Ring 2 | Rare — Bastion Guard | Shield Base | +20 to maximum Life; +10% to all Resistances |
| Belt | Rare — Bastion Guard | Shield Base | +20 to maximum Life; +10% to all Resistances |
| Flask 1 | Normal — Life Flask | Life Flask | Recovers 100 Life |
| Flask 2 | Magic — Quicksilver Flask | Quicksilver Flask | +20% Movement Speed |
| Charm 1 | Unique — Winter's Bite | Glass Shank | Physical Damage: 10-20; Adds 10 to 20 Physical Damage; +20% Critical Damage Bonus; Notable Note: ignored? no; +5 to Strength; ...; Runes: Rune of Testing |
| Charm 2 | Rare — Bastion Guard | Shield Base | +20 to maximum Life; +10% to all Resistances |
| Charm 3 | Unique — Winter's Bite | Glass Shank | Physical Damage: 10-20; Adds 10 to 20 Physical Damage; +20% Critical Damage Bonus; Notable Note: ignored? no; +5 to Strength; ...; Runes: Rune of Testing |
| Unknown Slot | Unique — Winter's Bite | Glass Shank | Physical Damage: 10-20; Adds 10 to 20 Physical Damage; +20% Critical Damage Bonus; Notable Note: ignored? no; +5 to Strength; ...; Runes: Rune of Testing |

Socket jewels into the allocated jewel sockets; poe.ninja lists base jewels separately on the character page. Confirm exact rolls and availability in your league before buying — a snapshot reflects one character at one moment.

## The pivot: Shaman -> Oracle endgame

Both builds are **Druid** (same base class), but the last stage is **Shaman** and the endgame target is **Oracle**. In PoE 2 1.0 you can switch to another ascendancy of the same base class (not your base class): refund every ascendancy point, complete a trial that would grant your current number of ascendancy points, then pick the new ascendancy at the Altar of Ascension.

### 1. Before you respec

- Farm with the Stage 04 Shaman build and assemble the endgame gear above; a full late-game respec costs a large amount of gold and the Oracle tree expects the endgame gear's attributes, resistances and defences.
- Check your ascendancy points unlocked: 2, 4, 6 or 8. The trial you redo must grant at least that many points: 2 = 1-floor Trial of the Sekhemas; 4 = 2-floor Sekhemas or 4-trial Trial of Chaos; 6 = 3-floor Djinn Barya (area 60+) or 10-trial Inscribed Ultimatum (area 65+); 8 = 4-floor Djinn Barya (area 75+) or the Trialmaster. Confirm in game before spending gold.
- Put the Stage 5 `.build` file in your BuildPlanner folder first so the final tree and gear hints are visible in game.

### 2. Change Shaman -> Oracle

1. Travel to the end of a Trial of the Sekhemas (Balbala) or Trial of Chaos (Trialmaster).
2. Refund **all** allocated Shaman ascendancy points for gold.
3. Complete a trial that grants your current ascendancy point tier (see step 1).
4. At the Altar of Ascension, choose **Change**, pick **Oracle**, then spend all 8 points following the Stage 5 `.build` highlights.

### 3. Tree respec at a glance (Stage 04 Shaman -> Stage 5 Oracle)

| Scope | Same | Remove | Add |
|---|---:|---:|---:|
| Main tree + ascendancy | 0 | 0 | 3 |
| Weapon set 1 | 0 | 0 | 2 |
| Weapon set 2 | 0 | 0 | 1 |

**Main tree + ascendancy — remove (0):** —.

**Main tree + ascendancy — add (3):** key nodes: Fast Acting Toxins, Efficient Killing; filler: Attribute.

**Weapon set 1 — remove (0):** —.

**Weapon set 1 — add (2):** filler: Physical Damage and Reduced Duration, Minion Damage.

**Weapon set 2 — remove (0):** —.

**Weapon set 2 — add (1):** filler: Attack Speed.

Use the Stage 5 `.build` in game to highlight target nodes; refund removed clusters and spend points along the shortest paths to added notables. Re-check attribute picks afterward.

### 4. Skill and support changes

- Add for Oracle: Sandblast, Shroud, Spark.
- Re-link supports from the Stage 5 skill table; supports and gem quality change between the last stage and the endgame snapshot.

### 5. Gear, weapon swap and flasks

- Replace earlier gear with the Stage 5 gear checklist. Key endgame uniques in the snapshot: Winter's Bite.
- Weapon-swap pieces in the snapshot: Weapon 1 Swap — Winter's Bite. Match weapon-set passives to the same sets.
- Charms/flasks in the snapshot: Life Flask, Quicksilver Flask, Winter's Bite, Bastion Guard, Winter's Bite.

### 6. Verify

- In game: select the Stage 5 `.build` in the Passive Skill Tree Build Planner; confirm all highlighted nodes can be allocated, then check gems at the Gemcutting bench.
- In SolvedExile: open `Builds -> Import`, paste `05-endgame-shaman.pob.txt`, import as a new build and check tree, skills, items and calculated stats.

## Known limits of the source data

- **Maxroll stages** are its own `Export a build file` downloads, one per planner profile; allocation-step notes and weapon-set tags are preserved. Maxroll `.build` files keep Maxroll's slot ids (`Trinket1` x=2–4 for charms, `Flask1` x=0–1 for flasks); other exporters disagree (Mobalytics `Charm1`, PoB2 `Flask1` x=2–4), so verify charm hints in the 1.0 client.
- **Maxroll gear hints are inconsistent across planners:** low-level profiles can export base types + stat-priority text only, while high-level endgame profiles can export **0 `inventory_slots`** even though the planner state has items. When that happens the gear reference above comes from planner state/hover tooltips and stays out of the `.build` unless `--inject-gear` was passed; capture missing swap slots (e.g. `Weapon2`) via the paperdoll swap button.
- **Maxroll exports are item-less for gear calculations even with hints:** Maxroll `.build` files normally set `level_interval` to `[0, 100]` (or `[1, 100]`) on every entry and carry no character-level labels. One export can bundle **all planner equipment variants and skill steps** with distinct level_interval bands (e.g. gear `[0-9]`, `[10-49]`, `[50-64]`, `[65-100]` and gem steps at 16/33/45/54); those level bands are shown in the gear checklist. A profile's `buildMetadata.minLevel` is stated as `<name> (Lv.N+)` in Maxroll's export panel; other bands are unknown or derived (point math). The planner profile timestamp is UTC while the page displays local time and can show the previous day.
- **Maxroll profiles can omit ascendancy and carry stale widget notes:** a profile export with 0 ascendancy nodes while sibling profiles have them is flagged above — keep the ascendancy from the other stage. Widget note names that do not exist in the GGG 1.0 passive tree are flagged (the cross-check is a heuristic and can list prose false positives — keep real stale ascendancy/passive/skill names); follow the allocated `.build` nodes instead. A non-final leveling export that lists all 8 ascendancy entries is flagged as campaign front-loading (only 4 ascendancy points are obtainable in the campaign).
- **Endgame PoB2 code:** the poe.ninja `.pob.txt` provides the full calculation for the endgame stage; guide `.build` stages still open as guide builds (0 DPS).
- **SolvedExile guide-build numbers are its own interpretation:** `.build` files open as guide builds at the Character level chosen in the import preview (default 100) and compute 0 DPS; SolvedExile can show different point totals, Ascendancy/weapon-set counts, or drop disconnected nodes/unavailable gems compared with the raw `.build` entries. Imports with unequipped gear hints can warn about low attributes or negative unreserved Spirit — those are guide-import artifacts, not file errors. Treat the in-game client as the source of truth for highlights.
- **Notes enrichment affects presentation only:** description and `skills[].additional_text` render in SolvedExile's Notes tab (build name, author, link, description, per-skill notes, gear hints/allocation steps) and improve the guide preview; they do not improve DPS. Plain ASCII with no brace markup was verified in SolvedExile; in-game display/truncation of long descriptions has not been verified here.
- **Validation on Windows:** Python does not expand `*.build` in PowerShell; pass the folder, a quoted wildcard (`validate_build.py "out/builds/*.build"` — the validator expands it), or `Get-ChildItem out/builds -Filter *.build | ForEach-Object { $_.FullName }`. Empty `inventory_slots: []` and an omitted `inventory_slots` key are both valid `.build` shapes.
- Guide site pages and embedded data can change; source PoB codes can lag behind a guide's `.build` exports. Always compare against the live page before spending currency.
- PoE 2 1.0 is new (December 2026); balance patches can change gems, passives and costs.
