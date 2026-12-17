"""Shared helpers for the poe2-build-planner skill (Python 3.9+, stdlib only)."""
from __future__ import annotations

import base64
import copy
import gzip
import json
import re
import unicodedata
import zlib
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# ---------------------------------------------------------------------------
# Text / markup helpers
# ---------------------------------------------------------------------------

def clean_stat(text: str) -> str:
    """Turn GGG/PoB markup like [StunThreshold|Stun Threshold] into plain text."""
    if not text:
        return ""
    s = re.sub(r"\[[^\]|]+\|([^\]]+)\]", r"\1", text)
    s = re.sub(r"\[([^\]]+)\]", r"\1", s)
    s = s.replace("<underline>{", "").replace("}", "")
    return s.strip()


def rich_text(node) -> str:
    """Render Mobalytics lexical rich-text JSON to readable Markdown-ish text."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return "".join(rich_text(x) for x in node)
    if not isinstance(node, dict):
        return ""
    if isinstance(node.get("value"), dict) and "root" in node["value"]:
        return rich_text(node["value"]["root"])
    if "root" in node and "children" not in node and "type" not in node:
        return rich_text(node["root"])
    t = node.get("type")
    if t == "text":
        return node.get("text", "")
    if t == "static-data-widget":
        return f"[{node.get('label') or node.get('id') or '?'}]"
    if t == "linebreak":
        return "\n"
    inner = rich_text(node.get("children") or [])
    if t in ("paragraph", "heading"):
        return inner + "\n"
    if t == "listitem":
        return "- " + inner + "\n"
    if t == "link":
        return inner
    if t == "rotation-container":
        return inner
    if t == "rotation-title":
        return (inner + "\n") if inner.strip() else ""
    if t == "rotation":
        lines = []
        data = node.get("data") or {}
        for phase in ("opener", "loop"):
            parts = []
            for it in data.get(phase) or []:
                if not isinstance(it, dict):
                    continue
                nm = ((it.get("entity") or {}).get("name") or "").strip()
                if not nm:
                    continue
                hint = (it.get("hint") or "").strip()
                parts.append(f"{nm} ({hint})" if hint else nm)
            if parts:
                lines.append(" -> ".join(parts))
        return ("\n".join(lines) + "\n") if lines else ""
    if t == "rotation-description":
        return (inner + "\n") if inner.strip() else ""
    return inner


def strip_braces(s: str) -> str:
    return (s or "").replace("{", "(").replace("}", ")")


def to_ascii(s: str) -> str:
    """Normalise common Unicode punctuation to plain ASCII (safe for .build note text)."""
    if not s:
        return ""
    repl = {
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "-", "\u2026": "...", "\u00a0": " ",
        "\u2022": "-", "\u2192": "->", "\u00d7": "x",
    }
    for k, v in repl.items():
        s = s.replace(k, v)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return s


def plain_note_text(s: str, strip_markup: bool = False) -> str:
    """Make guide text safe for .build descriptions/additional_text: ASCII, no brace markup."""
    s = to_ascii(s or "").replace("\r", "\n")
    if strip_markup:
        s = re.sub(r"<[^>]+>", "", s)
    s = strip_braces(s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


# ---------------------------------------------------------------------------
# Point / level arithmetic (PoE 2 1.0)
# ---------------------------------------------------------------------------

LEVEL_UP_POINTS_MAX = 99            # levels 2..100
CAMPAIGN_POINTS_STANDARD = 24       # standard campaign quest passive points
CAMPAIGN_POINTS_EXTRA = 2           # two single-point optional rewards
ASCENDANCY_POINTS_TOTAL = 8         # 4 in campaign + 4 from endgame trials, separate pool


def level_for_regular_points(points, campaign_points=CAMPAIGN_POINTS_STANDARD):
    """Naive derived level for a regular passive-point total (None if impossible with that budget).

    Regular points = (character level - 1) level-up points + campaign_points.  This ignores
    points that are not yet available at low levels, so treat low-level results as estimates.
    """
    if points is None:
        return None
    lap = int(points) - int(campaign_points)
    if lap < 0 or lap > LEVEL_UP_POINTS_MAX:
        return None
    return lap + 1


def point_math(regular_points):
    """Derived level checks used when planner exports carry no character level (level_interval [0,100])."""
    max_standard = LEVEL_UP_POINTS_MAX + CAMPAIGN_POINTS_STANDARD
    max_extra = LEVEL_UP_POINTS_MAX + CAMPAIGN_POINTS_STANDARD + CAMPAIGN_POINTS_EXTRA
    return {
        "regular_points": regular_points,
        "max_regular_standard": max_standard,
        "max_regular_with_extra": max_extra,
        "level_with_24_campaign": level_for_regular_points(regular_points, CAMPAIGN_POINTS_STANDARD),
        "level_with_26_campaign": level_for_regular_points(regular_points, CAMPAIGN_POINTS_STANDARD + CAMPAIGN_POINTS_EXTRA),
        "over_budget": regular_points is not None and regular_points > max_extra,
        "ascendancy_points_separate": ASCENDANCY_POINTS_TOTAL,
    }


def regular_points_at_level(level, campaign_points=CAMPAIGN_POINTS_STANDARD, extra_rewards=0):
    """Regular passive points available at a character level (levels 2-100 -> 1 point each)."""
    try:
        lv = max(1, min(int(level), 100))
    except Exception:
        return 0
    return (lv - 1) + int(campaign_points) + int(extra_rewards)


POINT_MATH_REFERENCE = (
    "Levels 2-100 grant 99 passive points (1 per level-up). The standard 1.0 campaign grants "
    "24 regular passive points from quests (26 with both extra single-point rewards), so a Lv 100 "
    "character has up to 123 regular points (125 with both extras). Ascendancy points (up to 8: "
    "4 in the campaign, 4 from endgame trials) and Weapon Set passive points (up to 24 from dedicated "
    "Weapon Set Passive Skill Point quest rewards) are separate pools and are NOT paid for from the "
    "regular pool. Derived checks: 72 regular points ~Lv 49-53 depending on campaign progress; 97 "
    "~Lv 74 with all 24 campaign points; 114 ~Lv 91 (or ~Lv 89 with both extras); 124 needs both "
    "extras and ~Lv 99-100."
)


# ---------------------------------------------------------------------------
# Static data: GGG passive tree + gem database
# ---------------------------------------------------------------------------

class GameData:
    def __init__(self, tree=None, gems=None):
        self.tree = tree or load_json_gz(ASSETS / "ggg_skilltree.json.gz")
        self.gems = gems or load_json_gz(ASSETS / "gem_db.json.gz")
        self.nodes_by_id = {}
        self.nodes_by_num = {}
        for num, n in self.tree["nodes"].items():
            nid = n.get("id")
            if nid:
                self.nodes_by_id.setdefault(nid, n)
            if n.get("skill") is not None:
                self.nodes_by_num[str(n["skill"])] = n
        self.asc_by_id = {}
        self.asc_id_by_name = {}
        for cls in self.tree.get("classes", []):
            for asc in cls.get("ascendancies", []):
                aid = asc.get("id")
                if aid:
                    self.asc_by_id[aid] = {"class": cls.get("name"), "name": asc.get("name") or aid}
                    if asc.get("name"):
                        self.asc_id_by_name[asc["name"].lower()] = aid
        # Lower-cased node names for stale-note cross-checks (planner notes can mention
        # ascendancy or passive names that no longer exist in the 1.0 tree export).
        self.node_names_lower = set()
        for n in self.nodes_by_id.values():
            nm = (n.get("name") or "").strip()
            if nm:
                self.node_names_lower.add(nm.lower())
        self.asc_notable_names_lower = {
            (n.get("name") or "").strip().lower()
            for n in self.nodes_by_id.values()
            if n.get("isNotable") and n.get("ascendancyId") and n.get("name")
        }

    def has_node_name(self, name):
        return (name or "").strip().lower() in self.node_names_lower

    def node(self, node_id):
        return self.nodes_by_id.get(node_id)

    def num(self, node_id):
        n = self.nodes_by_id.get(node_id)
        return str(n.get("skill")) if n and n.get("skill") is not None else None

    def node_name(self, node_id):
        n = self.node(node_id)
        return n.get("name") if n else None

    def node_info(self, entry):
        """entry: BuildPassive dict or string id."""
        if isinstance(entry, str):
            entry = {"id": entry}
        nid = entry.get("id", "")
        n = self.node(nid)
        if not n:
            return {"id": nid, "missing": True, "name": nid, "weapon_set": entry.get("weapon_set")}
        return {
            "id": nid,
            "num": n.get("skill"),
            "name": n.get("name", nid),
            "notable": bool(n.get("isNotable")),
            "keystone": bool(n.get("isKeystone")),
            "ascendancy": n.get("ascendancyId"),
            "stats": [clean_stat(s) for s in n.get("stats", [])],
            "weapon_set": entry.get("weapon_set"),
        }

    def gem(self, gem_id):
        g = self.gems.get(gem_id)
        if g:
            return g
        tail = gem_id.split("/")[-1]
        return {"name": re.sub(r"(Two|Three)$", lambda m: " " + {"Two": "II", "Three": "III"}[m.group(1)], tail), "gameId": gem_id, "unknown": True}

    def asc_name(self, asc_id):
        a = self.asc_by_id.get(asc_id or "")
        return f"{a['name']} ({a['class']})" if a else (asc_id or "?")


def load_json_gz(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


_GAME_DATA = None


def game_data() -> GameData:
    global _GAME_DATA
    if _GAME_DATA is None:
        _GAME_DATA = GameData()
    return _GAME_DATA


# ---------------------------------------------------------------------------
# Path of Building 2 codec + XML parsing
# ---------------------------------------------------------------------------

def decode_pob(code: str) -> str:
    code = "".join((code or "").split())
    if code.startswith("http"):
        raise ValueError("Expected a raw PoB code, got a URL. Fetch the raw code first.")
    raw = code.replace("-", "+").replace("_", "/")
    raw += "=" * (-len(raw) % 4)
    data = base64.b64decode(raw)
    try:
        data = zlib.decompress(data)
    except zlib.error:
        data = zlib.decompress(data[4:])
    xml = data.decode("utf-8", errors="replace")
    if "<PathOfBuilding2" not in xml:
        raise ValueError("Decoded payload is not a PathOfBuilding2 XML (PoB1 codes are not supported).")
    return xml


def encode_pob(xml: str) -> str:
    return base64.urlsafe_b64encode(zlib.compress(xml.encode("utf-8"), 9)).decode("ascii").rstrip("=")


def _csv(text):
    return [x.strip() for x in (text or "").split(",") if x.strip()]


def parse_pob_xml(xml: str) -> dict:
    root = ET.fromstring(xml)
    if root.tag != "PathOfBuilding2":
        raise ValueError(f"Not a PoB2 XML (root is {root.tag})")
    b = root.find("Build")
    if b is None:
        raise ValueError("PoB2 XML has no <Build> element")
    out = {
        "build": dict(b.attrib),
        "stats": {p.get("stat"): p.get("value") for p in b.findall("PlayerStat") if p.get("stat")},
        "specs": [],
        "skill_sets": [],
        "items": {},
        "item_sets": [],
        "notes": (root.findtext("Notes") or "").strip(),
        "tree_version": None,
    }
    tree = root.find("Tree")
    if tree is not None:
        out["active_spec"] = tree.get("activeSpec", "1")
        for spec in tree.findall("Spec"):
            rec = {
                "attrs": {k: v for k, v in spec.attrib.items() if k != "nodes"},
                "nodes": _csv(spec.get("nodes", "")),
                "weapon_set_1": _csv(spec.find("WeaponSet1").get("nodes", "")) if spec.find("WeaponSet1") is not None else [],
                "weapon_set_2": _csv(spec.find("WeaponSet2").get("nodes", "")) if spec.find("WeaponSet2") is not None else [],
                "weapon_set_3": _csv(spec.find("WeaponSet3").get("nodes", "")) if spec.find("WeaponSet3") is not None else [],
                "sockets": [dict(s.attrib) for s in (spec.find("Sockets") or [])],
                "overrides": {},
            }
            ov = spec.find("Overrides/AttributeOverride")
            if ov is not None:
                for k, v in ov.attrib.items():
                    rec["overrides"][k] = _csv(v)
            out["specs"].append(rec)
        if out["specs"]:
            out["tree_version"] = out["specs"][0]["attrs"].get("treeVersion")
    skills = root.find("Skills")
    if skills is not None:
        out["active_skill_set"] = skills.get("activeSkillSet", "1")
        for ss in skills.findall("SkillSet"):
            groups = []
            for sk in ss.findall("Skill"):
                gems = []
                for g in sk.findall("Gem"):
                    rec = dict(g.attrib)
                    gems.append(rec)
                groups.append({"attrs": dict(sk.attrib), "gems": gems})
            out["skill_sets"].append({"id": ss.get("id", "1"), "groups": groups})
    items_el = root.find("Items")
    if items_el is not None:
        for it in items_el.findall("Item"):
            out["items"][it.get("id")] = _clean_item_text(it.text or "")
        for iset in items_el.findall("ItemSet"):
            out["item_sets"].append({
                "attrs": dict(iset.attrib),
                "slots": [dict(sl.attrib) for sl in iset.findall("Slot")],
            })
    return out


def _clean_item_text(text):
    lines = [ln.strip() for ln in (text or "").replace("\t", "").splitlines()]
    return "\n".join(ln for ln in lines if ln)


def active_spec(parsed):
    idx = int(parsed.get("active_spec", "1") or "1") - 1
    specs = parsed.get("specs") or []
    return specs[idx] if 0 <= idx < len(specs) else (specs[0] if specs else None)


def active_skill_set(parsed):
    sets = parsed.get("skill_sets") or []
    aid = str(parsed.get("active_skill_set", "1") or "1")
    for s in sets:
        if str(s.get("id")) == aid:
            return s
    return sets[0] if sets else None


def active_item_set(parsed):
    sets = parsed.get("item_sets") or []
    for s in sets:
        if s.get("attrs", {}).get("id") == "1":
            return s
    return sets[0] if sets else None


STAT_KEYS_COMMON = [
    "Life", "EnergyShield", "Mana", "Spirit", "SpiritUnreserved", "Armour", "Evasion",
    "Str", "Dex", "Int", "FireResist", "ColdResist", "LightningResist", "ChaosResist",
    "TotalDPS", "CombinedDPS", "TotalEHP", "EffectiveMovementSpeedMod",
]


def pob_summary(parsed: dict) -> dict:
    st = parsed.get("stats", {})
    return {
        "build": {k: parsed["build"].get(k) for k in ("level", "className", "ascendClassName", "mainSocketGroup") if k in parsed["build"]},
        "stats": {k: st[k] for k in STAT_KEYS_COMMON if k in st},
        "tree_version": parsed.get("tree_version"),
        "notes": (parsed.get("notes") or "")[:2000],
    }


# ---------------------------------------------------------------------------
# Item text parsing + PoB -> .build conversion
# ---------------------------------------------------------------------------

INVENTORY_MAP = {
    # PoB slot -> (GGG .build inventory_id, slot_x or None)
    "Weapon 1": ("Weapon1", None),
    "Weapon 2": ("Offhand1", None),
    "Weapon 1 Swap": ("Weapon2", None),
    "Weapon 2 Swap": ("Offhand2", None),
    "Weapon 1 Set 3": ("Weapon3", None),
    "Weapon 2 Set 3": ("Offhand3", None),
    "Helmet": ("Helm1", None),
    "Body Armour": ("BodyArmour1", None),
    "Gloves": ("Gloves1", None),
    "Boots": ("Boots1", None),
    "Amulet": ("Amulet1", None),
    "Ring 1": ("Ring1", None),
    "Ring 2": ("Ring2", None),
    "Ring 3": ("Ring3", None),
    "Belt": ("Belt1", None),
    "Flask 1": ("Flask1", 0),
    "Flask 2": ("Flask1", 1),
    "Charm 1": ("Flask1", 2),
    "Charm 2": ("Flask1", 3),
    "Charm 3": ("Flask1", 4),
}

VALID_INVENTORY_IDS = {
    "Weapon1", "Weapon2", "Offhand1", "Offhand2", "Weapon3", "Offhand3",
    "Helm1", "BodyArmour1", "Gloves1", "Boots1", "Amulet1", "Belt1",
    "Ring1", "Ring2", "Ring3", "Flask1", "Trinket1",
    # legacy / third-party ids still seen in the wild
    "Charm1", "Charm2", "Charm3", "Helm", "Amulet", "Ring", "Gloves", "Boots", "Belt",
    "BodyArmour", "Weapon", "Offhand", "Flask", "Flask2",
}

_META_PREFIXES = (
    "Rarity:", "Unique ID:", "Item Level:", "Quality:", "Sockets:", "Rune:", "LevelReq:",
    "Implicits:", "Variant:", "Selected Variant:", "Limited to:", "Requires Level", "Note:",
    "Requires:", "Str:", "Dex:", "Int:", "Armour:", "Evasion:", "Energy Shield:", "Ward:",
    "Spirit:", "Charm Slots:", "Item Class:", "Radius:", "Source:",
)
_FLAG_LINES = {"Corrupted", "Sanctified", "Mirrored", "Split", "Unmodifiable", "Identified", "Fractured"}


def _tag_strip(line: str) -> str:
    # PoB annotation tags: {fractured}, {crafted}, {desecrated}, {enchant}, {rune}, {variant:1}, ...
    s = re.sub(r"^(?:\{[^{}]*\})+", "", line)
    return s.strip()


def parse_pob_item_text(text: str) -> dict:
    """Parse a PoB item copy/paste block into rarity, name, base, mods, level_req, runes."""
    lines = _clean_item_text(text).split("\n") if text else []
    info = {"rarity": "NORMAL", "name": lines[0] if lines else "", "base": "", "mods": [], "level_req": None, "runes": [], "raw_lines": lines}
    if not lines:
        return info
    idx = 0
    if lines[0].startswith("Rarity:"):
        info["rarity"] = lines[0].split(":", 1)[1].strip().upper()
        idx = 1
    name = lines[idx] if idx < len(lines) else ""
    info["name"] = name
    idx += 1
    # Rare/unique/relic have a separate base type line; magic/normal usually do not.
    if info["rarity"] in ("RARE", "UNIQUE", "RELIC") and idx < len(lines) and not _is_meta_or_flag(lines[idx]):
        info["base"] = lines[idx]
        idx += 1
    else:
        info["base"] = name
    for ln in lines[idx:]:
        if ln.startswith("LevelReq:"):
            try:
                info["level_req"] = int(re.search(r"\d+", ln).group(0))
            except Exception:
                pass
            continue
        if ln.startswith("Rune:"):
            info["runes"].append(ln.split(":", 1)[1].strip())
            continue
        if _is_meta_or_flag(ln):
            continue
        txt = _tag_strip(ln)
        if not txt or txt.startswith("Grants Skill:"):
            continue
        info["mods"].append(txt)
    return info


def _is_meta_or_flag(line: str) -> bool:
    s = line.strip()
    if s in _FLAG_LINES:
        return True
    return any(s.startswith(p) for p in _META_PREFIXES)


def item_to_build_entry(pob_slot: str, text: str, max_mod_lines=8) -> dict | None:
    mapping = INVENTORY_MAP.get(pob_slot)
    if not mapping:
        return None
    inv_id, slot_x = mapping
    info = parse_pob_item_text(text)
    entry = {"inventory_id": inv_id}
    if slot_x is not None:
        entry["slot_x"] = slot_x
    if info["level_req"]:
        entry["level_interval"] = [info["level_req"], 100]
    rarity = info["rarity"]
    if rarity in ("UNIQUE", "RELIC"):
        entry["unique_name"] = info["name"]
        header = f"UNIQUE - {info['name']}" + (f" ({info['base']})" if info["base"] and info["base"] != info["name"] else "")
        lines = [header] + info["mods"][:max_mod_lines]
        if info["runes"]:
            lines.append("Runes: " + ", ".join(info["runes"]))
    elif rarity in ("RARE", "MAGIC"):
        header = f"{rarity} - {info['base'] or info['name']}"
        if rarity == "RARE" and info["name"]:
            header += f' "{info["name"]}"'
        lines = [header] + info["mods"][:max_mod_lines]
        if info["runes"]:
            lines.append("Runes: " + ", ".join(info["runes"]))
    else:
        lines = [f"NORMAL - {info['name']}"] + info["mods"][:max_mod_lines]
    entry["additional_text"] = strip_braces("\n".join(lines))[:1200]
    return entry


def ascendancy_id_from_pob(parsed: dict, gd: GameData | None = None) -> str | None:
    gd = gd or game_data()
    spec = active_spec(parsed) or {}
    aid = spec.get("attrs", {}).get("ascendancyInternalId")
    if aid and aid in gd.asc_by_id:
        return aid
    name = (parsed.get("build", {}).get("ascendClassName") or "").strip().lower()
    return gd.asc_id_by_name.get(name)


def build_from_pob(parsed: dict, gd: GameData | None = None, *, name=None, author=None, link=None, description=None, drop_unknown_passives=True) -> tuple[dict, dict]:
    """Convert parsed PoB2 XML into a normalised .build dict + report."""
    gd = gd or game_data()
    report = {"warnings": [], "dropped_passives": []}
    spec = active_spec(parsed) or {}
    passives = []

    def add_nodes(nums, weapon_set=None):
        for num in nums:
            node = gd.nodes_by_num.get(str(num))
            if not node or not node.get("id"):
                report["warnings"].append(f"unmapped PoB passive node {num}")
                continue
            entry = {"id": node["id"]}
            if weapon_set:
                entry["weapon_set"] = weapon_set
            passives.append(entry)

    ws1 = list(spec.get("weapon_set_1", []))
    ws2 = list(spec.get("weapon_set_2", []))
    ws3 = list(spec.get("weapon_set_3", []))
    ws_all = set(ws1) | set(ws2) | set(ws3)
    # PoB's <Spec nodes="..."> includes the weapon-set nodes too; remove them before re-adding with weapon_set markers.
    add_nodes([n for n in spec.get("nodes", []) if n not in ws_all])
    add_nodes(ws1, 1)
    add_nodes(ws2, 2)
    add_nodes(ws3, 3)

    skills = []
    seen_active_gemm = set()
    ss = active_skill_set(parsed) or {"groups": []}
    for grp in ss.get("groups", []):
        a = grp.get("attrs", {})
        if str(a.get("enabled", "true")).lower() == "false":
            continue
        gems = [g for g in grp.get("gems", []) if str(g.get("enabled", "true")).lower() != "false" and g.get("gemId")]
        if not gems:
            continue
        main_idx = _safe_int(a.get("mainActiveSkill"), 0)
        non_support = [g for g in gems if gd.gems.get(g.get("gemId"), {}).get("gemType") != "Support" and "Support" not in g.get("gemId", "")]
        if 1 <= main_idx <= len(gems):
            main = gems[main_idx - 1]
        elif non_support:
            main = non_support[0]
        else:
            continue  # support-only group, nothing to plan
        if gd.gems.get(main.get("gemId"), {}).get("gemType") == "Support":
            if non_support:
                main = non_support[0]
            else:
                continue
        if main.get("gemId") in seen_active_gemm:
            continue  # item-granted / duplicate active group
        seen_active_gemm.add(main.get("gemId"))
        entry = {"id": main["gemId"]}
        supports = [{"id": g["gemId"]} for g in gems if g is not main]
        if supports:
            entry["support_skills"] = supports
        if a.get("label"):
            entry["additional_text"] = a["label"]
        skills.append(entry)

    inv = []
    iset = active_item_set(parsed)
    if iset:
        for slot in iset.get("slots", []):
            iid = slot.get("itemId")
            if not iid or iid == "0" or iid not in parsed.get("items", {}):
                continue
            entry = item_to_build_entry(slot.get("name", ""), parsed["items"][iid])
            if entry:
                inv.append(entry)
            else:
                report["warnings"].append(f"unmapped PoB item slot {slot.get('name')}")

    build = {
        "name": name or _default_build_name(parsed, gd),
        "author": author or "Unknown",
        "link": link or "",
        "description": description or "",
        "ascendancy": ascendancy_id_from_pob(parsed, gd) or "",
        "passives": passives,
        "skills": skills,
        "inventory_slots": inv,
    }
    build = {k: v for k, v in build.items() if v not in ("", None)}
    return build, report


def _safe_int(v, default=0):
    try:
        return int(v)
    except Exception:
        return default


def _default_build_name(parsed, gd):
    cls = parsed.get("build", {}).get("className") or "PoE2"
    asc = parsed.get("build", {}).get("ascendClassName") or ""
    return f"{cls} {asc}".strip() or "PoB2 Build"


# ---------------------------------------------------------------------------
# .build cleaning, normalising, validation
# ---------------------------------------------------------------------------

def passive_key(entry):
    if isinstance(entry, str):
        return (entry, None)
    return (entry.get("id"), entry.get("weapon_set"))


def clean_passives(passives, gd: GameData | None = None, drop_unknown=True):
    gd = gd or game_data()
    out, dropped, seen = [], [], set()
    for entry in passives or []:
        if isinstance(entry, str):
            entry = {"id": entry}
        if not isinstance(entry, dict) or not entry.get("id"):
            dropped.append(entry)
            continue
        nid = entry["id"]
        if nid.startswith("QuestFlagRewardPassive") or (drop_unknown and nid not in gd.nodes_by_id):
            dropped.append(entry)
            continue
        k = passive_key(entry)
        if k in seen:
            continue
        seen.add(k)
        out.append(entry)
    return out, dropped


def normalise_inventory_slots(inv):
    """Move legacy Charm1/2/3 to Flask1 x=2..4 (canonical PoB2 / in-game mapping)."""
    out = []
    for raw in inv or []:
        e = copy.deepcopy(raw)
        iid = e.get("inventory_id", "")
        if iid in ("Charm1", "Charm2", "Charm3"):
            e["inventory_id"] = "Flask1"
            e["slot_x"] = 2 + {"Charm1": 0, "Charm2": 1, "Charm3": 2}[iid] + int(e.get("slot_x", 0) or 0)
            e.pop("slot_y", None)
        elif iid == "Flask1":
            e["slot_x"] = int(e.get("slot_x", 0) or 0)
            if e["slot_x"] >= 2:
                e.pop("slot_y", None)
        out.append(e)
    return out


def validate_build(build, gd: GameData | None = None) -> dict:
    gd = gd or game_data()
    errors, warnings = [], []
    if not isinstance(build, dict):
        return {"errors": ["root is not a JSON object"], "warnings": []}
    if not isinstance(build.get("name"), str) or not build["name"].strip():
        errors.append("name must be a non-empty string")
    asc = build.get("ascendancy")
    if asc and asc not in gd.asc_by_id:
        warnings.append(f"unknown ascendancy id: {asc}")
    if not isinstance(build.get("passives", []), list):
        errors.append("passives must be an array")
    for i, p in enumerate(build.get("passives", []) or []):
        if isinstance(p, str):
            nid, ws = p, None
        elif isinstance(p, dict):
            nid, ws = p.get("id"), p.get("weapon_set")
        else:
            errors.append(f"passives[{i}] is neither string nor object")
            continue
        if not nid:
            errors.append(f"passives[{i}] has no id")
        elif nid not in gd.nodes_by_id:
            if nid.startswith("QuestFlagRewardPassive"):
                warnings.append(f"non-tree quest flag passive present: {nid}")
            else:
                warnings.append(f"passive id not in 1.0 GGG tree export: {nid}")
        if ws is not None and ws not in (0, 1, 2, 3):
            warnings.append(f"passives[{i}].weapon_set unexpected (expected 0..3): {ws}")
    if not isinstance(build.get("skills", []), list):
        errors.append("skills must be an array")
    for i, s in enumerate(build.get("skills", []) or []):
        if isinstance(s, str):
            gid = s
            sups = []
        elif isinstance(s, dict):
            gid = s.get("id")
            sups = s.get("support_skills") or []
        else:
            errors.append(f"skills[{i}] is neither string nor object")
            continue
        if not gid or not str(gid).startswith("Metadata/Items/Gem"):
            errors.append(f"skills[{i}].id is not a gem Metadata path: {gid!r}")
        elif gid not in gd.gems:
            warnings.append(f"gem id not in bundled gem database: {gid}")
        for sp in sups:
            sid = sp if isinstance(sp, str) else sp.get("id")
            if not sid:
                errors.append(f"skills[{i}] has a support without id")
            elif sid not in gd.gems:
                warnings.append(f"support gem id not in bundled gem database: {sid}")
    if not isinstance(build.get("inventory_slots", []), list):
        errors.append("inventory_slots must be an array")
    for i, it in enumerate(build.get("inventory_slots", []) or []):
        if not isinstance(it, dict) or not it.get("inventory_id"):
            errors.append(f"inventory_slots[{i}] has no inventory_id")
            continue
        iid = it["inventory_id"]
        if iid not in VALID_INVENTORY_IDS:
            warnings.append(f"inventory_slots[{i}] unusual inventory_id: {iid}")
        if iid in ("Charm1", "Charm2", "Charm3"):
            warnings.append(f"inventory_slots[{i}] uses legacy {iid}; canonical is Flask1 with slot_x 2..4")
        for field in ("slot_x", "slot_y"):
            if field in it and not isinstance(it[field], int):
                warnings.append(f"inventory_slots[{i}].{field} is not an int")
        lvl = it.get("level_interval")
        if lvl is not None and not (isinstance(lvl, int) or (isinstance(lvl, list) and len(lvl) == 2 and all(isinstance(x, int) for x in lvl))):
            warnings.append(f"inventory_slots[{i}].level_interval has unexpected shape: {lvl!r}")
    for field in ("description", "additional_text"):
        if field in build and isinstance(build[field], str):
            s = build[field]
            if s.count("{") != s.count("}"):
                warnings.append(f"description/top-level {field} has unbalanced braces")
    return {"errors": errors, "warnings": warnings}


def dedupe_keep_order(seq):
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def read_text(path):
    return Path(path).read_text(encoding="utf-8-sig")
