#!/usr/bin/env python3
"""Compose a step-by-step PoE2 build plan (Markdown) from a guide summary (Mobalytics or Maxroll)
and, optionally, a poe.ninja endgame summary.

Guide-only mode (no --endgame) produces the staged plan for the guide's own variants.
Two-source mode adds the endgame target, stat snapshot, gear/links and the transition diff/pivot.
"""
from __future__ import annotations
import argparse, json, re, sys
from collections import Counter
from pathlib import Path

SLOT_NAMES = {
    "Weapon1": "Weapon (set 1)", "Weapon2": "Weapon (set 2)", "Offhand1": "Off-hand (set 1)", "Offhand2": "Off-hand (set 2)",
    "Weapon3": "Weapon (set 3)", "Offhand3": "Off-hand (set 3)", "Helm1": "Helmet", "BodyArmour1": "Body armour",
    "Gloves1": "Gloves", "Boots1": "Boots", "Amulet1": "Amulet", "Ring1": "Ring 1", "Ring2": "Ring 2", "Ring3": "Ring 3", "Belt1": "Belt",
}
FLASK_SLOTS = ["Life flask", "Mana flask", "Charm 1", "Charm 2", "Charm 3"]


def slot_label(entry):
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


def plain_markup(text):
    s = re.sub(r"<[^>]+>", "", text or "")
    s = s.replace("{", "").replace("}", "")
    s = s.replace("\r", "\n")
    return s


def strip_num(s):
    return re.sub(r"^\d+\.\s*", "", (s or "").strip())


def gear_rows(inv, max_mods=4):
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
        rows.append((slot_label(e), title, "; ".join(mods[:max_mods]) + ("; ..." if len(mods) > max_mods else "")))
    return rows


def promo_filter(text):
    drop = ("Come chill", "Click HERE", "Watch me LIVE", "Join our Discord", "Find my video", "This will be developed")
    return "\n".join(ln for ln in (text or "").splitlines() if not any(p in ln for p in drop)).strip()


def fmt_passive_diff(arr):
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


def counts_text(c):
    bits = [f"{c['main']} main/asc", f"{c.get('weapon_set_1', 0)} WS1", f"{c.get('weapon_set_2', 0)} WS2"]
    if c.get("weapon_set_3"):
        bits.append(f"{c['weapon_set_3']} WS3")
    return f"{c['total']} total = " + " + ".join(bits)


def fmt_steps(steps, ws, chunk=10):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--moba", "--guide", dest="moba", required=True, help="guide summary JSON (Mobalytics or Maxroll)")
    ap.add_argument("--endgame", default=None, help="poeninja_summary.json; omit for a guide-only plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--solvedexile-link", default=None)
    ap.add_argument("--builds-subdir", default="", help="relative prefix to build files from the plan, e.g. builds/")
    ap.add_argument("--filename", default="step-by-step-plan.md")
    args = ap.parse_args()

    M = json.loads(Path(args.moba).read_text(encoding="utf-8"))
    E = json.loads(Path(args.endgame).read_text(encoding="utf-8")) if args.endgame else None
    outdir = Path(args.out); outdir.mkdir(parents=True, exist_ok=True)
    pref = args.builds_subdir
    meta = M["meta"]; stages = M["stages"]
    source = M.get("source") or meta.get("source") or "guide"
    source_label = {"maxroll": "Maxroll", "mobalytics": "Mobalytics"}.get(source, source.title())
    raw_title = meta.get("raw_name") or meta["name"]
    L = []; w = L.append

    em = E["meta"] if E else None
    esc = E["source_counts"] if E else None
    end_pass = E["passives"] if E else None
    end_hl = E["highlights"] if E else None

    # ---------------------------------------------------------------- header
    title_line = f"# PoE 2 Step-by-Step Build Plan: {raw_title}" + (f" -> Endgame {em['ascendancy']}" if E else "")
    w(title_line)
    w("")
    if E:
        w(f"A complete, stage-by-stage path from character creation to the endgame snapshot. Each stage has a **game `.build` file** for the in-game Build Planner; the guide stages import into **SolvedExile** as guide builds, and the final stage includes the exact **PoB2 code** for full SolvedExile/PoB2 calculations.")
    else:
        w("A stage-by-stage **game `.build` plan** from the guide. Each stage file goes into the in-game Build Planner folder (or account upload); the same `.build` files import into **SolvedExile** as guide builds. No separate endgame PoB2 snapshot was supplied, so this plan ends at the guide's final variant.")
    w("")
    w("## Sources (checked 2026-12-16, PoE 2 1.0)")
    w("")
    w(f"- **Guide build:** [{raw_title}]({M['url']}) by **{meta['author']}**" + (f" (updated {str(meta.get('updated_at',''))[:10]})" if meta.get("updated_at") else "") + ". Variants used: " + ", ".join(f"`{s['title']}`" for s in stages) + ".")
    if E:
        w(f"- **Endgame target:** [{em['author']} — poe.ninja snapshot]({E['url']}) — **Level {em['level']} {em['ascendancy']}** ({em.get('class')}), gear/links/passive tree taken from poe.ninja's PoB2 export.")
    w("- **Tree names / gem IDs:** GGG's 1.0 passive-tree export (`grindinggear/poe2-skilltree-export`) and Path of Building 2's 1.0 gem data.")
    w("")
    w("## Format reality check")
    w("")
    w("| Thing | What it is | Use it in |")
    w("|---|---|---|")
    w("| `.build` (JSON) | GGG's official Build Planner format. Highlights passives, ascendancy, gems/supports and gear hints in the game. | Path of Exile 2. Also accepted by SolvedExile as a *guide build* (tree, skills, gear hints; stats only partially calculated). |")
    w("| `.pob.txt` (PoB2 code) | Path of Building 2 export code (zlib-compressed XML). Full tree, gems, items and config. | Path of Building 2, SolvedExile. Needed for full SolvedExile calculations. |")
    w("| SolvedExile share link (`app.solvedexile.com/b/...` or `#b=...`) | SolvedExile's own saved snapshot from Share -> Copy link. | SolvedExile only; the game cannot read it. |")
    w("")
    w("SolvedExile and the in-game Build Planner are **not the same system**. SolvedExile reads raw PoB2 codes/links, XML and `.build` files; the game only reads `.build` files (or account subscriptions).")
    w("")

    # ---------------------------------------------------------------- stage map
    w("## Stage map")
    w("")
    w("| # | Stage | Level target | Ascendancy | Passives (unique) | Active skill groups | File for the game | SolvedExile |")
    w("|---|---|---|---|---|---|---|---|")
    for s in stages:
        w(f"| {s['number']} | {s['title']} | ~{s['level_range']} | {s['ascendancy_name']} | {counts_text(s['counts'])} | {len(s['skills'])} | [`{pref}{s['files']['build']}`]({pref}{s['files']['build']}) | Import `{pref}{s['files']['build']}` as a guide build |")
    if E:
        w(f"| {len(stages)+1} | Endgame target — {em['ascendancy']} | {em['level']} (snapshot) | {em['ascendancy']} | {esc['clean_total']} total = {esc['clean_main']} main/asc + {esc['clean_weapon_set_1']} WS1 + {esc['clean_weapon_set_2']} WS2 | {len(E['skills'])} | [`{pref}{E['files']['build']}`]({pref}{E['files']['build']}) | Paste [`{pref}{E['files']['pob_txt']}`]({pref}{E['files']['pob_txt']}) (full build) or import the `.build` as a guide build |")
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
    w("- **SolvedExile:** `Builds -> Import -> Paste a build` (or `File`), choose Path of Exile 2, paste a PoB code or drop/select a `.build`. Guide `.build` files open as guide builds; the endgame `.pob.txt` gives the full calculation." + ("" if E else " Use the original PoB code from the guide author if you need full SolvedExile calculations for the final stage."))
    w("")

    # ---------------------------------------------------------------- guide overview
    w("## How the build plays (from the guide)")
    w("")
    for sec in M.get("guide_sections", []):
        if sec.get("title") in ("Build Overview", "How it Plays", "How it Works"):
            txt = promo_filter(sec.get("text", "").strip())
            txt = re.sub(r"\n{3,}", "\n\n", txt)
            w(f"**{sec['title'].strip()}**")
            w("")
            w(txt)
            w("")
    if M.get("strengths"):
        w("**Guide strengths:** " + ", ".join(x.strip("- ").strip() for x in M["strengths"].splitlines() if x.strip()))
        w("")
    if M.get("weaknesses"):
        w("**Guide weaknesses:** " + ", ".join(x.strip("- ").strip() for x in M["weaknesses"].splitlines() if x.strip()))
        w("")
    for key in ("descriptionPoeEquipment", "descriptionPoeSkillGems", "descriptionPoe2PassiveTree"):
        note = next((s.get("widget_notes", {}).get(key) for s in stages if s.get("widget_notes", {}).get(key)), None)
        if note:
            label = {"descriptionPoeEquipment": "Gearing rules while leveling", "descriptionPoeSkillGems": "Skill notes", "descriptionPoe2PassiveTree": "Passive tree notes"}[key]
            w(f"**{label}**")
            w("")
            w(note.strip())
            w("")

    # ---------------------------------------------------------------- stages
    prev_priority = set()
    prev_ws = [set(), set(), set(), set()]
    prev_supports = {}
    for i, s in enumerate(stages):
        c = s["counts"]; tl = s["title"]
        w(f"## Stage {s['number']} — {tl} (target level ~{s['level_range']}) · {s['ascendancy_name']}")
        w("")
        w(f"**File for the game:** [`{s['files']['build']}`]({pref}{s['files']['build']}) · **Source variant:** `{tl}` from the {source_label} guide. Representative level for calculations: {s['level']}.")
        w("")
        range_kind = s.get("level_range_source")
        if range_kind == "heuristic" or not range_kind:
            w(f"**Goal:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. The target band (levels ~{s['level_range']}) is our heuristic" + (" (the guide title gives no character-level range)." if source == "maxroll" else "; the source export gives no explicit character-level range."))
        else:
            w(f"**Goal:** follow this stage's tree, gem links and gear checklist; use it until the next stage's requirements are met. Level range taken from the guide: ~{s['level_range']}.")
        w("")
        # passives
        w(f"**Passive tree ({counts_text(c)} unique passives):**")
        w("")
        main_pass = s["passives"]["main"]
        asc_not = [x["name"] for x in main_pass if x.get("ascendancy") and x.get("notable")]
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
            w("- Ascendancy notables: " + ", ".join(f"**{n}**" for n in asc_not) + ".")
        else:
            w("- Ascendancy notables: none are listed in this `.build` export. Spend ascendancy points toward the notables in the guide's final variant as you unlock them.")
        if kstone:
            w("- Keystones: " + ", ".join(f"**{n}**" for n in kstone) + ".")
        pr_main = [p for p in (s.get("priorities", {}).get("main") or []) if p.get("num") in {str(x.get("num")) for x in main_pass}]
        pr_asc = [p for p in (s.get("priorities", {}).get("ascendancy") or []) if p.get("num") in {str(x.get("num")) for x in main_pass}]
        prs = pr_main + pr_asc
        new_pr = [p for p in prs if p["num"] not in prev_priority]
        prev_priority |= {p["num"] for p in prs}
        if new_pr:
            w("- Notable order from the guide (new this stage): " + "; ".join(f"{j+1}. {p['name']}" + (" *(keystone)*" if (p.get('type') or '').upper().startswith('KEY') else "") for j, p in enumerate(new_pr)) + ".")
        for ws_key, ws_label, idx in (("weapon_set_1", "Weapon set 1", 1), ("weapon_set_2", "Weapon set 2", 2), ("weapon_set_3", "Weapon set 3", 3)):
            arr = s["passives"].get(ws_key) or []
            nums = {str(x.get("num")) for x in arr}
            new_ws = [x for x in arr if str(x.get("num")) not in prev_ws[idx]]
            prev_ws[idx] |= nums
            if arr:
                nots = [x["name"] for x in arr if x.get("notable") or x.get("keystone")]
                w(f"- {ws_label}: {len(arr)} points" + ("; notables: " + ", ".join(f"**{n}**" for n in nots) if nots else "") + (f". New this stage: {len(new_ws)} points." if i > 0 else "."))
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
        # skills
        w("**Skills and supports:**")
        w("")
        w("| Active skill | Unlock level | Supports (in this stage) | New supports vs previous stage |")
        w("|---|---:|---|---|")
        cur_supports = {}
        for sk in s["skills"]:
            li = sk.get("level_interval")
            unlock = str(li[0]) if isinstance(li, list) and li else ("start" if not li else str(li))
            sup_ids = [x["id"] for x in sk["supports"]]
            cur_supports[sk["id"]] = set(sup_ids)
            old = prev_supports.get(sk["id"], set())
            new_s = [x["name"] for x in sk["supports"] if x["id"] not in old]
            w(f"| **{sk['name']}** | {unlock} | {', '.join(x['name'] for x in sk['supports']) or '—'} | {', '.join(new_s) if new_s else '—'} |")
        prev_supports = cur_supports
        w("")
        w("Unlock levels are the minimum character levels present on the export where available; `start` means no level restriction was exported (not proof of a level-1 requirement).")
        late_unlocks = [f"{sk['name']} (level {sk['level_interval'][0]})" for sk in s["skills"] if isinstance(sk.get("level_interval"), list) and sk["level_interval"] and sk["level_interval"][0] > s["level"]]
        if late_unlocks:
            w(f"Listed in this stage's export but with a later level requirement: {', '.join(late_unlocks)} — add them when available.")
        w("")
        # gear
        inv = s.get("inventory_slots") or []
        prev_inv = stages[i - 1].get("inventory_slots") if i > 0 else None
        if prev_inv is not None and inv == prev_inv:
            w("**Gear checklist:** unchanged from the previous stage (the export has the same slots and notes). Keep following the gearing rules above.")
            w("")
        else:
            w("**Gear checklist for this stage:**")
            w("")
            w("| Slot | Base / unique | Key mods / stat priorities (first few) |")
            w("|---|---|---|")
            for slot, gtitle, mods in gear_rows(inv):
                w(f"| {slot} | {gtitle} | {mods or '—'} |")
            w("")
            w("Gear entries are base types plus stat priorities/notes from the export, not exact items. Prioritise the listed mods and update slots as you go.")
            w("")

    # ---------------------------------------------------------------- endgame (optional)
    if E:
        n = len(stages) + 1
        w(f"## Stage {n} — Endgame target: Level {em['level']} {em['ascendancy']} (poe.ninja snapshot)")
        w("")
        w(f"**Files:** [`{pref}{E['files']['build']}`]({pref}{E['files']['build']}) for the game planner · [`{pref}{E['files']['pob_txt']}`]({pref}{E['files']['pob_txt']}) for SolvedExile / Path of Building 2 (full build with items and config).")
        w("")
        w("### Snapshot stats (from the poe.ninja PoB2 export)")
        w("")
        st = em.get("stats", {})
        def fnum(v, digits=0):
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
            mods_txt = "; ".join(mods[:5]) + ("; ..." if len(mods) > 5 else "")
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
            w(f"- Farm with the Stage {s4['number']} {old_asc_display} build and assemble the endgame gear above; a full late-game respec costs a large amount of gold and the {new_asc_display} tree expects the endgame gear's attributes, resistances and defences.")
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
        def by_set(group):
            return {x["id"]: x for x in group}
        diff_sections = []
        for key, label in (("main", "Main tree + ascendancy"), ("weapon_set_1", "Weapon set 1"), ("weapon_set_2", "Weapon set 2")):
            old = by_set(s4["passives"].get(key) or []); new = by_set(end_pass.get(key) or [])
            rem = [old[k] for k in old if k not in new]; add = [new[k] for k in new if k not in old]
            diff_sections.append((key, label, len([k for k in old if k in new]), rem, add))
        w(f"### {sec_tree}. Tree respec at a glance (Stage {s4['number']} {old_asc_display} -> Stage {n} {new_asc_display})")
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

    # ---------------------------------------------------------------- limits
    w("## Known limits of the source data")
    w("")
    if source == "mobalytics":
        w("- Mobalytics `.build` exports can use illustrative rares, list skills before/after their practical unlock point, duplicate attribute nodes, and omit ascendancy nodes in early variants. Duplicates are removed and legacy `Charm1/2/3` inventory hints are normalised to `Flask1` slots (`slot_x` 2/3/4); the passive sets and item hints are otherwise unchanged.")
    elif source == "maxroll":
        w("- Maxroll stages are its own `Export a build file` downloads, one per planner profile (Campaign / Maps / Endgame). They already contain allocation-step notes; gear entries are base types plus stat-priority text, not exact items. Maxroll exports charms as `Trinket1` (`slot_x` 2/3/4) and flasks as `Flask1` (`slot_x` 0/1); those ids are left as Maxroll exported them. Other exporters (Mobalytics `Charm1`, PoB2 `Flask1` x=2..4) disagree on charm slot ids, so verify charm hints in the 1.0 client.")
        w("- Maxroll guide level bands are heuristic unless the variant title itself contains a `Lvl A-B` range; Maxroll `.build` exports commonly set `level_interval` to `[1, 100]` for every passive.")
    else:
        w("- Guide `.build` files are guide snapshots; stat calculations in SolvedExile are incomplete for `.build` imports.")
    if E:
        w(f"- poe.ninja's Build Planner export omits items and includes quest-flag pseudo-passives; {esc['removed_non_tree']} non-tree quest flags were removed and gear hints merged from the PoB2 export. Use the PoB2 code for exact endgame item mods, config and calculated stats.")
    w("- Guide site pages and embedded data can change; source PoB codes can lag behind a guide's `.build` exports. Always compare against the live page before spending currency.")
    w("- PoE 2 1.0 is new (December 2026); balance patches can change gems, passives and costs.")
    w("")

    text = "\n".join(L).rstrip() + "\n"
    (outdir / args.filename).write_text(text, encoding="utf-8")
    manifest = {
        "title": f"{raw_title}" + (f" -> Endgame {em['ascendancy']}" if E else ""),
        "stages": [{"number": s["number"], "title": s["title"], "files": s["files"]} for s in stages] + ([{"number": len(stages) + 1, "title": f"Endgame {em['ascendancy']}", "files": E["files"]}] if E else []),
        "plan": args.filename, "solvedexile_link": args.solvedexile_link,
    }
    (outdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {outdir / args.filename} ({len(text)} chars, {'two-source' if E else 'guide-only'} mode)")


if __name__ == "__main__":
    main()
