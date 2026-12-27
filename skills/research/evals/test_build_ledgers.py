#!/usr/bin/env python3
"""Tests for scripts/build_ledgers.py (stdlib unittest; no network)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_ledgers.py"
VALIDATOR = ROOT / "scripts" / "validate_research.py"

GOOD_DRAFT = """# Is the sky blue?

**Question:** Is the sky blue on a clear day?
**As of:** 2026-12-22 · **Depth:** deep · **Confidence:** High
**Output:** research note · 2 subagents · 1 wave

## Short answer

Yes. On a clear day the sky appears blue because air scatters shorter blue wavelengths more strongly than red ones. The effect weakens near sunset when light travels through more atmosphere. Confidence: High.

## Findings

### Why the sky looks blue

- Sunlight is scattered by air molecules more strongly at shorter wavelengths [[sky]].
- At sunset the longer path makes red and orange dominate [[sky]], [[noaa]].

## What it means

The everyday observation is well established; local haze and latitude change the exact hue.

## Conflicts and uncertainties

No material conflict in the sources; local aerosol levels change apparent colour.

## Gaps and access limits

No access limits encountered.

## Evidence ledger

| ID | Claim | Type | Source tag | Source(s) | Support / locator | Confidence | Caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | Air scatters blue light more than red. | verified | academic | [[sky]] | §1: "shorter wavelengths are scattered more" | High (exclusion) | — |
| C2 | Longer path at sunset explains reddening. | inference | academic+official | [[sky]] [[noaa]] | synthesis | Medium-High | — |

## Sources

<!-- SOURCES_LIST -->

## Method

- Depth: deep · 2 subagents · 1 wave · 8 searches · 3 sources opened · 2 cited
- Lanes: primary, academic
- Audit: 1 independent auditor · 1 claim audited, 0 fixed
"""

GOOD_REGISTRY = {
    "sky": {
        "title": "Rayleigh scattering explained",
        "publisher": "NOAA",
        "url": "https://example.com/sky",
        "date": "2026-01-02",
        "source_tag": "academic",
        "notes": "§1 scattering",
    },
    "noaa": {
        "title": "Archive law — قانون",
        "publisher": "Example Archive",
        "url": "https://example.com/law",
        "date": "undated (law of 1992)",
        "source_tag": "official",
        "language": "ar",
    },
}

GOOD_MANIFEST = {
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
    "status": "in-progress",
    "waves": [{"wave": 1, "status": "done", "lanes": ["primary"]}],
    "counts": {"subagents": 1, "searches": 4, "sources_opened": 2, "sources_cited": 2},
    "audit": {"mode": "not-started", "auditors": 0, "verdicts": []},
    "gaps": [],
}


def run_script(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class BuildLedgersTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.draft = self.dir / "draft.md"
        self.registry = self.dir / "registry.json"
        self.out = self.dir / "research" / "sky.md"
        self.workspace = self.dir / ".research" / "sky"
        self.workspace.mkdir(parents=True)
        (self.workspace / "plan.md").write_text("# Plan\n\nDecision sheet.\n", encoding="utf-8")
        (self.workspace / "wave-1").mkdir()
        (self.workspace / "wave-1" / "primary.md").write_text("# Primary\n", encoding="utf-8")
        (self.workspace / "run.json").write_text(json.dumps(GOOD_MANIFEST), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_inputs(self, draft: str = GOOD_DRAFT, registry: object = GOOD_REGISTRY) -> None:
        self.draft.write_text(draft, encoding="utf-8")
        self.registry.write_text(json.dumps(registry, ensure_ascii=False), encoding="utf-8")

    def build(self) -> subprocess.CompletedProcess[str]:
        return run_script(
            BUILDER,
            str(self.draft),
            str(self.out),
            "--registry",
            str(self.registry),
            "--workspace",
            str(self.workspace),
            "--accessed",
            "2026-12-22",
        )

    def test_compiles_note_sources_and_ledgers(self) -> None:
        self.write_inputs()
        r = self.build()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = self.out.read_text(encoding="utf-8")
        self.assertNotIn("[[", out)
        self.assertNotIn("<!-- SOURCES_LIST -->", out)
        self.assertIn("wavelengths [[sky]]".replace("[[sky]]", "[1]"), out)
        self.assertIn("1. Rayleigh scattering explained — NOAA — https://example.com/sky — 2026-01-02 — accessed 2026-12-22", out)
        self.assertIn("2. Archive law — قانون — Example Archive — https://example.com/law — undated (law of 1992) — accessed 2026-12-22", out)
        self.assertIn("   - academic (sky); §1 scattering", out)
        self.assertIn("confidence 'High (exclusion)' normalised to 'High'", r.stdout)
        self.assertIn("normalised to 'Medium'", r.stdout)

        sources = [json.loads(line) for line in (self.workspace / "sources.jsonl").read_text(encoding="utf-8").splitlines()]
        claims = [json.loads(line) for line in (self.workspace / "claims.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([s["id"] for s in sources], ["S1", "S2"])
        self.assertEqual(sources[1]["date"], "undated (law of 1992)")
        self.assertEqual(sources[1]["language"], "ar")
        self.assertEqual(sources[0]["accessed"], "2026-12-22")
        self.assertEqual([c["source_ids"] for c in claims], [["S1"], ["S1", "S2"]])
        self.assertEqual(claims[0]["confidence"], "High")
        self.assertEqual(claims[1]["confidence"], "Medium")
        self.assertIn("shorter wavelengths are scattered more", claims[0]["support_excerpt"])
        self.assertLessEqual(len(claims[0]["support_excerpt"].split()), 25)

        v_note = run_script(VALIDATOR, str(self.out))
        self.assertEqual(v_note.returncode, 0, v_note.stdout + v_note.stderr)
        v_run = run_script(VALIDATOR, "--run", str(self.workspace))
        self.assertEqual(v_run.returncode, 0, v_run.stdout + v_run.stderr)

    def test_unknown_key_fails_without_writing(self) -> None:
        self.write_inputs(draft=GOOD_DRAFT.replace("[[noaa]]", "[[missing]]"))
        r = self.build()
        self.assertEqual(r.returncode, 1)
        self.assertIn("not in the registry", r.stdout + r.stderr)
        self.assertFalse(self.out.exists())
        self.assertFalse((self.workspace / "sources.jsonl").exists())
        self.assertFalse((self.workspace / "claims.jsonl").exists())

    def test_long_quote_fails_without_writing(self) -> None:
        long_quote = " ".join(["w"] * 26)
        draft = GOOD_DRAFT.replace('§1: "shorter wavelengths are scattered more"', f'§1: "{long_quote}"')
        self.write_inputs(draft=draft)
        r = self.build()
        self.assertEqual(r.returncode, 1)
        self.assertIn("26 words (max 25)", r.stdout + r.stderr)
        self.assertFalse(self.out.exists())

    def test_bad_registry_date_fails_without_writing(self) -> None:
        registry = {**GOOD_REGISTRY, "noaa": {**GOOD_REGISTRY["noaa"], "date": "sometime in 1992"}}
        self.write_inputs(registry=registry)
        r = self.build()
        self.assertEqual(r.returncode, 1)
        self.assertIn("undated", r.stdout + r.stderr)
        self.assertFalse(self.out.exists())

    def test_missing_sources_placeholder_fails_without_writing(self) -> None:
        self.write_inputs(draft=GOOD_DRAFT.replace("<!-- SOURCES_LIST -->", ""))
        r = self.build()
        self.assertEqual(r.returncode, 1)
        self.assertIn("placeholder", r.stdout + r.stderr)
        self.assertFalse(self.out.exists())

    def test_registry_list_and_jsonl_formats(self) -> None:
        self.write_inputs()
        as_list = [dict(value, key=key) for key, value in GOOD_REGISTRY.items()]
        self.registry.write_text(json.dumps(as_list, ensure_ascii=False), encoding="utf-8")
        r = self.build()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        as_jsonl = "\n".join(json.dumps(row, ensure_ascii=False) for row in as_list) + "\n"
        self.registry = self.dir / "registry.jsonl"
        self.registry.write_text(as_jsonl, encoding="utf-8")
        r = self.build()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
