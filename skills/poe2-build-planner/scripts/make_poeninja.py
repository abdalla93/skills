#!/usr/bin/env python3
"""Build a clean endgame .build file from a poe.ninja character:
- PoB2 code (Copy / 'Import Code for Path of Building' field) -> full stats, passives, skills, gear
- poe.ninja Build Planner .build -> passives + skills (no items)
Merges gear hints from the PoB2 export, strips non-tree QuestFlag passives and canonicalises slots.

Usage:
  python make_poeninja.py --pob pob.txt --build poeninja.build --url <character url> --out <dir> --slug 05-endgame-shaman
"""
from __future__ import annotations
import argparse, copy, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poe2lib as L


def passive_display(p, gd):
    info = gd.node_info(p)
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pob", required=True, help="file containing the raw poe.ninja PoB2 code")
    ap.add_argument("--build", default=None, help="poe.ninja Build Planner export (.build JSON); optional")
    ap.add_argument("--url", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--slug", default="05-endgame-shaman")
    ap.add_argument("--name", default="Shred Shaman Endgame")
    ap.add_argument("--author", default=None)
    args = ap.parse_args()

    gd = L.game_data()
    outdir = Path(args.out); outdir.mkdir(parents=True, exist_ok=True)
    code = L.read_text(args.pob).strip()
    xml = L.decode_pob(code)
    parsed = L.parse_pob_xml(xml)
    stats = L.pob_summary(parsed)
    b = parsed["build"]
    asc_id = L.ascendancy_id_from_pob(parsed, gd)
    asc = gd.asc_by_id.get(asc_id, {})

    # Base .build: use the poe.ninja Build Planner export if supplied, else derive everything from PoB.
    source_build = json.loads(L.read_text(args.build)) if args.build else None
    if source_build:
        base_passives = source_build.get("passives") or []
        base_skills = source_build.get("skills") or []
    else:
        derived, _ = L.build_from_pob(parsed, gd)
        base_passives, base_skills = derived["passives"], derived["skills"]

    passives_clean, dropped = L.clean_passives(base_passives, gd, drop_unknown=True)
    dropped_ids = [d.get("id") if isinstance(d, dict) else str(d) for d in dropped]

    # Skills: keep the Build Planner skill list (it includes weapon-granted actives), but enrich with PoB gem levels/quality.
    pob_gem_by_active = {}
    ss = L.active_skill_set(parsed) or {"groups": []}
    for grp in ss.get("groups", []):
        gems = grp.get("gems", [])
        if not gems:
            continue
        g0 = gems[0]
        pob_gem_by_active[g0.get("gemId")] = [dict(g) for g in gems]
    skills_clean = []
    for s in base_skills:
        if isinstance(s, str):
            s = {"id": s}
        if not isinstance(s, dict):
            continue
        entry = {"id": s["id"]}
        if s.get("level_interval"):
            entry["level_interval"] = s["level_interval"]
        sups = []
        for sp in s.get("support_skills") or []:
            sid = sp if isinstance(sp, str) else sp.get("id")
            if sid:
                sups.append({"id": sid})
        if sups:
            entry["support_skills"] = sups
        if s.get("additional_text"):
            entry["additional_text"] = s["additional_text"]
        skills_clean.append(entry)

    # Items from the PoB export (poe.ninja's Build Planner .build has none).
    items_build, rep = L.build_from_pob(parsed, gd, name=args.name)
    inventory = L.normalise_inventory_slots(items_build.get("inventory_slots") or [])

    # Build final object
    author = args.author or f"{b.get('className', 'Character')} player via poe.ninja"
    name = args.name
    desc = (f"Endgame target - Level {b.get('level')} {asc.get('name') or b.get('ascendClassName')} snapshot from poe.ninja. "
            f"Gear hints merged from the PoB2 export. Removed {len(dropped_ids)} non-tree entries from the poe.ninja Build Planner passives. "
            f"Import {args.slug}.pob.txt in SolvedExile/PoB2 for full stats and config.")
    out = {
        "name": name,
        "author": author,
        "link": args.url,
        "description": desc,
        "ascendancy": asc_id or "",
        "passives": passives_clean,
        "skills": skills_clean,
        "inventory_slots": inventory,
    }
    val = L.validate_build(out, gd)
    (outdir / f"{args.slug}.build").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / f"{args.slug}.pob.txt").write_text(code, encoding="utf-8")

    # ---- rich summary for the plan ----
    def grouped(passives):
        g = {None: [], 1: [], 2: []}
        for p in passives:
            info = gd.node_info(p)
            g.setdefault(info.get("weapon_set"), []).append(info)
        return {"main": g[None], "weapon_set_1": g[1], "weapon_set_2": g[2]}

    passives_dec = grouped(passives_clean)
    source_passives_dec = grouped([p for p in base_passives if isinstance(p, str) or (p.get("id") and not p["id"].startswith("QuestFlag") and p["id"] in gd.nodes_by_id)])

    skills_dec = []
    for s in skills_clean:
        gm = gd.gem(s["id"])
        pob_gems = pob_gem_by_active.get(s["id"], [])
        lvl = next((g.get("level") for g in pob_gems if g.get("gemId") == s["id"]), None)
        qual = next((g.get("quality") for g in pob_gems if g.get("gemId") == s["id"]), None)
        skills_dec.append({
            "id": s["id"], "name": gm.get("name", s["id"]), "level": lvl, "quality": qual,
            "supports": [{"id": sp["id"], "name": gd.gem(sp["id"]).get("name", sp["id"])} for sp in s.get("support_skills") or []],
        })

    # Gear detail using parsed PoB items and active item set
    iset = L.active_item_set(parsed)
    gear = []
    for slot in (iset or {}).get("slots", []):
        iid = slot.get("itemId")
        if not iid or iid == "0" or iid not in parsed.get("items", {}):
            continue
        info = L.parse_pob_item_text(parsed["items"][iid])
        gear.append({"slot": slot.get("name"), "rarity": info["rarity"].lower(), "name": info["name"], "base": info["base"], "level_req": info["level_req"], "mods": info["mods"], "runes": info["runes"]})

    # notable / keystone lists (base tree, excluding ascendancy)
    def highlights(arr):
        return {
            "ascendancy": [x for x in arr if x.get("ascendancy")],
            "notables": [x for x in arr if x.get("notable") and not x.get("ascendancy")],
            "keystones": [x for x in arr if x.get("keystone")],
        }

    source_counts = {
        "raw_passives": len(base_passives or []),
        "raw_weapon_set_1": sum(1 for p in base_passives or [] if isinstance(p, dict) and p.get("weapon_set") == 1),
        "raw_weapon_set_2": sum(1 for p in base_passives or [] if isinstance(p, dict) and p.get("weapon_set") == 2),
        "removed_non_tree": len(dropped_ids),
        "clean_total": len(passives_clean),
        "clean_main": len(passives_dec["main"]),
        "clean_weapon_set_1": len(passives_dec["weapon_set_1"]),
        "clean_weapon_set_2": len(passives_dec["weapon_set_2"]),
        "clean_ascendancy_nodes": sum(1 for x in passives_dec["main"] if x.get("ascendancy")),
        "pob_spec_main_nodes": len(L.active_spec(parsed).get("nodes", [])) if L.active_spec(parsed) else 0,
        "pob_spec_ws1": len(L.active_spec(parsed).get("weapon_set_1", [])) if L.active_spec(parsed) else 0,
        "pob_spec_ws2": len(L.active_spec(parsed).get("weapon_set_2", [])) if L.active_spec(parsed) else 0,
    }

    summary = {
        "source": "poe.ninja", "url": args.url,
        "meta": {
            "name": name, "author": author, "level": int(b.get("level") or 0), "class": b.get("className"), "ascendancy": asc.get("name") or b.get("ascendClassName"), "ascendancy_id": asc_id,
            "stats": stats.get("stats", {}), "pob_build": stats.get("build"), "tree_version": stats.get("tree_version"),
        },
        "files": {"build": f"{args.slug}.build", "pob_txt": f"{args.slug}.pob.txt"},
        "source_counts": source_counts, "removed_passive_ids": dropped_ids, "validation": val,
        "passives": passives_dec, "highlights": highlights(passives_dec["main"]),
        "weapon_set_1_highlights": highlights(passives_dec["weapon_set_1"]),
        "weapon_set_2_highlights": highlights(passives_dec["weapon_set_2"]),
        "skills": skills_dec, "gear": gear, "inventory_slots": inventory, "pob_item_warnings": rep.get("warnings", []),
    }
    L.write_json(outdir / "poeninja_summary.json", summary)
    print(f"endgame: {name} | Lv {b.get('level')} {asc.get('name')} | clean passives {len(passives_clean)} ({len(passives_dec['main'])} main incl. {source_counts['clean_ascendancy_nodes']} asc + {len(passives_dec['weapon_set_1'])} WS1 + {len(passives_dec['weapon_set_2'])} WS2) | removed {len(dropped_ids)} | skills {len(skills_clean)} | gear hints {len(inventory)} | validation {len(val['errors'])} err / {len(val['warnings'])} warn")
    if val["errors"] or val["warnings"]:
        print(val, file=sys.stderr)


if __name__ == "__main__":
    main()
