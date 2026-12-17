#!/usr/bin/env python3
"""Validate one or more .build JSON files against the PoE2 Build Planner v1 shape (with 1.0 data checks).

Accepts file paths, directories (all *.build inside), or glob patterns (quoted "*.build" on Windows).
"""
from __future__ import annotations
import argparse, glob, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poe2lib as L


def expand_inputs(items):
    files = []
    for raw in items:
        p = Path(raw)
        if p.is_dir():
            matches = sorted(p.glob("*.build"))
        elif any(ch in raw for ch in "*?["):
            matches = [Path(x) for x in sorted(glob.glob(raw))]
        else:
            matches = [p]
        for m in matches:
            if m not in files:
                files.append(m)
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", help=".build files, folders, or glob patterns")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    gd = L.game_data()
    files = expand_inputs(args.files)
    if not files:
        print("FAIL: no .build files matched the given arguments")
        sys.exit(1)
    bad = 0
    for p in files:
        try:
            build = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception as e:
            print(f"FAIL {p}: invalid JSON: {e}")
            bad += 1
            continue
        res = L.validate_build(build, gd)
        passes = sum(1 for e in res["errors"]) == 0
        print(f"{'PASS' if passes else 'FAIL'} {p.name}: passives={len(build.get('passives') or [])} skills={len(build.get('skills') or [])} inventory={len(build.get('inventory_slots') or [])} | errors={len(res['errors'])} warnings={len(res['warnings'])}")
        if not args.quiet:
            for e in res["errors"]:
                print("   ERROR:", e)
            for w in res["warnings"][:20]:
                print("   warn :", w)
            if len(res["warnings"]) > 20:
                print(f"   ... {len(res['warnings']) - 20} more warnings")
        if not passes:
            bad += 1
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
