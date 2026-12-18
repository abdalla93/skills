# Browser extraction and verification recipes

These recipes assume the T3 Code preview browser (`preview_*` tools) or an equivalent Playwright-controlled browser. Selectors were observed on 2026-12-16/17; if a site changes, inspect the DOM and adapt. Respect each site's terms (never call poe.ninja's internal builds API; open the user's page and use its own UI).

In the shell commands below, `$SKILL_DIR` is this skill's directory and `$WORK` is your working folder.

## Contents

- [1. Mobalytics guide](#1-mobalytics-guide)
- [2. poe.ninja character](#2-poeninja-character)
- [3. Maxroll guide or planner](#3-maxroll-guide-or-planner)
- [4. Verifying in SolvedExile](#4-verifying-in-solvedexile)
  - [Import a `.build` file (guide build) — desktop flow](#import-a-build-file-guide-build--desktop-flow)
  - [Import a PoB2 code (full build)](#import-a-pob2-code-full-build)
  - [Copy a SolvedExile link](#copy-a-solvedexile-link)
  - [No PoB2 code published (Maxroll planners / some Mobalytics guides)](#no-pob2-code-published-maxroll-planners--some-mobalytics-guides)
  - [Direct URL support](#direct-url-support)

## 1. Mobalytics guide

1. Open the guide URL in a browser tab and wait for the title to load (Cloudflare may take a few seconds). **Keep the exact URL** — a query parameter such as `?ws-…=activeVariantId%2C6` selects the active variant (e.g. BiS) and is captured by `make_mobalytics.py` as `active_variant`; the page's default preview variant (`data.previewVariantId`) can be different (e.g. Endgame Crit).
2. Save `window.__PRELOADED_STATE__` as a file by triggering a browser download:

   ```js
   (() => {
     const s = JSON.stringify(window.__PRELOADED_STATE__);
     const a = document.createElement('a');
     a.href = URL.createObjectURL(new Blob([s], { type: 'application/json' }));
     a.download = 'mobalytics-state.json';
     document.body.appendChild(a); a.click();
     return 'state bytes=' + s.length;
   })()
   ```

   Copy the completed download path from the browser tool's downloads list (e.g. `.../downloads/<hash>/<file>`) into your working folder.
3. Open the **Download Build File** dialog and download the ZIP:

   ```js
   (() => {
     const btn = [...document.querySelectorAll('button')].find(b => b.innerText.trim() === 'Download Build File');
     if (!btn) return 'button not found';
     btn.click();
     return 'dialog opened';
   })()
   ```

   Wait ~1 s, then click the dialog's own `Download Build File` button:

   ```js
   (() => {
     const d = [...document.querySelectorAll('[role=dialog],dialog')].find(x => x.offsetParent !== null && x.innerText.includes('Download Build File'));
     if (!d) return 'dialog not found';
     const b = [...d.querySelectorAll('button')].find(x => x.innerText.trim().includes('Download Build File'));
     b.click();
     return 'download started';
   })()
   ```

   The ZIP (e.g. `SHRED Oracle Druid Build League Starter for 1.0.zip`) appears in the downloads list. Extract it, or pass the ZIP directly to `$SKILL_DIR/scripts/make_mobalytics.py --zip`.
4. Useful facts to check in the saved state before running the script:
   - The guide document lives at `poe2State.apollo.graphqlV2.queries[...].state.data[0].game.documents.userGeneratedDocumentBySlug.data`.
   - Variant order: `data.buildVariants.values` (ids like `1, 2, 4, 5, <uuid>, 6`) matches `content[...childrenVariants]`. Titles with no `Level A-B` token (`Early Maps`, `Endgame Crit`, `BiS`) have no stated level band.
   - `data.pobCode` may be `null`/empty and the `Poe2DocumentUgWidgetPoBImportV1` widget may contain no code — the 2026-12-17 guide had no PoB code. Do not fabricate one; the script keeps `pob_code: null`.
   - `data.questRewards.quests` has the Quest Rewards table (28 entries in the sample; Act counts 5/4/6/9/3/1, raw order not grouped — the script sorts by act and tidies Captain Hartlin's multi-modifier reward).
   - Guide sections (`Build Overview`, `How it Plays`, `How it Scales`, `FAQ`, `Ascendancy`) are `NgfDocumentCmWidgetRichTextSimplifiedV2` content widgets; per-variant widget notes and variant descriptions are extracted by the script. `priorityList` names can be stale (0.5-era names on the same node IDs); the downloaded `.build` is authoritative.
5. Run:

   ```bash
   python "$SKILL_DIR/scripts/make_mobalytics.py" --state "$WORK/mobalytics-state.json" --zip "$WORK/guide-builds.zip" \
     --url "<guide url including ?ws-... query if present>" --out "$WORK/out/builds" --suffix oracle
   # optional: --config "$WORK/stage-config.json"  (labels/codes/order/derived level bands/variant types/route)
   # then optional notes enrichment:
   python "$SKILL_DIR/scripts/enrich_build_notes.py" --summary "$WORK/out/builds/mobalytics_summary.json" --backup-dir "$WORK/clean-builds"
   ```

## 2. poe.ninja character

1. Open the user's character URL in a browser tab. Cloudflare may show `Just a moment...`; wait until the title becomes `Builds - <name> - Path of Exile 2 - poe.ninja` (poll title / body text).
2. Save the PoB2 code from the page's import-code input:

   ```js
   (() => {
     const inp = document.querySelector('input[aria-label="Import code for Path of Building"]');
     if (!inp) return 'PoB input not found yet';
     const code = inp.value;
     const a = document.createElement('a');
     a.href = URL.createObjectURL(new Blob([code], { type: 'text/plain' }));
     a.download = 'poeninja-pob.txt';
     document.body.appendChild(a); a.click();
     return 'PoB bytes=' + code.length;
   })()
   ```

3. Open the Build Planner dialog and download its `.build`:

   ```js
   (() => {
     const b = [...document.querySelectorAll('button')].find(x => x.innerText.trim() === 'Build Planner');
     if (!b) return 'Build Planner button not found';
     b.click();
     return 'dialog opened';
   })()
   ```

   Wait ~0.7 s, then:

   ```js
   (() => {
     const d = [...document.querySelectorAll('[role=dialog],dialog')].find(x => x.offsetParent !== null && x.innerText.includes('Build Planner export'));
     if (!d) return 'dialog not found';
     const b = [...d.querySelectorAll('button')].find(x => x.innerText.includes('Download .build'));
     b.click();
     return 'download started';
   })()
   ```

   Copy the downloaded `<...>.build` file into your working folder. (You can also read the file-name input and the Passive tree / Skills toggles if you want to customise the export.)
4. Run:

   ```bash
   python "$SKILL_DIR/scripts/make_poeninja.py" --pob "$WORK/poeninja-pob.txt" --build "$WORK/poeninja.build" \
     --url "<character url>" --out "$WORK/out/builds" --slug 05-endgame-shaman \
     --name "Shred Shaman Endgame" --author "XiaoGe#1377 (_XiaoJi_) via poe.ninja"
   ```

## 3. Maxroll guide or planner

1. Open the guide URL (`https://maxroll.gg/poe2/build-guides/<slug>`) or the planner URL (`https://maxroll.gg/poe2/planner/<id>`). The script can fetch the HTML itself; if that is blocked, save the page HTML from a browser and pass `--guide-html` / `--planner-html`.
   - Planner HTML embeds the full state in `window.__remixContext.state.loaderData["poe2-planner-by-id"]`.
   - The outer author can be at `profile.data` → `outer.author.user.nickname` (not only `contentCreator`); the profile user is at `profile.user.username`. `make_maxroll.py` resolves both and records the planner UTC timestamp vs page-display date.
2. On the planner page, open the export panel and download one `.build` per profile:

   ```js
   (async () => {
     const sleep = ms => new Promise(r => setTimeout(r, ms));
     const b = [...document.querySelectorAll('button')].find(e => e.offsetParent !== null && (e.innerText || '').trim() === 'In-game Build Planner');
     if (!b) return 'planner menu button not found';
     b.click(); await sleep(500);
     const x = [...document.querySelectorAll('button')].find(e => e.offsetParent !== null && (e.innerText || '').trim() === 'Export a build file');
     if (!x) return 'export menu item not found';
     x.click(); await sleep(500);
     const rows = [...document.querySelectorAll('button')].filter(e => e.offsetParent !== null && /variant/i.test(e.innerText || ''));
     return rows.map(e => (e.innerText || '').replace(/\s+/g, ' ').trim());
   })()
   ```

   The export panel lists buttons like `Campaign 1 variant Campaign (Lv.1+)`, `Maps 1 variant Maps (Lv.1+)`, `Endgame 1 variant Endgame (Lv.1+)`; a profile with `buildMetadata.minLevel` appears with that level suffix, e.g. the ZIGGYD Dagger Shadow planner (`5b9x6007`) lists `Leveling 1 variant Leveling` and `Endgame 1 variant Endgame (Lv.65+)`. Clicking one downloads `<Guide> - <Profile>.build` via a blob and closes the panel. Reopen the menu for each profile (the script downloads one file per click; repeat for every profile):

   ```js
   (async (profileName) => {
     const sleep = ms => new Promise(r => setTimeout(r, ms));
     let b = [...document.querySelectorAll('button')].find(e => e.offsetParent !== null && (e.innerText || '').trim() === 'In-game Build Planner');
     if (!b) return 'menu missing';
     b.click(); await sleep(400);
     let x = [...document.querySelectorAll('button')].find(e => e.offsetParent !== null && (e.innerText || '').trim() === 'Export a build file');
     if (!x) return 'export item missing';
     x.click(); await sleep(450);
     b = [...document.querySelectorAll('button')].find(e => e.offsetParent !== null && (e.innerText || '').includes(profileName) && /variant/i.test(e.innerText || ''));
     if (!b) return 'variant row missing';
     b.click(); await sleep(1500);
     return 'downloaded ' + profileName;
   })("Endgame") // replace "Endgame" with the target profile name
   ```

   Copy the downloaded files from the browser downloads list into `$WORK/maxroll-builds/`. In the preview browser the download `path` entries have **no file extension** — copy each to a file named `*.build` (`Copy-Item <download path> "$WORK/maxroll-builds/<Guide> - <Profile>.build"`). If the export panel closed unexpectedly, rerun the listing snippet above to see the rows again.

   **Note:** Maxroll's export flattens ALL planner steps into the per-profile `.build`: the ZIGGYD `Leveling` profile's 4 equipment variants and 5 skill steps arrived as 57 `inventory_slots` with `level_interval` bands `[0-9]`, `[10-49]`, `[50-64]`, `[65-100]` and 51 gem groups with bands `[0,15]`, `[16,32]`, `[33,44]`, `[45,53]`, `[54,100]`. Only the Endgame export was a single band (`[65,100]`). `make_maxroll.py` keeps those intervals and `compose_plan.py` shows a Level band column when several bands exist.
3. **Check for 0 `inventory_slots` on high-level planner exports.** Maxroll's high-level planner `.build` files can export **no gear hints at all** even though the planner state has the gear in `equipment.variants[active].items` (slot → item ID) and `outer.items[itemId]` (rarity/name/base/ilvl/stats with internal stat IDs). `make_maxroll.py` prints a warning and extracts a gear reference from planner state; for exact display mods/stat priorities, capture browser hover tooltips (step 5) and pass them with `--gear-json`.
4. **Check planner state quirks** (the script flags these):
   - `profile.widgetNotes.ascendancy` can mention removed pre-1.0 node names (e.g. “Reaper's Contract / Elusive Shade” vs allocated Reaper's Touch / Into the Shadows / Dark Fortune; the ZIGGYD guide note names “Veil of Night / Elusive Shade” and recommends Soul Collector while both trees allocate Prospero's Blade). Cross-check against the GGG 1.0 tree; `make_maxroll.py` flags unknown node-like phrases, but its capitalization heuristic still returns some prose false positives (`Prospero's Coins`, `Critically Strike`, …) — curate the list to the genuine stale ascendancy/passive/skill names and cite the allocated notables.
   - A profile `.build` can omit ascendancy entirely (e.g. `After Eclipse` had 0 ascendancy entries while `Until Eclipse` had 4 and endgame had 8). The script flags 0-vs-sibling; keep ascendancy from the other macro stage.
   - A **non-final leveling profile** can list all 8 ascendancy entries in allocation steps 5–15 although only 4 ascendancy points are obtainable in the campaign (ZIGGYD `Leveling`: `Into the Shadows, Reaper's Touch, Dark Fortune, Prospero's Blade` + 4 smalls). `make_maxroll.py` flags it as `ascendancy_frontloaded`; the plan should tell the user to take the early picks first and finish the rest in later trials.
   - `profile.buildMetadata = {"minLevel": 65}` is the source of Maxroll's `Endgame (Lv.65+)` export-panel label; `make_maxroll.py` treats it as an explicit `65+` band (`level_range_origin: "planner profile metadata"`). A profile without `buildMetadata` (e.g. `Leveling`) stays `unknown`.
   - `profile.widgetNotes.skills` can hold structured rotation containers (`rotation-container` → `rotation` data.opener/loop with hints like `Clear rotation`, `Single Target`, `If you have max Glory`). The script renders them to text + `rotations`. The Maxroll guide article also embeds the same rotations as an interactive DOM canvas; `make_maxroll.article_sections()` skips `_Segments_` / `_Canvas_` / `_LoopNote_` and svg/button text so the cleaned rotation text is readable.
   - New 1.0 support gems may be unknown to the bundled gem DB: the ZIGGYD Endgame export contains `Metadata/Items/Gems/SupportGemBreakPosture` (“Break Posture”, Sandblast support, added in the latest update) which is missing from PoB2 v0.26.0's gem data → `validate_build.py` warning `support gem id not in bundled gem database: …` and `support_gem_not_in_bundled_db` anomaly. Keep the ID; it is a warning, not an error.
5. **Capture gear tooltips (optional; needed for exact gear mods/Stat Priority on item-less `.build` exports or swap weapons).**
   - Open the planner page in a browser at desktop width (the paperdoll and planner render at desktop sizes).
   - To reach the swap weapon (slot `Weapon2`, e.g. `Winter's Bite`), click the empty div with class `.equipment_SwapButton__JHw3j` (it adds `.equipment_swapped__AWZd6`); then hover the weapon slot.
   - Hover the **item image** inside `.poe2-PaperdollSlot` at roughly `(rect.left + 8, rect.top + 8)` — do **not** hover socket coordinates, they show rune tooltips. The tooltip appears in `.ui-tooltip-wrapper` and its text contains name, base, item type + `Item Level N`, quality/requirements, exact mods, `[Press Alt to inspect]`, then a `Stat Priority` list.
   - Collect one JSON per profile and pass it to the script:

     ```json
     {"profile": "Rare Daggers", "url": "https://maxroll.gg/poe2/planner/1h3kdg0j",
      "date": "2026-12-17T13:11:51.842Z",
      "items": [{"slot": "Weapon", "tip": "Behemoth Spiker\nPlate Piercer\nDagger: Item Level 80\n..."},
                {"slot": "Weapon2", "tip": "Winter's Bite\nGlass Shank\n..."}]}
     ```

     Slot keys match the planner slots (`Weapon`, `Offhand`, `Weapon2`, `Helm`/`Helmet`, `BodyArmour`, `Gloves`, `Boots`, `Belt`, `Amulet`, `Ring`, `Ring2`, `Flask1`, `Flask2`, `Charm1`, `Charm2`, `Charm3`, …). Tooltip JSON files may also be a list of such profile objects.
   - `make_maxroll.py --gear-json <file>` merges tooltips with planner-state slots; any slot without tooltip (e.g. `Weapon2` if not captured) is listed in `gear_reference.missing_tooltip_slots` and flagged in the plan. The reference stays in the plan/summary; `--inject-gear` is required to put it into `.build` files with 0 `inventory_slots`.
   - Automation loop sketch (run through the browser tool's hover/evaluate primitives; selectors observed 2026-12-17, adapt if Maxroll changes the DOM):

     ```js
     // For each slot element (visible .poe2-PaperdollSlot), in order:
     //   const r = el.getBoundingClientRect();
     //   hover(px(r.left + 8), py(r.top + 8));           // item image corner — NOT socket centres (rune tooltips)
     //   await wait(350);
     //   const tip = await evaluate(() => document.querySelector('.ui-tooltip-wrapper')?.innerText || '');
     //   if (/Socket|Rune|Soul Core/i.test(tip) && tip.length < 80) retry at (r.left + 16, r.top + 16);
     // To capture the swap weapon (Weapon2 / Winter's Bite):
     //   evaluate(() => document.querySelector('.equipment_SwapButton__JHw3j')?.click());
     //   await wait(300);  // paperdoll root now has .equipment_swapped__AWZd6; hover the weapon slot again
     // Save {profile, url, date, items:[{slot, tip}]} per profile and pass with --gear-json.
     ```
6. Run:

   ```bash
   python "$SKILL_DIR/scripts/make_maxroll.py" --url "<guide or planner url>" --out "$WORK/out/builds" --builds-dir "$WORK/maxroll-builds"
   # or: --build "$WORK/file1.build" --build "$WORK/file2.build" ...   (+ --guide-html / --planner-html if fetch is blocked)
   # optional: --config "$WORK/maxroll-stage-config.json"  --gear-json "$WORK/tooltips-rare.json" --gear-json "$WORK/tooltips-belmund.json"
   # optional: --page-updated YYYY-MM-DD  --author name  --name "Plan name"  --inject-gear
   ```

   The script writes `<code>-<label>.build` per matched profile (e.g. `01-until-eclipse.build`, `03a-endgame-a-rare-daggers.build`) and `maxroll_summary.json`. Without `--config`, explicit `Lv A-B`/`Lv A+` profile titles and the profile's `buildMetadata.minLevel` (e.g. `Endgame (Lv.65+)`) become explicit bands; other profiles get `level: null` / `level_range_source: "unknown"` and **no** target level in their `.build` description. The summary now includes cleaned `guide_sections` (rotations, Ascendancy Overview, FAQ, extra narrative sections, changelog), `level_range_origin` / `profile_build_metadata`, and the auto anomalies `ascendancy_frontloaded`, `support_gem_not_in_bundled_db`, `stale_widget_note_nodes` (curate), `missing_ascendancy`, gear flags.

   **Complete guide notes (recommended for finished guides):** after `make_maxroll.py`, generate and apply a full-notes config so the `.build` descriptions (SolvedExile Notes tab / in-game planner) carry every guide part, not just a brief:

   ```bash
   python "$SKILL_DIR/scripts/maxroll_full_notes.py" --summary "$WORK/out/builds/maxroll_summary.json" \
       --guide-html "$WORK/guide.html" --planner-html "$WORK/planner.html" \
       [--config "$WORK/curated-notes.json"] --out "$WORK/notes-config.json"
   python "$SKILL_DIR/scripts/enrich_build_notes.py" --summary "$WORK/out/builds/maxroll_summary.json" \
       --notes-config "$WORK/notes-config.json" --backup-dir "$WORK/clean-builds"
   ```

   Curated `--config` blocks (`brief`, `rotation`, `faq`, `ascendancy`, `extra`, `source`, `skill_notes`, top-level `descriptions` / `skill_notes`) override the auto blocks; supply per-skill usage notes there (not auto-generated). Compare passives/skill IDs/supports/inventory against `$WORK/clean-builds` after enriching (must be identical) and confirm ASCII-only descriptions before composing the plan.

## 4. Verifying in SolvedExile

Use `https://app.solvedexile.com/poe2` in a browser tab. It is a live app, so the exact copy can change; these are the controls observed on 2026-12-17.

### Import a `.build` file (guide build) — desktop flow

1. Click **Builds** (`button[data-testid="desk-builds-button"]`) and wait for the Builds panel to be visible. Do **not** trigger the upload blind: the upload action times out if the import dialog isn't actually open — verify `input[data-testid="build-import-file-input"]` exists in the DOM first.
2. Upload the `.build` file to `input[data-testid="build-import-file-input"]` (Playwright `setInputFiles` / T3 `preview_act` `action:"upload"`). Wait for the preview (build name, warnings, stats preview) to render. Pasting the raw `.build` JSON into `textarea[data-testid="build-import-textarea"]` and clicking `[data-testid="build-import-analyze"]` (Import as new build) reaches the same preview.
3. Optional: the preview has a **Character level** field `input[data-testid="poe2-planner-import-level"]` (min 1, max 100, default `100`). Type a level (e.g. `5`, `20`, `50`) before confirming to open the guide build at that level (`Lv.<N> … (N)` loadout); the confirm button goes briefly disabled while SolvedExile re-analyzes. Click the confirm button `[data-testid="poe2-planner-import-confirm"]` (labelled **Open guide build**). If an "Unsaved changes" confirmation appears (replacing a build), click `[data-testid="unsaved-gate-discard"]` (**Discard**).
4. **Expected result for every `.build` guide import** (Maxroll and Mobalytics):
   - Opens at the chosen **Character level** (default 100; e.g. Lv 5 `Viper Strike Assassin`, Lv 20 `Shadow Extraction Assassin`, Lv 50/100 `Shroud Assassin` for ZIGGYD `01-leveling.build`) with **0 DPS** and the banner `This guide contains progression choices and equipment hints... stats are incomplete`.
   - May show `Dropped N passives disconnected by the 1.0 passive tree` and `Gem unavailable in the current data: …`; these are normal guide-build warnings.
   - **Notes tab:** renders build name, author, link, then `description`, then each skill's `additional_text` under the skill name, then gear hints (and for Maxroll exports, allocation steps). This is where embedded guide notes appear; re-import after running `enrich_build_notes.py` to verify.
     - **Full-guide verification (ZIGGYD, 2026-12-17):** after enriching with `maxroll_full_notes.py` + `enrich_build_notes.py`, check `document.body.innerText` for section headings from the START AND END of the description (e.g. `ACT 1 AND 2 SKILL ROTATIONS`, `DEFENCE AND UTILITY GEARING`, `A TRAP IN YOUR SECOND WEAPON SET`, `CRAFTING WEAPONS WHILE LEVELING`, `CAMPAIGN PROGRESSION TIPS`, `LEVEL 10 TO 15`, `OPTIONAL LEVELING UNIQUES`, `Goldrim`, `FAQ (from the guide)`, `Source: Maxroll guide`) plus `Allocation Step #1` / `Stat Priority` from the export hints.
     - Observed Notes text: **44,964 chars** for `01-leveling.build` (description 30,134 chars) and **29,268 chars** for `02-endgame.build` (description 13,669 chars) — SolvedExile rendered the whole description including the trailing Source line.
   - **Items tab:** nothing is equipped — every paper-doll slot says `Empty` and the gear appears only as a collapsed **Suggested** row underneath (e.g. `SuggestedHoned Dagger (Dex/Int Base)`), clickable to expand Stat Priority / Notes; the Stash stays empty.
     - **Hints are filtered by the chosen Character level:** ZIGGYD `01-leveling.build` (57 hints) rendered 11 at Lv 5 (`Crone Knife` ×2, `Hewn Mask`, `Hermit Garb`, …), 14 at Lv 10/20 (`Simple Dagger` ×2, `Face Mask`, `Waxed Jacket`, …), 15 at Lv 50 (`Phantom Kris`, `Mail Breaker`, …) and 15 at Lv 65/100 (`Honed Dagger` ×2, `Brigand Mask`, `Sleek Jacket`, `Runeforged Goldcast Cuffs`, …); a default Lv 100 import of the leveling file therefore shows only the Lv 65-100 "Early Endgame" band.
     - **Weapon Set 2 hints** (`Weapon2`: `Clamping Trap` [10,49], `Snare Trap` [50,64], endgame `Gothic Sword` + `Elysium`) appear only after clicking `[data-testid="weapon-set-ii"]` (the `I`/`II` toggle in the Items tab).
     - Mobalytics files with 11–15 hints work the same way (e.g. `Crescent Dagger` ×2 …); Maxroll `.build` files with 0 `inventory_slots` show no suggestions at all. Gear hints do not produce DPS.
   - **Guide-import counts are SolvedExile's interpretation** and can differ from the `.build` raw entries:
     - In the 2026-12-17 session — Mobalytics M01 raw 19 → `19/123`, no Ascendancy row, 0/24, 0/24; M02 raw 104 → `69/123`, Asc 8/8, Set I 24/24, Set II 24/24; M03/M04 raw 123 → `89/123`, 8/8, 24/24, 24/24; M05/M06 raw 137 → `119/123`, 8/8, Set I 11/24, Set II 0/24.
     - Maxroll `Until Eclipse` 76 → `72/123` (4/8); `After Eclipse` 97 → `97/123` with no Ascendancy row (confirming the export omission); endgame 124 → `114/123`, 8/8, Set I 8/24, Set II 2/24.
     - **ZIGGYD Dagger Shadow:** `01-leveling.build` (110 passives = 102 regular + 8 ascendancy; 51 gems; 57 gear hints) → title `Lv.100 Shroud Assassin (0 DPS)`, `Points 102 / 123 +21`, `Ascendancy 8 / 8`, `Set I 0/24`, `Set II 0/24`, warnings pip 3; `02-endgame.build` (135 = 111 main incl. 8 ascendancy + 12 WS1 + 12 WS2; 10 gems; 17 gear hints) → title `Lv.100 Sandblast Assassin (0 DPS)`, `Points 115 / 123 +8`, `Ascendancy 8 / 8`, `Set I 12/24`, `Set II 12/24`, warnings pip 4.
   - **Expected attribute/spirit warnings with unequipped gear:** importing M05/M06 flagged Strength 17/40, Intelligence 21/85 and negative unreserved Spirit −100/163 because the snapshot gear is only Suggested. These are guide-import artifacts, not broken `.build` data. ZIGGYD files showed low attributes/Spirit warnings for the same reason (guide hints are unequipped).
   - Notes enrichment changes none of the counts or DPS; it only makes the Notes tab carry the guide parts.
   - **Coverage check:** when the user asks for "all parts", verify the `.build` descriptions (not only the Markdown plan) include the guide's gearing/defence/trap/crafting sections, campaign progression per level, optional uniques, skill rotations + explanations, extra tips, What to Cut, 1.0 gem changes, ascendancy notes, FAQ and endgame coin/sword/mana guidance. A condensed brief alone is incomplete — use `maxroll_full_notes.py` + curated skill notes.
5. **Preview tabs and layout quirks:** preview tabs can switch to a mobile layout (viewport ~472 px; the menu is then `[data-testid="header-more-button"]` → `header-more-import`) or vanish between agent turns; reopen the preview/import flow if needed. Newly opened tabs can come up desktop (~1683 px). Profile/incognito state was not relevant.

### Import a PoB2 code (full build)

- Open `Builds` → Import → paste the raw code into `textarea[data-testid="build-import-textarea"]` (placeholder "A link, a code, XML or a .build file...").
- Wait ~1.5 s. The dialog shows `PoB build code · <Ascendancy> · Level <N>` and enables **Import as new build**. Click it; choose **Discard** if the unsaved-changes confirmation appears.
- Wait ~4–6 s. The page title becomes `Lv.<N> <MainSkill> <Ascendancy> (<DPS> DPS) — Solved Exile`, and the sidebar shows Life, Energy Shield, Mana, Spirit, Effective HP, attributes and resistances.
- A working T3-browser pattern for moving a local file's text into the page: serve the file from a tiny localhost server (`http://127.0.0.1:8765/copy.html?file=...`), click a `Copy to clipboard` button (`navigator.clipboard.writeText`), then focus the SolvedExile textarea and press `Control+V` via the browser tool. Copying the raw code into the real system clipboard also works when doing it by hand.

### Copy a SolvedExile link

- Click `Share` (`button[data-testid="desk-share-button"]`). The popover offers `button[data-testid="share-popover-copy-link"]`, `share-popover-copy-code`, `build-export-native-download` (Download .build), `build-export-download` (Download .xml).
- `Copy link` stores an anonymous snapshot and copies a URL like `https://app.solvedexile.com/b/mb3fazj` (it opens as `/poe2#b=mb3fazj`). It is not permanent unless signed in — always keep the `.pob.txt`/`.build` as the durable deliverable.
- Verified in the 2026-12-16 session: the sample endgame PoB imported and loaded in SolvedExile; its anonymous snapshot link opened in a separate tab with the full build (Lv 99 Shaman, Life 2,135, ES 3,681, SolvedExile DPS ~762k).

### No PoB2 code published (Maxroll planners / some Mobalytics guides)

- Maxroll planner pages expose no PoB2 code/PoB export (only `.build` downloads); the 2026-12-17 Mobalytics guide had `pobCode` empty and an empty Path of Building Code widget.
- In that situation there is no full SolvedExile calculation: every `.build` opens as a guide build (at the Character level set in the import preview, default 100) with **0 DPS** and nothing equipped — gear hints are only collapsed *Suggested* rows under the empty slots in the **Items** tab, filtered by that level (see step 4 above).
- Do not fabricate a PoB2 code and do not describe notes enrichment as a DPS improvement. Full DPS requires a real PoB2 code or manual gear/gem/config setup in SolvedExile/PoB2.

### Direct URL support

Both a Mobalytics guide URL and a poe.ninja character URL pasted into SolvedExile's import box are rejected with `Unsupported URL. Paste a pastebin.com, pobb.in, poedb.tw, pobarchives.com, or Maxroll (maxroll.gg/poe/pob/…) link, a Solved Exile share link, or the raw PoB code.` Use a raw PoB2 code or a `.build` file instead.
