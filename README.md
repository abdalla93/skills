# Skills

A collection of reusable skills for AI coding agents. Each skill lives in its own folder under [`skills/`](skills/) and includes a `SKILL.md` plus any supporting files it needs (`references/`, `scripts/`, `assets/`, …).

## Available skills

| Skill | Description |
| --- | --- |
| [`manager-update`](skills/manager-update/SKILL.md) | Turns a work session into a short, ready-to-paste status update for your manager. It leads with outcomes that matter, uses only verified facts, and keeps technical and process details out. |
| [`tech-lead-update`](skills/tech-lead-update/SKILL.md) | Turns a work session into a short, ready-to-paste status update for your tech lead. It keeps the technical detail they need (what changed, what it was verified against, what it affects) and leaves out process narration and hype. |
| [`poe2-build-planner`](skills/poe2-build-planner/SKILL.md) | Turns Path of Exile 2 build links (Mobalytics guides, Maxroll guides/planners, poe.ninja characters, PoB2 codes) into a step-by-step leveling-to-endgame plan with importable game `.build` files and SolvedExile/PoB2 codes. |
| [`floorplan-to-realistic-renders`](skills/floorplan-to-realistic-renders/SKILL.md) | Turns a 2D house or single-room floor plan (clean drawing, sketch, or phone photo) into dimension-faithful, realistic furnished 2D top-down and 3D visuals, with explicit assumptions, QA overlays, semantic checks and honest limits. |
| [`product-lifestyle-photography`](skills/product-lifestyle-photography/SKILL.md) | Turns reference photos of a real product (furniture, home goods, portable goods) into a Product Lock, scene direction and a copy-paste prompt for a photorealistic commercial lifestyle shot that keeps the exact product unchanged, with packaging removal, QA scoring and marketplace notes. Every run also asks whether to add an optional standalone 3D product render — a true 3D Blender render when a model is supplied or a simple hard-surface product is approved for an approximate model (freshness check, auto-install/update rules, headless studio script), otherwise a 3D-style AI render. Two image backends with a remembered per-user choice: OpenCode built-in (default) or a zero-extra-cost local ComfyUI stack (FLUX.2 klein 4B FP8 primary, FLUX 3 Image Klein second opinion, mandatory product-pixel protection, optional 4x-ESRGAN upscale), with fallback and hand-off rules. |
| [`replace-person-in-photo`](skills/replace-person-in-photo/SKILL.md) | Replaces one chosen person in a base photo with the person from a second reference photo, keeping the base pose, body, outfit, scene, framing, lettering, and style (including black-and-white and text-heavy images), with a consent gate, role-bound prompt, QA checks, and repair loop. |
| [`research`](skills/research/SKILL.md) | Researches any question from primary sources and returns it in the shape you ask for — a short answer, long answer, saved Markdown note, action or research plan file, decision memo, skill research note with a draft `SKILL.md`, or a short-plus-long combination. Depth scales from quick answers to `deep`, `deeper` and exhaustive `max` multi-wave research with subagents, community and video sources (Reddit, YouTube, Bilibili, forums), a final audit gate, and honest gaps. It records per-source outcomes (clean zero vs failed or unconfigured), grounds proper-noun and person topics on the resolved entity and identity anchors, and gives an honest empty result when nothing clears the evidence bar. Every request starts with one compact question asking you to pick the depth tier and output shape/delivery (with a recommended default) before any search begins; when a load-bearing public page is blocked, JS-rendered or returns empty/partial content, it tries the documented Lightpanda browser fallback (public pages only — never logins or paywalls) and records the render outcome or access limit. `deep` and up start by grilling you on the brief in frontier rounds (design tree, recommended answers, explicit confirmation gate) before spending the tier's budget; if search later opens two viable, materially different roads that would lead to different results, it stops and asks whether to follow both (two separate results) or which one, instead of silently choosing. The `skill` result form scans prior art, records licenses, and drafts a `SKILL.md` (with vetted MCP-server suggestions only when a real tool gap blocks the research or the drafted skill). `max` runs always ask how many wave-1 research subagents to use and record the answer in the run manifest; workers share access notes and return 5–8 row verification packs, `scripts/build_ledgers.py` compiles `[[source-key]]` citations into numbered sources and workspace ledgers, and Method/Gaps must name skipped or blocked venues (e.g. Bilibili, X/Twitter, Facebook) instead of claiming all lanes covered. The skill re-reads its `metadata.version` from disk at start and before final validation, records `skill_version` in `run.json`, saves deliverables under `H:\SkillsOutput\research\` with cited local evidence copied to a durable `<slug>-evidence` folder (never `.research/` scratch), and tells auditors to tag blockers vs nits so at most one batched re-audit runs; the validator accepts `file://` and absolute `.db` sources, cross-checks a note's Method/Sources against `run.json`, flags drafting artifacts and warns on omitted source tags or scratch citations. When Docker Desktop is installed but stopped, the Lightpanda fallback auto-starts it with a bounded ~120 s wait and records the outcome; it still never installs Docker or pulls images unasked. |
| [`research-report`](skills/research-report/SKILL.md) | Researches a topic from primary sources and delivers a shareable, self-contained HTML report — a plain-language explainer with inline SVG/CSS charts and diagrams, optional AI illustrations, citations, dark mode, print/PDF support, and a copy-paste HTML fragment. |
| [`md-to-html-fragment`](skills/md-to-html-fragment/SKILL.md) | Converts one Markdown file into a self-contained standalone HTML page and an embeddable, hash-scoped HTML fragment with theme presets, offline static SVG charts/diagrams, RTL support, and optional English↔Arabic translation checked by a deterministic parity gate and fresh-subagent audit. |
| [`youtube-workout-tracker-builder`](skills/youtube-workout-tracker-builder/SKILL.md) | Turns YouTube workout playlists into a polished, single-file interactive workout tracker plus an installable, fully offline PWA (save it to a phone home screen as an app) with representative still-frame screenshots, muscle heat maps, multi-set weight/rep logging, last-time stats, session history and JSON backup - for any set of training sessions (Upper/Lower, Push/Pull/Legs, Full body A/B, a single session). |

## Installation

Clone the repository:

```sh
git clone https://github.com/abdalla93/skills.git
cd skills
```

Copy the skill folder you want into your agent's skills directory. For example, to install `manager-update` for OpenCode:

**PowerShell (Windows):**

```powershell
New-Item -ItemType Directory -Force "$HOME\.config\opencode\skills" | Out-Null
Copy-Item -Recurse -Force ".\skills\manager-update" "$HOME\.config\opencode\skills\"
```

**Bash (macOS / Linux):**

```bash
mkdir -p ~/.config/opencode/skills
cp -R ./skills/manager-update ~/.config/opencode/skills/
```

If you use a different agent, copy the same folder into that agent's skills directory. Restart or reload the agent if the skill does not appear right away.

To update an installed skill later:

```sh
git pull
```

Then copy the skill folder again.

## Usage

Invoke the skill directly, or ask for what it does in your own words. For example, after finishing a task in a coding session:

- `@manager-update` — "Write a manager update for what we did this session."
- `@tech-lead-update` — "Write a tech lead update for what we did this session."
- `@research` — “Research whether we should self-host Postgres, include what Reddit and YouTube users say, and save the note plus a migration plan.” Or ask for a short answer, a long answer, both, or a prior-art note with a draft `SKILL.md` for a new or improved agent skill.
- `@research-report` — "Research the state of solid-state batteries and give me a report I can share with my team."

The update skills produce a single paragraph you can paste into a message to your manager or tech lead. `research-report` produces a self-contained `.html` report you can open offline, attach, or print to PDF, plus a `.fragment.html` you can paste into another HTML page.

## Adding a skill

1. Create `skills/<skill-name>/SKILL.md`.
2. Start `SKILL.md` with YAML frontmatter containing `name` and `description`.
3. Put any long examples or supporting material in a `references/` folder next to `SKILL.md`.
4. Add the skill to the table in this README.

Keep each skill focused on one job and self-contained inside its folder.
