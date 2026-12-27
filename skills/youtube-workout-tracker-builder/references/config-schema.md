# Config schema & build rules

`config.json` is the single source of truth for a tracker. `build_app.py --strict` validates it
before injecting it into `assets/template.html`; fix every reported error and rebuild.

## Top level

```jsonc
{
  "schemaVersion": 1,
  "app": { … },
  "days": [ … ]            // 1–6 training sessions, in tab order
}
```

## `app`

| Field | Required | Notes |
|---|---|---|
| `name` | yes | Brand in the top bar (e.g. `Dud Log`). Plain text; also the PWA launcher `name` / `short_name` (trimmed to 12 chars for `short_name` when longer). |
| `title` | yes | `<title>` and document title prefix (`<title> · <session title>` on each tab). |
| `description` | yes | `<meta name="description">`; also the PWA manifest `description`. |
| `storageKey` | yes | `localStorage` key, `[A-Za-z0-9_.:-]{3,80}`. **Must differ from `dud-log-v1`**; pass `--forbid-storage-key dud-log-v1` to `build_app.py` to enforce. |
| `exportPrefix` | yes | Download filename prefix: `<prefix>-YYYY-MM-DD.json`. |
| `exportApp` | yes | Marker written as `app` in exports; imports from another `app` are rejected. |
| `defaultDay` | yes | One of the `days[].id` values; first visit opens this session. |
| `defaultUnit` | yes | `"kg"` or `"lb"`. Stored weights are always kg. |
| `kicker` | no | Hero eyebrow text, default `Training log`. |
| `footerNote` | no | Footer line, default `Saved in this browser only. Back up or reset your data from History.` |
| `credit` | no | Footer credit line. Keep the react-body-highlighter (MIT) + YouTube stills attribution. |
| `brandIcon` | no | `dumbbell` (default, written by `init_config.py`). The only supported mark: `build_pwa.py` renders it into the PWA/app icons (white on `#131816`). |

`build_pwa.py` needs no config: it reads the launcher name from the built HTML's embedded boot data
(`appName`), the description from `<meta name="description">` and the chrome colour from
`<meta name="theme-color">` (`#F3F4F0`).

## `days[]` (any training session)

| Field | Required | Notes |
|---|---|---|
| `id` | yes | Lowercase slug `[a-z0-9-]`, unique. Used in `body[data-day]`, `#<id>` hash, `#tab-<id>`, history entries. |
| `tabLabel` | yes | Full tab label, e.g. `Push day`, `Full body A`, `Session 1`. |
| `tabShort` | no | Label shown on ≤860 px screens. Derived when omitted: strips trailing `day`/`session`, otherwise first word. Set explicitly if the short form isn't obvious (e.g. `Full` for `Full body A`). |
| `title` | yes | Full session name used in history, toasts, preview meta, document title. |
| `heroWord` | yes | Big hero word (`Push`, `Upper`, `Full`). |
| `heroSuffix` | no | Lighter accent word after it (`day`, `body`, `A`). |
| `description` | no | One-line session description under the hero title. |
| `playlistName` | no | Shown in the playlist pill, preview tag and playlist link title. |
| `playlistId` | yes* | YouTube playlist id appended as `&list=` to every watch link in this session. *Derived from `playlistUrl` when omitted. |
| `playlistUrl` | no | Hero playlist link (`target=_blank`); also the source of `playlistId` fallback. |
| `theme` | yes | One of `cobalt`, `ember`, `moss`, `plum`, `teal`, `graphite`. |
| `sections` | yes | 1+ sections in playlist order. |

### Themes

| Name | Accent | Deep | Soft | Character |
|---|---|---|---|---|
| `cobalt` | `#2547F5` | `#1B37CE` | `#E8ECFF` | electric blue (reference upper day) |
| `ember` | `#C2410C` | `#9A3412` | `#FCE9E1` | burnt orange (reference lower day) |
| `moss` | `#2F6B45` | `#245536` | `#E4F2E9` | deep green |
| `plum` | `#7C3AED` | `#6425D0` | `#F0E9FF` | violet |
| `teal` | `#0F766E` | `#115E59` | `#E0F2F0` | deep teal |
| `graphite` | `#2B3330` | `#1C2220` | `#E9ECEA` | neutral ink |

`build_app.py` generates `:root` (first session) plus `body[data-day="<id>"]` blocks: `--accent`,
`--accent-deep`, `--accent-soft`, `--accent-ring`, `--done-bg`, `--on-dark-accent`.
Heat-map colours are fixed across themes (`--heat-0..3`, see `design-system.md`).

## `days[].sections[]`

| Field | Required | Notes |
|---|---|---|
| `id` | yes | Lowercase slug, unique within the session (`warmup`, `main`, or anything else). Used for pills `#pill-<id>`, lists `#list-<id>`, collapse keys and history groups. |
| `title` | yes | Section heading, e.g. `Warm-up`, `Main workout`, `Finisher`. |
| `blurb` | no | Short description under the heading. |
| `metaLabel` | no | Short label used in preview/muscle meta and history dot context. Derived: first section → `Warm-up`, `main` → `Workout`, others → `title`. |
| `exercises` | yes | 1+ exercises in playlist order. |

**Row layout rule:** the first section (`sections[0]`) uses the compact row (92 px still, 15.5 px
DM Sans title). Every later section uses the featured row (132 px still, 19 px Archivo title).
That is the only semantic attached to section order.

## `exercises[]`

| Field | Required | Notes |
|---|---|---|
| `id` | yes | 11-character YouTube video id (`[A-Za-z0-9_-]{11}`), unique across all sessions. |
| `name` | yes | Clean display name (curated, not the raw title). |
| `tag` | yes | Category pill, e.g. `Chest`, `Shoulder mobility`, `Hamstrings & glutes`. Keep it short (≤ ~22 chars). |
| `tip` | no | `true` adds the accent `Form tips` pill and a tag in the preview dialog. |
| `channel` | yes | Channel name from playlist metadata. |
| `duration` | yes | YouTube duration string, e.g. `0:27`, `6:20`. |
| `sourceTitle` | yes | Real video title (playlist metadata). Used in tooltips, aria labels and the preview provenance line. |
| `heat` | yes | Object mapping muscle key → level `1`/`2`/`3`. Keys must be in the 22-key vocabulary (`muscle-mapping.md`); at least one entry. |
| `heatLabels` | yes | Contextual label for **every** key in `heat`, e.g. `"lower-back": "Lower back (erector spinae)"`. Missing labels fail validation. |
| `shot` | no* | Screenshot curation object (below). *Required for sensible builds; without it `process_stills.py` falls back to frame 0 / thumbnail with a warning. |

### `shot` object

| Field | Default | Meaning |
|---|---|---|
| `source` | `frame` | `frame` (sampled candidate) or `thumbnail` (YouTube still fallback). |
| `frame` | `0` | Candidate index shown on the contact sheet (`#6` → `6`). |
| `path` | – | Explicit source image path (absolute or relative to `--work`); overrides `frame`. |
| `fit` | `crop` | `crop` = 16:9 cover crop around `focus`; `blur-pad` = sharp full-height subject over a blurred, darkened cover background; `contain` = subject on solid dark. |
| `focus` | `[0.5, 0.5]` | Centre of the crop (or horizontal subject position for `blur-pad`) as fractions of the source width/height. |
| `zoom` | `1.0` | ≥1 crop tightness (`1.25` = 25 % tighter; portrait crops get smaller around `focus`). |
| `rotate` | `0` | Clockwise rotation in degrees (90/180/270). |
| `flip` | `false` | Mirror horizontally. |
| `variant` | `maxres` | For `source: "thumbnail"`: `maxres` (maxresdefault → sd → hq), `sd`, or `hq`. |

`t` (seconds) is informational; `process_stills.py` ignores it — `frame` is authoritative.

## `localStorage` + export payload

```jsonc
// storageKey → version 2, saved on every dialog input, check, unit or day change
{ "version": 2, "activeDay": "push", "unit": "kg",
  "logs": { "<videoId>": { "sets": [ { "weightKg": 60, "reps": 10 }, { "weightKg": 60, "reps": 8 } ], "done": false } },
  "history": [ { "id": "s-…", "day": "push", "date": "2026-12-21T12:00:00.000Z",
                 "items": [ { "id": "<videoId>", "sets": [ { "weightKg": 60, "reps": 10 } ] } ] } ] }

// Export backup JSON
{ "app": "<exportApp>", "version": 2, "exportedAt": "…", "activeDay": "push",
  "unit": "kg", "logs": { … }, "history": [ … ] }
```

`normalizeState()` on load/import: each set keeps `weightKg` (finite > 0, stored kg, rounded 5 dp) or
`reps` (positive integer) or both; a set with neither is dropped; at most 20 sets per exercise; `done`
is a strict boolean; history entries need a valid `day` id + parseable `date` + known exercise ids
belonging to that day (deduped), max 500 entries, sorted newest first. **v1 data and v1 backups**
(`{ weightKg, reps }` pairs on logs and history items) are read as one-set lists, so old storage keeps
loading and exports always write `version: 2`. Unknown keys are dropped. Import rejects non-JSON,
non-objects, foreign `app` values, and objects with neither `logs` nor `history`; accepted backups
require confirmation.

## `init_config.py` reference

```text
python scripts/init_config.py --meta playlist-meta.json --out config.json
  [--app-name "Push Pull Log"] [--title "…"] [--description "…"]
  [--storage-key "ppl-log-v1"] [--export-prefix "ppl-backup"] [--export-app "ppl-log"]
  [--default-unit kg|lb] [--default-day <id>]
  [--day "push=Push day:cobalt" --day "pull=Pull day:plum" --day "legs=Leg day:moss"]
  [--warmup "push=2,pull=2,legs=2"] [--merge]
```

- Drafts exercise names via heuristics (strip emoji/hashtags, "How to do…", parentheticals, first
  sentence, sentence case). Always review names; the heuristic cannot turn
  "Knee Pain With Lunges? Try These 3 Tips!" into "Lunges".
- `--warmup` counts split the first N playlist entries into the `warmup` section, the rest into `main`;
  without it a keyword heuristic (warm/mobility/stretch/swing/circles/…) guesses.
- `--merge` keeps curated fields (name, tag, tip, heat, heatLabels, shot, sourceTitle, day fields,
  app fields) for ids that still exist and refreshes playlist facts (channel, duration, order).

## Validation summary (`build_app.py --strict`)

- app fields present; `defaultUnit` kg/lb; `storageKey` charset; `defaultDay` exists.
- 1–6 days; unique slug ids; `tabLabel`/`title`/`heroWord` present; theme known; playlist id present.
- sections non-empty, unique ids, title present; exercises non-empty.
- exercise ids are 11-char YouTube ids and unique across all sessions; name/tag/channel/duration present.
- heat keys known, levels 1–3, every key has a non-empty `heatLabels` string.
- `screenshots/<id>.jpg` exists, reads as JPEG 480×270; files >60 KB warn (strict = fail).
- every template placeholder replaced; no `__PLACEHOLDER__` remains.
