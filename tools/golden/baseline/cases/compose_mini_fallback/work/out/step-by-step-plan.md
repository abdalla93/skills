# PoE 2 Step-by-Step Build Plan: Mini Build

A stage-by-stage **game `.build` plan** from the guide. Each stage file goes into the in-game Build Planner folder (or account upload); the same `.build` files import into **SolvedExile** as guide builds. No separate endgame PoB2 snapshot was supplied, so this plan ends at the guide's final variant.

## Sources (PoE 2 1.0; dates from source snapshots)

- **Guide build — Mobalytics `S1`:** [Mini Build](https://mobalytics.gg/poe2/builds/mini) by **Mini Author**. Variants/profiles used: `01` Only Stage. Mobalytics `pobCode` is empty and the Path of Building Code widget has no code.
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

| # | Stage | Level target | Ascendancy | Passives (unique) | Active skill groups | File for the game | SolvedExile |
|---|---|---|---|---|---|---|---|
| **01** | Only Stage | not stated | ? (no asc. nodes in export) | 0 total = 0 main/asc + 0 WS1 + 0 WS2 | 0 | [`01-only-stage.build`](01-only-stage.build) | Import `01-only-stage.build` as a guide build |

### How to import

- **In-game, PC / Steam Deck:** copy the stage `.build` file into `Documents/My Games/Path of Exile 2/BuildPlanner` (Steam Deck: `/home/deck/.local/share/Steam/steamapps/compatdata/2315204395/pfx/drive_c/users/steamuser/Documents/My Games/Path of Exile 2/BuildPlanner`). Put it directly in that folder, not a subfolder. In game open the Passive Skill Tree (`P`), click the Build Planner button at the top-left and pick the stage.
- **In-game, console or account upload:** upload the `.build` at `pathofexile2.com/my-account/builds/upload`; it then syncs to the game.
- **SolvedExile:** `Builds -> Import -> Paste a build` (or `File`), choose Path of Exile 2, paste a PoB code or drop/select a `.build`. Guide `.build` files open as guide builds at the **Character level** set in the import preview (default 100): nothing is equipped and DPS is 0, and gear hints appear only in the **Items** tab as collapsed **Suggested** rows under the **Empty** slots, filtered to the level band that contains that level (set it to your level so the right band's hints show; a Weapon Set 2 hint such as a trap switch shows only with the **II** toggle). Notes embedded in a `.build` render in the **Notes** tab after import. No full PoB code is included in this bundle unless a source provides one.

## How the build plays (from the guide)

_The supplied summary has no narrative guide sections; see the per-stage notes below._

## Stage 01 — Only Stage (no character-level band stated) · ?

**File for the game:** [`01-only-stage.build`](01-only-stage.build) · **Source variant:** `Only Stage` — Mobalytics `S1` [Mini Build](https://mobalytics.gg/poe2/builds/mini).

**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. The source export gives no character-level band for this stage.

**Passive tree (0 total = 0 main/asc + 0 WS1 + 0 WS2 unique passives):**

- Count: **0** unique passives (0 main/ascendancy).
- Ascendancy notables: none are listed in this `.build` export.Spend ascendancy points toward the notables in the guide's final variant as you unlock them.

**Skills and supports:**

| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |
|---|---:|---|---|

Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).

**Gear checklist:** the `.build` export contains 0 `inventory_slots` and no gear reference was extracted. Capture planner gear with browser hover tooltips (`references/browser-recipes.md` §3) or use the planner page; the `.build` carries no gear hints.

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
