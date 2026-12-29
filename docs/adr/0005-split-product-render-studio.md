# Split product rendering into product-lifestyle-photography (OpenCode) and product-render-studio (Local, 3D, viewer)

## Context

By v2.2.1 `skills/product-lifestyle-photography` had absorbed three advanced route families on top
of its core job: a Local ComfyUI raster backend with a remembered choice and fallback table, optional
3D renders (Blender true-3D and image-tool 3D-style), and the groundwork for an interactive offline
three.js viewer. Its `SKILL.md` had grown to ~31 KB and every ordinary request asked two extra
questions (3D render and image backend). The core OpenCode-only workflow had not changed, and the
2.x feature additions had no dependency on it.

## Decision

- **Two independent skills.**
  - `skills/product-lifestyle-photography` (v3.0.0) is the slim OpenCode-only realistic lifestyle
    render: audit → Product Lock → packaging removal → scene → prompt → QA → deliverable/hand-off.
    Uses only OpenCode's built-in image tool; if the call fails, report the error, hand off the
    prompt with the must-pass checklist and mark QA "not run". It reads no settings file, asks no
    backend/3D question and carries no Local, MCP-fallback, Blender, 3D or viewer material.
  - `skills/product-render-studio` (v1.0.0) owns Local ComfyUI (FLUX.2 klein 4B primary, FLUX 3
    Image Klein second opinion, mandatory product-pixel protection, optional 4x-ESRGAN upscale,
    licence reporting), 3D stills (Blender true-3D from a supplied or opt-in approximate model, and
    image-tool 3D-style stills) and the self-contained offline three.js interactive viewer built
    from a GLB. It carries its own compact copy of the core workflow and Product Lock rules, with no
    cross-skill file references and no category playbooks.
- **Boundaries.** Ordinary lifestyle shots, briefs, prompts and colourways route to the slim skill.
  Any explicit Local/ComfyUI/FLUX/pixel-protection request, any 3D render, Blender, supplied model or
  viewer request routes to the new skill. A mixed request is owned entirely by the new skill. Both
  descriptions carry reciprocal "Not for..." clauses; `product-part-edit` remains for single-part
  edits.
- **Core text carried forward.** The slim rewrite keeps the v2.2 core-only improvements: `Uncertain:`
  stays out of the image prompt; counts must be readable from the photo with hardware seen through
  translucent mesh treated as hardware; failed image calls go to hand-off rather than guesses; the
  generic open-weight prompt tip stays in `references/tools.md`. The core QA sheet, the three
  original eval smoke tests and the 20 original trigger entries are retained.
- **Settings.** The new skill owns
  `C:\Users\abdal\.config\opencode\skill-settings\product-render-studio.json` (`PRS_SETTINGS_PATH`
  overrides), schema 1, with `image_backend`, `set_by`, `updated_at` and Local paths. The existing
  `product-lifestyle-photography.json` is migrated (rename, `schema: 1`, `set_by: migrated`, keeping
  `image_backend: local` and the paths) and the old filename is removed. The slim skill reads no
  settings. The new skill's default when nothing is saved is Local; if Local is not ready it uses
  OpenCode and saves whichever ran.
- **No unsolicited 3D ask.** The new skill asks about 3D only when the user requests 3D or when
  "3D render" needs still-vs-viewer disambiguation. No model defaults to a 3D-style still; an
  approximate Blender model/GLB requires an eligible product and explicit opt-in.
- **No unasked installs or downloads.** ComfyUI, weights, Blender, browsers, npm packages and AI 3D
  services are installed/downloaded only with explicit consent. Starting an already-installed
  ComfyUI server is allowed. Blender missing/outdated/unaccepted → ask before installing/updating;
  declining falls back to a 3D-style still or hand-off. An unreachable release index proceeds only on
  explicit OK, marked unverified. The viewer runtime (three.js r170, MIT) is pinned in
  `assets/viewer/`; build and test use Node stdlib only and no network.
- **Viewer.** Self-contained single-file HTML with inlined runtime and base64 GLB; headless
  Chrome/Edge test is a must-pass gate covering offline loading, zero external requests/console
  errors, HUD honesty labels, model parse, rotate/zoom/pan/reset/wireframe/snapshot/keyboard, and
  mobile layout. An untested viewer is not delivered as complete.
- **QA and labels.** Exact wording lives in `skills/product-render-studio/references/qa-gates.md`:
  "3D render / CGI visualization — not a photograph."; approximate-model and supplied-model lines;
  viewer HUD adds "Interactive 3D visualization — not a photograph."; FLUX Kommunity duties; Local
  report includes "Product-pixel protection: applied" with steps. Labels go in text/metadata/HUD,
  never painted onto the image.
- **Lean guardrails.** Slim `SKILL.md` ≤16 KB; new `SKILL.md` ≤18 KB. Validation outputs, calibration
  scorecards, product-specific builders and demos stay in `H:\SkillsOutput` as evidence. The product-
  specific 41 KB chair builder is not packaged; the skill ships only a small lathe-profile template.
  No `node_modules`.

## Supersedes

- **ADR 0003** (3D route asked every run; Blender auto-install/update with notice): the 3D route moves
  to `product-render-studio`; the every-run ask is dropped; Blender install/update now requires
  explicit consent.
- **ADR 0004** (two backends in `product-lifestyle-photography`; settings in
  `product-lifestyle-photography.json`; slim default OpenCode): the Local backend and settings move
  to `product-render-studio` under a new filename; the new skill's default is Local; the slim skill
  is OpenCode only.

## Consequences

- Installed copies are mirrored per skill with `robocopy /MIR`; the slim installed folder loses the
  advanced files, and `product-render-studio` is installed alongside it.
- Trigger evals run with both skills installed: 10 core + 4 cross-route negatives for slim; 10
  positives (2 mixed) + 10 negatives for the new skill. Target ≥9/10 positives and negatives each,
  4/4 cross-route for slim, 2/2 mixed for the new skill.
- Historical calibration/evidence stays under
  `H:\SkillsOutput\product-lifestyle-photography\`; new validation evidence is written to
  `H:\SkillsOutput\product-render-studio\validation\`.
- `KNOWN_LTS_SERIES` in `check_blender.py` still needs a one-line edit when Blender announces a new
  LTS line; the three.js runtime must be rebuilt if `assets/viewer/viewer.js` changes.
