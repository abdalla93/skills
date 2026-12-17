# Browser extraction and verification recipes

These recipes assume the T3 Code preview browser (`preview_*` tools) or an equivalent Playwright-controlled browser. Selectors were observed on 2026-12-16/17; if a site changes, inspect the DOM and adapt. Respect each site's terms (never call poe.ninja's internal builds API; open the user's page and use its own UI).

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

   The ZIP (e.g. `SHRED Oracle Druid Build League Starter for 1.0.zip`) appears in the downloads list. Extract it, or pass the ZIP directly to `scripts/make_mobalytics.py --zip`.

4. Useful facts to check in the saved state before running the script:
   - The guide document lives at `poe2State.apollo.graphqlV2.queries[...].state.data[0].game.documents.userGeneratedDocumentBySlug.data`.
   - Variant order: `data.buildVariants.values` (ids like `1, 2, 4, 5, <uuid>, 6`) matches `content[...childrenVariants]`. Titles with no `Level A-B` token (`Early Maps`, `Endgame Crit`, `BiS`) have no stated level band.
   - `data.pobCode` may be `null`/empty and the `Poe2DocumentUgWidgetPoBImportV1` widget may contain no code — the 2026-12-17 guide had no PoB code. Do not fabricate one; the script keeps `pob_code: null`.
   - `data.questRewards.quests` has the Quest Rewards table (28 entries in the sample; Act counts 5/4/6/9/3/1, raw order not grouped — the script sorts by act and tidies Captain Hartlin's multi-modifier reward).
   - Guide sections (`Build Overview`, `How it Plays`, `How it Scales`, `FAQ`, `Ascendancy`) are `NgfDocumentCmWidgetRichTextSimplifiedV2` content widgets; per-variant widget notes and variant descriptions are extracted by the script. `priorityList` names can be stale (0.5-era names on the same node ids); the downloaded `.build` is authoritative.

5. Run:

```
python scripts/make_mobalytics.py --state mobalytics-state.json --zip guide-builds.zip \
  --url "<guide url including ?ws-... query if present>" --out <out>/builds --suffix oracle
# optional: --config stage-config.json  (labels/codes/order/derived level bands/variant types/route)
# then optional notes enrichment:
python scripts/enrich_build_notes.py --summary <out>/builds/mobalytics_summary.json --backup-dir <clean-builds>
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

```
python scripts/make_poeninja.py --pob poeninja-pob.txt --build poeninja.build \
  --url "<character url>" --out <out>/builds --slug 05-endgame-shaman \
  --name "Shred Shaman Endgame" --author "XiaoGe#1377 (_XiaoJi_) via poe.ninja"
```

## 3. Maxroll guide or planner

1. Open the guide URL (`https://maxroll.gg/poe2/build-guides/<slug>`) or the planner URL (`https://maxroll.gg/poe2/planner/<id>`). The script can fetch the HTML itself; if that is blocked, save the page HTML from a browser and pass `--guide-html` / `--planner-html`. Planner HTML embeds the full state in `window.__remixContext.state.loaderData["poe2-planner-by-id"]`; the outer author can be at `profile.data` → `outer.author.user.nickname` (not only `contentCreator`) and the profile user is at `profile.user.username`. `make_maxroll.py` resolves both and records the planner UTC timestamp vs page-display date.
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

   The export panel lists buttons like `Campaign 1 variant Campaign (Lv.1+)`, `Maps 1 variant Maps (Lv.1+)`, `Endgame 1 variant Endgame (Lv.1+)`. Clicking one downloads `<Guide> - <Profile>.build` via a blob and closes the panel. Reopen the menu for each profile (the script downloads one file per click; repeat for every profile):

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
})(/* "Endgame" */)
```

   Copy the downloaded files from the browser downloads list into `WORK/maxroll-builds/`.

3. **Check for 0 `inventory_slots` on high-level planner exports.** Maxroll's high-level planner `.build` files can export **no gear hints at all** even though the planner state has the gear in `equipment.variants[active].items` (slot → item id) and `outer.items[itemId]` (rarity/name/base/ilvl/stats with internal stat ids). `make_maxroll.py` prints a warning and extracts a gear reference from planner state; for exact display mods/stat priorities, capture browser hover tooltips (step 5) and pass them with `--gear-json`.
4. **Check planner state quirks** (the script flags these):
   - `profile.widgetNotes.ascendancy` can mention removed pre-1.0 node names (e.g. “Reaper's Contract / Elusive Shade” vs allocated Reaper's Touch / Into the Shadows / Dark Fortune). Cross-check against GGG 1.0 tree; `make_maxroll.py` flags unknown node-like phrases.
   - A profile `.build` can omit ascendancy entirely (e.g. `After Eclipse` had 0 ascendancy entries while `Until Eclipse` had 4 and endgame had 8). The script flags 0-vs-sibling; keep ascendancy from the other macro stage.
   - `profile.widgetNotes.skills` can hold structured rotation containers (`rotation-container` → `rotation` data.opener/loop with hints like `Clear rotation`, `Single Target`, `If you have max Glory`). The script renders them to text + `rotations`.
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
python scripts/make_maxroll.py --url "<guide or planner url>" --out <out>/builds --builds-dir "$WORK/maxroll-builds"
# or: --build file1.build --build file2.build ...   (+ --guide-html / --planner-html if fetch is blocked)
# optional: --config maxroll-stage-config.json  --gear-json tooltips-rare.json --gear-json tooltips-belmund.json
# optional: --page-updated YYYY-MM-DD  --author name  --name "Plan name"  --inject-gear
```

   The script writes `<code>-<label>.build` per matched profile (e.g. `01-until-eclipse.build`, `03a-endgame-a-rare-daggers.build`) and `maxroll_summary.json`. Without `--config`, profile names with no explicit `Lvl A-B` range get `level: null` / `level_range_source: "unknown"` and **no** target level in their `.build` description.

## 4. Verifying in SolvedExile

Use `https://app.solvedexile.com/poe2` in a browser tab. It is a live app, so the exact copy can change; these are the controls observed on 2026-12-17.

### Import a `.build` file (guide build) — desktop flow

1. Click **Builds** (`button[data-testid="desk-builds-button"]`) and wait for the Builds panel to be visible. Do **not** trigger the upload blind: the upload action times out if the import dialog isn't actually open — verify `input[data-testid="build-import-file-input"]` exists in the DOM first.
2. Upload the `.build` file to `input[data-testid="build-import-file-input"]` (Playwright `setInputFiles` / T3 `preview_act` `action:"upload"`). Wait for the preview (build name, warnings, stats preview) to render.
3. Click the confirm button `[data-testid="poe2-planner-import-confirm"]` (labelled **Open guide build**). If an "Unsaved changes" confirmation appears (replacing a build), click **Discard**.
4. **Expected result for every `.build` guide import** (Maxroll and Mobalytics):
   - Opens at **Lv 100** with **0 DPS** and the banner `This guide contains progression choices and equipment hints... stats are incomplete`.
   - May show `Dropped N passives disconnected by the 1.0 passive tree` and `Gem unavailable in the current data: …`; these are normal guide-build warnings.
   - **Notes tab:** renders build name, author, link, then `description`, then each skill's `additional_text` under the skill name, then gear hints (and for Maxroll exports, allocation steps). This is where embedded guide notes appear; re-import after running `enrich_build_notes.py` to verify.
   - **Items tab:** Mobalytics files with gear hints show them only as **Suggested** items (e.g. `Crescent Dagger` ×2, `Kamasan Tiara`, `Reckoner Jacket`, …) — they are not equipped and do not produce DPS. Maxroll high-planner exports have 0 `inventory_slots` and show no gear suggestions.
   - **Guide-import counts are SolvedExile's interpretation** and can differ from the `.build` raw entries: in the 2026-12-17 session — Mobalytics M01 raw 19 → `19/123`, no Ascendancy row, 0/24, 0/24; M02 raw 104 → `69/123`, Asc 8/8, Set I 24/24, Set II 24/24; M03/M04 raw 123 → `89/123`, 8/8, 24/24, 24/24; M05/M06 raw 137 → `119/123`, 8/8, Set I 11/24, Set II 0/24. Maxroll `Until Eclipse` 76 → `72/123` (4/8); `After Eclipse` 97 → `97/123` with no Ascendancy row (confirming the export omission); endgame 124 → `114/123`, 8/8, Set I 8/24, Set II 2/24.
   - **Expected attribute/spirit warnings with unequipped gear:** importing M05/M06 flagged Strength 17/40, Intelligence 21/85 and negative unreserved Spirit −100/163 because the snapshot gear is only Suggested. These are guide-import artifacts, not broken `.build` data.
   - Notes enrichment changes none of the counts or DPS; it only makes the Notes tab carry rotations/how-it-scales/FAQ/Ascendancy/quest rewards.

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

- Maxroll planner pages expose no PoB2 code/PoB export (only `.build` downloads); the 2026-12-17 Mobalytics guide had `pobCode` empty and an empty Path of Building Code widget. In that situation there is no full SolvedExile calculation: every `.build` opens as a guide build at Lv 100 with **0 DPS**, even with gear hints. Do not fabricate a PoB2 code and do not describe notes enrichment as a DPS improvement. Full DPS requires a real PoB2 code or manual gear/gem/config setup in SolvedExile/PoB2.

### Direct URL support

Both a Mobalytics guide URL and a poe.ninja character URL pasted into SolvedExile's import box are rejected with `Unsupported URL. Paste a pastebin.com, pobb.in, poedb.tw, pobarchives.com, or Maxroll (maxroll.gg/poe/pob/…) link, a Solved Exile share link, or the raw PoB code.` Use a raw PoB2 code or a `.build` file instead.
