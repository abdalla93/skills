# Local backend — ComfyUI on this PC

The zero-extra-cost Local backend for `product-render-studio`. Read this before the first Local run.
Opening questions, saved state and fallback rules live in `SKILL.md`; this file covers the stack
itself.

The Local backend runs **ComfyUI Portable v0.50.0** headlessly on this PC and talks to its HTTP API
on `http://127.0.0.1:8188` through `scripts/local_image.py`. The app, models, caches and outputs sit
on `H:\AI\`; only the small backend-choice JSON lives on `C:`.

## Stack at a glance

| Item | Where |
|---|---|
| ComfyUI Portable v0.50.0 (embedded Python 3.13, torch 2.14.1+cu130) | `H:\AI\ComfyUI_windows_portable\` |
| Headless launcher (localhost only, `--disable-partner-nodes --reserve-vram 1`) | `H:\AI\start-comfy-headless.bat` |
| Models (ComfyUI `--base-directory`) | `H:\AI\comfy-data\models\` |
| Outputs | `H:\AI\outputs\` |
| Logs | `H:\AI\logs\comfy.log` |
| Hugging Face token / caches | `H:\AI\cache\hf\` |
| API-format workflow exports | `H:\AI\workflows\` and `assets/comfy/` |
| Saved backend choice | `C:\Users\abdal\.config\opencode\skill-settings\product-render-studio.json` |

Server rules: bind `127.0.0.1` only (never bare `--listen` or port-forward), keep
`--disable-partner-nodes` on, no untrusted custom nodes. The server is started on demand by
`scripts/local_image.py` (detached; it writes to `H:\AI\logs\comfy.log`) and stays up between runs.

## Models and licences

| Role | Files under `H:\AI\comfy-data\models\` | Licence / duties |
|---|---|---|
| **Primary — FLUX.2 klein 4B FP8** | `diffusion_models/flux-2-klein-4b-fp8.safetensors`, `text_encoders/qwen_3_4b.safetensors`, `vae/flux2-vae.safetensors` | Apache-2.0 (free commercial use, fine-tuning/LoRA allowed) |
| **Second opinion — FLUX 3 Image Klein distilled INT8** | `diffusion_models/flux3-image-klein-int8-convrot.safetensors`, `text_encoders/qwen3vl_4b_int8_convrot.safetensors` (shares the VAE) | FLUX Kommunity Licence (gated on Hugging Face): only while yearly revenue is under US$5M; review every output before use; disclose AI use where required; **never train on its outputs; no LoRA on its weights** |
| Product mask | `background_removal/birefnet.safetensors` | MIT (Comfy-Org/BiRefNet) |
| Optional upscaler | `upscale_models/4x-ESRGAN.pth` | Apache-2.0 |

Prompt upsampler is **off**: it costs +6.26 GiB disk and ~18 GiB RAM on a 31.9 GB machine, and the
agent writes the full caption anyway. Do not use NVFP4 files on this Ampere card.

## Commands

```powershell
# saved choice / stack readiness (JSON)
python scripts/image_backend.py get
python scripts/image_backend.py status
python scripts/local_image.py status [--start]

# generate candidates (starts the server if it is down)
python scripts/local_image.py run --refs ref1.jpg ref2.jpg --prompt-file caption.txt `
  --out-dir out\run1 --model klein4b --candidates 3 --size 1024 --aspect 4:5 --upscale 2048

# product mask (white = foreground) and pixel protection
python scripts/local_image.py mask --image ref1.jpg --out out\run1\ref1-mask.png
python scripts/local_image.py protect --generated out\run1\candidate-01.png --reference ref1.jpg `
  --mask out\run1\ref1-mask.png --out out\run1\candidate-01-protected.png --grow 2 --feather 6 [--snapback]

# single-image upscale / free VRAM / export the API graph for inspection
python scripts/local_image.py upscale --image in.png --out up.png --size 2048
python scripts/local_image.py free
python scripts/local_image.py export-template --model klein4b --refs 2 --out out\klein4b-edit.api.json
```

`run` writes `candidate-01.png` … (or `candidate-01-up2048.png` …) and `run.json` (model,
precision, caption, refs, width/height, steps/cfg/sampler/scheduler, seeds, per-candidate seconds,
server version/device) into `--out-dir`, and prints the same JSON. Keep `run.json` with the
deliverable so backend, model and seed can be reported and reproduced. `--seed N` fixes the first
seed (candidate i uses N+i−1); otherwise a random base seed is drawn and recorded.

Sizes (`--size 1024` ≈ 1 MP, `--size 1536` ≈ 2.3 MP; all multiples of 32; expert override
`--width/--height` in multiples of 16):

| Aspect | 1024 | 1536 |
|---|---|---|
| 1:1 | 1024×1024 | 1536×1536 |
| 4:5 / 5:4 | 896×1120 / 1120×896 | 1408×1760 / 1760×1408 |
| 3:4 / 4:3 | 864×1152 / 1152×864 | 1248×1664 / 1664×1248 |
| 3:2 / 2:3 | 1248×832 / 832×1248 | 1824×1216 / 1216×1824 |
| 16:9 / 9:16 | 1536×864 / 864×1536 | 2048×1152 / 1152×2048 |

Sampling defaults: **klein4b** 4 steps, cfg 1.0, euler + `Flux2Scheduler`, reference images scaled
to 1 MP each (up to 4 refs); **flux3** 16 steps, cfg 1.0, euler + simple, references via
`ReferenceMultiLatent` (megapixels 1.0, up to 4 refs). `--steps/--cfg` override for experiments.

## Writing the caption

Pass one plain-text caption per shot through `--prompt-file`. Write a full, self-contained scene
caption — there is no prompt upsampler:

1. reference roles first: "Image 1 is the product reference … Image 2 …"
2. the Product Lock without the `Uncertain:` line
3. scene, light, camera, quality, and a short avoid list limited to the failures at risk
4. end with the grounding line: "Where this description and the reference images disagree, follow
   the reference images."

## Product-pixel protection (mandatory)

The 4B local models re-synthesise the product and drift on counts, legs/hardware, logos and text.
Every Local candidate goes through protection **before** scoring; an unprotected candidate fails
the Product fidelity box.

1. **Mask the product.** `local_image.py mask --image <reference>` runs BiRefNet (core
   `RemoveBackground`) and writes a white-on-black mask. Check it covers the whole product and
   nothing else; crop/re-mask manually when the raw photo is cluttered (the mask is only as good as
   the reference).
2. **Restore real pixels only when the geometry really matches.** `protect --mask` composites the
   reference over the candidate through the product mask (`ImageCompositeMasked`; `--grow` dilates,
   `--feather` softens); adding `--snapback` runs `Ideogram46Snapback` (threshold 15, blur 8,
   feather 60, shade match; `--snap-mask` marks pixels that always keep the edit). Two hard rules
   learned in calibration:
   - **Same canvas size.** Snapback only works when the candidate and reference are the same pixel
     size (resize the reference to the candidate's canvas first); otherwise it passes the image
     through unchanged.
   - **Compare the product bbox first.** Even an in-place "keep the product where it is" prompt
     rescaled the product by ~12% and shifted it on this model, so same-coordinate Snapback restored
     almost nothing. Measure the product mask bbox on both images (or check 100% crops): if scale or
     position moved, align the reference to the candidate's product bbox before compositing, or
     treat the candidate as unprotected.
   - **A composite pastes whatever is in the reference.** Never composite a product area that is
     still covered by packaging (plastic wrap, tags) — mask those areas out or use Snapback only,
     or the wrap comes back.
3. **When the candidate moved or re-posed the product**, mask compositing at the same coordinates
   is wrong. Either regenerate with a prompt that keeps the reference layout, or cut the product
   with its mask and composite it onto the candidate aligned by the product's bounding box and
   angle, then re-check edges, perspective, contact shadow and lighting. If it reads as pasted,
   the candidate fails — do not ship it.
4. **Logos, labels, printed text.** Never rely on generated lettering: overlay the real label/logo
   from the reference (or choose an angle where it is not readable) and re-check at 100% crop.
5. **Verify.** Run `scripts/qa_sheet.py` against the references, inspect 100% crops of every
   product/label area (OCR the text when present), then score the must-pass boxes from
   `references/qa-gates.md`. Record which protection steps ran in `run.json`/the deliverable.

**3D-style render (new studio view).** The product is re-posed and re-scaled, so no protection step
can restore real product pixels: `--mask` would paste the old background, any wrapped areas and the
wrong perspective onto the render, and same-coordinate Snapback (reference fitted to the candidate's
canvas) only applies its shade-match tone shift. Run Snapback-only on a same-size fitted reference
canvas as the mandatory pass, record that it restored nothing, and judge on the QA gate; keep the
Snapback output as the protected file (the shade match usually neutralises a warm backdrop tint). A
missing signature part cannot be composited back — use the second-opinion model instead.

`protect` and `mask` write JSON (`{ok, file, seconds, …}`) and use the same error codes as `run`.

## Upscale (optional)

`--upscale 2048|4096` (or the `upscale` command) runs `UpscaleModelLoader` (`4x-ESRGAN.pth`) +
`ImageUpscaleWithModel`, then Lanczos `ImageScale` down to the target longest side. `run` upscales
after all candidates are generated (an interleaved upscale evicts the diffusion model and forces
a slow reload on the HDD). Upscale is for
print/large crops: re-check labels, logos and colour at 100% after it — if the upscaler rings or
re-invents letters, composite labels after the upscale or drop the upscale.

## Two models

- **klein4b** is the primary: faster (12 s warm vs ~23 s), Apache-2.0, the model to fine-tune later.
- **flux3** is the second opinion: when all primary candidates fail QA on the same product detail,
  run 1–3 flux3 candidates (same caption/refs) before giving up or repairing. Measured 28 Dec 2026
  on the same seeds/captions: 4/6 pass (stools 2/3, chair 2/3) vs klein4b 2/6 raw; warm ~23 s per
  candidate, 73–124 s cold. Report which model made the chosen image and that the output carries
  FLUX Kommunity duties. It is also the fallback primary if klein 4b fails the runtime gate.

## Failure handling

| Error code (`local_image.py`) | Meaning | What to do |
|---|---|---|
| `local_not_installed` | `H:\AI\ComfyUI_windows_portable` or the launcher is missing | follow the Local failure row in `SKILL.md`; never install unasked |
| `model_not_downloaded` | requested model files are missing | use the other model or OpenCode; never auto-download |
| `birefnet_missing` / `upscaler_missing` | optional helper model missing | protection cannot run → candidate fails Product fidelity; upscale unavailable, skip with a note |
| `server_down` | server is down and `--no-start` was given | rerun without `--no-start` |
| `server_start_failed` | launcher failed to answer within the wait | read the tail of `H:\AI\logs\comfy.log`, report; Local failure row |
| `prompt_rejected` | ComfyUI refused the graph (node errors in JSON) | read `details`; usually a missing model or changed node schema after an update |
| `generation_failed` | execution error (OOM, bad file, …) in `details` | lower `--size` to 1024, use `--model flux3`, or report; check `comfy.log` |
| `timeout` | no history entry in time (default 900 s per candidate) | check `comfy.log`; try one candidate; the prompt was interrupted |
| `no_output` / `fetch_failed` | finished but no image came back | report; rerun once |

OOM tips: keep `--reserve-vram 1`, close Chrome/Discord/games, use size 1024, one candidate at a
time (the script runs candidates sequentially). First candidate after server start is slower
(cold load).

## Calibration and gates on this PC

Measured 28 Dec 2026 on RTX 3060 Ti 8 GB / Ryzen 7 5800X / 31.9 GB RAM, models on an HDD. Historical
scorecards, crops and outputs (evidence, not part of the skill):
`H:\SkillsOutput\product-lifestyle-photography\local-calibration\` (`scorecard.md`); new validation
evidence lives under `H:\SkillsOutput\product-render-studio\validation\`.

- **Gate 1 (stack): PASS.** ComfyUI v0.50.0 answers `/api/system_stats` on 127.0.0.1:8188; smoke
  graph returns a PNG; klein4b, flux3, BiRefNet and 4x-ESRGAN files are listed in
  `/api/object_info` (FLUX 3 Klein added 28 Dec 2026 after the owner's HF login and FLUX Kommunity
  gate acceptance).
- **Gate 2 (first real edit on 8 GB): PASS — klein4b stays primary.** First candidate cold
  120.6 s (bar stools) / 79.7 s (blue chair) including model load from the HDD; warm candidates
  **12.0 s** each; no OOM; ~5.9 GB VRAM after a run. The 7.7 GB text encoder is reloaded for the
  first prompt of each run (~70–80 s); 3 candidates ≈ 100–110 s.
- **Gate 3 (calibration): GO, with limits.** klein4b, 4 steps, 896×1120 4:5:
  - New-scene caption, 3 candidates each: **2/6 pass** — blue chair 2/3 (the failing seed lost the
    small backrest peg), bar stools 0/3 (all three added tufting to the stool's smooth rear panel).
  - After adding the unseen rear panel ("plain smooth velvet, no tufting") to the Product Lock:
    stools **1/2 pass** (seed 3002 clean; seed 3001 kept faint tufting + a stray footrest bar).
  - In-place restyle prompt (9:16, 2 candidates each): 4/4 visually clean, wrap removed, calm
    kitchen / home office backgrounds (product bbox rescales ~12%, see protection notes).
  - BiRefNet mask 1.5–6 s; `protect`/Snapback 1.5 s; 4x-ESRGAN upscale to 2048 px 10.8 s, clean
    at 100% crop.
  - Expect modest, correlated pass rates; fix systematic product errors in the Lock, budget 3
    candidates, and use the in-place restyle prompt when the reference layout is presentable.
- **FLUX 3 Klein (second opinion): validated 28 Dec 2026.** Cold 73–124 s (incl. model load), warm
  22.6–24.1 s; 896×1120, 16 steps, cfg 1; no OOM (~6.1 GB VRAM used after the gate run). 3-candidate
  batches on the same seeds/captions as klein4b: **4/6 pass** (stools 2/3 with the rear-panel caption,
  chair 2/3) vs klein4b 2/6 raw. Failures: one stool seed tufted the smooth rear panel, one chair
  seed dropped the backrest peg. Small batch — directional, not a benchmark.
- **3D-style render (3D-style route), 28 Dec 2026.** Blue chair, 1024×1024 1:1, seeds 4001–4003,
  caption `blue-chair-3d.txt` (filled `assets/3d-render-brief.md`): klein4b **0/3** — all three lost
  the small black peg on the backrest's top-right corner (signature detail), seed 4001 also drew a
  6-arm base / 6 casters; flux3 **3/3** pass (peg, 5 arms + 5 casters, T band + lumbar band, armrest
  knob, lever, unwrapped seat). Warm 12 s (klein4b) vs 24–29 s (flux3). The flux3 backdrop reads warm
  cream instead of light-neutral grey (Snapback shade-match neutralises it; add "no warm, cream or
  beige tint" to the caption if neutral grey is required). Full tables:
  `H:\SkillsOutput\product-lifestyle-photography\local-calibration\3d-render-test.md`.

## Maintenance

- ComfyUI v0.50.0 is pinned. After any update, re-validate the workflow graphs in
  `scripts/local_image.py` against `/api/object_info` (`export-template` + a one-image smoke run).
- The HF token lives under `H:\AI\cache\hf`; re-login only if a gated download asks for it.
- `H:\AI\downloads` holds the 1.8 GB ComfyUI archive and can be deleted after a verified install.
- Never expose port 8188 beyond localhost; stop the server by ending its `python.exe` process.
