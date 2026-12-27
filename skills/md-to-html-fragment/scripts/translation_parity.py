#!/usr/bin/env python3
"""Deterministic source <-> translation parity gate for md-to-html-fragment.

Usage:
  python translation_parity.py SOURCE.md TARGET.html [--fragment FRAGMENT.html]
                              [--glossary FILE] [--allow-untranslated FILE] [--json]

Exit codes: 0 = parity green, 1 = mismatch/blocked, 2 = unreadable/usage.
Stdlib only, deterministic output (no timestamps), no network.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
RTL_LANGS = {"ar", "he", "fa", "ur", "yi", "ps", "sd", "ug", "dv", "ckb"}
NUM_RE = re.compile(r"-?\d+(?:[.,]\d+)*(?:\s?%)?")
CODE_TOKEN_RE = re.compile(r"--?[A-Za-z][A-Za-z0-9-]*|[A-Za-z_][A-Za-z0-9_./-]*")
URL_RE = re.compile(r"https?://[^\s<>)\]]+")
FENCE_RE = re.compile(r"^( {0,3})(`{3,}|~{3,})[ \t]*([^\s`]*)")


class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = attrs
        self.children = []
        self.parent = parent

    def get(self, name, default=None):
        return self.attrs.get(name, default)

    def classes(self):
        return set((self.attrs.get("class") or "").split())


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        node = Node(tag, {k.lower(): ("" if v is None else v) for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        node = Node(tag, {k.lower(): ("" if v is None else v) for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        tag = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(data)


def parse_html(text):
    tb = TreeBuilder()
    try:
        tb.feed(text)
        tb.close()
    except Exception:
        pass
    return tb.root


def iter_elements(node):
    for child in node.children:
        if isinstance(child, Node):
            yield child
            yield from iter_elements(child)


# Elements whose text must be separated from neighbours when flattening to text
# (adjacent table cells, list items, paragraphs...). Inline elements stay glued so
# tokens like `<bdi>25</bdi>%` keep their meaning.
TEXT_BLOCK_TAGS = {
    "address", "article", "aside", "blockquote", "br", "caption", "dd", "details", "div", "dl", "dt",
    "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li", "main",
    "nav", "ol", "p", "section", "summary", "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul",
}


def text_content(node, skip=("script", "style", "pre", "code")):
    parts = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        elif child.tag not in skip and child.tag != "#document":
            if child.tag == "figure" and child.get("data-mdoc-chart-data") is not None:
                continue
            if child.tag == "nav":
                continue
            inner = text_content(child, skip)
            if child.tag in TEXT_BLOCK_TAGS:
                parts.append(" " + inner + " ")
            else:
                parts.append(inner)
    return "".join(parts)


def text_content_all(node, skip=("script", "style", "pre", "code")):
    parts = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        elif child.tag not in skip:
            inner = text_content_all(child, skip)
            if child.tag in TEXT_BLOCK_TAGS:
                parts.append(" " + inner + " ")
            else:
                parts.append(inner)
    return "".join(parts)


def raw_text(node, skip=("script", "style")):
    parts = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        elif child.tag not in skip:
            parts.append(raw_text(child, skip))
    return "".join(parts)


# ---------------------------------------------------------------------------
# Source Markdown extraction
# ---------------------------------------------------------------------------


def split_front_matter(text):
    meta = {}
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end is not None:
            for raw in lines[1:end]:
                m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*)$", raw)
                if m:
                    val = m.group(2).strip().strip("\"'")
                    if m.group(1) in ("title", "language", "description"):
                        meta[m.group(1)] = val
            return meta, "\n".join(lines[end + 1 :])
    return meta, text


def extract_fences(body):
    """Return list of (lang, content) for fenced blocks."""
    lines = body.splitlines()
    fences = []
    i = 0
    while i < len(lines):
        m = FENCE_RE.match(lines[i])
        if not m:
            i += 1
            continue
        marker = m.group(2)
        lang = m.group(3).lower()
        content = []
        i += 1
        while i < len(lines):
            if re.match(r"^ {0,3}" + re.escape(marker[0]) + "{" + str(len(marker)) + r",}[ \t]*$", lines[i]):
                i += 1
                break
            content.append(lines[i])
            i += 1
        fences.append((lang, "\n".join(content)))
    return fences


def strip_fences(body):
    lines = body.splitlines()
    out = []
    i = 0
    while i < len(lines):
        m = FENCE_RE.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        marker = m.group(2)
        i += 1
        while i < len(lines):
            if re.match(r"^ {0,3}" + re.escape(marker[0]) + "{" + str(len(marker)) + r",}[ \t]*$", lines[i]):
                i += 1
                break
            i += 1
    return "\n".join(out)


def plain_md(text):
    s = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\[[^\]]*\]", r"\1", s)
    s = re.sub(r"`+([^`]*)`+", "", s)
    s = re.sub(r"(\*\*|__)(.*?)\1", r"\2", s)
    s = re.sub(r"(\*|_)(.*?)\1", r"\2", s)
    s = re.sub(r"~~(.*?)~~", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\\(.)", r"\1", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def source_inline_code(body):
    text = strip_fences(body)
    spans = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "`":
            run = 1
            while i + run < n and text[i + run] == "`":
                run += 1
            ticks = "`" * run
            j = text.find(ticks, i + run)
            if j != -1:
                inner = text[i + run : j].replace("\n", " ").strip()
                if len(inner) >= 2 and inner[0] == " " and inner[-1] == " " and inner.strip():
                    inner = inner[1:-1]
                spans.append(inner)
                i = j + run
                continue
            i += run
            continue
        i += 1
    return spans


def source_headings(body):
    lines = strip_fences(body).splitlines()
    headings = []
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^ {0,3}(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$", line)
        if m:
            heading_text = re.sub(r"\s*\{#[^}\s]+\}\s*$", "", m.group(2))
            headings.append((len(m.group(1)), plain_md(heading_text)))
            i += 1
            continue
        if i + 1 < len(lines) and line.strip() and re.match(r"^ {0,3}(=+|-+)[ \t]*$", lines[i + 1]) and "|" not in line:
            lvl = 1 if lines[i + 1].strip().startswith("=") else 2
            heading_text = re.sub(r"\s*\{#[^}\s]+\}\s*$", "", line)
            headings.append((lvl, plain_md(heading_text)))
            i += 2
            continue
        i += 1
    return headings


def source_counts(body):
    no_fences = strip_fences(body)
    lines = no_fences.splitlines()
    list_items = 0
    table_count = 0
    footnote_defs = 0
    for i, line in enumerate(lines):
        if re.match(r"^ {0,3}\[\^[^\]]+\]:", line):
            footnote_defs += 1
            continue
        if re.match(r"^ {0,3}([-+*]|\d{1,9}[.)])[ \t]+\S", line) and not re.match(r"^ {0,3}([-*_][ \t]*){3,}$", line):
            list_items += 1
        if "|" in line and i + 1 < len(lines):
            nxt = lines[i + 1]
            if "|" in nxt:
                cells = [c.strip().replace(" ", "") for c in nxt.strip().strip("|").split("|")]
                if cells and all(re.match(r"^:?-{3,}:?$", c) for c in cells):
                    if not (i > 0 and "|" in lines[i - 1] and i + 1 < len(lines)):
                        table_count += 1
    return {"list_items": list_items, "tables": table_count, "footnotes": footnote_defs}


def source_text_for_numbers(body):
    text = strip_fences(body)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"`+[^`]*`+", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    # Autolinks stay visible text; strip only real HTML tags, never across lines
    # (prose like "< EGP 10mn/week ... p-values >" is not a tag).
    text = re.sub(r"<((?:https?|mailto):[^>\s]+)>", r"\1", text)
    text = re.sub(r"<([A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})>", r"\1", text)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"</?[A-Za-z][A-Za-z0-9-]*(?:[ \t][^<>\n]*)?/?>", " ", text)
    # Reference link definitions are not visible text; footnote definitions keep
    # their text (endnotes render it visibly).
    text = re.sub(r"^[ \t]*\[(?!\^)[^\]]+\]:[ \t]*\S+.*$", " ", text, flags=re.M)
    text = re.sub(r"^[ \t]*\|?[ \t:|-]+\|?[ \t]*$", " ", text, flags=re.M)
    text = re.sub(r"\[\^[^\]]+\]", " ", text)
    text = re.sub(r"^[ \t]*\[\^[^\]]+\]:[ \t]*", "", text, flags=re.M)
    # Ordered-list ordinals render as <ol> markers, not text.
    text = re.sub(r"^(?:[ \t]*>[ \t]?)*[ \t]*\d{1,9}[.)][ \t]+(?=\S)", " ", text, flags=re.M)
    return text


def source_urls(body):
    text = strip_fences(body)
    text = re.sub(r"`+[^`]*`+", " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    urls = [u.rstrip(".,;:!?'\"") for u in URL_RE.findall(text)]
    urls = [u for u in urls if u]
    for m in re.finditer(r"\]\(\s*(<[^>]*>|[^)\s]+)", text):
        dest = m.group(1).strip("<>")
        if dest and not dest.startswith("#") and not dest.startswith("mailto:"):
            urls.append(dest)
    # reference link definitions (not footnote definitions)
    for m in re.finditer(r"^\s*\[(?!\^)[^\]]+\]:\s*(\S+)", text, re.M):
        dest = m.group(1).strip("<>")
        if dest and not dest.startswith("#"):
            urls.append(dest)
    # chart blocks carry their own source URLs
    for lang, content in extract_fences(body):
        if lang == "chart":
            for url in URL_RE.findall(content):
                urls.append(url.rstrip("\"',\\)"))
    return sorted(set(urls))


def source_alt_texts(body):
    return [m.group(1) for m in re.finditer(r"!\[([^\]]*)\]\([^)]*\)", strip_fences(body))]


# ---------------------------------------------------------------------------
# Target HTML extraction
# ---------------------------------------------------------------------------


def target_summary(html_text):
    root = parse_html(html_text)
    elements = list(iter_elements(root))
    article = next((e for e in elements if e.tag == "article" and "mdoc" in e.classes()), None)
    html_el = next((e for e in elements if e.tag == "html"), None)
    headings = [(int(e.tag[1]), re.sub(r"\s+", " ", text_content(e, ("script", "style"))).strip()) for e in elements if re.fullmatch(r"h[1-6]", e.tag)]
    code_blocks = []
    inline_code = []
    for e in elements:
        if e.tag == "pre":
            code = next((c for c in iter_elements(e) if c.tag == "code"), None)
            code_blocks.append(raw_text(code if code is not None else e, ()))
        elif e.tag == "code":
            parent = e.parent
            in_pre = False
            p = parent
            while p is not None:
                if p.tag == "pre":
                    in_pre = True
                    break
                p = p.parent
            if not in_pre:
                inline_code.append(raw_text(e, ()))
    ids = []
    hrefs = []
    images = []
    figures = []
    tables = []
    for e in elements:
        if e.get("id"):
            ids.append(e.get("id"))
        if e.tag == "a" and e.get("href"):
            hrefs.append(e.get("href"))
        if e.tag == "img":
            images.append({"alt": e.get("alt"), "src": e.get("src")})
        if e.tag == "figure":
            caps = [c for c in iter_elements(e) if c.tag == "figcaption"]
            figures.append({"has_caption": bool(caps) and bool(text_content(caps[0], ("script", "style")).strip())})
        if e.tag == "table":
            tables.append(e)
    content_root = article if article is not None else root
    visible = text_content(content_root, ("script", "style", "pre", "code", "sup"))
    visible_all = text_content_all(content_root, ("script", "style", "pre", "code", "sup"))
    toc_hrefs = []
    for e in elements:
        if e.tag == "nav" and any("toc" in c for c in e.classes()):
            toc_hrefs = [a.get("href") for a in iter_elements(e) if a.tag == "a" and a.get("href")]

    def in_excluded_list(li):
        p = li.parent
        while p is not None:
            if p.tag in ("nav", "section") and (
                any("toc" in c for c in p.classes()) or p.get("role") == "doc-endnotes"
            ):
                return True
            p = p.parent
        return False

    content_list_items = sum(
        1 for e in elements if e.tag == "li" and not in_excluded_list(e)
    )
    fnref_hrefs = [e.get("href") for e in elements if e.get("role") == "doc-noteref" and e.get("href")]
    backlink_hrefs = [e.get("href") for e in elements if e.get("role") == "doc-backlink" and e.get("href")]
    endnote_items = []
    for e in elements:
        if e.tag == "section" and e.get("role") == "doc-endnotes":
            endnote_items = [c for c in iter_elements(e) if c.tag == "li"]
            break
    source_hash = article.get("data-md-source-hash") if article is not None else None
    if not source_hash:
        meta = next((e for e in elements if e.tag == "meta" and (e.get("name") or "").lower() == "mdoc-source-hash"), None)
        source_hash = meta.get("content") if meta is not None else None
    raw_text_all = raw_text(root, ("script", "style"))
    return {
        "root": root,
        "elements": elements,
        "article": article,
        "html_el": html_el,
        "headings": headings,
        "code_blocks": code_blocks,
        "inline_code": inline_code,
        "ids": ids,
        "id_set": set(ids),
        "hrefs": hrefs,
        "images": images,
        "figures": figures,
        "table_count": len(tables),
        "content_list_items": content_list_items,
        "visible": visible,
        "visible_all": visible_all,
        "raw_text_all": raw_text_all,
        "toc_hrefs": toc_hrefs,
        "fnref_hrefs": fnref_hrefs,
        "backlink_hrefs": backlink_hrefs,
        "endnote_items": endnote_items,
        "source_hash": source_hash,
        "lang": (article.get("lang") if article is not None else None) or (html_el.get("lang") if html_el is not None else None) or "",
        "dir": ((article.get("dir") if article is not None else None) or (html_el.get("dir") if html_el is not None else "") or "").lower(),
        "pre_count": sum(1 for e in elements if e.tag == "pre"),
        "code_count": sum(1 for e in elements if e.tag == "code"),
        "pre_ltr": all((e.get("dir") or "").lower() == "ltr" for e in elements if e.tag == "pre"),
        "code_ltr": all((e.get("dir") or "").lower() == "ltr" for e in elements if e.tag == "code"),
        "bdi_ltr": sum(1 for e in elements if e.tag == "bdi" and (e.get("dir") or "").lower() == "ltr"),
    }


# ---------------------------------------------------------------------------
# Parity check
# ---------------------------------------------------------------------------


class Parity:
    def __init__(self):
        self.categories = {}
        self.mismatches = []

    def record(self, category, source, target, equal, detail=None, segment=None):
        self.categories[category] = {"source": source, "target": target, "equal": bool(equal)}
        if not equal:
            item = {"category": category, "source": source, "target": target, "detail": detail or "mismatch"}
            if segment:
                item["segmentId"] = segment
            self.mismatches.append(item)

    def add(self, category, source, target, detail=None, segment=None):
        self.record(category, source, target, False, detail=detail, segment=segment)


def seq_summary(lst, limit=8):
    if isinstance(lst, int):
        return lst
    return lst[:limit] if len(lst) > limit else lst


def compare_sequence(p, category, src, tgt, detail_label, normalize=lambda x: x):
    s = [normalize(x) for x in src]
    t = [normalize(x) for x in tgt]
    si = Counter(s)
    ti = Counter(t)
    diff_src = sorted((si - ti).elements())
    diff_tgt = sorted((ti - si).elements())
    equal = not diff_src and not diff_tgt
    if not equal:
        p.add(
            category,
            len(s),
            len(t),
            detail=f"{detail_label}: missing in target {seq_summary(diff_src, 5)}; extra in target {seq_summary(diff_tgt, 5)}",
        )
    else:
        p.record(category, len(s), len(t), True)


def load_glossary(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    terms = []
    if isinstance(raw, dict) and isinstance(raw.get("terms"), list):
        items = raw["terms"]
    elif isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict):
        items = [{"source": k, "target": v} for k, v in raw.items()]
    else:
        items = []
    for it in items:
        if isinstance(it, dict) and it.get("source") and it.get("target") and it.get("source") != it.get("target"):
            terms.append((str(it["source"]), str(it["target"])))
    return terms


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description="Check deterministic translation parity between source Markdown and target HTML.")
    ap.add_argument("source", help="source Markdown file")
    ap.add_argument("target", help="target-language standalone HTML")
    ap.add_argument("--fragment", help="target-language fragment HTML")
    ap.add_argument("--glossary", help="glossary JSON file (terms with source/target)")
    ap.add_argument("--allow-untranslated", help="file with one required source string allowed to stay untranslated per line")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    src_path = Path(args.source)
    tgt_path = Path(args.target)
    try:
        src_bytes = src_path.read_bytes()
        tgt_text = tgt_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read input: {exc}", file=sys.stderr)
        return 2
    if src_bytes.startswith(b"\xef\xbb\xbf"):
        src_bytes = src_bytes[3:]
    src_sha = hashlib.sha256(src_bytes).hexdigest()
    src_full = src_bytes.decode("utf-8", "replace")
    meta, body = split_front_matter(src_full)
    source_lang = (meta.get("language") or "en").strip()
    allow = set()
    if args.allow_untranslated:
        try:
            for line in Path(args.allow_untranslated).read_text(encoding="utf-8").splitlines():
                if line.strip():
                    allow.add(re.sub(r"\s+", " ", line.strip()))
        except OSError as exc:
            print(f"error: cannot read allowlist: {exc}", file=sys.stderr)
            return 2
    try:
        glossary_terms = load_glossary(args.glossary) if args.glossary else []
    except (OSError, ValueError) as exc:
        print(f"error: cannot read glossary: {exc}", file=sys.stderr)
        return 2
    target_info = target_summary(tgt_text)
    targets = [{"path": str(tgt_path), "lang": target_info["lang"], "sha256": hashlib.sha256(tgt_text.encode("utf-8")).hexdigest()}]
    if args.fragment:
        fp = Path(args.fragment)
        try:
            frag_text = fp.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"error: cannot read fragment: {exc}", file=sys.stderr)
            return 2
        frag_info = target_summary(frag_text)
        targets.append({"path": str(fp), "lang": frag_info["lang"], "sha256": hashlib.sha256(frag_text.encode("utf-8")).hexdigest()})
    else:
        frag_text = None
        frag_info = None

    p = Parity()
    fenced = extract_fences(body)
    src_code_blocks = [content for lang, content in fenced if lang not in ("chart", "mermaid", "plantuml", "dot", "graphviz", "d2")]
    src_inline = source_inline_code(body)
    src_headings = source_headings(body)
    src_counts = source_counts(body)
    src_nums = NUM_RE.findall(
        source_text_for_numbers(body).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    )
    tgt_nums = NUM_RE.findall(
        target_info["visible"].translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    )
    src_urls = source_urls(body)
    tgt_urls = sorted({h for h in target_info["hrefs"] if h and not h.startswith("#") and not h.startswith("mailto:")})
    src_alt = source_alt_texts(body)
    src_charts = sum(1 for lang, _ in fenced if lang == "chart")

    # code blocks and inline code
    compare_sequence(p, "code_blocks", src_code_blocks, target_info["code_blocks"], "fenced code blocks", normalize=lambda s: s.strip("\n"))
    compare_sequence(p, "inline_code", src_inline, target_info["inline_code"], "inline code spans", normalize=lambda s: s.strip())

    # commands / identifiers
    src_tokens = set()
    for chunk in src_code_blocks + src_inline:
        src_tokens.update(CODE_TOKEN_RE.findall(chunk))
    tgt_tok_text = "\n".join(target_info["code_blocks"] + target_info["inline_code"]) + "\n" + target_info["raw_text_all"]
    missing_tokens = sorted(t for t in src_tokens if t not in tgt_tok_text)
    p.record("commands_identifiers", len(src_tokens), len(src_tokens) - len(missing_tokens), not missing_tokens,
             detail=f"missing do-not-translate tokens in target: {seq_summary(missing_tokens, 8)}")

    # urls
    compare_sequence(p, "urls", src_urls, tgt_urls, "URLs/hrefs")

    # numbers
    compare_sequence(p, "numbers", src_nums, tgt_nums, "numeric tokens")

    # headings (levels + count)
    tgt_headings = list(target_info["headings"])
    if src_headings and src_headings[0][0] != 1 and tgt_headings and tgt_headings[0][0] == 1:
        # build injects a synthetic h1 when the source has none
        tgt_headings = tgt_headings[1:]
    src_levels = [lvl for lvl, _ in src_headings]
    tgt_levels = [lvl for lvl, _ in tgt_headings]
    if src_levels == tgt_levels:
        p.record("headings", len(src_levels), len(tgt_levels), True)
    else:
        p.add("headings", src_levels, tgt_levels, detail="heading count/level sequence differs between source and target")

    # structure counts
    tgt_structure = {
        "list_items": target_info["content_list_items"],
        "tables": target_info["table_count"],
        "footnotes": len(target_info["endnote_items"]),
    }
    # tables: table_count includes chart data tables; source charts each add one data table
    expected_tables = src_counts["tables"] + src_charts
    structure_ok = (
        tgt_structure["list_items"] == src_counts["list_items"]
        and tgt_structure["tables"] == expected_tables
        and tgt_structure["footnotes"] == src_counts["footnotes"]
        and len(target_info["figures"]) >= src_charts
    )
    if structure_ok:
        p.record("structure", src_counts, tgt_structure, True)
    else:
        p.add(
            "structure",
            {**src_counts, "figures_for_charts": src_charts},
            {**tgt_structure, "figures": len(target_info["figures"])},
            detail="list/table/figure/footnote counts differ between source and target",
        )

    # toc links: every TOC href resolves and matches h2+ heading ids
    heading_ids = [e.get("id") for e in target_info["elements"] if re.fullmatch(r"h[2-6]", e.tag) and e.get("id")]
    toc_targets = [unquote(h[1:]) for h in target_info["toc_hrefs"] if h and h.startswith("#")]
    if len(heading_ids) >= 2 and not toc_targets:
        p.add("toc_links", len(heading_ids), 0, detail="target has 2+ h2+ headings but no TOC nav links")
    elif toc_targets:
        ok = set(toc_targets) == set(heading_ids)
        p.record("toc_links", len(heading_ids), len(toc_targets), ok,
                 detail=f"TOC targets do not match heading ids (missing {sorted(set(heading_ids) - set(toc_targets))[:4]})")
    else:
        p.record("toc_links", len(heading_ids), 0, True)

    # footnote ids / backlinks
    fn_ok = True
    fn_detail = ""
    for href in target_info["fnref_hrefs"] + target_info["backlink_hrefs"]:
        if not href.startswith("#") or unquote(href[1:]) not in target_info["id_set"]:
            fn_ok = False
            fn_detail = f"footnote/backlink target not found: {href}"
            break
    if fn_ok and len(target_info["endnote_items"]) != src_counts["footnotes"]:
        fn_ok = False
        fn_detail = "footnote list item count differs from source footnote definitions"
    p.record("footnotes", src_counts["footnotes"], len(target_info["endnote_items"]), fn_ok, detail=fn_detail)

    # alt/captions presence
    alt_ok = True
    alt_detail = ""
    if len(src_alt) != len(target_info["images"]):
        alt_ok = False
        alt_detail = f"image count differs (source {len(src_alt)}, target {len(target_info['images'])})"
    for img in target_info["images"]:
        if not (img.get("alt") or "").strip():
            alt_ok = False
            alt_detail = "target image is missing non-empty alt text"
            break
    if alt_ok:
        for fig in target_info["figures"]:
            if not fig["has_caption"]:
                alt_ok = False
                alt_detail = "target figure is missing a non-empty figcaption"
                break
    p.record("alt_captions", len(src_alt), len(target_info["images"]), alt_ok, detail=alt_detail)

    # required strings left untranslated (headings compared; allowlist overrides)
    untranslated = []
    src_head_set = {re.sub(r"\s+", " ", h).strip() for _, h in src_headings if len(h) >= 3}
    for _, htext in tgt_headings:
        norm = re.sub(r"\s+", " ", htext).strip()
        if norm in src_head_set and norm not in allow and norm.lower() not in {x.lower() for x in allow}:
            untranslated.append(norm)
    if untranslated:
        p.add("required_untranslated", len(src_head_set), len(untranslated),
              detail=f"required source headings left untranslated in target: {seq_summary(untranslated, 5)}")
    else:
        p.record("required_untranslated", len(src_head_set), 0, True)

    # glossary terms
    glossary_missing = []
    glossary_checked = 0
    src_visible = plain_md(strip_fences(body))
    for term_src, term_tgt in glossary_terms:
        if re.search(r"(?<!\w)" + re.escape(term_src) + r"(?!\w)", src_visible, re.I):
            glossary_checked += 1
            if term_tgt not in target_info["visible_all"] and term_tgt not in target_info["raw_text_all"]:
                glossary_missing.append({"source": term_src, "target": term_tgt})
    p.record("glossary", glossary_checked, glossary_checked - len(glossary_missing), not glossary_missing,
             detail=f"glossary target terms missing in output: {glossary_missing[:4]}")

    # do-not-translate tokens presence in target visible code/text
    dnt_tokens = sorted({t for chunk in src_code_blocks + src_inline for t in CODE_TOKEN_RE.findall(chunk) if len(t) >= 2})
    missing_dnt = [t for t in dnt_tokens if t not in tgt_tok_text]
    p.record("do_not_translate", len(dnt_tokens), len(dnt_tokens) - len(missing_dnt), not missing_dnt,
             detail=f"do-not-translate tokens missing from target: {seq_summary(missing_dnt, 8)}")

    # lang / dir
    lang = target_info["lang"].lower()
    dir_value = target_info["dir"]
    expected_dir = "rtl" if lang.split("-")[0] in RTL_LANGS else "ltr"
    lang_ok = bool(lang) and dir_value == expected_dir
    lang_detail = ""
    if not lang_ok:
        lang_detail = f"target lang/dir ({lang or 'missing'}/{dir_value or 'missing'}) does not match expected {expected_dir}"
    elif source_lang.lower().split("-")[0] == lang.split("-")[0]:
        lang_ok = False
        lang_detail = f"target language {lang!r} equals source language {source_lang!r}"
    elif target_info["html_el"] is not None:
        if (target_info["html_el"].get("lang") or "").lower() != lang or (target_info["html_el"].get("dir") or "").lower() != dir_value:
            lang_ok = False
            lang_detail = "<html lang/dir> does not match the fragment root"
    p.record("lang_dir", source_lang, lang, lang_ok, detail=lang_detail)

    # ltr islands (RTL targets)
    ltr_ok = True
    ltr_detail = ""
    if dir_value == "rtl":
        if not target_info["pre_ltr"]:
            ltr_ok = False
            ltr_detail = "<pre> block without dir=\"ltr\" in RTL target"
        elif not target_info["code_ltr"]:
            ltr_ok = False
            ltr_detail = "<code> element without dir=\"ltr\" in RTL target"
        elif re.search(r"[A-Za-z0-9]", target_info["visible"]) and target_info["bdi_ltr"] == 0 and not target_info["inline_code"]:
            ltr_ok = False
            ltr_detail = "no <bdi dir=\"ltr\"> isolation for LTR tokens in RTL target"
    p.record("ltr_islands", target_info["pre_count"] + target_info["code_count"], target_info["bdi_ltr"], ltr_ok, detail=ltr_detail)

    # source hash recorded in translated metadata
    recorded = target_info["source_hash"]
    hash_ok = bool(recorded) and recorded.lower() == src_sha.lower()
    p.record("source_hash", src_sha[:12], (recorded or "missing")[:12], hash_ok,
             detail="recorded source hash is missing or does not match the current source (stale translation or build without --source-file)")

    # optional fragment consistency
    if frag_info is not None:
        frag_ok = (
            frag_info["lang"].lower() == lang
            and frag_info["dir"] == dir_value
            and frag_info["source_hash"] == recorded
        )
        embedded = None
        m = re.search(r"<!--\s*MDOC FRAGMENT START\s*-->(.*?)<!--\s*MDOC FRAGMENT END\s*-->", tgt_text, re.S)
        if m:
            embedded = m.group(1).strip()
        if embedded is not None and frag_text is not None and frag_text.strip() != embedded:
            frag_ok = False
        p.record("fragment", 1, 1 if frag_ok else 0, frag_ok, detail="fragment lang/dir/source hash/content does not match the standalone output")

    ok = not p.mismatches
    report = {
        "schemaVersion": 1,
        "ok": ok,
        "source": {"path": str(src_path), "sha256": src_sha},
        "targets": targets,
        "categories": p.categories,
        "mismatches": p.mismatches,
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for cat, info in p.categories.items():
            print(f"{'PASS' if info['equal'] else 'FAIL'} {cat}: source={info['source']} target={info['target']}")
        for m in p.mismatches:
            print(f"  mismatch [{m['category']}]: {m['detail']}")
        print(f"parity: {'GREEN' if ok else 'BLOCKED'} ({len(p.mismatches)} mismatch(es))")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
