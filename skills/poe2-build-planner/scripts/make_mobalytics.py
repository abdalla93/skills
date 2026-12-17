#!/usr/bin/env python3
"""Parse a saved Mobalytics PoE2 guide state + its Build File ZIP into normalised
stage .build files and a summary JSON.

Usage:
  python make_mobalytics.py --state state.json --zip builds.zip --url https://mobalytics.gg/poe2/builds/<slug> --out <dir>
  # optional: --config stage-config.json (labels, codes, order, level bands, variant types, author, route)

Key behaviours learned from live guides:
- Stages stay in the guide's actual variant order (data.buildVariants.values / content
  childrenVariants). Titles without an explicit "Level A-B" range get NO invented band;
  derived bands come only from --config and are labelled derived.
- The downloaded .build files are authoritative for passives/skills/gear. Guide-state
  priorityList entries are not used to build the tree; stale names are flagged.
- Guide sections (Build Overview / How it Plays / How it Scales / FAQ / Ascendancy),
  Quest Rewards (data.questRewards.quests), variant descriptions, widget notes, jewels
  and the URL's activeVariantId are extracted into the summary.
"""
from __future__ import annotations
import argparse, copy, glob, json, os, re, sys, urllib.parse, zipfile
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
    s = re.sub(r"\[[^\]]*\]", " ", t or "")  # drop bracket tags such as "[1.0]" instead of leaving "10"
    s = re.sub(r"[^\w\s&+\-]", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()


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


# ---------------------------------------------------------------------------
# Config / stage metadata
# ---------------------------------------------------------------------------

def load_config(path):
    if not path:
        return {}
    cfg = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(cfg, dict):
        raise SystemExit("Mobalytics --config must be a JSON object.")
    stages = cfg.get("stages")
    if isinstance(stages, dict):
        out = []
        for key, val in stages.items():
            if not isinstance(val, dict):
                val = {"label": str(val)}
            item = dict(val)
            if "id" not in item and "title" not in item and "match" not in item:
                item["title"] = key
            out.append(item)
        cfg["stages"] = out
    elif stages is None:
        cfg["stages"] = []
    elif not isinstance(stages, list):
        raise SystemExit("Mobalytics --config 'stages' must be a list or object.")
    return cfg


def config_entry_for(cfg, variant, idx):
    entries = cfg.get("stages") or []
    vid = str(variant.get("id") or "")
    title = variant.get("title") or ""
    for pos, c in enumerate(entries):
        if not isinstance(c, dict):
            continue
        matched = False
        if c.get("id") is not None and str(c.get("id")) == vid:
            matched = True
        for k in ("title", "name", "variant"):
            if c.get(k) and str(c.get(k)).strip().lower() == title.strip().lower():
                matched = True
        if c.get("match"):
            try:
                if re.search(str(c["match"]), title, re.I):
                    matched = True
            except re.error:
                pass
        if not any(k in c for k in ("id", "title", "name", "variant", "match")):
            if c.get("index") == idx or pos == idx:
                matched = True
        if matched:
            return c
    return None


def _parse_range_str(rng):
    if rng is None:
        return None, None, False
    s = str(rng).strip().replace("–", "-").replace("—", "-")
    m = re.search(r"(\d+)\s*-\s*(\d+)", s)
    if m:
        return int(m.group(1)), int(m.group(2)), False
    m = re.search(r"(\d+)\s*\+", s)
    if m:
        return int(m.group(1)), None, True
    m = re.search(r"(\d+)", s)
    if m:
        return int(m.group(1)), int(m.group(1)), False
    return None, None, False


def parse_explicit_title_level(raw):
    """Only parse explicit 'Level A-B', 'Level A+' or 'Level N' from the variant title."""
    t = (raw or "").strip()
    m = re.search(r"(?:lvl|level)\.?\s*(\d+)\s*(?:[-–—]\s*(\d+)|\+|(?![0-9]))", t, re.I)
    if m:
        if m.group(2):
            a, b = int(m.group(1)), int(m.group(2))
            return {"range": f"{a}-{b}", "min_level": a, "max_level": b, "open_ended": False, "level": b, "explicit": True}
        if m.group(0).strip().endswith("+"):
            a = int(m.group(1))
            return {"range": f"{a}+", "min_level": a, "max_level": None, "open_ended": True, "level": a, "explicit": True}
        a = int(m.group(1))
        return {"range": str(a), "min_level": a, "max_level": a, "open_ended": False, "level": a, "explicit": True}
    return None


def stage_level(title, idx, total, cfg=None):
    """Level metadata: explicit title range > config range > unknown (never a silent heuristic)."""
    raw = (title or "").strip() or f"Variant {idx + 1}"
    cfg = cfg or {}
    label = (cfg.get("label") or raw).strip()
    title_lvl = parse_explicit_title_level(raw)
    out = {"range": None, "level": None, "label": label, "source": "unknown", "min_level": None, "max_level": None,
           "open_ended": False, "explicit": False, "note": cfg.get("level_note") or cfg.get("note")}
    cfg_range = cfg.get("level_range") or cfg.get("range")
    if cfg_range:
        a, b, open_ended = _parse_range_str(cfg_range)
        out.update({"range": str(cfg_range).strip(), "min_level": a, "max_level": b, "open_ended": open_ended})
        src_req = (cfg.get("level_source") or cfg.get("range_source") or "").lower()
        if src_req in ("explicit", "title", "guide"):
            out["source"] = "explicit"
            out["explicit"] = True
        else:
            out["source"] = "derived"
        level = cfg.get("level")
        if level is None:
            level = a if open_ended else (b if b is not None else a)
        try:
            out["level"] = int(level) if level is not None else None
        except Exception:
            out["level"] = None
    elif title_lvl:
        out.update(title_lvl)
        out["source"] = "explicit"
        out["explicit"] = True
    else:
        if cfg.get("level") is not None:
            try:
                lv = int(cfg["level"])
                out.update({"level": lv, "range": str(lv), "min_level": lv, "max_level": lv, "source": "derived"})
            except Exception:
                pass
    return out


# ---------------------------------------------------------------------------
# Variant parsing
# ---------------------------------------------------------------------------

def extract_jewels(pt):
    jewels = []
    for j in (pt or {}).get("jewels") or []:
        if not isinstance(j, dict):
            continue
        slug = j.get("jewelSlug") or j.get("slug") or ""
        name = None
        q = (j.get("poe2TradeRequest") or {}).get("query")
        if isinstance(q, str) and q.strip():
            try:
                name = (json.loads(q).get("query") or {}).get("name")
            except Exception:
                name = None
        if not name:
            name = re.sub(r"[-_]+", " ", slug).strip().title() or slug
        jewels.append({"slug": slug, "name": name, "unique": bool(j.get("isUnique")), "node": j.get("nodeSlug")})
    return jewels


def parse_variants(doc, gd):
    content = doc.get("content") or []
    byid = {c.get("id"): c for c in content if isinstance(c, dict)}
    cw = next((c for c in content if c.get("__typename") == "NgfDocumentCmWidgetContentVariantsV1"), None)
    cvs = (cw or {}).get("data", {}).get("childrenVariants") or []
    cv_by_id = {str(cv.get("id")): cv for cv in cvs if isinstance(cv, dict) and cv.get("id") is not None}
    values = doc["data"]["buildVariants"]["values"]
    variants = []
    for idx, v in enumerate(values):
        # Actual guide variant order is buildVariants.values; match its display entry by id, else by position.
        cv = cv_by_id.get(str(v.get("id"))) or (cvs[idx] if idx < len(cvs) else {})
        title = clean_title(cv.get("title") or f"Variant {idx + 1}")
        pt = v.get("passiveTree") or {}
        v_id = v.get("id")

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
            for key in ("descriptionPoeEquipment", "descriptionPoeSkillGems", "descriptionPoe2PassiveTree", "descriptionPoe2AtlasTree", "descriptionPoeSquire"):
                if cd.get(key):
                    val = cd[key]
                    txt = L.rich_text(val.get("value")) if isinstance(val, dict) and "value" in val else str(val)
                    if txt.strip():
                        widgets[key] = txt.strip()

        eq = v.get("equipment") or {}
        sg = v.get("skillGems") or {}
        variants.append({
            "index": idx, "id": v_id, "title": title, "title_raw": cv.get("title") or title,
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
            "jewels": extract_jewels(pt),
            "coins": pt.get("coins"),
        })
    return variants


# ---------------------------------------------------------------------------
# Quest rewards / guide sections / active variant
# ---------------------------------------------------------------------------

def _tidy_reward_text(q):
    rw = q.get("reward") or {}
    mods = [re.sub(r"\s+", " ", str(m)).strip() for m in (rw.get("modifiers") or []) if str(m).strip()]
    raw = re.sub(r"\s+", " ", (rw.get("bakedDescription") or "")).strip()

    def norm_mod(m):
        m = re.sub(r"([A-Za-z])\(([^)]+)\)", r"\1 (\2)", m)
        m = re.sub(r"^Two (Weapon Set Passive Skill Points)$", r"+2 \1", m)
        return m.strip()

    if len(mods) > 1:
        return "; ".join(norm_mod(m) for m in mods)
    if raw:
        return re.sub(r"([A-Za-z])\(([^)]+)\)", r"\1 (\2)", raw)
    if mods:
        return norm_mod(mods[0])
    return ""


def extract_quest_rewards(doc):
    qr = (doc.get("data") or {}).get("questRewards")
    if not isinstance(qr, dict):
        return []
    out = []
    for q in qr.get("quests") or []:
        if not isinstance(q, dict):
            continue
        qu = q.get("quest") or {}
        rw = q.get("reward") or {}
        out.append({
            "act": qu.get("act") or "",
            "area": qu.get("area") or "",
            "quest": qu.get("name") or "",
            "reward_name": rw.get("name") or "",
            "reward": _tidy_reward_text(q),
            "raw_reward": (rw.get("bakedDescription") or "").strip(),
            "modifiers": rw.get("modifiers") or [],
        })
    def act_num(q):
        m = re.search(r"(\d+)", str(q.get("act") or ""))
        return int(m.group(1)) if m else 99
    out.sort(key=act_num)  # stable: keep source order inside each act, group acts 1..N
    return out


def quests_by_act(quests):
    out = {}
    for q in quests or []:
        a = q.get("act") or "Unknown"
        out[a] = out.get(a, 0) + 1
    return out


def parse_active_variant_id(url):
    """Extract activeVariantId from a Mobalytics URL query, e.g. ?ws-...=activeVariantId%2C6 -> '6'."""
    if not url:
        return None
    decoded = urllib.parse.unquote(url)
    m = re.search(r"activeVariantId(?:%2C|,|=|:)\s*([A-Za-z0-9\-]+)", decoded, re.I)
    return m.group(1) if m else None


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
    raw_pob = d.get("pobCode")
    pob_code = raw_pob.strip() if isinstance(raw_pob, str) and raw_pob.strip() else None
    pob_widget = next((c for c in doc.get("content") or [] if c.get("__typename") == "Poe2DocumentUgWidgetPoBImportV1"), None)
    quest_rewards = extract_quest_rewards(doc)
    meta = {
        "source": "mobalytics",
        "name": clean_title(d.get("name") or doc.get("slugifiedName") or "Mobalytics build"),
        "raw_name": d.get("name"),
        "author": author,
        "updated_at": doc.get("updatedAt"),
        "published_at": doc.get("firstPublishedAt"),
        "slug": doc.get("slugifiedName"),
        "version": doc.get("version"),
        "pob_code": pob_code,
        "pob_code_available": bool(pob_code),
        "pob_widget_present": bool(pob_widget),
        "pob_note": None if pob_code else "Mobalytics data.pobCode is empty and the Path of Building Code widget contains no code; no PoB2 code was published or fabricated.",
    }
    variants = parse_variants(doc, gd)
    return {"meta": meta, "strengths": strengths, "weaknesses": weaknesses, "sections": guide_sections,
            "variants": variants, "quest_rewards": quest_rewards, "quest_rewards_by_act": quests_by_act(quest_rewards),
            "preview_variant_id": (d.get("previewVariantId") if d.get("previewVariantId") is not None else None)}


# ---------------------------------------------------------------------------
# Build file pairing / decoding
# ---------------------------------------------------------------------------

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
    leftovers = [e for i, e in enumerate(entries) if i not in used]
    out = []
    for v, e in pairs:
        if e is None and leftovers:
            e = leftovers.pop(0)
        out.append((v, e))
    if leftovers:
        print(f"note: {len(leftovers)} extra .build file(s) not matched to a displayed variant", file=sys.stderr)
    return out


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


def add_anomaly(stage, typ, message):
    a = stage.setdefault("anomalies", [])
    if not any(isinstance(x, dict) and x.get("type") == typ and x.get("message") == message for x in a):
        a.append({"type": typ, "message": message})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True, help="saved window.__PRELOADED_STATE__ JSON")
    ap.add_argument("--zip", required=True, help="ZIP/folder downloaded from Mobalytics 'Download Build File'")
    ap.add_argument("--url", required=True, help="Mobalytics guide URL")
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefix", default="", help="optional filename prefix, e.g. 'arctic-druid'")
    ap.add_argument("--suffix", default="", help="optional filename suffix, e.g. 'oracle'")
    ap.add_argument("--config", default=None, help="JSON config with stage labels/codes/order/level bands/variant types/route")
    args = ap.parse_args()

    gd = L.game_data()
    cfg = load_config(args.config)
    state = json.loads(L.read_text(args.state))
    guide = parse_mobalytics_state(state, gd)
    meta = guide["meta"]
    meta["url"] = args.url
    if cfg.get("author"):
        meta["author"] = cfg["author"]
    if cfg.get("name"):
        meta["name"] = clean_title(cfg["name"])
        meta["raw_name"] = cfg["name"]
    pairs = pair_build_files(args.zip, guide["variants"])
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    # Load and pair, drop placeholder/empty variants. Keep actual guide variant order (never title-sort).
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
        vcfg = config_entry_for(cfg, v, idx)
        order_override = vcfg.get("order") if vcfg else None
        if order_override is None and isinstance(cfg.get("order"), list):
            # top-level order: list of titles or ids
            for pos, key in enumerate(cfg["order"]):
                if str(key) == str(v.get("id")) or clean_title(str(key)).lower() == v["title"].lower() or str(key).lower() == v["title"].lower():
                    order_override = pos
                    break
        loaded.append({"variant": v, "build": bd, "cfg": vcfg or {}, "variant_index": idx,
                       "order": order_override if order_override is not None else idx})
    loaded.sort(key=lambda x: (x["order"], x["variant_index"]))
    total = len(loaded)
    stages = []
    for pos, item in enumerate(loaded):
        v, bd, vcfg = item["variant"], item["build"], item["cfg"]
        lvl = stage_level(v["title"], pos, total, vcfg)
        num = pos + 1
        code = vcfg.get("code") or vcfg.get("stage_code")
        code = str(code).strip() if code is not None else None
        label = lvl["label"]
        slug = f"{num:02d}-{v['slug']}"
        if args.prefix:
            slug = f"{args.prefix}-{slug}"
        if args.suffix:
            slug = f"{slug}-{args.suffix}"
        # Normalise passives + inventory (keep source order; canonicalise charm slots)
        passives_clean, dropped = L.clean_passives(bd.get("passives") or [], gd, drop_unknown=True)
        bd_norm = copy.deepcopy(bd)
        bd_norm["name"] = f"{short_build_name(meta['name'])} {code or f'{num:02d}'} {label}"[:60].strip()
        bd_norm["author"] = meta["author"]
        bd_norm["link"] = args.url
        # Never bake a guessed/derived level band into the .build description.
        if lvl.get("source") == "explicit" and lvl.get("range"):
            desc = (f"Stage {num}/{total} - {label} (level range {lvl['range']} from title). "
                    f"Guide by {meta['author']}. In-game: put this .build in BuildPlanner. "
                    f"SolvedExile: Builds > Import > File/Paste this .build as a guide build.")
        else:
            desc = (f"Stage {num}/{total} - {label}. Guide by {meta['author']}. "
                    f"In-game: put this .build in BuildPlanner. "
                    f"SolvedExile: Builds > Import > File/Paste this .build as a guide build.")
        if vcfg.get("description"):
            desc += " " + str(vcfg["description"]).strip()
        bd_norm["description"] = L.plain_note_text(desc)[:1200]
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
        asc_nodes = [x for x in dec_pass["main"] if x.get("ascendancy")]
        # Guide-state priorityList cross-check (exported .build is authoritative)
        exported_nums = set()
        for p in passives_clean:
            nd = gd.node(p["id"])
            if nd and nd.get("skill") is not None:
                exported_nums.add(str(nd.get("skill")))
        prio_main = (v.get("priorities") or {}).get("main") or []
        prio_missing = [p for p in prio_main if p.get("num") and str(p["num"]) not in exported_nums]
        stale_names = [{"num": p.get("num"), "guide_name": p.get("guide_name"), "name": p.get("name")}
                       for p in prio_main if p.get("guide_name") and p.get("name") and p.get("guide_name") != p.get("name")]
        stage = {
            "number": num, "code": code, "id": v["id"], "title": label, "raw_title": v["title"], "label": label, "slug": slug,
            "level": lvl["level"], "level_range": lvl["range"], "level_range_source": lvl["source"],
            "level_note": lvl.get("note"), "min_level": lvl.get("min_level"), "max_level": lvl.get("max_level"),
            "variant_type": vcfg.get("variant_type"), "parallel_group": vcfg.get("parallel_group") or vcfg.get("group"),
            "files": {"build": f"{slug}.build"},
            "ascendancy": bd_norm.get("ascendancy"), "ascendancy_name": gd.asc_name(bd_norm.get("ascendancy")),
            "description": v.get("description"), "widget_notes": v.get("widget_notes"),
            "jewels": v.get("jewels") or [], "coins": v.get("coins"),
            "counts": {"total": len(passives_clean), "main": len(dec_pass["main"]), "weapon_set_1": len(dec_pass["weapon_set_1"]), "weapon_set_2": len(dec_pass["weapon_set_2"]), "weapon_set_3": len(dec_pass["weapon_set_3"]),
                       "ascendancy_nodes": len(asc_nodes),
                       "ascendancy_notables": [x["name"] for x in asc_nodes if x.get("notable")],
                       "notables": sum(1 for x in dec_pass["main"] if x.get("notable") and not x.get("ascendancy")),
                       "keystones": [x["name"] for x in dec_pass["main"] if x.get("keystone")],
                       "regular_points": len(passives_clean) - len(asc_nodes)},
            "tree_matches_guide_state": {"main": expected_main == actual_main, "set1": set(v["trees"].get("set1") or []) == actual_ws1, "set2": set(v["trees"].get("set2") or []) == actual_ws2, "set3": set(v["trees"].get("set3") or []) == actual_ws3},
            "dropped_passives": len(dropped), "validation": val,
            "passives": dec_pass, "priorities": v.get("priorities"),
            "priority_list_check": {"priority_count": len(prio_main), "missing_ids_from_export": [p.get("name") or p.get("guide_name") for p in prio_missing], "stale_names": stale_names},
            "skills": decoded_skills(bd_norm, gd), "skill_priority": v.get("skill_priority"),
            "equipment_priority": v.get("equipment_priority"),
            "inventory_slots": bd_norm["inventory_slots"],
            "anomalies": [],
        }
        stages.append(stage)
        print(f"stage {num}: {label} -> {slug}.build ({len(passives_clean)} passives, {len(bd_norm.get('skills') or [])} skills, {len(bd_norm.get('inventory_slots') or [])} gear hints) | validation {len(val['errors'])} err / {len(val['warnings'])} warn")
        if val["errors"] or val["warnings"]:
            print("   ", val, file=sys.stderr)

    # ------------------------------------------------------------------ anomalies / flags
    for s in stages:
        asc_n = s["counts"]["ascendancy_nodes"]
        # missing ascendancy vs siblings (an Act 1 / very early variant legitimately has no ascendancy yet)
        early_pre_asc = bool(re.search(r"\bact\s*1\b", s.get("title") or "", re.I)) or (s.get("max_level") is not None and s["max_level"] <= 25)
        if asc_n == 0 and not early_pre_asc:
            others = [o for o in stages if o is not s and o["counts"]["ascendancy_nodes"] > 0]
            if others:
                prev = [o for o in others if o["number"] < s["number"]]
                other = prev[-1] if prev else others[0]
                add_anomaly(s, "missing_ascendancy",
                            f"This export lists 0 ascendancy nodes while Stage {other['number']} ({other['title']}) lists {other['counts']['ascendancy_nodes']}. Keep the ascendancy points from that stage; the omission is an export gap, not a respec.")
        # campaign front-load: >4 ascendancy nodes in a campaign/early variant
        if asc_n > 4:
            t = (s["title"] + " " + (s.get("description") or "")[:160]).lower()
            campaign_like = bool(re.search(r"\bact\b|\bacts\b|campaign|leveling|early|levelling", t))
            if not campaign_like and s.get("max_level") is not None and s["max_level"] <= 65:
                campaign_like = True
            if campaign_like:
                add_anomaly(s, "ascendancy_frontloaded",
                            f"The export front-loads {asc_n} ascendancy nodes, but only 4 ascendancy points are obtainable during the campaign (the first two trials). Follow the guide's Ascendancy section for the early picks and finish 8/8 in the endgame trials.")
        # priority list check
        plc = s.get("priority_list_check") or {}
        if plc.get("missing_ids_from_export"):
            add_anomaly(s, "priority_list_mismatch",
                        "Guide-state priorityList names node(s) not present in the downloaded .build: " + ", ".join(plc["missing_ids_from_export"][:8]) + ". The .build export is authoritative for selected passives; do not build the plan from the priorityList.")
        if plc.get("stale_names"):
            eg = plc["stale_names"][:3]
            txt = "; ".join(f"'{x['guide_name']}' -> 1.0 node '{x['name']}'" for x in eg)
            add_anomaly(s, "priority_list_stale_names",
                        f"Guide-state priorityList uses old/alternate names for {len(plc['stale_names'])} node(s) (e.g. {txt}). The downloaded .build / GGG 1.0 names are authoritative.")
        if not s["counts"]["ascendancy_nodes"]:
            pass
    # tree mismatch flag
    for s in stages:
        tm = s.get("tree_matches_guide_state") or {}
        if not all(tm.get(k, True) for k in ("main", "set1", "set2", "set3")):
            add_anomaly(s, "tree_mismatch", "Downloaded .build passives differ from the guide state's selected nodes; the .build export is treated as authoritative.")

    # ------------------------------------------------------------------ active variant capture
    active_id = parse_active_variant_id(args.url)
    variants_by_id = {str(v["id"]): v for v in guide["variants"] if v.get("id") is not None}
    active = None
    if active_id is not None:
        av = variants_by_id.get(str(active_id))
        active = {"id": str(active_id), "title": av["title"] if av else None, "source": "url_query", "matched": bool(av)}
    elif guide.get("preview_variant_id") is not None:
        pv = variants_by_id.get(str(guide["preview_variant_id"]))
        active = {"id": str(guide["preview_variant_id"]), "title": pv["title"] if pv else None, "source": "previewVariantId", "matched": bool(pv)}
    if guide.get("preview_variant_id") is not None and active_id is not None and str(guide["preview_variant_id"]) != str(active_id):
        if active is not None:
            pv = variants_by_id.get(str(guide["preview_variant_id"]))
            active["preview_variant_id"] = str(guide["preview_variant_id"])
            active["preview_variant_title"] = pv["title"] if pv else None

    route_cfg = cfg.get("route") if isinstance(cfg.get("route"), dict) else {}
    route = {"name": cfg.get("route_name") or route_cfg.get("name"),
             "role": cfg.get("route_role") or route_cfg.get("role"),
             "note": cfg.get("route_note") or route_cfg.get("note")}
    if not any(v for v in route.values()):
        route = None
    warnings = []
    for s in stages:
        for a in s.get("anomalies") or []:
            msg = a.get("message") if isinstance(a, dict) else str(a)
            warnings.append(f"{s.get('code') or ('Stage ' + str(s['number']))} ({s['title']}): {msg}")
    summary = {
        "source": "mobalytics", "url": args.url, "meta": meta, "route": route,
        "strengths": guide["strengths"], "weaknesses": guide["weaknesses"], "guide_sections": guide["sections"],
        "quest_rewards": guide["quest_rewards"], "quest_rewards_by_act": guide["quest_rewards_by_act"],
        "active_variant": active,
        "variant_order": [{"id": v.get("id"), "title": v.get("title")} for v in guide["variants"]],
        "stages": stages,
        "warnings": warnings,
    }
    L.write_json(outdir / "mobalytics_summary.json", summary)
    print(f"wrote {outdir / 'mobalytics_summary.json'}")
    if active:
        print(f"active variant from URL/preview: id={active.get('id')} title={active.get('title')!r}")
    for s in stages:
        for a in s.get("anomalies") or []:
            print(f"FLAG {s['number']} ({s['title']}): [{a.get('type')}] {a.get('message')[:180]}", file=sys.stderr)


if __name__ == "__main__":
    main()
