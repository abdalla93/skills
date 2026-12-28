# Optional 3D product render: ask every run, image-tool default, Blender as the optional true-3D route

> **Superseded in part by [ADR 0004](0004-split-product-render-studio.md).** The 3D route now lives
> in `product-render-studio`; the every-run ask is dropped; Blender install/update requires explicit
> consent.

## Context

`skills/product-lifestyle-photography` turned product reference photos into a Product Lock, a
scene brief, an image-tool prompt (or generated image) and a QA gate. It had no 3D render
deliverable. On 27 Dec 2026 the owner asked for the skill to always ask whether to also create a
3D render of the product, to check whether `anomalyco/bloodshot` could be used for it and whether
it is better than the current tooling, to keep any tool used up to date, and — after the review —
to explore a Blender headless route instead of bloodshot.

Bloodshot review (27 Dec 2026): MIT licence; repository created 25 Dec 2026; stable 0.1.1; README
states it is early (0.1.0) and will change a lot with no backward compatibility before 1.0;
standalone binaries are published for macOS arm64 and Linux x64 only; Windows x64 is an
experimental build from source and its updater is not shipped; it is a code-first renderer
(Blood-language meshes or GLB/OBJ import) with no photo-to-3D reconstruction. Not adopted.

Blender (27 Dec 2026): 5.3.1 stable, 5.2.6 LTS supported until July 2028; GPL-3.0-or-later;
headless CLI (`blender -b --factory-startup --python …`); Cycles path tracing with GPU support; an
official, machine-readable release index at `https://download.blender.org/release/`.

## Decision

- **Ask every run.** The opening question batch of every request includes one line: "Also want a
  3D render of the product? (default: no)". Default no, never blocking, skipped only when the user
  already asked for a 3D render. Prompt-only runs ask too and deliver a 3D-render prompt on yes.
- **What a 3D render is.** A standalone studio CG product render: the product alone, studio-lit,
  on a plain backdrop, three-quarter (or isometric) view. It is a new optional shot type, not a
  lifestyle scene and not a photograph.
- **Route order.** (1) Blender render when the user supplies a model (GLB/glTF, OBJ, FBX, STL,
  .blend) or explicitly opts in to an approximate model for a simple hard-surface product; (2)
  image-tool 3D-style render from `assets/3d-render-brief.md`; (3) hand-off prompt.
- **Blender is driven by bundled headless scripts**, not an MCP server: `scripts/check_blender.py`
  (freshness check and portable install) and `scripts/blender_studio_render.py` (studio shot).
- **Approximate models are opt-in and limited** to rigid, simple hard-surface products (basic
  geometric forms, simple materials, no soft/organic forms, fine patterns, exact logos or glass)
  and are always labelled as approximate. Everything else falls back to the image-tool render.
- **Freshness and updates.** Before every Blender render, `blender --version` is compared with the
  official release index; the current stable or current LTS release is accepted; an older or other
  build is updated before rendering. A missing Blender is installed — package manager first
  (winget/brew/apt/flatpak), official portable archive in a user-local tools folder as fallback —
  with a one-line notice, only on a run that actually uses the Blender route. Install or update
  failure stops the route and falls back to the image-tool render or hand-off prompt. An
  unreachable release index means "couldn't verify"; proceed only on explicit user OK and mark the
  result unverified.
- **Image-generation MCPs** are documented in `references/tools.md` as an optional route for
  clients without an image tool (generic rule plus fal, Replicate and Comfy examples with auth/cost
  caveats); never installed or configured by the skill.
- **Gate and label.** Every 3D render passes the same must-pass product-fidelity checks and is
  labelled "3D render / CGI visualization — not a photograph" in the deliverable text and metadata
  (never painted on the image); marketplace disclosure notes still apply.

## Considered options

- **Bloodshot as the 3D engine** — rejected for now: two-day-old 0.1.x with promised breaking
  changes, macOS/Linux-only binaries, experimental Windows source build, and no way to turn
  reference photos into a product model. Revisit after 1.0 or when Windows builds ship.
- **Image-tool 3D-style render only** — rejected: cheap and universal, but it never produces real
  geometry and adds no fidelity the lifestyle render does not already have.
- **Requiring a Blender MCP server** — rejected: the popular server drives a GUI Blender with an
  add-on, headless servers are days or weeks old, and a shell script works in any agent with shell
  access (the same pattern as `floorplan-to-realistic-renders`).
- **AI image-to-3D services** (Tripo, Meshy, Hunyuan3D) — deferred: paid accounts and
  reconstructive meshes whose logos and fine details drift.
- **Asking at the end or making 3D a menu item** — rejected: the answer changes the opening scope,
  so it belongs in the first question batch.

## Consequences

- Skill version 2.1.x; new `references/blender-render.md`, `assets/3d-render-brief.md`,
  `GLOSSARY.md`, `scripts/check_blender.py`, `scripts/blender_studio_render.py`; updated `SKILL.md`,
  `references/tools.md`, `evals/README.md` smoke tests and the root `README.md` row.
- A user who answers yes on the Blender route with no Blender installed gets an automatic
  install (roughly 370 MB on Windows) after a one-line notice.
- Outdated Blender installs are updated before rendering; offline checks need an explicit user OK.
- Products with no supplied model and no eligible simple shape never get a Blender render; they
  get the labelled image-tool 3D-style render.
- `KNOWN_LTS_SERIES` in `scripts/check_blender.py` needs a one-line edit when Blender announces a
  new LTS line; the bloodshot review is dated 27 Dec 2026 and should be re-checked if revisited.
