# Two image backends (OpenCode default + local ComfyUI) with a remembered choice

> **Superseded in part by [ADR 0004](0004-split-product-render-studio.md).** The Local backend and
> its settings now live in `product-render-studio` under `product-render-studio.json`; the slim
> `product-lifestyle-photography` skill is OpenCode only.

## Context

`skills/product-lifestyle-photography` generated images through the client's built-in image tool,
billed to the OpenCode API balance. On 27 Dec 2026 four test runs (two v2.1.0, two v2.1.1 threads on
real product photos) followed the workflow correctly but every image call failed with "This model is
from OpenCode API, which is billed from your balance, not your Go subscription. Your balance is
empty…"; `opencode-go` has no image models. The owner asked for a zero-extra-cost local route on
this PC (Windows 11, Ryzen 7 5800X, 31.9 GB RAM, RTX 3060 Ti 8 GB, H: 88 GB free, C: light) that
can be selected per user, remembered between runs, and fallen back to when OpenCode fails.

Research (27 Dec 2026):
`H:\SkillsOutput\research\local-image-generation-8gb-product-photography.md`,
`…-model-decision.md`, `…-implementation-plan.md`. Key findings: ComfyUI Portable v0.50.0 has a
localhost HTTP API and core nodes for the FLUX.2 klein 4B and FLUX 3 Image Klein edit graphs, plus
`Ideogram46Snapback` for pixel restore; the official templates ship no mask or composite node;
FLUX.2 klein 4B FP8 is Apache-2.0 and ungated, FLUX 3 Klein is gated under the FLUX Kommunity
licence; 4x-ESRGAN is Apache-2.0; one real 3060 Ti 8 GB measurement exists for FLUX 3 without its
upsampler (10.5 s/img) but none for klein 4B edit at 8 GB on Windows.

## Decision

- **Two image backends.** `opencode` = the built-in image generation tool, billed to OpenCode API
  balance, **default**. `local` = ComfyUI Portable v0.50.0 on `H:` driven headlessly at
  `http://127.0.0.1:8188` through `scripts/local_image.py`; zero extra cost per image. Both serve
  lifestyle shots, extra shots and the 3D-style render. The Blender true-3D route is unchanged.
- **Choice stored once per user, outside the skill folder:**
  `C:\Users\abdal\.config\opencode\skill-settings\product-lifestyle-photography.json`
  (`PLS_SETTINGS_PATH` overrides). Shared by OpenCode and T3 Code on the PC; survives skill
  updates. Schema: `image_backend`, `set_by` (`asked | switched | fallback | unanswered`),
  `updated_at`, `local` paths (`comfy_root`, `base_url`, `start_script`, `models_dir`,
  `workflows_dir`, `output_dir`). Missing file = no saved choice.
- **First run asks once, in the opening question batch** next to the 3D-render ask: "Image generation
  for this and future runs: OpenCode (default) or Local ComfyUI? (default: OpenCode)".
  Answered → save with `set_by: asked`. Unanswered → use OpenCode and silently save `opencode`
  with `set_by: unanswered`; never ask again unless the file is deleted.
- **Saved choice → no question**, used silently and reported in the deliverable (Settings and QA
  result: backend, and for Local the model, seed(s), steps, size, upscale).
- **Switching in plain language.** "use local from now on" / "switch image backend to opencode" /
  "always use …" → use it and save (`set_by: switched`). "use local for this shot only" / "this
  time only" → one-run override, not saved. "which image backend?" → report the saved choice.
- **Fallback.**
  - Chosen OpenCode fails (empty balance, quota, no tool in session) **and** Local is ready →
    switch to Local for this run, say why, and **remember `local`** (`set_by: fallback`).
  - Chosen OpenCode fails and Local is not ready → report the error, prompt hand-off with the
    must-pass checklist, QA "not run".
  - Chosen Local not installed/ready or ComfyUI/script fails → explain, use OpenCode if it works,
    else prompt hand-off; never install or download unasked; starting the already-installed server
    is part of using Local.
  - A failed 3D-style render follows the same rows; never deliver an unlabelled substitute.
- **Local models.** Primary **FLUX.2 klein 4B FP8** (`black-forest-labs/FLUX.2-klein-4b-fp8`,
  Apache-2.0: commercial use and future fine-tuning/LoRA allowed). Second opinion / fallback
  **FLUX 3 Image Klein distilled INT8** (`black-forest-labs/flux-3-image-klein-comfy`, FLUX
  Kommunity licence, owner revenue under US$5M): never train on its outputs, no LoRA on its
  weights, per-output review log and AI disclosure when used commercially. Prompt upsampler off
  (the agent writes the full caption); 4x-ESRGAN upscaler optional (Apache-2.0).
- **Local stack on `H:` only** (`H:\AI\…`): ComfyUI Portable v0.50.0, models under
  `H:\AI\comfy-data\models`, outputs `H:\AI\outputs`, launcher `H:\AI\start-comfy-headless.bat`
  bound to `127.0.0.1:8188` with `--disable-partner-nodes --reserve-vram 1`, caches on `H:`.
- **Product-pixel protection is mandatory on Local candidates**: product mask → composite real
  reference pixels → `Ideogram46Snapback` residual pass → deterministic logo/label overlay →
  100% crop + OCR QA. A Local candidate without it fails the Product fidelity box.
- **Scripts are stdlib-only**: `scripts/image_backend.py` (`get | status | set | reset`) and
  `scripts/local_image.py` (`status | run | upscale | protect | export-template | free`).
- **Docs and evals**: `references/local-comfyui.md`, `assets/comfy/*.json` templates,
  `GLOSSARY.md` terms, `references/tools.md`, `evals/image-backend-tests.md` + `evals/README.md`
  smoke tests, this ADR and the root `README.md` row; skill version 2.2.0.

## Considered options

- **Hosted pay-per-use image MCP (fal / Replicate)** — rejected for this need: metered cost, not
  zero extra cost; kept documented as last-resort hand-off route only. The `fal` entry added to
  `opencode.json` during research stays unauthenticated and unused.
- **Asking every run without memory** — rejected: repeated friction; the owner asked for a
  remembered choice.
- **Settings file inside the skill folder or per project** — rejected: wiped on skill update and
  different per thread; the choice is a per-user preference.
- **Pre-creating the settings file with `local`** — rejected: the first run must ask; the owner's
  first real answer decides.
- **Auto-installing ComfyUI / downloading models when Local is chosen but missing** — rejected:
  ~32 GiB install is a user decision; Local reports a clear error and falls back instead.
- **ComfyUI Desktop, Cloud or a venv install on `C:`** — rejected: Desktop adds sign-in, Cloud is
  paid, and the portable build keeps the footprint on `H:`.
- **FLUX 3 Klein as primary** — rejected for now: the owner's primary is klein 4B for its
  Apache-2.0 licence and planned commercial fine-tuning/LoRA; FLUX 3 is the second opinion and a
  fallback if klein 4B fails the 8 GB edit gate.
- **Qwen-Image-Edit-2511 BF16 fallback** — rejected: 53.7 GiB, offload-only, does not fit on `H:`
  with the base stack.
- **Prompt upsampler on by default** — rejected: +6.26 GiB and ~18 GiB RSS on a 31.9 GB machine;
  the agent writes full captions instead.

## Consequences

- Skill version 2.2.0. A user without a saved choice sees one extra opening line once; the saved
  backend is reported in every deliverable.
- Local quality is below paid-frontier tools (4B model on 8 GB); masks, composite, Snapback, label
  overlay and the QA gate are not optional. Calibration results and the Gate 2 outcome are recorded
  in `references/local-comfyui.md` and
  `H:\SkillsOutput\product-lifestyle-photography\local-calibration\scorecard.md`.
- **Measured on this PC, 28 Dec 2026 (RTX 3060 Ti 8 GB, HDD):** Gate 1 passed; Gate 2 passed —
  klein4b stays primary (first candidate 80–120 s including model load from the HDD, warm
  candidates 12.0 s, no OOM, ~5.9 GB VRAM); Gate 3 = GO with limits — new-scene batch 2/6 passes
  (blue chair 2/3, bar stools 0/3 because all three invented tufting on the stool's smooth rear
  panel), stools 1/2 after adding the rear-panel line to the Product Lock, in-place restyle
  prompt 4/4 clean; BiRefNet mask 1.5–6 s, Snapback/protect 1.5 s, 4x-ESRGAN upscale 10.8 s.
  Same-coordinate Snapback restored almost no pixels because the model rescales the product ~12%
  even in "keep position" edits — alignment by product bbox is required before compositing, and
  packaging-covered areas must not come from the reference.
- **FLUX 3 Image Klein validated 28 Dec 2026**: the two gated files (~10.26 GiB) were downloaded
  after the owner's Hugging Face login (`abdallah9300`) and FLUX Kommunity gate acceptance, and
  `local_image.py --model flux3` ran first try (cold 73–124 s, warm 22.6–24.1 s, ~6.1 GB VRAM, no
  OOM). On the same seeds/captions as klein4b its 3-candidate batches scored 4/6 pass (stools 2/3,
  chair 2/3) vs klein4b 2/6 raw — directional only (n=6, same seeds). It is ready as the
  second-opinion / fallback model.
- Deleting the settings file makes the next run ask again. Fallback can switch the saved choice to
  `local` automatically when OpenCode fails and Local is ready.
- The Local stack depends on `H:\AI\` paths and on ComfyUI v0.50.0 node names; changing the
  ComfyUI version or model files requires re-validating `assets/comfy/*.json` and
  `scripts/local_image.py` against `/api/object_info`.
- `image_backend.py` is the only writer of the settings file; both scripts honour
  `PLS_SETTINGS_PATH` for tests.
