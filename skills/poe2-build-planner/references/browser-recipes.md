# Browser extraction and verification recipes

These recipes assume the T3 Code preview browser (`preview_*` tools) or an equivalent Playwright-controlled browser. Selectors were observed on 2026-12-16; if a site changes, inspect the DOM and adapt. Respect each site's terms (never call poe.ninja's internal builds API; open the user's page and use its own UI).

## 1. Mobalytics guide

1. Open the guide URL in a browser tab and wait for the title to load (Cloudflare may take a few seconds).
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

4. Run:

```
python scripts/make_mobalytics.py --state mobalytics-state.json --zip guide-builds.zip \
  --url "<guide url>" --out <out>/builds --suffix oracle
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

1. Open the guide URL (`https://maxroll.gg/poe2/build-guides/<slug>`) or the planner URL (`https://maxroll.gg/poe2/planner/<id>`). The script can fetch the HTML itself; if that is blocked, save the page HTML from a browser and pass `--guide-html` / `--planner-html`.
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
3. Run:

```bash
python scripts/make_maxroll.py --url "<guide or planner url>" --out <out>/builds --builds-dir "$WORK/maxroll-builds"
# or: --build file1.build --build file2.build ...   (+ --guide-html / --planner-html if fetch is blocked)
```

   The script writes `<nn>-<profile>.build` per matched profile and `maxroll_summary.json`.

## 4. Verifying in SolvedExile

Use `https://app.solvedexile.com/poe2` in a browser tab. It is a live app, so the exact copy can change; these are the controls observed.

### Import a `.build` file (guide build)

- Open `Builds` (`button[data-testid="desk-builds-button"]`) → Import tab.
- The hidden file input is `input[data-testid="build-import-file-input"]` (accepts `.xml,.txt,.sej1,.seb1,.build,.json`). Set the file via Playwright `setInputFiles` / T3 `preview_act` `action:"upload"`.
- Preview shows the build name, warnings (disconnected passives, unavailable gems) and an **Open guide build** button. Click it; if an "Unsaved changes" confirmation appears choose **Discard**.
- Expected for early stage files: opens at Lv 100 with warning `This guide contains progression choices and equipment hints... stats are incomplete`, sometimes `Dropped N passives disconnected by the 1.0 passive tree` and `Gem unavailable in the current data: ...`. That is normal for guide builds.

### Import a PoB2 code (full build)

- Open `Builds` → Import → paste the raw code into `textarea[data-testid="build-import-textarea"]` (placeholder "A link, a code, XML or a .build file...").
- Wait ~1.5 s. The dialog shows `PoB build code · <Ascendancy> · Level <N>` and enables **Import as new build**. Click it; choose **Discard** if the unsaved-changes confirmation appears.
- Wait ~4–6 s. The page title becomes `Lv.<N> <MainSkill> <Ascendancy> (<DPS> DPS) — Solved Exile`, and the sidebar shows Life, Energy Shield, Mana, Spirit, Effective HP, attributes and resistances.
- A working T3-browser pattern for moving a local file's text into the page: serve the file from a tiny localhost server (`http://127.0.0.1:8765/copy.html?file=...`), click a `Copy to clipboard` button (`navigator.clipboard.writeText`), then focus the SolvedExile textarea and press `Control+V` via the browser tool. Copying the raw code into the real system clipboard also works when doing it by hand.

### Copy a SolvedExile link

- Click `Share` (`button[data-testid="desk-share-button"]`). The popover offers `button[data-testid="share-popover-copy-link"]`, `share-popover-copy-code`, `build-export-native-download` (Download .build), `build-export-download` (Download .xml).
- `Copy link` stores an anonymous snapshot and copies a URL like `https://app.solvedexile.com/b/mb3fazj` (it opens as `/poe2#b=mb3fazj`). It is not permanent unless signed in — always keep the `.pob.txt`/`.build` as the durable deliverable.
- Verified in this session: the sample endgame PoB imported and loaded in SolvedExile; its anonymous snapshot link opened in a separate tab with the full build (Lv 99 Shaman, Life 2,135, ES 3,681, SolvedExile DPS ~762k).

### Direct URL support

Both a Mobalytics guide URL and a poe.ninja character URL pasted into SolvedExile's import box are rejected with `Unsupported URL. Paste a pastebin.com, pobb.in, poedb.tw, pobarchives.com, or Maxroll (maxroll.gg/poe/pob/…) link, a Solved Exile share link, or the raw PoB code.` Use the raw PoB code or `.build` file instead.
