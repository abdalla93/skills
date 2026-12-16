# PoE 2 build formats and platforms — research notes

Checked 2026-12-16 against live pages and Path of Building 2 v0.26.0 data. PoE 2 is on patch 1.0 (Conquerors of Wraeclast); the passive tree changed heavily at 1.0, so older `.build` files and PoB codes may contain removed nodes.

## 1. In-game Build Planner (`.build`)

Official documentation: <https://www.pathofexile.com/developer/docs/game#buildplanner> (Format version 1, experimental).

- A `.build` file is **plain UTF-8 JSON**: one root `Build` object. No compression, no base64.
- Required: `name` (string). Optional: `author`, `link`, `description`, `ascendancy`, `passives`, `skills`, `inventory_slots`.
- `passives`: array of node-id strings or objects:
  - `id` — `PassiveSkills` string id from GGG's tree data (e.g. `strength89`, `placeholder2`, `AscendancyDruid1Notable1`).
  - `level_interval` — `[min, max]` or single uint.
  - `weapon_set` — 1 or 2 for weapon-set nodes (docs allow 0–2; real exports use 1 and 2 for weapon sets).
  - `additional_text` — tooltip shown on hover.
- `skills`: array of gem-id strings or objects:
  - `id` — metadata path, e.g. `Metadata/Items/Gems/SkillGemEarthquake`. Real files use both `Metadata/Items/Gems/...` and `Metadata/Items/Gem/...` prefixes; both must be accepted.
  - `level_interval`, `additional_text`, `support_skills` (same string/object shape). **Meta gems are not supported.**
- `inventory_slots`: array of objects:
  - `inventory_id` (string), `slot_x` / `slot_y` (uints, default 0), `level_interval`, `unique_name` (English Words-table name), `additional_text`.
- `description` and `additional_text` support markup: `<r>{regular}`, `<b>{bold}`, `<i>{italic}`, `<u>{underline}`, sizes `<s>{...}` `<m>{...}` `<l>{...}`, colors `<red>{...}` `<orange>` `<yellow>` `<green>` `<blue>` `<indigo>` `<violet>` `<black>` `<white>` `<grey>` `<silver>` `<gold>` `<unique>`, and `<rgb(255, 255, 255)>{...}`. Braces are delimiters: strip stray `{}` from mod text.
- **Install (Windows):** `C:/Users/<Name>/Documents/My Games/Path of Exile 2/BuildPlanner/` (Steam Deck: `/home/deck/.local/share/Steam/steamapps/compatdata/2315204395/pfx/drive_c/users/steamuser/Documents/My Games/Path of Exile 2/BuildPlanner/`). The game watches the folder; files must sit directly in `BuildPlanner/` and end in `.build`.
- **Account / console upload:** <https://pathofexile2.com/my-account/builds/upload>; subscribed builds sync into the game and work on consoles. In game: Passive Skill Tree (`P`) → Build Planner button (top-left) → pick the build.
- The planner only displays guidance; it does not allocate points or cut gems for you and cannot create/edit builds in-game.

### Real-export conventions worth knowing

- **Passive ids** map 1:1 to GGG's export (`grindinggear/poe2-skilltree-export` `data.json`). Nodes are keyed by numeric id; each node carries string `id`, numeric `skill`, `name`, `stats`, `isNotable`, `isKeystone`, `ascendancyId`, etc.
- **Inventory ids (canonical, from PoB2 `src/Data/InventorySlots.lua` and converter probe tests):**
  - `Weapon1` / `Offhand1` (set 1), `Weapon2` / `Offhand2` (weapon swap / set 2), `Weapon3` / `Offhand3` (set 3), `Helm1`, `BodyArmour1`, `Gloves1`, `Boots1`, `Amulet1`, `Belt1`, `Ring1`, `Ring2`, `Ring3`, `Flask1`.
  - **Charm slot ids are inconsistent across exporters:** PoB2 v0.26 and converter probe tests use `Flask1` with `slot_x` 2/3/4 (0 life flask, 1 mana flask); Mobalytics 1.0 exports use `Charm1` with `slot_x` 0/1/2; Maxroll 1.0 exports use `Trinket1` with `slot_x` 2/3/4. Whether the 1.0 client accepts all three or ignores some has not been verified live. The skill normalises Mobalytics `Charm1` hints to `Flask1` x=2/3/4, preserves Maxroll's `Trinket1`, and uses PoB2's `Flask1` x=2/3/4 for merged endgame files.
  - The 0.5.5-era Mobalytics exports in circulation use `Charm1` + `slot_x` 0/1/2 for charms and sometimes duplicate attribute nodes inside `passives` (also seen in 1.0 Duelist exports). Our normaliser dedupes passives.
- **Weapon set III (1.0):** PoB2 v0.25+ supports a third weapon set; `PassiveSpec.lua` reads `<WeaponSet3>` and `allocMode == 3`; `BuildExportPoE2.lua` writes `weapon_set = node.allocMode`, so a WS3 node would be `weapon_set: 3`. GGG's docs still say 0–2 inclusive; 1.0 guides describe three weapon sets. `poe2lib.py` reads `<WeaponSet3>` and accepts `weapon_set` 0–3. Confirmation in the game client is pending.
- **Skill ids:** PoB2 gem database (`src/Data/Gems.lua`) supplies `name`, `variantId`, `grantedEffectId` (PoB `skillId`), `gemType`, tier. Gem ids seen in real `.build` files match either the `gameId` or the alternate key, so look up by both.
- **Ascendancy ids:** `<Class><N>` strings, e.g. `Druid1` = Oracle, `Druid2` = Shaman, `Ranger1` = Deadeye. Current 1.0 classes/ascendancies come from GGG's export.
- **Limitations:** rare items cannot carry structured mods; uniques can be named but runes/rolls are text; gem levels/quality are not represented in `.build` skill entries; weapon swap is represented by separate weapon-set markers and slots; meta gems unsupported.

## 2. Path of Building 2 (PoB2) code

- A PoB2 export code is **URL-safe base64 (no padding) of zlib-compressed UTF-8 XML** rooted at `<PathOfBuilding2>`. Not the same as `.build`.
- Useful XML elements read/written by this skill:
  - `<Build level className ascendClassName targetVersion mainSocketGroup ...>`
  - `<Tree activeSpec><Spec nodes="csv" ascendancyInternalId="Druid2" ascendClassId="2" classId="11" treeVersion="1_0"><WeaponSet1 nodes="csv"/><WeaponSet2 nodes="csv"/><Sockets>...</Sockets><Overrides><AttributeOverride strNodes="..." dexNodes="..." intNodes="..."/></Overrides></Spec></Tree>`
  - In real PoB XML, `<Spec nodes>` includes the weapon-set nodes **and** `<WeaponSet1/2>` repeat them. Our converter removes those from the main list before re-adding with `weapon_set` markers.
  - `<Skills activeSkillSet="1"><SkillSet id="1"><Skill ...><Gem gemId nameSpec level quality enabled skillId variantId .../></Skill>...`
  - `<Items ...><Item id="...">copy/paste item text</Item>...<ItemSet id="1"><Slot name="Weapon 1" itemId="..."/>...`
  - `<Config activeConfigSet="1"><ConfigSet id="1">...</ConfigSet></Config>` — config strongly affects calculated stats. Do not drop `<Config>` when round-tripping a working PoB build.
- **SolvedExile import observations:** a valid code is detected as `PoB build code · <Ascendancy> · Level <N>` (level is read from `<Build level>`); importing recomputes stats. `.build` files are also accepted (guide-build preview with passives/skills/gear hints, incomplete calculations). Raw XML is accepted as well.
- Hand-built minimal PoB XML is fragile in SolvedExile: generated builds with guide-approximate items triggered import failures/recalculation errors, so this skill ships the **exact poe.ninja PoB2 code** for the endgame stage and uses `.build` for guide stages instead of inventing synthetic PoB builds.

## 3. Mobalytics PoE 2 guides

- Mobalytics is a React SPA; the full guide document is embedded in the page as `window.__PRELOADED_STATE__` (Apollo GraphQL v2 state). Locate the document object containing `data.buildVariants`, `data.pobCode`, `content`, `tags`, `data.questRewards`.
- The page's **Download Build File** button opens a dialog that downloads a **ZIP of `.build` files**, one per displayed variant (for the Arctic Wolf Druid guide: `Act 1`, `Act 2-3`, `Act 4-6`, `Maps`, with emoji filenames). Each `.build` is a full snapshot for that variant.
- Variant metadata (`childrenVariants`) lives in the `NgfDocumentCmWidgetContentVariantsV1` content widget; each variant points to its own Equipment / Skill Gems / Passive Tree / Atlas widgets via `childrenIds`. Equipment and skill notes live in widget descriptions.
- Build data shape:
  - `buildVariants.values[i].passiveTree`: `mainTree.selectedSlugs` (`node-<numeric GGG id>`), `set1Tree`, `set2Tree`, `ascendancyTree`, `attributeNodes`, and `priorityList` entries with slug/name/type.
  - `selectedSlugs` already include some attribute nodes; `attributeNodes` lists them again. Mobalytics' `.build` export consequently contains duplicate attribute ids. Dedupe when normalising.
  - `equipment` holds structured slot items, priorities, and notes; the `.build` export already flattens these to base + numbered mod text per slot.
  - `skillGems` holds active skills and `subSkills` with slugs; the `.build` export carries canonical gem metadata paths and level intervals.
- **Mobalytics `pobCode`:** the separate "Path of Building Code" can lag behind the variant `.build` exports. On the Arctic Wolf Druid guide (2026-12-16) the embedded PoB code had `treeVersion="0_5"` and older gear while the variant `.build` ZIP was 1.0; on a newer Duelist guide (updated 2026-12-15) the embedded PoB code was valid 1.0 (`treeVersion="1_0"`, level 61, 4 skill groups, 14 items). Check `treeVersion` before reusing it; prefer the ZIP `.build` files + embedded state for stages.
- **Placeholder variants:** newer guides can include a `My Character` variant with empty `passiveTree`/`skillTree` data and an empty template `.build` in the ZIP. `make_mobalytics.py` skips placeholder/empty variants and parses explicit `Lvl A-B` titles into level ranges.

## 4. Maxroll guides and planner

- **URLs:** guide pages are `https://maxroll.gg/poe2/build-guides/<slug>`; planner pages are `https://maxroll.gg/poe2/planner/<id>`. Guide pages embed a planner link (`https://maxroll.gg/poe2/planner/<id>`) and the article body inside `<div id="main-article">`.
- **Fetching:** Maxroll pages return normal HTML to a browser-like `curl`/`urllib` request (no Cloudflare challenge observed on 2026-12-16). Both guide and planner pages are Remix apps; the planner page embeds `window.__remixContext = { ... }`.
- **Planner state path:** `__remixContext.state.loaderData["poe2-planner-by-id"].profile.data` is a JSON string. Parse it to get `{profiles: [...], items: {...}, globalNotes, noteLists, author, activeProfile, ...}`. Each profile has `name`, `class` (e.g. `DexIntFour`), `ascendancy` (e.g. `Shadow2`), `level`, `equipment.variants`, `skills.steps`, `passives.variants`, `widgetNotes`, `buildMetadata.minLevel`.
- **Passive `history` is an operation log, not the final tree:** entries are add ids (ints), `{id, set}` weapon-set tags, and `{remove: [ids]}` operations. Replay it in order if you need the final numbers; do not count the raw list length as the build size. Example: an Endgame profile had 223 history entries and resolved to 150 passives in Maxroll's own `.build` export.
- **`.build` export is per profile (Campaign / Maps / Endgame / …):** on the planner page click **In-game Build Planner → Export a build file**; each profile row is a button that downloads `<Guide> - <Profile>.build` (blob). The panel closes after each click. These exports are the best stage source: they contain `additional_text` allocation-step notes for passives (`Allocation Step #N`, `(Weapon Set X)`, `Next node: …`), weapon-set tags, skill groups, and gear entries with base type + `Stat Priority` text. `level_interval` is commonly `[1, 100]` for every entry in Maxroll exports (profile `minLevel` was 1).
- **Slot-id convention:** Maxroll writes flasks as `Flask1` (`slot_x` 0,1) and charms as `Trinket1` (`slot_x` 2,3,4). Mobalytics writes charms as `Charm1` (`slot_x` 0–2). PoB2 writes charms as `Flask1` (`slot_x` 2–4). These disagreements are unresolved in the 1.0 client; preserve each exporter's ids for its own stage files, or probe in game.
- **Guide article:** convert `main-article` headings/paragraphs to text; variant-specific notes are interleaved by the guide's three variant tabs (Campaign / Maps / Endgame), so use the article for overview/intro and the per-profile `.build` exports for stage details.

## 5. poe.ninja PoE 2 builds

- Character page URL shape: `https://poe.ninja/poe2/builds/<league>/character/<account>/<name>` (an `#i=3` style fragment selects a snapshot/index on the page; fetch the URL the user gave you).
- **API policy:** poe.ninja's API docs (<https://poe.ninja/docs/api>) state the builds/profiles API is internal, undocumented, unsupported and **not available for third-party use**; excessive use gets clients blocked. This skill never calls internal poe.ninja APIs. Use a normal browser page load of the user's link, read what the page exposes (the PoB code field), and use the page's own **Build Planner** export button.
- The page includes an `input[aria-label="Import code for Path of Building"]` whose value is the raw PoB2 code (includes items, config, stats, weapon-swap groups).
- The **Build Planner** button opens a dialog: file name input, **Download .build**, **Copy JSON**, toggles for passives, weapon set 1, weapon set 2, and each skill. The export is explicitly "very early" and **does not include items**.
- The `.build` passives list contains pseudo-passive entries starting with `QuestFlagRewardPassive...` (quest flags from the character API, not tree nodes); our cleaner removes them (16 in the sample).
- Because the Build Planner `.build` lacks items, we merge gear hints from the PoB2 code into the final `.build` and preserve the exact PoB2 code for SolvedExile/PoB2.

## 6. SolvedExile (`app.solvedexile.com/poe2`)

- Separate fan-made build simulator/companion (Rust calculation engine; site says data comes from public APIs/community resources; not affiliated with GGG). Its share links look like `https://app.solvedexile.com/b/<id>` (which resolves to `/poe2#b=<id>`).
- **Import dialog** (`Builds → Import → Paste a build`, placeholder "A link, a code, XML or a .build file. Or drop a file here."):
  - Accepts raw PoB2 codes, PoB2 XML, `.build` files, and PoB share links on supported hosts. A rejected Mobalytics build URL and a rejected poe.ninja character URL both produced: "Unsupported URL. Paste a pastebin.com, pobb.in, poedb.tw, pobarchives.com, or Maxroll (maxroll.gg/poe/pob/…) link, a Solved Exile share link, or the raw PoB code."
  - `.build` files are previewed as guide builds: "Passives follow the guide's level ranges and may include the whole planned tree... Item rolls, gem levels and combat settings are incomplete, so its calculated stats are incomplete." Imports ignore the `.build` character level (shows Lv 100 in the opened build) and drop disconnected nodes / unavailable gems with warnings (e.g. `QuestFlag...`, `SkillGemFreezingMark`).
  - Raw PoB2 codes produce a complete build (tree, items, skills, config) and full recalculation. On the sample: page PoB showed 440,587 DPS, SolvedExile calculated ~762k DPS with the same tree/items, Life 2,135, ES 3,681, Mana 831, Effective HP ~30,390 — engines differ, treat numbers as engine-specific.
- **Share panel** (`Share`): `Copy link` creates an anonymous snapshot link immediately (in this session `https://app.solvedexile.com/b/mb3fazj`, opened successfully in another tab and loaded the full build); the UI says "Sign in to give a build a permanent link and a place in the Library", so treat unsigned links as snapshots that may expire. `Copy build code` yields SolvedExile's own compressed code (different from PoB). "More export options → In-game build planner" offers `Download .build` and `Copy file contents`; `Download .xml` exports PoB XML.
- Conclusion: for SolvedExile, **raw PoB2 code is the reliable full-fidelity input**; `.build` works directly as a guide build (passives/skills/gear hints) and is the only format the game itself reads.

## 7. Ascendancy switching and campaign levels (1.0)

- **Switch ascendancy within the same base class:** refund all allocated ascendancy points for gold at Balbala (Trial of the Sekhemas) or the Trialmaster (Trial of Chaos), complete a trial that would grant the same number of points you already have unlocked, then choose the new ascendancy at the Altar of Ascension and reallocate. You cannot change base class. Trial tiers commonly cited: 2 = 1-floor Sekhemas; 4 = 2-floor Sekhemas or 4-trial Chaos; 6 = 3-floor Djinn Barya (area 60+) or 10-trial Ultimatum (area 65+); 8 = 4-floor Djinn Barya (area 75+) or the Trialmaster. Sources: Mobalytics respec guide (updated 2026-12-11), RaidDex respec guide, GGG 2025 patch notes as quoted by GameRant. This is why the sample plan can level as **Oracle** and pivot to **Shaman** on the same Druid.
- **1.0 campaign area levels:** Act 1 = 1–15, Act 2 = 16–31, Act 3 = 33–45, Act 4 = 46–53, Act 5 = 54–60, Act 6 = 61–64; the Ziggurat Refuge (endgame start) is area level 65. Interludes were removed in 1.0. (Output Lag / poe2guide campaign tables, Dec 2026.)

## 8. Key sources

- GGG developer docs, Build Planner: <https://www.pathofexile.com/developer/docs/game#buildplanner>
- GGG skill-tree export: <https://github.com/grindinggear/poe2-skilltree-export> (`data.json`, fetched 2026-12-16)
- PathOfBuildingCommunity/PathOfBuilding-PoE2: `src/Modules/BuildExportPoE2.lua`, `src/Data/InventorySlots.lua`, `src/Data/Gems.lua`, `src/Export/Scripts/buildplanner.lua` (v0.26.0, Dec 2026)
- PraedythXIV/poe2-build-converter: `ARCHITECTURE.md`, `src/convert/mapItems.ts` (in-game probe notes on `Flask1` charm slots)
- chesler410/poe2-build-forge README (game-accepted fixtures, canonical slot vocabulary)
- poe.ninja posts: `/posts/poe2-build-planner-prototype`, `/docs/api`
- Mobalytics guide: `/poe-2/builds/arctic-wolf-druid-screamheart` (Screamheart; updated 2026-12-14); guide on build files `/poe-2/guides/build-files`; ascendancy respec guide `/poe-2/guides/respec-ascendancy`; second sample `/poe-2/builds/cyclone-duelist-build-leveling-starter` (updated 2026-12-15)
- Maxroll guide sample: `https://maxroll.gg/poe2/build-guides/shrapnel-and-dart-trap-infiltrator-build-guide` (planner `https://maxroll.gg/poe2/planner/mvb2l207`, updated 2026-12-16); Maxroll guides: `/poe2/getting-started/how-to-use-the-in-game-build-planner`
- poe.ninja permissions: `/robots.txt` (fetched 2026-12-16) disallows `/dev/` for `*` and everything for `meta-externalagent`, but robots permission does not change the API docs' explicit statement that the builds/profiles API is internal and unavailable to third parties. The skill only opens the user's page in a browser and uses its own UI.
- PoB2 v0.26.0 release (2026-12-14) and PR #2730 "Fix build export using wrong passive IDs"; PoB2 `PassiveSpec.lua` / `BuildExportPoE2.lua` v0.26.0 for Weapon Set III handling
- SolvedExile live UI at <https://app.solvedexile.com/poe2> and its `/updates` page
- Output Lag, "PoE 2 Build Planner: How to Import a Build in 1.0" (Dec 11 2026); "PoE 2 1.0 Campaign" act level tables
