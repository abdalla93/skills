#!/usr/bin/env python3
"""Build a staged plan source from a Maxroll PoE 2 guide or planner link.

Maxroll pages are Remix apps: the planner state is embedded in window.__remixContext
(loaderData["poe2-planner-by-id"].profile.data), and guide pages embed a planner link
(/poe2/planner/<id>) plus the article body. Maxroll's own "Export a build file" button
downloads one .build per profile (Campaign / Maps / Endgame ...); those files already
carry allocation-step notes, weapon-set tags and (for some planners) gear priorities, so
this script uses them as the stage files (lightly cleaned and renamed) instead of
re-deriving gear text.

Usage:
  python make_maxroll.py --url "<guide or planner url>" --out <dir> \
      --build <downloaded1.build> --build <downloaded2.build> ...
  # or --builds-dir <folder with downloaded .build files>
  # optional: --guide-html saved.html --planner-html saved.html (if fetching is blocked)
  # optional: --config stage-config.json  (labels, stage codes, order, level bands, variant type, author)
  # optional: --gear-json tooltips.json  (browser hover-tooltip capture; repeatable)
  # optional: --inject-gear  (write gear hints into .build files that exported 0 inventory_slots)

The script writes <slug>.build files and maxroll_summary.json (same stage schema as
mobalytics_summary.json, so compose_plan.py can consume it).

Notes on data quirks handled here:
- Author is resolved from page metadata, planner profile user, outer.author.user.nickname,
  outer.author.contentCreator, then fallback "Maxroll".
- The planner profile date is stored in UTC; Maxroll displays dates in the viewer's local
  timezone (which can be the previous day). Both values are recorded.
- Level bands: an explicit "Lv A-B"/"Lv A+" profile title, Maxroll profile metadata
  buildMetadata.minLevel (export panel shows "<profile> (Lv.N+)"), or --config level_range
  marked explicit are explicit bands; other profiles get NO invented band. Use --config
  for derived bands.
- One profile export can bundle several gear sets / gem steps with distinct level_interval
  bands (all equipment variants and skill steps are flattened into the profile .build).
- Guide article extraction skips the embedded interactive rotation-canvas DOM; guide_sections
  cover cleaned rotations, Ascendancy Overview, FAQ (planner noteLists.faqs), extra narrative
  sections (End of Act 4, Extra Tips, What to Cut, Notes on Gem Changes, endgame skill overview,
  Passive Skill Tree notes) and the recent changelog.
- Profile widget notes/ascendancy can carry stale node names (cross-checked heuristically
  against GGG 1.0 data — curate the results and follow the allocated nodes); a non-final
  leveling profile listing >4 ascendancy entries is flagged (ascendancy_frontloaded);
  unknown support gem ids from newer 1.0 gems are flagged (support_gem_not_in_bundled_db);
  missing ascendancy vs sibling profiles is flagged.
- Maxroll high-level planner .build exports can contain 0 inventory_slots even though the
  planner state has gear (equipment.variants[active].items + outer.items). The gear is
  extracted as a separate gear reference for the plan (or injected only with --inject-gear).
"""
from __future__ import annotations

import argparse
import copy
import difflib
import glob
import json
import os
import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poe2lib as L

UA: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
DEFAULT_AUTHOR: str = "Maxroll"
DEFAULT_TITLE: str = "Maxroll Build"
MAX_SHORT_TITLE_CHARS: int = 34
MAX_STAGE_NAME_CHARS: int = 60
MAX_ADDITIONAL_TEXT_CHARS: int = 1200
MIN_PROFILE_LEVEL_EXCLUSIVE: int = 1
FRONTLOAD_MAX_ASCENDANCY: int = 4
DATE_PREFIX_CHARS: int = 10
ORDER_FALLBACK_BASE: int = 10_000
PROGRESSION_CAMPAIGN: int = 0
PROGRESSION_MAPS: int = 65
PROGRESSION_EARLY_ENDGAME: int = 75
PROGRESSION_ENDGAME: int = 90
PROGRESSION_OTHER_BASE: int = 100

# Maxroll gear slot key -> (GGG .build inventory_id, slot_x)
MAXROLL_SLOT_TO_INV: dict[str, tuple[str, int | None]] = {
    "Weapon": ("Weapon1", None), "Offhand": ("Offhand1", None),
    "Weapon2": ("Weapon2", None), "Offhand2": ("Offhand2", None),
    "Weapon3": ("Weapon3", None), "Offhand3": ("Offhand3", None),
    "Helm": ("Helm1", None), "Helmet": ("Helm1", None),
    "BodyArmour": ("BodyArmour1", None), "Body": ("BodyArmour1", None),
    "Gloves": ("Gloves1", None), "Boots": ("Boots1", None), "Belt": ("Belt1", None),
    "Amulet": ("Amulet1", None),
    "Ring": ("Ring1", None), "Ring2": ("Ring2", None), "Ring3": ("Ring3", None),
    "Flask1": ("Flask1", 0), "Flask2": ("Flask1", 1),
    "Charm1": ("Trinket1", 2), "Charm2": ("Trinket1", 3), "Charm3": ("Trinket1", 4),
    "Charm4": ("Trinket1", 5), "Charm5": ("Trinket1", 6), "Charm6": ("Trinket1", 7),
}
TOOLTIP_SLOT_ALIASES: dict[str, str] = {"Helmet": "Helm", "Body": "BodyArmour", "OffHand": "Offhand", "Weapon1": "Weapon"}


def fetch_html(url: str) -> str:
    """Fetch a Maxroll page with a browser-like User-Agent."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=35) as r:
        return r.read().decode("utf-8", errors="replace")


def extract_remix(html: str) -> dict[str, Any]:
    """Extract the JSON object assigned to window.__remixContext in page HTML."""
    marker = "window.__remixContext = "
    i = html.find(marker)
    if i < 0:
        raise SystemExit("No window.__remixContext found in Maxroll page HTML.")
    start = i + len(marker)
    ctx, _ = json.JSONDecoder().raw_decode(html[start:])
    return ctx


def load_planner(html: str) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Load planner profile wrapper, decoded outer state and profile list from Remix context."""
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


_VOID_TAGS: set[str] = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


# ---------------------------------------------------------------------------
# Guide article HTML parsing
# ---------------------------------------------------------------------------

class _ArticleTextParser(HTMLParser):
    """Turn Maxroll's main-article HTML into sections of text.

    Maxroll articles embed interactive rotation canvases (React classes like `_Rotation_`,
    `_Segments_`, `_Canvas_`, `_Label_`, `_Hint_`) that duplicate the step-by-step rotation text
    as bare node labels ("1Shroud Use to Enter Stealth 2Shrapnel Trap ..."). Those containers are
    skipped so the extracted prose stays readable. Headings rendered inside accordions/buttons keep
    their title text (svg icons inside headings are skipped).
    """

    SKIP_CLASS = ("_Segments_", "_Canvas_", "_Header__actions_", "_LoopNote_")
    MEDIA_TAGS = ("script", "style", "noscript", "svg", "button")

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip_tag: str | None = None      # currently skipping this tag's subtree (match by tag name)
        self.skip_depth = 0
        self.sections: list[dict[str, Any]] = []
        self.cur: dict[str, Any] = {"title": None, "parts": []}
        self.heading_tag: str | None = None
        self.heading_parts: list[str] = []

    def _emit(self, s: str) -> None:
        if self.heading_tag is not None:
            self.heading_parts.append(s)
        else:
            self.cur["parts"].append(s)

    def _start_skip(self, tag: str) -> None:
        if tag not in _VOID_TAGS:
            self.skip_tag = tag
            self.skip_depth = 1

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.skip_tag is not None:
            if tag == self.skip_tag:
                self.skip_depth += 1
            return
        cls = dict(attrs).get("class", "")
        if self.heading_tag is not None:
            # Inside a heading: keep text (button/span wrappers live here on accordion headings).
            if tag in ("svg", "script", "style"):
                self._start_skip(tag)
            return
        if tag in self.MEDIA_TAGS or any(k in cls for k in self.SKIP_CLASS):
            self._start_skip(tag)
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.heading_tag = tag
            self.heading_parts = []
            return
        if tag == "li":
            self._emit("\n- ")
        elif tag in ("p", "tr", "br"):
            self._emit("\n")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.skip_tag is None and self.heading_tag is None and tag == "br":
            self._emit("\n")

    def handle_endtag(self, tag: str) -> None:
        if self.skip_tag is not None:
            if tag == self.skip_tag:
                self.skip_depth -= 1
                if self.skip_depth <= 0:
                    self.skip_tag = None
                    self.skip_depth = 0
            return
        if self.heading_tag is not None:
            if tag == self.heading_tag:
                title = re.sub(r"\s+", " ", "".join(self.heading_parts)).strip()
                if self.cur.get("title") is not None or any(x.strip() for x in self.cur["parts"]):
                    self.sections.append(self.cur)
                self.cur = {"title": title, "parts": []}
                self.heading_tag = None
                self.heading_parts = []
            return
        if tag in ("p", "div", "section", "ul", "ol", "table"):
            self._emit("\n")

    def handle_data(self, data: str) -> None:
        if self.skip_tag is not None:
            return
        t = re.sub(r"\s+", " ", data)
        if t.strip():
            self._emit(t)


def _tidy_section_text(raw: str) -> str:
    """Trim lines, collapse internal spaces/tabs and collapse blank-line runs."""
    lines: list[str] = []
    for ln in (raw or "").splitlines():
        s = re.sub(r"[ \t]+", " ", ln).strip()
        if not s:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        lines.append(s)
    return "\n".join(lines).strip()


def article_sections(html: str) -> tuple[list[dict[str, str]], str]:
    """Extract `{title, text}` sections from Maxroll's main-article HTML."""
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
    parser = _ArticleTextParser()
    parser.feed(html[start:end])
    raw_sections = list(parser.sections)
    if parser.cur.get("title") is not None or any(x.strip() for x in parser.cur["parts"]):
        raw_sections.append(parser.cur)
    sections = []
    for sec in raw_sections:
        title = re.sub(r"\s+", " ", sec.get("title") or "").strip()
        text = _tidy_section_text("".join(sec.get("parts") or []))
        if title and text:
            sections.append({"title": title, "text": text})
    markdown = "\n".join(("#" + " " + s["title"] + "\n\n" + s["text"]).strip() for s in sections)
    return sections, markdown


def _lexical_text(node: Any) -> str:
    """Render a planner Lexical rich-text object (FAQ/changelog widget) to plain text."""
    out_lines: list[str] = []
    rots: list[dict[str, Any]] = []
    _notes_walk(node, out_lines, rots, {})
    text = ""
    for piece in out_lines:
        if piece == "\n":
            text += "\n"
        elif piece == "\n- ":
            if text and not text.endswith("\n"):
                text += "\n"
            text += "- "
        else:
            text += piece
    return _clean_note_text(text)


def build_guide_sections(sections: list[dict[str, str]], outer: dict[str, Any] | None = None) -> list[dict[str, str]]:
    """Choose the guide reference/extra sections for the plan summary.

    - Build Overview: Introduction
    - How it Plays: cleaned rotation sections (titles like "Act 1 and 2 Skill Rotations")
    - Ascendancy Overview: the ascendancy overview section (NOT generic "overview" sections)
    - FAQ: planner `noteLists.faqs` (clean rich text); falls back to article FAQ Q&As
    - Extra narrative sections not shown by stage widget notes: End of Act 4, Experiment and Use
      Skills Situationally, If Things Go Wrong, What to Cut if you Want to Simplify, Notes on Gem
      Changes, endgame skill overview (IMPALE / SANDBLAST...), Passive Skill Tree notes
    - Guide changelog (recent updates): first entries of planner `noteLists.changelog`
    """
    secs = list(sections or [])
    lower = [(s.get("title") or "").strip().lower() for s in secs]
    outer = outer or {}

    def find_exact(name: str) -> str:
        nl = name.strip().lower()
        for s, tl in zip(secs, lower):
            if tl == nl:
                return s.get("text") or ""
        return ""

    def find_contains(*needles: str, exclude: tuple[str, ...] = ()) -> str:
        for s, tl in zip(secs, lower):
            if all(n in tl for n in needles) and not any(x in tl for x in exclude):
                return s.get("text") or ""
        return ""

    out: list[dict[str, str]] = []

    def add(title: str, text: str) -> None:
        text = (text or "").strip()
        if text and not any(x["title"] == title for x in out):
            out.append({"title": title, "text": text})

    # Build Overview (Introduction); legacy fallback: an overview section that is not ascendancy.
    intro = find_exact("Introduction") or find_contains("overview", exclude=("ascend",))
    if intro:
        add("Build Overview", intro)

    # Skill rotation sections (cleaned article text; titles may vary by guide).
    rot_secs = [(s.get("title") or "").strip() for s, tl in zip(secs, lower)
                if "rotation" in tl and ("skill" in tl or "act" in tl)]
    for title in rot_secs:
        add("How it Plays — " + title, find_exact(title))
    if not any(x["title"].startswith("How it Plays") for x in out):
        for s, tl in zip(secs, lower):
            if "how it plays" in tl or "playstyle" in tl or "how to play" in tl:
                add("How it Plays", s.get("text") or "")

    # Ascendancy overview (must be matched before any generic 'overview' logic).
    asc = find_exact("Assassin Ascendancy Points Overview") or find_contains("ascendanc", "overview") or find_contains("ascendanc")
    if asc:
        add("Ascendancy Overview", asc)

    # FAQ from the planner widget (cleanest); fallback: article FAQ Q&A sections.
    faqs = (outer.get("noteLists") or {}).get("faqs") or []
    faq_parts: list[str] = []
    for item in faqs:
        q = (item.get("title") or "").strip()
        a = _lexical_text(item.get("text"))
        if q and a:
            faq_parts.append(q + "\n" + a)
    if faq_parts:
        add("FAQ", "\n\n".join(faq_parts))
    else:
        faq_q: list[str] = []
        seen = False
        for s in secs:
            t = (s.get("title") or "").strip()
            if t.lower() == "faq":
                seen = True
                continue
            if seen:
                if t.lower() == "video showcase" or t.lower() == "summary":
                    break
                faq_q.append(t + "\n" + (s.get("text") or ""))
        if faq_q:
            add("FAQ", "\n\n".join(faq_q))

    # Extra narrative sections not already shown by the stage widget notes.
    for t in ("End of Act 4: Dropping Traps and Getting Eclipse",
              "Experiment and Use Skills Situationally",
              "If Things Go Wrong",
              "What to Cut if you Want to Simplify"):
        add(t, find_exact(t))
    for s, tl in zip(secs, lower):
        if tl.startswith("notes on gem changes"):
            txt = (s.get("text") or "").split("The Dagger Shadow Leveling Guide Skill Progression")[0].strip()
            add((s.get("title") or "Notes on Gem Changes").strip(), txt)
            break
    for s, tl in zip(secs, lower):
        if tl.startswith("impale and dps") or ("sandblast" in tl and "impale" in tl):
            add((s.get("title") or "Endgame skill overview").strip(), s.get("text") or "")
            break
    pt = find_exact("Passive Skill Tree") or find_contains("passive skill tree")
    if pt:
        pt = pt.split("Build Variants")[0].strip()
        add("Passive Skill Tree notes", pt)

    # Guide changelog (latest entries).
    ch_parts = []
    for item in ((outer.get("noteLists") or {}).get("changelog") or [])[:4]:
        title = (item.get("title") or "").strip()
        txt = _lexical_text(item.get("text"))
        if title and txt:
            ch_parts.append(f"{title}: {txt}")
    if ch_parts:
        add("Guide changelog (recent updates)", "\n\n".join(ch_parts))

    # Fallbacks when the guide page had no usable article sections (e.g. planner URL supplied).
    if not out and secs:
        add("Build Overview", secs[0].get("text") or "")
    if not any(x["title"] == "Build Overview" for x in out):
        intro_obj = (outer.get("globalNotes") or {}).get("intro")
        intro_txt = L.rich_text(intro_obj).strip() if intro_obj else ""
        if intro_txt:
            add("Build Overview", intro_txt)
    return out


def parse_author_from_html(html: str) -> str | None:
    """Extract the page author from Maxroll page HTML (script config, meta description, author card)."""
    if not html:
        return None
    patterns = [
        r'"author"\s*:\s*"([^"]+)"',
        r'<meta\s+name=["\']description["\']\s+content=["\']Author:\s*([^"\']+)["\']',
        r'content=["\']Author:\s*([^"\']+)["\']',
        r'_AuthorCard[^>]*>.*?title="([^"]+)"',
    ]
    for pat in patterns:
        m = re.search(pat, html, re.S | re.I)
        if m:
            val = re.sub(r"\s+", " ", m.group(1)).strip()
            # ignore generic site/config authors
            if val and val.lower() not in ("maxroll", "ziff davis", "gamerant"):
                return val
    return None


def parse_guide_meta(html: str, planner_id: str | None = None) -> dict[str, Any]:
    """Extract title, author, dateModified and optionally a planner id from page HTML."""
    meta: dict[str, Any] = {"title": None, "author": None, "updated_at": None}
    if not html:
        return meta
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if m:
        t = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        t = re.split(r"\s*\|\s*Maxroll", t)[0]
        t = re.split(r"\s+Build Guide\b", t)[0]
        t = re.split(r"\s+for Path of Exile", t)[0]
        t = re.split(r"\s+Planner\b", t)[0]
        meta["title"] = t.strip()
    meta["author"] = parse_author_from_html(html)
    m = re.search(r'"dateModified"\s*:\s*"([^"]+)"', html)
    if m:
        meta["updated_at"] = m.group(1)
    if planner_id is None:
        ids = re.findall(r"maxroll\.gg/poe2/planner/([A-Za-z0-9_-]+)", html)
        if ids:
            planner_id = ids[0]
    return meta


def _first_str(v: Any) -> str:
    """Recursively pick the first non-empty string from common author/user keys."""
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, dict):
        for k in ("nickname", "username", "displayName", "name", "contentCreator", "user"):
            if k in v:
                r = _first_str(v.get(k))
                if r:
                    return r
    return ""


def resolve_author(page_meta: dict[str, Any], planner_meta: dict[str, Any], prof: dict[str, Any], outer: dict[str, Any]) -> tuple[str, str]:
    """Resolve the author: page metadata -> profile user -> outer.author.user.nickname -> contentCreator -> Maxroll."""
    candidates: list[tuple[str, str]] = []
    for src, meta in (("page_metadata", page_meta), ("planner_page_metadata", planner_meta)):
        if meta and meta.get("author"):
            candidates.append((meta["author"], src))
    user = prof.get("user") if isinstance(prof.get("user"), dict) else None
    if user:
        for k in ("username", "nickname", "displayName", "name"):
            if user.get(k):
                candidates.append((str(user[k]), f"profile_user.{k}"))
                break
    author_obj = outer.get("author")
    if isinstance(author_obj, dict):
        nested = _first_str(author_obj.get("user"))
        if nested:
            candidates.append((nested, "outer_author_user"))
        cc = _first_str(author_obj.get("contentCreator"))
        if cc:
            candidates.append((cc, "outer_contentCreator"))
        for k in ("nickname", "username", "name"):
            if author_obj.get(k):
                candidates.append((str(author_obj[k]), f"outer_author.{k}"))
                break
    elif isinstance(author_obj, str) and author_obj.strip():
        candidates.append((author_obj.strip(), "outer_author"))
    for name, src in candidates:
        name = re.sub(r"\s+", " ", str(name)).strip()
        if name:
            return pretty_author(name), src
    return DEFAULT_AUTHOR, "fallback"


def pretty_author(a: Any) -> str:
    """Normalise an author display name (fallback 'Maxroll')."""
    if not a:
        return DEFAULT_AUTHOR
    return re.sub(r"\s+", " ", str(a)).strip()


def short_title(title: str | None, max_len: int = MAX_SHORT_TITLE_CHARS) -> str:
    """Collapse whitespace and truncate a title for .build names."""
    t = re.sub(r"\s+", " ", title or DEFAULT_TITLE).strip()
    if len(t) > max_len:
        t = t[:max_len].rstrip()
    return t


def load_config(path: str | None) -> dict[str, Any]:
    """Load Maxroll stage config JSON, normalising a dict 'stages' map into a list of profile entries."""
    if not path:
        return {}
    cfg = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(cfg, dict):
        raise SystemExit("Maxroll --config must be a JSON object.")
    stages = cfg.get("stages")
    if isinstance(stages, dict):
        out = []
        for key, val in stages.items():
            if not isinstance(val, dict):
                val = {"label": str(val)}
            item = dict(val)
            item.setdefault("profile", key)
            out.append(item)
        cfg["stages"] = out
    elif stages is None:
        cfg["stages"] = []
    elif not isinstance(stages, list):
        raise SystemExit("Maxroll --config 'stages' must be a list or object.")
    return cfg


def config_entry_for(cfg: dict[str, Any], pname: str, idx: int) -> dict[str, Any] | None:
    """Match a profile name/index to a config stage entry by profile/title/name/match/index or position."""
    entries = cfg.get("stages") or []
    # positional entry with no profile/match/title matches any profile at that index
    for pos, c in enumerate(entries):
        if not isinstance(c, dict):
            continue
        names = [c.get(k) for k in ("profile", "title", "name", "match") if c.get(k)]
        if names:
            for n in names:
                if str(n).strip().lower() == (pname or "").strip().lower():
                    return c
            if any(c.get(k) in (pname, idx) for k in ("index",)):
                return c
        elif pos == idx:
            return c
    return None


def parse_explicit_title_range(name: str | None) -> dict[str, Any] | None:
    """Only parse ranges explicitly written in the profile title (e.g. 'Lv 1-30', 'Level 20+')."""
    if not name:
        return None
    m = re.search(r"(?:lvl|level)\.?\s*(\d+)\s*(?:[-–—]\s*(\d+)|\+|(?![0-9]))", name, re.I)
    if not m:
        return None
    if m.group(2):
        a, b = int(m.group(1)), int(m.group(2))
        return {"range": f"{a}-{b}", "min_level": a, "max_level": b, "open_ended": False, "from_title": True}
    if m.group(0).strip().endswith("+"):
        a = int(m.group(1))
        return {"range": f"{a}+", "min_level": a, "max_level": None, "open_ended": True, "from_title": True}
    a = int(m.group(1))
    return {"range": str(a), "min_level": a, "max_level": a, "open_ended": False, "from_title": True}


def progression_key(name: str | None, idx: int) -> tuple[int, int]:
    """Sort key ordering Maxroll profiles: level token, campaign, early endgame, maps, endgame, other."""
    low = (name or "").lower()
    m = re.search(r"(?:lvl|level)\.?\s*(\d+)", low)
    if m:
        return (int(m.group(1)), idx)
    if "campaign" in low or "leveling" in low or "act " in low:
        return (PROGRESSION_CAMPAIGN, idx)
    if "early endgame" in low:
        return (PROGRESSION_EARLY_ENDGAME, idx)
    if "maps" in low:
        return (PROGRESSION_MAPS, idx)
    if "endgame" in low:
        return (PROGRESSION_ENDGAME, idx)
    return (PROGRESSION_OTHER_BASE + idx, idx)


def build_stage_meta(profile: dict[str, Any], cfg: dict[str, Any], idx: int) -> dict[str, Any]:
    """Resolve label, code, level band/source and variant metadata for a profile.

    Explicit level bands come from (in order): `--config` level_range marked level_source explicit,
    an explicit `Lv A-B` / `Lv A+` in the profile title, or Maxroll's own profile metadata
    `buildMetadata.minLevel` (Maxroll's export panel displays the profile as `<name> (Lv.N+)`).
    Profiles without any of these stay `unknown` unless `--config` supplies a derived band.
    """
    pname = (profile.get("name") or "").strip() or f"Stage {idx + 1}"
    cfg = cfg or {}
    label = (cfg.get("label") or cfg.get("title") or pname).strip()
    code = cfg.get("code") or cfg.get("stage_code")
    code = str(code).strip() if code is not None else None
    title_range = parse_explicit_title_range(pname)
    pmeta = profile.get("buildMetadata") if isinstance(profile.get("buildMetadata"), dict) else {}
    prof_min = pmeta.get("minLevel")
    try:
        prof_min = int(prof_min) if prof_min is not None and int(prof_min) > MIN_PROFILE_LEVEL_EXCLUSIVE else None
    except Exception:
        prof_min = None
    cfg_range_raw = cfg.get("level_range") or cfg.get("range")
    source = None
    rng = None
    min_level = max_level = None
    open_ended = False
    from_title = False
    from_profile_metadata = False
    origin = None
    if cfg_range_raw:
        rng = str(cfg_range_raw).strip()
        min_level, max_level, open_ended = L.parse_range_str(rng)
        src_req = (cfg.get("level_source") or cfg.get("range_source") or "").lower()
        if src_req in ("explicit", "title", "guide"):
            source = "explicit"
        elif src_req in ("unknown",):
            source = "unknown"
        else:
            source = "derived"
        origin = "config"
    elif title_range:
        rng = title_range["range"]
        min_level, max_level, open_ended = title_range["min_level"], title_range["max_level"], title_range["open_ended"]
        source = "explicit"
        from_title = True
        origin = "title"
    elif prof_min is not None:
        rng = f"{prof_min}+"
        min_level, max_level, open_ended = prof_min, None, True
        source = "explicit"
        from_profile_metadata = True
        origin = "planner profile metadata"
    else:
        source = "unknown"
    level = cfg.get("level")
    if level is None and rng:
        if open_ended:
            level = min_level
        elif max_level is not None:
            level = max_level
        else:
            level = min_level
    if level is not None:
        try:
            level = int(level)
        except Exception:
            level = None
    variant_type = cfg.get("variant_type") or cfg.get("type")
    parallel_group = cfg.get("parallel_group") or cfg.get("group")
    level_note = cfg.get("level_note") or cfg.get("note")
    if not level_note and from_profile_metadata:
        level_note = (
            f"Maxroll planner profile metadata buildMetadata.minLevel = {prof_min}; "
            f"the planner's export panel labels this profile 'Lv.{prof_min}+'."
        )
    return {
        "profile": pname,
        "label": label,
        "code": code,
        "range": rng, "min_level": min_level, "max_level": max_level, "open_ended": open_ended,
        "level": level, "source": source, "from_title": from_title,
        "from_profile_metadata": from_profile_metadata, "range_origin": origin,
        "profile_build_metadata": pmeta or None,
        "level_note": level_note,
        "variant_type": variant_type,
        "parallel_group": str(parallel_group) if parallel_group else None,
        "is_default": bool(cfg.get("is_default")),
        "order": cfg.get("order"),
        "description": cfg.get("description"),
        "slug_title": cfg.get("label") or cfg.get("title") or pname,
        "stage_notes": cfg.get("notes"),
    }


# ---------------------------------------------------------------------------
# Maxroll widget notes + rotations
# ---------------------------------------------------------------------------

def _clean_note_text(s: str | None) -> str:
    """Collapse spaces, drop blank lines and strip a planner widget note."""
    s = (s or "").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines).strip()


def _rotation_from_node(node: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten a structured rotation node's opener/loop entities into a sequence."""
    data = node.get("data") or {}
    seq = []
    for phase in ("opener", "loop"):
        for it in data.get(phase) or []:
            if not isinstance(it, dict):
                continue
            ent = it.get("entity") or {}
            nm = (ent.get("name") or "").strip()
            if not nm:
                continue
            seq.append({"name": nm, "hint": (it.get("hint") or "").strip() or None, "phase": phase, "id": ent.get("id")})
    return seq


def _notes_walk(
    node: Any,
    out_lines: list[str],
    rotations: list[dict[str, Any]],
    state: dict[str, Any],
) -> None:
    """Walk Lexical rich-text/rotation nodes, appending text fragments and rotations."""
    if isinstance(node, list):
        for x in node:
            _notes_walk(x, out_lines, rotations, state)
        return
    if isinstance(node, str):
        if node.strip():
            out_lines.append(node.strip())
        return
    if not isinstance(node, dict):
        return
    t = node.get("type")
    if t is None and isinstance(node.get("root"), dict):
        _notes_walk(node["root"], out_lines, rotations, state)
        return
    if t == "text":
        txt = node.get("text") or ""
        if txt:
            out_lines.append(txt)
        return
    if t == "linebreak":
        out_lines.append("\n")
        return
    if t == "rotation-title":
        txt = "".join(x.get("text", "") for x in _iter_text_nodes(node)).strip()
        state["next_title"] = txt
        if txt:
            out_lines.append(txt)
        return
    if t == "rotation":
        seq = _rotation_from_node(node)
        if seq:
            label = state.get("next_title") or next((x["hint"] for x in seq if x.get("hint")), None)
            state["next_title"] = None
            rotations.append({"label": label or f"Rotation {len(rotations) + 1}", "sequence": seq})
            parts = []
            for x in seq:
                parts.append(f"{x['name']} ({x['hint']})" if x.get("hint") else x["name"])
            out_lines.append("- " + (" -> ".join(parts)))
        return
    if t == "rotation-description":
        inner = "".join(x.get("text", "") for x in _iter_text_nodes(node)).strip()
        if inner:
            out_lines.append(inner)
        return
    if t in ("root", "rotation-container", "paragraph", "heading", "list", "listitem"):
        if t == "listitem":
            out_lines.append("\n- ")
        _notes_walk(node.get("children") or [], out_lines, rotations, state)
        if t in ("paragraph", "heading", "listitem"):
            out_lines.append("\n")
        return
    # fallback: generic children
    if node.get("children") is not None:
        _notes_walk(node.get("children"), out_lines, rotations, state)
    elif node.get("text"):
        out_lines.append(str(node.get("text")))


def _iter_text_nodes(node: Any) -> Iterator[dict[str, Any]]:
    """Yield every nested {'type': 'text'} node in document order."""
    if isinstance(node, list):
        for x in node:
            yield from _iter_text_nodes(x)
    elif isinstance(node, dict):
        if node.get("type") == "text":
            yield node
        for v in node.values():
            if isinstance(v, (list, dict)):
                yield from _iter_text_nodes(v)


def extract_maxroll_notes(profile: dict[str, Any]) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Render profile.widgetNotes (rich text + structured rotation containers) to text + rotations."""
    wn = profile.get("widgetNotes") or {}
    notes: dict[str, str] = {}
    rotations: list[dict[str, Any]] = []
    for key, val in wn.items():
        if not isinstance(val, (dict, list)):
            if isinstance(val, str) and val.strip():
                notes[str(key)] = _clean_note_text(val)
            continue
        out_lines: list[str] = []
        rots: list[dict[str, Any]] = []
        _notes_walk(val, out_lines, rots, {})
        # join fragments: newline markers are explicit entries in out_lines
        text = ""
        for piece in out_lines:
            if piece == "\n":
                text += "\n"
            elif piece == "\n- ":
                if text and not text.endswith("\n"):
                    text += "\n"
                text += "- "
            else:
                text += piece
        text = _clean_note_text(text)
        if text:
            notes[str(key)] = text
        rotations.extend(rots)
    # also support the case where widgetNotes.skills is a structured rotation container (rotation keys named 'skills')
    # rotation list labels are already derived from hints/titles.
    return notes, rotations


def _known_node_names(gd: L.GameData) -> dict[str, str]:
    """Map lower-cased 1.0 node display names to their canonical casing."""
    names: dict[str, str] = {}
    for n in gd.tree.get("nodes", {}).values():
        nm = (n.get("name") or "").strip()
        if nm:
            names.setdefault(nm.lower(), nm)
    return names


_LEADING_VERBS: set[str] = {
    "respec", "get", "take", "pick", "choose", "use", "drop", "add", "remove", "allocate",
    "refund", "follow", "then", "first", "next", "also", "and", "but", "or", "if", "when",
    "while", "once", "with", "without", "after", "before", "until", "grab", "swap", "replace",
    "put", "spec", "invest", "prioritize", "prioritise", "select",
}
_STOP_PHRASE_WORDS: set[str] = {
    "ascendancy", "ascendancies", "points", "point", "passive", "passives", "tree", "trees",
    "trial", "trials", "campaign", "endgame", "act", "acts", "weapon", "weapons", "set", "sets",
    "skill", "skills", "gem", "gems", "support", "supports", "level", "levels", "build", "guide",
    "note", "notes", "respec", "step", "steps", "stage", "stages", "boss", "map", "maps",
    "weapon set", "weapon set 1", "weapon set 2", "weapon set 3", "passive tree", "skill tree",
    "ascendancy tree", "ascendancy points", "passive points", "spirit", "life", "mana",
    "damage", "resistance", "resistances", "critical", "critical hit", "hit chance",
}


_PHRASE_TOKEN_RE: re.Pattern[str] = re.compile(r"[A-Za-z][A-Za-z'’\-]*|[.,;:!?()\[\]|/]")
_CONTRACTIONS: set[str] = {"here's", "what's", "it's", "that's", "let's", "you're", "don't", "there's", "who's",
                           "he's", "she's", "we're", "they're", "isn't", "aren't", "won't", "can't"}
_NAME_CONNECTORS: set[str] = {"of", "the", "and", "in", "to", "a", "an", "for", "on", "from", "by"}
_QUESTION_WORDS: set[str] = {"what", "how", "why", "when", "where", "who", "which", "is", "are", "do", "does",
                             "can", "could", "should", "will", "would"}


def _capitalized_candidates(line: str) -> list[str]:
    """Find title-case phrases in a note line that look like passive/ascendancy node names.

    Heuristics to cut prose noise (the cross-check is still a heuristic — curate the results):
    - punctuation breaks phrases ("Take Veil of Night..." yields "Veil of Night");
    - lowercase connectors inside title-case names are kept ("Oath of the Brotherhood");
    - short label clauses before a colon are skipped ("The Simple Damage Option:");
    - question lines and heading-like lines (not bullets, no sentence punctuation) are skipped;
    - phrases starting with question words and leading articles/verbs/trailing fillers are trimmed/skipped.
    """
    s = (line or "").strip()
    if not s or s.endswith("?"):
        return []
    is_bullet = s.startswith(("- ", "* ", "• "))
    if not is_bullet and not s.endswith((".", "!", ":", ";")) and not re.search(r"[.!]\s", s):
        return []
    cands = []
    parts = s.split(":")
    for pi, part in enumerate(parts):
        part = part.strip()
        if not part:
            continue
        # skip short label clauses that precede a colon
        if pi < len(parts) - 1 and len(part.split()) <= 7:
            continue
        tokens = _PHRASE_TOKEN_RE.findall(part)
        alpha = [bool(re.match(r"^[A-Za-z]", t)) for t in tokens]
        is_cap = [bool(re.match(r"^[A-Z]", t)) for t in tokens]
        i, n = 0, len(tokens)
        while i < n:
            if not alpha[i] or not is_cap[i]:
                i += 1
                continue
            j = i
            while j + 1 < n:
                if alpha[j + 1] and is_cap[j + 1]:
                    j += 1
                elif (tokens[j + 1].lower() in _NAME_CONNECTORS and j + 2 < n
                      and alpha[j + 2] and is_cap[j + 2]):
                    j += 2
                else:
                    break
            words = [w.replace("’", "'") for w in tokens[i:j + 1]]
            while words and words[0].lower() in (_LEADING_VERBS | {"the", "a", "an", "this", "that", "these", "those"}):
                words = words[1:]
            while words and (words[-1].lower() in (_LEADING_VERBS | {"away", "again", "first", "option", "mode"})
                             or words[-1].lower() in _NAME_CONNECTORS):
                words = words[:-1]
            if words and (words[0].lower() in _QUESTION_WORDS or words[0].lower() in _STOP_PHRASE_WORDS):
                i = j + 1
                continue
            if len(words) >= 2 and not (len(words) == 2 and words[1].lower() in ("option", "mode")):
                phrase = " ".join(words)
                low = phrase.lower()
                if low not in _STOP_PHRASE_WORDS and not all(w.lower() in _STOP_PHRASE_WORDS for w in words):
                    cands.append(phrase)
            elif len(words) == 1 and "'" in words[0] and words[0].lower() not in _CONTRACTIONS:
                if words[0].lower() not in _STOP_PHRASE_WORDS:
                    cands.append(words[0])
            i = j + 1
    return cands


def cross_check_note_nodes(notes: dict[str, str], gd: L.GameData) -> list[dict[str, Any]]:
    """Heuristically flag capitalized node-like names in ascendancy/passive widget notes that do
    not exist in the GGG 1.0 tree. The heuristic still produces some prose false positives — keep
    the genuine stale names (passive/ascendancy notables or granted skills) when curating a plan."""
    known_lower = _known_node_names(gd)
    known_keys = list(known_lower.keys())
    known_gems = set()
    for g in (getattr(gd, "gems", {}) or {}).values():
        if isinstance(g, dict) and g.get("name"):
            known_gems.add(str(g["name"]).strip().lower())
    issues = []
    seen = set()
    for key, text in (notes or {}).items():
        if not any(k in str(key).lower() for k in ("ascend", "passive")):
            continue
        for line in (text or "").splitlines():
            for cand in _capitalized_candidates(line):
                low = cand.lower()
                # Exact node name, a known gem/skill name, or a candidate that is only a prefix/suffix of
                # a known node name (e.g. "Maligaro's Workshop" for "Target: Maligaro's Workshop") is not stale.
                if low in known_lower or low in known_gems or cand in seen:
                    continue
                if any(k.endswith(" " + low) or k.startswith(low + " ") for k in known_keys):
                    continue
                seen.add(cand)
                suggestions = difflib.get_close_matches(cand, list(known_lower.values()), n=3, cutoff=0.6)
                issues.append({"widget": str(key), "phrase": cand, "suggestions": suggestions, "context": line.strip()})
    return issues


# ---------------------------------------------------------------------------
# Gear reference extraction (planner state + browser hover tooltips)
# ---------------------------------------------------------------------------

def _pretty_meta_base(base: str | None) -> str:
    """Turn a metadata base path tail into readable words (split camelCase/digit boundaries)."""
    if not base:
        return ""
    tail = str(base).rsplit("/", 1)[-1]
    tail = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", tail)
    tail = re.sub(r"(?<=[A-Za-z])(?=\d)", " ", tail)
    tail = re.sub(r"(?<=\d)(?=[A-Za-z])", " ", tail)
    return re.sub(r"\s+", " ", tail).strip()


def _flatten_item_stats(item: Any) -> list[dict[str, Any]]:
    """Flatten planner item stats groups (implicit/explicit/rune/crafted/fractured/enchant)."""
    out = []
    stats = item.get("stats") if isinstance(item, dict) else None
    if not isinstance(stats, dict):
        return out
    for group in ("implicit", "explicit", "rune", "crafted", "fractured", "enchant"):
        g = stats.get(group)
        if isinstance(g, dict) and g:
            for k, v in g.items():
                out.append({"group": group, "stat": k, "value": v})
    return out


def extract_planner_gear(profile: dict[str, Any], outer: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Gear stored in the planner state: equipment.variants[active].items (slot -> item id) + outer.items."""
    eq = profile.get("equipment") or {}
    variants = eq.get("variants") or []
    items_map = outer.get("items") or {}
    active_idx = eq.get("active", 0)
    try:
        active_idx = int(active_idx)
    except Exception:
        active_idx = 0
    active_var = variants[active_idx] if 0 <= active_idx < len(variants) else (variants[0] if variants else {})
    slot_items = active_var.get("items") if isinstance(active_var, dict) else {}
    if not isinstance(slot_items, dict):
        slot_items = {}
    result = []
    for slot, iid in slot_items.items():
        it = items_map.get(str(iid))
        if not isinstance(it, dict):
            continue
        result.append({
            "slot": slot, "item_id": str(iid),
            "name": it.get("name") or "",
            "unique_id": it.get("unique") or None,
            "rarity": (it.get("rarity") or "").lower() or None,
            "base": it.get("base") or "",
            "base_guess": _pretty_meta_base(it.get("base")),
            "ilvl": it.get("ilvl"), "quality": it.get("quality"),
            "sockets": it.get("sockets") or [],
            "stats": _flatten_item_stats(it),
            "source": "planner_state",
        })
    return result, {
        "active_variant_index": active_idx,
        "variants": [
            {"index": i, "id": v.get("id"), "name": v.get("name"), "item_count": len((v.get("items") or {})), "active": i == active_idx}
            for i, v in enumerate(variants) if isinstance(v, dict)
        ],
    }


def parse_gear_tooltip(tip: Any) -> dict[str, Any] | None:
    """Parse a Maxroll paperdoll hover tooltip into name/base/item_level/requirements/mods/stat_priority."""
    if not tip or not str(tip).strip():
        return None
    lines = [ln.rstrip() for ln in str(tip).replace("\r", "").split("\n")]
    lines = [ln for ln in lines if ln.strip()]
    if not lines:
        return None
    try:
        cut = next(i for i, ln in enumerate(lines) if "[Press Alt" in ln or ln.strip().lower().startswith("stat priority"))
    except StopIteration:
        cut = len(lines)
    header_lines = lines[:cut]
    rest = lines[cut:]
    priority = []
    in_prio = False
    for ln in rest:
        s = ln.strip()
        if s.lower().startswith("stat priority"):
            in_prio = True
            continue
        if in_prio and s and not set(s) <= {"-", "=", " ", "_"}:
            m = re.match(r"^\d+\.\s*(.*)$", s)
            priority.append((m.group(1) if m else s).strip())
    info: dict[str, Any] = {
        "name": header_lines[0].strip() if header_lines else "", "base": "", "item_class": None,
        "item_level": None, "quality": None, "requirements": None, "req_level": None,
        "properties": [], "mods": [], "stat_priority": priority, "raw_lines": lines,
    }
    body_start = 1
    # second line is the base type when present; a line containing 'Item Level' is the type line
    if len(header_lines) > 1 and "Item Level" not in header_lines[1]:
        info["base"] = header_lines[1].strip()
        body_start = 2
    else:
        info["base"] = info["name"]
    property_prefixes = ("Quality", "Physical Damage:", "Elemental Damage:", "Critical Hit Chance:", "Attacks per Second:",
                         "Weapon Range:", "Range:", "Armour:", "Evasion Rating:", "Energy Shield:", "Ward:", "Charm Slots:",
                         "Recovers ", "Consumes ", "Lasts ", "Currently has ", "Charges", "Right click to drink",
                         "Refill at Wells", "Requires ", "Item Level:", "Dagger:", "Wand:", "Sceptre:", "Staff:",
                         "Bow:", "Crossbow:", "Quarterstaff:", "Spear:", "Flail:", "Mace:", "Sword:", "Axe:",
                         "Claw:", "Ring:", "Amulet:", "Belt:", "Helmet:", "Body Armour:", "Gloves:", "Boots:",
                         "Quiver:", "Shield:", "Focus:", "Flask:", "Charm:", "Jewel:", "Map:")
    for ln in header_lines[body_start:]:
        s = ln.strip()
        if not s:
            continue
        if "Item Level" in s:
            m = re.search(r"Item Level:?\s*(\d+)", s)
            if m:
                info["item_level"] = int(m.group(1))
            if ":" in s:
                info["item_class"] = s.split(":", 1)[0].strip()
            continue
        if s.startswith("Quality"):
            m = re.search(r"Quality[^:]*:\s*\+?(\d+)%", s)
            if m:
                info["quality"] = int(m.group(1))
            continue
        if s.startswith("Requires "):
            info["requirements"] = s
            m = re.search(r"Requires Level\s+(\d+)", s)
            if m:
                info["req_level"] = int(m.group(1))
            continue
        if any(s.startswith(p) for p in property_prefixes):
            info["properties"].append(s)
            continue
        info["mods"].append(s)
    return info


def load_gear_tooltips(paths: list[str] | None) -> dict[str, list[dict[str, Any]]]:
    """Load browser-captured tooltip JSON files: {profile, items: [{slot, tip, ...}]} (or a list of these)."""
    by_profile: dict[str, list[dict[str, Any]]] = {}
    for path in paths or []:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        except Exception as e:
            print(f"WARNING: cannot read --gear-json {path}: {e}", file=sys.stderr)
            continue
        entries = data if isinstance(data, list) else [data]
        for ent in entries:
            if not isinstance(ent, dict):
                continue
            if "items" in ent and ent.get("profile"):
                key = norm_profile_key(ent["profile"])
                by_profile.setdefault(key, []).extend(ent.get("items") or [])
            elif "items" not in ent and ent and all(isinstance(v, dict) and "items" in v for v in ent.values()):
                for pname, sub in ent.items():
                    by_profile.setdefault(norm_profile_key(pname), []).extend(sub.get("items") or [])
    return by_profile


def norm_profile_key(s: Any) -> str:
    """Normalise a profile name to lowercase alphanumerics for tooltip matching."""
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def build_gear_reference(
    profile: dict[str, Any],
    outer: dict[str, Any],
    tip_items: list[dict[str, Any]] | None,
) -> dict[str, Any] | None:
    """Combine planner-state items with optional browser tooltip entries into a plan-ready gear reference."""
    pname = profile.get("name") or ""
    planner_items, eq_info = extract_planner_gear(profile, outer)
    by_slot = {it["slot"]: it for it in planner_items}
    items: list[dict[str, Any]] = []
    covered = set()
    if tip_items:
        for idx, te in enumerate(tip_items):
            slot = TOOLTIP_SLOT_ALIASES.get(te.get("slot"), te.get("slot")) or f"slot{idx}"
            parsed = parse_gear_tooltip(te.get("tip"))
            if not parsed:
                continue
            pi = by_slot.get(slot)
            rec = {
                "slot": slot,
                "source": "tooltip",
                "name": parsed["name"], "base": parsed["base"], "item_class": parsed["item_class"],
                "item_level": parsed["item_level"], "quality": parsed["quality"],
                "requirements": parsed["requirements"], "req_level": parsed["req_level"],
                "mods": parsed["mods"], "stat_priority": parsed["stat_priority"],
                "properties": parsed["properties"],
            }
            if pi:
                rec.update({"item_id": pi["item_id"], "rarity": pi["rarity"], "unique_id": pi.get("unique_id"),
                            "planner_base": pi.get("base_guess")})
                covered.add(slot)
            items.append(rec)
    # add state-only items for planner slots lacking a tooltip capture (e.g. Weapon2 swap weapon)
    missing = []
    for pi in planner_items:
        if pi["slot"] in covered:
            continue
        if pi["slot"] not in {it["slot"] for it in items}:
            items.append({
                "slot": pi["slot"], "source": "planner_state",
                "name": pi.get("name") or "", "base": pi.get("base_guess") or "", "item_class": None,
                "item_level": pi.get("ilvl"), "quality": pi.get("quality"),
                "requirements": None, "req_level": None, "mods": [], "stat_priority": [],
                "item_id": pi["item_id"], "rarity": pi.get("rarity"), "unique_id": pi.get("unique_id"),
                "planner_base": pi.get("base"), "stats": pi.get("stats") or [], "sockets": pi.get("sockets") or [],
            })
        missing.append(pi["slot"])
    if not items:
        return None
    src = "planner_tooltips" if any(it["source"] == "tooltip" for it in items) else "planner_state"
    if any(it["source"] == "planner_state" for it in items) and src == "planner_tooltips":
        src = "planner_tooltips+planner_state"
    return {
        "profile": pname, "source": src, "items": items,
        "missing_tooltip_slots": missing,
        "equipment_variants": eq_info.get("variants") or [],
        "note": ("Maxroll's .build export for this profile has 0 inventory_slots; this gear reference is kept in the "
                 "plan/summary, not silently injected into the .build. Slots with source=planner_state lack browser "
                 "tooltip text (e.g. Weapon2 is only visible after clicking the paperdoll swap button)."),
    }


def _gear_ref_to_inventory(gear_ref: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Convert a gear reference into .build inventory_slots (used only with --inject-gear)."""
    inv = []
    for it in (gear_ref or {}).get("items") or []:
        slot = it.get("slot")
        mapping = MAXROLL_SLOT_TO_INV.get(slot)
        if not mapping:
            continue
        inv_id, x = mapping
        entry: dict[str, Any] = {"inventory_id": inv_id}
        if x is not None:
            entry["slot_x"] = x
        rarity = (it.get("rarity") or "").lower()
        name = it.get("name") or it.get("unique_id") or it.get("base") or slot
        base = it.get("base") or it.get("planner_base") or ""
        if rarity == "unique" or (it.get("source") == "tooltip" and base and it.get("name") and base != it.get("name") and "unique_id" in it and it.get("unique_id")):
            entry["unique_name"] = it.get("name") or name
            header = f"UNIQUE - {it.get('name')}" + (f" ({base})" if base and base != it.get("name") else "")
        elif rarity == "rare":
            header = f"RARE - {base or it.get('name')}" + (f' "{it.get("name")}"' if it.get("name") and it.get("name") != base else "")
        else:
            header = f"{(rarity or 'item').upper()} - {it.get('name') or base or slot}" + (f" ({base})" if base and base != it.get("name") else "")
        lines = [header]
        lines += [str(m) for m in (it.get("mods") or [])]
        if it.get("stat_priority"):
            lines.append("Stat Priority")
            lines += [f"{i + 1}. {p}" for i, p in enumerate(it.get("stat_priority") or [])]
        if it.get("source") == "planner_state" and not it.get("mods"):
            stats = it.get("stats") or []
            if stats:
                lines.append("Planner state stats (internal ids): " + "; ".join(f"{s['stat']}={s['value']}" for s in stats[:8]))
        entry["additional_text"] = L.plain_note_text("\n".join(lines))[:MAX_ADDITIONAL_TEXT_CHARS]
        if it.get("req_level"):
            entry["level_interval"] = [int(it["req_level"]), 100]
        if rarity == "unique":
            entry["unique_name"] = it.get("name") or entry.get("unique_name") or name
        inv.append(entry)
    return inv


# ---------------------------------------------------------------------------
# Build matching / passive steps
# ---------------------------------------------------------------------------

def match_builds(
    build_paths: list[str],
    profiles: list[dict[str, Any]],
) -> tuple[list[tuple[dict[str, Any], dict[str, Any] | None]], list[dict[str, Any]]]:
    """Pair downloaded .build files to planner profiles by build name/filename (or single fallback)."""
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
        best = max(range(len(profiles)), key=lambda i: progression_key(profiles[i].get("name"), i))
        pairs[best] = (profiles[best], entries[0])
        used.add(0)
    return pairs, [e for i, e in enumerate(entries) if i not in used]


def parse_steps(passives: list[Any], gd: L.GameData) -> list[dict[str, Any]]:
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
        steps.append({"order": len(steps), "step": int(m.group(1)), "weapon_set": ws, "id": p.get("id"),
                      "name": gd.node_name(p.get("id")) or p.get("id"), "next": (nxt.group(1).strip() if nxt else None)})
    return steps



# ---------------------------------------------------------------------------
# Main workflow helpers
# ---------------------------------------------------------------------------

def _decode_skills_list(bd: dict[str, Any], gd: L.GameData) -> list[dict[str, Any]]:
    """Decode .build skills into summary entries with names, supports and level intervals."""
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
    return skills_dec


def _add_stage_anomalies(
    stage: dict[str, Any],
    pname: str,
    had_inventory: list[Any],
    gear_ref: dict[str, Any] | None,
    gear_injected: bool,
    bd: dict[str, Any],
    asc_notables: list[str],
    stale_notes: list[dict[str, Any]],
    val: dict[str, list[str]],
    args: argparse.Namespace,
) -> None:
    """Attach gear/stale-note/support-gem anomalies and warnings to one built stage."""
    # gear reference/injection notes
    if not had_inventory:
        planner_count = len((gear_ref or {}).get("items") or [])
        if gear_injected:
            L.add_anomaly(stage, "gear_injected",
                          f"Maxroll's .build export has 0 inventory_slots; {len(bd['inventory_slots'])} gear hint(s) were explicitly injected from the gear reference (--inject-gear).")
        elif planner_count:
            L.add_anomaly(stage, "gear_hints_missing",
                          f"Maxroll's .build export has 0 inventory_slots even though the planner state holds {planner_count} gear item(s). "
                          f"Gear reference extracted ({gear_ref.get('source')}) and kept in the plan/summary — not injected into the .build. "
                          "Pass --inject-gear only if you want gear hints in the file.")
            print(f"WARNING: profile '{pname}': .build export has 0 inventory_slots; planner state has {planner_count} gear item(s). Gear reference extracted ({gear_ref.get('source')}); not injected (use --inject-gear to inject).", file=sys.stderr)
        else:
            L.add_anomaly(stage, "gear_hints_missing", "Maxroll's .build export has 0 inventory_slots and the planner state has no equipment items to extract.")
    if gear_ref and gear_ref.get("missing_tooltip_slots"):
        L.add_anomaly(stage, "gear_tooltip_missing",
                      "No browser tooltip capture for slot(s): " + ", ".join(gear_ref["missing_tooltip_slots"]) +
                      ". Only planner-state internal data is available for them (for Weapon2, click the paperdoll swap button before hovering; see references/browser-recipes.md §3).")
    if stale_notes:
        phrases = ", ".join(f"'{x['phrase']}'" + (f" (closest 1.0 nodes: {', '.join(x['suggestions'])})" if x.get("suggestions") else "") for x in stale_notes)
        alloc = ", ".join(asc_notables) if asc_notables else "none listed"
        L.add_anomaly(stage, "stale_widget_note_nodes",
                      f"Planner widget note(s) mention node names that do not exist in the GGG 1.0 passive tree: {phrases}. "
                      f"The allocated ascendancy notables in this .build are: {alloc}. Treat the widget note text as stale and follow the allocated nodes/cross-check in game.")
        print(f"WARNING: profile '{pname}': stale node name(s) in planner widget notes: {phrases}", file=sys.stderr)
    unknown_supports = []
    for w in val.get("warnings") or []:
        m = re.match(r"support gem id not in bundled gem database:\s*(\S+)", w)
        if m and m.group(1) not in unknown_supports:
            unknown_supports.append(m.group(1))
    if unknown_supports:
        L.add_anomaly(stage, "support_gem_not_in_bundled_db",
                      "Support gem id(s) not in the bundled gem database: " + ", ".join(unknown_supports) +
                      ". These ids come straight from Maxroll's export/build data (newer 1.0 gems than the bundled PoB2 gem DB); "
                      "the validator keeps them and warns. Verify their names/stats in the live client.")
    if not had_inventory and not args.inject_gear and not gear_ref:
        print(f"WARNING: profile '{pname}': .build export has 0 inventory_slots and no planner gear items were found.", file=sys.stderr)


def _load_pages(args: argparse.Namespace) -> dict[str, Any]:
    """Resolve URLs and load guide/planner HTML, metadata, profiles and cleaned guide sections."""
    is_guide = "/build-guides/" in args.url
    guide_html = None
    planner_url = args.planner_url
    gmeta: dict[str, Any] = {"title": None, "author": None, "updated_at": None}
    if is_guide:
        if args.guide_html:
            guide_html = L.read_text(args.guide_html)
        else:
            try:
                guide_html = fetch_html(args.url)
            except Exception as e:
                raise SystemExit(f"Could not fetch Maxroll guide page ({e}). Save the page HTML and pass --guide-html.")
        gmeta = parse_guide_meta(guide_html)
        pid = None
        ids = re.findall(r"maxroll\.gg/poe2/planner/([A-Za-z0-9_-]+)", guide_html)
        if ids:
            pid = ids[0]
        if not pid:
            raise SystemExit("No Maxroll planner id found in the guide page.")
        planner_url = planner_url or f"https://maxroll.gg/poe2/planner/{pid}"
    else:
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
    planner_meta = parse_guide_meta(planner_html)
    sections, article_md = article_sections(guide_html) if guide_html else ([], "")

    # Guide reference + extra narrative sections for the plan (cleaned article + planner FAQ/changelog).
    guide_sections = build_guide_sections(sections, outer)
    return {
        "guide_html": guide_html, "planner_html": planner_html, "planner_url": planner_url, "pid": pid,
        "gmeta": gmeta, "planner_meta": planner_meta, "prof": prof, "outer": outer, "profiles": profiles,
        "sections": sections, "article_md": article_md, "guide_sections": guide_sections,
    }


def _collect_build_paths(args: argparse.Namespace) -> list[str]:
    """Collect --build file paths plus sorted *.build files from --builds-dir."""
    build_paths = list(args.build or [])
    if args.builds_dir:
        build_paths += sorted(glob.glob(os.path.join(args.builds_dir, "*.build")))
    if not build_paths:
        raise SystemExit("No downloaded Maxroll .build files supplied. Open the planner page in a browser, click 'In-game Build Planner' -> 'Export a build file', download each profile, and pass them with --build (or --builds-dir).")
    return build_paths


def _resolve_meta(
    args: argparse.Namespace,
    cfg: dict[str, Any],
    gmeta: dict[str, Any],
    planner_meta: dict[str, Any],
    prof: dict[str, Any],
    outer: dict[str, Any],
    planner_url: str | None,
    pid: str | None,
) -> tuple[str, str, dict[str, Any]]:
    """Resolve author/title/date/source metadata for the summary."""
    author, author_source = resolve_author(gmeta, planner_meta, prof, outer)
    if args.author:
        author, author_source = args.author, "cli"
    elif cfg.get("author"):
        author, author_source = pretty_author(cfg["author"]), "config"
    title = args.name or cfg.get("name") or gmeta.get("title") or prof.get("name") or planner_meta.get("title") or DEFAULT_TITLE
    title = re.sub(r"\s+", " ", title).strip()

    # Dates: Maxroll stores the planner date in UTC; the page displays it in the viewer's local timezone.
    planner_timestamp = prof.get("date")
    planner_date = (re.search(r"(\d{4}-\d{2}-\d{2})", str(planner_timestamp or "")).group(1)
                    if re.search(r"(\d{4}-\d{2}-\d{2})", str(planner_timestamp or "")) else None)
    page_updated = args.page_updated or gmeta.get("updated_at")
    if args.page_updated:
        updated_at, updated_src = str(args.page_updated)[:DATE_PREFIX_CHARS], "page_observed_cli"
    elif gmeta.get("updated_at"):
        updated_at, updated_src = str(gmeta["updated_at"]), "guide_page_metadata"
    elif planner_date:
        updated_at, updated_src = planner_date, "planner_profile_date_utc"
    else:
        updated_at, updated_src = None, "unknown"
    date_note = None
    if planner_timestamp:
        date_note = (
            f"Planner profile timestamp is {planner_timestamp} UTC; Maxroll displays dates in the viewer's local timezone, "
            f"so the page can show the previous day. Pass --page-updated YYYY-MM-DD to record the date shown on the page."
        )
    meta = {
        "source": "maxroll", "name": title, "raw_name": title, "author": author, "author_source": author_source,
        "updated_at": updated_at, "updated_at_source": updated_src, "page_updated_at": page_updated,
        "planner_timestamp": planner_timestamp, "planner_date_utc": planner_date, "updated_at_note": date_note,
        "published_at": None, "slug": None, "id": pid, "url": args.url, "planner_url": planner_url,
        "description": outer.get("description") if isinstance(outer.get("description"), str) else None,
        "pob_code": None, "pob_code_available": False,
    }
    return author, title, meta


def _prepare_matched(
    pairs: list[tuple[dict[str, Any], dict[str, Any] | None]],
    profiles: list[dict[str, Any]],
    cfg: dict[str, Any],
) -> list[tuple[dict[str, Any], dict[str, Any], dict[str, Any] | None, int]]:
    """Attach profile config/index to matched pairs, error when none match, and sort by order/progression."""
    matched = []
    for p, e in pairs:
        if e is None:
            continue
        orig_idx = profiles.index(p)
        pcfg = config_entry_for(cfg, p.get("name") or "", orig_idx)
        matched.append((p, e, pcfg, orig_idx))
    if not matched:
        raise SystemExit("None of the supplied .build files matched a planner profile name. Check the file names / profile list.")
    if any(c and c.get("order") is not None for _, _, c, _ in matched):
        matched.sort(key=lambda t: (int(t[2].get("order")) if t[2] and t[2].get("order") is not None else ORDER_FALLBACK_BASE + t[3], t[3]))
    else:
        matched.sort(key=lambda t: progression_key(t[0].get("name"), t[3]))
    return matched


def _build_stage(
    idx: int,
    profile: dict[str, Any],
    entry: dict[str, Any],
    pcfg: dict[str, Any] | None,
    orig_idx: int,
    args: argparse.Namespace,
    author: str,
    short: str,
    gd: L.GameData,
    outdir: Path,
    tooltip_data: dict[str, list[dict[str, Any]]],
    outer: dict[str, Any],
    total: int,
    stages: list[dict[str, Any]],
) -> None:
    """Build, write and summarise one matched Maxroll stage .build file (appends to stages)."""
    orig = entry["data"]
    pname = profile.get("name") or f"Stage {idx + 1}"
    sm = build_stage_meta(profile, pcfg, orig_idx)
    num = idx + 1
    code = sm["code"]
    code_slug = L.slugify(code) if code else f"{num:02d}"
    label = sm["label"]
    slug = f"{code_slug}-{L.slugify(sm['slug_title'])}"
    if args.prefix:
        slug = args.prefix + slug
    if args.suffix:
        slug += "-" + args.suffix
    bd = copy.deepcopy(orig)
    passives_clean, dropped = L.clean_passives(bd.get("passives") or [], gd, drop_unknown=True)
    bd["name"] = (f"{short} {code or f'{num:02d}'} {label}")[:MAX_STAGE_NAME_CHARS].strip()
    bd["author"] = author
    bd["link"] = args.url
    # Description: never bake a heuristic/derived level band into the .build file unless it came from an explicit range.
    if sm["source"] == "explicit" and sm["range"]:
        if sm.get("range_origin") == "planner profile metadata":
            range_origin = "from planner profile metadata (buildMetadata.minLevel)"
        elif sm.get("range_origin") == "config":
            range_origin = "from config"
        else:
            range_origin = "from title"
        prefix = f"Stage {num}/{total} - {label} (level range {sm['range']} {range_origin}). {short} by {author}. Source: {args.url}"
    else:
        prefix = f"Stage {num}/{total} - {label}. {short} by {author}. Source: {args.url}"
    if sm.get("description"):
        prefix += " " + str(sm["description"]).strip()
    orig_desc = bd.get("description")
    bd["description"] = L.plain_note_text(prefix) + (("\n\n" + orig_desc) if orig_desc else "")
    bd["passives"] = passives_clean

    # Gear reference (planner state + optional browser tooltip capture) only when the export itself has no gear hints;
    # optionally injected into .build only with --inject-gear.
    had_inventory = list(orig.get("inventory_slots") or [])
    tip_items = tooltip_data.get(norm_profile_key(pname))
    gear_ref = None if had_inventory else build_gear_reference(profile, outer, tip_items)
    gear_injected = False
    if args.inject_gear and not had_inventory and gear_ref:
        injected = _gear_ref_to_inventory(gear_ref)
        if injected:
            bd["inventory_slots"] = injected
            gear_injected = True
    # Keep Maxroll's inventory_slots ids (charms as Trinket1 x=2..4 and flasks as Flask1 x=0..1).
    bd["inventory_slots"] = bd.get("inventory_slots") or []
    bd["skills"] = bd.get("skills") or []
    val = L.validate_build(bd, gd)
    (outdir / f"{slug}.build").write_text(json.dumps(bd, ensure_ascii=False, indent=2), encoding="utf-8")
    info = gd.node_info
    grouped: dict[int | None, list[dict[str, Any]]] = {None: [], 1: [], 2: [], 3: []}
    for p in passives_clean:
        inf = info(p)
        grouped.setdefault(inf.get("weapon_set"), []).append(inf)
    steps = parse_steps(passives_clean, gd)
    skills_dec = _decode_skills_list(bd, gd)
    asc_nodes = [x for x in grouped[None] if x.get("ascendancy")]
    asc_notables = [x["name"] for x in asc_nodes if x.get("notable")]
    notes, rotations = extract_maxroll_notes(profile)
    stale_notes = cross_check_note_nodes(notes, gd)
    stage = {
        "number": num, "code": code, "profile": pname, "title": label, "label": label, "slug": slug,
        "id": profile.get("id"),
        "level": sm["level"], "level_range": sm["range"], "level_range_source": sm["source"],
        "level_range_origin": sm.get("range_origin"),
        "level_note": sm.get("level_note"), "min_level": sm["min_level"], "max_level": sm["max_level"],
        "profile_build_metadata": sm.get("profile_build_metadata"),
        "variant_type": sm.get("variant_type"), "parallel_group": sm.get("parallel_group"),
        "is_default": sm.get("is_default"),
        "files": {"build": f"{slug}.build"},
        "ascendancy": bd.get("ascendancy"), "ascendancy_name": gd.asc_name(bd.get("ascendancy")),
        "description": sm.get("description"),
        "widget_notes": notes, "rotations": rotations,
        "stale_note_nodes": stale_notes,
        "counts": {
            "total": len(passives_clean), "main": len(grouped[None]), "weapon_set_1": len(grouped[1]),
            "weapon_set_2": len(grouped[2]), "weapon_set_3": len(grouped[3]),
            "ascendancy_nodes": len(asc_nodes),
            "ascendancy_notables": asc_notables,
            "notables": sum(1 for x in grouped[None] if x.get("notable") and not x.get("ascendancy")),
            "keystones": [x["name"] for x in grouped[None] if x.get("keystone")],
            "regular_points": len(passives_clean) - len(asc_nodes),
        },
        "tree_matches_guide_state": {"main": True, "set1": True, "set2": True},
        "dropped_passives": len(dropped), "validation": val,
        "passives": {"main": grouped[None], "weapon_set_1": grouped[1], "weapon_set_2": grouped[2], "weapon_set_3": grouped[3]},
        "priorities": {"main": [], "ascendancy": []},
        "allocation_steps": steps,
        "skills": skills_dec, "skill_priority": [], "equipment_priority": [],
        "inventory_slots": bd["inventory_slots"],
        "gear_reference": gear_ref,
        "gear_hints_missing": (len(bd["inventory_slots"]) == 0),
        "gear_injected": gear_injected,
        "anomalies": [],
        "warnings": [],
    }
    _add_stage_anomalies(stage, pname, had_inventory, gear_ref, gear_injected, bd, asc_notables, stale_notes, val, args)

    stages.append(stage)
    print(f"stage {num}: {stage['title']} -> {slug}.build ({len(passives_clean)} passives, {len(skills_dec)} skills, {len(bd['inventory_slots'])} gear hints, {len(steps)} allocation steps) | validation {len(val['errors'])} err / {len(val['warnings'])} warn")
    if val["errors"] or val["warnings"]:
        print("   ", val, file=sys.stderr)


def _add_cross_stage_anomalies(stages: list[dict[str, Any]]) -> None:
    """Flag missing ascendancy vs sibling stages and non-final campaign ascendancy front-loading."""
    # Cross-stage anomaly: a profile export that omits ascendancy entirely while sibling profiles list ascendancy nodes.
    for s in stages:
        if s["counts"]["ascendancy_nodes"] == 0:
            others = [o for o in stages if o is not s and o["counts"]["ascendancy_nodes"] > 0]
            if not others:
                continue
            # prefer previous stage, else next
            prev = [o for o in others if o["number"] < s["number"]]
            other = prev[-1] if prev else others[0]
            other_names = ", ".join(other["counts"].get("ascendancy_notables") or []) or "its ascendancy nodes"
            L.add_anomaly(s, "missing_ascendancy",
                          f"This export lists 0 ascendancy nodes while {other.get('code') or ('Stage ' + str(other['number']))} ({other['title']}) lists {other['counts']['ascendancy_nodes']} ({other_names}). "
                          "The profile uses the same ascendancy; keep the ascendancy points from that stage and finish the remaining points in the endgame trials. Do not read the omission as a respec.")
            print(f"WARNING: profile '{s['profile']}': missing ascendancy (0 nodes vs {other['counts']['ascendancy_nodes']} in '{other['profile']}')", file=sys.stderr)
    # Cross-stage anomaly: a non-final leveling/campaign profile listing more ascendancy entries than the
    # 4 points obtainable during the campaign (first two trials: 2 + 2).
    for s in stages:
        if (s["counts"].get("ascendancy_nodes") or 0) <= FRONTLOAD_MAX_ASCENDANCY:
            continue
        if not any((o.get("number") or 0) > (s.get("number") or 0) for o in stages):
            continue  # final/endgame stage may legitimately list all 8
        name = " ".join(str(s.get(k) or "") for k in ("profile", "title", "label", "variant_type")).lower()
        if not (s.get("variant_type") == "leveling" or re.search(r"\blevel|leveling|campaign|\bact\b", name)):
            continue
        asc_notables = s["counts"].get("ascendancy_notables") or []
        L.add_anomaly(s, "ascendancy_frontloaded",
                      f"This non-final {s.get('code') or ('stage ' + str(s.get('number')))} export lists {s['counts']['ascendancy_nodes']} ascendancy entries "
                      f"({', '.join(asc_notables) if asc_notables else '4 notables'} plus smalls), but only 4 ascendancy points are obtainable during the "
                      "campaign (first two trials: 2 + 2). Follow the guide's early picks first and add the remaining ascendancy nodes as you complete the "
                      "later trials; the final endgame stage export carries the full 8/8 set.")
        print(f"WARNING: profile '{s['profile']}': ascendancy front-loading ({s['counts']['ascendancy_nodes']} ascendancy entries in a non-final leveling stage)", file=sys.stderr)


def _collect_summary_warnings(stages: list[dict[str, Any]]) -> list[str]:
    """Flatten per-stage anomalies into summary warning lines."""
    summary_warnings = []
    for s in stages:
        for a in s.get("anomalies") or []:
            msg = a.get("message") if isinstance(a, dict) else str(a)
            summary_warnings.append(f"{s.get('code') or ('Stage ' + str(s['number']))} ({s['title']}): {msg}")
    return summary_warnings


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Build Maxroll stage .build files + summary from a guide/planner URL and exported builds."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="Maxroll guide URL or planner URL")
    ap.add_argument("--out", required=True, help="output directory for .build files and summary")
    ap.add_argument("--build", action="append", default=[], help="downloaded Maxroll .build file (repeat for each profile)")
    ap.add_argument("--builds-dir", default=None, help="folder containing downloaded .build files")
    ap.add_argument("--guide-html", default=None, help="optional saved guide HTML (if fetching is blocked)")
    ap.add_argument("--planner-html", default=None, help="optional saved planner HTML (if fetching is blocked)")
    ap.add_argument("--planner-url", default=None, help="override planner URL for fetching planner HTML")
    ap.add_argument("--name", default=None, help="override build name")
    ap.add_argument("--author", default=None, help="override author (otherwise resolved from page/profile metadata)")
    ap.add_argument("--page-updated", default=None, help="date shown on the page, e.g. 2026-12-14 (planner timestamp is UTC)")
    ap.add_argument("--suffix", default="", help="optional filename suffix")
    ap.add_argument("--prefix", default="", help="optional filename prefix, e.g. 'low-'")
    ap.add_argument("--config", default=None, help="JSON config with stage labels/codes/order/level bands/variant types/route")
    ap.add_argument("--gear-json", action="append", default=[], help="browser-captured gear tooltip JSON (repeatable)")
    ap.add_argument("--inject-gear", action="store_true", help="inject extracted gear reference into .build files whose export has 0 inventory_slots")
    args = ap.parse_args()

    gd = L.game_data()
    cfg = load_config(args.config)
    pages = _load_pages(args)
    guide_html = pages["guide_html"]
    planner_url = pages["planner_url"]
    pid = pages["pid"]
    gmeta = pages["gmeta"]
    planner_meta = pages["planner_meta"]
    prof = pages["prof"]
    outer = pages["outer"]
    profiles = pages["profiles"]
    article_md = pages["article_md"]
    guide_sections = pages["guide_sections"]

    build_paths = _collect_build_paths(args)
    pairs, leftovers = match_builds(build_paths, profiles)
    for e in leftovers:
        print(f"note: unused .build file (no matching profile): {e['name']}", file=sys.stderr)

    author, title, meta = _resolve_meta(args, cfg, gmeta, planner_meta, prof, outer, planner_url, pid)
    matched = _prepare_matched(pairs, profiles, cfg)

    tooltip_data = load_gear_tooltips(args.gear_json)
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    total = len(matched)
    stages: list[dict[str, Any]] = []
    short = short_title(title)
    for idx, (profile, entry, pcfg, orig_idx) in enumerate(matched):
        _build_stage(idx, profile, entry, pcfg, orig_idx, args, author, short, gd, outdir,
                     tooltip_data, outer, total, stages)

    _add_cross_stage_anomalies(stages)
    summary_warnings = _collect_summary_warnings(stages)
    route = L.resolve_route(cfg)
    summary = {
        "source": "maxroll", "url": args.url, "planner_url": planner_url, "planner_id": pid,
        "meta": meta, "route": route, "strengths": "", "weaknesses": "", "guide_sections": guide_sections,
        "article_markdown": article_md, "stages": stages,
        "warnings": summary_warnings,
        "quest_rewards": [],
    }
    L.write_json(outdir / "maxroll_summary.json", summary)
    print(f"wrote {outdir / 'maxroll_summary.json'} ({len(stages)} stages; level bands without explicit ranges are unknown unless supplied by --config; derived bands are labelled)")


if __name__ == "__main__":
    main()
