#!/usr/bin/env python3
"""Small stdlib-only linter used because ruff/pyflakes are unavailable offline.

Reports unused imports, lines longer than 100 columns, trailing whitespace and tabs.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path


def check_file(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=str(path))
    imported: list[tuple[str, int]] = []
    used_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.split(".")[0]
                imported.append((name, node.lineno))
        elif isinstance(node, ast.ImportFrom):
            if node.module == "__future__":
                continue
            for alias in node.names:
                name = alias.asname or alias.name
                imported.append((name, node.lineno))
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used_names.add(node.id)
    unused = [{"name": name, "line": line} for name, line in imported if name not in used_names]
    lines = text.splitlines()
    long_lines = [i + 1 for i, ln in enumerate(lines) if len(ln) > 100]
    trailing = [i + 1 for i, ln in enumerate(lines) if ln != ln.rstrip(" \t")]
    tabs = [i + 1 for i, ln in enumerate(lines) if "\t" in ln]
    return {
        "file": path.name,
        "unused_imports": unused,
        "long_lines": long_lines,
        "trailing_whitespace": trailing,
        "tab_lines": tabs,
        "unused_import_count": len(unused),
        "long_line_count": len(long_lines),
        "trailing_whitespace_count": len(trailing),
        "tab_count": len(tabs),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("scripts_dir")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    scripts_dir = Path(args.scripts_dir)
    results = [check_file(p) for p in sorted(scripts_dir.glob("*.py"))]
    totals = {
        "unused_import_count": sum(r["unused_import_count"] for r in results),
        "long_line_count": sum(r["long_line_count"] for r in results),
        "trailing_whitespace_count": sum(r["trailing_whitespace_count"] for r in results),
        "tab_count": sum(r["tab_count"] for r in results),
    }
    out = {"results": results, "totals": totals}
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    if not args.quiet:
        for r in results:
            print(f"{r['file']}: unused_imports={r['unused_import_count']} long_lines={r['long_line_count']} "
                  f"trailing_ws={r['trailing_whitespace_count']} tabs={r['tab_count']}")
            for u in r["unused_imports"]:
                print(f"  unused import {u['name']} (line {u['line']})")
        print("TOTAL", json.dumps(totals, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
