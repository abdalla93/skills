"""Deterministic synthetic fixtures for the poe2-build-planner golden harness."""
from __future__ import annotations

import base64
import gzip
import html
import json
import shutil
import zipfile
import zlib
import xml.etree.ElementTree as ET
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "poe2-build-planner"
ASSETS = SKILL_DIR / "assets"

URL_MOBA = "https://mobalytics.gg/poe2/builds/m1py-shadow-daggers-levelling?ws-abc=activeVariantId%2C6"
URL_MAXROLL_GUIDE = "https://maxroll.gg/poe2/build-guides/the-dagger-shadow-leveling-guide"
URL_MAXROLL_PLANNER = "https://maxroll.gg/poe2/planner/5b9x6007"
URL_POENINJA = "https://poe.ninja/poe2/builds/standard/character/TestAcct/ShredShaman"
URL_SOLVEDEXILE = "https://app.solvedexile.com/b/mb3fazj"


def write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def load_assets() -> tuple[dict, dict]:
    tree = json.load(gzip.open(ASSETS / "ggg_skilltree.json.gz", "rt", encoding="utf-8"))
    gems = json.load(gzip.open(ASSETS / "gem_db.json.gz", "rt", encoding="utf-8"))
    return tree, gems


class Assets:
    def __init__(self) -> None:
        self.tree, self.gems = load_assets()
        self.nodes = self.tree["nodes"]
        self.by_id: dict[str, dict] = {}
        self.by_num: dict[str, dict] = {}
        for n in self.nodes.values():
            nid = n.get("id")
            if nid:
                self.by_id.setdefault(nid, n)
            if n.get("skill") is not None:
                self.by_num[str(n["skill"])] = n
        self.asc_by_id: dict[str, tuple[str | None, str | None]] = {}
        for cls in self.tree.get("classes", []):
            for asc in cls.get("ascendancies", []):
                aid = asc.get("id")
                if aid:
                    self.asc_by_id[aid] = (asc.get("name"), cls.get("name"))
        self.smalls = self._pick_smalls()
        self._validate_ids()

    def _pick_smalls(self) -> list[str]:
        out = []
        for n in sorted(
            (x for x in self.nodes.values()
             if x.get("id") and x.get("skill") is not None and not x.get("ascendancyId")
             and not x.get("isNotable") and not x.get("isKeystone") and x.get("name")
             and x.get("name") != "Attribute" and not str(x.get("id")).startswith("Ascendancy")),
            key=lambda x: int(x["skill"]),
        ):
            out.append(str(n["id"]))
            if len(out) >= 12:
                break
        return out

    def _validate_ids(self) -> None:
        for nid in MAIN_IDS + DRUID1_IDS + DRUID2_IDS + SHADOW1_IDS + ATTR_IDS + KEYSTONE_IDS:
            if nid not in self.by_id:
                raise AssertionError(f"fixture node id missing from assets: {nid}")

    def num(self, node_id: str) -> str:
        n = self.by_id[node_id]
        return str(n["skill"])

    def info(self, node_id: str, weapon_set: int | None = None) -> dict:
        n = self.by_id[node_id]
        return {
            "id": node_id,
            "num": n.get("skill"),
            "name": n.get("name", node_id),
            "notable": bool(n.get("isNotable")),
            "keystone": bool(n.get("isKeystone")),
            "ascendancy": n.get("ascendancyId"),
            "stats": [str(s) for s in (n.get("stats") or [])],
            "weapon_set": weapon_set,
        }


MAIN_IDS = ["ailments38", "mana_regeneration49", "energy_shield34_", "cold_penetration22"]
OTHER_MAIN_IDS = ["poison41", "cold_penetration22", "triggers19", "armour17"]
KEYSTONE_IDS = ["passive_keystone_zealots_oath", "passive_keystone_auto_invocation"]
ATTR_IDS = ["strength18", "dexterity46", "intelligence49", "attributes70"]
DRUID1_IDS = [
    "AscendancyDruid1Start",
    "AscendancyDruid1Notable1",
    "AscendancyDruid1Notable2",
    "AscendancyDruid1Small1",
    "AscendancyDruid1Notable3",
    "AscendancyDruid1Small3",
]
DRUID2_IDS = [
    "AscendancyDruid2Start",
    "AscendancyDruid2Notable1",
    "AscendancyDruid2Notable2",
    "AscendancyDruid2Notable3",
    "AscendancyDruid2Notable4",
    "AscendancyDruid2Small1",
    "AscendancyDruid2Small3",
    "AscendancyDruid2Small5",
]
SHADOW1_IDS = [
    "AscendancyShadow1Start",
    "AscendancyShadow1Notable1",
    "AscendancyShadow1Notable2",
    "AscendancyShadow1Notable3",
    "AscendancyShadow1Notable4",
    "AscendancyShadow1Notable5",
    "AscendancyShadow1Small1",
    "AscendancyShadow1Small2_",
]

GEM_ICE_NOVA = "Metadata/Items/Gems/SkillGemIceNova"
GEM_FROST_BOMB = "Metadata/Items/Gems/SkillGemFrostBomb"
GEM_SPARK = "Metadata/Items/Gems/SkillGemSpark"
GEM_SHROUD = "Metadata/Items/Gems/SkillGemShroud"
GEM_SANDBLAST = "Metadata/Items/Gems/SkillGemSandblast"
GEM_SHRAPNEL = "Metadata/Items/Gems/SkillGemShrapnelTrap"
GEM_DAGGER = "Metadata/Items/Gems/SkillGemPlayerDefaultDagger"
SUP_ABIDING = "Metadata/Items/Gem/SupportGemAbidingHex"
SUP_FIRE = "Metadata/Items/Gems/SkillGemAddedFireDamageSupport"
SUP_RAPID = "Metadata/Items/Gem/SupportGemMartialTempo"
SUP_BREAK_POSTURE = "Metadata/Items/Gems/SupportGemBreakPosture"


def lex(lines: list[str]) -> dict:
    children = []
    for line in lines:
        children.append({"type": "paragraph", "children": [{"type": "text", "text": line}]})
    return {"root": {"type": "root", "children": children}}


def lex_with_heading(heading: str, lines: list[str]) -> dict:
    children = [
        {"type": "heading", "children": [{"type": "text", "text": heading}]},
        {"type": "paragraph", "children": [{"type": "text", "text": "\n".join(lines)}]},
    ]
    return {"root": {"type": "root", "children": children}}


def inv_slot(inv_id: str, *, x: int | None = None, y: int | None = None,
             text: str = "", unique_name: str | None = None,
             level_interval: object = None) -> dict:
    e: dict = {"inventory_id": inv_id}
    if x is not None:
        e["slot_x"] = x
    if y is not None:
        e["slot_y"] = y
    if unique_name:
        e["unique_name"] = unique_name
    if level_interval is not None:
        e["level_interval"] = level_interval
    if text:
        e["additional_text"] = text
    return e


def inv_slot_text(label: str, name: str, mods: list[str], priority: list[str] | None = None) -> str:
    lines = [f"{label} - {name}"] + mods
    if priority:
        lines.append("Stat Priority")
        lines += [f"{i + 1}. {p}" for i, p in enumerate(priority)]
    return "\n".join(lines)


def make_standard_inventory(a: Assets) -> list[dict]:
    return [
        inv_slot("Weapon1", text=inv_slot_text("UNIQUE", "Winter's Bite", ["Adds 10 to 20 Physical Damage", "{crafted} +20% Critical Damage Bonus"], ["Critical Damage Bonus"]), unique_name="Winter's Bite", level_interval=[0, 9]),
        inv_slot("Offhand1", text=inv_slot_text("RARE", "Rare Shield \"Bastion\"", ["+20 to maximum Life", "- 5% to all Resistances"]), level_interval=[0, 9]),
        inv_slot("Helm1", text=inv_slot_text("MAGIC", "Face Mask", ["+10 to Dexterity"]), level_interval=[10, 49]),
        inv_slot("BodyArmour1", text=inv_slot_text("NORMAL", "Waxed Jacket", ["+5 to Evasion Rating"]), level_interval=[10, 49]),
        inv_slot("Gloves1", text=inv_slot_text("RARE", "Sleek Gloves", ["+5% Attack Speed", "Bonded: ignored", "----"]), level_interval=[50, 64]),
        inv_slot("Boots1", text=inv_slot_text("UNIQUE", "Wanderlust", ["+10% Movement Speed"]), unique_name="Wanderlust", level_interval=[50, 64]),
        inv_slot("Belt1", text=inv_slot_text("MAGIC", "Heavy Belt", ["+20 to Strength"]), level_interval=[65, 100]),
        inv_slot("Amulet1", text=inv_slot_text("RARE", "Rare Amulet", ["+1 to Level of all Skills"]), level_interval=[65, 100]),
        inv_slot("Ring1", text=inv_slot_text("RARE", "Rare Ring", ["+10% Fire Resistance"]), level_interval=[65, 100]),
        inv_slot("Ring2", text=inv_slot_text("MAGIC", "Iron Ring", ["Adds 1 to 3 Physical Damage"]), level_interval=[65, 100]),
        inv_slot("Flask1", x=0, text=inv_slot_text("NORMAL", "Life Flask", ["Recovers 100 Life"]), level_interval=[0, 100]),
        inv_slot("Flask1", x=1, text=inv_slot_text("MAGIC", "Mana Flask", ["Recovers 80 Mana"]), level_interval=[0, 100]),
        inv_slot("Trinket1", x=2, text=inv_slot_text("UNIQUE", "Charm of Fire", ["+10% Fire Resistance"]), unique_name="Charm of Fire", level_interval=[0, 100]),
        inv_slot("Trinket1", x=3, text=inv_slot_text("RARE", "Rare Charm", ["+5% Movement Speed"]), level_interval=[10, 100]),
        inv_slot("Trinket1", x=4, text=inv_slot_text("NORMAL", "Stone Charm", ["Stun threshold +20"]), level_interval=[65, 100]),
    ]


def make_skills(prefix: str = "") -> list[dict]:
    return [
        {
            "id": GEM_SHROUD,
            "level_interval": [0, 15],
            "support_skills": [{"id": SUP_ABIDING}, {"id": SUP_BREAK_POSTURE}],
            "additional_text": "Use Shroud before packs and bosses.",
        },
        {
            "id": GEM_SANDBLAST,
            "level_interval": [16, 32],
            "support_skills": [{"id": SUP_ABIDING}, {"id": SUP_RAPID}],
            "additional_text": "Main clear skill.",
        },
        {
            "id": GEM_SPARK,
            "level_interval": [33, 44],
            "support_skills": [{"id": SUP_FIRE}],
            "additional_text": "Single target option.",
        },
        {
            "id": GEM_DAGGER,
            "level_interval": [54, 100],
            "support_skills": [{"id": SUP_RAPID}],
            "additional_text": prefix + "Auto attack fallback.",
        },
    ]


def make_build(name: str, passives: list, skills: list[dict], inventory: list[dict],
               *, author: str = "Fixture Author", link: str = "https://example.test/build",
               description: str = "Original description.", ascendancy: str = "Shadow1",
               api_version: str = "1.0") -> dict:
    return {
        "name": name,
        "author": author,
        "link": link,
        "description": description,
        "ascendancy": ascendancy,
        "passives": passives,
        "skills": skills,
        "inventory_slots": inventory,
    }


# ---------------------------------------------------------------------------
# Fixture writers
# ---------------------------------------------------------------------------

def build_validate_fixtures(root: Path, a: Assets) -> None:
    d = root / "validate"
    d.mkdir(parents=True, exist_ok=True)
    good_passives = [{"id": x} for x in MAIN_IDS] + [{"id": ATTR_IDS[0]}]
    good_skills = [{"id": GEM_ICE_NOVA, "support_skills": [{"id": SUP_ABIDING}]}]
    good_inv = [inv_slot("Weapon1", text="UNIQUE - Winter's Bite\nAdds 10 to 20 Physical Damage")]
    valid = make_build("Valid Build", good_passives, good_skills, good_inv, ascendancy="Shadow1")
    write_json(d / "valid.build", valid)
    write_json(d / "valid2.build", make_build("Second Valid Build", good_passives[:2], good_skills, [],
                                             description="Plain ASCII description.", ascendancy="Druid2"))

    warn_passives = [
        "unknown_passive_id",
        "QuestFlagRewardPassive123",
        {"id": MAIN_IDS[0], "weapon_set": 5},
        {"id": "strength18", "weapon_set": 2},
        "strength18",
    ]
    warn_skills = [
        {"id": "BadGemId"},
        {"id": "Metadata/Items/Gems/SkillGemUnknown", "support_skills": [
            {"id": "Metadata/Items/Gems/SupportGemBreakPosture"},
            {"id": "BadSupport"},
        ]},
        {"id": GEM_ICE_NOVA, "support_skills": ["Metadata/Items/Gems/SupportGemBreakPosture", ""]},
    ]
    warn_inv = [
        inv_slot("MysterySlot", text="odd"),
        inv_slot("Charm1", x=0, y=1, text="legacy"),
        inv_slot("Flask1", x="2", text="bad slot_x"),
        inv_slot("Weapon1", text="bad interval", level_interval=[1, 2, 3]),
    ]
    warning = {
        "name": "Warning Build",
        "ascendancy": "FakeAsc",
        "passives": warn_passives,
        "skills": warn_skills,
        "inventory_slots": warn_inv,
        "description": "unbalanced { brace",
        "additional_text": "also { unbalanced",
    }
    write_json(d / "warning.build", warning)

    many_inv = [inv_slot("MysterySlot", text=f"item {i}") for i in range(25)]
    write_json(d / "many_warnings.build", make_build("Many Warnings", good_passives[:1], good_skills, many_inv, description="ok"))

    (d / "invalid.build").write_text("{not json", encoding="utf-8")
    for i in range(2):
        write_json(d / "folder" / f"folder_{i}.build", make_build(f"Folder Build {i}", good_passives[:2], good_skills, good_inv))
    write_json(d / "shape.build", {"name": "", "passives": "not-a-list", "skills": {}, "inventory_slots": "x",
                                   "description": 123})


def build_mobalytics_fixtures(root: Path, a: Assets) -> None:
    d = root / "moba"
    d.mkdir(parents=True, exist_ok=True)

    def variant_build(v_idx: int, title: str, *, asc_ids: list[str], inv: list[dict],
                      main_extra: list[str] | None = None, mismatch: bool = False) -> tuple[dict, dict]:
        main_ids = MAIN_IDS + ATTR_IDS + (main_extra or [])
        passives = [{"id": x} for x in main_ids] + [{"id": x} for x in asc_ids]
        # Duplicate attribute node like real Mobalytics exports; normaliser dedupes.
        passives.append({"id": ATTR_IDS[0]})
        passives.append({"id": "QuestFlagRewardPassive77"})
        main_info = [x for x in passives if isinstance(x, dict)]
        passives_clean = []
        seen = set()
        for p in main_info:
            nid = p["id"]
            if nid == "QuestFlagRewardPassive77" or nid in seen:
                continue
            seen.add(nid)
            passives_clean.append(p)
        skills = make_skills(prefix=f"v{v_idx} ")[: 2 + (v_idx % 3)]
        bd = make_build(title, passives_clean, skills, inv, author="M1PY",
                        link=URL_MOBA, description=f"Variant {title} description.")
        # State tree slugs
        def slugs(ids: list[str]) -> list[str]:
            return [f"node-{a.num(x)}" for x in ids]
        selected_main = slugs(main_ids + (main_extra or []))
        if mismatch and selected_main:
            selected_main = selected_main[1:]
        state_main = {
            "selectedSlugs": selected_main + slugs(ATTR_IDS[:1]),
            "priorityList": [
                {"slug": f"node-{a.num(MAIN_IDS[0])}", "name": "Old Fast Toxins" if v_idx == 1 else a.by_id[MAIN_IDS[0]]["name"], "type": "notable"},
                {"slug": f"node-{a.num(MAIN_IDS[1])}", "name": a.by_id[MAIN_IDS[1]]["name"], "type": "notable"},
                {"slug": "node-99999", "name": "Missing Node", "type": "notable"},
            ],
        }
        state_asc = {
            "selectedSlugs": slugs(asc_ids),
            "priorityList": [{"slug": f"node-{a.num(x)}", "name": a.by_id[x]["name"], "type": "notable"}
                             for x in asc_ids if a.by_id[x].get("isNotable")],
        }
        pt = {
            "mainTree": state_main,
            "set1Tree": {"selectedSlugs": []},
            "set2Tree": {"selectedSlugs": []},
            "set3Tree": {"selectedSlugs": []},
            "ascendancyTree": state_asc,
            "attributeNodes": [{"attribute": "strength", "nodeSlug": f"node-{a.num(ATTR_IDS[0])}"}],
            "jewels": [
                {
                    "jewelSlug": "jewel-unique-1",
                    "isUnique": True,
                    "nodeSlug": f"node-{a.num(MAIN_IDS[0])}",
                    "poe2TradeRequest": {"query": json.dumps({"query": {"name": "Against the Darkness"}})},
                },
                {"jewelSlug": "rare-jewel-two", "isUnique": False, "nodeSlug": f"node-{a.num(MAIN_IDS[1])}"},
            ],
            "coins": [{"id": "coin-a"}, {"id": "coin-b"}],
        }
        vstate = {
            "id": v_idx and str(v_idx),
            "passiveTree": pt,
            "equipment": {"priorityList": [{"type": "Weapon", "name": "Rare Dagger"}, {"name": "no type"}]},
            "skillGems": {"priorityGems": [{"name": "Shroud", "parentActiveSkillGemSlug": "shroud", "gemType": "Attack"}]},
        }
        return bd, vstate

    v1_bd, v1_state = variant_build(0, "[1.0] Level 1-15 Act 1", asc_ids=[], inv=make_standard_inventory(a)[:4])
    v2_bd, v2_state = variant_build(1, "[1.0] Level 16-51 Acts 2-4", asc_ids=DRUID1_IDS, inv=make_standard_inventory(a)[:5], mismatch=True)
    v4_bd, v4_state = variant_build(2, "[1.0] Level 52+ Act 5-6", asc_ids=[], inv=make_standard_inventory(a)[:6])
    v5_bd, v5_state = variant_build(3, "Early Maps", asc_ids=DRUID2_IDS, inv=make_standard_inventory(a)[:7])
    vu_bd, vu_state = variant_build(4, "Endgame Crit", asc_ids=DRUID2_IDS, inv=make_standard_inventory(a)[:3])
    v6_bd, v6_state = variant_build(5, "BiS", asc_ids=DRUID2_IDS, inv=make_standard_inventory(a)[:3],
                                    main_extra=OTHER_MAIN_IDS)
    vplaceholder_bd = {"name": "My Character", "passives": [], "skills": []}
    v1_state["id"], v2_state["id"], v4_state["id"] = "1", "2", "4"
    v5_state["id"], vu_state["id"], v6_state["id"] = "5", "uuid-crit", "6"
    v5_state["equipment"] = v5_state.get("equipment") or {}
    v6_state["skillGems"] = {}
    values = [v1_state, v2_state, v4_state, v5_state, vu_state, v6_state]

    build_files = {
        "v1 - Level 1-15 Act 1.build": v1_bd,
        "v2 - Level 16-51 Acts 2-4.build": v2_bd,
        "v4 - Level 52+ Act 5-6.build": v4_bd,
        "v5 - Early Maps.build": v5_bd,
        "vu - Endgame Crit.build": vu_bd,
        "v6 - BiS.build": v6_bd,
        "v7 - My Character.build": vplaceholder_bd,
        "zz - Extra Unmatched.build": make_build("Extra", [{"id": MAIN_IDS[0]}], [], []),
    }
    zip_path = d / "guide-builds.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as zf:
        for name in sorted(build_files):
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_STORED
            zf.writestr(zi, json.dumps(build_files[name], ensure_ascii=False, indent=2).encode("utf-8"))
    zip_dir = d / "zip-dir"
    zip_dir.mkdir(parents=True, exist_ok=True)
    for name, obj in build_files.items():
        write_json(zip_dir / name, obj)

    # Content widgets
    variant_children = ["sect-overview", "sect-how-plays", "sect-how-scales", "sect-faq", "sect-asc",
                        "widget-equip-1", "widget-skills-1", "widget-passive-1", "widget-atlas-1", "widget-squire-1",
                        "widget-equip-2", "widget-skills-2", "pob-widget"]
    content = [
        {
            "__typename": "NgfDocumentCmWidgetContentVariantsV1",
            "data": {
                "childrenVariants": [
                    {"id": "1", "title": "[1.0] Level 1-15 Act 1", "description": lex(["Act 1 leveling variant."]),
                     "childrenIds": ["widget-equip-1", "widget-skills-1", "widget-passive-1", "widget-atlas-1", "widget-squire-1"]},
                    {"id": "2", "title": "[1.0] Level 16-51 Acts 2-4", "description": lex(["Acts 2-4 leveling variant."]),
                     "childrenIds": ["widget-equip-2", "widget-skills-2"]},
                    {"id": "4", "title": "[1.0] Level 52+ Act 5-6", "description": "Act 5-6 plain description.",
                     "childrenIds": []},
                    {"id": "5", "title": "Early Maps", "description": lex(["Early Maps description."]), "childrenIds": []},
                    {"id": "uuid-crit", "title": "Endgame Crit", "description": lex(["Endgame Crit description."]), "childrenIds": []},
                    {"id": "6", "title": "BiS", "description": lex(["BiS description."]), "childrenIds": []},
                    {"id": "7", "title": "My Character", "description": "", "childrenIds": []},
                ]
            },
        },
        {"id": "sect-overview", "__typename": "NgfDocumentCmWidgetRichTextSimplifiedV2",
         "data": {"title": "Build Overview", "simplifiedContent": lex(["Overview paragraph one.", "Overview paragraph two."])}},
        {"id": "sect-how-plays", "__typename": "NgfDocumentCmWidgetRichTextSimplifiedV2",
         "data": {"title": "How it Plays", "simplifiedContent": lex(["Clear packs with Shroud then Sandblast."])}},
        {"id": "sect-how-scales", "__typename": "NgfDocumentCmWidgetRichTextSimplifiedV2",
         "data": {"title": "How it Scales", "simplifiedContent": lex(["Scales with critical damage and attack speed."])}},
        {"id": "sect-faq", "__typename": "NgfDocumentCmWidgetRichTextSimplifiedV2",
         "data": {"title": "FAQ", "simplifiedContent": lex_with_heading("Is it cheap?", ["Yes, start with rares."])}},
        {"id": "sect-asc", "__typename": "NgfDocumentCmWidgetRichTextSimplifiedV2",
         "data": {"title": "Ascendancy", "simplifiedContent": lex(["Take First Blood first, then Reaper's Touch."])}},
        {"id": "sect-strengths", "__typename": "NgfDocumentCmWidgetStrengthsAndWeaknessesV1",
         "data": {"strengths": lex(["- Fast mapping", "- Cheap to start"]), "weaknesses": lex(["- Squishy early"])}},
        {"id": "widget-equip-1", "data": {"descriptionPoeEquipment": "Equip resistance rares while leveling."}},
        {"id": "widget-skills-1", "data": {"descriptionPoeSkillGems": {"value": lex_with_heading(
            "Clear Rotation:", ["1. Shroud -> 2. Sandblast -> 3. Dagger Stab", "Use Shroud to enter stealth."])}}},
        {"id": "widget-passive-1", "data": {"descriptionPoe2PassiveTree": "Prioritise attack speed nodes."}},
        {"id": "widget-atlas-1", "data": {"descriptionPoe2AtlasTree": "Take farming atlas nodes."}},
        {"id": "widget-squire-1", "data": {"descriptionPoeSquire": "Squire note text."}},
        {"id": "widget-equip-2", "data": {"descriptionPoeEquipment": lex(["Cap resistances before maps."])}},
        {"id": "widget-skills-2", "data": {"descriptionPoeSkillGems": {
            "value": lex_with_heading("Single Target Priority:", ["Shroud > Sandblast", "Keep charges up."])}}},
        {"id": "pob-widget", "__typename": "Poe2DocumentUgWidgetPoBImportV1", "data": {"pobCode": ""}},
    ]
    doc = {
        "__typename": "Poe2Document",
        "slugifiedName": "m1py-shadow-daggers-levelling",
        "name": "M1PY Shadow Daggers Leveling Build",
        "author": {"name": "M1PY"},
        "updatedAt": "2026-12-17T10:00:00.000Z",
        "firstPublishedAt": "2026-12-10T09:00:00.000Z",
        "version": "1.0",
        "content": content,
        "data": {
            "name": "Shadow Daggers Leveling Build",
            "buildVariants": {"values": values},
            "pobCode": "   ",
            "previewVariantId": "uuid-crit",
            "questRewards": {
                "quests": [
                    {"quest": {"act": "Act 2", "area": "Vastiri Plains", "name": "Trail of Corruption"},
                     "reward": {"name": "Skill Point", "bakedDescription": "Passive Skill Point", "modifiers": ["Passive Skill Point"]}},
                    {"quest": {"act": "Act 1", "area": "Clearfell", "name": "The Wounded Beast"},
                     "reward": {"name": "Skill Point", "bakedDescription": "Passive Skill Point", "modifiers": ["Passive Skill Point"]}},
                    {"quest": {"act": "Act 4", "area": "King's March", "name": "Heart of the Tribe"},
                     "reward": {"name": "Captain Hartlin's Reward", "bakedDescription": "Two Weapon Set Passive Skill Points, Skill Gem(Lv 13), Delirium Drop", "modifiers": ["Two Weapon Set Passive Skill Points", "Skill Gem(Lv 13)", "Delirium Drop"]}},
                    {"quest": {"act": "Act 5", "area": "Jungle Ruins", "name": "The Old Ways"},
                     "reward": {"name": "Baked Reward", "bakedDescription": "Skill Gem(Lv 14), Rare Item", "modifiers": []}},
                    {"quest": {"act": "Act 6", "area": "Temple of Kopec", "name": "Final Trial"},
                     "reward": {"name": "Single Modifier", "bakedDescription": "raw", "modifiers": ["Two Weapon Set Passive Skill Points"]}},
                    {"quest": {"act": "Act 4", "area": "Ardura Caravan", "name": "Hidden Reward"},
                     "reward": {"name": "Empty", "bakedDescription": "", "modifiers": []}},
                ]
            },
        },
    }
    state = {"props": {"pageProps": {"dehydratedState": {"queries": [
        {"state": {"data": {"game": {"documents": {"userGeneratedDocumentBySlug": {"data": doc}}}}}}
    ]}}}}
    write_json(d / "state.json", state)
    state2 = json.loads(json.dumps(state))
    state2["props"]["pageProps"]["dehydratedState"]["queries"][0]["state"]["data"]["game"]["documents"]["userGeneratedDocumentBySlug"]["data"]["data"]["pobCode"] = "VALID_POB_CODE_PLACEHOLDER"
    write_json(d / "state_pob.json", state2)

    cfg = {
        "author": "Config Author",
        "name": "Configured Arctic Druid Build",
        "route_name": "Mobalytics cold-crit route",
        "route_role": "primary",
        "route_note": "Route note from config",
        "stages": [
            {"id": "5", "label": "Early Maps", "code": "M04", "level_range": "~65-78",
             "level_source": "derived", "level": 78, "level_note": "guide transitions to Endgame Crit at Lv 78+"},
            {"title": "Endgame Crit", "label": "Endgame Crit", "code": "M05", "level_range": "78-100",
             "level_source": "explicit", "variant_type": "endgame", "parallel_group": "endgame",
             "description": "Derived config description."},
            {"id": "6", "label": "BiS", "code": "M06", "level_range": "100", "level_source": "explicit",
             "variant_type": "endgame", "parallel_group": "endgame", "is_default": True},
            {"index": 0, "label": "Act 1 Start", "code": "M01", "level_range": "1-15", "level_source": "explicit"},
            {"match": "Acts 2-4", "code": "M02"},
        ],
    }
    write_json(d / "moba-config.json", cfg)
    cfg_dict = {
        "stages": {
            "Early Maps": {"label": "Maps", "code": "M04", "level_range": "65-78", "level_source": "derived", "level": 78},
            "BiS": {"label": "Best", "code": "M06", "level_range": "100", "level_source": "explicit", "is_default": True},
            "Level 1-15 Act 1": {"label": "Start", "code": "M01", "level_range": "1-15", "level_source": "explicit"},
            "Level 16-51 Acts 2-4": {"label": "Acts", "code": "M02"},
            "Level 52+ Act 5-6": {"label": "Acts Late", "code": "M03", "level_range": "52+", "level_source": "derived"},
            "Endgame Crit": {"label": "Crit", "code": "M05", "level_range": "78-100", "level_source": "explicit",
                             "variant_type": "endgame", "parallel_group": "endgame"},
            "Unused Config Stage": "Unused label",
        },
        "order": ["Best", "Start", "Level 16-51 Acts 2-4", "Level 52+ Act 5-6", "Maps", "Crit"],
    }
    write_json(d / "moba-config-dict.json", cfg_dict)


def build_pob_fixtures(root: Path, a: Assets) -> None:
    d = root / "pob"
    d.mkdir(parents=True, exist_ok=True)
    main_nodes = [a.num(x) for x in MAIN_IDS + KEYSTONE_IDS + ATTR_IDS + a.smalls[:3]]
    asc_nodes = [a.num(x) for x in DRUID2_IDS]
    ws1_nodes = [a.num(a.smalls[3]), a.num(a.smalls[4])]
    ws2_nodes = [a.num(a.smalls[5]), a.num(a.smalls[6])]
    ws3_nodes = [a.num(a.smalls[7])]
    spec_nodes = main_nodes + asc_nodes + ws1_nodes + ws2_nodes + ws3_nodes
    nodes_csv = ",".join(spec_nodes)
    stats = [
        ("Life", "2135"), ("EnergyShield", "3681"), ("Mana", "831"), ("Spirit", "163"),
        ("SpiritUnreserved", "63"), ("Armour", "12000"), ("Evasion", "500"), ("Str", "120"),
        ("Dex", "80"), ("Int", "250"), ("FireResist", "75"), ("ColdResist", "75"),
        ("LightningResist", "75"), ("ChaosResist", "10"), ("TotalDPS", "762000"),
        ("CombinedDPS", "800000"), ("TotalEHP", "30390"), ("EffectiveMovementSpeedMod", "1.15"),
        ("UnknownStat", "ignored"),
    ]
    stat_xml = "\n    ".join(f'<PlayerStat stat="{k}" value="{v}"/>' for k, v in stats)
    item1 = (
        "Rarity: UNIQUE\\nWinter's Bite\\nGlass Shank\\n"
        "Quality: +20%\\nPhysical Damage: 10-20\\nLevelReq: 65\\n"
        "Adds 10 to 20 Physical Damage\\n{crafted}+20% Critical Damage Bonus\\n"
        "Notable Note: ignored? no\\nGrants Skill: Level 10 Some Skill\\n"
        "Rune: Rune of Testing\\n{fractured}+5 to Strength\\nUnidentified"
    )
    item1 = item1.replace("\\n", "&#10;")
    item2 = (
        "Rarity: RARE&#10;Bastion Guard&#10;Shield Base&#10;"
        "Armour: 100&#10;LevelReq: 40&#10;+20 to maximum Life&#10;{crafted}+10% to all Resistances"
    )
    item3 = "Rarity: NORMAL&#10;Life Flask&#10;Recovers 100 Life&#10;LevelReq: 1"
    item4 = "Rarity: MAGIC&#10;Quicksilver Flask&#10;+20% Movement Speed&#10;LevelReq: 5"
    xml = f"""<PathOfBuilding2>
  <Build level="95" className="Druid" ascendClassName="Shaman" mainSocketGroup="1" targetVersion="1.0">
    {stat_xml}
  </Build>
  <Tree activeSpec="1">
    <Spec nodes="{nodes_csv}" ascendancyInternalId="Druid2" ascendClassId="2" classId="11" treeVersion="1_0">
      <WeaponSet1 nodes="{','.join(ws1_nodes)}"/>
      <WeaponSet2 nodes="{','.join(ws2_nodes)}"/>
      <WeaponSet3 nodes="{','.join(ws3_nodes)}"/>
      <Sockets><Socket nodeId="{a.num(MAIN_IDS[0])}" itemId="1"/></Sockets>
      <Overrides><AttributeOverride strNodes="{a.num(ATTR_IDS[0])}" dexNodes="{a.num(ATTR_IDS[1])}" intNodes="{a.num(ATTR_IDS[2])}"/></Overrides>
    </Spec>
    <Spec nodes="{a.num(MAIN_IDS[0])}" ascendancyInternalId="Druid1" treeVersion="1_0"/>
  </Tree>
  <Skills activeSkillSet="1">
    <SkillSet id="1">
      <Skill label="Main" mainActiveSkill="1" enabled="true">
        <Gem gemId="Metadata/Items/Gems/SkillGemSandblast" nameSpec="Sandblast" level="20" quality="20" enabled="true"/>
        <Gem gemId="{SUP_ABIDING}" nameSpec="Abiding Hex" level="20" quality="20" enabled="true"/>
        <Gem gemId="{SUP_BREAK_POSTURE}" nameSpec="Break Posture" level="20" quality="20" enabled="true"/>
      </Skill>
      <Skill label="Disabled group" mainActiveSkill="1" enabled="false">
        <Gem gemId="{GEM_ICE_NOVA}" nameSpec="Ice Nova" level="1" enabled="true"/>
      </Skill>
      <Skill label="Support only" enabled="true">
        <Gem gemId="{SUP_FIRE}" nameSpec="Fire Attunement" level="1" enabled="true"/>
      </Skill>
      <Skill label="Duplicate Active" enabled="true">
        <Gem gemId="{GEM_SANDBLAST}" nameSpec="Sandblast" level="20" enabled="true"/>
      </Skill>
      <Skill label="Second" mainActiveSkill="2" enabled="true">
        <Gem gemId="{GEM_SHROUD}" nameSpec="Shroud" level="20" quality="10" enabled="true"/>
        <Gem gemId="{SUP_RAPID}" nameSpec="Rapid Attacks" level="20" quality="20" enabled="true"/>
      </Skill>
    </SkillSet>
    <SkillSet id="2">
      <Skill mainActiveSkill="1"><Gem gemId="{GEM_ICE_NOVA}" nameSpec="Ice Nova" level="1"/></Skill>
    </SkillSet>
  </Skills>
  <Items activeItemSet="1">
    <Item id="1">{item1}</Item>
    <Item id="2">{item2}</Item>
    <Item id="3">{item3}</Item>
    <Item id="4">{item4}</Item>
    <ItemSet id="1">
      <Slot name="Weapon 1" itemId="1"/>
      <Slot name="Weapon 2" itemId="2"/>
      <Slot name="Weapon 1 Swap" itemId="1"/>
      <Slot name="Helmet" itemId="2"/>
      <Slot name="Body Armour" itemId="2"/>
      <Slot name="Gloves" itemId="2"/>
      <Slot name="Boots" itemId="2"/>
      <Slot name="Amulet" itemId="1"/>
      <Slot name="Ring 1" itemId="1"/>
      <Slot name="Ring 2" itemId="2"/>
      <Slot name="Belt" itemId="2"/>
      <Slot name="Flask 1" itemId="3"/>
      <Slot name="Flask 2" itemId="4"/>
      <Slot name="Charm 1" itemId="1"/>
      <Slot name="Charm 2" itemId="2"/>
      <Slot name="Charm 3" itemId="1"/>
      <Slot name="Unknown Slot" itemId="1"/>
      <Slot name="Ring 3" itemId="0"/>
    </ItemSet>
  </Items>
  <Config activeConfigSet="1"><ConfigSet id="1"><Input name="someSetting" value="1"/></ConfigSet></Config>
  <Notes>Fixture PoB2 notes</Notes>
</PathOfBuilding2>
"""
    xml = xml.replace("&amp;#10;", "&#10;")
    (d / "build.xml").write_text(xml, encoding="utf-8")
    encoded = base64.urlsafe_b64encode(zlib.compress(xml.encode("utf-8"), 9)).decode("ascii").rstrip("=")
    (d / "code.txt").write_text(encoded + "\n", encoding="utf-8")
    prefixed_raw = b"XXXX" + zlib.compress(xml.encode("utf-8"), 6)
    prefixed = base64.urlsafe_b64encode(prefixed_raw).decode("ascii").rstrip("=")
    (d / "prefixed.txt").write_text(prefixed, encoding="utf-8")

    passives = [
        {"id": MAIN_IDS[0]}, "ailments38", {"id": MAIN_IDS[1]},
        {"id": ATTR_IDS[0]}, {"id": "QuestFlagRewardPassive1"},
        {"id": "QuestFlagRewardPassive2"}, {"id": "QuestFlagRewardPassive3"},
        {"id": "not_in_tree"},
        {"id": a.smalls[3], "weapon_set": 1}, {"id": a.smalls[4], "weapon_set": 1},
        {"id": a.smalls[5], "weapon_set": 2},
        "str:%s" % ATTR_IDS[0],
    ]
    skills = [
        {
            "id": GEM_SANDBLAST,
            "level_interval": [1, 100],
            "support_skills": [{"id": SUP_ABIDING}, "Metadata/Items/Gems/SupportGemBreakPosture"],
            "additional_text": "Keep this note.",
        },
        {"id": GEM_SHROUD, "level_interval": [16, 100], "support_skills": [SUP_RAPID]},
        "Metadata/Items/Gems/SkillGemSpark",
    ]
    ninja = {"name": "PoE Ninja Export", "passives": passives, "skills": skills}
    write_json(d / "poeninja.build", ninja)


def build_maxroll_fixtures(root: Path, a: Assets) -> None:
    d = root / "maxroll"
    d.mkdir(parents=True, exist_ok=True)

    items_map = {
        "1": {
            "rarity": "Unique", "name": "Winter's Bite", "base": "Metadata/Items/Weapons/Daggers/DaggerUniqueWinter",
            "ilvl": 80, "quality": 20, "unique": "Winter's Bite",
            "sockets": ["Metadata/Items/Runes/RuneOne"],
            "stats": {"implicit": {"implicit_stat": 10}, "explicit": {"stat_a": 25, "stat_b": 5}},
            "mods": ["mod_a", "mod_b"],
        },
        "2": {
            "rarity": "Rare", "name": "Bastion Guard", "base": "Metadata/Items/Shields/ShieldStrDex1",
            "ilvl": 72, "quality": 10, "unique": None,
            "sockets": [], "stats": {"explicit": {"stat_c": 42}}, "mods": ["mod_c"],
        },
        "3": {"rarity": "Normal", "name": "Life Flask", "base": "Metadata/Items/Flasks/FlaskLife1", "ilvl": 60, "quality": 0, "unique": None, "stats": {}, "sockets": [], "mods": []},
        "4": {"rarity": "Magic", "name": "Mana Flask", "base": "Metadata/Items/Flasks/FlaskMana1", "ilvl": 60, "quality": 5, "unique": None, "stats": {}, "sockets": [], "mods": []},
        "5": {"rarity": "Unique", "name": "Charm of Fire", "base": "Metadata/Items/Charms/CharmUniqueFire", "ilvl": 70, "quality": 0, "unique": "Charm of Fire", "stats": {"explicit": {"stat_d": 10}}, "sockets": [], "mods": []},
        "6": {"rarity": "Rare", "name": "Rare Charm", "base": "Metadata/Items/Charms/CharmBase1", "ilvl": 70, "quality": 0, "unique": None, "stats": {"explicit": {"stat_e": 5}}, "sockets": [], "mods": []},
        "7": {"rarity": "Normal", "name": "Stone Charm", "base": "Metadata/Items/Charms/CharmBase2", "ilvl": 70, "quality": 0, "unique": None, "stats": {}, "sockets": [], "mods": []},
        "8": {"rarity": "Unique", "name": "Gothic Sword", "base": "Metadata/Items/Weapons/OneHandSwords/SwordUniqueGothic", "ilvl": 80, "quality": 20, "unique": "Gothic Sword", "stats": {"explicit": {"stat_f": 100}}, "sockets": [], "mods": []},
        "9": {"rarity": "Rare", "name": "Brigand Mask", "base": "Metadata/Items/Armours/Helmets/HelmStrDex1", "ilvl": 70, "quality": 0, "unique": None, "stats": {"explicit": {"stat_g": 30}}, "sockets": [], "mods": []},
        "10": {"rarity": "Rare", "name": "Sleek Jacket", "base": "Metadata/Items/Armours/BodyArmours/BodyDex1", "ilvl": 70, "quality": 0, "unique": None, "stats": {"explicit": {"stat_h": 400}}, "sockets": [], "mods": []},
        "11": {"rarity": "Rare", "name": "Goldcast Cuffs", "base": "Metadata/Items/Armours/Gloves/GlovesInt1", "ilvl": 70, "quality": 0, "unique": None, "stats": {"explicit": {"stat_i": 20}}, "sockets": [], "mods": []},
        "12": {"rarity": "Rare", "name": "Slink Boots", "base": "Metadata/Items/Armours/Boots/BootsDex1", "ilvl": 70, "quality": 0, "unique": None, "stats": {"explicit": {"stat_j": 25}}, "sockets": [], "mods": []},
        "13": {"rarity": "Rare", "name": "Heavy Belt", "base": "Metadata/Items/Belts/BeltStr1", "ilvl": 70, "quality": 0, "unique": None, "stats": {"explicit": {"stat_k": 30}}, "sockets": [], "mods": []},
        "14": {"rarity": "Rare", "name": "Rare Amulet", "base": "Metadata/Items/Amulets/Amulet1", "ilvl": 70, "quality": 0, "unique": None, "stats": {"explicit": {"stat_l": 15}}, "sockets": [], "mods": []},
        "15": {"rarity": "Rare", "name": "Rare Ring", "base": "Metadata/Items/Rings/Ring1", "ilvl": 70, "quality": 0, "unique": None, "stats": {"explicit": {"stat_m": 20}}, "sockets": [], "mods": []},
        "16": {"rarity": "Magic", "name": "Iron Ring", "base": "Metadata/Items/Rings/Ring2", "ilvl": 70, "quality": 0, "unique": None, "stats": {"explicit": {"stat_n": 5}}, "sockets": [], "mods": []},
    }

    def rotation_container(title: str, opener: list[str], loop: list[str]) -> dict:
        return {
            "type": "root",
            "children": [{
                "type": "rotation-container",
                "children": [
                    {"type": "rotation-title", "children": [{"type": "text", "text": title}]},
                    {"type": "rotation", "data": {
                        "opener": [{"entity": {"name": n, "id": f"o{i}"}, "hint": "Opener hint"} for i, n in enumerate(opener)],
                        "loop": [{"entity": {"name": n, "id": f"l{i}"}, "hint": "Clear rotation" if i == 0 else "Boss"} for i, n in enumerate(loop)],
                    }},
                    {"type": "rotation-description", "children": [{"type": "text", "text": "Rotation description text."}]},
                ],
            }],
        }

    leveling_profile = {
        "id": "p1", "name": "Leveling", "class": "Shadow", "ascendancy": "Assassin", "level": 100,
        "date": "2026-12-17 14:47:28", "buildMetadata": {}, "user": {"username": "ZIGGYD"},
        "passives": {"variants": [{"name": "Simple Leveling Tree"}]},
        "skills": {"steps": [{"name": "ACT 1"}, {"name": "ACT 2"}]},
        "equipment": {"active": 0, "variants": [
            {"id": "ev1", "name": "Level 5+", "items": {"Weapon": 1, "Offhand": 2, "Weapon2": 8, "Flask1": 3, "Flask2": 4, "Charm1": 5}},
        ]},
        "widgetNotes": {
            "skills": rotation_container("Clear Rotation", ["Shroud"], ["Shrapnel Trap", "Sandblast"]),
            "ascendancy": {"root": {"type": "root", "children": [{"type": "paragraph", "children": [{"type": "text", "text": "Take Veil of Night and Elusive Shade first. Allocate Prospero's Coins."}]}]}},
            "equipment": {"root": {"type": "root", "children": [{"type": "paragraph", "children": [{"type": "text", "text": "Damage Solves Everything. Cap resistances while leveling."}]}]}},
            "passives": {"root": {"type": "root", "children": [{"type": "paragraph", "children": [{"type": "text", "text": "Passive Skill Tree: path to Fast Acting Toxins then Efficient Killing."}]}]}},
        },
    }
    maps_profile = {
        "id": "p2", "name": "Maps Lv 20-40", "class": "Shadow", "ascendancy": "Assassin", "level": 100,
        "date": "2026-12-16 12:00:00", "buildMetadata": {}, "user": {"username": "other-user"},
        "passives": {"variants": [{"name": "Maps Tree"}]},
        "skills": {"steps": [{"name": "Maps"}]},
        "equipment": {"active": 0, "variants": [{"id": "ev2", "name": "Maps", "items": {"Weapon": 2, "Flask1": 3}}]},
        "widgetNotes": {},
    }
    endgame_profile = {
        "id": "p3", "name": "Endgame", "class": "Shadow", "ascendancy": "Assassin", "level": 100,
        "date": "2026-12-16 00:30:53", "buildMetadata": {"minLevel": 65}, "user": {"username": "skryah"},
        "passives": {"variants": [{"name": "Endgame Tree"}]},
        "skills": {"steps": [{"name": "Endgame"}]},
        "equipment": {"active": 0, "variants": [{"id": "ev3", "name": "Endgame", "items": {
            "Weapon": 1, "Offhand": 2, "Weapon2": 8, "Helm": 9, "BodyArmour": 10, "Gloves": 11,
            "Boots": 12, "Belt": 13, "Amulet": 14, "Ring": 15, "Ring2": 16,
            "Flask1": 3, "Flask2": 4, "Charm1": 5, "Charm2": 6, "Charm3": 7,
        }}]},
        "widgetNotes": {
            "skills": rotation_container("Single Target", ["Shroud", "Sandblast"], ["Shrapnel Trap", "Dagger Stab"]),
            "ascendancy": {"root": {"type": "root", "children": [{"type": "paragraph", "children": [{"type": "text", "text": "Reaper's Contract leads to Elusive Shade and Dark Fortune; allocated Prospero's Blade and Reaper's Touch."}]}]}},
            "equipment": {"root": {"type": "root", "children": [{"type": "paragraph", "children": [{"type": "text", "text": "Prospero's Coins fund the build; Swords for Sandblast tech; Mana Sustain."}]}]}},
            "passives": {"root": {"type": "root", "children": [{"type": "paragraph", "children": [{"type": "text", "text": "Passive Skill Tree: red daggers and green swords note."}]}]}},
        },
    }
    profiles = [leveling_profile, maps_profile, endgame_profile]
    outer = {
        "profiles": profiles,
        "items": items_map,
        "globalNotes": {"intro": lex(["Global guide intro from planner notes."])},
        "noteLists": {
            "faqs": [
                {"title": "Is this league starter viable?", "text": lex(["Yes, it starts cheap."])},
                {"title": "How do I gear?", "text": lex(["Cap resistances first."])},
            ],
            "changelog": [
                {"title": "2026-12-18", "text": lex(["Added Break Posture support."])},
                {"title": "2026-12-17", "text": lex(["Updated endgame gear."])},
                {"title": "2026-12-16", "text": lex(["Added leveling notes."])},
                {"title": "2026-12-15", "text": lex(["Initial guide."])},
                {"title": "2026-12-14", "text": lex(["Older entry skipped."])},
            ],
        },
        "author": {"user": {"nickname": "outer-nick"}, "contentCreator": "outer-creator"},
        "description": "Outer planning description.",
    }
    remix = {
        "state": {
            "loaderData": {
                "poe2-planner-by-id": {
                    "profile": {"name": "Planner Page Profile", "data": json.dumps(outer, ensure_ascii=False)},
                },
            },
        },
    }
    planner_html = (
        "<!doctype html><html><head><title>Shadow Planner Page for Path of Exile 2 | Maxroll</title></head>"
        "<body><main><div id=\"main-article\"><h2>Introduction</h2><p>Planner article intro.</p></div></main>"
        "<script>window.__remixContext = " + json.dumps(remix, ensure_ascii=False) + ";</script>"
        "</body></html>"
    )
    (d / "planner.html").write_text(planner_html, encoding="utf-8")

    guide_html = """<!doctype html>
<html><head>
<title>The Dagger Shadow Leveling Guide for Path of Exile 2 | Maxroll</title>
<meta name="description" content="Author: ZIGGYD">
<script>{"dateModified":"2026-12-17T14:47:29+00:00","author":"ZIGGYD"}</script>
</head><body><main>
<div id="main-article">
<h2>Introduction</h2><p>Welcome to the dagger shadow guide. <strong>Bold</strong> intro text.</p>
<h2>Act 1 and 2 Skill Rotations</h2>
<div class="_Rotation_abc"><div class="_Segments_x"><span>1Shroud Use to Enter Stealth</span><span>2Shrapnel Trap</span></div></div>
<p>Use Shroud before bosses. Then drop traps.</p>
<h3><button><span>Dagger Shadow basics</span><svg viewBox="0 0 1 1"></svg></button></h3>
<ul><li>Step one</li><li>Step two</li></ul>
<h2>Assassin Ascendancy Points Overview</h2><p>Take Reaper's Touch first, then Dark Fortune.</p>
<h2>End of Act 4: Dropping Traps and Getting Eclipse</h2><p>Drop traps and get Eclipse at level 52.</p>
<h2>Experiment and Use Skills Situationally</h2><p>Try skills when gear allows.</p>
<h2>If Things Go Wrong</h2><p>Adapt your setup.</p>
<h2>What to Cut if you Want to Simplify</h2><p>Cut extra buttons for simpler play.</p>
<h2>Notes on Gem Changes for 1.0</h2><p>Gem changes here. The Dagger Shadow Leveling Guide Skill Progression starts later.</p>
<h2>IMPALE and DPS with SHADOW ASSAULT, Extract Impales with SANDBLAST (Swords)</h2><p>Endgame rotation notes.</p>
<h2>Passive Skill Tree</h2><p>Tree path notes. Build Variants details removed.</p>
<h2>FAQ</h2><h3>What is this?</h3><p>Article FAQ answer.</p>
<h2>Video Showcase</h2><p>Video names.</p>
</div>
<div id="video-header">Video header</div>
<div id="changelog-header">Changelog header</div>
</main>
<a href="https://maxroll.gg/poe2/planner/5b9x6007">Planner link</a>
</body></html>
"""
    (d / "guide.html").write_text(guide_html, encoding="utf-8")

    # Build exports
    builds_dir = d / "builds"
    builds_dir.mkdir(parents=True, exist_ok=True)
    leveling_passives = []
    regular_nodes = MAIN_IDS + KEYSTONE_IDS + ATTR_IDS + a.smalls[:4]
    for i, nid in enumerate(regular_nodes):
        e = {"id": nid, "additional_text": f"Allocation Step #{i + 1}\nNext node: {a.by_id[nid].get('name', nid)}"}
        if i % 3 == 0:
            e["additional_text"] = f"Allocation Step #{i + 1} (Weapon Set 1)\nNext node: next"
        leveling_passives.append(e)
    for i, nid in enumerate(SHADOW1_IDS[:6]):
        leveling_passives.append({"id": nid, "additional_text": f"Allocation Step #{i + 5}\nNext node: ascendancy"})
    leveling_passives += [
        {"id": a.smalls[4], "weapon_set": 1, "additional_text": "Allocation Step #20 (Weapon Set 1)\nNext node: ws"},
        {"id": a.smalls[5], "weapon_set": 1},
        {"id": a.smalls[6], "weapon_set": 2, "additional_text": "Allocation Step #21 (Weapon Set 2)"},
        {"id": a.smalls[7], "weapon_set": 2},
    ]
    lvl_inv = []
    for band in ([0, 9], [10, 49], [50, 64], [65, 100]):
        for slot in (inv_slot("Weapon1", text=inv_slot_text("RARE", "Simple Dagger", ["+10 to Strength"]), level_interval=band),
                     inv_slot("Offhand1", text=inv_slot_text("RARE", "Buckler", ["+10% Block Chance"]), level_interval=band),
                     inv_slot("Helm1", text=inv_slot_text("MAGIC", "Face Mask", ["+5 to Dexterity"]), level_interval=band),
                     inv_slot("Flask1", x=0, text=inv_slot_text("NORMAL", "Life Flask", ["Recovers 100 Life"]), level_interval=band),
                     inv_slot("Trinket1", x=2, text=inv_slot_text("NORMAL", "Charm", ["+2% Fire Resistance"]), level_interval=band)):
            lvl_inv.append(slot)
    write_json(builds_dir / "ZIGGYD - Leveling.build", make_build(
        "Shroud Assassin - Leveling",
        leveling_passives,
        make_skills(),
        lvl_inv,
        author="ZIGGYD",
        link=URL_MAXROLL_GUIDE,
        description="Original leveling export description.",
        ascendancy="Shadow1",
    ))

    maps_inv = [
        inv_slot("Weapon1", text=inv_slot_text("RARE", "Maps Dagger", ["+15 to Strength"]), level_interval=[20, 40]),
        inv_slot("Flask1", x=0, text=inv_slot_text("NORMAL", "Life Flask", ["Recovers 120 Life"]), level_interval=[20, 40]),
        inv_slot("Trinket1", x=2, text=inv_slot_text("NORMAL", "Stone Charm", ["+5% Stun Threshold"]), level_interval=[20, 40]),
    ]
    maps_passives = [{"id": nid} for nid in MAIN_IDS + ATTR_IDS[:2] + a.smalls[:3]]
    write_json(builds_dir / "ZIGGYD - Maps Lv 20-40.build", make_build(
        "Shroud Assassin - Maps Lv 20-40",
        maps_passives,
        [
            {"id": GEM_SANDBLAST, "level_interval": [20, 40],
             "support_skills": [{"id": SUP_ABIDING}, {"id": SUP_FIRE}],
             "additional_text": "Maps main skill."},
            {"id": GEM_SHROUD, "level_interval": [20, 40], "support_skills": [{"id": SUP_RAPID}]},
        ],
        maps_inv,
        author="ZIGGYD",
        link=URL_MAXROLL_GUIDE,
        description="Original maps export description.",
        ascendancy="Shadow1",
    ))

    end_passives = []
    for i, nid in enumerate(MAIN_IDS + OTHER_MAIN_IDS + KEYSTONE_IDS + ATTR_IDS):
        e = {"id": nid, "additional_text": f"Allocation Step #{i + 1}\nNext node: {a.by_id[nid].get('name', nid)}"}
        end_passives.append(e)
    for i, nid in enumerate(SHADOW1_IDS):
        end_passives.append({"id": nid, "additional_text": f"Allocation Step #{i + 12}\nNext node: ascendancy"})
    for i, nid in enumerate(a.smalls[:3]):
        end_passives.append({"id": nid, "weapon_set": 1, "additional_text": f"Allocation Step #{i + 30} (Weapon Set 1)\nNext node: ws1"})
    for i, nid in enumerate(a.smalls[3:6]):
        end_passives.append({"id": nid, "weapon_set": 2, "additional_text": f"Allocation Step #{i + 40} (Weapon Set 2)\nNext node: ws2"})
    end_passives.append({"id": a.smalls[6], "weapon_set": 3, "additional_text": "Allocation Step #50 (Weapon Set 3)\nNext node: ws3"})
    write_json(builds_dir / "ZIGGYD - Endgame.build", make_build(
        "Shroud Assassin - Endgame",
        end_passives,
        [
            {"id": GEM_SANDBLAST, "level_interval": [65, 100],
             "support_skills": [{"id": SUP_ABIDING}, {"id": SUP_FIRE}, {"id": SUP_RAPID}],
             "additional_text": "Endgame main skill."},
            {"id": GEM_SHROUD, "level_interval": [65, 100],
             "support_skills": [{"id": SUP_RAPID}], "additional_text": "Endgame utility."},
            {"id": GEM_SPARK, "level_interval": [65, 100],
             "support_skills": [{"id": SUP_FIRE}], "additional_text": "Optional spell."},
        ],
        [],
        author="ZIGGYD",
        link=URL_MAXROLL_GUIDE,
        description="Original endgame export description.",
        ascendancy="Shadow1",
    ))
    write_json(builds_dir / "Unused.build", make_build(
        "Unused Export", [{"id": MAIN_IDS[0]}], [{"id": GEM_ICE_NOVA}], [], author="Nobody",
    ))

    def tooltip(name: str, base: str, ilvl: int, quality: int, req_level: int,
                mods: list[str], prio: list[str]) -> str:
        lines = [
            name, base, f"Dagger: Item Level {ilvl}", f"Quality: +{quality}%",
            "Physical Damage: 10-20", f"Requires Level {req_level}, 100 Dex",
            *mods, "[Press Alt to inspect]", "Stat Priority",
            *[f"{i + 1}. {p}" for i, p in enumerate(prio)],
        ]
        return "\n".join(lines)

    tips = [
        ("Weapon", "Winter's Bite", "Glass Shank", 80, 20, 70, ["+20% Critical Damage Bonus"], ["Critical Damage Bonus", "Added Chaos Damage"]),
        ("Offhand", "Bastion Guard", "Shield Base", 72, 10, 40, ["+20 to maximum Life"], ["Life", "Resistances"]),
        ("Helmet", "Brigand Mask", "Helmet Base", 70, 0, 60, ["+30 to Dexterity"], ["Dexterity"]),
        ("Body", "Sleek Jacket", "Body Armour Base", 70, 0, 60, ["+400 Evasion Rating"], ["Evasion"]),
        ("Gloves", "Goldcast Cuffs", "Gloves Base", 70, 0, 60, ["+20 to Intelligence"], ["Intelligence"]),
        ("Boots", "Slink Boots", "Boots Base", 70, 0, 60, ["+25% Movement Speed"], ["Movement Speed"]),
        ("Belt", "Heavy Belt", "Belt Base", 70, 0, 60, ["+30 to Strength"], ["Strength"]),
        ("Amulet", "Rare Amulet", "Amulet Base", 70, 0, 60, ["+1 to Level of all Skills"], ["Skill Levels"]),
        ("Ring", "Rare Ring", "Ring Base", 70, 0, 60, ["+20% Fire Resistance"], ["Resistances"]),
        ("Flask1", "Life Flask", "Flask Base", 60, 0, 1, ["Recovers 100 Life"], ["Life"]),
        ("Flask2", "Mana Flask", "Flask Base", 60, 5, 1, ["Recovers 80 Mana"], ["Mana"]),
        ("Charm1", "Charm of Fire", "Charm Base", 70, 0, 1, ["+10% Fire Resistance"], ["Resistances"]),
        ("Charm2", "Rare Charm", "Charm Base", 70, 0, 1, ["+5% Movement Speed"], ["Movement Speed"]),
        ("Charm3", "Stone Charm", "Charm Base", 70, 0, 1, ["Stun threshold +20"], ["Stun Threshold"]),
    ]
    gear_list = [{
        "profile": "Endgame", "url": URL_MAXROLL_PLANNER, "date": "2026-12-17T13:11:51.842Z",
        "items": [
            {"slot": slot, "tip": tooltip(name, base, ilvl, quality, req, mods, prio)}
            for slot, name, base, ilvl, quality, req, mods, prio in tips
        ],
    }]
    write_json(d / "gear-list.json", gear_list)
    write_json(d / "gear-map.json", {
        "Endgame": {"items": [{"slot": "Ring2", "tip": tooltip("Iron Ring", "Ring Base", 70, 0, 60,
                                                                  ["Adds 1 to 3 Physical Damage"], ["Physical Damage"])}]},
    })

    maxroll_cfg = {
        "author": "Config Author",
        "name": "Config Build Name",
        "route_name": "Maxroll Shadow route",
        "route_role": "primary",
        "route_note": "Maxroll route note",
        "stages": [
            {"profile": "Leveling", "label": "Leveling", "code": "01", "order": 1,
             "variant_type": "leveling", "is_default": True},
            {"profile": "Maps Lv 20-40", "label": "Early Maps", "code": "02", "order": 2,
             "level_range": "20-40", "level_source": "derived", "level_note": "Derived maps band."},
            {"profile": "Endgame", "label": "Endgame", "code": "03a", "order": 3,
             "variant_type": "endgame", "parallel_group": "endgame"},
        ],
    }
    write_json(d / "maxroll-config.json", maxroll_cfg)
    maxroll_cfg_dict = {
        "author": "Dict Author",
        "name": "Dict Build Name",
        "route_name": "Dict Route",
        "route_role": "alternative",
        "route_note": "Dict route note",
        "stages": {
            "Leveling": {"label": "Leveling Start", "code": "01", "order": 1, "variant_type": "leveling"},
            "Maps Lv 20-40": {"label": "Early Maps", "code": "02", "order": 2, "level_range": "20-40",
                              "level_source": "derived"},
            "Endgame": {"label": "Endgame", "code": "03", "order": 3, "variant_type": "endgame",
                        "parallel_group": "endgame"},
        },
    }
    write_json(d / "maxroll-config-dict.json", maxroll_cfg_dict)


def build_notes_fixtures(root: Path, a: Assets) -> None:
    d = root / "notes"
    d.mkdir(parents=True, exist_ok=True)
    notes_cfg = {
        "guide_url": "https://example.test/guide-link",
        "snapshot": "2026-12-17",
        "stages": [
            {"code": "M02", "brief": "Curated brief for M02.", "scales": "CURATED SCALES",
             "rotation": "CURATED ROTATION", "faq": "CURATED FAQ", "ascendancy": "CURATED ASC",
             "extra": "CURATED EXTRA", "quest_block": "- Custom quest line",
             "source": "Source: Custom M02.", "skill_notes": {"Shroud": "Stage Shroud note"}},
            {"match": "Early Maps|M04", "brief": "Matched brief by regex.",
             "skill_notes": {"Sandblast": ["First Sandblast", "Second Sandblast"]}},
        ],
        "descriptions": {
            "01-level-1-15-act-1.build": "Full description override for Act 1.",
            "m-02-level-16-51-acts-2-4": "Full description override for Acts 2-4.",
        },
        "skill_notes": {
            "03": {"Metadata/Items/Gems/SkillGemSpark": "Spark occurrence note"},
            "act-5-6": {"Shroud": "Top-level Shroud note"},
        },
    }
    write_json(d / "notes-config.json", notes_cfg)

    full_notes_cfg = {
        "guide_url": "https://maxroll.gg/poe2/build-guides/curated-override",
        "snapshot": "2026-12-16",
        "stages": {
            "01": {"brief": "Curated full-notes brief 01.", "rotation": "Curated rotation 01.",
                   "skill_notes": {"Shroud": "Curated Shroud note."}},
            "02": {"faq": "Curated FAQ 02.", "extra": "Curated extra 02.", "source": "Source: Curated 02."},
            "03a": {"ascendancy": "Curated ascendancy 03a.", "scales": "Curated scales 03a."},
        },
        "descriptions": {"01-leveling.build": "Curated full description override."},
        "skill_notes": {"03a": {"Sandblast": "Curated Sandblast note."}},
    }
    write_json(d / "full-notes-curated.json", full_notes_cfg)


def _stage_base(a: Assets, num: int, code: str, title: str, *, source: str = "maxroll",
                level=None, rng=None, source_kind="unknown", origin=None, level_note=None,
                template: str = "leveling") -> dict:
    if template == "leveling":
        main_ids = MAIN_IDS[:2] + [ATTR_IDS[0], ATTR_IDS[1], ATTR_IDS[2], ATTR_IDS[3]] + [KEYSTONE_IDS[0]] + a.smalls[:3]
        asc_ids = DRUID1_IDS[:4]
        ws1 = a.smalls[4:6]
        ws2 = [a.smalls[7]]
        ws3: list[str] = []
    else:
        main_ids = MAIN_IDS + KEYSTONE_IDS + ATTR_IDS[:2] + a.smalls[:2]
        asc_ids = DRUID2_IDS[:5]
        ws1 = a.smalls[2:5]
        ws2 = a.smalls[5:7]
        ws3 = [a.smalls[8]] if template == "endgame" else []
    main_pass = [a.info(x, None) for x in main_ids]
    asc_pass = [a.info(x, None) for x in asc_ids]
    all_main = main_pass + asc_pass
    asc_set = set(asc_ids)
    for x in all_main:
        if x["id"] in asc_set:
            x["ascendancy"] = a.by_id[x["id"]].get("ascendancyId")
    ws1_info = [a.info(x, 1) for x in ws1]
    ws2_info = [a.info(x, 2) for x in ws2]
    ws3_info = [a.info(x, 3) for x in ws3]
    asc_nodes = [x for x in all_main if x.get("ascendancy")]
    counts = {
        "total": len(all_main) + len(ws1_info) + len(ws2_info) + len(ws3_info),
        "main": len(all_main),
        "weapon_set_1": len(ws1_info),
        "weapon_set_2": len(ws2_info),
        "weapon_set_3": len(ws3_info),
        "ascendancy_nodes": len(asc_nodes),
        "ascendancy_notables": [x["name"] for x in asc_nodes if x.get("notable")],
        "notables": sum(1 for x in all_main if x.get("notable") and not x.get("ascendancy")),
        "keystones": [x["name"] for x in all_main if x.get("keystone")],
    }
    if template != "minimal":
        counts["regular_points"] = counts["total"] - counts["ascendancy_nodes"]
    skills = [
        {"id": GEM_SANDBLAST, "name": "Sandblast", "level_interval": [16, 100],
         "supports": [{"id": SUP_ABIDING, "name": "Abiding Hex"}, {"id": SUP_FIRE, "name": "Fire Attunement"}],
         "additional_text": "Main skill note." if template != "minimal" else None},
        {"id": GEM_SHROUD, "name": "Shroud", "level_interval": [0, 100],
         "supports": [{"id": SUP_RAPID, "name": "Rapid Attacks"}], "additional_text": "Utility note."},
    ]
    priorities = {
        "main": [
            {"slug": f"node-{a.num(MAIN_IDS[0])}", "num": a.num(MAIN_IDS[0]),
             "name": a.by_id[MAIN_IDS[0]]["name"], "guide_name": a.by_id[MAIN_IDS[0]]["name"], "type": "notable"},
            {"slug": f"node-{a.num(MAIN_IDS[1])}", "num": a.num(MAIN_IDS[1]),
             "name": a.by_id[MAIN_IDS[1]]["name"], "guide_name": a.by_id[MAIN_IDS[1]]["name"], "type": "keyStone"},
        ],
        "ascendancy": [
            {"slug": f"node-{a.num(DRUID1_IDS[1])}", "num": a.num(DRUID1_IDS[1]),
             "name": a.by_id[DRUID1_IDS[1]]["name"], "guide_name": a.by_id[DRUID1_IDS[1]]["name"], "type": "notable"},
        ],
    }
    steps = []
    order = 0
    for i, x in enumerate(all_main[:12]):
        steps.append({"order": order, "step": i + 1, "weapon_set": None, "id": x["id"], "name": x["name"], "next": x["name"]})
        order += 1
    steps.append({"order": order, "step": 13, "weapon_set": 1, "id": ws1[0] if ws1 else MAIN_IDS[0], "name": "WS1 step", "next": None})
    order += 1
    steps.append({"order": order, "step": 14, "weapon_set": 2, "id": ws2[0] if ws2 else MAIN_IDS[0], "name": "WS2 step", "next": None})
    order += 1
    if ws3:
        steps.append({"order": order, "step": 15, "weapon_set": 3, "id": ws3[0], "name": "WS3 step", "next": None})
    if template == "leveling":
        asc_name = f"{a.asc_by_id['Druid1'][0]} ({a.asc_by_id['Druid1'][1]})"
    else:
        asc_name = f"{a.asc_by_id['Druid2'][0]} ({a.asc_by_id['Druid2'][1]})"
    return {
        "number": num, "code": code, "title": title, "label": title, "raw_title": title,
        "slug": f"{num:02d}-{title.lower().replace(' ', '-')}",
        "level": level, "level_range": rng, "level_range_source": source_kind,
        "level_range_origin": origin, "level_note": level_note,
        "min_level": None, "max_level": None,
        "variant_type": "leveling" if template == "leveling" else ("endgame" if template == "endgame" else None),
        "parallel_group": None,
        "ascendancy": "Druid1" if template == "leveling" else "Druid2",
        "ascendancy_name": asc_name,
        "description": f"{{Variant description for {title} with <b>markup</b> and &amp; entity. Come chill on my stream}}",
        "widget_notes": {
            "descriptionPoeSkillGems": "Rotation note: 1. Shroud -> 2. Sandblast. {keep braces plain}" if template != "minimal" else "",
            "descriptionPoeEquipment": f"Equipment notes for {title}.",
        },
        "rotations": [
            {"label": "Clear Rotation", "sequence": [
                {"name": "Shroud", "hint": "Enter Stealth"}, {"name": "Sandblast", "hint": "Clear rotation"}]},
        ],
        "counts": counts,
        "files": {"build": f"{code}-{title.lower().replace(' ', '-')}.build"},
        "passives": {"main": all_main, "weapon_set_1": ws1_info, "weapon_set_2": ws2_info, "weapon_set_3": ws3_info},
        "priorities": priorities,
        "allocation_steps": steps,
        "skills": skills,
        "inventory_slots": [],
        "anomalies": [],
        "notes_embedded": False,
    }


def make_inventory_summary(a: Assets) -> list[dict]:
    return [
        inv_slot("Weapon1", text=inv_slot_text("UNIQUE", "Winter's Bite", ["Adds 10 to 20 Physical Damage", "{crafted} +20% Critical Damage Bonus"], ["Critical Damage Bonus"]), unique_name="Winter's Bite", level_interval=[0, 9]),
        inv_slot("Offhand1", text=inv_slot_text("RARE", "Rare Shield \"Bastion\"", ["+20 to maximum Life", "- 5% to all Resistances"]), level_interval=[0, 9]),
        inv_slot("Flask1", x=0, text=inv_slot_text("NORMAL", "Life Flask", ["Recovers 100 Life"]), level_interval=[0, 9]),
        inv_slot("Weapon1", text=inv_slot_text("MAGIC", "Simple Dagger", ["+5 to Strength"]), level_interval=[10, 49]),
        inv_slot("Trinket1", x=2, text=inv_slot_text("UNIQUE", "Charm of Fire", ["+10% Fire Resistance"]), unique_name="Charm of Fire", level_interval=[10, 49]),
        inv_slot("Trinket1", x=3, text=inv_slot_text("RARE", "Rare Charm", ["+5% Movement Speed"]), level_interval=[50, 64]),
        inv_slot("Trinket1", x=4, text=inv_slot_text("NORMAL", "Stone Charm", ["Stun threshold +20"]), level_interval=[65, 100]),
        inv_slot("Charm1", x=0, text=inv_slot_text("NORMAL", "Legacy Charm", ["legacy id"]), level_interval=[0, 100]),
        inv_slot("Flask1", x=2, text=inv_slot_text("NORMAL", "Charm as Flask1", ["slot 2"]), level_interval=[0, 100]),
    ]


def make_gear_reference() -> dict:
    return {
        "profile": "Endgame", "source": "planner_tooltips+planner_state",
        "items": [
            {
                "slot": "Weapon", "source": "tooltip", "name": "Winter's Bite", "base": "Glass Shank",
                "item_class": "Dagger", "item_level": 80, "quality": 20, "requirements": "Requires Level 70, 100 Dex",
                "req_level": 70, "mods": [f"Mod {i}" for i in range(8)],
                "stat_priority": [f"Priority {i}" for i in range(8)], "properties": ["Physical Damage: 10-20"],
                "item_id": "1", "rarity": "unique", "unique_id": "Winter's Bite", "planner_base": "DaggerUnique",
            },
            {
                "slot": "Weapon2", "source": "planner_state", "name": "Gothic Sword", "base": "SwordBase",
                "item_class": None, "item_level": 80, "quality": 20, "requirements": None, "req_level": None,
                "mods": [], "stat_priority": [], "item_id": "8", "rarity": "unique", "unique_id": "Gothic Sword",
                "planner_base": "Metadata/Items/Weapons/OneHandSwords/SwordUniqueGothic",
                "stats": [{"group": "explicit", "stat": f"stat_{i}", "value": i} for i in range(7)], "sockets": [],
            },
            {
                "slot": "Ring2", "source": "tooltip", "name": "Iron Ring", "base": "Iron Ring",
                "item_class": "Ring", "item_level": 70, "quality": 0, "requirements": "Requires Level 60",
                "req_level": 60, "mods": ["Adds 1 to 3 Physical Damage"], "stat_priority": ["Physical Damage"],
                "properties": [], "item_id": "16", "rarity": "magic", "unique_id": None, "planner_base": "Ring2",
            },
        ],
        "missing_tooltip_slots": ["Weapon2", "Gloves"],
        "equipment_variants": [{"index": 0, "id": "ev3", "name": "Endgame", "item_count": 16, "active": True}],
        "note": "Gear reference note.",
    }


def build_compose_fixtures(root: Path, a: Assets) -> None:
    d = root / "compose"
    d.mkdir(parents=True, exist_ok=True)

    guide_sections = [
        {"title": "Build Overview", "text": "Overview text. Come chill on my stream! Real content."},
        {"title": "How it Plays", "text": "Play style paragraph."},
        {"title": "How it Scales", "text": "Scaling paragraph from the guide."},
        {"title": "Ascendancy", "text": "Ascendancy paragraph from the guide."},
        {"title": "Ascendancy Overview", "text": "Ascendancy overview paragraph."},
        {"title": "FAQ", "text": "Q: Is it cheap?\nA: Yes."},
        {"title": "Quest Rewards", "text": "Quest rewards intro paragraph."},
        {"title": "End of Act 4: Dropping Traps and Getting Eclipse", "text": "Extra act 4 section."},
        {"title": "Guide changelog (recent updates)", "text": "Changelog text."},
        {"title": "Unrelated Empty", "text": ""},
    ]
    quests = [
        {"act": "Act 1", "area": "Clearfell", "quest": "Wounded Beast", "reward": "+1 Passive Skill Point"},
        {"act": "Act 2", "area": "Vastiri", "quest": "Trail", "reward": "+1 Passive Skill Point"},
        {"act": "Act 4", "area": "King's March", "quest": "Heart", "reward": "+2 Weapon Set Points; Skill Gem (Lv 13)"},
    ]

    meta_single = {
        "name": "Synthetic Dagger Build", "author": "Fixture Author",
        "updated_at": "2026-12-17T10:00:00Z", "updated_at_source": "page_observed_cli",
        "planner_timestamp": "2026-12-17 14:47:28 UTC",
        "pob_code_available": True, "pob_code": "SOME_REAL_CODE",
        "description": "Page description text.",
    }
    single = {
        "source": "maxroll", "url": URL_MAXROLL_GUIDE,
        "meta": meta_single,
        "route": None,
        "active_variant": {"id": "6", "title": "BiS", "source": "url_query", "matched": True,
                           "preview_variant_id": "uuid-crit", "preview_variant_title": "Endgame Crit"},
        "strengths": "- Fast clear\n- Cheap start",
        "weaknesses": "- Squishy early",
        "guide_sections": guide_sections,
        "quest_rewards": quests,
        "quest_rewards_by_act": {"Act 1": 1, "Act 2": 1, "Act 4": 1},
        "stages": [],
    }
    s1 = _stage_base(a, 1, "01", "Act 1", level=15, rng="1-15", source_kind="explicit",
                     origin="title", level_note="Title note for Act 1.")
    s1["inventory_slots"] = make_inventory_summary(a)
    s1["anomalies"] = [
        {"type": "missing_ascendancy", "message": "Missing asc message."},
        {"type": "ascendancy_frontloaded", "message": "Front-loaded message."},
        {"type": "stale_widget_note_nodes", "message": "Stale note message."},
        {"type": "gear_hints_missing", "message": "Gear missing message."},
        {"type": "gear_tooltip_missing", "message": "Tooltip missing message."},
        {"type": "priority_list_mismatch", "message": "Priority mismatch message."},
        {"type": "priority_list_stale_names", "message": "Priority stale message."},
        {"type": "tree_mismatch", "message": "Tree mismatch message."},
        {"type": "support_gem_not_in_bundled_db", "message": "Support gem message."},
        {"type": "unknown_custom_flag", "message": "Custom anomaly message."},
    ]
    s1["jewels"] = [
        {"slug": "jewel-unique-1", "name": "Against the Darkness", "unique": True, "node": "node-55"},
        {"slug": "rare jewel", "name": "Rare Jewel", "unique": False, "node": "node-94"},
        {"slug": "no-name", "name": None, "unique": False, "node": None},
    ]
    s1["coins"] = [{"id": "coin-a"}, {"id": "coin-b"}]
    s1["gear_reference"] = None

    s2 = _stage_base(a, 2, "02", "Maps", template="endgame", level=70, rng="52-70",
                     source_kind="derived", origin="config", level_note="Derived from guide's Lv 70 pivot.")
    s2["inventory_slots"] = make_inventory_summary(a)  # identical to s1 -> unchanged branch
    s2["widget_notes"] = {
        "descriptionPoeSkillGems": s1["widget_notes"]["descriptionPoeSkillGems"],  # unchanged
        "descriptionPoeEquipment": "New equipment notes for Maps.",
    }
    s2["priorities"] = {
        "main": [
            {"slug": "node", "num": a.num(OTHER_MAIN_IDS[0]), "name": a.by_id[OTHER_MAIN_IDS[0]]["name"],
             "guide_name": a.by_id[OTHER_MAIN_IDS[0]]["name"], "type": "notable"},
        ],
        "ascendancy": [],
    }

    s3 = _stage_base(a, 3, "03", "Endgame", template="endgame", level=65, rng="65+",
                     source_kind="explicit", origin="planner profile metadata", level_note="Metadata note.")
    s3["passives"] = json.loads(json.dumps(s2["passives"]))  # identical tree to stage 2
    s3["priorities"] = {"main": [], "ascendancy": []}
    s3["inventory_slots"] = [
        inv_slot("Weapon1", text=inv_slot_text("UNIQUE", "Winter's Bite", ["New mod line"]), unique_name="Winter's Bite", level_interval=[65, 100]),
        inv_slot("Offhand1", text=inv_slot_text("RARE", "Rare Shield \"Bastion\"", ["+20 to maximum Life"]), level_interval=[65, 100]),
        inv_slot("Flask1", x=0, text=inv_slot_text("NORMAL", "Life Flask", ["Recovers 150 Life"]), level_interval=[65, 100]),
        inv_slot("Helm1", text=inv_slot_text("RARE", "Brigand Mask", ["+30 to Dexterity"]), level_interval=[65, 100]),
    ]
    s3["skills"] = [
        {"id": GEM_SANDBLAST, "name": "Sandblast", "level_interval": [65, 100],
         "supports": [{"id": SUP_FIRE, "name": "Fire Attunement"}, {"id": SUP_RAPID, "name": "Rapid Attacks"}],
         "additional_text": "Endgame main note."},
        {"id": GEM_SPARK, "name": "Spark", "level_interval": [65, 100],
         "supports": [{"id": SUP_ABIDING, "name": "Abiding Hex"}], "additional_text": None},
    ]
    s3["widget_notes"] = {
        "descriptionPoeSkillGems": "Changed rotation note.",
        "skills": "Raw skills widget text.",
    }
    s3["rotations"] = [
        {"label": "Boss Rotation", "sequence": [
            {"name": "Shroud", "hint": "Boss Rotation"}, {"name": "Sandblast", "hint": "Burst"}]},
    ]

    s4 = _stage_base(a, 4, "04", "Optional Push", template="minimal", level=None, rng=None,
                     source_kind="unknown", origin=None, level_note="No band stated in export.")
    s4["counts"] = {
        "total": 138, "main": 122, "weapon_set_1": 8, "weapon_set_2": 8, "weapon_set_3": 0,
        "ascendancy_nodes": 8, "ascendancy_notables": ["Shaman Notable"], "notables": 20,
        "keystones": ["Ritual Cadence"], "regular_points": 130,
    }
    s4["passives"] = {"main": [], "weapon_set_1": [], "weapon_set_2": [], "weapon_set_3": []}
    s4["priorities"] = {"main": [], "ascendancy": []}
    s4["allocation_steps"] = []
    s4["skills"] = []
    s4["inventory_slots"] = []
    s4["gear_reference"] = make_gear_reference()
    s4["widget_notes"] = {}
    s4["anomalies"] = []
    s4["description"] = ""
    s4["ascendancy"] = "Druid2"
    s4["ascendancy_name"] = "Shaman (Druid)"
    single["stages"] = [s1, s2, s3, s4]
    write_json(d / "summary_single.json", single)

    # A minimal summary with no narrative sections / no PoB code.
    mini_stage = _stage_base(a, 1, "01", "Only Stage", template="minimal", source_kind="unknown")
    mini_stage["inventory_slots"] = []
    mini_stage["gear_reference"] = None
    mini_stage["description"] = ""
    mini_stage["widget_notes"] = {}
    mini_stage["skills"] = []
    mini_stage["allocation_steps"] = []
    mini_stage["anomalies"] = []
    mini_stage["passives"] = {"main": [], "weapon_set_1": [], "weapon_set_2": [], "weapon_set_3": []}
    mini_stage["priorities"] = {"main": [], "ascendancy": []}
    mini_stage["counts"] = {"total": 0, "main": 0, "weapon_set_1": 0, "weapon_set_2": 0, "weapon_set_3": 0,
                            "ascendancy_nodes": 0, "ascendancy_notables": [], "notables": 0, "keystones": []}
    mini_stage["ascendancy"] = ""
    mini_stage["ascendancy_name"] = "?"
    mini_stage["level"] = None
    mini_stage["level_range"] = None
    mini_stage["level_range_source"] = "unknown"
    mini_stage["level_range_origin"] = None
    mini_stage["level_note"] = None
    mini_stage["raw_title"] = "Only Stage"
    mini_stage["files"] = {"build": "01-only-stage.build"}
    mini = {
        "source": "mobalytics", "url": "https://mobalytics.gg/poe2/builds/mini",
        "meta": {"name": "Mini Build", "author": "Mini Author", "updated_at": None,
                 "pob_code_available": False, "pob_code": None},
        "route": None, "active_variant": None, "strengths": "", "weaknesses": "",
        "guide_sections": [], "quest_rewards": [], "quest_rewards_by_act": {},
        "stages": [mini_stage],
    }
    write_json(d / "summary_mini.json", mini)

    # Route A: start + empty gear reference.
    route_a = json.loads(json.dumps(single))
    route_a["url"] = "https://maxroll.gg/poe2/planner/route-a"
    route_a["meta"] = {"name": "Route A Guide", "author": "Author A", "updated_at": "2026-12-15",
                       "pob_code_available": False, "pob_code": None}
    route_a["route"] = {"name": "Shared Route", "role": "primary", "note": "Sequential route note."}
    route_a["active_variant"] = None
    route_a["stages"] = []
    a1 = _stage_base(a, 1, "01", "Route A Start", level=10, rng="1-10",
                     source_kind="explicit", origin="title")
    a1["passives"] = json.loads(json.dumps(s1["passives"]))
    a1["counts"] = json.loads(json.dumps(s1["counts"]))
    a1["priorities"] = {"main": [], "ascendancy": []}
    a1["allocation_steps"] = []
    a1["skills"] = json.loads(json.dumps(s1["skills"]))
    a1["inventory_slots"] = s1["inventory_slots"][:2]
    a1["widget_notes"] = {"descriptionPoeSkillGems": "Shared rotation note."}
    a1["anomalies"] = []
    a1["rotations"] = []
    a1["jewels"] = []
    a1["coins"] = None
    a1["description"] = ""
    a1["ascendancy"] = "Druid1"
    a1["ascendancy_name"] = "Oracle (Druid)"
    a2 = _stage_base(a, 2, "02", "Route A Empty Gear", level=45, rng="40-50",
                     source_kind="derived", origin="config")
    ap = json.loads(json.dumps(a1["passives"]))
    for key in ap:
        for x in ap[key]:
            if x.get("weapon_set") is None:
                x["id"] = x["id"]
    a2["passives"] = ap
    a2["counts"] = json.loads(json.dumps(a1["counts"]))
    a2["priorities"] = {"main": [], "ascendancy": []}
    a2["allocation_steps"] = []
    a2["skills"] = []
    a2["inventory_slots"] = []
    a2["gear_reference"] = make_gear_reference()
    a2["widget_notes"] = {}
    a2["anomalies"] = []
    a2["rotations"] = []
    a2["jewels"] = []
    a2["coins"] = None
    a2["description"] = ""
    a2["ascendancy"] = "Druid1"
    a2["ascendancy_name"] = "Oracle (Druid)"
    route_a["stages"] = [a1, a2]
    write_json(d / "summary_route_a.json", route_a)

    # Route B: same route name, continuation + parallel pair + trailing stage.
    route_b = json.loads(json.dumps(route_a))
    route_b["url"] = "https://maxroll.gg/poe2/planner/route-b"
    route_b["meta"] = {"name": "Route B Guide", "author": "Author B", "updated_at": "2026-12-16",
                       "pob_code_available": False, "pob_code": None}
    b3 = _stage_base(a, 3, "03", "Route B Same Gear Ref", level=52, rng="50-60",
                     source_kind="derived", origin="config")
    b3["passives"] = json.loads(json.dumps(a2["passives"]))
    b3["counts"] = json.loads(json.dumps(a2["counts"]))
    b3["priorities"] = {"main": [], "ascendancy": []}
    b3["allocation_steps"] = []
    b3["skills"] = []
    b3["inventory_slots"] = []
    b3["gear_reference"] = make_gear_reference()
    b3["widget_notes"] = {}
    b3["anomalies"] = []
    b3["rotations"] = []
    b3["jewels"] = []
    b3["coins"] = None
    b3["description"] = ""
    b3["ascendancy"] = "Druid1"
    b3["ascendancy_name"] = "Oracle (Druid)"

    def variant_stage(num: int, code: str, title: str, *, tree_shift: bool, seed: int) -> dict:
        st = _stage_base(a, num, code, title, template="endgame", level=80 + seed, rng="80-100",
                         source_kind="derived", origin="config")
        st["parallel_group"] = "endgame"
        st["variant_type"] = "endgame"
        st["is_default"] = seed == 0
        if not tree_shift:
            # same tree as previous variant
            st["passives"] = json.loads(json.dumps(st["passives"]))
        else:
            st["passives"]["main"] = st["passives"]["main"][:-1]
            st["passives"]["weapon_set_1"] = st["passives"]["weapon_set_1"][:1]
            st["counts"]["total"] = sum(len(v) for v in st["passives"].values())
            st["counts"]["main"] = len(st["passives"]["main"])
            st["counts"]["weapon_set_1"] = len(st["passives"]["weapon_set_1"])
            st["counts"]["regular_points"] = st["counts"]["total"] - st["counts"]["ascendancy_nodes"]
        st["skills"] = [
            {"id": GEM_SANDBLAST, "name": "Sandblast", "level_interval": [65, 100],
             "supports": [{"id": SUP_FIRE, "name": "Fire Attunement"}] + ([{"id": SUP_RAPID, "name": "Rapid Attacks"}] if seed else []),
             "additional_text": f"Variant {seed} note."},
        ]
        st["inventory_slots"] = [
            inv_slot("Weapon1", text=inv_slot_text("UNIQUE", f"Variant Dagger {seed}", ["+1 mod"]), unique_name=f"Variant Dagger {seed}", level_interval=[65, 100]),
        ]
        st["widget_notes"] = {"descriptionPoeSkillGems": f"Variant widget note {seed}.",
                              "descriptionPoeEquipment": "Same equipment text."}
        st["description"] = f"Variant description {seed}."
        st["anomalies"] = []
        st["jewels"] = []
        st["coins"] = None
        st["rotations"] = []
        st["ascendancy"] = "Druid2"
        st["ascendancy_name"] = "Shaman (Druid)"
        st["priorities"] = {"main": [], "ascendancy": []}
        st["allocation_steps"] = []
        return st

    b4a = variant_stage(4, "04a", "Endgame A", tree_shift=False, seed=0)
    b4b = variant_stage(4, "04b", "Endgame B", tree_shift=False, seed=1)
    b4b["passives"] = json.loads(json.dumps(b4a["passives"]))
    b4b["counts"] = json.loads(json.dumps(b4a["counts"]))
    b5 = _stage_base(a, 5, "05", "After Options", template="leveling", level=90, rng="80-100",
                     source_kind="derived", origin="config")
    b5["passives"] = json.loads(json.dumps(b4a["passives"]))
    b5["counts"] = json.loads(json.dumps(b4a["counts"]))
    b5["priorities"] = {"main": [], "ascendancy": []}
    b5["allocation_steps"] = []
    b5["skills"] = []
    b5["inventory_slots"] = []
    b5["widget_notes"] = {}
    b5["anomalies"] = []
    b5["rotations"] = []
    b5["jewels"] = []
    b5["coins"] = None
    b5["description"] = ""
    b5["ascendancy"] = "Druid2"
    b5["ascendancy_name"] = "Shaman (Druid)"
    route_b["stages"] = [b3, b4a, b4b, b5]
    write_json(d / "summary_route_b.json", route_b)

    # Alternative route: one parallel pair with different trees.
    alt = json.loads(json.dumps(route_a))
    alt["source"] = "mobalytics"
    alt["url"] = "https://mobalytics.gg/poe2/builds/alt-route"
    alt["meta"] = {"name": "Alternative Guide", "author": "Alt Author", "updated_at": "2026-12-14",
                   "pob_code_available": False, "pob_code": None}
    alt["route"] = {"name": "Alternative Route", "role": "alternative", "note": "Alternative route note."}
    alt["guide_sections"] = []
    alt["strengths"] = ""
    alt["weaknesses"] = ""
    alt["quest_rewards"] = []
    alt["quest_rewards_by_act"] = {}
    c1 = _stage_base(a, 1, "01a", "Alt Option A", template="leveling", level=30, rng="1-30",
                     source_kind="explicit", origin="title")
    c1["parallel_group"] = "altpair"
    c1["variant_type"] = "alternative"
    c1["inventory_slots"] = []
    c1["priorities"] = {"main": [], "ascendancy": []}
    c1["allocation_steps"] = []
    c1["anomalies"] = []
    c1["rotations"] = []
    c1["jewels"] = []
    c1["coins"] = None
    c2 = _stage_base(a, 1, "01b", "Alt Option B", template="endgame", level=30, rng="1-30",
                     source_kind="explicit", origin="title")
    c2["parallel_group"] = "altpair"
    c2["variant_type"] = "alternative"
    c2["inventory_slots"] = []
    c2["priorities"] = {"main": [], "ascendancy": []}
    c2["allocation_steps"] = []
    c2["anomalies"] = []
    c2["rotations"] = []
    c2["jewels"] = []
    c2["coins"] = None
    alt["stages"] = [c1, c2]
    write_json(d / "summary_alt_route.json", alt)


def build_all(root: Path) -> Assets:
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)
    a = Assets()
    build_validate_fixtures(root, a)
    build_mobalytics_fixtures(root, a)
    build_pob_fixtures(root, a)
    build_maxroll_fixtures(root, a)
    build_notes_fixtures(root, a)
    build_compose_fixtures(root, a)
    return a
