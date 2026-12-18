#!/usr/bin/env python3
"""Generic Path of Building 2 (PoB2) -> .build converter (fallback for PoB-only inputs).

Input can be a raw PoB2 export code or decoded <PathOfBuilding2> XML.
Outputs:
  <out>/<slug>.build      - cleaned .build file (inventory hints merged from PoB items)
  <out>/<slug>.pob.txt    - the PoB2 code (durable SolvedExile/PoB2 input)
  <out>/pob_summary.json  - parsed summary for later planning

Usage:
  python pob_to_build.py --pob code.txt --out <dir> --slug my-build --name "My Build" --link <source url>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poe2lib as L

DEFAULT_SLUG: str = "pob-build"
DEFAULT_AUTHOR: str = "Unknown"
DEFAULT_DESCRIPTION: str = (
    "Generated from a Path of Building 2 export. Open the companion .pob.txt in "
    "SolvedExile/PoB2 for full stats and config."
)


def main() -> None:
    """Convert one PoB2 code/XML input into .build, .pob.txt and pob_summary.json."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--pob", required=True, help="file with raw PoB2 code or XML")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--slug", default=DEFAULT_SLUG, help=f"output filename stem (default: {DEFAULT_SLUG})")
    ap.add_argument("--name", default=None, help="build name override")
    ap.add_argument("--author", default=None, help="author override")
    ap.add_argument("--link", default=None, help="source link recorded in the .build")
    ap.add_argument("--description", default=None, help="description override")
    args = ap.parse_args()

    gd = L.game_data()
    raw = L.read_text(args.pob).strip()
    if raw.startswith("<"):
        xml, code = raw, L.encode_pob(raw)
    else:
        xml, code = L.decode_pob(raw), "".join(raw.split())
    parsed = L.parse_pob_xml(xml)
    build, report = L.build_from_pob(
        parsed, gd, name=args.name, author=args.author, link=args.link, description=args.description,
    )
    if not build.get("author"):
        build["author"] = DEFAULT_AUTHOR
    if not build.get("description"):
        build["description"] = DEFAULT_DESCRIPTION
    build["inventory_slots"] = L.normalise_inventory_slots(build.get("inventory_slots") or [])
    val = L.validate_build(build, gd)
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / f"{args.slug}.build").write_text(
        json.dumps(build, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    (outdir / f"{args.slug}.pob.txt").write_text(code, encoding="utf-8")
    summary = {
        "source": "pob2",
        "url": args.link,
        "meta": {"name": build["name"], "author": build.get("author"), **L.pob_summary(parsed)},
        "files": {"build": f"{args.slug}.build", "pob_txt": f"{args.slug}.pob.txt"},
        "counts": {
            "passives": len(build.get("passives") or []),
            "skills": len(build.get("skills") or []),
            "inventory_slots": len(build.get("inventory_slots") or []),
        },
        "validation": val,
        "warnings": report.get("warnings", []),
    }
    L.write_json(outdir / "pob_summary.json", summary)
    print(
        f"{args.slug}: passives={summary['counts']['passives']} skills={summary['counts']['skills']} "
        f"inventory={summary['counts']['inventory_slots']} | validation "
        f"{len(val['errors'])} err / {len(val['warnings'])} warn"
    )
    if val["errors"]:
        print(val["errors"], file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
