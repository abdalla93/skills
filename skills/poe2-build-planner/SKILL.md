---
name: poe2-build-planner
description: Turn Path of Exile 2 build links (Mobalytics guides, Maxroll guides/planners, poe.ninja characters, PoB2 codes) into a step-by-step leveling-to-endgame build plan with importable in-game `.build` files for GGG's Build Planner and SolvedExile/PoB2-ready codes. Use when the user gives one or more PoE 2 build links and asks for a planner, build steps, `.build` exports, or says they want it to work in the game and/or SolvedExile.
---

# PoE 2 Build Planner

Build a complete, stage-by-stage Path of Exile 2 build from the links the user supplies. Supported inputs: **Mobalytics guides, Maxroll guides/planners, poe.ninja characters, and raw PoB2 codes/XML** — either an early guide + endgame link, or a single source. Output a Markdown plan, game-ready `.build` files for every stage, and a SolvedExile/PoB2 code when the endgame source provides one.

Read `references/formats-and-platforms.md` once before acting if you are unfamiliar with `.build`, PoB2 codes, Mobalytics, Maxroll, poe.ninja, or SolvedExile. `references/browser-recipes.md` has copy-paste browser snippets for extracting data and verifying imports.

## Rules that prevent bad output

- **The game only reads `.build` JSON.** SolvedExile is not the same thing: it accepts raw PoB2 codes/links, PoB2 XML, and `.build` files (which it opens as *guide builds*). Never call a SolvedExile link a game import, or a `.build` file a PoB code.
- **Do not call poe.ninja internal APIs.** Its docs say the builds/profiles API is internal and not for third-party use. Open the user's page in a browser, read the on-page PoB code field, and use the page's own Build Planner download.
- **Do not rebuild synthetic PoB codes from guide approximations.** Hand-built PoB XML from approximate early-game gear failed on import/recalculation in SolvedExile. Ship `.build` files for Mobalytics stages and the exact source PoB2 code for the endgame target. Only use `pob_to_build.py` when the input itself is a PoB code.
- **Mobalytics' page PoB code can be stale — guide-specific, not universal.** On the Arctic Druid sample it was still `treeVersion 0_5` while the downloaded variant `.build` ZIP was 1.0; on a newer Duelist sample the embedded PoB code was valid 1.0. Prefer the ZIP `.build` files + `window.__PRELOADED_STATE__`; ignore or flag an old embedded PoB code.
- **Maxroll exports its own per-profile `.build` files.** Use Maxroll's **In-game Build Planner → Export a build file** downloads (Campaign / Maps / Endgame, …) instead of re-deriving gear text from planner JSON. Maxroll's passive `history` in the planner JSON is an operation log (adds/removes/weapon sets); the `.build` export is the resolved stage. Maxroll `.build` files already include allocation-step notes and weapon-set tags.
- **Slot-id conventions differ by exporter and are not verified in the 1.0 client:** Mobalytics writes charms as `Charm1` x=0–2, Maxroll writes them as `Trinket1` x=2–4, PoB2 writes them as `Flask1` x=2–4. Preserve Maxroll's ids for Maxroll stages; Mobalytics stages are normalised to `Flask1` x=2–4; endgame `.build` merged from PoB2 uses `Flask1`. Say this plainly rather than claiming one convention is confirmed in-game.
- **poe.ninja's Build Planner export has no items and carries quest-flag pseudo-passives.** Strip `QuestFlagRewardPassive*` ids and merge gear hints from the PoB2 code.
- **1.0 tree data only.** Passives are validated against GGG's 1.0 skill-tree export (latest upstream commit is still labelled "1.0.0 preview"; IDs matched both live Mobalytics samples; PoB2 v0.26 switched to the same GGG string IDs). `weapon_set` 3 is accepted and PoB `<WeaponSet3>` is read, although GGG's docs still say 0–2. If a link is for an older patch, say which nodes are missing instead of guessing.

## Workflow

Let `SKILL_DIR` be this skill's directory and `WORK` a fresh folder in the user's workspace. Use `python` (3.10+, stdlib only).

### 1. Decide the mode

- **Early guide link + endgame link (preferred):** Mobalytics **or Maxroll** (staged guide) + poe.ninja character → full staged plan with a transition/pivot section. Continue with steps 2 or 3, then 4–7.
- **Only a guide (Mobalytics or Maxroll):** run step 2 or 3, then compose in **guide-only mode** (`compose_plan.py --moba <guide_summary.json> ...` without `--endgame`). The plan ends at the guide's final variant; do not invent an endgame target.
- **Only a poe.ninja character or a PoB2 code:** run step 4 (or `pob_to_build.py` for a raw PoB code), validate, and deliver the `.build` + `.pob.txt` + a short summary. Explain that a single endgame snapshot has no leveling stages; ask for a leveling guide link if the user wants a low-level-to-endgame path.

### 2. Extract a Mobalytics guide

1. Open the guide URL in the browser. Save `window.__PRELOADED_STATE__` and download the **Download Build File** ZIP using the snippets in `references/browser-recipes.md` §1. Copy both files from the browser downloads folder into `WORK`.
2. Run:

```bash
python "$SKILL_DIR/scripts/make_mobalytics.py" \
  --state "$WORK/mobalytics-state.json" --zip "$WORK/guide-builds.zip" \
  --url "<guide url>" --out "$WORK/out/builds" --suffix oracle
```

   Omit `--suffix` if you do not know the leveling ascendancy yet; it only affects filenames. The script writes one normalized `.build` per non-empty variant, skipping placeholder variants (e.g. `My Character`), parsing explicit `Lvl A-B` ranges from titles, sorting stages by progression, and writing `mobalytics_summary.json`. Check the printed stage lines and the `tree_matches_guide_state` flags in the summary. Level bands for `Act 1 / Maps / Endgame` titles are heuristics and are labelled as such in the plan.

### 3. Extract a Maxroll guide or planner

Maxroll pages are Remix apps and are fetchable with a normal browser UA; the planner state is in `window.__remixContext`. The `.build` exports come from the page's own UI.

1. Open the guide URL (or the planner URL directly, e.g. `https://maxroll.gg/poe2/planner/<id>`). `make_maxroll.py` can fetch both pages itself; if fetching is blocked, save the HTML from a browser and pass `--guide-html` / `--planner-html`.
2. On the planner page click **In-game Build Planner** → **Export a build file**, then click each profile button (`Campaign`, `Maps`, `Endgame`, …). Each click downloads `<Guide> - <Profile>.build` and closes the export panel — reopen the menu for the next profile. See `references/browser-recipes.md` §3 for the exact JS snippet. Collect the downloaded `.build` files in `WORK`.
3. Run:

```bash
python "$SKILL_DIR/scripts/make_maxroll.py" \
  --url "<guide or planner url>" --out "$WORK/out/builds" \
  --build "$WORK/... - Campaign.build" --build "$WORK/... - Maps.build" --build "$WORK/... - Endgame.build"
```

   Or pass `--builds-dir "$WORK/maxroll-builds"`. Outputs `<nn>-<profile>.build` per matched profile (validated, renamed, with Maxroll's allocation-step notes and gear priorities preserved) + `maxroll_summary.json`. If a guide has only one profile, pass that one file. Maxroll `.build` files keep Maxroll's slot ids (`Trinket1` for charms, `Flask1` 0/1 for flasks).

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

Early guide (Mobalytics or Maxroll) **plus** poe.ninja endgame:

```bash
python "$SKILL_DIR/scripts/compose_plan.py" \
  --guide "$WORK/out/builds/<mobalytics|maxroll>_summary.json" \
  --endgame "$WORK/out/builds/poeninja_summary.json" \
  --out "$WORK/out" --builds-subdir "builds/" --filename "step-by-step-plan.md"
```

Guide only (no endgame link; omit `--endgame`):

```bash
python "$SKILL_DIR/scripts/compose_plan.py" \
  --guide "$WORK/out/builds/maxroll_summary.json" \
  --out "$WORK/out" --builds-subdir "builds/" --filename "step-by-step-plan.md"
```

- `--moba` is kept as an alias of `--guide`. The plan includes source links, format explanation, stage table, import instructions, guide play pattern, per-stage passives / weapon sets (WS1–3) / priority order / allocation steps (when the export has Maxroll-style `Allocation Step` notes) / gem tables / gear checklists. With `--endgame` it adds endgame stats, gear, skills and a transition section.
- The transition section adapts: same ascendancy → no respec; same base class + different ascendancy → ascendancy-change steps + tree/skill/gear diffs; different base class → warns that a new character is required.
- Add `--solvedexile-link "<url>"` once you have verified a SolvedExile snapshot link for the endgame build (step 6).

### 6. Verify

1. **Files:** run `python "$SKILL_DIR/scripts/validate_build.py" "$WORK/out/builds/"*.build`. Expect 0 errors and 0 warnings for cleaned outputs (the validator knows about legacy ids, so warnings here mean something needs fixing).
2. **SolvedExile, endgame PoB2 code (do this when browser tools exist):** open `https://app.solvedexile.com/poe2` → `Builds` → `Import` → paste `05-endgame-shaman.pob.txt` → `Import as new build` → confirm the title becomes `Lv.<level> <MainSkill> <Ascendancy> (<DPS> DPS) — Solved Exile` and stats are populated. Optionally click `Share` → `Copy link` and pass that URL to `compose_plan.py --solvedexile-link` (see `references/browser-recipes.md` §4). Anonymous links are snapshots; keep the `.pob.txt`.
3. **SolvedExile, stage `.build` files:** import one or two via `Builds → Import → File`. Expect the guide-build preview and "Open guide build"; warnings like "Dropped N passives disconnected by the 1.0 passive tree", "Gem unavailable in the current data: …" and incomplete stats are normal for `.build` guide imports. Do not present this as a full calculation.
4. **In-game:** the environment usually has no PoE 2 client. Validate the JSON and state clearly in your reply that in-game loading was not run in this environment (unless the user confirms it).

### 7. Deliver

Final folder layout:

```
<out>/
  step-by-step-plan.md
  manifest.json
  builds/
    01-<stage>.build              (one .build per guide variant / Maxroll profile)
    ...
    05-endgame-shaman.build
    05-endgame-shaman.pob.txt     (exact poe.ninja PoB2 code, when an endgame link was supplied)
    <mobalytics|maxroll|poeninja>_summary.json   (working data; keep or omit)
```

In the reply, give the plan path, the stage files, the verified SolvedExile result/link (or say plainly what could not be tested), and the source-specific caveat: an ascendancy switch within the same base class is a respec; a different base class needs a new character; `.build` has no structured gem levels/quality (PoB2 `.pob.txt` is the full-stat import).

## Single-source and fallback paths

- **Raw PoB2 code / pobb.in raw text / XML file only:**
  ```bash
  python "$SKILL_DIR/scripts/pob_to_build.py" --pob "$WORK/code.txt" --out "$WORK/out/builds" \
    --slug 01-endgame --name "My Build" --link "<source url>"
  ```
  This decodes the code, maps tree/skills/items, writes `.build` + `.pob.txt` + `pob_summary.json`. For pobb.in use `https://pobb.in/<id>/raw` with a normal browser UA; if a link is unsupported, ask the user to paste the raw PoB code.
- **Only a Mobalytics or Maxroll guide (no endgame link):** run `make_mobalytics.py` or `make_maxroll.py`, then call `compose_plan.py --guide <summary.json>` **without** `--endgame`. It produces a guide-only plan with every stage and no invented endgame section.
- **Missing data / private page:** poe.ninja profiles can be private and Cloudflare may block headless fetch; Maxroll pages usually fetch with a browser UA. If a page fails, ask the user to copy the needed fields/downloads from their own browser. Never guess values.
- **Mobalytics page structure changed:** the script locates the document anywhere in `__PRELOADED_STATE__` (`data.buildVariants` + `data.pobCode` + `content`); if pairing fails, inspect the downloaded ZIP names and pass the extracted folder as `--zip`.
- **Maxroll export panel changed:** the export buttons are the `<button>` elements inside the panel whose text starts with the profile name and contains `variant` (e.g. `Endgame 1 variant Endgame (Lv.1+)`). They download a `.build` via a blob; after each click the panel closes, so reopen `In-game Build Planner → Export a build file`.
- **Path of Building codes/links:** raw PoB2 codes, `pob_to_build.py` for a single build; `pobb.in/<id>/raw`, `poe.ninja/poe2/pob/...` and Maxroll PoB links can be opened in a browser and their generated code copied. No structured leveling stages exist in a single code unless it contains multiple loadouts.

## Files in this skill

- `scripts/poe2lib.py` — shared library: GGG tree/gem lookups, PoB2 codec/parser (including Weapon Set III), PoB→`.build`, `.build` normaliser/validator.
- `scripts/make_mobalytics.py` — Mobalytics state + ZIP → normalized stage `.build` files + summary (filters placeholders, parses `Lvl A-B` ranges, sorts by progression, supports WS3 and explicit level ranges).
- `scripts/make_maxroll.py` — Maxroll guide/planner pages + `Export a build file` downloads → cleaned per-profile `.build` files + summary + guide sections.
- `scripts/make_poeninja.py` — poe.ninja PoB2 code + Build Planner `.build` → cleaned/merged endgame `.build` + `.pob.txt` + summary.
- `scripts/compose_plan.py` — guide summary (+ optional endgame summary) → step-by-step Markdown plan + manifest; guide-only or two-source mode.
- `scripts/pob_to_build.py` — generic PoB2 code/XML → `.build` converter (fallback).
- `scripts/validate_build.py` — validator CLI.
- `assets/ggg_skilltree.json.gz` — GGG 1.0 passive-tree export (fetched 2026-12-16).
- `assets/gem_db.json.gz` — compact gem metadata derived from Path of Building 2 v0.26.0 `Data/Gems.lua`.
- `references/formats-and-platforms.md`, `references/browser-recipes.md` — format facts, site behaviour, browser snippets, sources.

## Data refresh (when a new PoE 2 patch changes the tree/gems)

Replace `assets/ggg_skilltree.json.gz` from `https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/main/data.json` and regenerate `assets/gem_db.json.gz` from PoB2's `src/Data/Gems.lua` (format: blocks keyed by metadata path with `name`, `gameId`, `variantId`, `grantedEffectId`, `gemType`, `Tier`, `naturalMaxLevel`). Then update the "Checked" date in `references/formats-and-platforms.md` and re-validate the sample outputs.
