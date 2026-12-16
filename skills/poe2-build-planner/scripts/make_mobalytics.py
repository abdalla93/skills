#!/usr/bin/env python3
"""Parse a saved Mobalytics PoE2 guide state + its Build File ZIP into normalised
stage .build files, PoB2 codes for SolvedExile/PoB2, and a summary JSON.

Usage:
  python make_mobalytics.py --state state.json --zip builds.zip --url https://mobalytics.gg/poe2/builds/<slug> --out <dir>
"""
from __future__ import annotations
import argparse, copy, glob, json, os, re, sys, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poe2lib as L


def find_document(state):
    """Find the document dict with data.buildVariants and data.pobCode anywhere in __PRELOADED_STATE__."""
    def walk(o):
        if isinstance(o, dict):
            d = o.get("data")
            if isinstance(d, dict) and isinstance(d.get("buildVariants"), dict) and "pobCode" in d and "content" in o:
                return o
            for v in o.values():
                r = walk(v)
                if r is not None:
                    return r
        elif isinstance(o, list):
            for v in o:
                r = walk(v)
                if r is not None:
                    return r
        return None
    doc = walk(state)
    if doc is None:
        raise SystemExit("Could not find the Mobalytics document (data.buildVariants / content) in the JSON.")
    return doc


def clean_title(t):
    return re.sub(r"[^\w\s&+\-]", "", t or "", flags=re.UNICODE).strip()


def short_build_name(name, max_len=28):
    s = clean_title(name or "PoE2 Build")
    if re.search(r"\bBuild\b", s, re.I):
        s = re.split(r"\bBuild\b", s, maxsplit=1, flags=re.I)[0].strip()
    if len(s) > max_len:
        s = s[:max_len].rstrip()
    return s or "PoE2 Build"


def slugify(t):
    t = (t or "").lower()
    t = re.sub(r"[^\x00-\x7f]+", " ", t)
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t or "stage"


def parse_variants(doc, gd):
    content = doc.get("content") or []
    byid = {c.get("id"): c for c in content if isinstance(c, dict)}
    cw = next((c for c in content if c.get("__typename") == "NgfDocumentCmWidgetContentVariantsV1"), None)
    cvs = (cw or {}).get("data", {}).get("childrenVariants") or []
    values = doc["data"]["buildVariants"]["values"]
    variants = []
    for idx, v in enumerate(values):
        cv = cvs[idx] if idx < len(cvs) else {}
        title = clean_title(cv.get("title") or f"Variant {idx + 1}")
        pt = v.get("passiveTree") or {}

        def nums(tree):
            return [s.replace("node-", "") for s in ((tree or {}).get("selectedSlugs") or []) if str(s).startswith("node-")]

        def prio(items):
            out = []
            for it in items or []:
                if not isinstance(it, dict):
                    continue
                num = str(it.get("slug", "")).replace("node-", "")
                node = gd.nodes_by_num.get(num)
                out.append({
                    "slug": it.get("slug"), "num": num,
                    "name": node.get("name") if node else it.get("name"),
                    "guide_name": it.get("name"), "type": it.get("type"),
                })
            return out

        widgets = {}
        for cid in cv.get("childrenIds") or []:
            c = byid.get(cid)
            if not c:
                continue
            cd = c.get("data", {})
            for key in ("descriptionPoeEquipment", "descriptionPoeSkillGems", "descriptionPoe2PassiveTree", "descriptionPoe2AtlasTree"):
                if cd.get(key):
                    val = cd[key]
                    txt = L.rich_text(val.get("value")) if isinstance(val, dict) and "value" in val else str(val)
                    if txt.strip():
                        widgets[key] = txt.strip()

        eq = v.get("equipment") or {}
        sg = v.get("skillGems") or {}
        variants.append({
            "index": idx, "id": v.get("id"), "title": title, "title_raw": cv.get("title") or title,
            "slug": slugify(title),
            "description": L.rich_text(cv.get("description")).strip(),
            "widget_notes": widgets,
            "trees": {
                "main": nums(pt.get("mainTree")), "set1": nums(pt.get("set1Tree")), "set2": nums(pt.get("set2Tree")),
                "set3": nums(pt.get("set3Tree")),
                "ascendancy": nums(pt.get("ascendancyTree")),
                "attributes": [{"attribute": a.get("attribute"), "num": str(a.get("nodeSlug", "")).replace("node-", "")} for a in (pt.get("attributeNodes") or [])],
            },
            "priorities": {
                "main": prio((pt.get("mainTree") or {}).get("priorityList")),
                "ascendancy": prio((pt.get("ascendancyTree") or {}).get("priorityList")),
            },
            "equipment_priority": [{"slot": p.get("type"), "name": p.get("name")} for p in (eq.get("priorityList") or []) if isinstance(p, dict)],
            "skill_priority": [{"name": g.get("name"), "parent": g.get("parentActiveSkillGemSlug"), "type": g.get("gemType")} for g in (sg.get("priorityGems") or []) if isinstance(g, dict)],
        })
    return variants


def pair_build_files(zip_or_dir, variants):
    files = []
    if os.path.isdir(zip_or_dir):
        files = sorted(glob.glob(os.path.join(zip_or_dir, "*.build")))
    else:
        zf = zipfile.ZipFile(zip_or_dir)
        for name in zf.namelist():
            if name.lower().endswith(".build"):
                files.append((name, zf.read(name)))
    if not files:
        raise SystemExit("No .build files found in the ZIP/folder.")
    if isinstance(files[0], tuple):
        entries = [{"name": n, "data": d} for n, d in files]
    else:
        entries = [{"name": os.path.basename(p), "data": Path(p).read_bytes()} for p in files]

    def norm(s):
        return re.sub(r"[^a-z0-9]+", "", (s or "").lower())

    used, pairs = set(), []
    for v in variants:
        want = norm(v["title"])
        # match on all alnum chars of the title, or distinctive words
        hit = None
        for i, e in enumerate(entries):
            if i in used:
                continue
            if want and want in norm(e["name"]):
                hit = i
                break
        if hit is None:
            words = [w for w in re.split(r"[^a-z0-9]+", v["title"].lower()) if len(w) >= 3]
            for i, e in enumerate(entries):
                if i in used:
                    continue
                if words and all(w in norm(e["name"]) for w in words):
                    hit = i
                    break
        pairs.append((v, entries[hit] if hit is not None else None))
        if hit is not None:
            used.add(hit)
    # assign any leftovers to unmatched variants
    leftovers = [e for i, e in enumerate(entries) if i not in used]
    out = []
    for v, e in pairs:
        if e is None and leftovers:
            e = leftovers.pop(0)
        out.append((v, e))
    if leftovers:
        print(f"note: {len(leftovers)} extra .build file(s) not matched to a displayed variant", file=sys.stderr)
    return out


def stage_level(title, idx, total):
    raw = (title or "").strip()
    t = raw.lower()
    m = re.search(r"(?:lvl|level)\s*(\d+)\s*[-–]\s*(\d+)", t)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return {"level": b, "range": f"{a}-{b}", "label": raw, "explicit": True}
    m = re.search(r"(?:lvl|level)\s*(\d+)", t)
    if m:
        lv = int(m.group(1))
        return {"level": lv, "range": str(lv), "label": raw, "explicit": True}
    if "early endgame" in t:
        return {"level": 85, "range": "65-85", "label": "Early Endgame", "explicit": False}
    if "act 1" in t and "2" not in t and "3" not in t:
        return {"level": 20, "range": "1-20", "label": "Act 1", "explicit": False}
    if "act 2" in t or "act 3" in t:
        return {"level": 45, "range": "16-45", "label": "Act 2-3", "explicit": False}
    if "act 4" in t or "act 5" in t or "act 6" in t:
        return {"level": 65, "range": "46-65", "label": "Act 4-6", "explicit": False}
    if "map" in t:
        return {"level": 85, "range": "65-85", "label": "Maps", "explicit": False}
    if "endgame" in t:
        return {"level": 95, "range": "85-100", "label": "Endgame", "explicit": False}
    defaults = [(20, "1-20", "Early"), (45, "16-45", "Mid"), (65, "46-65", "Late"), (85, "65-85", "Maps"), (95, "85-100", "Endgame")]
    lv, rng, lab = defaults[min(idx, len(defaults) - 1)]
    return {"level": lv, "range": rng, "label": lab or raw, "explicit": False}


def progression_key(title, idx):
    t = (title or "").lower()
    if "my character" in t or "new character" in t:
        return (999, idx)
    m = re.search(r"(?:lvl|level)\s*(\d+)", t)
    if m:
        return (int(m.group(1)), idx)
    if "early endgame" in t:
        return (75, idx)
    if "endgame" in t:
        return (90, idx)
    if "maps" in t:
        return (65, idx)
    if "act 1" in t and "2" not in t and "3" not in t:
        return (1, idx)
    if "act 2" in t or "act 3" in t:
        return (16, idx)
    if "act 4" in t or "act 5" in t or "act 6" in t:
        return (46, idx)
    return (50 + idx, idx)


def decoded_skills(bd, gd):
    out = []
    for s in bd.get("skills") or []:
        if isinstance(s, str):
            s = {"id": s}
        if not isinstance(s, dict):
            continue
        gm = gd.gem(s["id"])
        sups = []
        for sp in s.get("support_skills") or []:
            sid = sp if isinstance(sp, str) else sp.get("id")
            if sid:
                sups.append({"id": sid, "name": gd.gem(sid).get("name", sid)})
        out.append({"id": s["id"], "name": gm.get("name", s["id"]), "level_interval": s.get("level_interval"), "supports": sups, "additional_text": s.get("additional_text")})
    return out


def decoded_passives(passives, gd):
    groups = {None: [], 1: [], 2: [], 3: []}
    for p in passives or []:
        if isinstance(p, str):
            p = {"id": p}
        info = gd.node_info(p)
        groups.setdefault(info.get("weapon_set"), []).append(info)
    out = {}
    for k, arr in groups.items():
        out["main" if k is None else f"weapon_set_{k}"] = arr
    return out


def parse_mobalytics_state(state, gd):
    doc = find_document(state)
    d = doc["data"]
    author = (doc.get("author") or {}).get("name") or "Unknown"
    strengths = weaknesses = ""
    guide_sections = []
    for c in doc.get("content") or []:
        typ = c.get("__typename")
        cd = c.get("data", {})
        title = (cd.get("title") or "").strip()
        if typ == "NgfDocumentCmWidgetRichTextSimplifiedV2":
            txt = L.rich_text(cd.get("simplifiedContent")).strip()
            if title and txt:
                guide_sections.append({"title": title, "text": txt})
        elif typ == "NgfDocumentCmWidgetStrengthsAndWeaknessesV1":
            strengths = L.rich_text(cd.get("strengths")).strip()
            weaknesses = L.rich_text(cd.get("weaknesses")).strip()
    meta = {
        "source": "mobalytics",
        "name": clean_title(d.get("name") or doc.get("slugifiedName") or "Mobalytics build"),
        "raw_name": d.get("name"),
        "author": author,
        "updated_at": doc.get("updatedAt"),
        "published_at": doc.get("firstPublishedAt"),
        "slug": doc.get("slugifiedName"),
        "version": doc.get("version"),
        "pob_code": d.get("pobCode"),
    }
    variants = parse_variants(doc, gd)
    return {"meta": meta, "strengths": strengths, "weaknesses": weaknesses, "sections": guide_sections, "variants": variants}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True, help="saved window.__PRELOADED_STATE__ JSON")
    ap.add_argument("--zip", required=True, help="ZIP/folder downloaded from Mobalytics 'Download Build File'")
    ap.add_argument("--url", required=True, help="Mobalytics guide URL")
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefix", default="", help="optional filename prefix, e.g. 'arctic-druid'")
    ap.add_argument("--suffix", default="", help="optional filename suffix, e.g. 'oracle'")
    args = ap.parse_args()

    gd = L.game_data()
    state = json.loads(L.read_text(args.state))
    guide = parse_mobalytics_state(state, gd)
    meta = guide["meta"]
    meta["url"] = args.url
    pairs = pair_build_files(args.zip, guide["variants"])
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    # Load and pair, drop placeholder/empty variants ("My Character"), then order stages by progression.
    loaded = []
    for idx, (v, entry) in enumerate(pairs):
        if entry is None:
            print(f"WARNING: no .build matched variant {v['title']}", file=sys.stderr)
            continue
        try:
            bd = json.loads(entry["data"].decode("utf-8-sig"))
        except Exception as e:
            print(f"WARNING: cannot parse build for variant {v['title']}: {e}", file=sys.stderr)
            continue
        if (v["title"] or "").strip().lower() in ("my character", "new character", "template"):
            print(f"note: skipped placeholder variant '{v['title']}'", file=sys.stderr)
            continue
        if not (bd.get("passives") or []) and not (bd.get("skills") or []):
            print(f"note: skipped empty variant '{v['title']}' ({entry.get('name')})", file=sys.stderr)
            continue
        loaded.append((progression_key(v["title"], idx), idx, v, bd))
    loaded.sort(key=lambda x: (x[0], x[1]))
    total = len(loaded)
    stages = []
    for pos, (_key, orig_idx, v, bd) in enumerate(loaded):
        lvl = stage_level(v["title"], pos, total)
        num = pos + 1
        slug = f"{num:02d}-{v['slug']}"
        if args.prefix:
            slug = f"{args.prefix}-{slug}"
        if args.suffix:
            slug = f"{slug}-{args.suffix}"
        # Normalise passives + inventory (keep source order; canonicalise charm slots)
        passives_clean, dropped = L.clean_passives(bd.get("passives") or [], gd, drop_unknown=True)
        bd_norm = copy.deepcopy(bd)
        bd_norm["name"] = f"{short_build_name(meta['name'])} {num:02d} {lvl['label']}"[:48]
        bd_norm["author"] = meta["author"]
        bd_norm["link"] = args.url
        desc = (f"Stage {num}/{total} - {v['title']} (character level ~{lvl['range']}). "
                f"Leveling playbook by {meta['author']}. In-game: put this .build in BuildPlanner. "
                f"SolvedExile: Builds > Import > File/Paste this .build as a guide build.").strip()
        bd_norm["description"] = L.strip_braces(desc)[:900]
        bd_norm["passives"] = passives_clean
        bd_norm["inventory_slots"] = L.normalise_inventory_slots(bd.get("inventory_slots") or [])
        (outdir / f"{slug}.build").write_text(json.dumps(bd_norm, ensure_ascii=False, indent=2), encoding="utf-8")
        val = L.validate_build(bd_norm, gd)
        # verify tree sets against guide state
        expected_main = set(v["trees"]["main"]) | set(v["trees"]["ascendancy"]) | {a["num"] for a in v["trees"]["attributes"]}
        actual_main = {str(gd.node(p["id"]).get("skill")) for p in passives_clean if not p.get("weapon_set") and gd.node(p["id"])}
        actual_ws1 = {str(gd.node(p["id"]).get("skill")) for p in passives_clean if p.get("weapon_set") == 1 and gd.node(p["id"])}
        actual_ws2 = {str(gd.node(p["id"]).get("skill")) for p in passives_clean if p.get("weapon_set") == 2 and gd.node(p["id"])}
        actual_ws3 = {str(gd.node(p["id"]).get("skill")) for p in passives_clean if p.get("weapon_set") == 3 and gd.node(p["id"])}
        dec_pass = decoded_passives(passives_clean, gd)
        stages.append({
            "number": num, "id": v["id"], "title": v["title"], "slug": slug, "level": lvl["level"], "level_range": lvl["range"], "level_range_source": "explicit" if lvl.get("explicit") else "heuristic", "label": lvl["label"],
            "files": {"build": f"{slug}.build"},
            "ascendancy": bd_norm.get("ascendancy"), "ascendancy_name": gd.asc_name(bd_norm.get("ascendancy")),
            "description": v.get("description"), "widget_notes": v.get("widget_notes"),
            "counts": {"total": len(passives_clean), "main": len(dec_pass["main"]), "weapon_set_1": len(dec_pass["weapon_set_1"]), "weapon_set_2": len(dec_pass["weapon_set_2"]), "weapon_set_3": len(dec_pass["weapon_set_3"]),
                       "ascendancy_nodes": sum(1 for x in dec_pass["main"] if x.get("ascendancy")), "notables": sum(1 for x in dec_pass["main"] if x.get("notable") and not x.get("ascendancy")),
                       "keystones": [x["name"] for x in dec_pass["main"] if x.get("keystone")]},
            "tree_matches_guide_state": {"main": expected_main == actual_main, "set1": set(v["trees"].get("set1") or []) == actual_ws1, "set2": set(v["trees"].get("set2") or []) == actual_ws2, "set3": set(v["trees"].get("set3") or []) == actual_ws3},
            "dropped_passives": len(dropped), "validation": val,
            "passives": dec_pass, "priorities": v.get("priorities"),
            "skills": decoded_skills(bd_norm, gd), "skill_priority": v.get("skill_priority"),
            "equipment_priority": v.get("equipment_priority"),
            "inventory_slots": bd_norm["inventory_slots"],
        })
        print(f"stage {num}: {v['title']} -> {slug}.build ({len(passives_clean)} passives, {len(bd_norm.get('skills') or [])} skills, {len(bd_norm.get('inventory_slots') or [])} gear hints) | validation {len(val['errors'])} err / {len(val['warnings'])} warn")
        if val["errors"] or val["warnings"]:
            print("   ", val, file=sys.stderr)

    summary = {
        "source": "mobalytics", "url": args.url, "meta": meta,
        "strengths": guide["strengths"], "weaknesses": guide["weaknesses"], "guide_sections": guide["sections"],
        "stages": stages,
    }
    L.write_json(outdir / "mobalytics_summary.json", summary)
    print(f"wrote {outdir / 'mobalytics_summary.json'}")


if __name__ == "__main__":
    main()
