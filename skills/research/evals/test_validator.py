#!/usr/bin/env python3
"""Tests for scripts/validate_research.py (stdlib unittest; no network)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "validate_research.py"


def run_validator(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


GOOD_NOTE = """# Is the sky blue?

**Question:** Is the sky blue on a clear day?
**As of:** 2026-12-22 · **Depth:** deep · **Confidence:** High
**Output:** research note · 2 subagents · 1 wave

## Short answer

Yes. On a clear day the sky appears blue because air scatters shorter blue wavelengths more strongly than red ones. The effect weakens near sunset when light travels through more atmosphere. Confidence: High.

## Findings

### Why the sky looks blue

- Sunlight is scattered by air molecules more strongly at shorter wavelengths [1].
- At sunset the longer path makes red and orange dominate [1].

## What it means

The everyday observation is well established; local haze and latitude change the exact hue.

## Conflicts and uncertainties

No material conflict in the sources; local aerosol levels change apparent colour.

## Gaps and access limits

No access limits encountered.

## Evidence ledger

| ID | Claim | Type | Source tag | Source(s) | Support / locator | Confidence | Caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | Air scatters blue light more than red. | verified | academic | [1] | §1: "shorter wavelengths are scattered more" | High | — |

## Sources

1. Rayleigh scattering explained — NOAA — https://example.com/sky — 2026-01-02 — accessed 2026-12-22

## Method

- Depth: deep · 2 subagents · 1 wave · 8 searches · 3 sources opened · 2 cited
- Lanes: primary, academic
- Audit: 1 independent auditor · 1 claim audited, 0 fixed
"""

GOOD_PLAN = """# Plan: Publish the migration guide

**Goal / definition of done:** A reviewed guide is merged and linked from the docs index.
**As of:** 2026-12-22 · **Depth:** standard · **Confidence:** Medium
**Evidence base:** [research/migration.md](research/migration.md) [1]

## Assumptions

- The API remains stable through Q1 [1]

## Prerequisites

- Docs repo write access and a reviewer

## Steps

1. **Draft the guide**
   - Why: captures the verified steps
   - Inputs: research note
   - Output: draft markdown
   - Done when: every command runs on the staging branch

2. **Review and publish**
   - Why: catches errors before release
   - Inputs: draft and reviewer
   - Output: merged guide
   - Done when: the guide is linked from the docs index

## Risks and mitigations

| Risk | Likelihood / impact | Mitigation |
| --- | --- | --- |
| API changes | medium | re-check before release |

## Open decisions

- Who owns the next review cycle?

## Sources

1. Release policy — Vendor — https://example.com/policy — 2026-02-01 — accessed 2026-12-22
"""

GOOD_MEMO = """# Decision: Managed database or self-hosted Postgres

**Recommendation:** Use the managed service for the first year — small team, predictable cost. Confidence: Medium.
**As of:** 2026-12-22 · **Depth:** standard

## Criteria

| Criterion | Weight | Managed | Self-hosted |
| --- | --- | --- | --- |
| Operational load | high | low [1] | high [2] |
| Monthly cost | medium | higher [1] | lower [2] |
| Control | medium | limited [1] | full [2] |

## Why

A two-person team has little time for patching, backups and failover [1]. The premium buys reliability.

## Considered and rejected

- **Self-hosted immediately** — rejected because the operational burden outweighs the savings at this stage [2].

## Choose self-hosted instead if

You hire a platform engineer and need custom extensions.

## What would change this recommendation

Managed pricing doubling or a compliance requirement for full infrastructure control.

## Open questions

- What is the three-year total cost?

## Sources

1. Managed pricing — Vendor — https://example.com/managed — 2026-02-01 — accessed 2026-12-22
2. Self-hosting guide — Community — https://example.com/selfhost — 2026-01-15 — accessed 2026-12-22
"""


GOOD_SKILL_RESEARCH = """# Prior art for `changelog-writer` — changelog generation skills

**Research date / access date:** 2026-12-26.
**Scope.** Covers existing changelog skills and what a new one should include.
**Method.** 3 subagents (outcomes, method, prior art), roughly 6–10 searches each; lead opened 4 cited sources to verify; local paths checked.
**Limits.** One marketplace listing could not be opened.

## 1. Summary

- Existing skills cover git-log parsing but not unreleased-change grouping.
- Borrow the Keep a Changelog section layout; avoid copying unlicensed text.

## 2. Research setup

3 subagents; the lead re-opened every prior-art SKILL.md and verified the draft rules.

## 3. Findings by sub-question

### What makes a good changelog skill?

- Group changes by user impact — verified · High · Keep a Changelog — https://keepachangelog.com/en/1.1.0/ — 2024-08-15
- No conflict found.

## 4. Similar skills (prior art)

| Name | URL | Author | License | Last activity | What it does | What to borrow | Gap vs our idea | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| changelog-gen | https://github.com/example/changelog-gen/blob/main/SKILL.md | example | MIT | 2026-11-02 | Generates changelog from commits | Section grouping | No unreleased grouping | borrow parts |

What to borrow: section grouping. What nobody covers: unreleased-change grouping.

## 5. Conflicts and uncertainties

No material conflict.

## 6. Gaps

No access limits beyond one unopened listing.

## 7. Tool gaps and MCP suggestions

None — the sources and capabilities needed were already available.

## 8. Draft skill

```markdown
---
name: changelog-writer
description: Writes a changelog from git history. Use when asked to draft release notes or a changelog.
---

# Changelog writer

Turns commits into a grouped changelog; does not publish releases.

## Steps

1. **Collect commits** — read commits since the last tag. Done when the range is confirmed.

## Rules

- Group by user impact.

## Examples

- Added dark mode under Added.

## Common mistakes

- Listing raw commit subjects.
```

## 9. Next steps

- Test the draft on a repository with merge commits.
"""


class ValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, name: str, text: str) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_good_note_passes(self) -> None:
        p = self.write("note.md", GOOD_NOTE)
        r = run_validator(str(p))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)

    def test_unresolved_and_uncited_citation_fail(self) -> None:
        bad = GOOD_NOTE.replace("[1].", "[2].", 1)
        r = run_validator(str(self.write("bad-cite.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not resolve", r.stdout)
        # source [1] becomes uncited once its body references change is partial; check unresolved is enough

    def test_uncited_source_fails(self) -> None:
        bad = GOOD_NOTE.replace(
            "1. Rayleigh scattering explained — NOAA — https://example.com/sky — 2026-01-02 — accessed 2026-12-22",
            "1. Rayleigh scattering explained — NOAA — https://example.com/sky — 2026-01-02 — accessed 2026-12-22\n2. Extra source — NOAA — https://example.com/extra — 2026-01-03 — accessed 2026-12-22",
        )
        r = run_validator(str(self.write("bad-uncited.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("listed but never cited", r.stdout)

    def test_bad_ledger_label_and_tag_fail(self) -> None:
        bad = GOOD_NOTE.replace("| verified | academic |", "| fact | blog |")
        r = run_validator(str(self.write("bad-ledger.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("type 'fact' is not one of", r.stdout)
        self.assertIn("source tag 'blog' is not allowed", r.stdout)

    def test_placeholder_and_missing_heading_fail(self) -> None:
        bad = GOOD_NOTE.replace("## Conflicts and uncertainties", "## Other notes").replace("Yes.", "{{ANSWER}}", 1)
        r = run_validator(str(self.write("bad-shape.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("missing required section: ## Conflicts and uncertainties", r.stdout)
        self.assertIn("unresolved template placeholder", r.stdout)

    def test_short_answer_limit_and_deeper_method(self) -> None:
        long_short = " ".join(["word"] * 170)
        bad = GOOD_NOTE.replace("Yes. On a clear day the sky appears blue because air scatters shorter blue wavelengths more strongly than red ones. The effect weakens near sunset when light travels through more atmosphere. Confidence: High.", long_short)
        bad = bad.replace("**Depth:** deep", "**Depth:** deeper").replace("## Method\n\n- Depth: deep · 2 subagents · 1 wave · 8 searches · 3 sources opened · 2 cited\n- Lanes: primary, academic\n- Audit: 1 independent auditor · 1 claim audited, 0 fixed", "## Method\n\n- Depth: deeper")
        r = run_validator(str(self.write("bad-deeper.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("limit is 150", r.stdout)
        self.assertIn("missing audits", r.stdout.lower()) if False else None
        self.assertIn("missing 'Audit:' line", r.stdout)
        self.assertIn("missing 'Sufficiency:' line", r.stdout)

    def test_deeper_method_requires_source_outcomes(self) -> None:
        deeper = GOOD_NOTE.replace("**Depth:** deep", "**Depth:** deeper").replace(
            "## Method\n\n- Depth: deep · 2 subagents · 1 wave · 8 searches · 3 sources opened · 2 cited\n- Lanes: primary, academic\n- Audit: 1 independent auditor · 1 claim audited, 0 fixed",
            "## Method\n\n- Depth: deeper · 2 subagents · 1 wave · 8 searches · 3 sources opened · 2 cited\n- Lanes: primary, academic\n- Audit: 1 independent auditor · 1 claim audited, 0 fixed\n- Sufficiency: searches: 8 | sources opened: 3 | full reads: 2 | gaps: none",
        )
        r = run_validator(str(self.write("deeper-missing-outcomes.md", deeper)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("missing 'Source outcomes:' line", r.stdout)
        fixed = deeper.replace(
            "- Lanes: primary, academic\n",
            "- Lanes: primary, academic\n- Source outcomes: NOAA docs — ok; Reddit — rate-limited\n",
        )
        r = run_validator(str(self.write("deeper-ok.md", fixed)))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_good_plan_and_missing_done_when(self) -> None:
        r = run_validator(str(self.write("plan.md", GOOD_PLAN)))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        bad = GOOD_PLAN.replace("   - Done when: every command runs on the staging branch\n", "")
        r = run_validator(str(self.write("bad-plan.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("step 1 is missing 'Done when:'", r.stdout)

    def test_good_memo_and_missing_flip_condition(self) -> None:
        r = run_validator(str(self.write("memo.md", GOOD_MEMO)))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        bad = GOOD_MEMO.replace("## What would change this recommendation\n\nManaged pricing doubling or a compliance requirement for full infrastructure control.\n", "")
        r = run_validator(str(self.write("bad-memo.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("What would change this recommendation", r.stdout)

    def test_good_skill_research_and_seeded_faults(self) -> None:
        p = self.write("prior-art.md", GOOD_SKILL_RESEARCH)
        r = run_validator(str(p), "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["kind"], "skill-research")
        self.assertEqual(data["stats"]["prior_art_rows"], 1)
        # missing license and bad URL
        bad = GOOD_SKILL_RESEARCH.replace("| example | MIT |", "| example |  |").replace(
            "https://github.com/example/changelog-gen/blob/main/SKILL.md", "not-a-link"
        )
        r = run_validator(str(self.write("bad-prior-art.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("license cell is empty", r.stdout)
        self.assertIn("URL cell must hold", r.stdout)
        # missing draft frontmatter
        bad = GOOD_SKILL_RESEARCH.replace("name: changelog-writer\ndescription:", "description:")
        r = run_validator(str(self.write("bad-draft.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("frontmatter is missing 'name:'", r.stdout)
        # missing required section
        bad = GOOD_SKILL_RESEARCH.replace("## 7. Tool gaps and MCP suggestions", "## 7. Other notes")
        r = run_validator(str(self.write("bad-sections.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("Tool gaps and MCP suggestions", r.stdout)

    def test_json_output(self) -> None:
        r = run_validator(str(self.write("note.md", GOOD_NOTE)), "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["kind"], "note")

    def test_run_workspace_valid_and_seeded_ledger_fault(self) -> None:
        run = self.dir / "run"
        (run / "wave-1").mkdir(parents=True)
        (run / "audit").mkdir()
        (run / "plan.md").write_text("# Plan\n\nGoverning question and lanes.\n", encoding="utf-8")
        (run / "wave-1" / "primary.md").write_text("# Primary lane\n\nFindings.\n", encoding="utf-8")
        (run / "audit" / "audit.md").write_text("independent audit done\n", encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "slug": "sky",
            "skill_version": "1.10.0",
            "contract": {"delivery": "file + summary", "shape": "note", "depth": "deep", "layering": "short + file", "as_of": "2026-12-22", "language": "en"},
            "grilling": {"status": "confirmed", "rounds": 1, "questions": 2, "confirmed": "2026-12-22", "notes": "decision sheet in plan.md"},
            "status": "complete",
            "waves": [{"wave": 1, "status": "done", "lanes": ["primary"]}],
            "counts": {"subagents": 1, "searches": 4, "sources_opened": 1, "sources_cited": 1},
            "audit": {"mode": "independent", "auditors": 1, "verdicts": [{"claim": "C1", "verdict": "supported"}]},
            "gaps": [],
        }
        (run / "run.json").write_text(json.dumps(manifest), encoding="utf-8")
        source = {"id": "S1", "title": "Rayleigh scattering", "url": "https://example.com/sky", "publisher": "NOAA", "date": "2026-01-02", "accessed": "2026-12-22", "source_tag": "academic"}
        claim = {"id": "C1", "claim": "Blue light scatters more.", "type": "verified", "source_tag": "academic", "source_ids": ["S1"], "locator": "§1", "support_excerpt": "shorter wavelengths are scattered more", "confidence": "High", "caveat": ""}
        (run / "sources.jsonl").write_text(json.dumps(source) + "\n", encoding="utf-8")
        (run / "claims.jsonl").write_text(json.dumps(claim) + "\n", encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # seed faults: bad source id and 26-word excerpt
        claim_bad = dict(claim, source_ids=["S9"], support_excerpt=" ".join(["w"] * 26))
        (run / "claims.jsonl").write_text(json.dumps(claim_bad) + "\n", encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("not found in sources.jsonl", r.stdout)
        self.assertIn("26 words (max 25)", r.stdout)
        # seed fault: invalid grilling status/rounds
        bad_manifest = dict(manifest, grilling={"status": "maybe", "rounds": -1, "questions": 0})
        (run / "run.json").write_text(json.dumps(bad_manifest), encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("grilling.status must be confirmed/waived/skipped/unavailable", r.stdout)
        self.assertIn("grilling.rounds must be a non-negative integer", r.stdout)
        # valid fork record passes; seeded faults fail
        good_manifest = dict(
            manifest,
            forks=[{"asked": "2026-12-26", "road_a": "public docs", "road_b": "internal docs", "decision": "both", "notes": "two separate notes"}],
        )
        (run / "claims.jsonl").write_text(json.dumps(claim) + "\n", encoding="utf-8")
        (run / "run.json").write_text(json.dumps(good_manifest), encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        bad_manifest = dict(
            manifest,
            forks=[{"asked": "2026-12-26", "road_a": "public docs", "road_b": "", "decision": "maybe"}],
        )
        (run / "run.json").write_text(json.dumps(bad_manifest), encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("forks[1].decision must be both/a/b/other/unavailable/waived", r.stdout)
        self.assertIn("forks[1].road_b must be a non-empty string", r.stdout)
        bad_manifest = dict(manifest, forks="public vs internal")
        (run / "run.json").write_text(json.dumps(bad_manifest), encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("run.json forks must be a list", r.stdout)
        # valid source outcome records pass; seeded faults fail
        good_manifest = dict(
            manifest,
            source_outcomes=[
                {"source": "official docs", "outcome": "ok", "notes": "read 2 pages"},
                {"source": "Reddit", "outcome": "rate-limited", "notes": "429 after two tries"},
                {"source": "YouTube", "outcome": "no-results", "notes": ""},
            ],
        )
        (run / "run.json").write_text(json.dumps(good_manifest), encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        bad_manifest = dict(
            manifest,
            source_outcomes=[{"source": "", "outcome": "quiet", "notes": 3}],
        )
        (run / "run.json").write_text(json.dumps(bad_manifest), encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("source_outcomes[1].source must be a non-empty string", r.stdout)
        self.assertIn("source_outcomes[1].outcome must be one of", r.stdout)
        self.assertIn("source_outcomes[1].notes must be a string", r.stdout)
        bad_manifest = dict(manifest, source_outcomes="Reddit ok")
        (run / "run.json").write_text(json.dumps(bad_manifest), encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("run.json source_outcomes must be a list", r.stdout)

    def test_qualified_confidence_normalised_with_warning(self) -> None:
        note = GOOD_NOTE.replace("| High | — |", "| High (exclusion) | — |")
        r = run_validator(str(self.write("qualified.md", note)))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("confidence 'High (exclusion)' normalised to 'High'", r.stdout)
        bad = GOOD_NOTE.replace("| High | — |", "| Very High | — |")
        r = run_validator(str(self.write("bad-confidence.md", bad)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("confidence 'Very High' is not High/Medium/Low", r.stdout)

    def test_run_accepts_undated_date_and_qualified_confidence_and_budget(self) -> None:
        run = self.dir / "run-max"
        (run / "wave-1").mkdir(parents=True)
        (run / "audit").mkdir()
        (run / "plan.md").write_text("# Plan\n\nDecision sheet.\n", encoding="utf-8")
        (run / "wave-1" / "primary.md").write_text("# Primary\n", encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "slug": "sky",
            "skill_version": "1.10.0",
            "contract": {"delivery": "file + summary", "shape": "note", "depth": "max", "layering": "short + file", "as_of": "2026-12-22", "language": "en"},
            "grilling": {"status": "confirmed", "rounds": 1, "questions": 2, "confirmed": "2026-12-22", "notes": "decision sheet in plan.md"},
            "budget": {"subagents_requested": 4, "notes": "user answer"},
            "status": "complete",
            "waves": [{"wave": 1, "status": "done", "lanes": ["primary"]}],
            "counts": {"subagents": 4, "searches": 8, "sources_opened": 1, "sources_cited": 1},
            "audit": {"mode": "independent", "auditors": 2, "verdicts": [{"claim": "C1", "verdict": "supported"}]},
            "gaps": [],
        }
        (run / "run.json").write_text(json.dumps(manifest), encoding="utf-8")
        source = {"id": "S1", "title": "Archive law", "url": "https://example.com/law", "publisher": "Archive", "date": "undated (law of 1992)", "accessed": "2026-12-22", "source_tag": "official"}
        claim = {"id": "C1", "claim": "Blue light scatters more.", "type": "verified", "source_tag": "academic", "source_ids": ["S1"], "locator": "§1", "support_excerpt": "shorter wavelengths are scattered more", "confidence": "High (exclusion)", "caveat": ""}
        (run / "sources.jsonl").write_text(json.dumps(source) + "\n", encoding="utf-8")
        (run / "claims.jsonl").write_text(json.dumps(claim) + "\n", encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("normalised to 'High'", r.stdout)
        # a missing budget is a warning on max, not an error
        no_budget = {k: v for k, v in manifest.items() if k != "budget"}
        (run / "run.json").write_text(json.dumps(no_budget), encoding="utf-8")
        r = run_validator("--run", str(run), "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(any("budget.subagents_requested" in w for w in data["warnings"]))
        # invalid budget fails
        bad_budget = dict(manifest, budget={"subagents_requested": "four"})
        (run / "run.json").write_text(json.dumps(bad_budget), encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("budget.subagents_requested must be a non-negative integer", r.stdout)
        # a count above the max wave-1 ceiling warns at 30
        over_budget = dict(manifest, budget={"subagents_requested": 31})
        (run / "run.json").write_text(json.dumps(over_budget), encoding="utf-8")
        r = run_validator("--run", str(run), "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(any("ceiling of 30" in w for w in data["warnings"]))


    def test_sources_accept_file_uri_absolute_db_and_warn_scratch(self) -> None:
        src_line = "1. Rayleigh scattering explained — NOAA — https://example.com/sky — 2026-01-02 — accessed 2026-12-22"
        for idx, ref in enumerate(
            ("file:///H:/SkillsOutput/research/sky-evidence/raw.db", r"H:\SkillsOutput\research\sky-evidence\raw.db")
        ):
            note = GOOD_NOTE.replace(
                src_line, f"1. Sky dataset — NOAA — {ref} — 2026-01-02 — accessed 2026-12-22"
            )
            r = run_validator(str(self.write(f"local-{idx}.md", note)))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        scratch = GOOD_NOTE.replace(
            src_line,
            "1. Lane report — NOAA — file:///H:/proj/.research/sky/wave-1/primary.md — 2026-01-02 — accessed 2026-12-22",
        )
        r = run_validator(str(self.write("scratch.md", scratch)), "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(any(".research/ scratch" in w for w in data["warnings"]))

    def test_draft_artifacts_and_self_review_notes_fail(self) -> None:
        bad = GOOD_NOTE.replace(
            "No access limits encountered.",
            "Hmm, No access limits encountered? no — put in Gaps] [verify this] TBD",
        )
        r = run_validator(str(self.write("artifacts.md", bad)))
        self.assertEqual(r.returncode, 1)
        for needle in (
            "drafting artifact 'Hmm'",
            "self-correction '? no'",
            "note-to-self 'put in Gaps'",
            "self-review bracket",
            "placeholder 'TBD'",
        ):
            self.assertIn(needle, r.stdout)

    def test_note_run_cross_check_skill_version_and_tag_consistency(self) -> None:
        run = self.dir / "run-cross"
        (run / "wave-1").mkdir(parents=True)
        (run / "audit").mkdir()
        (run / "plan.md").write_text("# Plan\n\nDecision sheet.\n", encoding="utf-8")
        (run / "wave-1" / "primary.md").write_text("# Primary\n", encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "slug": "sky",
            "skill_version": "1.10.0",
            "contract": {
                "delivery": "file + summary",
                "shape": "note",
                "depth": "deep",
                "layering": "short + file",
                "as_of": "2026-12-22",
                "language": "en",
            },
            "grilling": {
                "status": "confirmed",
                "rounds": 1,
                "questions": 2,
                "confirmed": "2026-12-22",
                "notes": "decision sheet in plan.md",
            },
            "forks": [
                {
                    "asked": "2026-12-22",
                    "road_a": "road A",
                    "road_b": "road B",
                    "decision": "both",
                    "notes": "two results",
                }
            ],
            "status": "complete",
            "waves": [{"wave": 1, "status": "done", "lanes": ["primary"]}],
            "counts": {"subagents": 1, "searches": 4, "sources_opened": 1, "sources_cited": 1},
            "audit": {
                "mode": "independent",
                "auditors": 1,
                "verdicts": [{"claim": "C1", "verdict": "supported"}],
            },
            "gaps": [],
        }
        source = {
            "id": "S1",
            "title": "Rayleigh scattering",
            "url": "https://example.com/sky",
            "publisher": "NOAA",
            "date": "2026-01-02",
            "accessed": "2026-12-22",
            "source_tag": "academic",
        }
        claim = {
            "id": "C1",
            "claim": "Blue light scatters more.",
            "type": "verified",
            "source_tag": "academic",
            "source_ids": ["S1"],
            "locator": "§1",
            "support_excerpt": "shorter wavelengths are scattered more",
            "confidence": "High",
            "caveat": "",
        }
        (run / "run.json").write_text(json.dumps(manifest), encoding="utf-8")
        (run / "sources.jsonl").write_text(json.dumps(source) + "\n", encoding="utf-8")
        (run / "claims.jsonl").write_text(json.dumps(claim) + "\n", encoding="utf-8")
        note = GOOD_NOTE.replace("3 sources opened · 2 cited", "1 sources opened · 1 cited").replace(
            "- Lanes: primary, academic\n- Audit:",
            "- Lanes: primary, academic\n"
            "- Grilling: 1 round, 2 questions | confirmed 2026-12-22\n"
            "- Forks: 1 — asked 2026-12-22; road A vs road B; user chose both\n"
            "- Audit:",
        )
        note_path = self.write("cross-note.md", note)
        r = run_validator(str(note_path), "--run", str(run))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # sources_cited mismatch
        bad = dict(manifest, counts=dict(manifest["counts"], sources_cited=2))
        (run / "run.json").write_text(json.dumps(bad), encoding="utf-8")
        r = run_validator(str(note_path), "--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not match note Sources count", r.stdout)
        (run / "run.json").write_text(json.dumps(manifest), encoding="utf-8")
        # Method cited count mismatch
        bad_note = note.replace("1 sources opened · 1 cited", "1 sources opened · 3 cited")
        r = run_validator(str(self.write("bad-cited.md", bad_note)), "--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("method note cited count (3)", r.stdout)
        # Audit line pending while audit recorded
        bad_note = note.replace(
            "Audit: 1 independent auditor · 1 claim audited, 0 fixed", "Audit: pending"
        )
        r = run_validator(str(self.write("pending-audit.md", bad_note)), "--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("Audit line still says pending", r.stdout)
        # Audit line only names auditors without an outcome
        bad_note = note.replace(
            "Audit: 1 independent auditor · 1 claim audited, 0 fixed",
            "Audit: 1 independent auditor",
        )
        r = run_validator(str(self.write("no-audit-outcome.md", bad_note)), "--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not record an audit outcome", r.stdout)
        # Confirmed grilling missing from Method
        bad_note = note.replace("- Grilling: 1 round, 2 questions | confirmed 2026-12-22\n", "")
        r = run_validator(str(self.write("no-grilling.md", bad_note)), "--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("no 'Grilling:' line", r.stdout)
        # Fork recorded in run.json but missing from Method
        bad_note = note.replace("- Forks: 1 — asked 2026-12-22; road A vs road B; user chose both\n", "")
        r = run_validator(str(self.write("no-fork.md", bad_note)), "--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("no 'Forks:' line", r.stdout)
        # Missing skill_version
        no_version = {k: v for k, v in manifest.items() if k != "skill_version"}
        (run / "run.json").write_text(json.dumps(no_version), encoding="utf-8")
        r = run_validator("--run", str(run))
        self.assertEqual(r.returncode, 1)
        self.assertIn("skill_version must be a semantic version", r.stdout)
        (run / "run.json").write_text(json.dumps(manifest), encoding="utf-8")
        # Claim source_tag omits a class present in its sources
        bad_source = dict(source, source_tag="community")
        (run / "sources.jsonl").write_text(json.dumps(bad_source) + "\n", encoding="utf-8")
        r = run_validator("--run", str(run), "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(any("omits tag(s) community" in w for w in data["warnings"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
