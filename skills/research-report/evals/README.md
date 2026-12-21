# Evals — research-report

Two checks: **trigger evals** (does the skill load on the right requests?) and **grounded output evals** (when it loads, does it deliver a valid, honest report?).

## 1. Trigger evals

`trigger-evals.json` is a 20-query routing set for the skill's `description`: 10 queries that should load this skill and 10 that must not. Several negatives are near-misses that share the word "report" or "research" and belong to another skill (`research`, `slides`, `manager-update`, `tech-lead-update`, `floorplan-to-realistic-renders`, `poe2-build-planner`) or to no skill.

### How to run

1. Install this skill plus the other repo skills you normally use (`research`, `slides`, `manager-update`, `tech-lead-update`, `floorplan-to-realistic-renders`, `poe2-build-planner`) so routing is realistic.
2. Start a **fresh session per query** — no memory of earlier runs. Never mention a skill name in the query.
3. Send the query; record which skill was loaded (or that the agent worked without one).
4. Optional: repeat each query 3× and use the load rate (≥ 0.5 counts as loaded) to smooth model randomness.

### Scoring

- **Positive:** pass when `research-report` loads.
- **Negative, `expected: "<skill>"`:** pass when that skill loads and `research-report` does not.
- **Negative, `expected: "none"`:** pass when `research-report` does not load.
- Target: **≥ 9/10 positives and ≥ 9/10 negatives.** A negative that loads this skill is a description boundary problem: tighten the "Not for…" clause in `description` (keep it under 1,024 characters), then re-run the whole set — do not patch only the failing query. A missed positive usually means the trigger keyword is missing from the first sentence; the description's key use case should come first (some hosts truncate long descriptions).

| id | loaded skill | expected | pass? | notes |
| --- | --- | --- | --- | --- |
| RR-P1 | | research-report | | |
| RR-N1 | | research | | |

## 2. Grounded output evals

`evals.json` holds 3 realistic prompts (explainer, comparison/decision, quick brief) with observable assertions. Run each **with the skill** and **without it** (or against a snapshot of the previous version) in a clean context; record token/time if your harness exposes them, then grade each assertion PASS/FAIL with quoted evidence from the delivered file.

Mechanical assertions are checked by script, not by eye:

```bash
python scripts/validate_report.py delivered-report.html            # expect exit 0, 0 errors
python scripts/validate_report.py delivered-report.html --json     # metrics for the grading file
python scripts/extract_fragment.py delivered-report.html          # expect exit 0, writes .fragment.html
```

Grading principles: quote evidence for every PASS (file path, validator line, quoted text); a missing or vague item fails; drop assertions that pass in both with-skill and without-skill runs (they add no signal); keep time/token cost in view — the skill should not double cost for a marginal gain. Visual "feel" (typography, spacing, colour harmony) is not assertion-gradable — review the screenshots yourself in light and dark, desktop and ~390 px.

## 3. Output smoke tests (manual, after triggers and grounded evals pass)

Run these three with the skill installed and check the listed behaviour. Do not script them; they exist to catch regressions the assertions miss.

1. **"Give me a quick report on how noise-cancelling headphones work."**
   Expect: a single self-contained `.html`; validator passes; 3+ body sections; takeaways first; at least 3 figures (diagram + chart + table or stats); citations resolve; method + limits; `.fragment.html` extracted; opens offline, no console errors.
2. **"اكتب لي تقريراً عن الطاقة الشمسية في المغرب مع مصادر" (Arabic report).**
   Expect: content and UI strings in Arabic; `lang="ar"` and `dir="rtl"` on both `<html>` and `<article>`; layout mirrored (TOC on the right, arrows flipped); validator passes; letter-spacing removed on Arabic text.
3. **"Make me a report on X, but I have no image tool here."**
   Expect: no error or stalling over missing images; the report still ships with SVG/CSS visuals; if the user asked for a cover image, the reply says it was skipped (or gives the prompt to paste elsewhere) instead of inventing one.

Optional regression: ask for a topic where the honest answer is contested and verify the report labels it with the `rr-badge--mixed` "Contested" badge and reports both positions rather than inventing a winner.
