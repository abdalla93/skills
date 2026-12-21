# Screenshot curation guide

Every exercise gets a **representative still frame extracted from its linked video**, rendered to
480×270 JPEG and embedded as base64. Stills are the visual heart of the tracker: pick them by
looking at frames, never by trusting a filename or the first frame.

## Why frames instead of thumbnails

- YouTube thumbnails are remote assets (offline-hostile, hotlink-hostile) and are usually title
  cards or clickbait collages, not the movement.
- A decoded frame from the short clip shows the actual exercise at 16:9, includes the person and
  equipment, and is legally the same content the user already linked.
- Exception: when a clip is refused (bot check, removed, geo), fall back to the video's own
  `maxresdefault.jpg` / `sddefault.jpg` / `hqdefault.jpg` and record it.

## Tools and environment

- `python -m yt_dlp` (2024.12+; tested with 2026.12.12), `ffmpeg` on PATH for merging.
- Python with `opencv-python` (decoding/sampling) and `Pillow` (crop, blur-pad, JPEG encoding).
- No browser or cookies are required for the public playlists tested; if a video refuses the
  default client, `fetch_stills.py` retries with `youtube:player_client=android_vr` (progressive
  format `18`), then falls back to a thumbnail.

## Step 1 — sample frames and build contact sheets

```bash
python scripts/fetch_stills.py --config config.json --work work/stills            # all exercises
python scripts/fetch_stills.py --config config.json --work work/stills --only <id> --force
python scripts/fetch_stills.py --config config.json --work work/stills --frames 16 --max-seconds 180
```

What it does per exercise (`videoId`):

1. `yt-dlp` downloads a small clip (≈480p-class source) to `work/stills/clips/<id>.mp4`.
   Format selector (width/height caps both ways so portrait clips are not limited to 240 px):

   ```
   bv*[ext=mp4][width<=1080][height<=1080][width>=480]+ba[ext=m4a]/
   bv*[ext=mp4][width<=1280][height<=1280][height>=480]+ba[ext=m4a]/
   b[ext=mp4][width<=1280][height<=1280]/bv*+ba/b
   ```

   Videos whose metadata duration exceeds `--max-seconds` (default 120 s) are downloaded with
   `--download-sections "*0-120"` so a 6-minute cardio video does not cost 6 minutes of bandwidth.
   Strategy order: default client → `web_safari` → `android_vr` (`18/best[height<=480]/worst`).
2. OpenCV probes fps/size/duration and samples `K` frames (default 12; `--frames 16`) evenly across
   `[0.4 s, duration − 0.35 s]` by **sequential decode** (seeking with `CAP_PROP_POS_MSEC` is
   unreliable on some codecs). Candidates are written at native resolution to
   `work/stills/candidates/<id>/frame-00.jpg …`.
3. A 4×4 contact sheet `work/stills/sheets/<id>.jpg` is drawn: dark background, header with
   `id · WxH · duration · frame count`, source title, tiles labelled `#index  t=…s`.
4. `work/stills/stills-index.json` records status (`ok`, `thumbnail-only`, `failed`), dimensions,
   fps, duration, per-frame timestamps and attempts. Re-running skips cached videos unless
   `--force`; clips are deleted after sampling unless `--keep-clips`.
5. On total download failure it records a `thumbnail-only` sheet so you can still curate the
   fallback.

**Read the contact sheets.** They are the main curation view: 12 frames in reading order, each with
its `#index`. Cross-check `duration` — a 0:05 clip has only ~4.5 s of frames, a 6-minute cardio clip
shows the first 120 s.

## Step 2 — choose a frame and write `shot`

For each exercise add to `config.json`:

```json
"shot": { "source": "frame", "frame": 6, "fit": "crop", "focus": [0.5, 0.44], "zoom": 1.15 }
```

- `frame` is the **candidate index** (`#6` → `6`), not the timestamp. It stays valid as long as
  `--frames` and the sampler do not change; re-check the contact sheet if you change sampling.
- `fit: "crop"` (default) cuts the largest 16:9 window around `focus` (0–1 of source width/height),
  shrunk by `zoom` (≥1). `fit: "blur-pad"` places the full-height subject over a blurred, darkened
  cover crop. `fit: "contain"` uses a solid dark background.
- `source: "thumbnail"` (with optional `variant: "maxres" | "sd" | "hq"`) uses YouTube's still instead
  of a candidate frame. Add `zoom`/`focus` because many vertical videos' `maxresdefault` is a
  16:9 canvas with the 9:16 frame in the middle and blurred mirror sides (zoom ≈ 2.0 crops to the
  centre panel).

### What makes a good still

1. **Shows the movement, mid-rep.** Look for the working limbs and equipment in frame: arms
   extended on a press/fly/raise, bar at the bottom of a pulldown/row, hinge at the bottom of an RDL,
   knee bent at 90° on a lunge, dumbbells at chest height in a curl.
2. **Clean frame first.** Avoid title cards, intros/outros, talking-head frames, black frames and
   frames carrying caption boxes, big check marks, red X marks or timers. Many coaching videos
   overlay cues throughout — pick the frame where the overlay is smallest/least distracting, or
   crop it out.
3. **Subject scale.** At 132×74 px in a row (92×52 for warm-ups) and 840 px wide in the preview, the
   person must read instantly. Portrait clips need zoom: `zoom 1.1–1.3` with `focus` on the torso
   and working limbs is the usual sweet spot (`focus: [0.5, 0.4–0.55]`).
4. **Never decapitate or cut hands/feet accidentally.** A crop that ends at the chin or slices the
   dumbbell looks like a mistake. If you cut the head intentionally (e.g. legs/feet close-up for a
   tibialis raise), make it clearly about that body part and keep hands/feet in frame.
5. **Crop vs blur-pad.**
   - `crop` is the default for everything, including most portrait clips: zoom in on the body region
     that performs the movement.
   - `blur-pad` when the *whole figure or a back view* is the point and a 16:9 crop would destroy it
     (e.g. scapular retraction from behind, full-body standing calf raise). The subject gets smaller;
     if a tighter crop still tells the story, prefer the crop.
   - Landscapes (≈16:9 sources) need no focus/zoom unless a subject sits off-centre.
6. **Thumbnail fallback.** Zoom to the centre panel (≈2.0 for blurred-side composites) and keep the
   person's head and the equipment in frame. Note it in the report so the provenance is honest.

### Lessons from the 26-exercise reference run

- 25 of 26 videos downloaded with the default client; one (`Band external rotation`) was refused
  by every client and used `maxresdefault.jpg` (`source: "thumbnail"`, `zoom: 2.0`,
  `focus: [0.5, 0.425]`) — the composite's blurred side bars sit at the edges but the centre panel
  reads cleanly.
- Caption bubbles persisted across every sampled frame of one coaching clip (leg swings); the best
  compromise was a mid-swing frame where the leg is clearly horizontal and the caption sits in a
  corner rather than over the body.
- Machine clips often show animated check marks/arrows; pick a frame without the check (or the
  cleanest one) and keep the machine + person visible.
- Re-curating after a first render is normal: moving `focus` by 0.05 or zoom from 1.0 → 1.15 fixed
  cut-off heads, off-centre subjects and head-heavy back-view crops. Always judge the 480×270
  outputs, not the contact-sheet tiles.

## Step 3 — render, review, iterate

```bash
python scripts/process_stills.py --config config.json --work work/stills --out screenshots
python scripts/process_stills.py --config config.json --work work/stills --out screenshots --only <id>,<id>
```

- Output: `screenshots/<videoId>.jpg` — 480×270, JPEG **quality 82** (80–85 acceptable; 82 saved
  ≈9 % vs 85 with no visible loss at preview size), progressive, optimized.
- `screenshots/manifest.json`: `{id, name, file, source, frame, t, fit, focus, zoom, srcPath,
  srcDims, width, height, quality, bytes, sha256, note}` for every still.
- `screenshots/contact-sheet.jpg`: all final stills with id, name, frame, fit, KB and source size.
  **Open it.** Anything dark, blurry, duplicated, text-covered or awkward goes back to step 2.
- Size guide: 10–35 KB typical (legacy 60 KB hard warning in `build_app.py`, 45 KB warning in
  `process_stills.py`). Blurry/soft frames usually mean the crop zoomed a low-res source too far —
  zoom out or pick a sharper source.
- Iterate cheaply with `--only`; finish with a full run so the manifest and contact sheet are
  complete.

## Step 4 — embedding and verification

`build_app.py` embeds `screenshots/<id>.jpg` for every exercise as
`data:image/jpeg;base64,…` in the `SHOTS` map. QA then asserts, for every exercise:

- `<img src>` begins with `data:image/jpeg;base64,`, decodes to 480×270, renders at 16:9;
- the thumbnail button contains exactly one `<img>`, has no `::before`/`::after`, no SVG/label child,
  no filter/opacity on the image — i.e. nothing is drawn over the still;
- no `http(s)` images, no iframes, no background images from the network;
- the play button's bounding box does not intersect the still at 1440/1024/768/390/360/320 px;
- the preview dialog shows the same embedded still (no iframe) plus title, meta, tags, provenance
  and the watch link.

If you swap a still later: edit `shot` in `config.json`, re-run `process_stills.py`, rebuild, and
re-run QA (page screenshots in `evidence/` refresh automatically).

## Provenance and cleanup

- Keep `screenshots/manifest.json` and, if the workspace allows, `work/stills/sheets/` contact
  sheets as curation evidence; delete `work/stills/clips/`, `work/stills/thumbs/` and
  `work/stills/candidates/` once the final stills are rendered (clips are already removed by
  default).
- Footer credit must stay: “Screenshots are stills from the linked YouTube videos.” Never present
  stills as stock or AI imagery; they are frames from the creators' videos.
