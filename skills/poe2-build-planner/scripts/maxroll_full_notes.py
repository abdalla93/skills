#!/usr/bin/env python3
"""Generate a complete-guide notes config for enrich_build_notes.py from a Maxroll summary.

Why: `enrich_build_notes.py` in auto mode embeds only a short stage brief plus the summary's
"How it Scales"/"FAQ"/"Ascendancy" guide sections. A finished guide build should carry ALL the guide
parts a player needs in SolvedExile's Notes tab / the in-game Build Planner, not just a condensed
brief: skill rotations and step explanations, gearing/defence/traps/crafting, campaign progression,
optional leveling uniques, End of Act 4, extra tips / what to cut / 1.0 gem changes, ascendancy,
FAQ, and (for endgame) Prospero's Coins / swords tech / mana sustain / point math / validator notes.

This helper assembles those blocks from:
- the summary's cleaned `guide_sections` (make_maxroll.py now extracts rotations, FAQ, extra narrative
  sections and recent changelog from the guide article + planner noteLists),
- each stage's rendered `widget_notes` (equipment / passives / ascendancy / skills text),
- the stage's structured `rotations`, counts, inventory level bands and validation warnings,
and merges any curated overrides from `--config` (same shape as enrich notes-config: stage fields
`brief`, `scales`, `rotation`, `faq`, `ascendancy`, `extra`, `quest_block`, `source`, `skill_notes`,
plus `descriptions` / `skill_notes` top-level maps). Curated values always win, so you can shorten
the auto text or add per-skill notes.

Usage:
  python maxroll_full_notes.py --summary out/builds/maxroll_summary.json \
      [--guide-html saved-guide.html] [--planner-html saved-planner.html] \
      [--config curated-notes-config.json] --out notes-config.json
  python enrich_build_notes.py --summary out/builds/maxroll_summary.json \
      --notes-config notes-config.json --backup-dir clean-builds
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_maxroll as M  # noqa: E402

DEFAULT_SNAPSHOT: str = "date unknown"
SOURCE_SCRIPT: str = "maxroll_full_notes.py"
CURATED_FIELD_KEYS: tuple[str, ...] = ("brief", "scales", "rotation", "faq", "ascendancy", "extra", "quest_block", "source")


def _fetch_text(url: str) -> str | None:
    """Fetch HTML via make_maxroll, printing a note and returning None on failure."""
    try:
        return M.fetch_html(url)
    except Exception as e:
        print(f"note: could not fetch {url}: {e}", file=sys.stderr)
        return None


def _sections_map(summary: dict[str, Any], args: argparse.Namespace) -> dict[str, str]:
    """Guide sections: fresh extraction when HTML is available, merged over the summary's sections."""
    map_: dict[str, str] = {}
    for s in summary.get("guide_sections") or []:
        if isinstance(s, dict) and s.get("title") and s.get("text"):
            map_[s["title"]] = s["text"]

    guide_html = None
    if args.guide_html:
        guide_html = Path(args.guide_html).read_text(encoding="utf-8", errors="replace")
    else:
        url = args.url or summary.get("url")
        if url and "/build-guides/" in url:
            guide_html = _fetch_text(url)
    planner_html = None
    if args.planner_html:
        planner_html = Path(args.planner_html).read_text(encoding="utf-8", errors="replace")
    else:
        purl = args.planner_url or summary.get("planner_url")
        if purl:
            planner_html = _fetch_text(purl)

    if guide_html:
        sections, _md = M.article_sections(guide_html)
        outer = None
        if planner_html:
            try:
                _prof, outer, _profiles = M.load_planner(planner_html)
            except Exception:
                outer = None
        fresh = M.build_guide_sections(sections, outer)
        for s in fresh:
            map_[s["title"]] = s["text"]
    return map_


def _rotation_arrows(stage: dict[str, Any]) -> str:
    """Render structured stage rotations as '- Label: A (hint) -> B' lines."""
    lines = []
    for rot in stage.get("rotations") or []:
        parts = []
        for it in rot.get("sequence") or []:
            nm = it.get("name")
            hint = it.get("hint")
            if not nm:
                continue
            parts.append(f"{nm} ({hint})" if hint and hint != rot.get("label") else nm)
        if parts:
            lines.append(f"- {rot.get('label') or 'Rotation'}: " + " -> ".join(parts))
    return "\n".join(lines)


def _bands(entries: list[Any] | None, key: str = "level_interval") -> list[tuple[int, int]]:
    """Extract numeric (min, max) level bands from stage entries."""
    out: list[tuple[int, int]] = []
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        li = e.get(key)
        if isinstance(li, list) and len(li) == 2 and all(isinstance(x, (int, float)) for x in li):
            out.append((int(li[0]), int(li[1])))
        elif isinstance(li, (int, float)):
            out.append((int(li), int(li)))
    return out


def _band_summary(bands: list[tuple[int, int]]) -> str:
    """Format unique sorted level bands as '[a-b], [c-d]' (empty when <= 1 band)."""
    uniq = sorted(set(bands))
    if len(uniq) <= 1:
        return ""
    return ", ".join(f"[{a}-{b}]" for a, b in uniq)


def _is_leveling_like(stage: dict[str, Any], idx: int, total: int) -> bool:
    """Classify a stage as leveling-like from variant_type, name keywords, or first-of-many position."""
    vt = (stage.get("variant_type") or "").lower()
    if vt == "leveling":
        return True
    if vt in ("endgame", "alternative"):
        return False
    name = " ".join(str(stage.get(k) or "") for k in ("profile", "title", "label", "code")).lower()
    if re.search(r"\blevel|leveling|campaign|\bact\b", name):
        return True
    return idx == 0 and total > 1


def _auto_brief(summary: dict[str, Any], stage: dict[str, Any]) -> str:
    """Build the automatic stage brief with counts, explicit band, and level note."""
    meta = summary.get("meta") or {}
    c = stage.get("counts") or {}
    bits = []
    if c:
        ws = []
        if c.get("weapon_set_1"):
            ws.append(f"{c['weapon_set_1']} WS1")
        if c.get("weapon_set_2"):
            ws.append(f"{c['weapon_set_2']} WS2")
        if c.get("weapon_set_3"):
            ws.append(f"{c['weapon_set_3']} WS3")
        bits.append(
            f"{c.get('total', 0)} passives ({c.get('main', 0)} main incl. {c.get('ascendancy_nodes', 0)} ascendancy"
            + (", " + ", ".join(ws) if ws else "") + ")"
        )
        bits.append(f"{len(stage.get('skills') or [])} gem groups")
        if stage.get("inventory_slots"):
            bits.append(f"{len(stage['inventory_slots'])} gear hints")
    name = meta.get("name") or meta.get("raw_name") or "Maxroll build"
    author = meta.get("author") or "unknown"
    code = stage.get("code") or stage.get("number")
    title = stage.get("title") or stage.get("label") or ""
    out = f"{name} by {author} - Stage {code} {title}: " + "; ".join(bits) + "."
    rng = stage.get("level_range")
    if rng and (stage.get("level_range_source") or "") == "explicit":
        out += f" Stated level band: {rng}."
    if stage.get("level_note"):
        out += " " + str(stage["level_note"]).strip()
    return out


def build_config(summary: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    """Generate the notes config (auto blocks per stage, curated overrides merge last)."""
    smap = _sections_map(summary, args)
    base: dict[str, Any] = {}
    if args.config:
        base = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
    base_stages = base.get("stages") if isinstance(base.get("stages"), list) or isinstance(base.get("stages"), dict) else {}
    meta = summary.get("meta") or {}
    url = summary.get("url") or ""
    date = str(meta.get("updated_at") or "")[:10] or DEFAULT_SNAPSHOT
    stages = summary.get("stages") or []
    total = len(stages)

    how_titles = [t for t in smap if t.startswith("How it Plays")]
    endgame_title = next((t for t in smap if t.lower().startswith("impale and dps") or ("sandblast" in t.lower() and "impale" in t.lower())), None)
    faq = smap.get("FAQ") or ""
    asc_overview = smap.get("Ascendancy Overview") or ""
    reserved = {"Build Overview", "FAQ", "Ascendancy Overview", "Guide changelog (recent updates)"}
    if endgame_title:
        reserved.add(endgame_title)

    out_stages: dict[str, dict[str, Any]] = {}
    for idx, stage in enumerate(stages):
        code = str(stage.get("code") or stage.get("number") or (idx + 1))
        leveling_like = _is_leveling_like(stage, idx, total)
        wn = stage.get("widget_notes") or {}
        c = stage.get("counts") or {}
        fields: dict[str, Any] = {}

        fields["brief"] = _auto_brief(summary, stage)

        rot_parts: list[str] = []
        arrows = _rotation_arrows(stage)
        if arrows:
            rot_parts.append("ROTATIONS (from the guide):\n" + arrows)
        if leveling_like and how_titles:
            for t in how_titles:
                rot_parts.append(f"{t.replace('How it Plays — ', 'How it Plays - ').upper()} (from the guide):\n" + smap[t])
            if not arrows and wn.get("skills"):
                rot_parts.append("SKILL NOTES (from the guide widget):\n" + wn["skills"])
        elif not leveling_like:
            if endgame_title and smap.get(endgame_title):
                rot_parts.append("ENDGAME SKILLS & ROTATIONS (from the guide):\n" + smap[endgame_title])
            if not arrows and not endgame_title and wn.get("skills"):
                rot_parts.append("ENDGAME SKILLS & ROTATIONS (from the guide widget):\n" + wn["skills"])
        elif wn.get("skills") and not rot_parts:
            rot_parts.append("SKILL NOTES (from the guide widget):\n" + wn["skills"])
        fields["rotation"] = "\n\n".join(rot_parts)

        if faq:
            fields["faq"] = "FAQ (from the guide):\n" + faq

        asc_bits = []
        if c:
            alloc = ", ".join(c.get("ascendancy_notables") or []) or "none listed"
            asc_bits.append(f"ASCENDANCY: allocated notables in this .build: {alloc} ({c.get('ascendancy_nodes', 0)} ascendancy entries).")
        if leveling_like and wn.get("ascendancy"):
            asc_bits.append(wn["ascendancy"].strip())
        elif asc_overview:
            asc_bits.append(asc_overview.strip())
        for a in stage.get("anomalies") or []:
            if isinstance(a, dict) and a.get("type") in ("ascendancy_frontloaded", "missing_ascendancy"):
                asc_bits.append("SOURCE-DATA FLAG: " + (a.get("message") or "").strip())
        fields["ascendancy"] = "\n\n".join(x for x in asc_bits if x)

        # ---------------- extra block ----------------
        extra: list[str] = []
        if wn.get("equipment"):
            extra.append("EQUIPMENT NOTES (from the guide widget):\n" + wn["equipment"].strip())
        if wn.get("passives"):
            extra.append("PASSIVE TREE NOTES (from the guide widget):\n" + wn["passives"].strip())
        # remaining narrative guide sections
        if leveling_like:
            for t, txt in smap.items():
                if t in reserved or t in how_titles or t == endgame_title or t.startswith("How it Plays"):
                    continue
                if "ascendanc" in t.lower():
                    continue
                extra.append(t.upper() + ":\n" + txt)
        else:
            pass
        # bundled gear/skill level bands (one Maxroll export can contain several steps/variants)
        gear_bands = _band_summary(_bands(stage.get("inventory_slots")))
        inv_all = stage.get("inventory_slots") or []
        skill_like = [{"level_interval": s.get("level_interval")} for s in stage.get("skills") or []]
        skill_bands = _band_summary(_bands(skill_like))
        if gear_bands or skill_bands:
            struct = "STAGE FILE STRUCTURE: this .build bundles multiple bands from the Maxroll export."
            if gear_bands:
                struct += f" Gear level intervals: {gear_bands}."
            if skill_bands:
                struct += f" Gem-step level intervals: {skill_bands}."
            extra.append(struct)
        # point math note when total regular entries exceed the cap because weapon-set nodes are included
        reg = c.get("regular_points")
        ws = sum(int(c.get(k) or 0) for k in ("weapon_set_1", "weapon_set_2", "weapon_set_3"))
        if reg and reg > 125 and ws:
            main_regular = (c.get("main") or 0) - (c.get("ascendancy_nodes") or 0)
            extra.append(f"POINT MATH: the {reg} non-ascendancy entries include {ws} weapon-set nodes from the separate weapon-set pool "
                         f"(up to 24). Main tree = {c.get('main')} entries incl. {c.get('ascendancy_nodes')} ascendancy = {main_regular} "
                         "regular main-tree points, within the 123/125 regular budget.")
        for a in stage.get("anomalies") or []:
            if isinstance(a, dict) and a.get("type") == "support_gem_not_in_bundled_db":
                extra.append("VALIDATOR NOTE: " + (a.get("message") or "").strip())
        fields["extra"] = "\n\n".join(x for x in extra if x)

        fields["source"] = (f"Source: Maxroll guide '{meta.get('name') or meta.get('raw_name') or 'Maxroll'}' by {meta.get('author') or 'unknown'}, "
                            f"{url} (planner {summary.get('planner_id') or '?'}; checked {date}).")

        # ---------------- merge curated base config ----------------
        override = None
        if isinstance(base_stages, dict):
            override = base_stages.get(code) or base_stages.get(str(stage.get("slug") or ""))
        elif isinstance(base_stages, list):
            for c0 in base_stages:
                if not isinstance(c0, dict):
                    continue
                keys = [str(c0.get(k)) for k in ("code", "slug", "title", "label", "match") if c0.get(k) is not None]
                if any(k in keys for k in (code, str(stage.get("slug") or ""), str(stage.get("title") or ""), str(stage.get("label") or ""))):
                    override = c0
                    break
        if isinstance(override, dict):
            for k in CURATED_FIELD_KEYS:
                if override.get(k) is not None and str(override.get(k)).strip() != "":
                    fields[k] = override[k]
            if isinstance(override.get("skill_notes"), dict):
                fields["skill_notes"] = override["skill_notes"]
        # base top-level skill_notes / descriptions maps apply via enrich's own lookup; copy them through
        out_stages[code] = fields

    cfg = {
        "guide_url": base.get("guide_url") or url,
        "snapshot": base.get("snapshot") or date,
        "stages": out_stages,
        "source_script": SOURCE_SCRIPT,
    }
    for k in ("descriptions", "skill_notes"):
        if isinstance(base.get(k), dict):
            cfg[k] = base[k]
    return cfg


def main() -> None:
    """Generate notes-config.json from a Maxroll summary + optional HTML / curated config."""
    ap = argparse.ArgumentParser(description="Generate a complete-guide notes config for Maxroll summaries")
    ap.add_argument("--summary", required=True, help="maxroll_summary.json")
    ap.add_argument("--guide-html", default=None, help="saved Maxroll guide HTML (optional; else fetched from summary url)")
    ap.add_argument("--planner-html", default=None, help="saved Maxroll planner HTML (optional; else fetched from planner_url)")
    ap.add_argument("--url", default=None, help="override guide URL for fetching/HTML")
    ap.add_argument("--planner-url", default=None, help="override planner URL for fetching HTML")
    ap.add_argument("--config", default=None, help="curated overrides (curated values win over auto blocks)")
    ap.add_argument("--out", required=True, help="output notes-config.json path")
    args = ap.parse_args()

    summary = json.loads(Path(args.summary).read_text(encoding="utf-8-sig"))
    cfg = build_config(summary, args)
    Path(args.out).write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {args.out}")
    for code, st in cfg["stages"].items():
        total = sum(len(st.get(k) or "") for k in ("brief", "scales", "rotation", "faq", "ascendancy", "extra", "source"))
        print(f"stage {code}: approx description {total} chars "
              f"(brief {len(st.get('brief') or '')}, rotation {len(st.get('rotation') or '')}, faq {len(st.get('faq') or '')}, "
              f"ascendancy {len(st.get('ascendancy') or '')}, extra {len(st.get('extra') or '')}; "
              f"skill_notes {len(st.get('skill_notes') or {})})")
    if not any(st.get("skill_notes") for st in cfg["stages"].values()):
        print("note: no per-skill notes generated — supply curated skill_notes via --config if wanted (enrich applies them per gem name/id).")


if __name__ == "__main__":
    main()
