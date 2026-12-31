# QA checklists, blind-caption protocol & report templates

Use these templates verbatim or adapt headings only. Record evidence, not assertions.

## 1. Blind semantic caption protocol (required before packaging)

Purpose: catch room/object implausibility that numeric geometry checks cannot see (the "terrace daybed called a lounge chair" failure).

1. **Extract unlabelled images** after finals exist:
   - for every source-empty/outdoor/high-risk space: a crop from the final raw top-down render (no sheet text/labels), a crop from the dollhouse render (no label plates), and a visible eye-level still/crop if one exists;
   - optionally the whole set of main-room eye stills.
   - File names given to the captioner must be neutral (`img_01.png`, `img_02.png`), with no room names, no "terrace", no furniture hints.
2. **Captioners:** use 1–2 fresh-context reviewers/humans who have not seen the plan, prompt, `furniture_plan.json`, approval manifest, file names or this checklist. For source-empty/outdoor/high-risk spaces prefer two independent passes.
3. **Prompt (exact):** "For each image, list every object or piece of furniture visible, then say what kind of space it is." Optional second question after the first answer: "Is there any seating or sleeping furniture? Describe its shape and parts."
4. **Record verbatim** answers per image in `qa_semantic.md`. Do not paraphrase failures away.
5. **Pass criteria (terrace/outdoor):**
   - FAIL if any caption describes a bed, daybed, bedroom, mattress, headboard, pillow(s), throw/blanket, duvet/bedding, lounger/sunbed, sofa, banquette, or cushioned bench in that space.
   - For "planters only": expected planters/plants/pots, tiles/paving, glass railing/balustrade, maybe a small low side table; no seating/bed. For "strictly empty": expected empty tiled space/balustrade only.
   - Whole-set sanity: bedrooms captioned with beds; living/dining as living/dining; kitchen as kitchen; bathrooms as bathrooms; terrace not bedroom/bed; lobby/hall/lightwell do not gain invented furniture.
6. **If caption fails:** delete or replace the offending object in geometry; rebuild/rerender; re-run caption. Renaming/relabelling is not remediation.
7. **Limits:** captioning is a heuristic. Absence of a keyword is necessary, not sufficient; pair with matrix/geometry/registry checks and pilot visual review. Record this limitation.

## 2. `qa_geometry.md` template

```
# Geometry QA — plan_spec.json
Coordinate system: right-handed X east / Y north / Z up (origin ...). Image Y-down converted once at spec export.
## 1. Rooms & area reconciliation
| Room | Printed dims | Basis | Enclosure | Policy | Computed clear area | Printed product | Diff | Status |
## 1b. Wall non-overlap & union
- Pieces: N across M logical runs
- Pairwise wall overlap >1e-9 m²: 0 pairs — PASS/FAIL
- Union = sum = ... m² — PASS/FAIL
## 2. Opening inventory & placement (containment, widths, windows on exterior)
## 3. Reachability (opening graph; lobby/detached spaces separately)
## 4. Fixtures/furniture containment & collisions
## 5. Door swing clearance (90° sectors; non-rug items)
## 6. Working clearance zones (incl. slider aprons)
## 6b. Opening-vs-plan-furniture pre-check (before lock)
## 6c. Semantic plausibility, bed-like signature, approvals & source-empty policy
## 7. Grid routes / bottleneck widths (from declared entrances)
## 8. Summary — original checks pass/fail, extra checks pass/fail, conflicts status, overall verdict
```

## 3. `qa_2d.md` template

- Method: raw top render source, camera (ortho scale, centre), world convention, **no post H-flip**; cut-mode omissions; programmatic labels; overlay mapping.
- Checks table: wall outline/caps, opening inventory, room polygons, fixture count, approved furniture count/categories, door swings/routes, labels/dimensions, image-model drift N/A, raw orientation anchors (NW master, NE terrace, SE kitchen, SW lobby etc.) PASS.
- Deliberate differences vs source symbols (e.g., logged C1 living re-plan; real-scale beds; printed-vs-drawn resolution).
- Visual inspection record (pilot + final at zoom; label clipping; orientation).
- Semantic caption summary and reference to `qa_semantic.md`.
- Deliverables list + verdict.

## 4. `qa_3d.md` template

- Engine/version/GPU, main editable model, derived cut models, input files.
- Built dimensions vs spec table (walls, openings, rooms/ceilings, fixtures, plan furniture, approved added items).
- Ceiling/roof mask & daylight results (objects over enclosed rooms; sky rays; sun-facing opening ray counts).
- Camera card table: view, lens, eye height, camera & target world XY, shift, aspect/size, layout/vertical shift; focus targets + clearance + occlusion results per view; near-foreground blockers.
- Lighting card incl. early calibration pilots before/after changes; exposure/WB/AgX; sun direction.
- Styling card: textures, palette, props rule, soft-furniture bounds, art/wall offsets, curtain stack coverage, mirror glare check, exterior simplification, added-items gate.
- QA results table: top view vs vector, opening inventory, wall non-overlap, ceiling/daylight, camera clearance/occlusion, raw top orientation, blind caption PASS/FAIL, added approval audit, inventory counts.
- Deliberate cut omissions; final files list (no post-flipped raw); verdict.

## 5. `qa_semantic.md` template

```
# Semantic QA — blind captions, matrix & approvals
## 1. Protocol (unlabelled crops, neutral file names, fresh-context captioner(s), exact prompt)
## 2. Caption results (image id → crop source → verbatim caption → verdict)
## 3. Whole-set room/object matrix results
## 4. Approval registry summary (schedule items + decor families; proposed-only list; rejected/removed items)
## 5. Issues found → fixes → re-test evidence
## 6. Verdict + limitations (captioning is heuristic, not proof)
```

## 6. Packaging / zip checklist

- [ ] Zip built only after final QA and docs are complete.
- [ ] Member list documented in README under a `Package members` heading (tables/bullets with backticked paths and a `**N members**` count); zip scope stated (visual-only vs includes docs/blends/specs).
- [ ] Extract zip into a clean temp folder; SHA-256 each extracted entry equals the workspace final.
- [ ] `python -X utf8 scripts/verify_package.py <package_dir> --json <work>/verify_package.json` returns PASS: README member list/count, manifest hashes, zip member set/hashes, image integrity, no `.blend1`/`.pyc`/`__pycache__` strays, and no stray `C:\SkillsOutput` mirror for non-C drives. Write the report outside the package so it never invalidates the manifest.
- [ ] Raw top/dollhouse entries inside zip are already map-oriented (M1/M2); no post-flipped raw labelled as raw.
- [ ] Blind caption pass on extracted terrace-visible images (plan sheet, dollhouse, terrace eye view, living view, raw top); no bed-like term for terrace.
- [ ] Object-name scan (or metadata scan) on rebuilt .blend files via `blender_qa.py --mode eye --targets ...`: no `daybed`/`bunk`/`crib` names outside bedrooms; no terrace soft/cushion/pillow/throw groups; allowed outdoor groups only. Helper must PASS; eye mode without targets is a FAIL, not a skip.
- [ ] README/docs counts and statements match actual files.

## 7. Final-message checklist

1. What was produced (scope, files).
2. Parsed room table (printed dims, basis, area check).
3. Assumptions/conflicts + blocking questions asked/answered or defaults applied.
4. QA: geometry incl. wall overlap/union, openings, raw orientation (no flip), camera clearance+occlusion, daylight/ceiling, blind caption, failed/waived checks.
5. Honest limits (illustrative, not construction; styling differences).
6. Added/optional items approved, proposed-only, rejected/removed (never hide removals).
