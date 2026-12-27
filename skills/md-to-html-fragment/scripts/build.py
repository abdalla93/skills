#!/usr/bin/env python3
"""Build a standalone HTML page and a scoped, embeddable HTML fragment from Markdown.

Python 3 stdlib only, offline. The deterministic engine behind the
md-to-html-fragment skill. See references/html-contract.md for the contract.

Usage:
  python build.py INPUT.md [--out-dir DIR] [--out-name STEM]
                          [--preset technical|editorial|minimal]
                          [--lang CODE] [--dir ltr|rtl]
                          [--custom-css FILE] [--source-file SOURCE.md]
                          [--json]

Exit codes: 0 = written, 1 = content/input error, 2 = unreadable/usage error.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from urllib.parse import quote, unquote

SKILL_DIR = Path(__file__).resolve().parents[1]
ASSETS_DIR = SKILL_DIR / "assets"
RTL_LANGS = {"ar", "he", "fa", "ur", "yi", "ps", "sd", "ug", "dv", "ckb"}
PRESETS = ("technical", "editorial", "minimal")

# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------


def esc_text(value: str) -> str:
    """Escape normal text after decoding entity references."""
    return html.escape(html.unescape(str(value)), quote=False)


def esc_attr(value: str) -> str:
    return html.escape(str(value), quote=True)


def esc_code(value: str) -> str:
    """Escape code content verbatim (entities stay literal)."""
    return html.escape(str(value), quote=False)


def safe_copy(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "item"


def attr(id_value: str) -> str:
    return esc_attr(id_value)


# ---------------------------------------------------------------------------
# Front matter
# ---------------------------------------------------------------------------


def parse_front_matter(text: str):
    """Strip leading YAML front matter; parse scalar title/language/description."""
    warnings = []
    meta = {}
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        end = None
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                end = i
                break
        if end is not None:
            for raw in lines[1:end]:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*)$", raw)
                if not m:
                    warnings.append(f"front matter line ignored: {raw.strip()[:60]}")
                    continue
                key, val = m.group(1), m.group(2).strip()
                if len(val) >= 2 and val[0] in ('"', "'") and val[-1] == val[0]:
                    val = val[1:-1]
                if key in ("title", "language", "description"):
                    meta[key] = val
                else:
                    warnings.append(f"front matter key ignored: {key}")
            body = "\n".join(lines[end + 1 :])
            if text.endswith("\n"):
                body += "\n"
            return meta, body, warnings
    return meta, text, warnings


# ---------------------------------------------------------------------------
# Block parsing
# ---------------------------------------------------------------------------

FENCE_RE = re.compile(r"^( {0,3})(`{3,}|~{3,})[ \t]*([^\s`]*)[ \t]*(.*)$")
ATX_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*#*[ \t]*$")
HR_RE = re.compile(r"^ {0,3}((\*[ \t]*){3,}|(-[ \t]*){3,}|(_[ \t]*){3,})$")
LIST_RE = re.compile(r"^( {0,3})([-+*]|\d{1,9}[.)])([ \t]+)(.*)$")
FOOTDEF_RE = re.compile(r"^ {0,3}\[\^([^\]]+)\]:[ \t]*(.*)$")
REFDEF_RE = re.compile(r"^ {0,3}\[([^\]]+)\]:[ \t]*(\S+)(?:[ \t]+[\"'(](.*)[\"')])?[ \t]*$")
HTML_START_RE = re.compile(r"^ {0,3}<(?:!--|![A-Za-z]|/?[A-Za-z][A-Za-z0-9-]*(?:[\s/>]))")
TABLE_DELIM_RE = re.compile(r"^:?-{3,}:?$")


def is_blank(line: str) -> bool:
    return not line.strip()


def split_table_row(line: str):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells = []
    cur = []
    i = 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if s[i] == "|":
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(s[i])
        i += 1
    cells.append("".join(cur).strip())
    return cells


def is_table_delimiter(line: str) -> bool:
    if "|" not in line:
        return False
    cells = split_table_row(line)
    return bool(cells) and all(TABLE_DELIM_RE.match(c.replace(" ", "")) for c in cells)


def add_explicit_anchor(block) -> None:
    """Support an optional trailing explicit heading anchor: `## Title {#my-id}`."""
    m = re.search(r"[ \t]*\{#([^}\s]+)\}[ \t]*$", block.get("text", ""))
    if m:
        block["anchor"] = m.group(1)
        block["text"] = block["text"][: m.start()].rstrip()


def parse_blocks(lines, ctx, depth=0):
    """Parse Markdown lines into a simple block tree."""
    blocks = []
    i = 0
    n = len(lines)

    def starts_block(line: str) -> bool:
        s = line.lstrip()
        if not s:
            return True
        if FENCE_RE.match(line) or ATX_RE.match(line) or HR_RE.match(line):
            return True
        if re.match(r"^ {0,3}>", line):
            return True
        if LIST_RE.match(line):
            return True
        if FOOTDEF_RE.match(line) or REFDEF_RE.match(line):
            return True
        if HTML_START_RE.match(line):
            return True
        return False

    while i < n:
        line = lines[i]
        if is_blank(line):
            i += 1
            continue

        # Fenced code / special fence
        m = FENCE_RE.match(line)
        if m:
            indent = len(m.group(1))
            marker = m.group(2)
            info = (m.group(3) + m.group(4)).strip()
            i += 1
            content = []
            while i < n:
                close = re.match(r"^ {0,3}" + re.escape(marker[0]) + "{" + str(len(marker)) + r",}[ \t]*$", lines[i])
                if close:
                    i += 1
                    break
                raw = lines[i]
                if indent:
                    raw = raw[indent:] if raw.startswith(" " * indent) else raw.lstrip(" ")
                content.append(raw)
                i += 1
            lang = re.split(r"[\s{]", info, maxsplit=1)[0].lower() if info else ""
            block = {"type": "code", "lang": lang, "info": info, "text": "\n".join(content)}
            if lang == "chart":
                block["type"] = "chart"
            elif lang in ("mermaid", "plantuml", "dot", "graphviz", "d2"):
                block["type"] = "diagram"
            elif lang == "math":
                block["type"] = "math"
            blocks.append(block)
            continue

        # Indented code (4 spaces)
        if line.startswith("    ") and not starts_block(line[4:] if len(line) > 4 else ""):
            code_lines = []
            while i < n:
                if lines[i].startswith("    "):
                    code_lines.append(lines[i][4:])
                    i += 1
                elif is_blank(lines[i]):
                    code_lines.append("")
                    i += 1
                else:
                    break
            while code_lines and code_lines[-1] == "":
                code_lines.pop()
            blocks.append({"type": "code", "lang": "", "info": "", "text": "\n".join(code_lines)})
            continue

        # ATX heading
        m = ATX_RE.match(line)
        if m:
            text = (m.group(2) or "").strip()
            block = {"type": "heading", "level": len(m.group(1)), "text": text}
            add_explicit_anchor(block)
            blocks.append(block)
            i += 1
            continue

        # Setext heading
        if i + 1 < n and not is_blank(line) and re.match(r"^ {0,3}(=+|-+)[ \t]*$", lines[i + 1]) and "|" not in line:
            level = 1 if lines[i + 1].strip().startswith("=") else 2
            block = {"type": "heading", "level": level, "text": line.strip()}
            add_explicit_anchor(block)
            blocks.append(block)
            i += 2
            continue

        # Footnote definition
        m = FOOTDEF_RE.match(line)
        if m:
            label = m.group(1).strip()
            content_lines = [m.group(2)]
            i += 1
            while i < n:
                if is_blank(lines[i]):
                    # include blank only if a following line is indented
                    if i + 1 < n and (lines[i + 1].startswith("    ") or lines[i + 1].startswith("\t")):
                        content_lines.append("")
                        i += 1
                        continue
                    break
                if lines[i].startswith("    ") or lines[i].startswith("\t"):
                    content_lines.append(lines[i][4:] if lines[i].startswith("    ") else lines[i][1:])
                    i += 1
                    continue
                break
            child = parse_blocks(content_lines, ctx, depth + 1)
            if label in ctx["footnotes"]:
                ctx["warnings"].append(f"duplicate footnote definition: {label}")
            else:
                ctx["footnotes"][label] = child
                ctx["footnote_order"].append(label)
            continue

        # Reference link definition
        m = REFDEF_RE.match(line)
        if m and not m.group(2).startswith("#"):
            label = m.group(1).strip().lower()
            ctx["refs"][label] = (m.group(2).strip("<>"), (m.group(3) or "").strip())
            i += 1
            continue

        # Thematic break
        if HR_RE.match(line):
            blocks.append({"type": "hr"})
            i += 1
            continue

        # Blockquote
        if re.match(r"^ {0,3}>", line):
            quote_lines = []
            while i < n and re.match(r"^ {0,3}>", lines[i]):
                q = re.sub(r"^ {0,3}> ?", "", lines[i])
                quote_lines.append(q)
                i += 1
            blocks.append({"type": "blockquote", "blocks": parse_blocks(quote_lines, ctx, depth + 1)})
            continue

        # List
        lm = LIST_RE.match(line)
        if lm:
            ordered = lm.group(2)[0].isdigit()
            start = int(re.match(r"\d+", lm.group(2)).group(0)) if ordered else 1
            items = []
            while i < n:
                lm = LIST_RE.match(lines[i])
                if not lm:
                    break
                if lm.group(2)[0].isdigit() != ordered:
                    break
                lead = len(lm.group(1))
                marker = lm.group(2)
                after = len(lm.group(3))
                first = lm.group(4)
                content_indent = lead + len(marker) + after
                item_lines = [first]
                i += 1
                while i < n:
                    nxt = lines[i]
                    if is_blank(nxt):
                        # keep blank if next non-blank line is indented continuation
                        j = i + 1
                        while j < n and is_blank(lines[j]):
                            j += 1
                        if j < n and (len(lines[j]) - len(lines[j].lstrip(" "))) >= max(2, lead + 2):
                            item_lines.append("")
                            i += 1
                            continue
                        break
                    if LIST_RE.match(nxt) and (len(nxt) - len(nxt.lstrip(" "))) <= lead + 1:
                        break
                    indent_n = len(nxt) - len(nxt.lstrip(" "))
                    has_marker = bool(LIST_RE.match(nxt))
                    if indent_n >= max(2, content_indent - 1) or (has_marker and indent_n > lead):
                        cut = min(indent_n, content_indent) if indent_n >= content_indent else min(indent_n, max(1, lead + 2))
                        item_lines.append(nxt[cut:])
                        i += 1
                        continue
                    break
                task = None
                if item_lines:
                    tm = re.match(r"^\[([ xX])\][ \t]+(.*)$", item_lines[0])
                    if tm:
                        task = tm.group(1).lower() == "x"
                        item_lines[0] = tm.group(2)
                child = parse_blocks(item_lines, ctx, depth + 1)
                items.append({"blocks": child, "task": task})
                # blank lines between items of same list
                j = i
                while j < n and is_blank(lines[j]):
                    j += 1
                if j < n and LIST_RE.match(lines[j]) and (LIST_RE.match(lines[j]).group(2)[0].isdigit() == ordered):
                    i = j
                    continue
                break
            blocks.append({"type": "list", "ordered": ordered, "start": start, "items": items})
            continue

        # Table
        if "|" in line and i + 1 < n and is_table_delimiter(lines[i + 1]):
            header = split_table_row(line)
            aligns = []
            for c in split_table_row(lines[i + 1]):
                c = c.replace(" ", "")
                if c.startswith(":") and c.endswith(":"):
                    aligns.append("center")
                elif c.endswith(":"):
                    aligns.append("right")
                elif c.startswith(":"):
                    aligns.append("left")
                else:
                    aligns.append("")
            rows = []
            i += 2
            while i < n and not is_blank(lines[i]) and "|" in lines[i] and not starts_block(lines[i]):
                cells = split_table_row(lines[i])
                cells = (cells + [""] * len(header))[: len(header)]
                rows.append(cells)
                i += 1
            blocks.append({"type": "table", "header": header, "aligns": aligns, "rows": rows})
            continue

        # Display math blocks
        stripped = line.strip()
        if stripped == "$$":
            i += 1
            math_lines = []
            while i < n and lines[i].strip() != "$$":
                math_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            blocks.append({"type": "math", "text": "\n".join(math_lines)})
            continue
        if stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4:
            blocks.append({"type": "math", "text": stripped[2:-2]})
            i += 1
            continue

        # Raw HTML block
        if HTML_START_RE.match(line):
            html_lines = []
            while i < n and not is_blank(lines[i]):
                html_lines.append(lines[i])
                i += 1
            blocks.append({"type": "raw_html", "text": "\n".join(html_lines)})
            continue

        # TOC marker
        if stripped in ("[TOC]", "[[TOC]]", "<!-- TOC -->"):
            ctx["toc_requested"] = True
            blocks.append({"type": "toc_marker"})
            i += 1
            continue

        # Paragraph
        para_lines = [line.strip()]
        i += 1
        while i < n and not is_blank(lines[i]) and not starts_block(lines[i]):
            if "|" in lines[i] and i + 1 < n and is_table_delimiter(lines[i + 1]):
                break
            if i + 1 < n and re.match(r"^ {0,3}(=+|-+)[ \t]*$", lines[i + 1]) and "|" not in lines[i]:
                break
            para_lines.append(lines[i].strip())
            i += 1
        text = "\n".join(para_lines)
        if text.strip() in ("[TOC]", "[[TOC]]"):
            ctx["toc_requested"] = True
            blocks.append({"type": "toc_marker"})
        else:
            blocks.append({"type": "paragraph", "text": text})
    return blocks


# ---------------------------------------------------------------------------
# Inline parsing
# ---------------------------------------------------------------------------

ESCAPABLE = set("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
# Bidi isolation for RTL prose: maximal Latin/number runs (including signs,
# thousands separators, %, ranges, multi-word Latin names and Latin-only
# quotations) go into ONE <bdi dir="ltr"> each; splitting a run into several
# isolates makes RTL browsers reverse the words/amounts.
LTR_ATTACHED_OPENERS = set("\"'([{$€£¥#@+-−±")
LTR_CONNECTORS = set(" \t.,:;/@#%+-–—−_=()[]{}'\"$&*<>?|~^\\€£¥→←↔…≈×·°≤≥÷±")


def _is_ltr_core(ch: str) -> bool:
    if "0" <= ch <= "9":
        return True
    if ch.isalpha():
        try:
            return "LATIN" in unicodedata.name(ch)
        except ValueError:
            return False
    return False
AUTOLINK_RE = re.compile(r"^<([A-Za-z][A-Za-z0-9+.-]{1,31}:[^ <>]*)>")
EMAIL_AUTOLINK_RE = re.compile(r"^<([A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)>")
BARE_URL_RE = re.compile(r"^(https?://[^\s<>]+|www\.[^\s<>]+)")
BARE_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
HTML_TAG_RE = re.compile(r"^<!--.*?-->|^</?[A-Za-z][^>]*>|^<![^>]*>", re.S)
FOOTREF_RE = re.compile(r"^\[\^([^\]\s]+)\]")


def plain_inline(text: str) -> str:
    """Strip common inline Markdown to plain text for slugs/titles."""
    s = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\[[^\]]*\]", r"\1", s)
    s = re.sub(r"`+([^`]*)`+", r"\1", s)
    s = re.sub(r"(\*\*|__)(.*?)\1", r"\2", s)
    s = re.sub(r"(\*|_)(.*?)\1", r"\2", s)
    s = re.sub(r"~~(.*?)~~", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\\(.)", r"\1", s)
    return html.unescape(s).strip()


def slugify(text: str) -> str:
    s = unicodedata.normalize("NFKC", text).strip().lower()
    out = []
    dash = False
    for ch in s:
        if ch.isalnum():
            out.append(ch)
            dash = False
        elif ch in "-_":
            if not dash:
                out.append("-")
                dash = True
        elif ch.isspace():
            if not dash:
                out.append("-")
                dash = True
        else:
            if not dash and out:
                out.append("-")
                dash = True
    slug = "".join(out).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug


ARABIC_INDIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def localize_digits(text: str, ctx) -> str:
    if ctx.get("digits") == "arabic-indic":
        return text.translate(ARABIC_INDIC_DIGITS)
    return text


def bidi_prefix(text: str, rtl: bool) -> str:
    """Leading RLM isolate for RTL titles/attributes that begin with Latin/numeric text."""
    if not rtl or not text:
        return text
    first = next((ch for ch in text if not ch.isspace()), "")
    if first and (first.isascii() and (first.isalnum() or first in "([<!")):
        return "\u200f" + text
    return text


def find_inline_math_end(text: str, start: int) -> int:
    """Return the index of a closing '$' for inline math at text[start] == '$', or -1.

    Uses the usual dollar-math flanking rules so currency is not mistaken for
    math: no whitespace after the opening '$', no whitespace before the closing
    '$', the closing '$' must not be followed by a digit, the span stays on one
    line, and an opening '$' directly after a letter/digit (e.g. R$9.9, US$5)
    never opens math.
    """
    n = len(text)
    if start + 1 >= n:
        return -1
    if text[start + 1] == "$" or text[start + 1].isspace():
        return -1
    if start > 0 and text[start - 1].isalnum():
        return -1
    j = start + 1
    while j < n:
        ch = text[j]
        if ch == "\n":
            return -1
        if ch == "\\":
            j += 2
            continue
        if ch == "$" and j > start + 1 and not text[j - 1].isspace():
            nxt = text[j + 1] if j + 1 < n else ""
            if not nxt.isdigit():
                return j
        j += 1
    return -1


def isolate_rtl_text(raw: str, ctx=None) -> str:
    """Escape text and wrap maximal LTR runs in a single <bdi dir="ltr"> each."""
    if ctx is not None:
        raw = localize_digits(raw, ctx)
    parts = []
    i = 0
    n = len(raw)
    while i < n:
        if not (_is_ltr_core(raw[i]) or raw[i] in LTR_CONNECTORS):
            parts.append(esc_text(raw[i]))
            i += 1
            continue
        j = i
        while j < n and (_is_ltr_core(raw[j]) or raw[j] in LTR_CONNECTORS):
            j += 1
        seg_start = i
        seg = raw[i:j]
        i = j
        cores = [k for k, ch in enumerate(seg) if _is_ltr_core(ch)]
        if not cores:
            parts.append(esc_text(seg))
            continue
        first, last = cores[0], cores[-1]
        start = first
        while start > 0 and seg[start - 1] in LTR_ATTACHED_OPENERS:
            ch = seg[start - 1]
            if ch in "-−":
                abs_prev = seg_start + start - 2
                prev = raw[abs_prev] if abs_prev >= 0 else ""
                # A hyphen/sign glued to a preceding Arabic word ("أواخر-2026")
                # belongs to the RTL context, not to the isolated number.
                if prev and not (prev.isspace() or prev in "\"'([{$€£¥#@+-−"):
                    break
            start -= 1
        end = last + 1
        while end < len(seg) and seg[end] in "%‰\"')]}.+±":
            if seg[end] == "." and not (
                end + 1 < len(seg) and (_is_ltr_core(seg[end + 1]) or seg[end + 1] in "\"')]}")
            ):
                break
            end += 1
        if seg[:start]:
            parts.append(esc_text(seg[:start]))
        parts.append('<bdi dir="ltr">' + esc_text(seg[start:end]) + "</bdi>")
        if seg[end:]:
            parts.append(esc_text(seg[end:]))
    return "".join(parts)


class LinkError(Exception):
    pass


def parse_link_at(text: str, start: int, ctx):
    """Parse a Markdown link/image starting at '['. Returns dict or None."""
    if start >= len(text) or text[start] != "[":
        return None
    depth = 0
    j = start
    while j < len(text):
        ch = text[j]
        if ch == "\\":
            j += 2
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                break
        j += 1
    if j >= len(text) or depth != 0:
        return None
    label = text[start + 1 : j]
    k = j + 1
    if k < len(text) and text[k] == "(":
        # parse destination and optional title
        p = k + 1
        while p < len(text) and text[p] in " \t\n":
            p += 1
        if p < len(text) and text[p] == "<":
            end = text.find(">", p + 1)
            if end == -1:
                return None
            dest = text[p + 1 : end]
            p = end + 1
        else:
            dd = []
            paren = 0
            while p < len(text):
                ch = text[p]
                if ch == "\\" and p + 1 < len(text):
                    dd.append(text[p + 1])
                    p += 2
                    continue
                if ch == "(":
                    paren += 1
                elif ch == ")":
                    if paren == 0:
                        break
                    paren -= 1
                if ch.isspace() and paren == 0:
                    break
                dd.append(ch)
                p += 1
            dest = "".join(dd)
        title = ""
        while p < len(text) and text[p] in " \t\n":
            p += 1
        if p < len(text) and text[p] in ('"', "'", "("):
            q = text[p]
            endq = q if q != "(" else ")"
            close = text.find(endq, p + 1)
            if close != -1:
                title = text[p + 1 : close]
                p = close + 1
        while p < len(text) and text[p] in " \t\n":
            p += 1
        if p >= len(text) or text[p] != ")":
            return None
        return {"label": label, "dest": dest.strip(), "title": title.strip(), "end": p + 1}
    if k < len(text) and text[k] == "[":
        close = text.find("]", k + 1)
        if close != -1:
            ref = text[k + 1 : close].strip().lower() or label.strip().lower()
            if ref in ctx["refs"]:
                d, t = ctx["refs"][ref]
                return {"label": label, "dest": d, "title": t, "end": close + 1}
            return None
    ref = label.strip().lower()
    if ref in ctx["refs"]:
        d, t = ctx["refs"][ref]
        return {"label": label, "dest": d, "title": t, "end": k}
    return None


def is_external(url: str) -> bool:
    return bool(re.match(r"^https?://", url, re.I))


def encode_internal_href(fragment_id: str, ctx) -> str:
    raw = unquote(fragment_id).lstrip("#")
    mapped = ctx["slug_map"].get(raw) or ctx["slug_map"].get(raw.lower())
    target = mapped or raw
    return "#" + quote(target, safe="-_.~")


def clean_url(url: str, ctx):
    """Return a safe URL for an anchor or None to drop the link."""
    u = url.strip()
    if not u:
        return None
    low = u.lower()
    if low.startswith(("javascript:", "vbscript:", "data:text/html", "data:text/css", "data:image/svg")):
        return None
    if low.startswith("#"):
        return encode_internal_href(u, ctx)
    if re.match(r"^[a-z][a-z0-9+.-]*:", low):
        scheme = low.split(":", 1)[0]
        if scheme not in ("http", "https", "mailto"):
            return None
    return u


def render_link(label_md: str, dest: str, title: str, ctx) -> str:
    safe = clean_url(dest, ctx)
    if safe is None:
        return ctx["render_inline"](label_md)
    plain_label = label_md.strip()
    if plain_label == dest.strip() or re.fullmatch(r"(?:https?://|www\.)[^\s<>]+", plain_label, re.I) or re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", plain_label):
        inner = f'<bdi dir="ltr">{esc_text(plain_label)}</bdi>' if ctx["rtl"] else esc_text(plain_label)
    else:
        inner = ctx["render_inline"](label_md)
    title_attr = f' title="{esc_attr(title)}"' if title else ""
    extra = ""
    if is_external(safe):
        extra = ' target="_blank" rel="noopener noreferrer"'
    return f'<a href="{esc_attr(safe)}"{title_attr}{extra}>{inner}</a>'


def render_image(alt_md: str, dest: str, title: str, ctx) -> str:
    alt = plain_inline(alt_md) or Path(dest).stem or "image"
    alt_attr = esc_attr(alt)
    title_attr = f' title="{esc_attr(title)}"' if title else ""
    src = dest.strip()
    if src.lower().startswith("data:image/"):
        return f'<img src="{esc_attr(src)}" alt="{alt_attr}"{title_attr}>'
    if re.match(r"^(https?:)?//", src, re.I):
        ctx["warnings"].append(f"remote image not embedded (offline): {src}")
        return f'<span class="{ctx["cls"]("img-missing")}" role="note">{unverified_en(ctx, "Image not embedded")}: {esc_text(alt)}</span>'
    source_path = ctx.get("source_path")
    base = source_path.parent if source_path else Path.cwd()
    candidate = (base / src).resolve() if not Path(src).is_absolute() else Path(src)
    if candidate.is_file() and candidate.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
        try:
            data = candidate.read_bytes()
        except OSError as exc:
            ctx["warnings"].append(f"image unreadable: {src}: {exc}")
            return f'<span class="{ctx["cls"]("img-missing")}" role="note">{esc_text(alt)}</span>'
        mime = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".webp": "image/webp",
        }[candidate.suffix.lower()]
        b64 = base64.b64encode(data).decode("ascii")
        ctx["warnings"].append(f"embedded image {src} ({len(data)} bytes)")
        return f'<img src="data:{mime};base64,{b64}" alt="{alt_attr}"{title_attr}>'
    ctx["warnings"].append(f"image not found or unsupported (not embedded): {src}")
    return f'<span class="{ctx["cls"]("img-missing")}" role="note">{esc_text(alt)}</span>'


def render_inline(text: str, ctx) -> str:
    out = []
    buf = []
    i = 0
    n = len(text)

    def flush():
        if buf:
            chunk = "".join(buf)
            buf.clear()
            if ctx["rtl"]:
                out.append(isolate_rtl_text(chunk, ctx))
            else:
                out.append(esc_text(localize_digits(chunk, ctx)))

    while i < n:
        ch = text[i]

        if ch == "\n":
            hard = False
            if len(buf) >= 2 and buf[-1] == " " and buf[-2] == " ":
                del buf[-2:]
                hard = True
            elif buf and buf[-1] == "\\":
                buf.pop()
                hard = True
            else:
                raw = "".join(buf)
                if raw.endswith("  "):
                    buf[:] = list(raw[:-2])
                    hard = True
                elif raw.endswith("\\"):
                    buf[:] = list(raw[:-1])
                    hard = True
            flush()
            out.append("<br>\n" if hard else "\n")
            i += 1
            continue

        if ch == "\\" and i + 1 < n:
            nxt = text[i + 1]
            if nxt == "\n":
                flush()
                out.append("<br>\n")
                i += 2
                continue
            if nxt in ESCAPABLE:
                buf.append(nxt)
                i += 2
                continue

        if ch == "`":
            run = 1
            while i + run < n and text[i + run] == "`":
                run += 1
            ticks = "`" * run
            j = text.find(ticks, i + run)
            if j != -1:
                inner = text[i + run : j].replace("\n", " ")
                if len(inner) >= 2 and inner[0] == " " and inner[-1] == " " and inner.strip(" ") != "":
                    inner = inner[1:-1]
                flush()
                out.append(f'<code dir="ltr">{esc_code(inner)}</code>')
                i = j + run
                continue
            buf.append(ticks)
            i += run
            continue

        if ch == "!" and i + 1 < n and text[i + 1] == "[":
            parsed = parse_link_at(text, i + 1, ctx)
            if parsed:
                flush()
                out.append(render_image(parsed["label"], parsed["dest"], parsed["title"], ctx))
                i = parsed["end"]
                continue

        if ch == "[":
            fm = FOOTREF_RE.match(text[i:])
            if fm and fm.group(1) in ctx["fn_map"]:
                flush()
                info = ctx["fn_map"][fm.group(1)]
                ref_id = alloc_id(ctx, f"fnref-{info['safe']}")
                info["backrefs"].append(ref_id)
                href = "#" + quote(info["id"], safe="-_.~")
                out.append(
                    f'<sup class="{ctx["cls"]("fnref")}"><a href="{esc_attr(href)}" id="{attr(ref_id)}" role="doc-noteref">{info["num"]}</a></sup>'
                )
                i += fm.end()
                continue
            parsed = parse_link_at(text, i, ctx)
            if parsed:
                flush()
                out.append(render_link(parsed["label"], parsed["dest"], parsed["title"], ctx))
                i = parsed["end"]
                continue
            buf.append(ch)
            i += 1
            continue

        if ch == "<":
            am = AUTOLINK_RE.match(text[i:])
            em = EMAIL_AUTOLINK_RE.match(text[i:])
            if am:
                url = am.group(1)
                flush()
                out.append(render_link(url, url, "", ctx))
                i += am.end()
                continue
            if em:
                email = em.group(1)
                flush()
                out.append(render_link(email, "mailto:" + email, "", ctx))
                i += em.end()
                continue
            hm = HTML_TAG_RE.match(text[i:])
            if hm:
                raw = hm.group(0)
                flush()
                out.append(sanitize_raw_inline(raw, ctx))
                i += hm.end()
                continue
            buf.append(ch)
            i += 1
            continue

        if ch == "$":
            j = find_inline_math_end(text, i)
            if j != -1:
                flush()
                if not ctx["math_note_emitted"]:
                    out.append(math_note(ctx))
                    ctx["math_note_emitted"] = True
                ctx["math_used"] = True
                out.append(f'<code class="{ctx["cls"]("math")} {ctx["cls"]("math-fallback")}" dir="ltr">{esc_code(text[i + 1 : j])}</code>')
                i = j + 1
                continue
            buf.append(ch)
            i += 1
            continue

        if ch == "~" and i + 1 < n and text[i + 1] == "~":
            j = text.find("~~", i + 2)
            if j != -1 and j > i + 2:
                flush()
                out.append("<del>" + render_inline(text[i + 2 : j], ctx) + "</del>")
                i = j + 2
                continue

        if ch in ("*", "_"):
            strong = text.startswith(ch * 2, i)
            delim = ch * 2 if strong else ch
            if ch == "_" and not strong and i > 0 and text[i - 1].isalnum():
                buf.append(ch)
                i += 1
                continue
            j = i + len(delim)
            found = -1
            while j < n:
                if text.startswith(delim, j):
                    if strong or (not text[j - 1].isspace()):
                        found = j
                        break
                if text[j] == "\\":
                    j += 2
                    continue
                j += 1
            if found != -1 and found > i + len(delim):
                inner = text[i + len(delim) : found]
                if not inner[0].isspace() and not inner[-1].isspace():
                    flush()
                    tag = "strong" if strong else "em"
                    out.append(f"<{tag}>" + render_inline(inner, ctx) + f"</{tag}>")
                    i = found + len(delim)
                    continue
            if strong:
                buf.append(delim)
                i += 2
                continue

        if ch in ("h", "w"):
            bm = BARE_URL_RE.match(text[i:]) if not (i > 0 and (text[i - 1].isalnum() or text[i - 1] == "/")) else None
            if bm:
                raw = bm.group(1)
                while raw and raw[-1] in ".,;:!?'\"":
                    raw = raw[:-1]
                while raw.endswith(")") and raw.count("(") < raw.count(")"):
                    raw = raw[:-1]
                if raw:
                    url = raw if raw.startswith("http") else "https://" + raw
                    flush()
                    label_html = f'<bdi dir="ltr">{esc_text(raw)}</bdi>' if ctx["rtl"] else esc_text(raw)
                    out.append(f'<a href="{esc_attr(url)}" target="_blank" rel="noopener noreferrer">{label_html}</a>')
                    i += len(raw)
                    continue
        if ch.isalnum() or ch in "._%+-":
            if i == 0 or not (text[i - 1].isalnum() or text[i - 1] in "._%+-"):
                em = BARE_EMAIL_RE.match(text[i:])
                if em:
                    email = em.group(0)
                    flush()
                    out.append(render_link(email, "mailto:" + email, "", ctx))
                    i += len(email)
                    continue

        buf.append(ch)
        i += 1

    flush()
    return "".join(out)


# ---------------------------------------------------------------------------
# Sanitisation and raw HTML
# ---------------------------------------------------------------------------


def probe_sanitizer():
    """Return the local node executable when DOMPurify + jsdom are already installed."""
    node = shutil.which("node")
    if not node:
        return None
    try:
        cp = subprocess.run(
            [node, "-e", "require.resolve('dompurify'); require.resolve('jsdom')"],
            capture_output=True,
            timeout=5,
        )
    except Exception:
        return None
    return node if cp.returncode == 0 else None


def sanitize_with_dompurify(node_path: str, raw: str) -> str:
    script = (
        "const fs=require('fs');"
        "const {JSDOM}=require('jsdom');"
        "const createDOMPurify=require('dompurify');"
        "const window=new JSDOM('').window;"
        "const DOMPurify=createDOMPurify(window);"
        "const input=fs.readFileSync(0,'utf8');"
        "const clean=DOMPurify.sanitize(input,{ALLOWED_TAGS:['p','br','strong','em','del','code','pre','blockquote','ul','ol','li','table','thead','tbody','tr','th','td','a','span','sub','sup','kbd','hr','details','summary'],ALLOWED_ATTR:['href','title','dir','lang','scope','colspan','rowspan'],ALLOW_DATA_ATTR:false,ALLOWED_URI_REGEXP:/^(?:https?|mailto|#|\\/|\\.)/i});"
        "process.stdout.write(clean);"
    )
    try:
        cp = subprocess.run(
            [node_path, "-e", script],
            input=raw.encode("utf-8"),
            capture_output=True,
            timeout=10,
        )
    except Exception:
        return esc_text(raw)
    if cp.returncode != 0:
        return esc_text(raw)
    return cp.stdout.decode("utf-8", "replace")


def sanitize_raw_inline(raw: str, ctx) -> str:
    if ctx.get("sanitizer"):
        return sanitize_with_dompurify(ctx["sanitizer"], raw)
    return esc_text(raw)


def sanitize_raw_block(raw: str, ctx) -> str:
    if ctx.get("sanitizer"):
        clean = sanitize_with_dompurify(ctx["sanitizer"], raw)
        return f'<div class="{ctx["cls"]("raw-html")}">{clean}</div>'
    return f'<pre class="{ctx["cls"]("raw-html")}" dir="ltr"><code dir="ltr">{esc_code(raw)}</code></pre>'


# ---------------------------------------------------------------------------
# UI strings (Arabic sourced only where verified)
# ---------------------------------------------------------------------------

SOURCED_AR = {
    "skip": "الانتقال إلى المحتوى الرئيسي",
    "copy": "نسخ",
    "dark_mode": "الوضع الداكن",
    "light_mode": "الوضع الفاتح",
    "next": "التالي",
    "skip_short": "تخطي",
    "back": "رجوع",
    "close": "إغلاق",
    "cancel": "إلغاء",
}

EN_UI = {
    "skip": "Skip to main content",
    "copy": "Copy",
    "dark_mode": "Dark mode",
    "light_mode": "Light mode",
    "next": "Next",
    "back": "Back",
    "close": "Close",
    "cancel": "Cancel",
    "skip_short": "Skip",
    "contents": "Contents",
    "footnotes": "Footnotes",
    "table": "Table",
    "note": "Note",
    "diagram": "Diagram",
    "source": "Source",
    "data_table": "Data table",
    "agent_visual": "Agent-generated visual",
    "back_to_ref": "Back to reference",
    "math_note": "Math renderer unavailable; showing TeX source.",
    "image_not_embedded": "Image not embedded",
    "copy_done": "Copied",
    "page_tools": "Page tools",
    "done": "Done",
    "not_done": "Not done",
    "category": "Category",
    "label": "Label",
    "value": "Value",
    "low": "Low",
    "high": "High",
    "diagram_unavailable": "Diagram renderer unavailable; showing source and summary.",
    "diagram_failed": "Diagram renderer failed or timed out; showing source and summary.",
    "raw_html": "Raw HTML (escaped)",
}


def ui_text(ctx, key: str) -> str:
    """Visible UI string: sourced Arabic or flagged English fallback."""
    style = ctx["lang"].lower()
    if style.startswith("ar") and key in SOURCED_AR:
        return SOURCED_AR[key]
    return EN_UI[key]


def unverified_en(ctx, text: str) -> str:
    """Render a UI string that has no sourced Arabic translation."""
    if ctx["lang"].lower().startswith("ar"):
        return (
            f'<span lang="en" data-mdoc-unverified-ui="true">{esc_text(text)}</span>'
            f'<!-- unverified UI string — needs Arabic human review: {esc_text(text)} -->'
        )
    return esc_text(text)


def ui_html(ctx, key: str) -> str:
    style = ctx["lang"].lower()
    if style.startswith("ar") and key in SOURCED_AR:
        return esc_text(SOURCED_AR[key])
    return unverified_en(ctx, EN_UI[key])


def ui_attr(ctx, key: str):
    """Return (aria-label text, preceding comment HTML) for label-like UI strings."""
    if ctx["lang"].lower().startswith("ar") and key not in SOURCED_AR:
        return EN_UI[key], f'<!-- unverified UI string — needs Arabic human review: {esc_text(EN_UI[key])} -->'
    return ui_text(ctx, key), ""


def math_note(ctx) -> str:
    return f'<span class="{ctx["cls"]("math-note")}" role="note">{unverified_en(ctx, EN_UI["math_note"])}</span>'


# ---------------------------------------------------------------------------
# IDs and slugs
# ---------------------------------------------------------------------------


def alloc_id(ctx, base: str) -> str:
    prefix = f"mdoc-{ctx['hash']}-"
    candidate = prefix + safe_copy(base)
    used = ctx["used_ids"]
    if candidate not in used:
        used.add(candidate)
        return candidate
    k = 2
    while f"{candidate}-{k}" in used:
        k += 1
    final = f"{candidate}-{k}"
    used.add(final)
    return final


def assign_heading_ids(headings, ctx):
    bases = []
    for h in headings:
        if h.get("anchor"):
            base = slugify(h["anchor"]) or h["anchor"]
        else:
            base = slugify(plain_inline(h["text"]))
        bases.append(base or "")
    reserved = {b for b in bases if b}
    used_slugs = set()
    for idx, h in enumerate(headings):
        base = bases[idx] or f"section-{idx + 1}"
        if base not in used_slugs:
            chosen = base
        else:
            k = 2
            while f"{base}-{k}" in used_slugs or f"{base}-{k}" in reserved:
                k += 1
            chosen = f"{base}-{k}"
        used_slugs.add(chosen)
        hid = f"mdoc-{ctx['hash']}-{chosen}"
        while hid in ctx["used_ids"]:
            chosen += "-x"
            hid = f"mdoc-{ctx['hash']}-{chosen}"
        ctx["used_ids"].add(hid)
        h["id"] = hid
        ctx["slug_map"].setdefault(base, hid)
        ctx["slug_map"].setdefault(chosen, hid)
        if h.get("anchor"):
            ctx["slug_map"].setdefault(h["anchor"], hid)
            ctx["slug_map"].setdefault(h["anchor"].lower(), hid)
        for name in (plain_inline(h["text"]).lower(), plain_inline(h["text"])):
            ctx["slug_map"].setdefault(name, hid)


def iter_headings(blocks):
    for b in blocks:
        if b.get("type") == "heading":
            yield b
        elif b.get("type") == "blockquote":
            yield from iter_headings(b.get("blocks", []))
        elif b.get("type") == "list":
            for item in b.get("items", []):
                yield from iter_headings(item.get("blocks", []))


def excerpt_plain(text: str, limit: int = 160) -> str:
    p = plain_inline(text)
    p = re.sub(r"\s+", " ", p).strip()
    if len(p) <= limit:
        return p
    return p[: limit - 1].rstrip() + "…"


# ---------------------------------------------------------------------------
# Tool probes (read-only; never installs)
# ---------------------------------------------------------------------------


def probe_node_ok(min_major: int = 20):
    node = shutil.which("node")
    if not node:
        return None
    try:
        cp = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=5)
        m = re.match(r"v?(\d+)", cp.stdout.strip())
        if cp.returncode == 0 and m and int(m.group(1)) >= min_major:
            return node
    except Exception:
        pass
    return None


def probe_mermaid():
    """Return (command, version) when local mermaid >=13 and node >=20 are available."""
    node = probe_node_ok(20)
    if not node:
        return None, "node>=20 or mermaid not available"
    exe = shutil.which("mermaid")
    if not exe:
        # also check local node module without installing anything
        try:
            cp = subprocess.run(
                [node, "-e", "const p=require('mermaid/package.json');process.stdout.write(p.version)"],
                capture_output=True,
                text=True,
                timeout=5,
            )
        except Exception:
            cp = None
        if not cp or cp.returncode != 0:
            return None, "mermaid>=13 not installed locally"
        m = re.match(r"(\d+)", cp.stdout.strip())
        if not m or int(m.group(1)) < 13:
            return None, "mermaid version <13"
        return None, "mermaid package present but no local CLI entry"
    try:
        cp = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=5)
        m = re.search(r"(\d+)\.(\d+)\.(\d+)", cp.stdout + cp.stderr)
        if not m or int(m.group(1)) < 13:
            return None, "mermaid CLI version <13"
        return (exe, cp.stdout.strip() or m.group(0)), None
    except Exception:
        return None, "mermaid CLI probe failed"


def probe_tool(name: str, version_args=None):
    exe = shutil.which(name)
    if not exe:
        return None, f"{name} not installed"
    version = ""
    try:
        cp = subprocess.run([exe] + (version_args or ["--version"]), capture_output=True, text=True, timeout=5)
        version = (cp.stdout or cp.stderr).strip().splitlines()[0][:80] if (cp.stdout or cp.stderr) else ""
    except Exception:
        pass
    return exe, version or None


def probe_plantuml():
    java = shutil.which("java")
    if java:
        exe = shutil.which("plantuml")
        if exe:
            return [exe, "-tsvg", "-pipe"], "local plantuml wrapper"
        for candidate in (
            Path.cwd() / "plantuml.jar",
            SKILL_DIR / "plantuml.jar",
            SKILL_DIR / "assets" / "plantuml.jar",
        ):
            if candidate.is_file():
                return (
                    [java, "-DPLANTUML_SECURITY_PROFILE=SANDBOX", "-jar", str(candidate), "-tsvg", "-pipe"],
                    "local plantuml jar",
                )
    return None, "plantuml (java + jar) not installed"


def sanitize_svg(svg: str, ctx) -> str:
    """Strip active content/external references, namespace IDs, and mark text direction."""
    svg = re.sub(r"<script\b.*?</script\s*>", "", svg, flags=re.I | re.S)
    svg = re.sub(r"<style\b.*?</style\s*>", "", svg, flags=re.I | re.S)
    svg = re.sub(r"<foreignObject\b.*?</foreignObject\s*>", "", svg, flags=re.I | re.S)
    svg = re.sub(r"\son[a-zA-Z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", "", svg)

    def keep_safe_ref(m):
        attr_name, quote, value = m.group(1), m.group(2), m.group(3).strip()
        if value.startswith("#"):
            return m.group(0)
        if value.lower().startswith(("data:image/png", "data:image/jpeg", "data:image/gif", "data:image/webp")):
            return m.group(0)
        return ""

    svg = re.sub(r"\s((?:xlink:)?href|src)\s*=\s*([\"'])(.*?)\2", keep_safe_ref, svg, flags=re.I | re.S)
    prefix = f"mdoc-{ctx['hash']}-svg-"
    mapping = {}
    for _, old in re.findall(r"\bid\s*=\s*([\"'])([^\"']+)\1", svg, flags=re.I):
        mapping.setdefault(old, prefix + old)
    final_ids = set(mapping.values())
    for old, new in sorted(mapping.items(), key=lambda kv: -len(kv[0])):
        svg = re.sub(r"(\bid\s*=\s*[\"'])" + re.escape(old) + r"([\"'])", lambda m, new=new: m.group(1) + new + m.group(2), svg)
        svg = svg.replace(f"url(#{old})", f"url(#{new})")
        svg = re.sub(r"((?:xlink:)?href\s*=\s*[\"'])#" + re.escape(old) + r"([\"'])", lambda m, new=new: m.group(1) + "#" + new + m.group(2), svg)

    def remap_id_list(m):
        attr_name, quote, value = m.group(1), m.group(2), m.group(3)
        tokens = []
        for tok in value.split():
            if tok in mapping:
                tokens.append(mapping[tok])
            elif tok in final_ids:
                tokens.append(tok)
        return f"{attr_name}{quote}{' '.join(tokens)}{quote}"

    svg = re.sub(r"\b(aria-labelledby|aria-describedby|aria-controls|for|headers)\s*=\s*([\"'])([^\"']*)\2", remap_id_list, svg, flags=re.I)
    svg = re.sub(r"<text(?![^>]*\bdirection\s*=)", '<text direction="ltr"', svg)
    return svg.strip()


def run_tool(cmd, input_bytes: bytes, timeout: int = 20, max_out: int = 2_000_000, env=None):
    try:
        cp = subprocess.run(cmd, input=input_bytes, capture_output=True, timeout=timeout, env=env)
    except Exception:
        return None
    if cp.returncode != 0 or not cp.stdout or len(cp.stdout) > max_out:
        return None
    return cp.stdout


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------

CHART_TYPES = ("bar", "column", "line", "dot", "pie", "donut", "scatter")


class ChartError(ValueError):
    pass


def parse_chart_block(text: str):
    """Parse a chart fence: JSON object, or header lines + CSV/Markdown table."""
    stripped = text.strip()
    if stripped.startswith("{"):
        try:
            spec = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ChartError(f"invalid chart JSON: {exc}")
        if not isinstance(spec, dict):
            raise ChartError("chart JSON must be an object")
        return spec
    lines = text.splitlines()
    meta = {}
    idx = 0
    key_map = {
        "type": "type",
        "title": "title",
        "subtitle": "subtitle",
        "unit": "unit",
        "source": "source",
        "source-url": "source_url",
        "source-file": "source_file",
        "asof": "asOf",
        "as-of": "asOf",
        "geography": "geography",
        "alt": "alt",
        "longdescription": "longDescription",
        "long-description": "longDescription",
        "transformation": "transformation",
        "stacked": "stacked",
        "horizontal": "horizontal",
        "generatedbyagent": "generatedByAgent",
        "generated-by-agent": "generatedByAgent",
    }
    def source_dict():
        cur = meta.get("source")
        if isinstance(cur, dict):
            return cur
        d = {"name": cur} if isinstance(cur, str) and cur else {}
        meta["source"] = d
        return d

    while idx < len(lines):
        line = lines[idx].strip()
        if not line:
            idx += 1
            continue
        if line in ("---", "----"):
            idx += 1
            break
        m = re.match(r"^([A-Za-z][A-Za-z0-9-]*)\s*:\s*(.*)$", line)
        if not m:
            break
        key = key_map.get(m.group(1).lower())
        val = m.group(2).strip()
        if key in ("stacked", "horizontal", "generatedByAgent"):
            meta[key] = val.lower() in ("true", "yes", "1")
        elif key == "source_url":
            source_dict()["url"] = val
        elif key == "source_file":
            source_dict()["file"] = val
        elif key in ("asOf", "geography"):
            source_dict()[key] = val
        elif key:
            meta[key] = val
        idx += 1
    rest = [l for l in lines[idx:] if l.strip()]
    if not rest:
        raise ChartError("chart block has no data table after metadata")
    # Markdown table vs CSV
    if rest[0].lstrip().startswith("|"):
        def cellsof(line):
            return [c.strip() for c in line.strip().strip("|").split("|")]
        header = cellsof(rest[0])
        body = rest[2:] if len(rest) > 1 and set(rest[1].replace("|", "").replace(":", "").replace("-", "").replace(" ", "")) == set() else rest[1:]
        rows = [cellsof(l) for l in body]
    else:
        reader = list(csv.reader(rest))
        header = [c.strip() for c in reader[0]]
        rows = [[c.strip() for c in r] for r in reader[1:] if any(c.strip() for c in r)]
    if len(header) < 2:
        raise ChartError("chart table needs a category column and at least one series column")
    series_names = header[1:]
    categories = []
    series_vals = {name: [] for name in series_names}
    for row in rows:
        if not row or not row[0] and all(not c for c in row[1:]):
            continue
        categories.append(row[0])
        for si, name in enumerate(series_names):
            raw = row[si + 1] if si + 1 < len(row) else ""
            series_vals[name].append(parse_number_cell(raw))
    meta["categories"] = categories
    meta["series"] = [{"name": n, "values": series_vals[n]} for n in series_names]
    return meta


def parse_number_cell(raw: str):
    if raw is None:
        return None
    s = str(raw).strip().replace(",", "")
    if s == "" or s.lower() in ("null", "none", "na", "n/a", "—", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        raise ChartError(f"invalid numeric chart cell: {raw!r}")


def fmt_num(v):
    if v is None:
        return "—"
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def validate_chart_spec(spec):
    t = spec.get("type")
    if t not in CHART_TYPES:
        raise ChartError(f"unsupported chart type: {t!r}")
    for key in ("title", "subtitle", "unit", "alt", "longDescription"):
        if not isinstance(spec.get(key), str) or not spec[key].strip():
            raise ChartError(f"chart is missing required field: {key}")
    source = spec.get("source")
    if isinstance(source, str):
        source = {"name": source}
    if not isinstance(source, dict) or not str(source.get("name", "")).strip():
        raise ChartError("chart is missing required source.name")
    for key in ("asOf", "geography"):
        if not str(source.get(key, "")).strip():
            raise ChartError(f"chart source is missing required field: {key}")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(source.get("asOf", ""))):
        raise ChartError("chart source.asOf must be YYYY-MM-DD")
    if not source.get("url") and not source.get("file"):
        raise ChartError("chart source needs a url or file")
    if t in ("bar", "column", "line", "scatter"):
        cats = spec.get("categories")
        ser = spec.get("series")
        if not isinstance(cats, list) or not cats:
            raise ChartError("chart is missing categories")
        if not isinstance(ser, list) or not ser:
            raise ChartError("chart is missing series")
        for s in ser:
            if not isinstance(s, dict) or not str(s.get("name", "")).strip():
                raise ChartError("series needs a name")
            vals = s.get("values")
            if not isinstance(vals, list) or len(vals) != len(cats):
                raise ChartError("series values must match categories length")
            for v in vals:
                if v is not None and not isinstance(v, (int, float)):
                    raise ChartError("series values must be numbers or null")
    elif t in ("dot", "pie", "donut"):
        items = spec.get("items")
        if not isinstance(items, list) or not items:
            raise ChartError("chart is missing items")
        for it in items:
            if not isinstance(it, dict) or not str(it.get("label", "")).strip() or not isinstance(it.get("value"), (int, float)):
                raise ChartError("items need label and numeric value")
        if t in ("pie", "donut") and len(items) > 5:
            raise ChartError(f"{t} charts allow at most 5 meaningful parts")
        if t == "dot":
            for it in items:
                for k in ("low", "high"):
                    if k in it and it[k] is not None and not isinstance(it[k], (int, float)):
                        raise ChartError("dot low/high must be numeric")


def svg_with_text_direction(svg: str) -> str:
    return svg.replace("<text ", '<text direction="ltr" ')


def render_chart_svg(spec, ctx, ids):
    """Return a deterministic inline SVG for a validated chart spec."""
    c = ctx["cls"]
    t = spec["type"]
    unit = spec["unit"]
    width, height = 720, 360
    left, right, top, bottom = 64, 24, 24, 56
    title_id, desc_id = ids["title"], ids["desc"]
    title_html = f'<title id="{attr(title_id)}">{esc_text(spec["title"])}</title>'
    desc_html = f'<desc id="{attr(desc_id)}">{esc_text(spec["longDescription"])}</desc>'
    parts = [
        f'<svg class="{c("chart-svg")}" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="{attr(title_id)} {attr(desc_id)}" preserveAspectRatio="xMidYMid meet">',
        title_html,
        desc_html,
    ]
    if t in ("pie", "donut"):
        items = spec["items"]
        total = sum(max(0.0, float(i["value"])) for i in items)
        if total <= 0:
            total = 1.0
        cx, cy = width * 0.34, height / 2
        radius = min(width, height) * 0.32
        inner = radius * 0.55 if t == "donut" else 0

        angle = -math.pi / 2
        legend_x = width * 0.66
        for idx, it in enumerate(items):
            frac = max(0.0, float(it["value"])) / total
            sweep = frac * 2 * math.pi
            x1 = cx + radius * math.cos(angle)
            y1 = cy + radius * math.sin(angle)
            x2 = cx + radius * math.cos(angle + sweep)
            y2 = cy + radius * math.sin(angle + sweep)
            large = 1 if sweep > math.pi else 0
            if t == "donut":
                xi1 = cx + inner * math.cos(angle + sweep)
                yi1 = cy + inner * math.sin(angle + sweep)
                xi2 = cx + inner * math.cos(angle)
                yi2 = cy + inner * math.sin(angle)
                d = f"M {x1:.1f} {y1:.1f} A {radius:.1f} {radius:.1f} 0 {large} 1 {x2:.1f} {y2:.1f} L {xi1:.1f} {yi1:.1f} A {inner:.1f} {inner:.1f} 0 {large} 0 {xi2:.1f} {yi2:.1f} Z"
            else:
                d = f"M {cx:.1f} {cy:.1f} L {x1:.1f} {y1:.1f} A {radius:.1f} {radius:.1f} 0 {large} 1 {x2:.1f} {y2:.1f} Z"
            parts.append(f'<path class="{c("c" + str(idx % 6 + 1))}" d="{d}"/>')
            ly = legend_x + idx * 22
            parts.append(f'<rect class="{c("c" + str(idx % 6 + 1))}" x="{legend_x:.0f}" y="{ly - 11:.0f}" width="12" height="12"/>')
            label = f'{it["label"]} ({fmt_num(it["value"])}{(" " + unit) if unit else ""})'
            parts.append(f'<text class="{c("chart-text")}" x="{legend_x + 18:.0f}" y="{ly:.0f}">{esc_text(label)}</text>')
            angle += sweep
        parts.append("</svg>")
        return svg_with_text_direction("".join(parts))

    if t == "dot":
        items = spec["items"]
        vals = []
        for it in items:
            vals.extend([it["value"]] + ([it["low"]] if it.get("low") is not None else []) + ([it["high"]] if it.get("high") is not None else []))
        lo, hi = min(vals + [0.0]), max(vals + [1.0])
        span = hi - lo or 1.0
        plot_w = width - left - right
        row_h = (height - top - bottom) / max(1, len(items))

        def xpos(v):
            return left + (v - lo) / span * plot_w

        for g in range(5):
            gx = left + plot_w * g / 4
            gv = lo + span * g / 4
            parts.append(f'<line class="{c("chart-grid")}" x1="{gx:.1f}" y1="{top}" x2="{gx:.1f}" y2="{height - bottom}"/>')
            parts.append(f'<text class="{c("chart-text")}" x="{gx:.1f}" y="{height - bottom + 20}" text-anchor="middle">{esc_text(fmt_num(gv))}</text>')
        for idx, it in enumerate(items):
            y = top + row_h * (idx + 0.5)
            parts.append(f'<text class="{c("chart-text")}" x="{left - 8}" y="{y + 4:.1f}" text-anchor="end">{esc_text(str(it["label"]))}</text>')
            low = it.get("low", it["value"])
            high = it.get("high", it["value"])
            if low is not None and high is not None and low != high:
                parts.append(f'<line class="{c("chart-range")}" x1="{xpos(low):.1f}" y1="{y:.1f}" x2="{xpos(high):.1f}" y2="{y:.1f}"/>')
            parts.append(f'<circle class="{c("c1")}" cx="{xpos(it["value"]):.1f}" cy="{y:.1f}" r="6"/>')
            parts.append(f'<text class="{c("chart-value")}" x="{xpos(it["value"]) + 10:.1f}" y="{y - 8:.1f}">{esc_text(fmt_num(it["value"]) + ((" " + unit) if unit else ""))}</text>')
        parts.append("</svg>")
        return svg_with_text_direction("".join(parts))

    cats = spec["categories"]
    series = spec["series"]
    stacked = bool(spec.get("stacked")) and t in ("bar", "column")
    horizontal = bool(spec.get("horizontal")) and t in ("bar", "column")
    numeric = [v for s in series for v in s["values"] if v is not None]
    if t in ("bar", "column") or t == "line":
        vmin = min(numeric + [0.0])
        vmax = max(numeric + [0.0])
        if vmin < 0:
            span = vmax - vmin if vmax != vmin else 1.0
        else:
            vmin = 0.0
            span = vmax if vmax > 0 else 1.0
    if horizontal:
        plot_w = width - left - right - 80
        plot_h = height - top - bottom
        band = plot_h / max(1, len(cats))
        zero = left + (0 - vmin) / span * plot_w

        def xval(v):
            return left + (v - vmin) / span * plot_w

        for g in range(5):
            gv = vmin + span * g / 4
            gx = xval(gv)
            parts.append(f'<line class="{c("chart-grid")}" x1="{gx:.1f}" y1="{top}" x2="{gx:.1f}" y2="{height - bottom}"/>')
            parts.append(f'<text class="{c("chart-text")}" x="{gx:.1f}" y="{height - bottom + 20}" text-anchor="middle">{esc_text(fmt_num(gv))}</text>')
        for ci, cat in enumerate(cats):
            y0 = top + ci * band
            if stacked:
                acc = 0.0
                for si, s in enumerate(series):
                    v = s["values"][ci]
                    if v is None:
                        continue
                    x1, x2 = xval(acc), xval(acc + v)
                    parts.append(f'<rect class="{c("c" + str(si % 6 + 1))}" x="{max(x1, x2):.1f}" y="{y0 + 6:.1f}" width="{abs(x2 - x1):.1f}" height="{band - 12:.1f}"/>')
                    if abs(x2 - x1) > 28:
                        parts.append(f'<text class="{c("chart-value")}" x="{max(x1, x2) + 4:.1f}" y="{y0 + band / 2 + 4:.1f}">{esc_text(fmt_num(v))}</text>')
                    acc += v
            else:
                count = len(series)
                bar_h = (band - 12) / max(1, count)
                for si, s in enumerate(series):
                    v = s["values"][ci]
                    if v is None:
                        continue
                    x1, x2 = xval(0), xval(v)
                    bx = min(x1, x2)
                    parts.append(f'<rect class="{c("c" + str(si % 6 + 1))}" x="{bx:.1f}" y="{y0 + 6 + si * bar_h:.1f}" width="{abs(x2 - x1):.1f}" height="{bar_h:.1f}"/>')
                    parts.append(f'<text class="{c("chart-value")}" x="{max(x1, x2) + 4:.1f}" y="{y0 + 6 + si * bar_h + bar_h * 0.75:.1f}">{esc_text(fmt_num(v))}</text>')
            parts.append(f'<text class="{c("chart-text")}" x="{left - 8}" y="{y0 + band / 2 + 4:.1f}" text-anchor="end">{esc_text(str(cat))}</text>')
        parts.append(f'<line class="{c("chart-axis")}" x1="{zero:.1f}" y1="{top}" x2="{zero:.1f}" y2="{height - bottom}"/>')
        parts.append("</svg>")
        return svg_with_text_direction("".join(parts))

    # Vertical charts
    plot_w = width - left - right - 40
    plot_h = height - top - bottom
    band = plot_w / max(1, len(cats))

    def yval(v):
        return top + plot_h - (v - vmin) / span * plot_h

    for g in range(5):
        gv = vmin + span * g / 4
        gy = yval(gv)
        parts.append(f'<line class="{c("chart-grid")}" x1="{left}" y1="{gy:.1f}" x2="{width - right}" y2="{gy:.1f}"/>')
        parts.append(f'<text class="{c("chart-text")}" x="{left - 8}" y="{gy + 4:.1f}" text-anchor="end">{esc_text(fmt_num(gv))}</text>')
    zero_y = yval(0)

    if t in ("bar", "column"):
        for ci, cat in enumerate(cats):
            cx = left + band * (ci + 0.5)
            if stacked:
                acc = 0.0
                for si, s in enumerate(series):
                    v = s["values"][ci]
                    if v is None:
                        continue
                    y1, y2 = yval(acc), yval(acc + v)
                    parts.append(f'<rect class="{c("c" + str(si % 6 + 1))}" x="{cx - band * 0.35:.1f}" y="{min(y1, y2):.1f}" width="{band * 0.7:.1f}" height="{abs(y2 - y1):.1f}"/>')
                    if abs(y2 - y1) > 18:
                        parts.append(f'<text class="{c("chart-value")}" x="{cx:.1f}" y="{(y1 + y2) / 2 + 4:.1f}" text-anchor="middle">{esc_text(fmt_num(v))}</text>')
                    acc += v
            else:
                count = len(series)
                bw = band * 0.8 / max(1, count)
                for si, s in enumerate(series):
                    v = s["values"][ci]
                    if v is None:
                        continue
                    x0 = cx - band * 0.4 + si * bw
                    y1, y2 = yval(0), yval(v)
                    parts.append(f'<rect class="{c("c" + str(si % 6 + 1))}" x="{x0:.1f}" y="{min(y1, y2):.1f}" width="{bw:.1f}" height="{abs(y2 - y1):.1f}"/>')
                    if abs(y2 - y1) > 18:
                        parts.append(f'<text class="{c("chart-value")}" x="{x0 + bw / 2:.1f}" y="{min(y1, y2) - 4:.1f}" text-anchor="middle">{esc_text(fmt_num(v))}</text>')
            parts.append(f'<text class="{c("chart-text")}" x="{cx:.1f}" y="{height - bottom + 20}" text-anchor="middle">{esc_text(str(cat))}</text>')
        parts.append(f'<line class="{c("chart-axis")}" x1="{left}" y1="{zero_y:.1f}" x2="{width - right}" y2="{zero_y:.1f}"/>')
        parts.append("</svg>")
        return svg_with_text_direction("".join(parts))

    # line and scatter
    def xpos(ci):
        return left + band * (ci + 0.5)

    for si, s in enumerate(series):
        cls = c("c" + str(si % 6 + 1))
        pts = []
        for ci, v in enumerate(s["values"]):
            if v is not None:
                pts.append((ci, v, xpos(ci), yval(v)))
        if t == "line":
            seg = []
            for idx, (ci, v, x, y) in enumerate(pts):
                if seg and ci != pts[idx - 1][0] + 1:
                    if len(seg) > 1:
                        parts.append(f'<polyline class="{cls} {c("chart-line")}" fill="none" points="{" ".join(f"{px:.1f},{py:.1f}" for px, py in seg)}"/>')
                    seg = []
                seg.append((x, y))
            if len(seg) > 1:
                parts.append(f'<polyline class="{cls} {c("chart-line")}" fill="none" points="{" ".join(f"{px:.1f},{py:.1f}" for px, py in seg)}"/>')
        for ci, v, x, y in pts:
            parts.append(f'<circle class="{cls} {c("chart-dot")}" cx="{x:.1f}" cy="{y:.1f}" r="4.5"/>')
            if t == "line":
                parts.append(f'<text class="{c("chart-value")}" x="{x:.1f}" y="{y - 9:.1f}" text-anchor="middle">{esc_text(fmt_num(v))}</text>')
        if t == "scatter":
            parts.append(f'<text class="{c("chart-text")}" x="{width - right}" y="{top + 14 + si * 16}" text-anchor="end">{esc_text(s["name"])}</text>')
    for ci, cat in enumerate(cats):
        parts.append(f'<text class="{c("chart-text")}" x="{xpos(ci):.1f}" y="{height - bottom + 20}" text-anchor="middle">{esc_text(str(cat))}</text>')
    parts.append(f'<line class="{c("chart-axis")}" x1="{left}" y1="{yval(0):.1f}" x2="{width - right}" y2="{yval(0):.1f}"/>')
    parts.append("</svg>")
    return svg_with_text_direction("".join(parts))


def render_chart_data_table(spec, ctx):
    c = ctx["cls"]
    t = spec["type"]
    unit = spec.get("unit", "")
    src = spec["source"]
    if isinstance(src, str):
        src = {"name": src}
    rows = []
    if t in ("bar", "column", "line", "scatter"):
        head = "".join(f'<th scope="col">{esc_text(str(s["name"]))}</th>' for s in spec["series"])
        head = f'<th scope="col">{ui_html(ctx, "category")}</th>' + head
        for ci, cat in enumerate(spec["categories"]):
            cells = "".join(f'<td>{esc_text(fmt_num(s["values"][ci]))}</td>' for s in spec["series"])
            rows.append(f'<tr><th scope="row">{esc_text(str(cat))}</th>{cells}</tr>')
    else:
        head = f'<th scope="col">{ui_html(ctx, "label")}</th><th scope="col">{ui_html(ctx, "value")}</th>'
        if t == "dot":
            head += f'<th scope="col">{ui_html(ctx, "low")}</th><th scope="col">{ui_html(ctx, "high")}</th>'
        for it in spec["items"]:
            extra = ""
            if t == "dot":
                extra = f'<td>{esc_text(fmt_num(it.get("low")))}</td><td>{esc_text(fmt_num(it.get("high")))}</td>'
            rows.append(f'<tr><th scope="row">{esc_text(str(it["label"]))}</th><td>{esc_text(fmt_num(it["value"]))}</td>{extra}</tr>')
    table_word, table_comment = ui_attr(ctx, "table")
    caption = f'{ui_html(ctx, "table")}: {esc_text(spec["title"])}'
    aria_label = f'{table_word}: {spec["title"]}'
    return (
        f'{table_comment}<div class="{c("table-wrap")}" role="region" aria-label="{esc_attr(aria_label)}" tabindex="0">'
        f'<table class="{c("table")}"><caption>{caption}{(" (" + esc_text(unit) + ")") if unit else ""}</caption>'
        f"<thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def render_chart(block, ctx):
    c = ctx["cls"]
    try:
        spec = parse_chart_block(block["text"])
        validate_chart_spec(spec)
    except ChartError as exc:
        raise ChartError(str(exc)) from exc
    ctx["chart_count"] += 1
    num = ctx["chart_count"]
    title_id = alloc_id(ctx, f"chart-{num}-title")
    desc_id = alloc_id(ctx, f"chart-{num}-desc")
    svg = render_chart_svg(spec, ctx, {"title": title_id, "desc": desc_id})
    snapshot = json.dumps({"spec": spec, "generator": "md-to-html-fragment", "version": 1}, ensure_ascii=False, sort_keys=True).replace("</", "<\\/")
    src = spec["source"] if isinstance(spec["source"], dict) else {"name": spec["source"]}
    source_bits = [esc_text(str(src.get("name", "")))]
    if src.get("url"):
        url = clean_url(str(src["url"]), ctx)
        if url:
            source_bits = [f'<a href="{esc_attr(url)}">{esc_text(str(src.get("name", "")))}</a>']
    elif src.get("file"):
        source_bits = [esc_text(str(src.get("name", ""))) + f' ({esc_text(str(src["file"]))})']
    source_line = (
        f'<span class="{c("fig-source")}">{ui_html(ctx, "source")}: {source_bits[0]}'
        f' · {esc_text(str(src.get("asOf", "")))} · {esc_text(str(src.get("geography", "")))}</span>'
    )
    if src.get("transformation"):
        source_line += f'<span class="{c("fig-transform")}">{esc_text(str(src["transformation"]))}</span>'
    agent = ""
    if spec.get("generatedByAgent"):
        agent = f' <span class="{c("agent-label")}" role="note">{ui_html(ctx, "agent_visual")}</span>'
    table = render_chart_data_table(spec, ctx)
    fig_id = alloc_id(ctx, f"chart-{num}-figure")
    return (
        f'<figure class="{c("figure")} {c("chart")}" id="{attr(fig_id)}" data-mdoc-chart-data="{esc_attr(snapshot)}">'
        f'{svg}'
        f'<figcaption class="{c("figcap")}"><span class="{c("fig-title")}">{esc_text(str(spec["title"]))}</span> '
        f'<span class="{c("fig-sub")}">{esc_text(str(spec["subtitle"]))}</span> {source_line}{agent}</figcaption>'
        f"{table}"
        f"</figure>"
    )


# ---------------------------------------------------------------------------
# Diagrams (optional local renderers, visible fallback)
# ---------------------------------------------------------------------------


def diagram_summary(code: str, kind: str) -> str:
    lines = [l.strip() for l in code.splitlines() if l.strip()]
    if kind == "mermaid":
        edges = len(re.findall(r"-->|->|---|==>|-.->", code))
        nodes = len(set(re.findall(r"\b[A-Za-z][A-Za-z0-9_]*\b", code))) or len(lines)
        return f"Diagram source has {max(1, len(lines))} line(s), about {edges} connection(s) and {nodes} labelled token(s)."
    return f"Diagram source has {max(1, len(lines))} line(s)."


def render_diagram(block, ctx):
    c = ctx["cls"]
    lang = block["lang"]
    code = block["text"]
    kind = {"graphviz": "dot"}.get(lang, lang)
    rendered_svg = None
    reason = None
    tool_version = None
    if not ctx.get("tools_enabled", True):
        reason = "tool probing disabled"
    elif lang == "mermaid":
        probe, info = probe_mermaid()
        if probe:
            exe, ver = probe
            tool_version = ver
            with tempfile.TemporaryDirectory() as td:
                src = Path(td) / "diagram.mmd"
                out = Path(td) / "diagram.svg"
                conf = Path(td) / "mermaid.json"
                src.write_text(code, encoding="utf-8")
                conf.write_text(json.dumps({"securityLevel": "stricter", "htmlLabels": False, "flowchart": {"htmlLabels": False}}), encoding="utf-8")
                try:
                    cp = subprocess.run(
                        [exe, "render", "--format", "svg", "-i", str(src), "-o", str(out), "-c", str(conf)],
                        capture_output=True,
                        timeout=20,
                    )
                    if cp.returncode == 0 and out.is_file() and out.stat().st_size <= 2_000_000:
                        svg_text = out.read_text(encoding="utf-8", errors="replace")
                        if "<svg" in svg_text:
                            rendered_svg = sanitize_svg(svg_text, ctx)
                except Exception:
                    rendered_svg = None
        else:
            reason = info
    elif lang == "plantuml":
        probe, info = probe_plantuml()
        if probe:
            tool_version = info
            env = dict(os.environ)
            env["PLANTUML_SECURITY_PROFILE"] = "SANDBOX"
            out = run_tool(probe, code.encode("utf-8"), timeout=20, env=env)
            if out and b"<svg" in out:
                rendered_svg = sanitize_svg(out.decode("utf-8", "replace"), ctx)
        else:
            reason = info
    elif lang == "d2":
        exe, ver = probe_tool("d2", ["--version"])
        if exe:
            tool_version = ver
            with tempfile.TemporaryDirectory() as td:
                src = Path(td) / "diagram.d2"
                out = Path(td) / "diagram.svg"
                src.write_text(code, encoding="utf-8")
                try:
                    cp = subprocess.run([exe, str(src), str(out)], capture_output=True, timeout=20)
                    if cp.returncode == 0 and out.is_file() and out.stat().st_size <= 2_000_000:
                        svg_text = out.read_text(encoding="utf-8", errors="replace")
                        if "<svg" in svg_text:
                            rendered_svg = sanitize_svg(svg_text, ctx)
                except Exception:
                    rendered_svg = None
        else:
            reason = ver
    elif lang == "dot":
        exe, ver = probe_tool("dot", ["-V"])
        if exe:
            tool_version = ver
            out = run_tool([exe, "-Tsvg"], code.encode("utf-8"), timeout=20)
            if out and b"<svg" in out:
                rendered_svg = sanitize_svg(out.decode("utf-8", "replace"), ctx)
        else:
            reason = ver

    ctx["diagram_count"] += 1
    num = ctx["diagram_count"]
    source_html = f'<pre class="{c("pre")}" dir="ltr"><code class="language-{esc_attr(kind)}" dir="ltr">{esc_code(code)}</code></pre>'
    if rendered_svg:
        fig_id = alloc_id(ctx, f"diagram-{num}")
        title_id = alloc_id(ctx, f"diagram-{num}-title")
        label = f"{EN_UI['diagram']} {num}"
        figcaption = f"{ui_html(ctx, 'diagram')} {num}"
        # ensure accessible name on rendered SVG
        if "aria-labelledby" not in rendered_svg and "<title" not in rendered_svg:
            rendered_svg = rendered_svg.replace("<svg", f'<svg role="img" aria-labelledby="{attr(title_id)}"', 1)
            rendered_svg = rendered_svg.replace(">", f'><title id="{attr(title_id)}">{esc_text(label)}</title>', 1)
        ctx["renderer_outcomes"].append({"type": kind, "status": "rendered", "version": tool_version})
        return (
            f'<figure class="{c("figure")} {c("diagram")}" id="{attr(fig_id)}">'
            f'{rendered_svg}<figcaption class="{c("figcap")}">{figcaption}</figcaption>'
            f'<details class="{c("diagram-source")}"><summary>{ui_html(ctx, "source")}</summary>{source_html}</details>'
            f"</figure>"
        )
    # Visible fallback
    note_text = EN_UI["diagram_failed"] if reason and "failed" in reason else EN_UI["diagram_unavailable"]
    ctx["renderer_outcomes"].append({"type": kind, "status": "fallback", "reason": reason or "renderer unavailable", "version": tool_version})
    return (
        f'<div class="{c("diagram-fallback")}" role="note" data-mdoc-renderer="{esc_attr(kind)}" data-mdoc-status="fallback">'
        f'<p class="{c("diagram-note")}">{unverified_en(ctx, note_text)}</p>'
        f'<p class="{c("diagram-summary")}">{esc_text(diagram_summary(code, kind))}</p>'
        f"{source_html}"
        f"</div>"
    )


# ---------------------------------------------------------------------------
# Block rendering
# ---------------------------------------------------------------------------


def render_blocks(blocks, ctx, section_title=None):
    c = ctx["cls"]
    out = []
    current_section = section_title
    for b in blocks:
        t = b.get("type")
        if t == "paragraph":
            out.append(f'<p class="{c("p")}">{render_inline(b["text"], ctx)}</p>')
        elif t == "heading":
            level = b["level"]
            hid = b.get("id") or alloc_id(ctx, f"h{level}")
            current_section = plain_inline(b["text"])
            out.append(f'<h{level} class="{c("h" + str(level))}" id="{attr(hid)}">{render_inline(b["text"], ctx)}</h{level}>')
        elif t == "code":
            lang = b.get("lang", "")
            cls = f' class="language-{esc_attr(lang)}"' if lang else ""
            out.append(f'<pre class="{c("pre")}" dir="ltr"><code{cls} dir="ltr">{esc_code(b["text"])}</code></pre>')
        elif t == "math":
            if not ctx["math_note_emitted"]:
                out.append(math_note(ctx))
                ctx["math_note_emitted"] = True
            ctx["math_used"] = True
            out.append(
                f'<div class="{c("math-block")}"><pre class="{c("pre")}" dir="ltr"><code class="language-math {c("math")} {c("math-fallback")}" dir="ltr">{esc_code(b["text"])}</code></pre></div>'
            )
        elif t == "blockquote":
            out.append(f'<blockquote class="{c("quote")}">{render_blocks(b["blocks"], ctx, current_section)}</blockquote>')
        elif t == "list":
            tag = "ol" if b["ordered"] else "ul"
            start_attr = f' start="{b["start"]}"' if b["ordered"] and b["start"] != 1 else ""
            has_task = any(item.get("task") is not None for item in b["items"])
            cls = c("list") + (" " + c("task-list") if has_task else "")
            lis = []
            for item in b["items"]:
                task = item.get("task")
                prefix = ""
                li_cls = c("li")
                if task is not None:
                    li_cls += " " + c("task-item")
                    checked = " checked" if task else ""
                    label_text, label_comment = ui_attr(ctx, "done" if task else "not_done")
                    prefix = (
                        label_comment
                        + f'<input type="checkbox" class="{c("task-check")}" disabled{checked} aria-label="{esc_attr(label_text)}"> '
                    )
                inner = render_blocks(item["blocks"], ctx, current_section)
                lis.append(f'<li class="{li_cls}">{prefix}{inner}</li>')
            out.append(f'<{tag} class="{cls}"{start_attr}>{"".join(lis)}</{tag}>')
        elif t == "hr":
            out.append(f'<hr class="{c("hr")}">')
        elif t == "table":
            ctx["table_count"] = ctx.get("table_count", 0) + 1
            num = ctx["table_count"]
            aria_comment = ""
            if current_section:
                caption_text = current_section
                caption = esc_text(caption_text)
            else:
                table_word, aria_comment = ui_attr(ctx, "table")
                caption_text = f"{table_word} {num}"
                caption = f'{ui_html(ctx, "table")} {num}'
            aligns = b.get("aligns", [])
            head_cells = []
            for i, cell in enumerate(b["header"]):
                al = aligns[i] if i < len(aligns) else ""
                al_cls = f' {c("align-" + al)}' if al else ""
                head_cells.append(f'<th scope="col" class="{c("th")}{al_cls}">{render_inline(cell, ctx)}</th>')
            body_rows = []
            for row in b["rows"]:
                cells = []
                for i, cell in enumerate(row):
                    al = aligns[i] if i < len(aligns) else ""
                    al_cls = f' {c("align-" + al)}' if al else ""
                    cells.append(f'<td class="{c("td")}{al_cls}">{render_inline(cell, ctx)}</td>')
                body_rows.append(f'<tr>{"".join(cells)}</tr>')
            wrap = (
                f'{aria_comment}<div class="{c("table-wrap")}" role="region" aria-label="{esc_attr(caption_text)}" tabindex="0">'
                f'<table class="{c("table")}"><caption>{caption}</caption>'
                f'<thead><tr>{"".join(head_cells)}</tr></thead>'
                f'<tbody>{"".join(body_rows)}</tbody></table></div>'
            )
            out.append(wrap)
        elif t == "raw_html":
            out.append(sanitize_raw_block(b["text"], ctx))
        elif t == "toc_marker":
            continue
        elif t == "chart":
            out.append(render_chart(b, ctx))
        elif t == "diagram":
            out.append(render_diagram(b, ctx))
        elif t == "footnote_def":
            continue
    return "\n".join(out)


def render_footnotes(ctx):
    if not ctx["footnote_order"]:
        return ""
    c = ctx["cls"]
    items = []
    for label in ctx["footnote_order"]:
        info = ctx["fn_map"][label]
        body = render_blocks(ctx["footnotes"][label], ctx)
        back = ""
        if info["backrefs"]:
            href = "#" + quote(info["backrefs"][0], safe="-_.~")
            back = f' <a class="{c("fn-backref")}" href="{esc_attr(href)}" role="doc-backlink">{ui_html(ctx, "back")}</a>'
        items.append(f'<li id="{attr(info["id"])}">{body}{back}</li>')
    title_id = alloc_id(ctx, "footnotes-title")
    title = f'<p class="{c("footnotes-title")}" id="{attr(title_id)}">{ui_html(ctx, "footnotes")}</p>'
    return (
        f'<section class="{c("footnotes")}" role="doc-endnotes" aria-labelledby="{attr(title_id)}">{title}'
        f'<ol class="{c("footnotes-list")}">{"".join(items)}</ol></section>'
    )


# ---------------------------------------------------------------------------
# CSS
# ---------------------------------------------------------------------------

CSS_TEMPLATE = """@scope (__SCOPE_ROOT__) {
__R__ {
  color-scheme: light dark;
  __LIGHT__
  background: var(--__P__bg);
  color: var(--__P__ink);
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", "Noto Sans Arabic", Arial, sans-serif;
  line-height: 1.6;
  text-align: start;
  overflow-wrap: break-word;
  -webkit-text-size-adjust: 100%;
}
@media (prefers-color-scheme: dark) {
  __R__:not([data-theme="light"]) {
    __DARK__
  }
}
__R__[data-theme="dark"] {
  __DARK__
  color-scheme: dark;
}
__R__[data-theme="light"] {
  __LIGHT__
  color-scheme: light;
}
__R__:lang(ar) {
  line-height: 1.7;
}
__R__ a {
  color: var(--__P__accent);
}
__R__ .__P__skip {
  position: absolute;
  inline-size: 1px;
  block-size: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  clip-path: inset(50%);
  white-space: nowrap;
  border: 0;
  background: var(--__P__surface);
  color: var(--__P__ink);
}
__R__ .__P__skip:focus {
  position: static;
  display: inline-block;
  inline-size: auto;
  block-size: auto;
  margin: 0;
  padding: 0.5rem 0.75rem;
  overflow: visible;
  clip: auto;
  clip-path: none;
  white-space: normal;
  border: 2px solid var(--__P__accent);
  z-index: 20;
}
__R__ .__P__wrap {
  max-width: 72rem;
  margin-inline: auto;
  padding: 1rem;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1.5rem;
}
@media (min-width: 60rem) {
  __R__ .__P__wrap:has(.__P__toc) {
    grid-template-columns: 16rem minmax(0, 1fr);
    align-items: start;
  }
}
__R__ .__P__toc {
  border: 1px solid var(--__P__line);
  background: var(--__P__surface);
  padding: 0.75rem 1rem;
  border-radius: 0.5rem;
  font-size: 0.95rem;
}
__R__ .__P__toc-title {
  font-weight: 700;
  margin-block: 0 0.5rem;
}
__R__ .__P__toc-list {
  margin: 0;
  padding-inline-start: 1.25rem;
}
__R__ .__P__toc-item {
  margin-block: 0.2rem;
}
__R__ .__P__main {
  min-width: 0;
  max-width: 48rem;
  margin-inline: auto;
  padding-block: 1rem;
}
__R__ .__P__toolbar {
  display: flex;
  gap: 0.5rem;
  justify-content: flex-end;
  margin-block-end: 0.5rem;
}
__R__ .__P__btn,
__R__ .__P__theme,
__R__ .__P__copy {
  font: inherit;
  min-width: 24px;
  min-height: 24px;
  padding: 0.35rem 0.65rem;
  border-radius: 0.4rem;
  border: 1px solid var(--__P__line);
  background: var(--__P__surface);
  color: var(--__P__ink);
  cursor: pointer;
}
__R__ .__P__h1,
__R__ .__P__h2,
__R__ .__P__h3,
__R__ .__P__h4,
__R__ .__P__h5,
__R__ .__P__h6 {
  line-height: 1.25;
  margin-block: 1.6em 0.6em;
  scroll-margin-top: 1rem;
}
__R__ .__P__h1 {
  font-size: 2rem;
  margin-block-start: 0.4em;
}
__R__ .__P__h2 {
  font-size: 1.5rem;
  border-block-end: 1px solid var(--__P__line);
  padding-block-end: 0.2em;
}
__R__ .__P__h3 {
  font-size: 1.2rem;
}
__R__ .__P__p,
__R__ .__P__li {
  margin-block: 0.75em;
}
__R__ .__P__pre {
  position: relative;
  overflow-x: auto;
  padding: 0.9rem 1rem;
  border-radius: 0.5rem;
  background: var(--__P__code_bg);
  color: var(--__P__code_ink);
  border: 1px solid var(--__P__line);
  line-height: 1.5;
}
__R__ .__P__pre code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  font-size: 0.9rem;
  white-space: pre;
}
__R__ code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  font-size: 0.92em;
  background: var(--__P__surface2);
  color: var(--__P__ink);
  padding: 0.1em 0.3em;
  border-radius: 0.25rem;
}
__R__ .__P__pre code {
  background: transparent;
  padding: 0;
}
__R__ .__P__copy {
  position: absolute;
  inset-block-start: 0.4rem;
  inset-inline-end: 0.4rem;
  font-size: 0.8rem;
  color: var(--__P__code_ink);
  background: var(--__P__code_bg);
  border-color: var(--__P__code_ink);
}
__R__ .__P__quote {
  margin-inline: 0;
  padding-inline-start: 1rem;
  border-inline-start: 4px solid var(--__P__accent);
  color: var(--__P__muted);
}
__R__ .__P__hr {
  border: 0;
  border-block-start: 1px solid var(--__P__line);
  margin-block: 2rem;
}
__R__ .__P__table-wrap {
  overflow-x: auto;
  margin-block: 1rem;
  border: 1px solid var(--__P__line);
  border-radius: 0.4rem;
}
__R__ .__P__table {
  border-collapse: collapse;
  width: 100%;
  font-size: 0.95rem;
}
__R__ .__P__table caption {
  text-align: start;
  font-weight: 700;
  padding: 0.5rem 0.75rem;
  background: var(--__P__surface2);
  color: var(--__P__ink);
}
__R__ .__P__th,
__R__ .__P__td {
  border-block-start: 1px solid var(--__P__line);
  padding: 0.45rem 0.75rem;
  text-align: start;
  vertical-align: top;
}
__R__ .__P__th {
  background: var(--__P__surface2);
  font-weight: 700;
}
__R__ .__P__align-right {
  text-align: end;
}
__R__ .__P__align-center {
  text-align: center;
}
__R__ .__P__align-left {
  text-align: start;
}
__R__ .__P__task-list {
  list-style: none;
  padding-inline-start: 0;
}
__R__ .__P__task-item {
  display: flex;
  gap: 0.4rem;
  align-items: baseline;
}
__R__ .__P__task-check {
  inline-size: 1rem;
  block-size: 1rem;
}
__R__ .__P__figure {
  margin: 1.25rem 0;
  padding: 0.75rem;
  border: 1px solid var(--__P__line);
  border-radius: 0.5rem;
  background: var(--__P__surface);
}
__R__ .__P__chart-svg {
  display: block;
  width: 100%;
  height: auto;
  max-height: 420px;
}
__R__ .__P__figcap {
  display: block;
  margin-block-start: 0.5rem;
  font-size: 0.92rem;
  color: var(--__P__muted);
}
__R__ .__P__fig-title {
  display: block;
  font-weight: 700;
  color: var(--__P__ink);
}
__R__ .__P__fig-sub,
__R__ .__P__fig-source,
__R__ .__P__fig-transform {
  display: block;
}
__R__ .__P__agent-label {
  display: inline-block;
  margin-block-start: 0.35rem;
  padding: 0.15rem 0.45rem;
  border: 1px solid var(--__P__note_border);
  background: var(--__P__note_bg);
  border-radius: 999px;
  font-weight: 600;
}
__R__ .__P__chart-grid {
  stroke: var(--__P__line);
  stroke-width: 1;
}
__R__ .__P__chart-axis {
  stroke: var(--__P__muted);
  stroke-width: 1.5;
}
__R__ .__P__chart-text {
  fill: var(--__P__ink);
  font-size: 12px;
  font-family: system-ui, sans-serif;
}
__R__ .__P__chart-value {
  fill: var(--__P__ink);
  font-size: 12px;
  font-family: system-ui, sans-serif;
}
__R__ .__P__chart-line {
  stroke-width: 2.5;
}
__R__ .__P__chart-dot {
  stroke: var(--__P__surface);
  stroke-width: 1;
}
__R__ .__P__chart-range {
  stroke-width: 4;
  stroke-linecap: round;
}
__R__ .__P__c1 { fill: var(--__P__c1); stroke: var(--__P__c1); }
__R__ .__P__c2 { fill: var(--__P__c2); stroke: var(--__P__c2); }
__R__ .__P__c3 { fill: var(--__P__c3); stroke: var(--__P__c3); }
__R__ .__P__c4 { fill: var(--__P__c4); stroke: var(--__P__c4); }
__R__ .__P__c5 { fill: var(--__P__c5); stroke: var(--__P__c5); }
__R__ .__P__c6 { fill: var(--__P__c6); stroke: var(--__P__c6); }
__R__ .__P__diagram-fallback {
  border: 1px dashed var(--__P__warn_border);
  background: var(--__P__warn_bg);
  padding: 0.75rem;
  border-radius: 0.5rem;
  margin-block: 1rem;
}
__R__ .__P__diagram-note {
  font-weight: 700;
  margin-block-start: 0;
}
__R__ .__P__raw-html {
  border: 1px dashed var(--__P__line);
  padding: 0.5rem;
  background: var(--__P__surface2);
}
__R__ .__P__math,
__R__ .__P__math-note {
  border-inline-start: 3px solid var(--__P__note_border);
}
__R__ .__P__math-note {
  display: block;
  padding-inline-start: 0.6rem;
  color: var(--__P__muted);
}
__R__ .__P__footnotes {
  margin-block-start: 2rem;
  border-block-start: 1px solid var(--__P__line);
  font-size: 0.95rem;
}
__R__ .__P__footnotes-title {
  font-weight: 700;
}
__R__ .__P__fnref a {
  text-decoration: none;
}
__R__ .__P__img-missing {
  border: 1px dashed var(--__P__line);
  padding: 0.15rem 0.4rem;
}
__R__ :focus-visible {
  outline: 3px solid var(--__P__focus);
  outline-offset: 2px;
}
__R__ [hidden] {
  display: none;
}
@media (prefers-reduced-motion: reduce) {
  __R__ {
    scroll-behavior: auto;
  }
  __R__ .__P__btn,
  __R__ .__P__theme,
  __R__ .__P__copy {
    transition: none;
    animation: none;
  }
}
@media (prefers-contrast: more) {
  __R__ {
    --__P__line: var(--__P__ink);
  }
  __R__ a {
    text-decoration: underline;
  }
}
@media (forced-colors: active) {
  __R__ .__P__table-wrap,
  __R__ .__P__pre,
  __R__ .__P__figure,
  __R__ .__P__diagram-fallback,
  __R__ .__P__btn,
  __R__ .__P__theme,
  __R__ .__P__copy {
    border: 1px solid ButtonText;
  }
  __R__ a {
    text-decoration: underline;
  }
}
__CUSTOM__
@media print {
  __R__ {
    __LIGHT__
    color-scheme: light;
  }
  __R__[data-theme="dark"] {
    __LIGHT__
  }
  __R__ .__P__theme,
  __R__ .__P__copy,
  __R__ .__P__toolbar {
    display: none;
  }
  __R__ .__P__wrap {
    display: block;
    max-width: none;
    padding: 0;
  }
  __R__ .__P__main {
    max-width: none;
    padding: 0;
  }
  __R__ a[href^="http"]::after {
    content: " (" attr(href) ")";
  }
  __R__ .__P__pre,
  __R__ .__P__figure,
  __R__ .__P__quote,
  __R__ .__P__diagram-fallback {
    break-inside: avoid;
  }
  __R__ .__P__pre {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  __R__ .__P__table {
    table-layout: auto;
  }
  __R__ .__P__table thead {
    display: table-header-group;
  }
  __R__ .__P__table tr {
    break-inside: avoid;
  }
}
}
"""


def load_presets():
    data = json.loads((ASSETS_DIR / "presets.json").read_text(encoding="utf-8"))
    return data["presets"]


def vars_for(tokens, prefix):
    return "\n  ".join(f"--{prefix}{key}: {value};" for key, value in tokens.items())


def build_css(hash_value: str, preset_name: str, custom_rules: str = "") -> str:
    presets = load_presets()
    if preset_name not in presets:
        raise ValueError(f"unknown preset: {preset_name}")
    preset = presets[preset_name]
    p = f"md-{hash_value}-"
    root_selector = f'.mdoc[data-md-fragment="md-{hash_value}"]'
    light = vars_for(preset["light"], p)
    dark = vars_for(preset["dark"], p)
    css = CSS_TEMPLATE
    # The @scope start pins the scope to the fragment root (even if a host moves
    # the <style> element), and :scope inside the block targets that root
    # itself. A plain `.mdoc[...]` selector inside @scope would NOT match the
    # root, so the token/root rule would silently never apply.
    css = css.replace("__SCOPE_ROOT__", root_selector).replace("__R__", ":scope")
    css = css.replace("__P__", p)
    css = css.replace("__LIGHT__", light).replace("__DARK__", dark)
    css = css.replace("__CUSTOM__", custom_rules.strip())
    return css


def scope_custom_css(raw: str, hash_value: str):
    """Return scoped custom CSS rules, or raise ValueError."""
    text = re.sub(r"/\*.*?\*/", "", raw, flags=re.S).strip()
    if not text:
        return ""
    if "@import" in text or "@charset" in text or "@namespace" in text:
        raise ValueError("custom CSS may not contain @import/@charset/@namespace")
    p = f"md-{hash_value}-"

    def rename_props(body: str) -> str:
        def repl(m):
            name = m.group(1)
            if name.startswith(p):
                return "--" + name
            return f"--{p}{name}"

        return re.sub(r"--([A-Za-z0-9_-]+)", repl, body)

    def check_urls(body: str):
        for m in re.finditer(r"url\(([^)]*)\)", body, flags=re.I):
            inner = m.group(1).strip().strip("\"'")
            if not inner.lower().startswith("data:"):
                raise ValueError("custom CSS may not use remote url() values")

    if "{" not in text:
        if "}" in text or "@" in text:
            raise ValueError("custom CSS declarations are malformed")
        body = text
        if not re.search(r":", body):
            raise ValueError("custom CSS declarations are malformed")
        body = rename_props(body)
        check_urls(body)
        if not body.rstrip().endswith(";"):
            body = body.rstrip() + ";"
        return f":scope {{ {body} }}"
    # Rule form
    rules = []
    i = 0
    n = len(text)
    while i < n:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        open_idx = text.find("{", i)
        if open_idx == -1:
            raise ValueError("custom CSS rule is missing a block")
        selector = text[i:open_idx].strip()
        close_idx = text.find("}", open_idx + 1)
        if close_idx == -1:
            raise ValueError("custom CSS rule has an unclosed block")
        body = text[open_idx + 1 : close_idx].strip()
        if "{" in body or "}" in body:
            raise ValueError("custom CSS may not contain nested blocks or at-rules")
        if selector.startswith("@"):
            raise ValueError("custom CSS may not contain at-rules")
        body = rename_props(body)
        check_urls(body)
        if not body.rstrip().endswith(";"):
            body = body.rstrip() + ";"
        for sel in [s.strip() for s in selector.split(",") if s.strip()]:
            if not sel:
                continue
            low = sel.lower()
            if re.search(r"(^|[\s>+~])(html|body|:root)([\s>+~.:#\[]|$)", low) or sel == "*":
                raise ValueError("custom CSS selector targets a global element")
            if sel == ".mdoc" or re.match(r"^\.mdoc(?=[\s>+~.:#\[])", sel):
                # Treat a leading `.mdoc` as the fragment root itself.
                scoped = ":scope" + sel[len(".mdoc"):]
            elif sel.startswith(":scope"):
                scoped = sel
            else:
                scoped = f":scope {sel}"
            rules.append(f"{scoped} {{ {body} }}")
        i = close_idx + 1
    return "\n".join(rules)


# ---------------------------------------------------------------------------
# Progressive enhancement script
# ---------------------------------------------------------------------------


def build_script(hash_value: str, ctx) -> str:
    p = f"md-{hash_value}-"
    dark = ui_text(ctx, "dark_mode")
    light = ui_text(ctx, "light_mode")
    copy = ui_text(ctx, "copy")
    labels = json.dumps({"dark": dark, "light": light, "copy": copy}, ensure_ascii=False)
    return (
        "(function () {\n"
        f"  var root = document.querySelector('.mdoc[data-md-fragment=\"md-{hash_value}\"]');\n"
        "  if (!root) { return; }\n"
        f"  var labels = {labels};\n"
        f"  var themeBtn = root.querySelector('.{p}theme');\n"
        "  if (themeBtn) {\n"
        "    themeBtn.hidden = false;\n"
        "    themeBtn.addEventListener('click', function () {\n"
        "      var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';\n"
        "      root.setAttribute('data-theme', next);\n"
        "      root.style.colorScheme = next;\n"
        "      themeBtn.textContent = next === 'dark' ? labels.light : labels.dark;\n"
        "    });\n"
        "  }\n"
        f"  var blocks = root.querySelectorAll('pre');\n"
        "  for (var i = 0; i < blocks.length; i++) {\n"
        "    (function (pre) {\n"
        "      var btn = document.createElement('button');\n"
        "      btn.type = 'button';\n"
        f"      btn.className = '{p}copy';\n"
        "      btn.textContent = labels.copy;\n"
        "      btn.addEventListener('click', function () {\n"
        "        var code = pre.querySelector('code');\n"
        "        var text = code ? code.textContent : pre.textContent;\n"
        "        if (navigator.clipboard && navigator.clipboard.writeText) {\n"
        "          navigator.clipboard.writeText(text).then(function () { btn.textContent = '\u2713'; });\n"
        "        }\n"
        "      });\n"
        "      pre.appendChild(btn);\n"
        "    })(blocks[i]);\n"
        "  }\n"
        "})();"
    )


# ---------------------------------------------------------------------------
# Document assembly
# ---------------------------------------------------------------------------


def render_document(raw_bytes: bytes, *, source_name: str, preset: str, lang: str, dir_value: str,
                    custom_css_path: Path = None, source_hash: str = None, tools_enabled: bool = True,
                    source_path: Path = None, digits: str = "western"):
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        data_bytes = raw_bytes[3:]
    else:
        data_bytes = raw_bytes
    full_sha = hashlib.sha256(data_bytes).hexdigest()
    hash_value = full_sha[:8]
    text = data_bytes.decode("utf-8", "replace")
    meta, body, warnings = parse_front_matter(text)
    lang = lang or meta.get("language") or "en"
    dir_value = dir_value or ("rtl" if lang.split("-")[0].lower() in RTL_LANGS else "ltr")
    rtl = dir_value == "rtl"
    p = f"md-{hash_value}-"
    R = f'.mdoc[data-md-fragment="md-{hash_value}"]'

    def cls(name: str) -> str:
        return f"{p}{name}"

    ctx = {
        "hash": hash_value,
        "prefix": p,
        "root_selector": R,
        "cls": cls,
        "lang": lang,
        "dir": dir_value,
        "rtl": rtl,
        "digits": digits,
        "warnings": warnings,
        "footnotes": {},
        "footnote_order": [],
        "refs": {},
        "used_ids": set(),
        "slug_map": {},
        "math_used": False,
        "math_note_emitted": False,
        "sanitizer": probe_sanitizer(),
        "source_path": source_path or (Path(source_name).resolve().parent if source_name else Path.cwd()),
        "diagram_count": 0,
        "chart_count": 0,
        "table_count": 0,
        "renderer_outcomes": [],
        "tools_enabled": tools_enabled,
    }
    ctx["render_inline"] = lambda t: render_inline(t, ctx)

    lines = body.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks = parse_blocks(lines, ctx)

    # Normalise H1: exactly one
    h1_nodes = [b for b in iter_headings(blocks) if b.get("level") == 1]
    if not h1_nodes:
        title = meta.get("title") or source_name
        title = re.sub(r"[._-]+", " ", Path(title).stem if source_name == title else title).strip() or "Document"
        synthetic = {"type": "heading", "level": 1, "text": title}
        blocks.insert(0, synthetic)
        warnings.append("no level-1 heading in source; added one from front matter/title")
    elif len(h1_nodes) > 1:
        for extra in h1_nodes[1:]:
            extra["level"] = 2
        warnings.append("multiple level-1 headings demoted to level 2")

    # Fixed IDs
    for fixed in ("fragment-style", "fragment-script", "main", "toc-title"):
        ctx["used_ids"].add(f"mdoc-{hash_value}-{fixed}")

    # Footnotes
    ctx["fn_map"] = {}
    for idx, label in enumerate(ctx["footnote_order"], start=1):
        safe = slugify(label) or f"note-{idx}"
        fid = alloc_id(ctx, f"fn-{safe}")
        ctx["fn_map"][label] = {"num": idx, "safe": safe, "id": fid, "backrefs": []}

    headings = list(iter_headings(blocks))
    assign_heading_ids(headings, ctx)

    # Render content
    try:
        content_html = render_blocks(blocks, ctx)
    except ChartError as exc:
        raise ValueError(str(exc)) from exc
    footnotes_html = render_footnotes(ctx)

    if ctx["math_used"] and not ctx["math_note_emitted"]:
        content_html = math_note(ctx) + "\n" + content_html
        ctx["math_note_emitted"] = True

    toc_entries = [h for h in headings if h["level"] >= 2]
    show_toc = bool(toc_entries) and (ctx.get("toc_requested") or len(toc_entries) >= 2)
    toc_html = ""
    if show_toc:
        items = []
        for h in toc_entries:
            label = render_inline(h["text"], ctx)
            href = "#" + quote(h["id"], safe="-_.~")
            items.append(f'<li class="{cls("toc-item")} {cls("toc-l" + str(h["level"]))}"><a href="{esc_attr(href)}">{label}</a></li>')
        toc_title_id = f"mdoc-{hash_value}-toc-title"
        toc_html = (
            f'<nav class="{cls("toc")}" aria-labelledby="{attr(toc_title_id)}">'
            f'<div class="{cls("toc-title")}" id="{attr(toc_title_id)}">{ui_html(ctx, "contents")}</div>'
            f'<ol class="{cls("toc-list")}">{"".join(items)}</ol></nav>'
        )

    theme_label = ui_html(ctx, "dark_mode")
    toolbar_label, toolbar_comment = ui_attr(ctx, "page_tools")
    toolbar_html = (
        f'{toolbar_comment}<div class="{cls("toolbar")}" role="group" aria-label="{esc_attr(toolbar_label)}">'
        f'<button type="button" class="{cls("theme")}" hidden>{theme_label}</button>'
        f"</div>"
    )

    if custom_css_path is not None:
        try:
            raw_css = Path(custom_css_path).read_text(encoding="utf-8")
            custom_rules = scope_custom_css(raw_css, hash_value)
        except (OSError, ValueError) as exc:
            raise ValueError(f"custom CSS error: {exc}") from exc
    else:
        custom_rules = ""

    css = build_css(hash_value, preset, custom_rules)
    style_id = f"mdoc-{hash_value}-fragment-style"
    script_id = f"mdoc-{hash_value}-fragment-script"
    main_id = f"mdoc-{hash_value}-main"
    skip_id = f"mdoc-{hash_value}-skip"

    source_meta = ""
    root_extra = ""
    if source_hash:
        source_meta = f'<meta name="mdoc-source-hash" content="{esc_attr(source_hash)}">\n'
        root_extra = f' data-md-source-hash="{esc_attr(source_hash)}"'
    if digits == "arabic-indic":
        root_extra += ' data-digits="arabic-indic"'

    root_open = (
        f'<article class="mdoc" data-md-fragment="md-{hash_value}" data-preset="{esc_attr(preset)}" '
        f'lang="{esc_attr(lang)}" dir="{esc_attr(dir_value)}"{root_extra}>'
    )
    body_parts = [
        root_open,
        f'<style id="{attr(style_id)}">\n{css}\n</style>',
        f'<a class="{cls("skip")}" id="{attr(skip_id)}" href="#{attr(main_id)}">{ui_html(ctx, "skip")}</a>',
        f'<div class="{cls("wrap")}">',
        toc_html,
        f'<main class="{cls("main")}" id="{attr(main_id)}">',
        toolbar_html,
        content_html,
        footnotes_html,
        "</main>",
        "</div>",
        f'<script id="{attr(script_id)}">\n{build_script(hash_value, ctx)}\n</script>',
        "</article>",
    ]
    fragment = "\n".join(part for part in body_parts if part != "")

    # Title / description
    title = meta.get("title") or ""
    if not title:
        first_h = next((h for h in headings if h["level"] == 1), None)
        title = plain_inline(first_h["text"]) if first_h else Path(source_name).stem
    title = title.strip() or "Document"
    desc_default = ""
    for b in blocks:
        if b.get("type") == "paragraph":
            desc_default = excerpt_plain(b.get("text", ""), 160)
            break
    description = meta.get("description") or desc_default or title
    presets = load_presets()
    tokens = presets[preset]
    shell_css = (
        f"html {{ background: {tokens['light']['bg']}; }}\n"
        f"@media (prefers-color-scheme: dark) {{ html {{ background: {tokens['dark']['bg']}; }} }}\n"
        "html, body { margin: 0; padding: 0; }\n"
        "body { min-height: 100vh; }\n"
        "@page { margin: 16mm 14mm; }\n"
    )
    template = (ASSETS_DIR / "base.template.html").read_text(encoding="utf-8")
    standalone = (
        template.replace("{LANG}", esc_attr(lang))
        .replace("{DIR}", esc_attr(dir_value))
        .replace("{COLOR_SCHEME_META}", '<meta name="color-scheme" content="light dark">')
        .replace("{DESCRIPTION}", esc_attr(bidi_prefix(description, rtl)))
        .replace("{SOURCE_HASH_META}", source_meta.rstrip("\n"))
        .replace("{TITLE}", esc_text(bidi_prefix(title, rtl)))
        .replace("{SHELL_CSS}", shell_css.rstrip("\n"))
        .replace("{FRAGMENT}", fragment)
    )
    # clean any blank line left by optional meta
    standalone = re.sub(r"\n\n+<title>", "\n<title>", standalone, count=1)

    return {
        "standalone": standalone,
        "fragment": fragment,
        "hash": hash_value,
        "preset": preset,
        "lang": lang,
        "dir": dir_value,
        "digits": digits,
        "meta": meta,
        "title": title,
        "warnings": warnings,
        "renderer_outcomes": ctx["renderer_outcomes"],
        "sanitizer": "dompurify" if ctx["sanitizer"] else "escape",
        "counts": {
            "headings": len(headings),
            "charts": ctx["chart_count"],
            "diagrams": ctx["diagram_count"],
            "tables": ctx["table_count"],
            "footnotes": len(ctx["footnote_order"]),
        },
        "source_hash": source_hash or "",
    }


def choose_output_stem(out_dir: Path, stem: str):
    candidate = stem
    k = 2
    while (out_dir / f"{candidate}.html").exists() or (out_dir / f"{candidate}.fragment.html").exists():
        candidate = f"{stem}-{k}"
        k += 1
    return candidate


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Convert one Markdown file into a standalone HTML page and a scoped HTML fragment.")
    parser.add_argument("input", help="Markdown file to convert")
    parser.add_argument("--out-dir", help="output directory (default: next to the input)")
    parser.add_argument("--out-name", help="output file stem (default: input file stem)")
    parser.add_argument("--preset", choices=PRESETS, default="technical")
    parser.add_argument("--lang", help="BCP 47 language tag (default: front matter language or en)")
    parser.add_argument("--dir", choices=("ltr", "rtl"), dest="direction", help="base text direction")
    parser.add_argument("--digits", choices=("western", "arabic-indic"), default="western", help="digit system for prose (default western 0-9)")
    parser.add_argument("--custom-css", help="optional custom CSS/tokens file (scoped under the root)")
    parser.add_argument("--source-file", help="original source Markdown for translated builds; records its SHA-256")
    parser.add_argument("--json", action="store_true", help="print a JSON summary")
    args = parser.parse_args(argv)
    in_path = Path(args.input)
    try:
        raw = in_path.read_bytes()
    except OSError as exc:
        print(f"error: cannot read {in_path}: {exc}", file=sys.stderr)
        return 2
    source_hash = None
    if args.source_file:
        try:
            source_bytes = Path(args.source_file).read_bytes()
            if source_bytes.startswith(b"\xef\xbb\xbf"):
                source_bytes = source_bytes[3:]
            source_hash = hashlib.sha256(source_bytes).hexdigest()
        except OSError as exc:
            print(f"error: cannot read source file {args.source_file}: {exc}", file=sys.stderr)
            return 2
    custom_path = Path(args.custom_css) if args.custom_css else None
    if custom_path and not custom_path.is_file():
        print(f"error: custom CSS file not found: {custom_path}", file=sys.stderr)
        return 2
    try:
        result = render_document(
            raw,
            source_name=in_path.name,
            preset=args.preset,
            lang=args.lang,
            dir_value=args.direction,
            custom_css_path=custom_path,
            source_hash=source_hash,
            source_path=in_path.resolve(),
            tools_enabled=True,
            digits=args.digits,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    out_dir = Path(args.out_dir) if args.out_dir else in_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.out_name or in_path.stem
    final_stem = choose_output_stem(out_dir, stem)
    standalone_path = out_dir / f"{final_stem}.html"
    fragment_path = out_dir / f"{final_stem}.fragment.html"
    try:
        with standalone_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(result["standalone"])
        with fragment_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(result["fragment"] + "\n")
    except OSError as exc:
        print(f"error: cannot write output: {exc}", file=sys.stderr)
        return 2
    summary = {
        "ok": True,
        "outputs": {"standalone": str(standalone_path), "fragment": str(fragment_path)},
        "hash": result["hash"],
        "preset": result["preset"],
        "lang": result["lang"],
        "dir": result["dir"],
        "digits": result["digits"],
        "warnings": result["warnings"],
        "renderers": result["renderer_outcomes"],
        "sanitizer": result["sanitizer"],
        "counts": result["counts"],
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"wrote {standalone_path}")
        print(f"wrote {fragment_path}")
        for w in result["warnings"]:
            print(f"warning: {w}", file=sys.stderr)
        for outcome in result["renderer_outcomes"]:
            if outcome["status"] == "fallback":
                print(f"fallback: {outcome['type']} - {outcome['reason']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
