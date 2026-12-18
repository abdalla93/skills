#!/usr/bin/env python3
"""Offline golden harness for the poe2-build-planner skill.

Usage (from the repository root):
  python tools/golden/run_golden.py                 # run cases, diff against baseline
  python tools/golden/run_golden.py --update-baseline  # rewrite baseline snapshot

The harness builds deterministic synthetic fixtures, prepares derived fixtures by
running the extraction scripts once, runs every CLI mode offline (network fetches
are exercised through tools/golden/mock_fetch_runner.py), and snapshots stdout,
stderr, exit codes and all files produced in each case's working directory.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SKILL_DIR = REPO / "skills" / "poe2-build-planner"
SCRIPTS = SKILL_DIR / "scripts"
FIXTURES = HERE / ".work" / "fixtures"
LATEST = HERE / ".work" / "latest"
BASELINE = HERE / "baseline"
MOCK_RUNNER = HERE / "mock_fetch_runner.py"

sys.path.insert(0, str(HERE))
import fixtures as F  # noqa: E402

PYTHON = sys.executable
ENV = dict(os.environ)
ENV.update({
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONIOENCODING": "utf-8",
    "PYTHONHASHSEED": "0",
})


def run_script(script: str, args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    cmd = [PYTHON, "-B", str(SCRIPTS / script)] + args
    return subprocess.run(cmd, cwd=cwd, env=ENV, capture_output=True, text=True, encoding="utf-8", errors="replace")


def prepare_derived(fx: Path) -> None:
    """Run extraction scripts once to create realistic derived inputs for the composite cases."""
    derived = fx / "derived"
    derived.mkdir(parents=True, exist_ok=True)
    url_guide = F.URL_MAXROLL_GUIDE

    def must(script: str, args: list[str]) -> None:
        cp = run_script(script, args, fx)
        if cp.returncode != 0:
            raise RuntimeError(f"derived fixture step failed: {script} {args}\nstdout:\n{cp.stdout}\nstderr:\n{cp.stderr}")

    # Mobalytics default output
    moba_out = derived / "moba_clean" / "out" / "builds"
    must("make_mobalytics.py", [
        "--state", str(fx / "moba" / "state.json"), "--zip", str(fx / "moba" / "guide-builds.zip"),
        "--url", F.URL_MOBA, "--out", str(moba_out),
    ])
    shutil.copytree(moba_out, derived / "moba_enriched" / "out" / "builds")
    moba_enr = derived / "moba_enriched" / "out" / "builds"
    must("enrich_build_notes.py", [
        "--summary", str(moba_enr / "mobalytics_summary.json"),
        "--backup-dir", str(derived / "moba_enriched" / "backups"),
    ])

    # Maxroll guide output (same flags as the main guide case)
    max_out = derived / "maxroll_clean" / "out" / "builds"
    must("make_maxroll.py", [
        "--url", url_guide, "--out", str(max_out),
        "--builds-dir", str(fx / "maxroll" / "builds"),
        "--guide-html", str(fx / "maxroll" / "guide.html"),
        "--planner-html", str(fx / "maxroll" / "planner.html"),
        "--config", str(fx / "maxroll" / "maxroll-config.json"),
        "--gear-json", str(fx / "maxroll" / "gear-list.json"),
        "--gear-json", str(fx / "maxroll" / "gear-map.json"),
        "--name", "Plan Name", "--author", "Override Author", "--page-updated", "2026-12-17",
        "--prefix", "shadow-", "--suffix", "v2",
    ])
    shutil.copytree(max_out, derived / "maxroll_enriched" / "out" / "builds")
    max_enr = derived / "maxroll_enriched" / "out" / "builds"
    must("enrich_build_notes.py", [
        "--summary", str(max_enr / "maxroll_summary.json"),
        "--backup-dir", str(derived / "maxroll_enriched" / "backups"),
    ])

    # Modified Maxroll summary for maxroll_full_notes coverage
    summary = json.loads((max_out / "maxroll_summary.json").read_text(encoding="utf-8"))
    summary["planner_url"] = F.URL_MAXROLL_PLANNER
    for stage in summary.get("stages", []):
        if stage.get("code") == "01":
            stage["counts"].update({
                "total": 147, "main": 123, "weapon_set_1": 12, "weapon_set_2": 12,
                "weapon_set_3": 0, "ascendancy_nodes": 8, "regular_points": 139,
                "ascendancy_notables": ["Reaper's Touch", "Dark Fortune"],
            })
            stage.setdefault("anomalies", []).extend([
                {"type": "support_gem_not_in_bundled_db", "message": "Support gem id not in the bundled gem database: Metadata/Items/Gems/SupportGemBreakPosture."},
                {"type": "ascendancy_frontloaded", "message": "Front-loaded ascendancy flag message."},
                {"type": "missing_ascendancy", "message": "Missing ascendancy flag message."},
            ])
            stage["level_range"] = "1-15"
            stage["level_range_source"] = "explicit"
            stage["level_range_origin"] = "title"
            stage["level_note"] = "Explicit note for stage 01."
        if stage.get("code") == "02":
            if stage.get("inventory_slots"):
                stage["inventory_slots"][0]["level_interval"] = 25
    F.write_json(derived / "maxroll_full_notes_summary.json", summary)

    # poe.ninja output
    ninja_out = derived / "poeninja" / "out" / "builds"
    must("make_poeninja.py", [
        "--pob", str(fx / "pob" / "code.txt"), "--build", str(fx / "pob" / "poeninja.build"),
        "--url", F.URL_POENINJA, "--out", str(ninja_out), "--slug", "05-endgame-shaman",
        "--name", "Shred Shaman Endgame", "--author", "Tester via poe.ninja",
    ])
    ninja_summary = json.loads((ninja_out / "poeninja_summary.json").read_text(encoding="utf-8"))
    same = json.loads(json.dumps(ninja_summary))
    F.write_json(derived / "endgame_same.json", same)
    pivot = json.loads(json.dumps(ninja_summary))
    pivot["meta"]["ascendancy"] = "Oracle"
    pivot["meta"]["ascendancy_id"] = "Druid1"
    F.write_json(derived / "endgame_pivot.json", pivot)
    newclass = json.loads(json.dumps(ninja_summary))
    newclass["meta"]["ascendancy"] = "Assassin"
    newclass["meta"]["ascendancy_id"] = "Shadow1"
    newclass["meta"]["class"] = "Shadow"
    F.write_json(derived / "endgame_newclass.json", newclass)


def copy_fixture(rel: str, case_dir: Path) -> None:
    src = FIXTURES / rel
    dst = case_dir / "fixtures" / rel
    if src.is_dir():
        shutil.copytree(src, dst)
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def snapshot_case(case_name: str, case_dir: Path, out_root: Path, cmd_record: list[str],
                  cp: subprocess.CompletedProcess | None) -> None:
    dst = out_root / "cases" / case_name
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copytree(case_dir, dst / "work", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    F.write_json(dst / "cmd.json", {"cmd": cmd_record})
    if cp is not None:
        (dst / "exit_code.txt").write_text(f"{cp.returncode}\n", encoding="utf-8")
        (dst / "stdout.txt").write_text(cp.stdout, encoding="utf-8")
        (dst / "stderr.txt").write_text(cp.stderr, encoding="utf-8")


def case_defs() -> list[dict]:
    cases: list[dict] = []

    def add(name: str, script: str, args: list[str], copies: list[str], *, mock: bool = False) -> None:
        cases.append({"name": name, "script": script, "args": args, "copies": copies, "mock": mock})

    # ---------------- validate_build ----------------
    add("validate_files", "validate_build.py", [
        "fixtures/validate/valid.build", "fixtures/validate/warning.build",
        "fixtures/validate/invalid.build", "fixtures/validate/shape.build",
        "fixtures/validate/many_warnings.build",
    ], ["validate/valid.build", "validate/warning.build", "validate/invalid.build",
        "validate/shape.build", "validate/many_warnings.build"])
    add("validate_folder", "validate_build.py", ["fixtures/validate/folder"],
        ["validate/folder"])
    add("validate_glob_quiet", "validate_build.py", ["--quiet", "fixtures/validate/folder/*.build"],
        ["validate/folder"])
    add("validate_no_match", "validate_build.py", ["fixtures/validate/nope*.build"], [])

    # ---------------- pob_to_build ----------------
    add("pob_to_build_code", "pob_to_build.py", [
        "--pob", "fixtures/pob/code.txt", "--out", "out", "--slug", "01-endgame",
        "--name", "My Build", "--author", "Tester", "--link", "https://example.test/pob",
        "--description", "Custom description.",
    ], ["pob/code.txt"])
    add("pob_to_build_xml_defaults", "pob_to_build.py", [
        "--pob", "fixtures/pob/build.xml", "--out", "out",
    ], ["pob/build.xml"])
    add("pob_to_build_prefixed", "pob_to_build.py", [
        "--pob", "fixtures/pob/prefixed.txt", "--out", "out", "--slug", "prefixed",
    ], ["pob/prefixed.txt"])

    # ---------------- make_mobalytics ----------------
    moba_copies = ["moba/state.json", "moba/guide-builds.zip", "moba/zip-dir"]
    add("moba_default", "make_mobalytics.py", [
        "--state", "fixtures/moba/state.json", "--zip", "fixtures/moba/guide-builds.zip",
        "--url", F.URL_MOBA, "--out", "out/builds",
    ], moba_copies)
    add("moba_config_folder", "make_mobalytics.py", [
        "--state", "fixtures/moba/state_pob.json", "--zip", "fixtures/moba/zip-dir",
        "--url", F.URL_MOBA, "--out", "out/builds", "--prefix", "arctic", "--suffix", "oracle",
        "--config", "fixtures/moba/moba-config.json",
    ], moba_copies + ["moba/state_pob.json", "moba/moba-config.json"])
    add("moba_config_dict_order", "make_mobalytics.py", [
        "--state", "fixtures/moba/state.json", "--zip", "fixtures/moba/guide-builds.zip",
        "--url", F.URL_MOBA, "--out", "out/builds", "--config", "fixtures/moba/moba-config-dict.json",
    ], moba_copies + ["moba/moba-config-dict.json"])
    add("moba_no_document", "make_mobalytics.py", [
        "--state", "fixtures/moba/empty.json", "--zip", "fixtures/moba/guide-builds.zip",
        "--url", F.URL_MOBA, "--out", "out/builds",
    ], ["moba/empty.json", "moba/guide-builds.zip"])

    # ---------------- make_maxroll ----------------
    mr_base = [
        "maxroll/guide.html", "maxroll/planner.html", "maxroll/builds",
        "maxroll/gear-list.json", "maxroll/gear-map.json",
        "maxroll/maxroll-config.json", "maxroll/maxroll-config-dict.json", "mock-fetch.json",
    ]
    add("maxroll_planner_only", "make_maxroll.py", [
        "--url", F.URL_MAXROLL_PLANNER, "--out", "out/builds",
        "--planner-html", "fixtures/maxroll/planner.html",
        "--builds-dir", "fixtures/maxroll/builds",
        "--config", "fixtures/maxroll/maxroll-config-dict.json",
    ], mr_base)
    add("maxroll_guide_full", "make_maxroll.py", [
        "--url", F.URL_MAXROLL_GUIDE, "--out", "out/builds",
        "--builds-dir", "fixtures/maxroll/builds",
        "--guide-html", "fixtures/maxroll/guide.html",
        "--planner-html", "fixtures/maxroll/planner.html",
        "--config", "fixtures/maxroll/maxroll-config.json",
        "--gear-json", "fixtures/maxroll/gear-list.json",
        "--gear-json", "fixtures/maxroll/gear-map.json",
        "--name", "Plan Name", "--author", "Override Author", "--page-updated", "2026-12-17",
        "--prefix", "shadow-", "--suffix", "v2",
    ], mr_base)
    add("maxroll_inject_gear", "make_maxroll.py", [
        "--url", F.URL_MAXROLL_GUIDE, "--out", "out/builds",
        "--guide-html", "fixtures/maxroll/guide.html",
        "--planner-html", "fixtures/maxroll/planner.html",
        "--build", "fixtures/maxroll/builds/ZIGGYD - Leveling.build",
        "--build", "fixtures/maxroll/builds/ZIGGYD - Maps Lv 20-40.build",
        "--build", "fixtures/maxroll/builds/ZIGGYD - Endgame.build",
        "--gear-json", "fixtures/maxroll/gear-list.json",
        "--gear-json", "fixtures/maxroll/gear-map.json",
        "--inject-gear",
    ], mr_base)
    add("maxroll_fetch_mock", "make_maxroll.py", [
        "--url", F.URL_MAXROLL_GUIDE, "--out", "out/builds",
        "--builds-dir", "fixtures/maxroll/builds",
        "--config", "fixtures/maxroll/maxroll-config.json",
        "--gear-json", "fixtures/maxroll/gear-list.json",
        "--gear-json", "fixtures/maxroll/gear-map.json",
    ], mr_base, mock=True)
    add("maxroll_no_builds", "make_maxroll.py", [
        "--url", F.URL_MAXROLL_PLANNER, "--out", "out/builds",
        "--planner-html", "fixtures/maxroll/planner.html",
    ], mr_base)
    add("maxroll_no_planner_id", "make_maxroll.py", [
        "--url", F.URL_MAXROLL_GUIDE, "--out", "out/builds",
        "--guide-html", "fixtures/maxroll/no-planner.html",
        "--planner-html", "fixtures/maxroll/planner.html",
        "--builds-dir", "fixtures/maxroll/builds",
    ], mr_base + ["maxroll/no-planner.html"])

    # ---------------- make_poeninja ----------------
    ninja_copies = ["pob/code.txt", "pob/poeninja.build"]
    add("poeninja_with_build", "make_poeninja.py", [
        "--pob", "fixtures/pob/code.txt", "--build", "fixtures/pob/poeninja.build",
        "--url", F.URL_POENINJA, "--out", "out/builds", "--slug", "05-endgame-shaman",
        "--name", "Shred Shaman Endgame", "--author", "Tester via poe.ninja",
    ], ninja_copies)
    add("poeninja_no_build_defaults", "make_poeninja.py", [
        "--pob", "fixtures/pob/code.txt", "--url", F.URL_POENINJA, "--out", "out/builds",
    ], ["pob/code.txt"])

    # ---------------- enrich_build_notes ----------------
    add("enrich_auto_moba", "enrich_build_notes.py", [
        "--summary", "fixtures/derived/moba_clean/out/builds/mobalytics_summary.json",
        "--backup-dir", "backups",
    ], ["derived/moba_clean/out/builds"])
    add("enrich_config_outdir", "enrich_build_notes.py", [
        "--summary", "fixtures/derived/moba_clean/out/builds/mobalytics_summary.json",
        "--notes-config", "fixtures/notes/notes-config.json",
        "--out-dir", "enriched",
    ], ["derived/moba_clean/out/builds", "notes/notes-config.json"])
    add("enrich_dryrun_missing", "enrich_build_notes.py", [
        "--summary", "fixtures/enrich_missing/mobalytics_summary.json",
        "--builds-dir", "fixtures/derived/moba_clean/out/builds",
        "--notes-config", "fixtures/notes/notes-config.json",
        "--backup-dir", "backups", "--dry-run", "--no-update-summary",
    ], ["enrich_missing/mobalytics_summary.json", "derived/moba_clean/out/builds", "notes/notes-config.json"])
    add("enrich_auto_maxroll", "enrich_build_notes.py", [
        "--summary", "fixtures/derived/maxroll_clean/out/builds/maxroll_summary.json",
        "--backup-dir", "backups",
    ], ["derived/maxroll_clean/out/builds"])

    # ---------------- maxroll_full_notes ----------------
    fn_copies = [
        "derived/maxroll_full_notes_summary.json", "maxroll/guide.html", "maxroll/planner.html",
        "notes/full-notes-curated.json", "mock-fetch.json",
    ]
    add("full_notes_auto", "maxroll_full_notes.py", [
        "--summary", "fixtures/derived/maxroll_full_notes_summary.json",
        "--guide-html", "fixtures/maxroll/guide.html",
        "--planner-html", "fixtures/maxroll/planner.html",
        "--out", "notes-config.json",
    ], fn_copies)
    add("full_notes_curated", "maxroll_full_notes.py", [
        "--summary", "fixtures/derived/maxroll_full_notes_summary.json",
        "--guide-html", "fixtures/maxroll/guide.html",
        "--planner-html", "fixtures/maxroll/planner.html",
        "--config", "fixtures/notes/full-notes-curated.json",
        "--out", "notes-config.json",
    ], fn_copies)
    add("full_notes_fetch_mock", "maxroll_full_notes.py", [
        "--summary", "fixtures/derived/maxroll_full_notes_summary.json",
        "--out", "notes-config.json",
    ], fn_copies, mock=True)

    # ---------------- compose_plan ----------------
    add("compose_single_guide", "compose_plan.py", [
        "--guide", "fixtures/compose/summary_single.json", "--out", "out",
        "--builds-subdir", "builds/", "--filename", "step-by-step-plan.md",
    ], ["compose/summary_single.json"])
    add("compose_single_moba_alias", "compose_plan.py", [
        "--moba", "fixtures/compose/summary_single.json", "--out", "out",
        "--builds-subdir", "builds/", "--title", "Custom Plan Title",
        "--solvedexile-link", F.URL_SOLVEDEXILE, "--filename", "custom-plan.md",
    ], ["compose/summary_single.json"])
    add("compose_mini_fallback", "compose_plan.py", [
        "--guide", "fixtures/compose/summary_mini.json", "--out", "out",
    ], ["compose/summary_mini.json"])
    add("compose_parallel_same_route", "compose_plan.py", [
        "--guide", "fixtures/compose/summary_route_a.json",
        "--guide", "fixtures/compose/summary_route_b.json", "--out", "out",
        "--builds-subdir", "builds/",
    ], ["compose/summary_route_a.json", "compose/summary_route_b.json"])
    add("compose_multi_routes", "compose_plan.py", [
        "--guide", "fixtures/compose/summary_route_a.json",
        "--guide", "fixtures/compose/summary_alt_route.json", "--out", "out",
    ], ["compose/summary_route_a.json", "compose/summary_alt_route.json"])
    add("compose_guide_endgame_same", "compose_plan.py", [
        "--guide", "fixtures/compose/summary_single.json",
        "--endgame", "fixtures/derived/endgame_same.json", "--out", "out",
        "--builds-subdir", "builds/", "--solvedexile-link", F.URL_SOLVEDEXILE,
    ], ["compose/summary_single.json", "derived/endgame_same.json"])
    add("compose_guide_endgame_pivot", "compose_plan.py", [
        "--guide", "fixtures/compose/summary_single.json",
        "--endgame", "fixtures/derived/endgame_pivot.json", "--out", "out",
    ], ["compose/summary_single.json", "derived/endgame_pivot.json"])
    add("compose_guide_endgame_newclass", "compose_plan.py", [
        "--guide", "fixtures/compose/summary_single.json",
        "--endgame", "fixtures/derived/endgame_newclass.json", "--out", "out",
    ], ["compose/summary_single.json", "derived/endgame_newclass.json"])
    add("compose_enriched_moba", "compose_plan.py", [
        "--guide", "fixtures/derived/moba_enriched/out/builds/mobalytics_summary.json",
        "--out", "out",
    ], ["derived/moba_enriched/out/builds"])
    add("compose_enriched_maxroll", "compose_plan.py", [
        "--guide", "fixtures/derived/maxroll_enriched/out/builds/maxroll_summary.json",
        "--out", "out",
    ], ["derived/maxroll_enriched/out/builds"])
    return cases


def prepare_extra_fixtures(fx: Path) -> None:
    # Empty state for error path
    F.write_json(fx / "moba" / "empty.json", {})
    # Guide page without a planner link
    (fx / "maxroll" / "no-planner.html").write_text(
        "<html><head><title>No Planner Guide for Path of Exile 2 | Maxroll</title></head>"
        "<body><main><div id=\"main-article\"><h2>Introduction</h2><p>No planner link here.</p></div></main></body></html>",
        encoding="utf-8",
    )
    # Mock URL map (paths are relative to the case working directory)
    F.write_json(fx / "mock-fetch.json", {
        F.URL_MAXROLL_GUIDE: "fixtures/maxroll/guide.html",
        F.URL_MAXROLL_PLANNER: "fixtures/maxroll/planner.html",
    })
    # Summary with a missing build file and one valid stage for enrich warnings
    missing_dir = fx / "enrich_missing"
    missing_dir.mkdir(parents=True, exist_ok=True)
    summary = json.loads((fx / "derived" / "moba_clean" / "out" / "builds" / "mobalytics_summary.json").read_text(encoding="utf-8"))
    summary["stages"] = summary.get("stages", [])[:2]
    if len(summary["stages"]) >= 2:
        summary["stages"][1]["files"]["build"] = "missing-file.build"
    summary["stages"].append({"number": 99, "code": "MISSING", "title": "No File Stage", "files": {}})
    F.write_json(missing_dir / "mobalytics_summary.json", summary)


def tree_diff(a: Path, b: Path) -> list[str]:
    diffs: list[str] = []

    def rel_files(root: Path) -> dict[str, Path]:
        return {str(p.relative_to(root)): p for p in root.rglob("*") if p.is_file()}

    fa, fb = rel_files(a), rel_files(b)
    for name in sorted(set(fa) | set(fb)):
        if name not in fa:
            diffs.append(f"added in current: {name}")
            continue
        if name not in fb:
            diffs.append(f"missing in current: {name}")
            continue
        da, db = fa[name].read_bytes(), fb[name].read_bytes()
        if da != db:
            diffs.append(f"changed: {name}")
    return diffs


def main() -> int:
    ap = argparse.ArgumentParser(description="Run poe2-build-planner golden cases")
    ap.add_argument("--update-baseline", action="store_true")
    ap.add_argument("--case", default=None, help="run only one case (debug; not for baseline updates)")
    args = ap.parse_args()

    if FIXTURES.exists():
        shutil.rmtree(FIXTURES)
    print("building fixtures...", flush=True)
    F.build_all(FIXTURES)
    print("preparing derived fixtures...", flush=True)
    prepare_derived(FIXTURES)
    print("preparing extra fixtures...", flush=True)
    prepare_extra_fixtures(FIXTURES)

    if LATEST.exists():
        shutil.rmtree(LATEST)
    LATEST.mkdir(parents=True, exist_ok=True)
    F.write_json(LATEST / "manifest.json", {"cases": []})
    manifest_cases = []

    cases = case_defs()
    if args.case:
        cases = [c for c in cases if c["name"] == args.case]
        if not cases:
            print(f"unknown case: {args.case}", file=sys.stderr)
            return 2

    for c in cases:
        print(f"case {c['name']}...", flush=True)
        case_dir = HERE / ".work" / "cases" / c["name"]
        if case_dir.exists():
            shutil.rmtree(case_dir)
        case_dir.mkdir(parents=True, exist_ok=True)
        for rel in c["copies"]:
            copy_fixture(rel, case_dir)
        # Enrich-missing summary is already in fixtures root; nothing else to copy.
        script = c["script"]
        if c["mock"]:
            run_args = [str(FIXTURES / "mock-fetch.json"), str(SCRIPTS / script)] + c["args"]
            cmd_record = ["python", "-B", "mock_fetch_runner.py", "fixtures/mock-fetch.json", f"scripts/{script}"] + c["args"]
            cp = subprocess.run([PYTHON, "-B", str(MOCK_RUNNER)] + run_args, cwd=case_dir, env=ENV,
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
        else:
            cp = run_script(script, c["args"], case_dir)
            cmd_record = ["python", "-B", f"scripts/{script}"] + c["args"]
        snapshot_case(c["name"], case_dir, LATEST, cmd_record, cp)
        manifest_cases.append({"name": c["name"], "cmd": cmd_record, "exit": cp.returncode})

    F.write_json(LATEST / "manifest.json", {"cases": manifest_cases})

    if args.update_baseline:
        if args.case:
            print("--update-baseline cannot be combined with --case", file=sys.stderr)
            return 2
        if BASELINE.exists():
            shutil.rmtree(BASELINE)
        shutil.copytree(LATEST, BASELINE)
        print(f"baseline updated: {len(cases)} cases")
        for entry in manifest_cases:
            print(f"  {entry['name']}: exit {entry['exit']}")
        return 0

    if not BASELINE.exists():
        print("no baseline yet; run with --update-baseline", file=sys.stderr)
        return 2
    diffs = tree_diff(LATEST, BASELINE)
    if diffs:
        print(f"GOLDEN DIFF: {len(diffs)} difference(s)")
        for d in diffs[:200]:
            print("  " + d)
        return 1
    print(f"GOLDEN OK: {len(cases)} case(s) byte-identical to baseline")
    return 0


if __name__ == "__main__":
    sys.exit(main())
