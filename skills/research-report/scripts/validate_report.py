#!/usr/bin/env python3
"""Validate a research-report HTML file against the skill's output contract.

Checks structure (hero, takeaways, sections, method, sources), the copyable
fragment boundary, CSS scoping, self-containment (no CDN / remote assets),
citations, visual accessibility, RTL and print rules. Stdlib only.

Usage:
  python validate_report.py report.html
  python validate_report.py report.html --json
  python validate_report.py report.html --min-sources 5 --min-visuals 1 --min-body-sections 2

Exit codes: 0 = pass (warnings allowed), 1 = errors found, 2 = could not read/parse.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser
from typing import Any, Iterator

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
RTL_LANGS = {"ar", "he", "fa", "ur", "yi", "ps", "sd", "ug", "dv", "ckb"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")
SRC_ID_RE = re.compile(r"^src-(\d+)$")


# ─────────────────────────────────────────────────────────────────────────────
# Minimal DOM built on html.parser
# ─────────────────────────────────────────────────────────────────────────────

class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag: str, attrs: dict[str, str], parent: "Node | None" = None) -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: list[Node | str] = []
        self.parent = parent

    def get(self, name: str, default: str | None = None) -> str | None:
        return self.attrs.get(name, default)

    def classes(self) -> set[str]:
        return set((self.attrs.get("class") or "").split())


class TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {})
        self.stack: list[Node] = [self.root]
        self.comments: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        node = Node(tag, {k.lower(): ("" if v is None else v) for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        node = Node(tag, {k.lower(): ("" if v is None else v) for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data: str) -> None:
        if data:
            self.stack[-1].children.append(data)

    def handle_comment(self, data: str) -> None:
        self.comments.append(data)


def parse_html(text: str) -> TreeBuilder:
    builder = TreeBuilder()
    builder.feed(text)
    builder.close()
    return builder


def iter_elements(node: Node) -> Iterator[Node]:
    for child in node.children:
        if isinstance(child, Node):
            yield child
            yield from iter_elements(child)


def raw_text(node: Node) -> str:
    parts: list[str] = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        else:
            parts.append(raw_text(child))
    return "".join(parts)


def text_of(node: Node, skip: tuple[str, ...] = ("script", "style")) -> str:
    parts: list[str] = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        elif child.tag not in skip:
            parts.append(text_of(child, skip))
    return "".join(parts)


def has_class(node: Node, name: str) -> bool:
    return name in node.classes()


def find_all(root: Node | TreeBuilder, tag: str | None = None, cls: str | None = None, **attrs: str) -> list[Node]:
    start = root.root if isinstance(root, TreeBuilder) else root
    out: list[Node] = []
    for el in iter_elements(start):
        if tag and el.tag != tag:
            continue
        if cls and cls not in el.classes():
            continue
        ok = True
        for key, value in attrs.items():
            if el.get(key) != value:
                ok = False
                break
        if ok:
            out.append(el)
    return out


def find_first(root: Node | TreeBuilder, tag: str | None = None, cls: str | None = None, **attrs: str) -> Node | None:
    matches = find_all(root, tag, cls, **attrs)
    return matches[0] if matches else None


def ancestors(node: Node) -> Iterator[Node]:
    cur = node.parent
    while cur is not None:
        yield cur
        cur = cur.parent


def squash(text: str) -> str:
    return " ".join(text.split())


# ─────────────────────────────────────────────────────────────────────────────
# CSS scoping check
# ─────────────────────────────────────────────────────────────────────────────

def strip_css_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def split_top_level_commas(text: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    quote: str | None = None
    start = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        else:
            if ch in "\"'":
                quote = ch
            elif ch in "([":
                depth += 1
            elif ch in ")]":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                parts.append(text[start:i])
                start = i + 1
        i += 1
    parts.append(text[start:])
    return parts


def check_fragment_css(css: str) -> tuple[int, int, list[str]]:
    """Return (rules_checked, at_rules_checked, problems)."""
    text = strip_css_comments(css)
    problems: list[str] = []
    rules = 0
    at_rules = 0
    n = len(text)

    def walk(block: str) -> None:
        nonlocal rules, at_rules
        i = 0
        length = len(block)
        while i < length:
            while i < length and (block[i].isspace() or block[i] == ";"):
                i += 1
            if i >= length:
                break
            start = i
            quote: str | None = None
            paren = 0
            while i < length:
                ch = block[i]
                if quote:
                    if ch == "\\":
                        i += 2
                        continue
                    if ch == quote:
                        quote = None
                else:
                    if ch in "\"'":
                        quote = ch
                    elif ch == "(":
                        paren += 1
                    elif ch == ")":
                        paren = max(0, paren - 1)
                    elif ch == "{" and paren == 0:
                        break
                    elif ch == ";" and paren == 0:
                        break
                    elif ch == "}" and paren == 0:
                        break
                i += 1
            prelude = block[start:i].strip()
            if i >= length:
                if prelude:
                    problems.append(f"stray CSS text: {prelude[:60]!r}")
                break
            if block[i] == ";":
                if prelude.startswith("@"):
                    problems.append(f"at-rule statement not allowed in fragment style: {prelude[:60]!r}")
                i += 1
                continue
            if block[i] == "}":
                i += 1
                continue
            # find matching close brace
            j = i + 1
            level = 1
            quote = None
            while j < length and level > 0:
                ch = block[j]
                if quote:
                    if ch == "\\":
                        j += 2
                        continue
                    if ch == quote:
                        quote = None
                else:
                    if ch in "\"'":
                        quote = ch
                    elif ch == "{":
                        level += 1
                    elif ch == "}":
                        level -= 1
                j += 1
            body = block[i + 1 : j - 1]
            i = j
            if prelude.startswith("@"):
                at_rules += 1
                match = re.match(r"@([\w-]+)", prelude)
                name = match.group(1).lower() if match else ""
                if name in {"media", "supports", "container"}:
                    walk(body)
                elif name in {"keyframes", "-webkit-keyframes"}:
                    kname = prelude[len(match.group(0)) :].strip() if match else ""
                    if not kname.startswith("rr-"):
                        problems.append(f"@keyframes name must start with 'rr-': @{name} {kname}".rstrip())
                else:
                    problems.append(f"at-rule not allowed in fragment style: {prelude[:70]!r}")
            else:
                for sel in split_top_level_commas(prelude):
                    sel = sel.strip()
                    if not sel:
                        continue
                    if ".rr-report" not in sel:
                        problems.append(f"unscoped selector (must start from .rr-report): {sel[:90]!r}")
                    rules += 1

    walk(text)
    return rules, at_rules, problems


# ─────────────────────────────────────────────────────────────────────────────
# Validator
# ─────────────────────────────────────────────────────────────────────────────

class Report:
    def __init__(self, path: str) -> None:
        self.path = path
        self.errors: list[tuple[str, str]] = []
        self.warnings: list[tuple[str, str]] = []
        self.metrics: dict[str, Any] = {}

    def err(self, code: str, message: str) -> None:
        self.errors.append((code, message))

    def warn(self, code: str, message: str) -> None:
        self.warnings.append((code, message))

    # -- entry ------------------------------------------------------------
    def validate(self, raw: str, args: argparse.Namespace) -> None:
        raw_no_bom = raw.lstrip("\ufeff")

        # Shell / document basics -----------------------------------------
        if not re.match(r"^\s*<!doctype\s+html\s*>", raw_no_bom, re.I):
            self.err("S01", "document must start with <!doctype html>")

        doc = parse_html(raw)
        html_el = find_first(doc, "html")
        article = None
        for el in find_all(doc, "article"):
            if has_class(el, "rr-report"):
                article = el
                break
        if article is None:
            article = find_first(doc, "article", id="rr-report")

        if html_el is None:
            self.err("S02", "missing <html> element")
            html_lang = ""
            html_dir = ""
        else:
            html_lang = (html_el.get("lang") or "").strip()
            html_dir = (html_el.get("dir") or "").strip().lower()
            if not html_lang:
                self.err("S02", "<html> must have a non-empty lang attribute (e.g. lang=\"en\")")
        if html_dir and html_dir not in {"ltr", "rtl", "auto"}:
            self.err("S02", f"<html dir> has an invalid value: {html_dir!r}")

        if not any("charset" in m.attrs for m in find_all(doc, "meta")):
            self.err("S03", "missing <meta charset=\"utf-8\">")
        viewport = [m for m in find_all(doc, "meta") if (m.get("name") or "").lower() == "viewport"]
        if not viewport:
            self.err("S04", "missing <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">")
        title_el = find_first(doc, "title")
        if title_el is None or not squash(text_of(title_el)):
            self.err("S05", "missing or empty <title>")
        desc_meta = [m for m in find_all(doc, "meta") if (m.get("name") or "").lower() == "description"]
        if not desc_meta or not (desc_meta[0].get("content") or "").strip():
            self.err("S06", "missing <meta name=\"description\" content=\"…\">")

        if article is None:
            self.err("D01", "missing <article class=\"rr-report\" id=\"rr-report\">")
            self.metrics["fragment"] = {"present": False}
            return

        # Fragment markers --------------------------------------------------
        comments = [(m.start(), m.end(), m.group(0)) for m in re.finditer(r"<!--.*?-->", raw_no_bom, flags=re.S)]
        starts = [c for c in comments if "REPORT FRAGMENT START" in c[2]]
        ends = [c for c in comments if "REPORT FRAGMENT END" in c[2]]
        fragment_ok = False
        fragment_html = ""
        if len(starts) != 1 or len(ends) != 1:
            self.err("F01", f"expected exactly one 'REPORT FRAGMENT START' and one 'REPORT FRAGMENT END' comment (found {len(starts)} start, {len(ends)} end)")
        elif starts[0][1] > ends[0][0]:
            self.err("F01", "REPORT FRAGMENT START must come before REPORT FRAGMENT END")
        else:
            fragment_ok = True
            fragment_html = raw_no_bom[starts[0][1] : ends[0][0]]
        self.metrics["fragment"] = {"present": fragment_ok}

        # Styles and scripts -------------------------------------------------
        styles = find_all(doc, "style")
        scripts = find_all(doc, "script")
        style_by_id = {s.get("id") or "": s for s in styles}
        frag_style = style_by_id.get("rr-fragment-style")
        shell_style = style_by_id.get("rr-shell-style")
        if frag_style is None:
            self.err("F02", "missing <style id=\"rr-fragment-style\"> inside the fragment")
        if shell_style is None:
            self.warn("F02", "missing <style id=\"rr-shell-style\"> page shell style")
        for s in styles:
            sid = s.get("id") or ""
            if sid not in {"rr-fragment-style", "rr-shell-style"}:
                self.err("F06", f"unexpected <style> block (id={sid!r}); all report CSS belongs in #rr-fragment-style")
        for s in scripts:
            if s.get("src"):
                self.err("C01", f"<script src=…> is not allowed — scripts must be inline ({s.get('src')!r})")
            if (s.get("id") or "") != "rr-fragment-script":
                self.err("F06", f"unexpected <script> block (id={s.get('id')!r}); all report JS belongs in #rr-fragment-script")
        frag_script = next((s for s in scripts if (s.get("id") or "") == "rr-fragment-script"), None)
        if frag_script is None:
            self.err("F04", "missing <script id=\"rr-fragment-script\"> (progressive enhancement script)")

        if fragment_ok:
            fdoc = parse_html(fragment_html)
            ftags = {el.tag for el in iter_elements(fdoc.root)}
            for bad in ("html", "head", "body"):
                if bad in ftags:
                    self.err("F05", f"fragment must not contain <{bad}>")
            f_article = None
            for el in find_all(fdoc, "article"):
                if has_class(el, "rr-report"):
                    f_article = el
                    break
            if f_article is None:
                self.err("F03", "fragment must contain <article class=\"rr-report\">")
            f_styles = find_all(fdoc, "style")
            if len(f_styles) != 1 or (f_styles[0].get("id") or "") != "rr-fragment-style":
                self.err("F02", "fragment must contain exactly one <style id=\"rr-fragment-style\">")
            f_scripts = find_all(fdoc, "script")
            if len(f_scripts) != 1 or (f_scripts[0].get("id") or "") != "rr-fragment-script":
                self.err("F04", "fragment must contain exactly one <script id=\"rr-fragment-script\">")
            if f_article is not None and (f_article.get("id") or "") != "rr-report":
                self.err("F03", "fragment <article> must keep id=\"rr-report\"")

        # Fragment CSS scoping ------------------------------------------------
        all_css = "\n".join(raw_text(s) for s in styles)
        if frag_style is not None:
            frag_css = raw_text(frag_style)
            rules, at_rules, problems = check_fragment_css(frag_css)
            self.metrics["fragment"]["css_rules"] = rules
            self.metrics["fragment"]["css_at_rules"] = at_rules
            if problems:
                shown = "; ".join(problems[:6])
                more = f" (+{len(problems) - 6} more)" if len(problems) > 6 else ""
                self.err("F07", f"fragment CSS must be scoped under .rr-report: {shown}{more}")
            if "@media print" not in re.sub(r"\s+", " ", frag_css):
                self.err("A02", "fragment CSS has no @media print rules (print/PDF must stay clean)")
            if "prefers-color-scheme" not in frag_css:
                self.warn("A01", "fragment CSS has no prefers-color-scheme dark theme")
            if "prefers-reduced-motion" not in frag_css:
                self.warn("A03", "fragment CSS has no prefers-reduced-motion rule")
            if ":focus-visible" not in frag_css:
                self.warn("A04", "fragment CSS has no :focus-visible styling")
        if re.search(r"@import\b", all_css, re.I):
            self.err("C03", "CSS must not use @import")
        if re.search(r"url\(\s*[\"']?\s*(?:https?:)?//", all_css, re.I):
            self.err("C03", "CSS must not load remote assets via url(http…)")

        # Self-containment: elements ---------------------------------------
        allowed_links = 0
        for el in iter_elements(doc.root):
            tag = el.tag
            if tag in {"iframe", "object", "embed"}:
                self.err("C04", f"<{tag}> is not allowed in a self-contained report")
            if tag == "link":
                rel = (el.get("rel") or "").lower()
                href = (el.get("href") or "").strip()
                if rel == "icon" and href.startswith("data:"):
                    continue
                self.err("C02", f"<link rel=\"{rel}\" href=\"…\"> is not allowed (only a data: URI icon is)")
            if tag in {"image", "use", "feimage"}:
                for attr in ("href", "xlink:href"):
                    val = (el.get(attr) or "").strip()
                    if val and not val.startswith("#") and not val.startswith("data:"):
                        self.err("C06", f"SVG <{tag} {attr}=\"…\"> must reference an in-document id (#…) or data: URI")
            if tag in {"video", "audio", "source", "track"} and el.get("src") and not (el.get("src") or "").startswith("data:"):
                self.err("C06", f"<{tag} src=\"…\"> must be a data: URI")
            if tag == "img":
                src = (el.get("src") or "").strip()
                if not src.startswith("data:image/"):
                    self.err("C05", f"<img> must embed its image as a data:image/ URI (found {src[:40]!r}…)")
            for attr, val in el.attrs.items():
                if attr.startswith("on"):
                    self.err("C07", f"inline event handler {attr}=… on <{tag}> is not allowed (CSP-safe JS only)")
                if attr in {"href", "src", "action", "formaction", "xlink:href"} and val.strip().lower().startswith("javascript:"):
                    self.err("C08", f"javascript: URLs are not allowed on <{tag}>")
                if attr == "style" and re.search(r"url\(\s*[\"']?\s*(?:https?:)?//", val, re.I):
                    self.err("C03", f"inline style on <{tag}> loads a remote URL")
            if tag == "a":
                href = (el.get("href") or "").strip()
                if href.startswith(("http://", "https://")):
                    allowed_links += 1
                    if (el.get("target") or "") == "_blank" and "noopener" not in (el.get("rel") or ""):
                        self.err("C10", f"external link with target=_blank needs rel=\"noopener noreferrer\": {href[:70]}")
        inline_styles = [el for el in iter_elements(doc.root) if el.get("style")]
        if len(inline_styles) > 12:
            self.warn("C09", f"{len(inline_styles)} elements use inline style=\"…\"; move styling into the house classes")
        self.metrics["external_links"] = allowed_links

        # Placeholders --------------------------------------------------------
        visible_article = text_of(article)
        for pattern, label in (
            (r"\[REPLACE", "[REPLACE: …] placeholder"),
            (r"\{\{", "{{…}} template placeholder"),
            (r"\bTODO\b", "TODO"),
            (r"\bTBD\b", "TBD"),
            (r"(?i)lorem ipsum", "lorem ipsum"),
        ):
            haystack = raw_no_bom if pattern in {r"\[REPLACE", r"\{\{"} else visible_article
            if re.search(pattern, haystack):
                self.err("D13", f"unfilled placeholder found: {label}")

        # IDs & links ---------------------------------------------------------
        ids: dict[str, int] = {}
        for el in iter_elements(doc.root):
            eid = el.get("id")
            if eid:
                ids[eid] = ids.get(eid, 0) + 1
        for eid, count in ids.items():
            if count > 1:
                self.err("T04", f"duplicate id=\"{eid}\" ({count}×) — ids must be unique")
        id_set = set(ids)

        def local_target(href: str) -> str | None:
            if href.startswith("#") and len(href) > 1:
                return href[1:]
            return None

        unresolved: list[str] = []
        all_anchors = find_all(doc, "a")
        for a in all_anchors:
            href = (a.get("href") or "").strip()
            target = local_target(href)
            if target is not None and target not in id_set:
                unresolved.append(href)
            name = squash(text_of(a)) or (a.get("aria-label") or "").strip() or (a.get("title") or "").strip()
            if not name:
                imgs = find_all(a, "img")
                if not any((img.get("alt") or "").strip() for img in imgs):
                    self.err("T05", f"link with no accessible text: href={href[:50]!r}")
        for href in sorted(set(unresolved)):
            self.err("T03", f"internal link target does not exist: {href}")
        for el in find_all(doc, "button"):
            name = squash(text_of(el)) or (el.get("aria-label") or "").strip() or (el.get("title") or "").strip()
            if not name:
                self.err("T05", f"<button> has no accessible name (text or aria-label)")
        for el in iter_elements(doc.root):
            refs = (el.get("aria-labelledby") or "").split()
            for ref in refs:
                if ref not in id_set:
                    self.err("T03", f"aria-labelledby references missing id {ref!r} on <{el.tag}>")
        for d in find_all(doc, "details"):
            first_el = next((c for c in d.children if isinstance(c, Node)), None)
            if first_el is None or first_el.tag != "summary":
                self.err("T06", "<details> must start with a <summary> element")

        # Language & direction ------------------------------------------------
        art_lang = (article.get("lang") or "").strip()
        art_dir = (article.get("dir") or "").strip().lower()
        lang_base = (art_lang or html_lang).split("-")[0].lower()
        if not art_lang:
            self.err("A05", "<article class=\"rr-report\"> needs its own lang attribute (the fragment must carry it)")
        elif html_lang and art_lang != html_lang:
            self.warn("A05", f"<article lang=\"{art_lang}\"> differs from <html lang=\"{html_lang}\">")
        if lang_base in RTL_LANGS:
            if html_dir != "rtl" or (art_dir and art_dir != "rtl"):
                self.err("A05", f"language '{art_lang or html_lang}' is RTL: set dir=\"rtl\" on both <html> and <article>")
        elif art_dir == "rtl" or html_dir == "rtl":
            if lang_base not in RTL_LANGS:
                self.warn("A05", f"dir=\"rtl\" with language '{art_lang or html_lang}' — intended?")
        if not art_dir and html_dir:
            self.warn("A05", "<article> has no dir attribute; mirror <html dir> on the fragment")

        # Headings ------------------------------------------------------------
        h1s = find_all(article, "h1")
        if len(h1s) != 1:
            self.err("D04", f"expected exactly one <h1>, found {len(h1s)}")
        elif not squash(text_of(h1s[0])):
            self.err("D04", "<h1> is empty")
        if h1s and (h1s[0].get("id") or "") != "rr-title":
            self.warn("D04", "give the <h1> id=\"rr-title\" (the article is labelled by it)")
        heading_levels = [int(el.tag[1]) for el in iter_elements(article) if re.fullmatch(r"h[1-6]", el.tag)]
        prev = 0
        for lvl in heading_levels:
            if prev and lvl > prev + 1:
                self.err("D05", f"heading level skipped (h{prev} → h{lvl}); keep one logical outline")
                break
            prev = lvl

        # Main / sections / TOC ------------------------------------------------
        main = find_first(article, "main", id="rr-main") or find_first(article, "main")
        if main is None:
            self.err("D02", "missing <main class=\"rr-main\" id=\"rr-main\">")
            return
        sections = find_all(main, "section")
        section_ids: list[str] = []
        for sec in sections:
            sid = sec.get("id") or ""
            if not sid:
                self.err("D09", f"<section> without id (first heading: {squash(text_of(find_first(sec, 'h2') or sec))[:50]!r})")
                continue
            section_ids.append(sid)
            if find_first(sec, "h2") is None:
                self.warn("D09", f"section #{sid} has no <h2>")
        body_ids = [s for s in section_ids if s not in {"rr-takeaways", "rr-method", "rr-sources"}]
        self.metrics["body_sections"] = len(body_ids)
        if len(body_ids) < args.min_body_sections:
            self.err("D09", f"only {len(body_ids)} body section(s); this report needs at least {args.min_body_sections} (got: {', '.join(body_ids) or 'none'})")

        takeaways = next((s for s in sections if s.get("id") == "rr-takeaways"), None) or find_first(main, cls="rr-takeaways")
        if takeaways is None:
            self.err("D06", "missing key-takeaways section (#rr-takeaways with class rr-takeaways)")
        else:
            lis = [li for li in find_all(takeaways, "li") if li.parent is not None and li.parent.tag in {"ol", "ul"}]
            self.metrics["takeaways"] = len(lis)
            if len(lis) < args.min_takeaways:
                self.err("D06", f"key takeaways need at least {args.min_takeaways} items, found {len(lis)}")
            if takeaways.tag != "section":
                self.warn("D06", "key takeaways should live inside a <section class=\"rr-takeaways\">")
            if not [li for li in lis if squash(text_of(li))]:
                self.err("D06", "key-takeaway items are empty")

        method = next((s for s in sections if s.get("id") == "rr-method"), None) or find_first(main, cls="rr-method")
        if method is None:
            self.err("D07", "missing 'How this was researched' section (#rr-method with class rr-method)")
        else:
            limits_el = next((el for el in iter_elements(method) if has_class(el, "rr-method__limits") and squash(text_of(el))), None)
            if limits_el is None:
                self.warn("D07", "method section should include a non-empty .rr-method__limits sentence stating the report's limits")

        toc = find_first(article, "nav", cls="rr-toc")
        toc_targets: list[str] = []
        if toc is None:
            self.err("D03", "missing table of contents <nav class=\"rr-toc\">")
        else:
            if not (toc.get("aria-label") or "").strip():
                self.warn("D03", "TOC <nav> should have aria-label=\"Contents\"")
            for a in find_all(toc, "a"):
                href = (a.get("href") or "").strip()
                target = local_target(href)
                if target:
                    toc_targets.append(target)
            missing = [sid for sid in section_ids if sid not in toc_targets]
            if missing:
                self.err("T02", f"TOC is missing section(s): {', '.join('#' + m for m in missing)}")
            extra = [t for t in toc_targets if t not in set(section_ids)]
            if extra:
                self.warn("T02", f"TOC links to non-section anchors: {', '.join('#' + e for e in extra)}")

        hero = find_first(article, cls="rr-hero")
        if hero is None:
            self.err("D12", "missing hero <header class=\"rr-hero\"> with title, deck and date")
        else:
            times = find_all(hero, "time")
            if not any(DATE_RE.match((t.get("datetime") or "").strip()) for t in times):
                self.err("D12", "hero needs an 'as of' date: <time datetime=\"YYYY-MM-DD\">")
            if not find_first(hero, cls="rr-deck") and find_first(hero, "p") is None:
                self.warn("D12", "hero has no deck/standfirst paragraph")
        if find_first(article, "footer", cls="rr-footer") is None:
            self.warn("D11", "missing <footer class=\"rr-footer\">")

        # Key takeaways list semantics
        if takeaways is not None:
            lists = [ol for ol in find_all(takeaways, "ol")]
            if lists and "rr-takeaways__list" not in lists[0].classes():
                self.warn("D06", "takeaways list should use class rr-takeaways__list")

        # Figures, SVGs, images, tables ---------------------------------------
        figures = find_all(article, "figure")
        self.metrics["figures"] = len(figures)
        chart_count = image_count = table_count = svg_count = 0
        fig_without_source: list[str] = []
        for fig in figures:
            cap = next((c for c in fig.children if isinstance(c, Node) and c.tag == "figcaption"), None)
            if cap is None and not any(c.tag == "figcaption" for c in iter_elements(fig)):
                self.err("V02", f"<figure> has no <figcaption>: {squash(text_of(fig))[:60]!r}")
            elif not squash(text_of(cap)) if cap is not None else not squash(text_of(fig)):
                self.err("V02", "<figure> has an empty <figcaption>")
            src_el = next((el for el in iter_elements(fig) if has_class(el, "rr-fig__source")), None)
            if src_el is None or not squash(text_of(src_el)):
                label = squash(text_of(cap))[:60] if cap is not None else ""
                fig_without_source.append(label or "<figure>")
            imgs = find_all(fig, "img")
            if imgs:
                image_count += len(imgs)
                cap_text = text_of(cap) if cap is not None else ""
                if "ai-generated" not in cap_text.lower() and "ai generated" not in cap_text.lower():
                    self.err("V08", "an <img> figure must state 'AI-generated' in its figcaption (never present synthetic imagery as a photo or evidence)")
            if any("rr-chart" in el.classes() for el in find_all(fig, "svg")):
                chart_count += 1
        if fig_without_source:
            self.err("V03", f"figure(s) missing a non-empty .rr-fig__source line: {'; '.join(fig_without_source[:4])}")
        if len(figures) < args.min_visuals:
            self.err("V01", f"only {len(figures)} figure(s); this report needs at least {args.min_visuals} visuals wrapped in <figure> (charts, diagrams, AI illustrations)")

        for img in find_all(article, "img"):
            if img.get("alt") is None:
                self.err("V07", "<img> is missing alt text")
            elif not (img.get("alt") or "").strip():
                self.warn("V07", "<img alt=\"\"> is empty — describe informative images")
            for dim in ("width", "height"):
                if not re.fullmatch(r"\d+", (img.get(dim) or "").strip()):
                    self.err("V07", f"<img> needs numeric {dim} and height attributes to prevent layout shift")
                    break

        for svg in find_all(article, "svg"):
            svg_count += 1
            decorative = (svg.get("aria-hidden") or "").lower() == "true"
            is_chart = "rr-chart" in svg.classes()
            if decorative:
                if is_chart:
                    self.err("V04", "chart <svg> must not be aria-hidden — it carries data")
                continue
            label = (svg.get("aria-label") or "").strip()
            labelledby = (svg.get("aria-labelledby") or "").split()
            names_from_ids = [squash(text_of(el)) for s in labelledby for el in iter_elements(doc.root) if el.get("id") == s]
            if not label and not any(names_from_ids):
                self.err("V04", f"<svg> needs role=\"img\" plus aria-label or aria-labelledby (or aria-hidden=\"true\" if decorative): {squash(text_of(svg))[:50]!r}")
            if (svg.get("role") or "") != "img" and not decorative:
                self.err("V04", "<svg> is missing role=\"img\"")
            title_children = [c for c in svg.children if isinstance(c, Node) and c.tag == "title"]
            desc_children = [c for c in svg.children if isinstance(c, Node) and c.tag == "desc"]
            if not title_children and not label:
                self.warn("V05", "<svg role=\"img\"> has no <title> child (use aria-label or add one)")
            if not desc_children and not (svg.get("aria-describedby") or "").strip():
                if is_chart:
                    self.err("V05", "chart <svg> must include <title> and <desc> (run scripts/make_chart.py)")
                else:
                    self.warn("V05", "<svg role=\"img\"> has no <desc> child describing the diagram")
            if is_chart:
                if not (svg.get("viewbox") or "").strip():
                    self.err("V05", "chart <svg> needs a viewBox so it scales responsively")
                if not title_children:
                    self.err("V05", "chart <svg> needs a <title> child")
                if not desc_children:
                    self.err("V05", "chart <svg> needs a <desc> child")
        self.metrics["charts"] = chart_count
        self.metrics["images"] = image_count
        self.metrics["svgs"] = svg_count
        self.metrics["diagram_figures"] = max(0, len(figures) - chart_count - image_count)

        for table in find_all(article, "table"):
            table_count += 1
            cap = next((c for c in table.children if isinstance(c, Node) and c.tag == "caption"), None)
            if cap is None and not (table.get("aria-label") or "").strip():
                self.err("V09", "<table> needs a <caption> (or aria-label) stating what it shows")
            if not any(a.tag == "div" and "rr-table-wrap" in a.classes() for a in ancestors(table) if a.tag != "#document"):
                self.warn("V09", "wrap <table> in <div class=\"rr-table-wrap\"> so wide tables scroll on mobile")
            ths = find_all(table, "th")
            if ths and not all((th.get("scope") or "") in {"col", "row"} for th in ths):
                self.warn("V09", "every <th> should declare scope=\"col\" or scope=\"row\"")
            if ths and not find_all(table, "thead"):
                self.warn("V09", "<table> with header cells should wrap them in <thead>")
        self.metrics["tables"] = table_count
        self.metrics["stats"] = len(find_all(article, cls="rr-stat"))
        self.metrics["callouts"] = len([el for el in iter_elements(article) if "rr-callout" in el.classes()])

        # Sources & citations ---------------------------------------------------
        sources_sec = next((s for s in sections if s.get("id") == "rr-sources"), None) or find_first(main, cls="rr-sources")
        sources_list = find_first(article, "ol", cls="rr-sources")
        cited_counts: dict[str, int] = {}
        for a in all_anchors:
            href = (a.get("href") or "").strip()
            target = local_target(href)
            if target and SRC_ID_RE.match(target):
                cited_counts[target] = cited_counts.get(target, 0) + 1
        total_cites = sum(cited_counts.values())
        self.metrics["inline_citations"] = total_cites
        if sources_sec is None or sources_list is None:
            self.err("R01", "missing Sources section with <ol class=\"rr-sources\">")
            self.metrics["sources"] = 0
        else:
            items = [li for li in find_all(sources_list, "li") if li.parent is sources_list]
            self.metrics["sources"] = len(items)
            if len(items) < args.min_sources:
                self.err("R02", f"only {len(items)} source(s); this report needs at least {args.min_sources} cited sources")
            uncited: list[str] = []
            for idx, li in enumerate(items, start=1):
                expected = f"src-{idx}"
                if (li.get("id") or "") != expected:
                    self.err("R03", f"source #{idx} must have id=\"{expected}\" (found id={(li.get('id') or None)!r})")
                external = [a for a in find_all(li, "a") if (a.get("href") or "").startswith(("http://", "https://"))]
                if not external:
                    self.err("R04", f"source #{idx} has no external http(s) link")
                meta_el = next((el for el in iter_elements(li) if has_class(el, "rr-sources__meta") and squash(text_of(el))), None)
                if meta_el is None and not re.search(r"accessed\s+\d", text_of(li), re.I):
                    self.warn("R04", f"source #{idx} has no access-date note (wrap it in <span class=\"rr-sources__meta\">Accessed <date></span>)")
                if cited_counts.get(expected, 0) == 0:
                    uncited.append(expected)
            if uncited:
                shown = ", ".join(uncited[:6]) + (f" (+{len(uncited) - 6})" if len(uncited) > 6 else "")
                self.warn("R06", f"source(s) listed but never cited inline: {shown}")
            if total_cites == 0:
                self.err("R05", "no inline citations found (use <a class=\"rr-cite\" href=\"#src-1\">[1]</a>)")
            uncited_sections = []
            for sec in sections:
                sid = sec.get("id") or ""
                if sid in {"rr-takeaways", "rr-method", "rr-sources"}:
                    continue
                has_cite = any(SRC_ID_RE.match(local_target((a.get("href") or "").strip()) or "") for a in find_all(sec, "a"))
                if not has_cite:
                    uncited_sections.append(sid or "<section>")
            if uncited_sections and total_cites:
                self.warn("R07", f"body section(s) without an inline citation: {', '.join(uncited_sections)}")

        # Dates in sources
        for t in find_all(article, "time"):
            dt = (t.get("datetime") or "").strip()
            if dt and not re.match(r"^\d{4}(-\d{2}(-\d{2})?)?$", dt):
                self.warn("A06", f"odd <time datetime=\"{dt}\"> — use YYYY-MM-DD")

        # Language/readability metrics ------------------------------------------
        visible_main = text_of(main)
        words = len(re.findall(r"\S+", visible_main))
        self.metrics["words"] = words
        self.metrics["read_minutes"] = max(1, round(words / 220))

        # Size metrics ------------------------------------------------------------
        try:
            size = os.path.getsize(self.path)
        except OSError:
            size = len(raw.encode("utf-8"))
        self.metrics["bytes"] = size
        if size > 12 * 1024 * 1024:
            self.err("Z01", f"file is {size / 1048576:.1f} MB; keep the report under 12 MB")
        elif size > 3 * 1024 * 1024:
            self.warn("Z01", f"file is {size / 1048576:.1f} MB; consider downscaling embedded images (target < 3 MB)")
        image_payload = sum(len(m.group(0)) for m in re.finditer(r"data:image/[\w.+-]+;base64,[A-Za-z0-9+/=]+", raw_no_bom))
        self.metrics["image_payload_bytes"] = image_payload
        if image_payload > 8 * 1024 * 1024:
            self.err("Z02", f"embedded image payload is {image_payload / 1048576:.1f} MB; downscale or compress images (keep under 2.5 MB total)")
        elif image_payload > 2.5 * 1024 * 1024:
            self.warn("Z02", f"embedded image payload is {image_payload / 1048576:.1f} MB; aim for < 2.5 MB total")

        # Color scheme ---------------------------------------------------------
        color_scheme_meta = [m for m in find_all(doc, "meta") if (m.get("name") or "").lower() == "color-scheme"]
        if not color_scheme_meta and "color-scheme" not in all_css:
            self.warn("A07", "add <meta name=\"color-scheme\" content=\"light dark\"> so form controls and scrollbars follow the theme")

        self.metrics["lang"] = art_lang or html_lang
        self.metrics["dir"] = art_dir or html_dir or "ltr"


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def human_report(rep: Report, passed: bool) -> str:
    m = rep.metrics
    lines: list[str] = []
    status = "PASS" if passed else "FAIL"
    err_n, warn_n = len(rep.errors), len(rep.warnings)
    lines.append(f"research-report validation — {rep.path}")
    lines.append(f"  {status}: {err_n} error(s), {warn_n} warning(s)")
    if "body_sections" in m:
        lines.append(
            f"  Structure: {m.get('body_sections', 0)} body sections · {m.get('takeaways', 0)} takeaways · "
            f"{m.get('figures', 0)} figures (charts {m.get('charts', 0)}, images {m.get('images', 0)}, diagrams/other {m.get('diagram_figures', 0)}) · "
            f"{m.get('tables', 0)} tables · {m.get('stats', 0)} stat cards · {m.get('callouts', 0)} callouts"
        )
        lines.append(
            f"  Evidence: {m.get('sources', 0)} sources · {m.get('inline_citations', 0)} inline citations · "
            f"{m.get('words', 0):,} words (~{m.get('read_minutes', 0)} min read)"
        )
        kb = m.get("bytes", 0) / 1024
        payload = m.get("image_payload_bytes", 0) / 1024
        frag = "ok" if m.get("fragment", {}).get("present") else "MISSING"
        lines.append(
            f"  Delivery: fragment {frag} · self-contained (0 remote resources) · {m.get('external_links', 0)} source links · "
            f"{kb:,.1f} KB total ({payload:,.1f} KB images) · lang={m.get('lang', '?')} dir={m.get('dir', '?')}"
        )
    if rep.errors:
        lines.append("")
        lines.append("ERRORS")
        for code, msg in rep.errors:
            lines.append(f"  [{code}] {msg}")
    if rep.warnings:
        lines.append("")
        lines.append("WARNINGS")
        for code, msg in rep.warnings:
            lines.append(f"  [{code}] {msg}")
    if passed:
        lines.append("")
        lines.append("OK — ready to deliver. (Warnings are advisory; fix the cheap ones.)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Validate a research-report HTML file against the skill's output contract.")
    parser.add_argument("file", help="path to the report HTML file")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--min-sources", type=int, default=10, help="minimum cited sources for a standard report (default 10)")
    parser.add_argument("--min-visuals", type=int, default=3, help="minimum <figure> visuals (default 3)")
    parser.add_argument("--min-body-sections", type=int, default=3, help="minimum body sections excluding takeaways/method/sources (default 3)")
    parser.add_argument("--min-takeaways", type=int, default=3, help="minimum key-takeaway bullets (default 3)")
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = parser.parse_args(argv)

    try:
        with open(args.file, "rb") as fh:
            data = fh.read()
        raw = data.decode("utf-8-sig")
    except FileNotFoundError:
        print(f"error: file not found: {args.file}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: could not read {args.file}: {exc}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(f"error: {args.file} is not UTF-8 text", file=sys.stderr)
        return 2

    rep = Report(args.file)
    try:
        rep.validate(raw, args)
    except Exception as exc:  # noqa: BLE001 - report parser failures cleanly
        print(f"error: validator could not parse {args.file}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    passed = not rep.errors and not (args.strict and rep.warnings)

    if args.json:
        payload = {
            "file": args.file,
            "passed": passed,
            "errors": [{"code": c, "message": m} for c, m in rep.errors],
            "warnings": [{"code": c, "message": m} for c, m in rep.warnings],
            "metrics": rep.metrics,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(human_report(rep, passed))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
