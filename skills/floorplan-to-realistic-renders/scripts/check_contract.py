#!/usr/bin/env python3
"""JSON contract / semantic lint for the floorplan-to-realistic-renders skill.

Usage:
  python check_contract.py plan_spec.json [furniture_plan.json] [--out qa_contract.json] [--registry-extension ext.json ...]

Checks (no Blender / no rendering required):
  * right-handed coordinate metadata
  * wall pieces pairwise non-overlapping; union area == sum of piece areas
  * openings inside declared wall piece (or declared wall_group) with matching width
  * rooms pairwise disjoint; enclosure & furnishing_policy fields valid
  * category/room matrix, bed-like signature only in bedrooms, outdoor registry only in open_sky
  * approvals for added records + decor_registry; plan_furniture purity; proposed-only not rendered
  * source-empty policy consistency
  * registry extensions used (explicitly reported)

Registry extensions (additive only; defaults can never be removed):
  * JSON file passed with --registry-extension (repeatable), or
  * "registry_extensions" object in furniture_plan.json or plan_spec.json
  Format: {"category": ["room_type", ...]} or {"category": {"rooms": ["room_type", ...], "reason": "why"}}.
  Common variants (dining_table_4/6, under_counter_fridge, extractor_hood) are built in.
Exit code 0 = PASS, 1 = FAIL, 2 = usage/extension error.
"""
from __future__ import annotations
import argparse, json, math, re, sys
from pathlib import Path

try:
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
except Exception as e:  # pragma: no cover
    print("check_contract requires shapely:", e); sys.exit(2)

# category -> allowed room.type values. Extend through registry changes, not free-text categories.
REGISTRY = {
    "bed": {"bedroom"}, "nightstand": {"bedroom"}, "wardrobe": {"bedroom", "dressing"},
    "wardrobe_media_unit": {"bedroom"}, "media_console_tv": {"bedroom", "living_dining"},
    "rug": {"bedroom", "living_dining", "dressing", "circulation", "entrance_lobby"},
    "sofa_3seat": {"living_dining"}, "armchair": {"living_dining"}, "coffee_table": {"living_dining"},
    "side_table": {"living_dining"}, "dining_table_8": {"living_dining"}, "dining_table_6": {"living_dining"},
    "dining_table_4": {"living_dining"}, "dining_chair": {"living_dining"},
    "doormat": {"living_dining", "entrance_lobby"}, "table_lamp": {"living_dining", "bedroom"},
    "open_wardrobe_shelving": {"dressing"}, "mirror": {"bathroom", "dressing", "entrance_lobby"},
    "shoe_cabinet_bench": {"entrance_lobby"}, "upper_cabinets": {"kitchen"},
    "base_cabinets_counter": {"kitchen"}, "sink": {"kitchen"}, "hob": {"kitchen"}, "tall_unit_fridge": {"kitchen"},
    "under_counter_fridge": {"kitchen"}, "extractor_hood": {"kitchen"},
    "vanity_basin": {"bathroom"}, "wc": {"bathroom"}, "shower": {"bathroom"},
    "planter_box": {"terrace", "balcony", "courtyard"}, "planter_pot": {"terrace", "balcony", "courtyard"},
    "outdoor_side_table": {"terrace", "balcony", "courtyard"}, "outdoor_bistro_table": {"terrace", "balcony", "courtyard"},
    "outdoor_bistro_chair": {"terrace", "balcony", "courtyard"},
}
OUTDOOR_CATS = {"planter_box", "planter_pot", "outdoor_side_table", "outdoor_bistro_table", "outdoor_bistro_chair"}
LOBBY_ADDED_CATS = {"shoe_cabinet_bench", "mirror", "doormat"}
BED_RE = re.compile(r"(^|[_\s-])(bed|daybed|bunk|crib|mattress|headboard|bedding|duvet|pillow_stack|throw_stack)([_\s-]|$)", re.I)
VALID_ENCLOSURE = {"enclosed", "open_sky", "void"}
VALID_POLICY = {"source_furnished", "opt_in", "keep_empty"}


def rect_of(it):
    if it.get("rect_m") is not None:
        return it["rect_m"]
    if it.get("center_m") is not None:
        cx, cy = it["center_m"]
        if "radius_m" in it:
            r = it["radius_m"]; return [cx - r, cy - r, cx + r, cy + r]
        w = it.get("width_m", 0.4); d = it.get("depth_m", 0.5)
        return [cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2]
    return None


def _normalize_one_extension(raw, source):
    """Return [{category, rooms:[...], reason, source}] from an extension mapping."""
    if raw is None:
        return []
    if not isinstance(raw, dict):
        raise ValueError(f"registry_extensions from {source} must be a JSON object mapping category -> room types")
    out = []
    for cat, val in raw.items():
        if not isinstance(cat, str) or not cat.strip():
            raise ValueError(f"registry extension from {source} has an empty/invalid category key")
        reason = ""
        if isinstance(val, list):
            rooms = val
        elif isinstance(val, dict):
            rooms = val.get("rooms", val.get("room_types", val.get("allowed_room_types")))
            reason = str(val.get("reason", ""))
            if rooms is None:
                raise ValueError(f"registry extension '{cat}' from {source} needs 'rooms' (list of room types)")
        else:
            raise ValueError(f"registry extension '{cat}' from {source} must be a list or {{rooms:[...], reason}}")
        if not isinstance(rooms, list) or not rooms or not all(isinstance(r, str) and r.strip() for r in rooms):
            raise ValueError(f"registry extension '{cat}' from {source} needs a non-empty list of room-type strings")
        out.append({"category": cat.strip(), "rooms": sorted({r.strip() for r in rooms}), "reason": reason, "source": source})
    return out


def collect_registry_extensions(spec, furniture, extra_extensions=None):
    """Merge additive registry extensions from spec, furniture doc and CLI files."""
    entries = []
    for obj, label in ((spec or {}, "plan_spec.json"), (furniture or {}, "furniture_plan.json")):
        raw = obj.get("registry_extensions") if isinstance(obj, dict) else None
        entries += _normalize_one_extension(raw, label)
    for extra in (extra_extensions or []):
        if isinstance(extra, dict) and "extensions" in extra and "source" in extra:
            entries += _normalize_one_extension(extra["extensions"], str(extra["source"]))
        else:
            entries += _normalize_one_extension(extra, "cli/registry-extension")
    registry = {k: set(v) for k, v in REGISTRY.items()}
    applied, by_cat = [], {}
    for e in entries:
        cat = e["category"]
        before = set(registry.get(cat, set()))
        added = sorted(set(e["rooms"]) - before)
        registry.setdefault(cat, set()).update(e["rooms"])
        rec = {"category": cat, "rooms": e["rooms"], "added_room_types": added,
               "is_new_category": cat not in REGISTRY, "reason": e["reason"], "source": e["source"]}
        applied.append(rec)
        by_cat[cat] = rec
    return registry, applied, by_cat


def check(spec, furniture=None, extra_extensions=None):
    issues, checks = [], {}
    registry, extensions_applied, extensions_by_cat = collect_registry_extensions(spec, furniture, extra_extensions)
    def add(name, ok, details=""):
        checks[name] = {"pass": bool(ok), "details": details}
        if not ok:
            issues.append(f"{name}: {details}")

    # 1 coordinate metadata
    cs = (spec.get("meta") or {}).get("coordinate_system") or {}
    coord_ok = cs.get("handedness") == "right-handed" and "east" in str(cs.get("x", "")).lower() and "north" in str(cs.get("y", "")).lower()
    add("coordinate_contract", coord_ok, cs if not coord_ok else "right-handed X east / Y north / Z up")

    rooms = {r["id"]: r for r in spec.get("rooms", [])}
    # 2 rooms
    rbad = []
    for rid, a in rooms.items():
        try: pa = Polygon(a["polygon"])
        except Exception as e: rbad.append((rid, f"bad polygon: {e}")); continue
        if a.get("enclosure") not in VALID_ENCLOSURE: rbad.append((rid, "missing/invalid enclosure"))
        if a.get("furnishing_policy") not in VALID_POLICY: rbad.append((rid, "missing/invalid furnishing_policy"))
        if not pa.is_valid or pa.area <= 1e-6: rbad.append((rid, "invalid/zero polygon"))
        for rid2, b in rooms.items():
            if rid2 <= rid: continue
            if pa.intersection(Polygon(b["polygon"])).area > 1e-6:
                rbad.append((rid, f"overlaps room {rid2}"))
    add("rooms_disjoint_and_declared", not rbad, rbad[:8] if rbad else f"{len(rooms)} rooms")

    # 3 walls non-overlap / union
    walls = spec.get("walls", [])
    wall_boxes = {w["id"]: box(*w["rect_m"]) for w in walls}
    wov = []
    for i, a in enumerate(walls):
        for b in walls[i + 1:]:
            inter = wall_boxes[a["id"]].intersection(wall_boxes[b["id"]])
            if inter.area > 1e-9: wov.append((a["id"], b["id"], round(inter.area, 6)))
    wsum = sum(g.area for g in wall_boxes.values()); wunion = unary_union(list(wall_boxes.values())).area if wall_boxes else 0.0
    wok = bool(walls) and not wov and abs(wsum - wunion) <= 1e-6
    add("walls_non_overlap_union", wok, {"pieces": len(walls), "overlap_pairs": wov[:8], "sum_m2": round(wsum, 4), "union_m2": round(wunion, 4)})

    # 4 openings
    obad = []
    walls_by_id = {w["id"]: w for w in walls}
    for o in spec.get("openings", []):
        a, b = o.get("a"), o.get("b")
        if a is None or b is None or not (b > a): obad.append((o.get("id"), "a<b required in world coords")); continue
        if abs((b - a) - o.get("width_m", -1)) > 1e-5: obad.append((o.get("id"), "width mismatch")); continue
        w = walls_by_id.get(o.get("wall"))
        if w is None:
            # Logical door gap flanked by pieces declared in `wall_group` (e.g., a door between two wall runs).
            grp = [walls_by_id[i] for i in o.get("wall_group", []) if i in walls_by_id]
            flank_ok = False
            if len(grp) >= 2:
                if o.get("along_axis") == "y":
                    x_lo = max(min(g["rect_m"][0], g["rect_m"][2]) for g in grp)
                    x_hi = min(max(g["rect_m"][0], g["rect_m"][2]) for g in grp)
                    ivs = [(min(g["rect_m"][1], g["rect_m"][3]), max(g["rect_m"][1], g["rect_m"][3])) for g in grp]
                    aligned = x_hi - x_lo > 1e-6
                else:
                    y_lo = max(min(g["rect_m"][1], g["rect_m"][3]) for g in grp)
                    y_hi = min(max(g["rect_m"][1], g["rect_m"][3]) for g in grp)
                    ivs = [(min(g["rect_m"][0], g["rect_m"][2]), max(g["rect_m"][0], g["rect_m"][2])) for g in grp]
                    aligned = y_hi - y_lo > 1e-6
                no_overlap = all(not (p < b - 1e-6 and q > a + 1e-6) for p, q in ivs)
                flanks = any(abs(q - a) <= 1e-6 for p, q in ivs) and any(abs(p - b) <= 1e-6 for p, q in ivs)
                flank_ok = aligned and no_overlap and flanks
            if flank_ok:
                continue
            obad.append((o.get("id"), "wall piece/group not found")); continue
        x0, y0, x1, y1 = w["rect_m"]
        if o.get("along_axis") == "x":
            ok = o["a"] >= x0 - 1e-6 and o["b"] <= x1 + 1e-6
        elif o.get("along_axis") == "y":
            ok = o["a"] >= min(y0, y1) - 1e-6 and o["b"] <= max(y0, y1) + 1e-6
        else:
            ok = False
        if not ok: obad.append((o.get("id"), f"outside wall {w['id']}"))
    add("openings_in_walls", not obad, obad[:8] if obad else f"{len(spec.get('openings', []))} openings")

    # 5 item geometry / matrix / approvals / source-empty
    items = []
    for key in ("fixtures", "plan_furniture", "added_furniture"):
        for it in spec.get(key, []) or []: items.append((key, it))
    fdoc = furniture or {}
    if fdoc:
        # consistency between spec and furniture schedule if both provided
        for key in ("fixtures", "plan_furniture", "added_furniture"):
            si = [(i.get("id"), i.get("room"), i.get("category")) for i in spec.get(key, []) or []]
            fi = [(i.get("id"), i.get("room"), i.get("category")) for i in fdoc.get(key, []) or []]
            if si != fi:
                issues.append(f"furniture_plan {key} differs from plan_spec")
                checks["schedule_matches_spec"] = {"pass": False, "details": key}
                break
        else:
            checks["schedule_matches_spec"] = {"pass": True, "details": "fixtures/plan_furniture/added_furniture IDs/rooms/categories match spec"}

    contain_bad, matrix_bad, bed_bad, outdoor_bad, unknown_cat = [], [], [], [], []
    for key, it in items:
        rid = it.get("room"); cat = it.get("category", ""); rtype = (rooms.get(rid) or {}).get("type"); enc = (rooms.get(rid) or {}).get("enclosure")
        rg = rect_of(it)
        if rid not in rooms: contain_bad.append((it.get("id"), "unknown room")); continue
        if rg is not None and key not in ("decor",):
            g = box(*rg); rp = Polygon(rooms[rid]["polygon"])
            if not rp.buffer(0.003).contains(g): contain_bad.append((it.get("id"), f"outside room {rid}", round(g.difference(rp).area, 4)))
        sig = f"{it.get('id', '')} {cat}"
        if (BED_RE.search(sig) or "daybed" in sig.lower()) and rtype != "bedroom":
            bed_bad.append((it.get("id"), cat, rid))
        if cat not in registry:
            unknown_cat.append((it.get("id"), cat))
            matrix_bad.append((it.get("id"), cat, "category not in registry (add via registry_extensions)"))
        elif rtype not in registry[cat]:
            matrix_bad.append((it.get("id"), cat, f"not allowed in room type {rtype} ({rid})"))
        if cat in OUTDOOR_CATS and enc != "open_sky": outdoor_bad.append((it.get("id"), cat, rid))
        if enc == "open_sky" and cat not in OUTDOOR_CATS: outdoor_bad.append((it.get("id"), cat, f"non-outdoor item in {rid}"))
        if enc == "void": outdoor_bad.append((it.get("id"), cat, f"furniture in void {rid}"))
    add("items_contained_in_rooms", not contain_bad, contain_bad[:8] if contain_bad else f"{len(items)} items")
    add("outside_bedroom_bedlike_zero", not bed_bad, bed_bad or "0")
    add("room_object_matrix", not matrix_bad, matrix_bad[:8] if matrix_bad else "OK")
    used_by_items = sorted({it.get("category") for _, it in items if it.get("category") in extensions_by_cat})
    add("registry_extensions", True, {
        "extensions_used_by_items": used_by_items,
        "applied": [{"category": e["category"], "added_room_types": e["added_room_types"],
                     "is_new_category": e["is_new_category"], "reason": e["reason"], "source": e["source"]}
                    for e in extensions_applied],
        "note": "extensions are additive only; defaults cannot be removed",
    } if extensions_applied else "none used (defaults only)")
    add("outdoor_registry", not outdoor_bad, outdoor_bad[:8] if outdoor_bad else "OK")

    # approvals / schedule hygiene
    added = [it for it in spec.get("plan_furniture", []) or [] if it.get("source") != "plan"] + list(spec.get("added_furniture", []) or [])
    unapproved = [it.get("id") for it in added if ((it.get("approval") or {}).get("status") != "approved")]
    plan_bad = [it.get("id") for it in spec.get("plan_furniture", []) or [] if it.get("source") != "plan"]
    dec_reg = spec.get("decor_registry", []) or (fdoc.get("decor_registry") if fdoc else []) or (spec.get("meta") or {}).get("decor_registry", []) or []
    decor_bad = [d.get("family", "?") for d in dec_reg if ((d.get("approval") or {}).get("status") != "approved")]
    proposed = spec.get("proposed_additions", []) or []
    proposed_bad = [it.get("id") for it in proposed if it.get("rendered") is True]
    appr_ok = not unapproved and not plan_bad and not decor_bad and not proposed_bad
    add("approval_audit", appr_ok, {"added_records": len(added), "unapproved": unapproved, "non_plan_in_plan_furniture": plan_bad, "decor_unapproved": decor_bad, "proposed_only": [it.get("id") for it in proposed], "proposed_bad": proposed_bad} if not appr_ok else f"{len(added)} added records approved; {len(dec_reg)} decor families approved; {len(proposed)} proposed-only")

    # source-empty policy
    empty_bad = []
    for rid, r in rooms.items():
        if r.get("furnishing_policy") != "keep_empty": continue
        occ = [it for key, it in items if it.get("room") == rid]
        if r.get("enclosure") == "open_sky":
            bad = [it.get("id") for it in occ if it.get("category") not in OUTDOOR_CATS or ((it.get("approval") or {}).get("status") != "approved")]
        elif r.get("type") == "entrance_lobby":
            bad = [it.get("id") for it in occ if it.get("category") not in LOBBY_ADDED_CATS or ((it.get("approval") or {}).get("status") != "approved")]
        else:
            bad = [it.get("id") for it in occ]
        if bad: empty_bad.append((rid, bad))
    add("source_empty_policy", not empty_bad, empty_bad[:6] if empty_bad else "OK")

    # forbidden words in rendered schedule ids/categories + conflicts status presence (if any)
    forb = [(it.get("id"), it.get("category")) for key, it in items if "daybed" in (str(it.get("id", "")) + " " + str(it.get("category", ""))).lower() or "outdoor_lounge_chair" in str(it.get("category", ""))]
    add("forbidden_bed_terms_absent", not forb, forb or "absent")
    return {"pass": not issues, "issues": issues, "checks": checks}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("spec", help="plan_spec.json")
    ap.add_argument("furniture", nargs="?", default=None, help="furniture_plan.json (optional)")
    ap.add_argument("--out", default="qa_contract.json")
    ap.add_argument("--registry-extension", action="append", default=[], metavar="EXT_JSON",
                    help="additive registry extension JSON (repeatable): {category: [room_types] or {rooms:[...], reason}}")
    args = ap.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    furn = json.loads(Path(args.furniture).read_text(encoding="utf-8")) if args.furniture else None
    extra = []
    for path in args.registry_extension:
        p = Path(path)
        if not p.exists():
            print(f"CONTRACT ERROR: registry extension file not found: {p}")
            sys.exit(2)
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"CONTRACT ERROR: cannot parse registry extension {p}: {exc}")
            sys.exit(2)
        extra.append({"source": f"file:{p.name}", "extensions": data})
    try:
        res = check(spec, furn, extra)
    except ValueError as exc:
        print("CONTRACT ERROR:", exc)
        sys.exit(2)
    Path(args.out).write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    for k, v in res["checks"].items():
        print(f"{'PASS' if v['pass'] else 'FAIL'}  {k}: {v['details']}")
    print("CONTRACT:", "PASS" if res["pass"] else "FAIL", "->", args.out)
    if res["issues"]:
        print("issues:", res["issues"])
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
