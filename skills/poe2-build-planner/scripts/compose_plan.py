#!/usr/bin/env python3
"""Compose a step-by-step PoE2 build plan (Markdown) from one or more guide summaries
(Mobalytics or Maxroll) and, optionally, a poe.ninja endgame summary.

Modes:
  - Guide-only: --guide <summary.json> (no --endgame)
  - Multi-source / multi-planner: repeat --guide for each source, in play order. Stages from
    each source are concatenated; per-stage config (code, parallel_group, variant_type, route)
    drives parallel options (e.g. 03a / 03b) and alternative routes.
  - Guide + poe.ninja endgame: --endgame poeninja_summary.json adds the poe.ninja snapshot and
    transition/pivot section.

Examples:
  python compose_plan.py --guide out/builds/mobalytics_summary.json --out out
  python compose_plan.py --guide out-low/builds/maxroll_summary.json \\
      --guide out-high/builds/maxroll_summary.json --out out --builds-subdir builds/
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poe2lib as plib

SLOT_NAMES: dict[str, str] = {
    "Weapon1": "Weapon (set 1)", "Weapon2": "Weapon (set 2)", "Offhand1": "Off-hand (set 1)", "Offhand2": "Off-hand (set 2)",
    "Weapon3": "Weapon (set 3)", "Offhand3": "Off-hand (set 3)", "Helm1": "Helmet", "BodyArmour1": "Body armour",
    "Gloves1": "Gloves", "Boots1": "Boots", "Amulet1": "Amulet", "Ring1": "Ring 1", "Ring2": "Ring 2", "Ring3": "Ring 3", "Belt1": "Belt",
}
FLASK_SLOTS: list[str] = ["Life flask", "Mana flask", "Charm 1", "Charm 2", "Charm 3"]
PLANNER_SLOT_LABELS: dict[str, str] = {
    "Weapon": "Weapon (set 1)", "Offhand": "Off-hand (set 1)", "Weapon2": "Weapon (set 2)", "Offhand2": "Off-hand (set 2)",
    "Weapon3": "Weapon (set 3)", "Offhand3": "Off-hand (set 3)", "Helm": "Helmet", "Helmet": "Helmet",
    "BodyArmour": "Body armour", "Body": "Body armour", "Gloves": "Gloves", "Boots": "Boots", "Belt": "Belt",
    "Amulet": "Amulet", "Ring": "Ring 1", "Ring2": "Ring 2", "Ring3": "Ring 3",
    "Flask1": "Life flask", "Flask2": "Mana flask", "Charm1": "Charm 1", "Charm2": "Charm 2", "Charm3": "Charm 3",
    "Charm4": "Charm 4", "Charm5": "Charm 5", "Charm6": "Charm 6",
}
ANOMALY_LABELS: dict[str, str] = {
    "missing_ascendancy": "Missing ascendancy in this export",
    "ascendancy_frontloaded": "Campaign ascendancy front-loading",
    "stale_widget_note_nodes": "Stale planner note text (cross-checked against 1.0 tree)",
    "gear_hints_missing": "0 gear hints in the `.build`",
    "gear_injected": "Gear hints injected from gear reference",
    "gear_tooltip_missing": "Gear tooltip not captured",
    "priority_list_mismatch": "Guide-state priorityList disagrees with the `.build`",
    "priority_list_stale_names": "Guide-state priorityList uses old names",
    "tree_mismatch": "Downloaded `.build` differs from guide state",
    "support_gem_not_in_bundled_db": "Support gem missing from bundled gem database",
}
WIDGET_LABELS: dict[str, str] = {
    "descriptionPoeEquipment": "Gear rules",
    "descriptionPoeSkillGems": "Skill gems / rotations",
    "descriptionPoe2PassiveTree": "Passive tree notes",
    "descriptionPoe2AtlasTree": "Atlas notes",
    "descriptionPoeSquire": "Squire notes",
    "skills": "Skill / rotation notes",
    "equipment": "Equipment notes",
    "ascendancy": "Ascendancy notes",
}
MAX_GEAR_MODS: int = 4
MAX_GEAR_REF_MODS: int = 6
MAX_GEAR_REF_PRIORITY: int = 6
MAX_GEAR_REF_STATS: int = 5
MAX_ENDGAME_MODS: int = 5
STAGE_STEP_CHUNK_SIZE: int = 10


# ---------------------------------------------------------------------------
# Slot / formatting helpers
# ---------------------------------------------------------------------------

def slot_label(entry: dict[str, Any]) -> str:
    """Human-readable inventory slot label for a .build inventory slot entry."""
    iid = entry.get("inventory_id", "")
    x = int(entry.get("slot_x", 0) or 0)
    if iid == "Flask1":
        return FLASK_SLOTS[x] if 0 <= x < len(FLASK_SLOTS) else f"Flask1 x={x}"
    if iid in ("Charm1", "Charm2", "Charm3"):
        idx = {"Charm1": 2, "Charm2": 3, "Charm3": 4}[iid] + x
        return FLASK_SLOTS[idx] if idx < len(FLASK_SLOTS) else f"{iid} x={x}"
    if iid == "Trinket1":
        if 2 <= x < 2 + 3:
            return FLASK_SLOTS[x]
        return f"Trinket x={x}"
    return SLOT_NAMES.get(iid, iid)


def plain_markup(text: str | None) -> str:
    """Strip HTML tags/braces and decode common HTML entities for terminal-safe display."""
    s = re.sub(r"<[^>]+>", "", text or "")
    s = s.replace("{", "").replace("}", "")
    s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&#x27;", "'")
    s = s.replace("\r", "\n")
    return s


def cell(text: Any) -> str:
    """Escape a value for a Markdown table cell."""
    return re.sub(r"\s+", " ", str(text or "")).replace("|", "\\|").strip()


def strip_num(s: str | None) -> str:
    """Remove a leading 'N. ' numbering prefix from a tooltip/mod line."""
    return re.sub(r"^\d+\.\s*", "", (s or "").strip())


def _band_text(li: Any) -> str:
    """Render a level_interval ([lo, hi] or int) as 'Lv lo-hi' (or '' when absent)."""
    if isinstance(li, (list, tuple)) and len(li) == 2:
        lo, hi = li
        if isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
            return f"Lv {int(lo)}-{int(hi)}"
    if isinstance(li, (int, float)):
        return f"Lv {int(li)}"
    return ""


def gear_rows(inv: list[dict[str, Any]], max_mods: int = MAX_GEAR_MODS) -> list[tuple[str, str, str, str]]:
    """Convert inventory slots into (slot, title, mods, band) table rows."""
    rows = []
    for e in inv:
        raw = plain_markup(e.get("additional_text") or "")
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        title = e.get("unique_name") or (lines[0] if lines else "(empty)")
        mods = []
        for ln in lines[1:]:
            if set(ln) <= {"-", "=", " ", "_"}:
                continue
            if ln.lower() in ("stat priority", "stat priorities", "priority"):
                continue
            m = strip_num(ln)
            if not m or m.startswith("Bonded:"):
                continue
            mods.append(m)
        band = _band_text(e.get("level_interval"))
        rows.append((slot_label(e), title, "; ".join(mods[:max_mods]) + ("; ..." if len(mods) > max_mods else ""), band))
    return rows


def promo_filter(text: str | None) -> str:
    """Drop promotional self-plug lines from guide text."""
    drop = ("Come chill", "Click HERE", "Watch me LIVE", "Join our Discord", "Find my video", "This will be developed")
    return "\n".join(ln for ln in (text or "").splitlines() if not any(p in ln for p in drop)).strip()


def fmt_passive_diff(arr: list[dict[str, Any]]) -> str:
    """Format passive diff items: key notables/keystones first, then filler name counts."""
    key = [x for x in arr if x.get("notable") or x.get("keystone")]
    filler = []
    for x in arr:
        if x.get("notable") or x.get("keystone"):
            continue
        filler.append((x.get("name") or "?") + (" (asc)" if x.get("ascendancy") else ""))
    parts = []
    if key:
        parts.append("key nodes: " + ", ".join(f"{x['name']} (keystone)" if x.get("keystone") else x["name"] for x in key))
    if filler:
        counts = Counter(filler)
        parts.append("filler: " + ", ".join(f"{k}" + (f" x{v}" if v > 1 else "") for k, v in counts.items()))
    return "; ".join(parts) if parts else "—"


def counts_text(c: dict[str, Any]) -> str:
    """Render passive counts as 'total total = main/asc + WS1 + WS2 (+ WS3)'."""
    bits = [f"{c['main']} main/asc", f"{c.get('weapon_set_1', 0)} WS1", f"{c.get('weapon_set_2', 0)} WS2"]
    if c.get("weapon_set_3"):
        bits.append(f"{c['weapon_set_3']} WS3")
    return f"{c['total']} total = " + " + ".join(bits)


def fmt_steps(steps: list[dict[str, Any]], ws: int | None, chunk: int = STAGE_STEP_CHUNK_SIZE) -> list[str]:
    """Render allocation steps for one weapon set in chunks of `chunk`."""
    sel = [x for x in steps if x.get("weapon_set") == ws]
    if not sel:
        return []
    out = []
    for i in range(0, len(sel), chunk):
        part = sel[i:i + chunk]
        lo, hi = i + 1, i + len(part)
        label = f"Steps {lo}–{hi}" if hi > lo else f"Step {lo}"
        out.append(f"{label}: " + " → ".join(x.get("name") or x.get("id") or "?" for x in part))
    return out


def stage_code(s: dict[str, Any]) -> str:
    """Return a stage's display code (configured code or numeric number)."""
    c = s.get("code")
    if c is not None and str(c).strip():
        return str(c).strip()
    return str(s.get("number", "?"))


def stage_regular_points(s: dict[str, Any]) -> int:
    """Return regular (non-ascendancy) passive point count, with fallback from total counts."""
    c = s.get("counts") or {}
    if c.get("regular_points") is not None:
        return c.get("regular_points")
    return (c.get("total") or 0) - (c.get("ascendancy_nodes") or 0)


def level_source_kind(s: dict[str, Any]) -> str:
    """Classify a stage's level band source as explicit, derived or unknown."""
    src = (s.get("level_range_source") or "").lower()
    if src in ("explicit", "title"):
        return "explicit"
    if src in ("derived", "heuristic", "config"):
        return "derived"
    if s.get("level_range"):
        return "derived"
    return "unknown"


def rng_text(rng: Any) -> str:
    """Strip a leading '~' from a level range string."""
    return re.sub(r"^~\s*", "", str(rng or "")).strip()


def level_display(s: dict[str, Any]) -> str:
    """Render a compact level target for stage tables/options (point-math estimate when unknown)."""
    rng = rng_text(s.get("level_range"))
    kind = level_source_kind(s)
    if rng and kind == "explicit":
        return f"~{rng}"
    if rng and kind == "derived":
        return f"~{rng} (derived)"
    if rng:
        return f"~{rng}"
    pm = plib.point_math(stage_regular_points(s))
    lvl = pm.get("level_with_24_campaign") or pm.get("level_with_26_campaign")
    if lvl:
        return f"not stated (point math ~Lv {lvl})"
    return "not stated"


def level_paragraph(s: dict[str, Any]) -> str:
    """Build the stage 'Goal & level band' paragraph with level source and point math."""
    rng = rng_text(s.get("level_range"))
    kind = level_source_kind(s)
    note = s.get("level_note")
    bits = []
    origin = (s.get("level_range_origin") or "").strip().lower()
    if kind == "explicit" and rng:
        if origin == "planner profile metadata":
            bits.append(f"Level range taken from planner profile metadata (buildMetadata.minLevel; Maxroll's export panel labels the profile 'Lv.{rng}'): ~{rng}.")
        elif origin == "config":
            bits.append(f"Level range marked explicit in the stage config (level_source explicit): ~{rng}.")
        else:
            bits.append(f"Level range taken from the guide/variant title: ~{rng}.")
    elif kind == "derived" and rng:
        bits.append(f"Target band ~{rng} is **derived/user-configured**, not stated in the variant title" + (f" — {note}" if note else "."))
    else:
        bits.append("The source export gives no character-level band for this stage" + (f" ({note})" if note else "") + ".")
    pm = plib.point_math(stage_regular_points(s))
    regular = pm.get("regular_points")
    if regular is not None and regular > 0:
        txt = (f"Point math: **{regular} non-ascendancy passive entries** in this `.build` (main tree + weapon-set nodes; the 8 ascendancy points are separate). "
               f"99 level-up points (Lv 2–100) + 24 standard campaign points = 123 max regular points (125 with the two extra single-point rewards).")
        if pm.get("over_budget"):
            txt += " This total exceeds the 125-point maximum — the export may double-count points or treat weapon-set points separately; treat any level estimate as unreachable as written."
        else:
            chunks = []
            if pm.get("level_with_24_campaign"):
                chunks.append(f"~Lv {pm['level_with_24_campaign']} with all 24 standard campaign points")
            if pm.get("level_with_26_campaign"):
                chunks.append(f"~Lv {pm['level_with_26_campaign']} with 26 campaign points")
            if chunks:
                txt += " Derived estimate: " + "; ".join(chunks) + "."
            elif regular <= 24:
                txt += " Early-game total (fewer points than the campaign rewards alone); no reliable level estimate from the total."
        bits.append(txt)
    return " ".join(bits)


def anomaly_text(a: Any) -> str:
    """Return the textual message for an anomaly dict or string."""
    if isinstance(a, dict):
        return a.get("message") or a.get("type") or str(a)
    return str(a)


def anomaly_label(a: Any) -> str:
    """Return the human-readable label for an anomaly dict's type."""
    typ = a.get("type") if isinstance(a, dict) else ""
    return ANOMALY_LABELS.get(typ, typ.replace("_", " ").capitalize() or "Flag")


def passive_signature(s: dict[str, Any]) -> frozenset[tuple[Any, Any]]:
    """Set of (node id, weapon_set) pairs allocated by a stage."""
    out = set()
    for key, ws in (("main", None), ("weapon_set_1", 1), ("weapon_set_2", 2), ("weapon_set_3", 3)):
        for x in (s.get("passives") or {}).get(key) or []:
            out.add((x.get("id"), ws))
    return frozenset(out)


def passive_changes(a: dict[str, Any], b: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (removed, added) passive info lists from stage a to stage b."""
    ka, kb = passive_signature(a), passive_signature(b)
    removed = ka - kb
    added = kb - ka

    def names_for(keys: set[tuple[Any, Any]]) -> list[dict[str, Any]]:
        name_by = {}
        for st in (a, b):
            for key, ws in (("main", None), ("weapon_set_1", 1), ("weapon_set_2", 2), ("weapon_set_3", 3)):
                for x in (st.get("passives") or {}).get(key) or []:
                    name_by.setdefault((x.get("id"), ws), x)
        return [name_by.get(k) or {"name": k[0], "id": k[0]} for k in keys]
    return names_for(removed), names_for(added)


def _skill_id_map(s: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Map skill id -> skill entry for a stage."""
    return {sk["id"]: sk for sk in s.get("skills") or []}


def skill_changes(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    """Return list of human-readable skill/support changes from a to b."""
    sa, sb = _skill_id_map(a), _skill_id_map(b)
    out = []
    added = [sb[k]["name"] for k in sb if k not in sa]
    dropped = [sa[k]["name"] for k in sa if k not in sb]
    if added:
        out.append("added skill(s): " + ", ".join(added))
    if dropped:
        out.append("dropped skill(s): " + ", ".join(dropped))
    for k in sb:
        if k not in sa:
            continue
        old = [x["name"] for x in sa[k].get("supports") or []]
        new = [x["name"] for x in sb[k].get("supports") or []]
        add = [x for x in new if x not in old]
        drop = [x for x in old if x not in new]
        if add or drop:
            bits = []
            if add:
                bits.append("add " + ", ".join(add))
            if drop:
                bits.append("drop " + ", ".join(drop))
            out.append(f"{sb[k]['name']}: " + "; ".join(bits))
    return out


def gear_name_map(s: dict[str, Any]) -> dict[str, str]:
    """Map slot label -> displayed item name (inventory slots, else gear reference)."""
    out = {}
    for e in s.get("inventory_slots") or []:
        slot = slot_label(e)
        lines = [ln.strip() for ln in plain_markup(e.get("additional_text") or "").splitlines() if ln.strip()]
        name = e.get("unique_name") or (lines[0] if lines else "(empty)")
        out[slot] = name
    if not out:
        ref = s.get("gear_reference") or {}
        for it in ref.get("items") or []:
            slot = PLANNER_SLOT_LABELS.get(it.get("slot"), it.get("slot") or "?")
            nm = it.get("name") or it.get("unique_id") or it.get("base") or "?"
            base = it.get("planner_base") or it.get("base") or ""
            if it.get("source") == "tooltip" and base and base != nm:
                nm = f"{nm} ({base})"
            out[slot] = nm
    return out


def gear_changes(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    """Return human-readable gear slot changes from stage a to stage b."""
    ga, gb = gear_name_map(a), gear_name_map(b)
    if ga == gb:
        return []
    out = []
    for slot in sorted(set(ga) | set(gb)):
        if ga.get(slot) == gb.get(slot):
            continue
        if slot in ga and slot in gb:
            out.append(f"{slot}: {ga[slot]} → {gb[slot]}")
        elif slot in gb:
            out.append(f"{slot}: + {gb[slot]}")
        else:
            out.append(f"{slot}: - {ga[slot]}")
    return out


def comparison_lines(base: dict[str, Any], cur: dict[str, Any]) -> list[str]:
    """Compare two related stages (parallel option or same-tree variant) without claiming a respec."""
    lines = []
    pb, pc = passive_signature(base), passive_signature(cur)
    if pb == pc:
        lines.append(f"**Passive tree:** identical to {stage_code(base)} ({len(pc)} entries).")
    else:
        rem, add = passive_changes(base, cur)
        lines.append(f"**Passive tree:** differs from {stage_code(base)} — {len(pb & pc)} same, {len(rem)} removed, {len(add)} added.")
        if rem:
            lines.append(f"- Removed vs {stage_code(base)}: {fmt_passive_diff(rem)}.")
        if add:
            lines.append(f"- Added vs {stage_code(base)}: {fmt_passive_diff(add)}.")
    sch = skill_changes(base, cur)
    if sch:
        lines.append(f"**Skill / support differences vs {stage_code(base)}:** " + "; ".join(sch) + ".")
    else:
        lines.append(f"**Skills and supports:** identical to {stage_code(base)}.")
    gch = gear_changes(base, cur)
    if gch:
        lines.append(f"**Gear differences vs {stage_code(base)}:** " + "; ".join(gch) + ".")
    elif gear_name_map(base) or gear_name_map(cur):
        lines.append(f"**Gear:** identical to {stage_code(base)}.")
    wa = (base.get("widget_notes") or {}).get("descriptionPoeSkillGems") or (base.get("widget_notes") or {}).get("skills") or ""
    wb = (cur.get("widget_notes") or {}).get("descriptionPoeSkillGems") or (cur.get("widget_notes") or {}).get("skills") or ""
    if wa or wb:
        lines.append("**Rotation / skill notes:** " + ("identical to " + stage_code(base) + "." if wa == wb else f"differ from {stage_code(base)} (see each stage's widget notes)."))
    if base.get("description") or cur.get("description"):
        lines.append("**Variant description:** " + ("identical." if (base.get("description") or "") == (cur.get("description") or "") else "differs (see each stage's variant description)."))
    return lines


def fmt_gear_reference(s: dict[str, Any]) -> list[str]:
    """Render the gear reference (planner state + browser tooltips) for a stage whose .build has 0 inventory_slots."""
    ref = s.get("gear_reference") or {}
    items = ref.get("items") or []
    if not items:
        return []
    out = []
    out.append(f"**Gear reference (NOT in the `.build` — Maxroll's export has 0 `inventory_slots`):** source = `{ref.get('source')}`. "
               "Extracted from the planner state and/or browser hover tooltips; the `.build` stays item-less unless `--inject-gear` was used.")
    out.append("")
    out.append("| Slot | Item (name · base · iLvl / requirement) | Key mods (hover tooltip) | Stat priority (hover tooltip) |")
    out.append("|---|---|---|---|")
    for it in items:
        slot = PLANNER_SLOT_LABELS.get(it.get("slot"), it.get("slot") or "?")
        if it.get("source") == "tooltip":
            nm = it.get("name") or "?"
            base = it.get("base") or ""
            item_txt = f"**{nm}**" + (f" — {base}" if base and base != nm else "")
            meta_bits = []
            if it.get("item_level"):
                meta_bits.append(f"iLvl {it['item_level']}")
            if it.get("req_level"):
                meta_bits.append(f"req Lv {it['req_level']}" + (f" ({it.get('requirements')})" if it.get("requirements") and False else ""))
            if it.get("rarity"):
                meta_bits.append(str(it["rarity"]).title())
            if it.get("quality"):
                meta_bits.append(f"Q{it['quality']}%")
            if meta_bits:
                item_txt += f" ({', '.join(meta_bits)})"
            mods = it.get("mods") or []
            mods_txt = "; ".join(mods[:MAX_GEAR_REF_MODS]) + ("; ..." if len(mods) > MAX_GEAR_REF_MODS else "")
            prio = it.get("stat_priority") or []
            prio_txt = "; ".join(f"{i + 1}. {p}" for i, p in enumerate(prio[:MAX_GEAR_REF_PRIORITY])) + ("; ..." if len(prio) > MAX_GEAR_REF_PRIORITY else "")
        else:
            nm = it.get("name") or "(unnamed in planner state)"
            uid = f", unique id `{it['unique_id']}`" if it.get("unique_id") else ""
            base = it.get("base") or it.get("planner_base") or ""
            item_txt = f"{nm} — {base}" if base else nm
            meta_bits = []
            if it.get("rarity"):
                meta_bits.append(str(it["rarity"]).title())
            if it.get("item_level"):
                meta_bits.append(f"iLvl {it['item_level']}")
            item_txt += f" (planner state only{uid}" + (f"; {', '.join(meta_bits)}" if meta_bits else "") + "; hover tooltip not captured)"
            stats = it.get("stats") or []
            mods_txt = "internal stat ids: " + "; ".join(f"{x['stat']}={x['value']}" for x in stats[:MAX_GEAR_REF_STATS]) + ("; ..." if len(stats) > MAX_GEAR_REF_STATS else "") if stats else "—"
            prio_txt = "—"
        out.append(f"| {slot} | {cell(item_txt)} | {cell(mods_txt) or '—'} | {cell(prio_txt) or '—'} |")
    out.append("")
    if ref.get("missing_tooltip_slots"):
        out.append("Slots without hover-tooltip capture: **" + ", ".join(ref["missing_tooltip_slots"]) + "**. "
                   "Resolve them in the planner UI (for `Weapon2`, click the paperdoll swap button `.equipment_SwapButton__JHw3j`, then hover the weapon slot) and re-run with `--gear-json`; see `references/browser-recipes.md` §3.")
        out.append("")
    return out


def fmt_jewels_coins(s: dict[str, Any]) -> list[str]:
    """Render planner-state jewels and coins lines for a stage (not representable in .build)."""
    out = []
    jewels = s.get("jewels") or []
    if jewels:
        bits = []
        for j in jewels:
            nm = j.get("name") or j.get("slug") or "?"
            if j.get("unique"):
                bits.append(f"**{nm}** (unique jewel" + (f", node `{j['node']}`" if j.get("node") else "") + ")")
            else:
                bits.append(f"rare **{nm}** jewel" + (f" (base `{j.get('slug')}`, node `{j.get('node')}`)" if j.get("node") else ""))
        out.append("**Jewels (from planner state — not in the `.build`):** " + "; ".join(bits) + ".")
    coins = s.get("coins")
    if coins:
        out.append("**Coins (from planner state):** `" + json.dumps(coins, ensure_ascii=False) + "`")
    return out


# ---------------------------------------------------------------------------
# Source, route and section rendering helpers
# ---------------------------------------------------------------------------

def _prepare_sources(guides: list[dict[str, Any]], guide_paths: list[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Copy stages and build per-source records (tag, labels, route) in guide order."""
    sources = []
    all_stages = []
    for gi, G in enumerate(guides):
        meta = G.get("meta") or {}
        src = G.get("source") or meta.get("source") or "guide"
        raw_title = meta.get("raw_name") or meta.get("name") or Path(guide_paths[gi]).stem
        rec = {
            "idx": len(sources), "tag": f"S{len(sources) + 1}", "summary": G, "meta": meta, "source": src,
            "source_label": {"maxroll": "Maxroll", "mobalytics": "Mobalytics", "poe.ninja": "poe.ninja"}.get(src, src.title()),
            "raw_title": raw_title, "url": G.get("url") or meta.get("url") or "",
            "route": G.get("route") or {}, "stages": [],
        }
        for i, st in enumerate(G.get("stages") or []):
            s = dict(st)
            s["_source_idx"] = rec["idx"]
            s["_source_tag"] = rec["tag"]
            s["_source_label"] = rec["source_label"]
            s["_source_title"] = raw_title
            s["_guide_index"] = gi
            s.setdefault("number", i + 1)
            s["_regular_points"] = stage_regular_points(s)
            rec["stages"].append(s)
            all_stages.append(s)
        sources.append(rec)
    return sources, all_stages


def _build_routes(
    sources: list[dict[str, Any]],
    multi_sources: bool,
) -> tuple[list[dict[str, Any]], bool]:
    """Group sources into routes by shared route name and precompute parallel groups."""
    # Routes: sources that share a route name are one continuous route; distinct route names are alternative routes.
    routes = []
    for src in sources:
        r = src["route"] or {}
        rname = r.get("name")
        if rname is None:
            key = "__combined__" if multi_sources else "__single__"
            rname = "Combined route" if multi_sources else None
        else:
            key = str(rname)
        route = next((x for x in routes if x["key"] == key), None)
        if route is None:
            route = {"key": key, "name": rname, "role": r.get("role"), "note": r.get("note"), "sources": [], "stages": []}
            routes.append(route)
        elif not route.get("role") and r.get("role"):
            route["role"] = r.get("role")
        route["sources"].append(src)
        for s in src["stages"]:
            s["_route_name"] = rname
            route["stages"].append(s)
    multi_routes = len(routes) > 1

    # Parallel groups (same non-null parallel_group within a route)
    for route in routes:
        groups = {}
        for s in route["stages"]:
            pg = s.get("parallel_group")
            if pg:
                groups.setdefault(str(pg), []).append(s)
        route["parallel_groups"] = {k: v for k, v in groups.items() if len(v) > 1}
        group_by_stage = {}
        for k, arr in route["parallel_groups"].items():
            for s in arr:
                group_by_stage[id(s)] = k
        route["group_by_stage"] = group_by_stage
    return routes, multi_routes


def _any_pob_available(sources: list[dict[str, Any]]) -> Any:
    """Return truthy when any source summary carries a PoB2 code."""
    return any((s["meta"].get("pob_code_available") or (s["meta"].get("pob_code") and str(s["meta"].get("pob_code")).strip())) for s in sources)


def _render_header(
    w: Any,
    args: argparse.Namespace,
    sources: list[dict[str, Any]],
    guides: list[dict[str, Any]],
    routes: list[dict[str, Any]],
    E: dict[str, Any] | None,
    em: dict[str, Any] | None,
    multi_sources: bool,
    multi_routes: bool,
) -> None:
    """Render the plan title and introductory framing paragraphs."""
    if args.title:
        title_line = args.title
    else:
        base_title = " + ".join(s["raw_title"] for s in sources)
        title_line = f"# PoE 2 Step-by-Step Build Plan: {base_title}" + (f" -> Endgame {em['ascendancy']}" if E else "")
        if not title_line.startswith("#"):
            title_line = "# " + title_line
    if not title_line.startswith("#"):
        title_line = "# " + title_line
    w(title_line)
    w("")
    if E:
        w("A complete, stage-by-stage path from character creation to the endgame snapshot. Each stage has a **game `.build` file** for the in-game Build Planner; the guide stages import into **SolvedExile** as guide builds, and the final stage includes the exact **PoB2 code** for full SolvedExile/PoB2 calculations.")
    elif multi_sources:
        w(f"A stage-by-stage **game `.build` plan** composed from {len(guides)} sources. Each stage file goes into the in-game Build Planner folder (or account upload); the same `.build` files import into **SolvedExile** as guide builds. No separate endgame PoB2 snapshot was supplied, so the plan ends at the supplied guide/planner targets.")
    else:
        w("A stage-by-stage **game `.build` plan** from the guide. Each stage file goes into the in-game Build Planner folder (or account upload); the same `.build` files import into **SolvedExile** as guide builds. No separate endgame PoB2 snapshot was supplied, so this plan ends at the guide's final variant.")
    if multi_routes or any(r["parallel_groups"] for r in routes):
        bits = []
        if multi_routes:
            bits.append(f"{len(routes)} routes are alternative paths (pick one route)")
        if any(r["parallel_groups"] for r in routes):
            bits.append("parallel/alternative endgame options are labelled with the same stage number and letter suffixes (e.g. 03a / 03b) — pick one option, they are not a sequential chain")
        w("")
        w("**How to read this plan:** " + "; ".join(bits) + ".")
    w("")


def _render_sources(
    w: Any,
    sources: list[dict[str, Any]],
    all_stages: list[dict[str, Any]],
    E: dict[str, Any] | None,
    em: dict[str, Any] | None,
) -> None:
    """Render the Sources section, format-appropriate dates, active variants and level-band note."""
    # ------------------------------------------------------------------ sources
    w("## Sources (PoE 2 1.0; dates from source snapshots)")
    w("")
    for src in sources:
        meta_i = src["meta"]
        G = src["summary"]
        author = meta_i.get("author") or "Unknown"
        date_txt = ""
        upd = meta_i.get("updated_at")
        if upd:
            date_txt = f" — updated `{str(upd)[:10] if len(str(upd)) == 10 else str(upd)}`"
            if meta_i.get("updated_at_source") == "page_observed_cli":
                date_txt += " (page-observed date)"
        if meta_i.get("planner_timestamp"):
            date_txt += f" (planner profile timestamp `{meta_i.get('planner_timestamp')}` UTC; Maxroll displays dates in the viewer's local timezone, so the page can show the previous day)"
        stage_list = ", ".join(f"`{stage_code(s)}` {s.get('title')}" for s in src["stages"])
        line = f"- **Guide build — {src['source_label']} `{src['tag']}`:** [{src['raw_title']}]({src['url']}) by **{author}**{date_txt}. Variants/profiles used: {stage_list}."
        av = G.get("active_variant")
        if av:
            if av.get("matched") and av.get("title"):
                line += f" The supplied URL selects active variant **`{av['title']}`** (id `{av.get('id')}`)."
            else:
                line += f" The supplied URL selects active variant id `{av.get('id')}` (not found among exported variants)."
            if av.get("preview_variant_title") and str(av.get("preview_variant_id")) != str(av.get("id")):
                line += f" (Guide preview default was `{av['preview_variant_title']}`.)"
        if src["source"] == "mobalytics" and not meta_i.get("pob_code_available", bool(meta_i.get("pob_code"))):
            line += " Mobalytics `pobCode` is empty and the Path of Building Code widget has no code."
        if meta_i.get("description"):
            line += f" Page description: “{meta_i['description']}”."
        w(line)
    if E:
        w(f"- **Endgame target:** [{em['author']} — poe.ninja snapshot]({E['url']}) — **Level {em['level']} {em['ascendancy']}** ({em.get('class')}), gear/links/passive tree taken from poe.ninja's PoB2 export.")
    w("- **Tree names / gem IDs:** GGG's 1.0 passive-tree export (`grindinggear/poe2-skilltree-export`) and Path of Building 2's 1.0 gem data.")
    w("")
    if any(level_source_kind(s) != "explicit" for s in all_stages):
        w("> **Level-band note:** Only level ranges written in a variant title, in the planner profile metadata (`buildMetadata.minLevel`: Maxroll's export panel shows the profile as `<name> (Lv.N+)`), or marked `explicit` in config are stated by the source. Bands labelled **derived** are estimates from the stage config or passive-point arithmetic; **not stated** means the source export has no character-level label (Maxroll `.build` files typically tag every entry `level_interval: [0, 100]`, though one export can bundle several gear/skill level bands). **Point math:** 99 points from levels 2–100 + 24 standard campaign quest points (26 with the two extra single-point rewards) = up to **123 / 125 regular points**; the **8 ascendancy points are separate** (4 in the campaign + 4 from endgame trials).")
        w("")


def _render_format_reality(
    w: Any,
    sources: list[dict[str, Any]],
    E: dict[str, Any] | None,
    all_stages: list[dict[str, Any]],
    any_pob: Any,
) -> None:
    """Render the format reality check and PoB2-code / embedded-notes availability paragraphs."""
    # ------------------------------------------------------------------ format reality
    w("## Format reality check")
    w("")
    w("| Thing | What it is | Use it in |")
    w("|---|---|---|")
    w("| `.build` (JSON) | GGG's official Build Planner format. Highlights passives, ascendancy, gems/supports and gear hints in the game. | Path of Exile 2. Also accepted by SolvedExile as a *guide build* (tree, skills, gear hints; opens at the Character level chosen in the import preview, default Lv 100, with incomplete stats / 0 DPS). |")
    w("| `.pob.txt` (PoB2 code) | Path of Building 2 export code (zlib-compressed XML). Full tree, gems, items and config. | Path of Building 2, SolvedExile. Needed for full SolvedExile calculations. |")
    w("| SolvedExile share link (`app.solvedexile.com/b/...` or `#b=...`) | SolvedExile's own saved snapshot from Share -> Copy link. | SolvedExile only; the game cannot read it. |")
    w("")
    w("SolvedExile and the in-game Build Planner are **not the same system**. SolvedExile reads raw PoB2 codes/links, XML and `.build` files; the game only reads `.build` files (or account subscriptions).")
    w("")
    if not E:
        if not any_pob:
            w("**No PoB2 code is available from the supplied source(s).** Maxroll planners export `.build` files only, and Mobalytics guides may have an empty `pobCode` / no code in the Path of Building Code widget. No synthetic PoB2 code was generated, so there is **no `.pob.txt`** and **no full-stat SolvedExile calculation** in this bundle. `.build` guide imports compute 0 DPS; full DPS requires a real PoB2 code or manual gear/gem/config setup in SolvedExile or PoB2.")
            w("")
        else:
            w("At least one supplied source carries a PoB2 code; check the per-stage files for `.pob.txt`. Where a source publishes only `.build` files, those open in SolvedExile as guide builds with incomplete stats (0 DPS).")
            w("")
    if any(s.get("notes_embedded") for s in all_stages) or any((src["summary"].get("notes_enrichment") or {}) for src in sources):
        w("**Embedded guide notes:** stage `.build` descriptions and `skills[].additional_text` carry guide notes (rotations, How it Scales, FAQ, Ascendancy, Quest Rewards and/or skill notes). SolvedExile's **Notes** tab renders the build name, author, link, description, then per-skill notes under skill names, then gear hints (and Maxroll allocation steps). This improves the guide preview only — it does not change DPS or calculations. Notes are plain ASCII with no brace markup.")
        w("")
    else:
        w("Guide notes can optionally be embedded into stage `.build` descriptions and `skills[].additional_text` with `scripts/enrich_build_notes.py`; SolvedExile's Notes tab displays them automatically after a guide import. Notes improve the guide preview only, not DPS.")
        w("")


def _render_stage_map(
    w: Any,
    args: argparse.Namespace,
    sources: list[dict[str, Any]],
    routes: list[dict[str, Any]],
    all_stages: list[dict[str, Any]],
    E: dict[str, Any] | None,
    em: dict[str, Any] | None,
    esc: dict[str, Any] | None,
    multi_sources: bool,
    multi_routes: bool,
    pref: str,
) -> None:
    """Render the stage map/options table, SolvedExile link and import instructions."""
    # ------------------------------------------------------------------ stage map + routes/options
    w("## Stage map")
    w("")
    if multi_routes or any(r["parallel_groups"] for r in routes):
        w("### Routes and options")
        w("")
        if multi_routes:
            w("These routes are **alternative paths** (from a fresh character) — pick one route; the others are kept for comparison.")
            w("")
            for ri, route in enumerate(routes, 1):
                bits = []
                for s in route["stages"]:
                    bits.append(f"`{stage_code(s)}` {s.get('title')} ({s.get('files', {}).get('build', '?')})")
                role = f" — *{route.get('role')}*" if route.get("role") else ""
                w(f"- **Route {ri} — {route.get('name') or 'Route'}**{role}: " + " → ".join(bits) + (f". {route.get('note')}" if route.get("note") else ""))
            w("")
        for route in routes:
            for gk, arr in (route.get("parallel_groups") or {}).items():
                codes = " / ".join(stage_code(x) for x in arr)
                titles = " vs ".join(f"`{stage_code(x)}` {x.get('title')}" for x in arr)
                same_tree = all(passive_signature(x) == passive_signature(arr[0]) for x in arr[1:])
                role = f" ({arr[0].get('variant_type')})" if arr[0].get("variant_type") else ""
                w(f"- **Parallel stage options {codes}{role}:** {titles} — pick ONE option, they are not sequential steps." + (" They share the same passive tree." if same_tree else " They use different passive trees."))
            if route.get("parallel_groups"):
                w("")
        if not multi_routes:
            w("Stages with the same stage number and letter suffix (e.g. `03a` / `03b`) are **parallel/alternative options**, not a sequence: choose one. Sequential stages are played in order.")
            w("")

    hdr = ["#"] + (["Route"] if multi_routes else []) + (["Source"] if multi_sources else []) + ["Stage", "Level target", "Ascendancy", "Passives (unique)", "Active skill groups", "File for the game", "SolvedExile"]
    w("| " + " | ".join(hdr) + " |")
    w("|" + "---|" * len(hdr))
    def map_row(s: dict[str, Any]) -> None:
        asc = s.get("ascendancy_name") or "?"
        if (s.get("counts") or {}).get("ascendancy_nodes", 0) == 0:
            asc += " (no asc. nodes in export)"
        row = [f"**{stage_code(s)}**"]
        if multi_routes:
            row.append(s.get("_route_name") or "—")
        if multi_sources:
            row.append(s.get("_source_tag") or "—")
        row += [s.get("title") or "?", level_display(s), asc, counts_text(s["counts"]), str(len(s.get("skills") or [])),
                f"[`{pref}{s['files']['build']}`]({pref}{s['files']['build']})", f"Import `{pref}{s['files']['build']}` as a guide build"]
        w("| " + " | ".join(cell(x) for x in row) + " |")
    if multi_routes:
        for route in routes:
            for s in route["stages"]:
                map_row(s)
    else:
        for s in all_stages:
            map_row(s)
    if E:
        row = [f"**{len(all_stages) + 1}**"]
        if multi_routes: row.append("—")
        if multi_sources: row.append("poe.ninja")
        row += [f"Endgame target — {em['ascendancy']}", f"{em['level']} (snapshot)", em["ascendancy"],
                f"{esc['clean_total']} total = {esc['clean_main']} main/asc + {esc['clean_weapon_set_1']} WS1 + {esc['clean_weapon_set_2']} WS2", str(len(E["skills"])),
                f"[`{pref}{E['files']['build']}`]({pref}{E['files']['build']})",
                f"Paste [`{pref}{E['files']['pob_txt']}`]({pref}{E['files']['pob_txt']}) (full build) or import the `.build` as a guide build"]
        w("| " + " | ".join(cell(x) for x in row) + " |")
    w("")
    if args.solvedexile_link:
        w(f"**Verified SolvedExile link for the endgame build:** {args.solvedexile_link}")
        w("")
        w("Created with SolvedExile's Share -> Copy link after importing the PoB2 code. Anonymous links are convenient snapshots; keep the `.pob.txt` as the durable copy.")
        w("")
    w("### How to import")
    w("")
    w("- **In-game, PC / Steam Deck:** copy the stage `.build` file into `Documents/My Games/Path of Exile 2/BuildPlanner` (Steam Deck: `/home/deck/.local/share/Steam/steamapps/compatdata/2315204395/pfx/drive_c/users/steamuser/Documents/My Games/Path of Exile 2/BuildPlanner`). Put it directly in that folder, not a subfolder. In game open the Passive Skill Tree (`P`), click the Build Planner button at the top-left and pick the stage.")
    w("- **In-game, console or account upload:** upload the `.build` at `pathofexile2.com/my-account/builds/upload`; it then syncs to the game.")
    if E:
        w("- **SolvedExile:** `Builds -> Import -> Paste a build` (or `File`), choose Path of Exile 2, paste a PoB code or drop/select a `.build`. Guide `.build` files open as guide builds at the **Character level** set in the import preview (default 100): nothing is equipped and DPS is 0, and gear hints appear only in the **Items** tab as collapsed **Suggested** rows under the **Empty** slots, filtered to the level band that contains that level (set it to your level so the right band's hints show; a Weapon Set 2 hint such as a trap switch shows only with the **II** toggle). The endgame `.pob.txt` gives the full calculation.")
    else:
        w("- **SolvedExile:** `Builds -> Import -> Paste a build` (or `File`), choose Path of Exile 2, paste a PoB code or drop/select a `.build`. Guide `.build` files open as guide builds at the **Character level** set in the import preview (default 100): nothing is equipped and DPS is 0, and gear hints appear only in the **Items** tab as collapsed **Suggested** rows under the **Empty** slots, filtered to the level band that contains that level (set it to your level so the right band's hints show; a Weapon Set 2 hint such as a trap switch shows only with the **II** toggle). Notes embedded in a `.build` render in the **Notes** tab after import. No full PoB code is included in this bundle unless a source provides one.")
    w("")


def _render_guide_sections(w: Any, sources: list[dict[str, Any]], multi_sources: bool) -> None:
    """Render How the build plays plus dedicated guide reference and extra sections."""
    # ------------------------------------------------------------------ guide sections by category
    def sections_matching(G: dict[str, Any], pattern: str) -> list[dict[str, Any]]:
        return [s for s in (G.get("guide_sections") or []) if re.search(pattern, s.get("title") or "", re.I)]

    playing_titles = re.compile(r"overview|how it plays|playstyle|how to play|how it works|mechanics|introduction", re.I)
    handled = re.compile(r"overview|how it plays|playstyle|how to play|how it works|mechanics|introduction|how it scales|ascendanc|\bfaq\b|frequently asked|quest reward", re.I)

    w("## How the build plays (from the guide)")
    w("")
    any_play = False
    for src in sources:
        G = src["summary"]
        for sec in G.get("guide_sections") or []:
            title = sec.get("title") or ""
            if not playing_titles.search(title) or re.search(r"how it scales|ascendanc|\bfaq\b|quest reward", title, re.I):
                continue
            txt = promo_filter((sec.get("text") or "").strip())
            txt = re.sub(r"\n{3,}", "\n\n", txt)
            if not txt:
                continue
            any_play = True
            w(f"**{title.strip()}" + (f" — {src['tag']}" if multi_sources else "") + "**")
            w("")
            w(txt)
            w("")
        if G.get("strengths"):
            any_play = True
            w(f"**Guide strengths" + (f" — {src['tag']}" if multi_sources else "") + ":** " + ", ".join(x.strip("- ").strip() for x in G["strengths"].splitlines() if x.strip()))
            w("")
        if G.get("weaknesses"):
            any_play = True
            w(f"**Guide weaknesses" + (f" — {src['tag']}" if multi_sources else "") + ":** " + ", ".join(x.strip("- ").strip() for x in G["weaknesses"].splitlines() if x.strip()))
            w("")
    if not any_play:
        w("_The supplied summary has no narrative guide sections; see the per-stage notes below._")
        w("")

    # Dedicated reference sections
    for src in sources:
        tag = f" — {src['tag']}" if multi_sources else ""
        G = src["summary"]
        for sec in sections_matching(G, r"how it scales"):
            w(f"### Guide reference: How it Scales{tag}")
            w("")
            w(promo_filter((sec.get("text") or "").strip()))
            w("")
        for sec in sections_matching(G, r"ascendanc"):
            w(f"### Guide reference: Ascendancy{tag}")
            w("")
            w(promo_filter((sec.get("text") or "").strip()))
            w("")
        quests = G.get("quest_rewards") or []
        qsecs = sections_matching(G, r"quest reward")
        if quests or qsecs:
            w(f"### Guide reference: Quest Rewards{tag}")
            w("")
            for sec in qsecs:
                t = promo_filter((sec.get("text") or "").strip())
                if t:
                    w(t)
                    w("")
            if quests:
                by_act = G.get("quest_rewards_by_act") or {}
                if not by_act:
                    c = Counter(q.get("act") for q in quests)
                    by_act = dict(c)
                counts_txt = ", ".join(f"{a} {n}" for a, n in by_act.items())
                w(f"{len(quests)} quest-reward entries are listed by the guide ({counts_txt}). Some quests offer alternative rewards in game; the table lists the guide's listed picks.")
                w("")
                w("| Act | Area | Quest / source | Listed reward |")
                w("|---|---|---|---|")
                for q in quests:
                    w(f"| {cell(q.get('act'))} | {cell(q.get('area'))} | {cell(q.get('quest'))} | {cell(q.get('reward'))} |")
                w("")
                if any(s.get("notes_embedded") for s in src["stages"]):
                    w("This checklist is also distributed into the stage `.build` descriptions by `enrich_build_notes.py` (act stages get their own acts; the first post-campaign stage points back; later endgame stages carry the full compact checklist).")
                    w("")
        for sec in sections_matching(G, r"\bfaq\b|frequently asked"):
            w(f"### Guide reference: FAQ{tag}")
            w("")
            w(promo_filter((sec.get("text") or "").strip()))
            w("")
        for sec in G.get("guide_sections") or []:
            title = sec.get("title") or ""
            if handled.search(title):
                continue
            txt = promo_filter((sec.get("text") or "").strip())
            if not txt:
                continue
            w(f"### More from the guide: {title}{tag}")
            w("")
            w(txt)
            w("")


# ---------------------------------------------------------------------------
# Stage rendering
# ---------------------------------------------------------------------------

def _render_stage(
    w: Any,
    s: dict[str, Any],
    prev_stage: dict[str, Any] | None,
    heading_level: int,
    render_state: dict[str, Any],
    sources: list[dict[str, Any]],
    all_stages: list[dict[str, Any]],
    pref: str,
    base_option: dict[str, Any] | None = None,
) -> None:
    """Render one stage section: header, comparisons, passives, skills, notes, gear and jewels."""
    h = "#" * heading_level
    c = s["counts"]
    code = stage_code(s)
    kind = level_source_kind(s)
    rng = rng_text(s.get("level_range"))
    if rng and kind == "explicit":
        lvl_suffix = f" (level ~{rng})"
    elif rng:
        lvl_suffix = f" (derived level target ~{rng})"
    else:
        lvl_suffix = " (no character-level band stated)"
    w(f"{h} Stage {code} — {s.get('title')}{lvl_suffix} · {s.get('ascendancy_name') or '?'}")
    w("")
    src = sources[s["_source_idx"]]
    src_note = f" — {src['source_label']} `{src['tag']}` [{src['raw_title']}]({src['url']})"
    rep = ""
    if s.get("level") is not None and kind in ("explicit", "derived"):
        origin = (s.get("level_range_origin") or "").strip().lower()
        if origin == "planner profile metadata":
            rep_origin = "from planner profile metadata"
        elif origin == "config" or kind == "derived":
            rep_origin = "from config"
        else:
            rep_origin = "from title"
        rep = f" Representative level for calculations: {s['level']} ({rep_origin})."
    w(f"**File for the game:** [`{pref}{s['files']['build']}`]({pref}{s['files']['build']}) · **Source variant:** `{s.get('raw_title') or s.get('title')}`{src_note}.{rep}")
    w("")
    w(f"**Goal & level band:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. {level_paragraph(s)}")
    w("")
    if s.get("level_note") and kind == "explicit":
        w(f"*Level note:* {s['level_note']}")
        w("")
    if s.get("description"):
        desc = promo_filter(plain_markup(s.get("description") or "").strip())
        if desc:
            w("**Variant description (guide):**")
            w("")
            w(desc)
            w("")
    # anomalies / flags
    flags = s.get("anomalies") or []
    if flags:
        w("**Source-data flags for this stage:**")
        w("")
        for a in flags:
            w(f"- **{anomaly_label(a)}:** {anomaly_text(a)}")
        w("")
    # changes vs previous sequential stage (unless grouped option; options compare to sibling instead)
    if prev_stage is not None:
        comp = comparison_lines(prev_stage, s)
        if comp:
            w(f"**Changes vs previous stage (Stage {stage_code(prev_stage)} → Stage {code}):**")
            w("")
            for ln in comp:
                if ln.startswith("- "):
                    w(ln)
                else:
                    w("- " + ln)
            w("")
    if base_option is not None and base_option is not s:
        comp = comparison_lines(base_option, s)
        w(f"**Option comparison ({stage_code(base_option)} vs {code}):**")
        w("")
        for ln in comp:
            w(("- " + ln) if not ln.startswith("- ") else ln)
        w("")

    # ---------------- passives
    w(f"**Passive tree ({counts_text(c)} unique passives):**")
    w("")
    main_pass = s["passives"]["main"]
    asc_not = [x["name"] for x in main_pass if x.get("ascendancy") and x.get("notable")]
    asc_any = [x for x in main_pass if x.get("ascendancy")]
    kstone = [x["name"] for x in main_pass if x.get("keystone")]
    attr_counts = {"Strength": 0, "Dexterity": 0, "Intelligence": 0, "Any": 0}
    for x in main_pass:
        nid = x.get("id", "")
        if x.get("name") == "Attribute":
            if nid.startswith("strength"): attr_counts["Strength"] += 1
            elif nid.startswith("dexterity"): attr_counts["Dexterity"] += 1
            elif nid.startswith("intelligence"): attr_counts["Intelligence"] += 1
            else: attr_counts["Any"] += 1
    attr_txt = ", ".join(f"{k} {v}" for k, v in attr_counts.items() if v)
    w(f"- Count: **{c['total']}** unique passives ({c['main']} main/ascendancy" + (f", {c['weapon_set_1']} WS1, {c['weapon_set_2']} WS2" if c.get('weapon_set_1') or c.get('weapon_set_2') else "") + (f", {c['weapon_set_3']} WS3" if c.get("weapon_set_3") else "") + ").")
    if attr_txt:
        w(f"- Attribute picks in this file: {attr_txt}.")
    if asc_not:
        w("- Ascendancy notables: " + ", ".join(f"**{n}**" for n in asc_not) + f" ({len(asc_any)} ascendancy entries in this `.build`).")
    else:
        other = next((o for o in all_stages if o is not s and (o.get("counts") or {}).get("ascendancy_nodes", 0) > 0), None)
        extra = ""
        if other is not None:
            other_asc = ", ".join(f"**{n}**" for n in (other.get("counts") or {}).get("ascendancy_notables") or []) or "its ascendancy notables"
            extra = f" Keep the {other['counts']['ascendancy_nodes']} ascendancy entries from Stage {stage_code(other)} ({other_asc}) — this export lists 0. "
        w("- Ascendancy notables: none are listed in this `.build` export." + extra + ("Spend ascendancy points toward the notables in the guide's final variant as you unlock them." if not extra else "Finish the remaining points in the endgame trials."))
    if kstone:
        w("- Keystones: " + ", ".join(f"**{n}**" for n in kstone) + ".")
    pr_main = [p for p in (s.get("priorities", {}).get("main") or []) if p.get("num") in {str(x.get("num")) for x in main_pass}]
    pr_asc = [p for p in (s.get("priorities", {}).get("ascendancy") or []) if p.get("num") in {str(x.get("num")) for x in main_pass}]
    prs = pr_main + pr_asc
    new_pr = [p for p in prs if p["num"] not in render_state["prev_priority"]]
    render_state["prev_priority"] |= {p["num"] for p in prs}
    if new_pr:
        w("- Notable order from the guide (new this stage): " + "; ".join(f"{j + 1}. {p['name']}" + (" *(keystone)*" if (p.get('type') or '').upper().startswith('KEY') else "") for j, p in enumerate(new_pr)) + ".")
    for ws_key, ws_label, idx in (("weapon_set_1", "Weapon set 1", 1), ("weapon_set_2", "Weapon set 2", 2), ("weapon_set_3", "Weapon set 3", 3)):
        arr = s["passives"].get(ws_key) or []
        nums = {str(x.get("num")) for x in arr}
        new_ws = [x for x in arr if str(x.get("num")) not in render_state["prev_ws"][idx]]
        render_state["prev_ws"][idx] |= nums
        if arr:
            nots = [x["name"] for x in arr if x.get("notable") or x.get("keystone")]
            same_as_prev = prev_stage is not None and passive_signature(prev_stage) == passive_signature(s)
            w(f"- {ws_label}: {len(arr)} points" + ("; notables: " + ", ".join(f"**{n}**" for n in nots) if nots else "") + (f". New this stage: {len(new_ws)} points." if (not same_as_prev and len(new_ws) > 0) else "."))
    w("")

    steps = s.get("allocation_steps") or []
    if steps:
        w("**Passive allocation order (parsed from the export's Allocation Step notes):**")
        w("")
        for ws, label in ((None, "Main tree / ascendancy"), (1, "Weapon set 1"), (2, "Weapon set 2"), (3, "Weapon set 3")):
            chunks = fmt_steps(steps, ws)
            if chunks:
                w(f"- **{label}:**")
                for ch in chunks:
                    w(f"  - {ch}")
        w("")

    # ---------------- skills
    w("**Skills and supports:**")
    w("")
    w("| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |")
    w("|---|---:|---|---|")
    cur_supports = {}
    for sk in s["skills"]:
        li = sk.get("level_interval")
        if isinstance(li, list) and li and li[0] in (0, None):
            unlock = "start"  # 0 means "no level restriction exported" (Maxroll exports [0, 100])
        elif isinstance(li, list) and li:
            unlock = str(li[0])
        else:
            unlock = "start" if not li else str(li)
        sup_ids = [x["id"] for x in sk.get("supports") or []]
        cur_supports[sk["id"]] = set(sup_ids)
        old = render_state["prev_supports"].get(sk["id"], set())
        new_s = [x["name"] for x in sk.get("supports") or [] if x["id"] not in old]
        w(f"| **{sk['name']}** | {unlock} | {', '.join(x['name'] for x in sk.get('supports') or []) or '—'} | {', '.join(new_s) if new_s else '—'} |")
    render_state["prev_supports"] = cur_supports
    w("")
    w("Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).")
    late_unlocks = [f"{sk['name']} (level {sk['level_interval'][0]})" for sk in s["skills"] if isinstance(sk.get("level_interval"), list) and sk["level_interval"] and isinstance(s["level"], int) and sk["level_interval"][0] > s["level"]]
    if late_unlocks:
        w(f"Listed in this stage's export but with a later level requirement: {', '.join(late_unlocks)} — add them when available.")
    w("")
    noted = [sk for sk in s["skills"] if sk.get("additional_text")]
    if noted:
        w("**Skill usage notes (embedded in the `.build` `additional_text`):**")
        w("")
        for sk in noted:
            note = re.sub(r"\s+", " ", plain_markup(sk.get("additional_text") or "")).strip()
            w(f"- **{sk['name']}:** {note}")
        w("")

    # ---------------- widget notes (per-stage; show when new/changed vs previous in same group/sequence)
    wn = s.get("widget_notes") or {}
    prev_wn = (prev_stage.get("widget_notes") or {}) if prev_stage is not None else {}
    unchanged = []
    for key, text in wn.items():
        txt = plain_markup(text or "").strip()
        if not txt:
            continue
        label = WIDGET_LABELS.get(key, key)
        if prev_wn.get(key) and plain_markup(prev_wn.get(key) or "").strip() == txt:
            unchanged.append(label)
            continue
        w(f"**Guide widget — {label}:**")
        w("")
        if key == "skills" and s.get("rotations"):
            for rot in s["rotations"]:
                parts = []
                label_r = rot.get("label") or "Rotation"
                for it in rot.get("sequence") or []:
                    nm = it.get("name")
                    hint = it.get("hint")
                    if hint and hint != label_r:
                        parts.append(f"{nm} *({hint})*")
                    else:
                        parts.append(nm)
                w(f"- **{label_r}:** " + " → ".join(parts))
        else:
            w(txt)
        w("")
    if unchanged:
        w(f"*Guide widget notes unchanged from Stage {stage_code(prev_stage)}: {', '.join(unchanged)}.*")
        w("")

    # ---------------- gear
    inv = s.get("inventory_slots") or []
    prev_inv = prev_stage.get("inventory_slots") if prev_stage is not None else None
    if inv:
        if prev_inv is not None and inv == prev_inv:
            w("**Gear checklist:** unchanged from the previous stage (the export has the same slots and notes). Keep following the gearing rules above.")
            w("")
        else:
            w("**Gear checklist for this stage:**")
            w("")
            grows = gear_rows(inv)
            band_set = {r[3] for r in grows if r[3]}
            show_band = len(band_set) > 1
            if show_band:
                w("| Slot | Level band | Base / unique | Key mods / stat priorities (first few) |")
                w("|---|---|---|---|")
                for slot, gtitle, mods, band in grows:
                    w(f"| {cell(slot)} | {cell(band) or '—'} | {cell(gtitle)} | {cell(mods) or '—'} |")
            else:
                w("| Slot | Base / unique | Key mods / stat priorities (first few) |")
                w("|---|---|---|")
                for slot, gtitle, mods, band in grows:
                    w(f"| {cell(slot)} | {cell(gtitle)} | {cell(mods) or '—'} |")
            w("")
            w("Gear entries are hints from the export (base/unique plus affix or stat-priority notes), not rolled items with full item data. Prioritise the listed mods and update slots as you go.")
            if show_band:
                w("")
                w("Several gear sets are bundled in this `.build`; the Level band column is each entry's `level_interval` from the export (Maxroll exports all gear variants/skill steps with their level bands).")
            w("")
    else:
        if s.get("gear_reference"):
            if prev_inv == [] and prev_stage is not None and prev_stage.get("gear_reference") == s.get("gear_reference"):
                w("**Gear checklist:** identical gear reference to the previous stage; the `.build` export has 0 `inventory_slots`.")
                w("")
            else:
                for ln in fmt_gear_reference(s):
                    w(ln)
        else:
            w("**Gear checklist:** the `.build` export contains 0 `inventory_slots` and no gear reference was extracted. Capture planner gear with browser hover tooltips (`references/browser-recipes.md` §3) or use the planner page; the `.build` carries no gear hints.")
            w("")
    jc = fmt_jewels_coins(s)
    if jc:
        for ln in jc:
            w(ln)
        w("")



def _render_routes(
    w: Any,
    routes: list[dict[str, Any]],
    multi_routes: bool,
    all_stages: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    pref: str,
) -> None:
    """Render each route's route heading and sequential/parallel stages."""
    # render routes / stages
    for ri, route in enumerate(routes):
        if multi_routes:
            role = f" — *{route.get('role')}*" if route.get("role") else ""
            w(f"## Route {ri + 1} — {route.get('name') or 'Route'}{role}")
            w("")
            if route.get("note"):
                w(route["note"])
                w("")
            srcs_txt = ", ".join(f"{s['tag']} ({s['source_label']}: {s['raw_title']})" for s in route["sources"])
            w(f"Sources in this route: {srcs_txt}.")
            w("")
        route_stages = route["stages"]
        render_state = {"prev_priority": set(), "prev_ws": [set(), set(), set(), set()], "prev_supports": {}}
        prev_stage = None
        rendered_group_keys = set()
        i = 0
        while i < len(route_stages):
            s = route_stages[i]
            gk = route["group_by_stage"].get(id(s))
            if gk and gk not in rendered_group_keys:
                rendered_group_keys.add(gk)
                arr = route["parallel_groups"][gk]
                base_num = re.match(r"^0*(\d+)", stage_code(arr[0]))
                base_disp = base_num.group(1) if base_num else str(arr[0].get("number", "?"))
                w(f"## Stage {base_disp} — Parallel options ({' / '.join(stage_code(x) for x in arr)})")
                w("")
                same_tree = all(passive_signature(x) == passive_signature(arr[0]) for x in arr[1:])
                w("These stages are **parallel/alternative options** — choose ONE path to play; they are not sequential steps." + (" They share the same passive tree; the differences are summarised below and in each option." if same_tree else " They use different passive trees — treat them as separate builds."))
                w("")
                # options summary table
                w("| Option | Stage | Level target | Passives | Skills | File |")
                w("|---|---|---|---|---:|---|")
                for x in arr:
                    w(f"| `{stage_code(x)}` | {cell(x.get('title'))} | {cell(level_display(x))} | {cell(counts_text(x['counts']))} | {len(x.get('skills') or [])} | [`{pref}{x['files']['build']}`]({pref}{x['files']['build']}) |")
                w("")
                for j, x in enumerate(arr):
                    opt_prev = prev_stage if j == 0 else None
                    _render_stage(w, x, opt_prev, 3, render_state, sources, all_stages, pref, base_option=(arr[0] if j > 0 else None))
                prev_stage = arr[0]
            elif not gk:
                _render_stage(w, s, prev_stage, 2, render_state, sources, all_stages, pref)
                prev_stage = s
            i += 1


def _render_endgame(
    w: Any,
    E: dict[str, Any] | None,
    all_stages: list[dict[str, Any]],
    pref: str,
    args: argparse.Namespace,
) -> None:
    """Render the optional poe.ninja endgame snapshot, transition/pivot/respec and verification sections."""
    if not E:
        return
    em = E["meta"]
    esc = E["source_counts"]
    end_pass = E["passives"]
    end_hl = E["highlights"]
        # ------------------------------------------------------------------ endgame (optional, poe.ninja)
    if E:
        stages = all_stages
        n = len(stages) + 1
        w(f"## Stage {n} — Endgame target: Level {em['level']} {em['ascendancy']} (poe.ninja snapshot)")
        w("")
        w(f"**Files:** [`{pref}{E['files']['build']}`]({pref}{E['files']['build']}) for the game planner · [`{pref}{E['files']['pob_txt']}`]({pref}{E['files']['pob_txt']}) for SolvedExile / Path of Building 2 (full build with items and config).")
        w("")
        w("### Snapshot stats (from the poe.ninja PoB2 export)")
        w("")
        st = em.get("stats", {})
        def fnum(v: Any, digits: int = 0) -> str:
            try:
                return f"{float(v):,.{digits}f}"
            except Exception:
                return str(v)
        w("| Life | Energy shield | Mana | Spirit | Armour | Evasion | Str / Dex / Int | Fire / Cold / Lightning / Chaos res | Main DPS |")
        w("|---:|---:|---:|---:|---:|---:|---|---|---:|")
        w(f"| {fnum(st.get('Life'))} | {fnum(st.get('EnergyShield'))} | {fnum(st.get('Mana'))} | {fnum(st.get('Spirit'))} | {fnum(st.get('Armour'))} | {fnum(st.get('Evasion'))} | {fnum(st.get('Str'))} / {fnum(st.get('Dex'))} / {fnum(st.get('Int'))} | {fnum(st.get('FireResist'))}% / {fnum(st.get('ColdResist'))}% / {fnum(st.get('LightningResist'))}% / {fnum(st.get('ChaosResist'))}% | {fnum(st.get('TotalDPS'))} |")
        w("")
        w("These are Path of Building numbers from the poe.ninja export; SolvedExile recalculates with its own engine and may show different DPS/Spirit values. Treat them as snapshot targets, not guarantees.")
        w("")
        w("### Passive tree")
        w("")
        w(f"- Cleaned total: **{esc['clean_total']} passives** — {esc['clean_main']} main/ascendancy + {esc['clean_weapon_set_1']} WS1 + {esc['clean_weapon_set_2']} WS2. Raw poe.ninja export: {esc['raw_passives']} entries; removed **{esc['removed_non_tree']} non-tree `QuestFlagRewardPassive*` entries** (character quest flags, not passive nodes).")
        asc_not_end = [x["name"] for x in end_hl["ascendancy"] if x.get("notable")]
        w("- Ascendancy notables (8/8 points, plus the start node): " + ", ".join(f"**{x}**" for x in asc_not_end) + ".")
        w("- Keystone: " + ", ".join(f"**{x['name']}**" for x in end_hl["keystones"]) + ".")
        w("- Main-tree notables (" + str(len(end_hl["notables"])) + "): " + ", ".join(x["name"] for x in end_hl["notables"]) + ".")
        ws1n = [x["name"] for x in E["weapon_set_1_highlights"]["notables"] + E["weapon_set_1_highlights"]["keystones"]]
        ws2n = [x["name"] for x in E["weapon_set_2_highlights"]["notables"] + E["weapon_set_2_highlights"]["keystones"]]
        w(f"- Weapon set 1 ({esc['clean_weapon_set_1']} points) notables: " + ", ".join(ws1n) + ".")
        w(f"- Weapon set 2 ({esc['clean_weapon_set_2']} points) notables: " + ", ".join(ws2n) + ".")
        w("")
        w("### Skill links")
        w("")
        w("| Active skill | Gem Lv / Quality | Supports |")
        w("|---|---|---|")
        for sk in E["skills"]:
            lv = sk.get("level") or "—"; q = sk.get("quality")
            lvq = f"{lv} / {q}%" if q not in (None, "") else str(lv)
            w(f"| **{sk['name']}** | {lvq} | {', '.join(x['name'] for x in sk['supports']) or '— (granted by gear / weapon swap)'} |")
        w("")
        w("Skills with no supports in the table are granted by gear or weapon-swap items listed below. The `.pob.txt` preserves gem levels, quality, item mods and config.")
        w("")
        w("### Gear checklist (merged from the PoB2 export)")
        w("")
        w("| Slot | Rarity / item | Base | Key mods (first few) |")
        w("|---|---|---|---|")
        for g in E["gear"]:
            mods = [m for m in g["mods"] if not m.startswith("Bonded:")] or g["mods"]
            mods_txt = "; ".join(mods[:MAX_ENDGAME_MODS]) + ("; ..." if len(mods) > MAX_ENDGAME_MODS else "")
            if g.get("runes"):
                mods_txt += ("; " if mods_txt else "") + "Runes: " + ", ".join(g["runes"])
            w(f"| {g['slot']} | {g['rarity'].title()} — {g['name']} | {g['base']} | {mods_txt} |")
        w("")
        w("Socket jewels into the allocated jewel sockets; poe.ninja lists base jewels separately on the character page. Confirm exact rolls and availability in your league before buying — a snapshot reflects one character at one moment.")
        w("")

        # transition
        s4 = stages[-1]
        old_asc_id = s4.get("ascendancy"); new_asc_id = em.get("ascendancy_id")
        old_asc_display = (s4.get("ascendancy_name") or "?").split(" (")[0]
        new_asc_display = em.get("ascendancy") or "?"
        old_class = (s4.get("ascendancy_name") or "").split(" (")[-1].rstrip(")") if " (" in (s4.get("ascendancy_name") or "") else em.get("class")
        new_class = em.get("class") or "?"
        same_asc = old_asc_id == new_asc_id
        same_class = old_class == new_class
        if same_asc:
            w(f"## Transition: {old_asc_display} -> endgame ({new_asc_display})")
            w("")
            w(f"Both builds use **{new_asc_display}** ({new_class}), so no ascendancy change is required. The diffs below compare the last stage's tree, skills and gear with the endgame target.")
        elif same_class:
            w(f"## The pivot: {old_asc_display} -> {new_asc_display} endgame")
            w("")
            w(f"Both builds are **{new_class}** (same base class), but the last stage is **{old_asc_display}** and the endgame target is **{new_asc_display}**. In PoE 2 1.0 you can switch to another ascendancy of the same base class (not your base class): refund every ascendancy point, complete a trial that would grant your current number of ascendancy points, then pick the new ascendancy at the Altar of Ascension.")
        else:
            w(f"## Different base class: {old_class} {old_asc_display} -> {new_class} {new_asc_display}")
            w("")
            w(f"The guide build is a **{old_class}** and the endgame target is a **{new_class}**. You cannot change base class in PoE 2, so this is **not a respec**: use the early stages to farm/level as a {old_class} and level a new {new_class} for the endgame target, or use a {old_class} endgame link.")
        w("")
        if not same_asc and same_class:
            w("### 1. Before you respec")
            w("")
            w(f"- Farm with the Stage {stage_code(s4)} {old_asc_display} build and assemble the endgame gear above; a full late-game respec costs a large amount of gold and the {new_asc_display} tree expects the endgame gear's attributes, resistances and defences.")
            w("- Check your ascendancy points unlocked: 2, 4, 6 or 8. The trial you redo must grant at least that many points: 2 = 1-floor Trial of the Sekhemas; 4 = 2-floor Sekhemas or 4-trial Trial of Chaos; 6 = 3-floor Djinn Barya (area 60+) or 10-trial Inscribed Ultimatum (area 65+); 8 = 4-floor Djinn Barya (area 75+) or the Trialmaster. Confirm in game before spending gold.")
            w(f"- Put the Stage {n} `.build` file in your BuildPlanner folder first so the final tree and gear hints are visible in game.")
            w("")
            w(f"### 2. Change {old_asc_display} -> {new_asc_display}")
            w("")
            w("1. Travel to the end of a Trial of the Sekhemas (Balbala) or Trial of Chaos (Trialmaster).")
            w(f"2. Refund **all** allocated {old_asc_display} ascendancy points for gold.")
            w("3. Complete a trial that grants your current ascendancy point tier (see step 1).")
            w(f"4. At the Altar of Ascension, choose **Change**, pick **{new_asc_display}**, then spend all 8 points following the Stage {n} `.build` highlights" + (": " + ", ".join(asc_not_end) + " and the small nodes leading to them." if asc_not_end else "."))
            w("")
            sec_tree = 3
        else:
            w("### 1. Before you switch")
            w("")
            w("- Collect the endgame gear above and check your attributes/resistances against the target snapshot.")
            w("- Inspect the diffs below; if this is a new character, level with the guide stages and switch to the endgame plan when the required gems/gear are available.")
            w("")
            sec_tree = 2
        def by_set(group: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
            return {x["id"]: x for x in group}
        diff_sections = []
        for key, label in (("main", "Main tree + ascendancy"), ("weapon_set_1", "Weapon set 1"), ("weapon_set_2", "Weapon set 2")):
            old = by_set(s4["passives"].get(key) or []); new = by_set(end_pass.get(key) or [])
            rem = [old[k] for k in old if k not in new]; add = [new[k] for k in new if k not in old]
            diff_sections.append((key, label, len([k for k in old if k in new]), rem, add))
        w(f"### {sec_tree}. Tree respec at a glance (Stage {stage_code(s4)} {old_asc_display} -> Stage {n} {new_asc_display})")
        w("")
        w("| Scope | Same | Remove | Add |")
        w("|---|---:|---:|---:|")
        for key, label, same_n, rem, add in diff_sections:
            w(f"| {label} | {same_n} | {len(rem)} | {len(add)} |")
        w("")
        for key, label, same_n, rem, add in diff_sections:
            if not rem and not add:
                continue
            w(f"**{label} — remove ({len(rem)}):** {fmt_passive_diff(rem)}.")
            w("")
            w(f"**{label} — add ({len(add)}):** {fmt_passive_diff(add)}.")
            w("")
        w(f"Use the Stage {n} `.build` in game to highlight target nodes; refund removed clusters and spend points along the shortest paths to added notables. Re-check attribute picks afterward.")
        w("")
        old_active = {x["id"]: x for x in s4["skills"]}; new_active = {x["id"]: x for x in E["skills"]}
        rem_sk = [old_active[k]["name"] for k in old_active if k not in new_active]
        add_sk = [new_active[k]["name"] for k in new_active if k not in old_active]
        keep_sk = [new_active[k]["name"] for k in new_active if k in old_active]
        sec_skill = sec_tree + 1
        w(f"### {sec_skill}. Skill and support changes")
        w("")
        if keep_sk: w("- Keep/rebuild around the shared core: " + ", ".join(keep_sk) + ".")
        if rem_sk: w(f"- Drop from the {old_asc_display} setup: " + ", ".join(rem_sk) + ".")
        if add_sk: w(f"- Add for {new_asc_display}: " + ", ".join(add_sk) + ".")
        w(f"- Re-link supports from the Stage {n} skill table; supports and gem quality change between the last stage and the endgame snapshot.")
        w("")
        sec_gear = sec_skill + 1
        w(f"### {sec_gear}. Gear, weapon swap and flasks")
        w("")
        w(f"- Replace earlier gear with the Stage {n} gear checklist. Key endgame uniques in the snapshot: " + (", ".join(dict.fromkeys(g["name"] for g in E["gear"] if g["rarity"] == "unique")) or "none listed") + ".")
        swap_items = [f"{g['slot']} — {g['name']}" for g in E["gear"] if "Swap" in (g.get("slot") or "")]
        if swap_items:
            w("- Weapon-swap pieces in the snapshot: " + "; ".join(swap_items) + ". Match weapon-set passives to the same sets.")
        w("- Charms/flasks in the snapshot: " + (", ".join(g["name"] for g in E["gear"] if g["slot"] in ("Charm 1", "Charm 2", "Charm 3", "Flask 1", "Flask 2")) or "none listed") + ".")
        w("")
        sec_verify = sec_gear + 1
        w(f"### {sec_verify}. Verify")
        w("")
        w(f"- In game: select the Stage {n} `.build` in the Passive Skill Tree Build Planner; confirm all highlighted nodes can be allocated, then check gems at the Gemcutting bench.")
        w(f"- In SolvedExile: open `Builds -> Import`, paste `{E['files']['pob_txt']}`, import as a new build and check tree, skills, items and calculated stats.")
        if args.solvedexile_link:
            w(f"- Quick check: open the verified SolvedExile snapshot: {args.solvedexile_link}")
        w("")


def _render_limits(
    w: Any,
    sources: list[dict[str, Any]],
    E: dict[str, Any] | None,
    any_pob: Any,
) -> None:
    """Render the Known limits of the source data bullets."""
    # ------------------------------------------------------------------ limits
    w("## Known limits of the source data")
    w("")
    present = {src["source"] for src in sources}
    if "mobalytics" in present:
        w("- **Mobalytics `.build` exports carry no `Allocation Step` notes:** passive order is tree order, not a leveling sequence. The downloaded `.build` is authoritative for selected passives and GGG 1.0 names; the guide-state `priorityList` can use stale/alternate names and is not used to build the plan (see per-stage source-data flags).")
        w("- **Mobalytics campaign exports can front-load ascendancy:** variants may list 8 ascendancy nodes even though only 4 ascendancy points are obtainable during the campaign (first two trials). Follow the guide's Ascendancy section for early picks and finish 8/8 in the endgame trials.")
        w("- **Mobalytics level bands:** only `Level A-B` / `Level A+` in variant titles are explicit; `Early Maps` / `Endgame …` / `BiS` bands are derived or unknown unless supplied by config. Variant description lines can contain copy-paste typos (e.g. an Early Maps description repeating an Act 4 level) — prefer titles and guide text. Mobalytics `.build` files include 11–15 gear hints with exact snapshot affix lists in endgame variants; jewels and coins are not representable in `.build` and are listed from planner state where present.")
    if "maxroll" in present:
        w("- **Maxroll stages** are its own `Export a build file` downloads, one per planner profile; allocation-step notes and weapon-set tags are preserved. Maxroll `.build` files keep Maxroll's slot ids (`Trinket1` x=2–4 for charms, `Flask1` x=0–1 for flasks); other exporters disagree (Mobalytics `Charm1`, PoB2 `Flask1` x=2–4), so verify charm hints in the 1.0 client.")
        w("- **Maxroll gear hints are inconsistent across planners:** low-level profiles can export base types + stat-priority text only, while high-level endgame profiles can export **0 `inventory_slots`** even though the planner state has items. When that happens the gear reference above comes from planner state/hover tooltips and stays out of the `.build` unless `--inject-gear` was passed; capture missing swap slots (e.g. `Weapon2`) via the paperdoll swap button.")
        w("- **Maxroll exports are item-less for gear calculations even with hints:** Maxroll `.build` files normally set `level_interval` to `[0, 100]` (or `[1, 100]`) on every entry and carry no character-level labels. One export can bundle **all planner equipment variants and skill steps** with distinct level_interval bands (e.g. gear `[0-9]`, `[10-49]`, `[50-64]`, `[65-100]` and gem steps at 16/33/45/54); those level bands are shown in the gear checklist. A profile's `buildMetadata.minLevel` is stated as `<name> (Lv.N+)` in Maxroll's export panel; other bands are unknown or derived (point math). The planner profile timestamp is UTC while the page displays local time and can show the previous day.")
        w("- **Maxroll profiles can omit ascendancy and carry stale widget notes:** a profile export with 0 ascendancy nodes while sibling profiles have them is flagged above — keep the ascendancy from the other stage. Widget note names that do not exist in the GGG 1.0 passive tree are flagged (the cross-check is a heuristic and can list prose false positives — keep real stale ascendancy/passive/skill names); follow the allocated `.build` nodes instead. A non-final leveling export that lists all 8 ascendancy entries is flagged as campaign front-loading (only 4 ascendancy points are obtainable in the campaign).")
    if not E:
        if not any_pob:
            w("- **No PoB2 code / full calculation:** neither Maxroll planners nor Mobalytics guides in this bundle published a PoB2 code (Maxroll exports `.build` only; Mobalytics `pobCode` is empty and its Path of Building Code widget has no code). No synthetic PoB2 code was generated. Every `.build` imports into SolvedExile as a guide build with **0 DPS** (it opens at the Character level set in the import preview, default 100); nothing is equipped - gear hints appear only as collapsed *Suggested* rows under the empty slots in the **Items** tab, filtered by that level. Full DPS requires a real PoB2 code or manual gear/gem/config setup in SolvedExile or PoB2.")
        else:
            w("- **PoB2 code coverage:** use the exact source PoB2 code where provided for full calculations; `.build`-only stages import as guide builds with incomplete stats (0 DPS).")
    else:
        w("- **Endgame PoB2 code:** the poe.ninja `.pob.txt` provides the full calculation for the endgame stage; guide `.build` stages still open as guide builds (0 DPS).")
    w("- **SolvedExile guide-build numbers are its own interpretation:** `.build` files open as guide builds at the Character level chosen in the import preview (default 100) and compute 0 DPS; SolvedExile can show different point totals, Ascendancy/weapon-set counts, or drop disconnected nodes/unavailable gems compared with the raw `.build` entries. Imports with unequipped gear hints can warn about low attributes or negative unreserved Spirit — those are guide-import artifacts, not file errors. Treat the in-game client as the source of truth for highlights.")
    w("- **Notes enrichment affects presentation only:** description and `skills[].additional_text` render in SolvedExile's Notes tab (build name, author, link, description, per-skill notes, gear hints/allocation steps) and improve the guide preview; they do not improve DPS. Plain ASCII with no brace markup was verified in SolvedExile; in-game display/truncation of long descriptions has not been verified here.")
    w("- **Validation on Windows:** Python does not expand `*.build` in PowerShell; pass the folder, a quoted wildcard (`validate_build.py \"out/builds/*.build\"` — the validator expands it), or `Get-ChildItem out/builds -Filter *.build | ForEach-Object { $_.FullName }`. Empty `inventory_slots: []` and an omitted `inventory_slots` key are both valid `.build` shapes.")
    w("- Guide site pages and embedded data can change; source PoB codes can lag behind a guide's `.build` exports. Always compare against the live page before spending currency.")
    w("- PoE 2 1.0 is new (December 2026); balance patches can change gems, passives and costs.")
    w("")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Compose guide summary JSON(s) + optional endgame summary into the Markdown plan + manifest."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--moba", "--guide", dest="guides", action="append", required=True,
                    help="guide summary JSON (Mobalytics or Maxroll); repeat --guide for multiple sources/planners")
    ap.add_argument("--endgame", default=None, help="poeninja_summary.json; omit for a guide-only plan")
    ap.add_argument("--out", required=True, help="output directory for the plan and manifest.json")
    ap.add_argument("--solvedexile-link", default=None, help="verified SolvedExile snapshot link to include")
    ap.add_argument("--builds-subdir", default="", help="relative prefix to build files from the plan, e.g. builds/")
    ap.add_argument("--filename", default="step-by-step-plan.md", help="output plan Markdown filename")
    ap.add_argument("--title", default=None, help="override plan title")
    args = ap.parse_args()

    guides = [json.loads(Path(p).read_text(encoding="utf-8-sig")) for p in args.guides]
    E = json.loads(Path(args.endgame).read_text(encoding="utf-8-sig")) if args.endgame else None
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    pref = args.builds_subdir

    # ------------------------------------------------------------------ build source / route / stage structures
    sources, all_stages = _prepare_sources(guides, args.guides)
    multi_sources = len(guides) > 1
    routes, multi_routes = _build_routes(sources, multi_sources)
    em = E["meta"] if E else None
    esc = E["source_counts"] if E else None
    end_pass = E["passives"] if E else None
    end_hl = E["highlights"] if E else None
    raw_title = sources[0]["raw_title"]
    any_pob = _any_pob_available(sources)

    out: list[str] = []
    w = out.append

    _render_header(w, args, sources, guides, routes, E, em, multi_sources, multi_routes)
    _render_sources(w, sources, all_stages, E, em)
    _render_format_reality(w, sources, E, all_stages, any_pob)
    _render_stage_map(w, args, sources, routes, all_stages, E, em, esc, multi_sources, multi_routes, pref)
    _render_guide_sections(w, sources, multi_sources)
    _render_routes(w, routes, multi_routes, all_stages, sources, pref)
    if E:
        _render_endgame(w, E, all_stages, pref, args)
    _render_limits(w, sources, E, any_pob)

    text = "\n".join(out).rstrip() + "\n"
    (outdir / args.filename).write_text(text, encoding="utf-8")

    manifest_stages = []
    for route in routes:
        for s in route["stages"]:
            manifest_stages.append({
                "number": s.get("number"), "code": stage_code(s), "title": s.get("title"),
                "variant_type": s.get("variant_type"), "parallel_group": s.get("parallel_group"),
                "route": s.get("_route_name"), "source": sources[s["_source_idx"]]["url"],
                "files": s["files"],
            })
    if E:
        manifest_stages.append({"number": len(all_stages) + 1, "title": f"Endgame {em['ascendancy']}", "files": E["files"]})
    manifest = {
        "title": args.title or (raw_title + (f" -> Endgame {em['ascendancy']}" if E else "")),
        "mode": ("two-source" if E else ("multi-source" if multi_sources else "guide-only")),
        "routes": [{"name": r.get("name"), "role": r.get("role"), "stages": [stage_code(s) for s in r["stages"]]} for r in routes],
        "sources": [{"tag": s["tag"], "source": s["source"], "url": s["url"], "title": s["raw_title"], "author": s["meta"].get("author"),
                     "stages": [stage_code(x) for x in s["stages"]]} for s in sources],
        "stages": manifest_stages,
        "plan": args.filename, "solvedexile_link": args.solvedexile_link,
    }
    (outdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {outdir / args.filename} ({len(text)} chars, {manifest['mode']} mode, {len(routes)} route(s), {len(all_stages)} stage(s))")


if __name__ == "__main__":
    main()
