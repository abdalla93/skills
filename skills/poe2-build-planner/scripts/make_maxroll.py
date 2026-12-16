#!/usr/bin/env python3
"""Build a staged plan source from a Maxroll PoE 2 guide or planner link.

Maxroll pages are Remix apps: the planner state is embedded in window.__remixContext
(loaderData["poe2-planner-by-id"].profile.data), and guide pages embed a planner link
(/poe2/planner/<id>) plus the article body. Maxroll's own "Export a build file" button
downloads one .build per profile (Campaign / Maps / Endgame ...); those files already
carry allocation-step notes, weapon-set tags and gear priorities, so this script uses
them as the stage files (lightly cleaned and renamed) instead of re-deriving gear text.

Usage:
  python make_maxroll.py --url "<guide or planner url>" --out <dir> \
      --build <downloaded1.build> --build <downloaded2.build> ...
  # or --builds-dir <folder with downloaded .build files>
  # optional: --guide-html saved.html --planner-html saved.html (if fetching is blocked)

The script writes <slug>.build files and maxroll_summary.json (same stage schema as
mobalytics_summary.json, so compose_plan.py can consume it).
"""
from __future__ import annotations
import argparse, copy, glob, json, os, re, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poe2lib as L

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def fetch_html(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=35) as r:
        return r.read().decode("utf-8", errors="replace")


def extract_remix(html):
    marker = "window.__remixContext = "
    i = html.find(marker)
    if i < 0:
        raise SystemExit("No window.__remixContext found in Maxroll page HTML.")
    start = i + len(marker)
    ctx, _ = json.JSONDecoder().raw_decode(html[start:])
    return ctx


def load_planner(html):
    ctx = extract_remix(html)
    ld = ctx.get("state", {}).get("loaderData", {})
    entry = ld.get("poe2-planner-by-id")
    if not entry:
        for v in ld.values():
            if isinstance(v, dict) and isinstance(v.get("profile"), dict) and v["profile"].get("data"):
                entry = v
                break
    if not entry:
        raise SystemExit("No poe2-planner-by-id data in Maxroll page.")
    prof = entry["profile"]
    outer = json.loads(prof["data"]) if isinstance(prof.get("data"), str) else prof.get("data")
    if not isinstance(outer, dict):
        raise SystemExit("Maxroll profile.data was not valid JSON.")
    profiles = outer.get("profiles")
    if not profiles:
        profiles = [outer.get("planner")] if outer.get("planner") else []
    profiles = [p for p in profiles if isinstance(p, dict)]
    if not profiles:
        raise SystemExit("Maxroll planner JSON has no profiles/planner object.")
    return prof, outer, profiles


def _strip_tags(fragment):
    s = re.sub(r"<br\s*/?>", "\n", fragment)
    s = re.sub(r"</(p|h[1-6]|li|div|tr)>", "\n", s)
    s = re.sub(r"<li[^>]*>", "- ", s)
    s = re.sub(r"<h([1-6])[^>]*>", lambda m: "\n" + "#" * int(m.group(1)) + " ", s)
    s = re.sub(r"<[^>]+>", "", s)
    return s


def article_sections(html):
    if not html:
        return [], ""
    a = html.find('id="main-article"')
    if a < 0:
        return [], ""
    start = html.find(">", a) + 1
    end = len(html)
    for stop in ('id="video-header"', 'id="changelog-header"', 'class="_Footer_', "</main>"):
        j = html.find(stop, start)
        if 0 < j < end:
            end = j
    # stop at the closing of the article div if present
    frag = html[start:end]
    raw = _strip_tags(frag)
    raw = raw.replace("&nbsp;", " ").replace("&amp;", "&").replace("&#x27;", "'").replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.splitlines()]
    lines = [ln for ln in lines if ln and ln not in ("---", "***")]
    # merge dangling heading markers with the next line
    merged = []
    for ln in lines:
        if re.fullmatch(r"#{1,6}", ln) and merged is not None:
            merged.append(ln + " ")
            continue
        if merged and re.fullmatch(r"#{1,6} ", merged[-1]):
            merged[-1] = merged[-1] + ln
        else:
            merged.append(ln)
    lines = [ln.strip() for ln in merged if ln.strip() != "#" * len(ln.strip())]
    sections = []
    cur_title, cur_body = None, []
    for ln in lines:
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            if cur_title is not None:
                sections.append({"title": cur_title, "text": "\n".join(cur_body).strip()})
            cur_title = m.group(2).strip()
            cur_body = []
        else:
            cur_body.append(ln)
    if cur_title is not None:
        sections.append({"title": cur_title, "text": "\n".join(cur_body).strip()})
    markdown = "\n".join(("#" + " " + s["title"] + "\n\n" + s["text"]).strip() for s in sections)
    return sections, markdown


def parse_guide_meta(html, planner_id=None):
    meta = {"title": None, "author": None, "updated_at": None}
    if not html:
        return meta
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if m:
        t = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        t = re.split(r"\s*\|\s*Maxroll", t)[0]
        t = re.split(r"\s+Build Guide\b", t)[0]
        t = re.split(r"\s+for Path of Exile", t)[0]
        meta["title"] = t.strip()
    m = re.search(r'"author"\s*:\s*"([^"]+)"', html)
    if m:
        meta["author"] = m.group(1).strip()
    else:
        m = re.search(r'_AuthorCard[^>]*>.*?title="([^"]+)"', html, re.S)
        if m:
            meta["author"] = m.group(1).strip()
    m = re.search(r'"dateModified"\s*:\s*"([^"]+)"', html)
    if m:
        meta["updated_at"] = m.group(1)
    if planner_id is None:
        ids = re.findall(r"maxroll\.gg/poe2/planner/([A-Za-z0-9_-]+)", html)
        if ids:
            planner_id = ids[0]
    return meta


def pretty_author(a):
    if not a:
        return "Maxroll"
    return a if any(c.isupper() for c in a) else a[:1].upper() + a[1:]


def short_title(title, max_len=34):
    t = re.sub(r"\s+", " ", title or "Maxroll Build").strip()
    if len(t) > max_len:
        t = t[:max_len].rstrip()
    return t


def progression_key(name, idx):
    low = (name or "").lower()
    m = re.search(r"(?:lvl|level)\s*(\d+)", low)
    if m:
        return (int(m.group(1)), idx)
    if "campaign" in low or "leveling" in low or "act " in low:
        return (0, idx)
    if "maps" in low:
        return (65, idx)
    if "early endgame" in low:
        return (75, idx)
    if "endgame" in low:
        return (90, idx)
    return (50 + idx, idx)


def stage_level(name, idx=0):
    m = re.search(r"(?:lvl|level)\s*(\d+)\s*[-–]\s*(\d+)", name or "", re.I)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return {"level": b, "range": f"{a}-{b}", "label": name.strip(), "explicit_range": True}
    low = (name or "").lower()
    if "campaign" in low or "leveling" in low:
        return {"level": 65, "range": "1-65", "label": name.strip() or "Campaign", "explicit_range": False}
    if "early endgame" in low:
        return {"level": 85, "range": "65-85", "label": name.strip(), "explicit_range": False}
    if "maps" in low:
        return {"level": 85, "range": "65-85", "label": name.strip() or "Maps", "explicit_range": False}
    if "endgame" in low:
        return {"level": 100, "range": "85-100", "label": name.strip() or "Endgame", "explicit_range": False}
    defaults = [(30, "1-30", "Early"), (50, "30-50", "Mid"), (70, "50-70", "Late"), (90, "70-90", "Endgame")]
    lv, rng, lab = defaults[min(idx, len(defaults) - 1)]
    return {"level": lv, "range": rng, "label": name.strip() or lab, "explicit_range": False}


def match_builds(build_paths, profiles):
    entries = []
    for p in build_paths:
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8-sig"))
        except Exception as e:
            print(f"WARNING: cannot read build {p}: {e}", file=sys.stderr)
            continue
        entries.append({"path": str(p), "name": os.path.basename(str(p)), "data": d})
    used, pairs = set(), []
    for idx, prof in enumerate(profiles):
        pname = (prof.get("name") or "").strip()
        hit = None
        for i, e in enumerate(entries):
            if i in used:
                continue
            jname = str(e["data"].get("name") or "")
            stem = re.sub(r"\.build$", "", e["name"], flags=re.I)
            if pname and (jname.lower().endswith(" - " + pname.lower()) or pname.lower() in stem.lower()):
                hit = i
                break
        if hit is None and len(entries) == 1 and len(profiles) == 1:
            hit = 0
        pairs.append((prof, entries[hit] if hit is not None else None))
        if hit is not None:
            used.add(hit)
    if len(entries) == 1 and len(profiles) > 1 and all(e is None for _, e in pairs):
        # single downloaded build: attach to the furthest progression profile (usually Endgame)
        best = max(range(len(profiles)), key=lambda i: progression_key(profiles[i].get("name"), i))
        pairs[best] = (profiles[best], entries[0]); used.add(0)
    return pairs, [e for i, e in enumerate(entries) if i not in used]


def parse_steps(passives, gd):
    """Extract Maxroll's 'Allocation Step #N (Weapon Set X)' notes into an ordered list."""
    steps = []
    for idx, p in enumerate(passives):
        if not isinstance(p, dict):
            continue
        text = p.get("additional_text") or ""
        m = re.search(r"Allocation Step #(\d+)(?:\s*\(Weapon Set (\d+)\))?", text)
        if not m:
            continue
        ws = int(m.group(2)) if m.group(2) else None
        nxt = re.search(r"Next node:\s*([^<}\r\n]+)", text)
        steps.append({"order": len(steps), "step": int(m.group(1)), "weapon_set": ws, "id": p.get("id"), "name": gd.node_name(p.get("id")) or p.get("id"), "next": (nxt.group(1).strip() if nxt else None)})
    return steps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="Maxroll guide URL or planner URL")
    ap.add_argument("--out", required=True)
    ap.add_argument("--build", action="append", default=[], help="downloaded Maxroll .build file (repeat for each profile)")
    ap.add_argument("--builds-dir", default=None, help="folder containing downloaded .build files")
    ap.add_argument("--guide-html", default=None, help="optional saved guide HTML (if fetching is blocked)")
    ap.add_argument("--planner-html", default=None, help="optional saved planner HTML (if fetching is blocked)")
    ap.add_argument("--planner-url", default=None)
    ap.add_argument("--name", default=None, help="override build name")
    ap.add_argument("--suffix", default="", help="optional filename suffix")
    args = ap.parse_args()

    gd = L.game_data()
    is_guide = "/build-guides/" in args.url
    guide_html = None
    planner_url = args.planner_url
    if is_guide:
        if args.guide_html:
            guide_html = L.read_text(args.guide_html)
        else:
            try:
                guide_html = fetch_html(args.url)
            except Exception as e:
                raise SystemExit(f"Could not fetch Maxroll guide page ({e}). Save the page HTML and pass --guide-html.")
        gmeta = parse_guide_meta(guide_html)
        pid = gmeta.get("_planner_id")
        if not pid:
            ids = re.findall(r"maxroll\.gg/poe2/planner/([A-Za-z0-9_-]+)", guide_html)
            pid = ids[0] if ids else None
        if not pid:
            raise SystemExit("No Maxroll planner id found in the guide page.")
        planner_url = planner_url or f"https://maxroll.gg/poe2/planner/{pid}"
    else:
        gmeta = {"title": None, "author": None, "updated_at": None}
        m = re.search(r"/planner/([A-Za-z0-9_-]+)", args.url)
        pid = m.group(1) if m else None
        planner_url = planner_url or args.url
    if not planner_url:
        raise SystemExit("Could not determine planner URL.")
    if args.planner_html:
        planner_html = L.read_text(args.planner_html)
    else:
        try:
            planner_html = fetch_html(planner_url)
        except Exception as e:
            raise SystemExit(f"Could not fetch Maxroll planner page ({e}). Save the page HTML and pass --planner-html.")
    prof, outer, profiles = load_planner(planner_html)
    sections, article_md = article_sections(guide_html) if guide_html else ([], "")

    # choose text sections for the "How the build plays" part of the plan
    guide_sections = []
    for sec in sections:
        t = sec["title"].lower()
        if any(k in t for k in ("introduction", "overview")):
            guide_sections.append({"title": "Build Overview", "text": sec["text"]})
        elif any(k in t for k in ("how it plays", "rotation", "playstyle", "how to play")):
            guide_sections.append({"title": "How it Plays", "text": sec["text"]})
        elif any(k in t for k in ("how it works", "mechanics")):
            guide_sections.append({"title": "How it Works", "text": sec["text"]})
    if not guide_sections and sections:
        guide_sections.append({"title": "Build Overview", "text": sections[0]["text"]})
    if not guide_sections:
        # fall back to the planner's intro notes
        def lex_plain(n):
            return L.rich_text(n)
        intro = lex_plain((outer.get("globalNotes") or {}).get("intro")).strip()
        if intro:
            guide_sections.append({"title": "Build Overview", "text": intro})

    build_paths = list(args.build or [])
    if args.builds_dir:
        build_paths += sorted(glob.glob(os.path.join(args.builds_dir, "*.build")))
    if not build_paths:
        raise SystemExit("No downloaded Maxroll .build files supplied. Open the planner page in a browser, click 'In-game Build Planner' -> 'Export a build file', download each profile, and pass them with --build (or --builds-dir).")
    pairs, leftovers = match_builds(build_paths, profiles)
    for e in leftovers:
        print(f"note: unused .build file (no matching profile): {e['name']}", file=sys.stderr)

    author = pretty_author(gmeta.get("author") or ((outer.get("author") or {}).get("contentCreator")))
    title = args.name or gmeta.get("title") or prof.get("name") or "Maxroll Build"
    title = re.sub(r"\s+", " ", title).strip()
    meta = {
        "source": "maxroll", "name": title, "raw_name": title, "author": author,
        "updated_at": gmeta.get("updated_at") or prof.get("date"), "published_at": None,
        "slug": None, "id": pid, "url": args.url, "planner_url": planner_url,
    }
    matched = [(p, e) for p, e in pairs if e is not None]
    if not matched:
        raise SystemExit("None of the supplied .build files matched a planner profile name. Check the file names / profile list.")
    matched.sort(key=lambda pe: progression_key(pe[0].get("name"), profiles.index(pe[0])))
    outdir = Path(args.out); outdir.mkdir(parents=True, exist_ok=True)
    total = len(matched)
    stages = []
    short = short_title(title)
    for idx, (profile, entry) in enumerate(matched):
        orig = entry["data"]
        lvl = stage_level(profile.get("name") or f"Stage {idx+1}", idx)
        num = idx + 1
        slug = f"{num:02d}-{re.sub(r'[^a-z0-9]+', '-', (profile.get('name') or 'stage').lower()).strip('-') or 'stage'}"
        if args.suffix:
            slug += "-" + args.suffix
        bd = copy.deepcopy(orig)
        passives_clean, dropped = L.clean_passives(bd.get("passives") or [], gd, drop_unknown=True)
        bd["name"] = (f"{short} {num:02d} {lvl['label']}")[:60].strip()
        bd["author"] = author
        bd["link"] = args.url
        prefix = f"Stage {num}/{total} - {lvl['label']} (target level ~{lvl['range']}). {short} by {author}. Source: {args.url}"
        orig_desc = bd.get("description")
        bd["description"] = L.strip_braces(prefix) + (("\n\n" + orig_desc) if orig_desc else "")
        bd["passives"] = passives_clean
        # Keep Maxroll's inventory_slots ids (Maxroll exports charms as Trinket1 x=2..4 and flasks as Flask1 x=0..1).
        bd["inventory_slots"] = bd.get("inventory_slots") or []
        bd["skills"] = bd.get("skills") or []
        val = L.validate_build(bd, gd)
        (outdir / f"{slug}.build").write_text(json.dumps(bd, ensure_ascii=False, indent=2), encoding="utf-8")
        info = gd.node_info
        grouped = {None: [], 1: [], 2: [], 3: []}
        for p in passives_clean:
            inf = info(p)
            grouped.setdefault(inf.get("weapon_set"), []).append(inf)
        steps = parse_steps(passives_clean, gd)
        skills_dec = []
        for s in bd["skills"]:
            if isinstance(s, str):
                s = {"id": s}
            if not isinstance(s, dict):
                continue
            gm = gd.gem(s.get("id", ""))
            supports = []
            for sp in s.get("support_skills") or []:
                sid = sp if isinstance(sp, str) else sp.get("id")
                if sid:
                    supports.append({"id": sid, "name": gd.gem(sid).get("name", sid)})
            skills_dec.append({"id": s.get("id"), "name": gm.get("name", s.get("id")), "level_interval": s.get("level_interval"), "supports": supports, "additional_text": s.get("additional_text")})
        stage = {
            "number": num, "title": profile.get("name") or f"Stage {num}", "slug": slug,
            "level": lvl["level"], "level_range": lvl["range"], "level_range_source": "explicit" if lvl.get("explicit_range") else "heuristic",
            "label": lvl["label"], "files": {"build": f"{slug}.build"},
            "ascendancy": bd.get("ascendancy"), "ascendancy_name": gd.asc_name(bd.get("ascendancy")),
            "description": None, "widget_notes": {},
            "counts": {
                "total": len(passives_clean), "main": len(grouped[None]), "weapon_set_1": len(grouped[1]), "weapon_set_2": len(grouped[2]), "weapon_set_3": len(grouped[3]),
                "ascendancy_nodes": sum(1 for x in grouped[None] if x.get("ascendancy")),
                "notables": sum(1 for x in grouped[None] if x.get("notable") and not x.get("ascendancy")),
                "keystones": [x["name"] for x in grouped[None] if x.get("keystone")],
            },
            "tree_matches_guide_state": {"main": True, "set1": True, "set2": True},
            "dropped_passives": len(dropped), "validation": val,
            "passives": {"main": grouped[None], "weapon_set_1": grouped[1], "weapon_set_2": grouped[2], "weapon_set_3": grouped[3]},
            "priorities": {"main": [], "ascendancy": []},
            "allocation_steps": steps,
            "skills": skills_dec, "skill_priority": [], "equipment_priority": [],
            "inventory_slots": bd["inventory_slots"],
        }
        stages.append(stage)
        print(f"stage {num}: {stage['title']} -> {slug}.build ({len(passives_clean)} passives, {len(skills_dec)} skills, {len(bd['inventory_slots'])} gear hints, {len(steps)} allocation steps) | validation {len(val['errors'])} err / {len(val['warnings'])} warn")
        if val["errors"] or val["warnings"]:
            print("   ", val, file=sys.stderr)

    summary = {
        "source": "maxroll", "url": args.url, "planner_url": planner_url, "planner_id": pid,
        "meta": meta, "strengths": "", "weaknesses": "", "guide_sections": guide_sections,
        "article_markdown": article_md, "stages": stages,
    }
    L.write_json(outdir / "maxroll_summary.json", summary)
    print(f"wrote {outdir / 'maxroll_summary.json'} ({len(stages)} stages; level bands without explicit ranges are heuristic)")


if __name__ == "__main__":
    main()
