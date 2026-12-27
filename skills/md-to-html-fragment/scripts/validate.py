#!/usr/bin/env python3
"""Validate standalone/fragment HTML from the md-to-html-fragment skill.

Usage:
  python validate.py FILE [FILE ...] [--fragment FRAGMENT.html]
                          [--source SOURCE.md] [--custom-css FILE]
                          [--browser] [--json]

Checks the standalone/fragment contract, @scope conformance, CSS scoping and
at-rule allowlist, ID uniqueness and reference resolution, offline security,
JS-off content, lang/dir and RTL rules, alt/captions/table scopes, math
fallback, chart/data consistency, placeholders, determinism (with --source)
and size. Stdlib only; makes no network requests and never installs tools.

Exit codes: 0 = pass (warnings allowed), 1 = errors found, 2 = unreadable/usage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import build as builder  # noqa: E402

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
RTL_LANGS = {"ar", "he", "fa", "ur", "yi", "ps", "sd", "ug", "dv", "ckb"}
BANNED_TAGS = {"iframe", "object", "embed", "form", "base", "link", "meta", "head", "body", "html"}
PLACEHOLDER_RE = re.compile(r"\[REPLACE:|\{\{[^{}\n]+\}\}|\b(?:TODO|TBD|FIXME)\b")
SCRIPT_FORBIDDEN = [
    (r"\bfetch\s*\(", "fetch"),
    (r"XMLHttpRequest", "XMLHttpRequest"),
    (r"\bWebSocket\b", "WebSocket"),
    (r"\bEventSource\b", "EventSource"),
    (r"sendBeacon", "sendBeacon"),
    (r"\bimport\s*\(", "dynamic import"),
    (r"\beval\s*\(", "eval"),
    (r"\bnew\s+Function\b", "new Function"),
    (r"innerHTML", "innerHTML"),
    (r"outerHTML", "outerHTML"),
    (r"document\.write", "document.write"),
    (r"document\.cookie", "document.cookie"),
]
SAFE_DATA_PREFIXES = ("data:image/png", "data:image/jpeg", "data:image/gif", "data:image/webp", "data:font/", "data:application/font")

# ---------------------------------------------------------------------------
# Minimal DOM built on html.parser
# ---------------------------------------------------------------------------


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
        self.doctype = None

    def handle_decl(self, decl):
        self.doctype = decl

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

    def handle_comment(self, data):
        self.stack[-1].children.append(("comment", data))


def parse_html(text):
    tb = TreeBuilder()
    try:
        tb.feed(text)
        tb.close()
    except Exception:
        pass
    return tb


def iter_elements(node):
    for child in node.children:
        if isinstance(child, Node):
            yield child
            yield from iter_elements(child)


def raw_text(node, skip=("script", "style")):
    parts = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        elif isinstance(child, tuple):
            continue
        elif child.tag not in skip:
            parts.append(raw_text(child, skip))
    return "".join(parts)


def raw_content(node):
    """Text including script/style content."""
    parts = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        elif isinstance(child, Node):
            parts.append(raw_content(child))
    return "".join(parts)


def is_comment(child):
    return isinstance(child, tuple) and child[0] == "comment"


def element_children(node):
    return [c for c in node.children if isinstance(c, Node)]


# ---------------------------------------------------------------------------
# CSS tokenizer/parser
# ---------------------------------------------------------------------------


def strip_css_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def find_matching_brace(text, open_idx):
    depth = 0
    i = open_idx
    quote = None
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def parse_css_items(text):
    items = []
    i = 0
    n = len(text)
    while i < n:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        if text[i] == "}":
            i += 1
            continue
        if text[i] == "@":
            m = re.match(r"@([A-Za-z-]+)", text[i:])
            if not m:
                i += 1
                continue
            name = m.group(1).lower()
            j = i + m.end()
            quote = None
            paren = 0
            while j < n:
                ch = text[j]
                if quote:
                    if ch == "\\":
                        j += 2
                        continue
                    if ch == quote:
                        quote = None
                elif ch in "\"'":
                    quote = ch
                elif ch == "(":
                    paren += 1
                elif ch == ")":
                    paren = max(0, paren - 1)
                elif ch in "{;" and paren == 0:
                    break
                j += 1
            prelude = text[i + m.end() : j].strip()
            if j < n and text[j] == ";":
                items.append({"kind": "at", "name": name, "prelude": prelude, "block": None})
                i = j + 1
                continue
            if j < n and text[j] == "{":
                close = find_matching_brace(text, j)
                if close == -1:
                    items.append({"kind": "at", "name": name, "prelude": prelude, "block": text[j + 1 :]})
                    break
                items.append({"kind": "at", "name": name, "prelude": prelude, "block": text[j + 1 : close]})
                i = close + 1
                continue
            i = j + 1
            continue
        # qualified rule
        quote = None
        j = i
        while j < n:
            ch = text[j]
            if quote:
                if ch == "\\":
                    j += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in "\"'":
                quote = ch
            elif ch == "{":
                break
            j += 1
        if j >= n:
            break
        selector = text[i:j].strip()
        close = find_matching_brace(text, j)
        if close == -1:
            items.append({"kind": "rule", "selector": selector, "body": text[j + 1 :]})
            break
        items.append({"kind": "rule", "selector": selector, "body": text[j + 1 : close]})
        i = close + 1
    return items


# ---------------------------------------------------------------------------
# Validation engine
# ---------------------------------------------------------------------------


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.metrics = {
            "files": 0,
            "bytes": 0,
            "headings": 0,
            "links": 0,
            "images": 0,
            "tables": 0,
            "figures": 0,
            "charts": 0,
            "diagrams": 0,
        }

    def err(self, code, message, file=None, detail=None):
        item = {"code": code, "message": message}
        if file:
            item["file"] = file
        if detail is not None:
            item["detail"] = detail
        self.errors.append(item)

    def warn(self, code, message, file=None, detail=None):
        item = {"code": code, "message": message}
        if file:
            item["file"] = file
        if detail is not None:
            item["detail"] = detail
        self.warnings.append(item)


def check_css_urls(css, report, file, code="remote-resource"):
    for m in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", css, flags=re.I | re.S):
        inner = m.group(2).strip()
        if inner.lower().startswith("data:"):
            continue
        report.err(code, f"remote or disallowed url() in CSS: {inner[:80]}", file)


def check_custom_props(body, hash_value, report, file, where="css"):
    prefix = f"--md-{hash_value}-"
    for m in re.finditer(r"(--[A-Za-z0-9_-]+)\s*:", body):
        if not m.group(1).startswith(prefix):
            report.err("unprefixed-custom-property", f"{where}: custom property {m.group(1)} is not hash-prefixed", file)
    for m in re.finditer(r"var\(\s*(--[A-Za-z0-9_-]+)", body):
        if not m.group(1).startswith(prefix):
            report.err("unprefixed-custom-property", f"{where}: var({m.group(1)}) is not hash-prefixed", file)


def validate_selector(selector, hash_value, report, file):
    for raw_sel in selector.split(","):
        sel = raw_sel.strip()
        if not sel:
            continue
        if sel == "*" or re.search(r"(^|[\s>+~])(html|body|:root)(?=$|[\s>+~.:#\[])", sel, re.I):
            report.err("css-global-selector", f"selector targets a global element or reset: {sel[:100]}", file)
        # The top-level @scope start is the fragment root; inside it :scope is
        # the only selector that matches the root itself (a .mdoc[...] selector
        # inside @scope would silently fail to style the root).
        if not re.match(r"^:scope(?![\w-])", sel):
            report.err("css-scope", f"selector must begin with :scope (the fragment root inside @scope): {sel[:100]}", file)
        for cm in re.finditer(r"(?<![\w-])\.([A-Za-z_][\w-]*)", sel):
            name = cm.group(1)
            if name == "mdoc" and sel[: cm.start()].endswith(":scope"):
                continue
            if not name.startswith(f"md-{hash_value}-"):
                report.err("unprefixed-selector-class", f"selector class is not hash-prefixed: .{name}", file)
        if re.search(r"#[A-Za-z_][\w-]*", sel):
            report.err("css-id-selector", f"ID selector found in fragment CSS: {sel[:100]}", file)


def validate_nested_css(inner, root_selector, hash_value, report, file, in_scope=True, depth=0):
    allowed = {
        "media": {"media"},
        "supports": {"supports"},
        "container": {"container"},
        "keyframes": set(),
        "font-face": set(),
        "property": set(),
        "layer": {"layer"},
    }
    for item in parse_css_items(inner):
        if item["kind"] == "rule":
            if not in_scope:
                report.err("css-unscoped-rule", f"style rule outside the mandatory top-level @scope wrapper: {item['selector'][:80]}", file)
            validate_selector(item["selector"], hash_value, report, file)
            check_css_urls(item["body"], report, file)
            check_custom_props(item["body"], hash_value, report, file)
        else:
            name = item["name"]
            if name not in allowed:
                report.err("css-atrule", f"disallowed at-rule in fragment CSS: @{name}", file)
                continue
            if name in ("media", "supports", "container"):
                if item["block"] is not None:
                    validate_nested_css(item["block"], root_selector, hash_value, report, file, in_scope=in_scope, depth=depth + 1)
            elif name == "keyframes":
                keyname = item["prelude"].strip().split()[0] if item["prelude"].strip() else ""
                if not keyname.startswith(f"md-{hash_value}-"):
                    report.err("unprefixed-keyframes", f"@keyframes name is not hash-prefixed: {keyname!r}", file)
            elif name == "font-face":
                block = item.get("block") or ""
                check_css_urls(block, report, file)
                m = re.search(r"font-family\s*:\s*['\"]?([^;'\"]+)", block)
                if m and not m.group(1).strip().startswith(f"md-{hash_value}-"):
                    report.err("unprefixed-font-family", f"@font-face font-family is not hash-prefixed: {m.group(1).strip()}", file)
            elif name == "property":
                if not item["prelude"].strip().startswith(f"--md-{hash_value}-"):
                    report.err("unprefixed-property", f"@property name is not hash-prefixed: {item['prelude'].strip()}", file)
            elif name == "layer":
                names = [n.strip() for n in item["prelude"].split(",") if n.strip()]
                for n in names:
                    if not n.startswith(f"md-{hash_value}-"):
                        report.err("unprefixed-layer", f"@layer name is not hash-prefixed: {n}", file)
                if item["block"] is not None:
                    for sub in parse_css_items(item["block"]):
                        if sub["kind"] == "rule":
                            validate_selector(sub["selector"], hash_value, report, file)
                            check_css_urls(sub["body"], report, file)
                            check_custom_props(sub["body"], hash_value, report, file)
                        else:
                            report.err("css-atrule", f"unexpected nested at-rule in @layer: @{sub['name']}", file)


def validate_fragment_css(css, hash_value, report, file):
    css = strip_css_comments(css)
    root_selector = f'.mdoc[data-md-fragment="md-{hash_value}"]'
    items = parse_css_items(css)
    if not re.search(r"@media\s+print\b", css, re.I):
        report.err("print-css", "fragment <style> must include a @media print block", file)
    scopes = [i for i in items if i["kind"] == "at" and i["name"] == "scope"]
    if len(scopes) != 1:
        report.err("css-scope", f"fragment <style> must contain exactly one top-level @scope block (found {len(scopes)})", file)
    for item in items:
        if item["kind"] == "rule":
            report.err("css-unscoped-rule", f"style rule outside the mandatory top-level @scope wrapper: {item['selector'][:80]}", file)
            validate_selector(item["selector"], hash_value, report, file)
            check_css_urls(item["body"], report, file)
            check_custom_props(item["body"], hash_value, report, file)
            continue
        name = item["name"]
        if name == "scope":
            prelude = re.sub(r"\s+", " ", item["prelude"].strip())
            if prelude != f"({root_selector})":
                report.err(
                    "css-scope-prelude",
                    f"top-level @scope must start with the fragment root selector ({root_selector}): {item['prelude'][:80] or '(missing)'}",
                    file,
                )
            if item["block"] is not None:
                validate_nested_css(item["block"], root_selector, hash_value, report, file, in_scope=True)
        elif name == "keyframes":
            keyname = item["prelude"].strip().split()[0] if item["prelude"].strip() else ""
            if not keyname.startswith(f"md-{hash_value}-"):
                report.err("unprefixed-keyframes", f"@keyframes name is not hash-prefixed: {keyname!r}", file)
        elif name == "font-face":
            block = item.get("block") or ""
            check_css_urls(block, report, file)
            m = re.search(r"font-family\s*:\s*['\"]?([^;'\"]+)", block)
            if m and not m.group(1).strip().startswith(f"md-{hash_value}-"):
                report.err("unprefixed-font-family", f"@font-face font-family is not hash-prefixed: {m.group(1).strip()}", file)
        elif name == "property":
            if not item["prelude"].strip().startswith(f"--md-{hash_value}-"):
                report.err("unprefixed-property", f"@property name is not hash-prefixed: {item['prelude'].strip()}", file)
        elif name == "layer":
            if item["block"] is not None:
                report.err("css-unscoped-rule", "@layer block containing rules must sit inside @scope", file)
            for n in [x.strip() for x in item["prelude"].split(",") if x.strip()]:
                if not n.startswith(f"md-{hash_value}-"):
                    report.err("unprefixed-layer", f"@layer name is not hash-prefixed: {n}", file)
        else:
            report.err("css-atrule", f"disallowed top-level at-rule in fragment CSS: @{name}", file)
    def parse_hex(color: str):
        h = color.lstrip("#")
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        if len(h) != 6 or not re.search(r"[0-9a-fA-F]{6}", h):
            return None
        return h

    def relative_lum(hex_color: str) -> float:
        h = parse_hex(hex_color)
        if h is None:
            return 0.0
        vals = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        vals = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in vals]
        return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]

    def contrast(fg: str, bg: str) -> float:
        a, b = relative_lum(fg), relative_lum(bg)
        if a < b:
            a, b = b, a
        return (a + 0.05) / (b + 0.05)

    token_values = {}
    for m in re.finditer(r"--md-" + re.escape(hash_value) + r"-([A-Za-z0-9_]+)\s*:\s*(#[0-9A-Fa-f]{3,8})", css):
        token_values.setdefault(m.group(1), []).append(m.group(2))
    pairs = (("ink", "bg", 4.5), ("muted", "bg", 4.5), ("accent", "bg", 4.5), ("accent_ink", "accent", 4.5), ("code_ink", "code_bg", 3.0), ("ink", "surface", 4.5))
    for fg_key, bg_key, minimum in pairs:
        fg_vals = token_values.get(fg_key, [])
        bg_vals = token_values.get(bg_key, [])
        for i in range(min(len(fg_vals), len(bg_vals))):
            if contrast(fg_vals[i], bg_vals[i]) < minimum:
                report.err("token-contrast", f"token pair {fg_key}/{bg_key} #{i + 1} contrast is below {minimum}:1 ({fg_vals[i]} on {bg_vals[i]})", file)
                break

    if "letter-spacing" in css:
        report.warn("rtl-letter-spacing", "letter-spacing is discouraged for Arabic/RTL text", file)


def validate_shell_css(css, report, file):
    css = strip_css_comments(css)
    if "@import" in css:
        report.err("shell-css", "shell CSS must not use @import", file)
    check_css_urls(css, report, file)

    def walk(inner):
        for item in parse_css_items(inner):
            if item["kind"] == "rule":
                for raw_sel in item["selector"].split(","):
                    sel = raw_sel.strip()
                    if not re.match(r"^(html|body|:root)(?=$|[\s:.#\[])", sel, re.I):
                        report.err("shell-css", f"shell CSS selector must target html/body/@page only: {sel[:80]}", file)
                check_css_urls(item["body"], report, file)
            else:
                name = item["name"]
                if name in ("media", "supports"):
                    if item["block"] is not None:
                        walk(item["block"])
                elif name == "page":
                    if item.get("block"):
                        check_css_urls(item["block"], report, file)
                        if re.search(r"@import", item["block"], re.I):
                            report.err("shell-css", "@page block may not @import", file)
                else:
                    report.err("shell-css", f"disallowed at-rule in shell CSS: @{name}", file)

    walk(css)


def validate_svg_accessible(node, ids, report, file):
    if node.get("aria-hidden") == "true":
        return
    if node.get("role") != "img":
        report.err("svg-accessible", "SVG must be aria-hidden='true' or role='img' with a title/desc reference", file)
        return
    labelled = node.get("aria-labelledby")
    titles = [c for c in iter_elements(node) if c.tag == "title"]
    descs = [c for c in iter_elements(node) if c.tag == "desc"]
    if labelled:
        for token in labelled.split():
            if token not in ids:
                report.err("unresolved-ref", f"aria-labelledby references missing id: {token}", file)
        if not titles and not any(t in {x.get("id") for x in titles + descs} for t in labelled.split()):
            report.err("svg-accessible", "SVG role=img is missing an accessible title", file)
    elif not titles:
        report.err("svg-accessible", "SVG role=img needs a <title> or aria-labelledby", file)


def validate_fragment_html(text, report, file, expected_hash=None):
    tb = parse_html(text)
    root = tb.root
    top = element_children(root)
    # No document tags in a fragment
    if re.search(r"<!doctype|<html\b|<head\b|<body\b|<base\b|<link\b|<meta\b", text, re.I):
        report.err("document-tag-in-fragment", "fragment must not contain doctype/html/head/body/base/link/meta", file)
    if len(top) != 1:
        report.err("fragment-root", f"fragment must contain exactly one root element (found {len(top)})", file)
        if not top:
            return
    root_el = top[0]
    if root_el.tag != "article" or "mdoc" not in root_el.classes():
        report.err("fragment-root", "fragment root must be <article class=\"mdoc\">", file)
    frag_attr = root_el.get("data-md-fragment", "")
    m = re.match(r"^md-([0-9a-f]{8})$", frag_attr or "")
    if not m:
        report.err("fragment-root", "root needs data-md-fragment=\"md-<8 hex hash>\"", file)
        hash_value = expected_hash or "00000000"
    else:
        hash_value = m.group(1)
        if expected_hash and hash_value != expected_hash:
            report.err("source-hash", f"root document hash {hash_value} does not match source hash {expected_hash}", file)
    preset = root_el.get("data-preset", "")
    if preset not in builder.PRESETS:
        report.err("root-attributes", f"root data-preset must be one of {', '.join(builder.PRESETS)}", file)
    lang = (root_el.get("lang") or "").strip()
    dir_value = (root_el.get("dir") or "").strip().lower()
    if not lang:
        report.err("lang-dir", "root is missing lang", file)
    if dir_value not in ("ltr", "rtl"):
        report.err("lang-dir", "root must have dir=\"ltr\" or dir=\"rtl\"", file)
    base_lang = lang.lower().split("-")[0]
    if base_lang in RTL_LANGS and dir_value != "rtl":
        report.err("lang-dir", f"language {lang} requires dir=\"rtl\" on the root", file)
    if dir_value == "rtl" and base_lang not in RTL_LANGS:
        report.warn("lang-dir", f"dir=rtl with non-RTL language tag {lang}", file)
    if root_el.get("data-theme") not in (None, "light", "dark"):
        report.err("root-attributes", "root data-theme must be light or dark when present", file)

    children = element_children(root_el)
    if not children or children[0].tag != "style":
        report.err("style-first", "the root's first child must be a <style> element", file)
    style_nodes = [n for n in iter_elements(root_el) if n.tag == "style"]
    if len(style_nodes) != 1:
        report.err("style-count", f"fragment must contain exactly one <style> element (found {len(style_nodes)})", file)
    script_nodes = [n for n in iter_elements(root_el) if n.tag == "script"]
    if len(script_nodes) > 1:
        report.err("script-count", f"fragment may contain at most one <script> (found {len(script_nodes)})", file)
    if script_nodes:
        if children[-1] is not script_nodes[0]:
            report.err("script-last", "the optional <script> must be the last element child of the root", file)
        if script_nodes[0].get("src"):
            report.err("external-script", "fragment script must be inline (no src)", file)
        script_text = raw_content(script_nodes[0])
        for pattern, label in SCRIPT_FORBIDDEN:
            if re.search(pattern, script_text):
                report.err("script-unsafe", f"fragment script uses disallowed API: {label}", file)

    css_text = raw_content(style_nodes[0]) if style_nodes else ""
    validate_fragment_css(css_text, hash_value, report, file)

    # Attributes, IDs, classes
    ids = []
    id_counts = {}
    banned_found = set()
    for el in iter_elements(root_el):
        tag = el.tag
        if tag in BANNED_TAGS:
            banned_found.add(tag)
        for name in el.attrs:
            if name.lower().startswith("on") and len(name) > 2:
                report.err("inline-handler", f"inline event handler attribute found: {name}", file)
        for url_attr in ("href", "src", "action", "formaction", "poster", "data"):
            if url_attr in el.attrs:
                val = (el.attrs.get(url_attr) or "").strip()
                low = val.lower()
                scheme_m = re.match(r"^([a-z][a-z0-9+.-]*):", low)
                scheme = scheme_m.group(1) if scheme_m else None
                if tag == "a" and url_attr == "href":
                    if scheme and scheme not in ("http", "https", "mailto"):
                        report.err("unsafe-url", f"disallowed anchor URL scheme in {tag}[{url_attr}]: {val[:60]}", file)
                elif scheme:
                    if scheme == "data":
                        if not low.startswith(SAFE_DATA_PREFIXES) or url_attr == "href":
                            report.err("unsafe-url", f"dangerous data: URL in {tag}[{url_attr}]", file)
                    elif scheme not in ("http", "https", "mailto"):
                        report.err("unsafe-url", f"disallowed URL scheme in {tag}[{url_attr}]: {val[:60]}", file)
                if url_attr == "src" and re.match(r"^(https?:)?//", low):
                    report.err("remote-resource", f"remote src not allowed offline: {val[:80]}", file)
                if url_attr == "href" and tag not in ("a",) and re.match(r"^(https?:)?//", low):
                    report.err("remote-resource", f"remote href not allowed offline: {val[:80]}", file)
                if url_attr == "src" and low.startswith("/") and not low.startswith("//"):
                    report.err("remote-resource", f"absolute local src not allowed: {val[:80]}", file)
        if tag in ("iframe", "object", "embed", "form"):
            report.err("banned-tag", f"banned element in fragment: <{tag}>", file)
        if "style" in el.attrs and re.search(r"url\(\s*['\"]?(https?:)?//", el.attrs["style"], re.I):
            report.err("remote-resource", "remote url() in inline style attribute", file)
        classes = (el.attrs.get("class") or "").split()
        for cls in classes:
            allowed = cls == "mdoc" and el is root_el
            allowed = allowed or cls.startswith(f"md-{hash_value}-")
            allowed = allowed or bool(re.match(r"^language-[A-Za-z0-9_+-]+$", cls))
            if not allowed:
                report.err("unprefixed-class", f"class is not hash-prefixed: {cls!r}", file)
        if "id" in el.attrs:
            el_id = el.attrs["id"]
            if not el_id.startswith(f"mdoc-{hash_value}-"):
                report.err("unprefixed-id", f"id is not hash-prefixed: {el_id}", file)
            if el_id in id_counts:
                report.err("duplicate-id", f"duplicate id: {el_id}", file)
            id_counts[el_id] = id_counts.get(el_id, 0) + 1
            ids.append(el_id)
    id_set = set(ids)
    if banned_found:
        for tag in sorted(banned_found):
            report.err("banned-tag", f"fragment contains banned <{tag}> element", file)

    # RTL checks
    if dir_value == "rtl":
        if ":lang(ar)" not in css_text and language_is_ar(lang):
            report.err("rtl-css", "Arabic fragment CSS is missing :lang(ar) styling", file)
        if "letter-spacing" in css_text:
            report.err("rtl-letter-spacing", "fragment CSS uses letter-spacing for RTL content", file)
        if re.search(r"text-align\s*:\s*justify", css_text, re.I):
            report.err("rtl-justify", "fragment CSS uses text-align: justify for RTL content", file)
        if re.search(r"\bdirection\s*:", css_text):
            report.err("rtl-direction-property", "fragment CSS uses the direction property instead of dir", file)
        for el in iter_elements(root_el):
            if el.tag == "pre" and (el.get("dir") or "").lower() != "ltr":
                report.err("rtl-isolation", "<pre> must have dir=\"ltr\" in RTL documents", file)
            if el.tag == "code" and (el.get("dir") or "").lower() != "ltr":
                report.err("rtl-isolation", "<code> must have dir=\"ltr\" in RTL documents", file)

    # References, accessibility, content checks
    headings = []
    metrics = {"headings": 0, "links": 0, "images": 0, "tables": 0, "figures": 0, "charts": 0, "diagrams": 0}
    for el in iter_elements(root_el):
        tag = el.tag
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            headings.append((int(tag[1]), raw_text(el).strip()))
            metrics["headings"] += 1
        if tag == "a":
            metrics["links"] += 1
            href = el.get("href")
            if href is not None and href.startswith("#"):
                target = unquote(href[1:])
                if target and target not in id_set:
                    report.err("unresolved-ref", f"internal link target not found: {href}", file)
        if tag == "img":
            metrics["images"] += 1
            alt = el.get("alt")
            if alt is None or not alt.strip():
                report.err("missing-alt", "<img> needs a non-empty alt attribute", file)
            if not (el.get("src") or "").strip():
                report.err("missing-src", "<img> needs a src attribute", file)
        if tag == "svg":
            validate_svg_accessible(el, id_set, report, file)
        if tag == "figure":
            metrics["figures"] += 1
            figs = [c for c in element_children(el) if c.tag == "figcaption"]
            if not figs or not raw_text(figs[0]).strip():
                report.err("missing-figcaption", "<figure> needs a non-empty <figcaption>", file)
            if el.get("data-mdoc-chart-data") is not None:
                metrics["charts"] += 1
                check_chart_figure(el, report, file)
        if tag == "table":
            metrics["tables"] += 1
            caps = [c for c in element_children(el) if c.tag == "caption"]
            if not caps or not raw_text(caps[0]).strip():
                report.err("table-structure", "<table> needs a non-empty <caption>", file)
            theads = [c for c in element_children(el) if c.tag == "thead"]
            if not theads:
                report.err("table-structure", "<table> needs a <thead>", file)
            ths = [c for c in iter_elements(el) if c.tag == "th"]
            if not ths or not all((th.get("scope") in ("col", "row")) for th in ths):
                report.err("table-structure", "<th> cells need scope=\"col\" or scope=\"row\"", file)
            parent = el.parent
            if not (parent and parent.get("role") == "region" and parent.get("tabindex") == "0" and (parent.get("aria-label") or "").strip()):
                report.err("table-wrapper", "tables must sit inside a labelled keyboard-scrollable role=region wrapper", file)
        if tag == "div" and el.get("data-mdoc-status") == "fallback":
            metrics["diagrams"] += 1
        if el.get("hidden") is not None:
            if tag != "button":
                report.err("hidden-content", f"content element <{tag}> is hidden and would disappear with JS off", file)
        for attr_name in ("aria-labelledby", "aria-describedby", "aria-controls"):
            val = el.get(attr_name)
            if val:
                for token in val.split():
                    if token not in id_set:
                        report.err("unresolved-ref", f"{attr_name} references missing id: {token}", file)
        if el.get("for"):
            if el.get("for") not in id_set:
                report.err("unresolved-ref", f"label for references missing id: {el.get('for')}", file)
        if el.get("headers"):
            for token in el.get("headers").split():
                if token not in id_set:
                    report.err("unresolved-ref", f"table headers references missing id: {token}", file)
        # figure data table wrappers are checked by parent role above

    if not headings:
        report.err("h1-count", "document needs exactly one <h1> (found 0 headings)", file)
    else:
        h1_count = sum(1 for lvl, _ in headings if lvl == 1)
        if h1_count != 1:
            report.err("h1-count", f"document needs exactly one <h1> (found {h1_count})", file)
        prev = None
        for lvl, htext in headings:
            if prev is not None and lvl > prev + 1:
                report.warn("heading-skip", f"heading level jumps from h{prev} to h{lvl} at {htext[:40]!r}", file)
            prev = lvl

    # Math fallback note
    has_math = any(
        "math-fallback" in (el.get("class") or "") or "language-math" in (el.get("class") or "")
        for el in iter_elements(root_el)
    )
    if has_math:
        note = any("math-note" in (el.get("class") or "") and raw_text(el).strip() for el in iter_elements(root_el))
        if not note:
            report.err("math-fallback", "math content needs a visible math fallback note", file)

    # Figures representing charts need source line and title
    visible_text = raw_text(root_el, skip=("script",))
    if PLACEHOLDER_RE.search(visible_text):
        report.err("placeholder", "unresolved placeholder or template marker found in content", file)
    if PLACEHOLDER_RE.search(re.sub(r"<style\b.*?</style>", "", text, flags=re.I | re.S)):
        # avoid double-reporting visible ones; catch markers in attrs/comments
        m = PLACEHOLDER_RE.search(text)
        if m and m.group(0) not in visible_text:
            report.err("placeholder", f"placeholder marker found: {m.group(0)}", file)
    for key, value in metrics.items():
        report.metrics[key] += value
    report.metrics["bytes"] += len(text.encode("utf-8"))
    if len(text.encode("utf-8")) > 1_500_000:
        report.warn("size", f"fragment is {len(text.encode('utf-8'))} bytes (> 1.5 MB budget)", file)


def language_is_ar(lang):
    return lang.lower().startswith("ar")


def fmt_num(v):
    if v is None:
        return "—"
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def check_chart_figure(figure, report, file):
    raw = figure.get("data-mdoc-chart-data") or ""
    try:
        payload = json.loads(raw)
        spec = payload.get("spec", payload)
    except Exception:
        report.err("chart-data", "figure data-mdoc-chart-data is not valid JSON", file)
        return
    # Locate visible data table values
    tables = [c for c in iter_elements(figure) if c.tag == "table"]
    if not tables:
        report.err("chart-data", "chart figure is missing its visible data table", file)
        return
    cells = [raw_text(c).strip() for t in tables for c in iter_elements(t) if c.tag in ("td", "th")]
    values = []
    if spec.get("type") in ("bar", "column", "line", "scatter"):
        for s in spec.get("series", []):
            for v in s.get("values", []):
                values.append(fmt_num(v))
    else:
        for it in spec.get("items", []):
            values.append(fmt_num(it.get("value")))
            values.append(fmt_num(it.get("low")))
            values.append(fmt_num(it.get("high")))
    for v in values:
        if v not in cells:
            report.err("chart-mismatch", f"chart data table is missing value {v}", file)
            break
    # Any SVG value label must be one of the snapshot values (catches edited SVG labels).
    allowed_values = {v for v in values if v != "—"}
    svg_nodes = [el for el in iter_elements(figure) if el.tag == "svg"]
    for svg_node in svg_nodes:
        for el in iter_elements(svg_node):
            if el.tag == "text" and "chart-value" in (el.get("class") or ""):
                text = raw_text(el).strip()
                for num in re.findall(r"-?\d+(?:[.,]\d+)?", text):
                    if num not in allowed_values:
                        report.err("chart-mismatch", f"chart SVG value label {num!r} is not in the chart data snapshot", file)
    if spec.get("generatedByAgent"):
        flag = any("agent-label" in (el.get("class") or "") for el in iter_elements(figure))
        if not flag:
            report.err("chart-label", "agent-generated chart is missing its visible label", file)
    if not svg_nodes:
        report.err("chart-data", "chart figure is missing its inline SVG", file)


# ---------------------------------------------------------------------------
# Standalone wrapper validation
# ---------------------------------------------------------------------------


def extract_fragment_from_standalone(raw):
    starts = list(re.finditer(r"<!--\s*MDOC FRAGMENT START\s*-->", raw))
    ends = list(re.finditer(r"<!--\s*MDOC FRAGMENT END\s*-->", raw))
    if len(starts) == 1 and len(ends) == 1 and starts[0].end() < ends[0].start():
        return raw[starts[0].end() : ends[0].start()].strip("\n") + "\n"
    return None


def validate_standalone(raw, report, file):
    tb = parse_html(raw)
    if not raw.lstrip().lower().startswith("<!doctype html>"):
        report.err("standalone-doctype", "standalone page must start with <!doctype html>", file)
    html_els = [el for el in iter_elements(tb.root) if el.tag == "html"]
    if len(html_els) != 1:
        report.err("standalone-skeleton", "standalone page needs one <html> element", file)
        return None
    html_el = html_els[0]
    head = next((c for c in element_children(html_el) if c.tag == "head"), None)
    body = next((c for c in element_children(html_el) if c.tag == "body"), None)
    if head is None or body is None:
        report.err("standalone-skeleton", "standalone page needs <head> and <body>", file)
        return None
    if not (html_el.get("lang") or "").strip():
        report.err("standalone-lang-dir", "<html> is missing lang", file)
    if (html_el.get("dir") or "").strip().lower() not in ("ltr", "rtl"):
        report.err("standalone-lang-dir", "<html> needs dir=\"ltr\" or \"rtl\"", file)
    metas = [c for c in iter_elements(head) if c.tag == "meta"]
    if not any((m.get("charset") or "").lower() == "utf-8" for m in metas):
        report.err("standalone-head", "<head> needs <meta charset=\"utf-8\">", file)
    if not any((m.get("name") or "").lower() == "viewport" for m in metas):
        report.err("standalone-head", "<head> needs a viewport meta", file)
    if not any((m.get("name") or "").lower() == "description" and (m.get("content") or "").strip() for m in metas):
        report.err("standalone-head", "<head> needs a non-empty description meta", file)
    titles = [c for c in element_children(head) if c.tag == "title"]
    if not titles or not raw_text(titles[0]).strip():
        report.err("standalone-head", "<head> needs a non-empty <title>", file)
    head_styles = [c for c in element_children(head) if c.tag == "style"]
    if len(head_styles) != 1:
        report.err("standalone-head", "<head> needs exactly one shell <style>", file)
    for st in head_styles:
        validate_shell_css(raw_content(st), report, file)
    # meta color-scheme before CSS if present
    cs_meta_idx = next((i for i, m in enumerate(metas) if (m.get("name") or "").lower() == "color-scheme"), None)
    style_idx = next((i for i, c in enumerate(element_children(head)) if c.tag == "style"), None)
    if cs_meta_idx is not None and style_idx is not None:
        cs_el_index = element_children(head).index(metas[cs_meta_idx])
        if cs_el_index > style_idx:
            report.err("color-scheme-order", "<meta name=\"color-scheme\"> must come before the CSS", file)
    for el in iter_elements(head):
        if el.tag == "link":
            href = (el.get("href") or "").lower()
            if href.startswith(("http:", "https:", "//")):
                report.err("remote-resource", "standalone head may not link remote stylesheets", file)
    frag = extract_fragment_from_standalone(raw)
    if frag is None:
        report.err("fragment-markers", "standalone page needs exactly one MDOC FRAGMENT START/END marker pair", file)
    return {"html": html_el, "head": head, "body": body, "fragment": frag}


def run_browser_checks(standalone_path):
    if standalone_path is None:
        return {"ran": False, "reason": "no standalone page supplied for browser checks", "results": []}
    try:
        import importlib.util

        if importlib.util.find_spec("playwright") is None:
            return {"ran": False, "reason": "local browser automation (playwright) is not installed", "results": []}
        from playwright.sync_api import sync_playwright

        url = Path(standalone_path).resolve().as_uri()
        results = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 320, "height": 800})
            requests = []
            page.on("request", lambda req: requests.append(req.url))
            page.goto(url)
            results.append({"name": "no-network-beyond-file", "passed": all(u == url for u in requests), "detail": len(requests)})
            results.append({
                "name": "reflow-320",
                "passed": bool(page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1")),
            })
            results.append({"name": "main-content", "passed": bool(page.locator("main").inner_text().strip())})
            page.emulate_media(media="print")
            results.append({"name": "print-media", "passed": bool(page.evaluate("getComputedStyle(document.querySelector('main')).display !== 'none'"))})
            ctx2 = browser.new_context(java_script_enabled=False, viewport={"width": 1280, "height": 900})
            page2 = ctx2.new_page()
            page2.goto(url)
            results.append({"name": "js-off-content", "passed": bool(page2.locator("main").inner_text().strip())})
            ctx2.close()
            browser.close()
        return {"ran": True, "reason": "", "results": results}
    except Exception as exc:
        return {"ran": False, "reason": f"local browser check failed: {exc}", "results": []}


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Validate md-to-html-fragment standalone and fragment output.")
    parser.add_argument("files", nargs="+", help="standalone and/or fragment HTML files")
    parser.add_argument("--fragment", action="append", default=[], help="additional fragment file to validate")
    parser.add_argument("--source", help="source Markdown, for hash and deterministic-rebuild checks")
    parser.add_argument("--custom-css", help="custom CSS file used at build time (for deterministic rebuild)")
    parser.add_argument("--browser", action="store_true", help="attempt optional local browser checks if available")
    parser.add_argument("--json", action="store_true", help="print a machine-readable JSON report")
    args = parser.parse_args(argv)

    report = Report()
    paths = [Path(p) for p in args.files] + [Path(p) for p in args.fragment]
    for p in paths:
        if not p.is_file():
            print(f"error: file not found: {p}", file=sys.stderr)
            return 2
    source_bytes = None
    source_hash8 = None
    source_sha = None
    source_path = None
    if args.source:
        source_path = Path(args.source)
        try:
            source_bytes = source_path.read_bytes()
        except OSError as exc:
            print(f"error: cannot read source {source_path}: {exc}", file=sys.stderr)
            return 2
        raw = source_bytes[3:] if source_bytes.startswith(b"\xef\xbb\xbf") else source_bytes
        source_sha = hashlib.sha256(raw).hexdigest()
        source_hash8 = source_sha[:8]

    seen_fragments = []
    validated_fragments = set()
    standalone_info = None
    standalone_path = None

    def validate_fragment_once(label, frag_text):
        key = frag_text.strip()
        if key in validated_fragments:
            return
        validated_fragments.add(key)
        validate_fragment_html(frag_text, report, label, expected_hash=source_hash8)

    for p in paths:
        try:
            raw = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"error: cannot read {p}: {exc}", file=sys.stderr)
            return 2
        label = str(p)
        looks_standalone = not p.name.endswith(".fragment.html") and (
            re.match(r"^\s*<!doctype\s+html", raw, re.I) or bool(re.search(r"<html[\s>]", raw, re.I))
        )
        if p.name.endswith(".fragment.html"):
            seen_fragments.append((label, raw))
            validate_fragment_once(label, raw)
        else:
            info = validate_standalone(raw, report, label)
            if info:
                standalone_info = info
                standalone_path = p
                if info.get("fragment"):
                    seen_fragments.append((label + " (embedded fragment)", info["fragment"]))
                    validate_fragment_once(label + " (embedded fragment)", info["fragment"])
                # match html lang/dir to fragment root
                if info.get("fragment"):
                    ftb = parse_html(info["fragment"])
                    ftop = element_children(ftb.root)
                    if ftop:
                        root_el = ftop[0]
                        if (info["html"].get("lang") or "") != (root_el.get("lang") or ""):
                            report.err("standalone-lang-dir", "<html lang> must match the fragment root lang", label)
                        if (info["html"].get("dir") or "") != (root_el.get("dir") or ""):
                            report.err("standalone-lang-dir", "<html dir> must match the fragment root dir", label)
        # auto-pair sibling fragment when given a standalone
        if not p.name.endswith(".fragment.html") and looks_standalone:
            sibling = p.with_suffix(".fragment.html") if p.name.endswith(".html") else None
            if sibling and sibling.is_file():
                sraw = sibling.read_text(encoding="utf-8")
                embedded = extract_fragment_from_standalone(raw)
                if embedded is not None and sraw.strip() != embedded.strip():
                    report.err("fragment-mismatch", f"sibling fragment {sibling.name} differs from the fragment embedded in {p.name}", str(sibling))
                seen_fragments.append((str(sibling), sraw))
                validate_fragment_once(str(sibling), sraw)
    report.metrics["files"] = len(paths)

    if args.custom_css:
        css_path = Path(args.custom_css)
        try:
            custom_text = css_path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot read custom CSS {css_path}: {exc}", file=sys.stderr)
            return 2
        probe_hash = "00000000"
        if standalone_info and standalone_info.get("fragment"):
            hm = re.search(r'data-md-fragment="md-([0-9a-f]{8})"', standalone_info["fragment"])
            if hm:
                probe_hash = hm.group(1)
        try:
            builder.scope_custom_css(custom_text, probe_hash)
        except ValueError as exc:
            report.err("custom-css", f"custom CSS is rejected: {exc}", str(css_path))

    # Deterministic rebuild + source-hash and translated source-hash checks
    if source_path and standalone_info is not None:
        frag = standalone_info.get("fragment")
        root_el = None
        if frag:
            ftb = parse_html(frag)
            ftops = element_children(ftb.root)
            root_el = ftops[0] if ftops else None
        if root_el is not None:
            src_hash_attr = root_el.get("data-md-source-hash")
            try:
                preset = root_el.get("data-preset") or "technical"
                lang = root_el.get("lang") or "en"
                dir_value = root_el.get("dir") or "ltr"
                digits = root_el.get("data-digits") or "western"
                rebuilt = builder.render_document(
                    source_bytes,
                    source_name=source_path.name,
                    preset=preset,
                    lang=lang,
                    dir_value=dir_value,
                    custom_css_path=Path(args.custom_css) if args.custom_css else None,
                    source_hash=src_hash_attr,
                    source_path=source_path.resolve(),
                    tools_enabled=False,
                    digits=digits,
                )
            except Exception as exc:
                report.err("nondeterministic", f"rebuild from source failed: {exc}", str(standalone_path))
            else:
                raw_standalone = standalone_path.read_text(encoding="utf-8")
                if rebuilt["standalone"] != raw_standalone:
                    report.err("nondeterministic", "standalone output does not match a deterministic rebuild from --source (or chart data differs from source)")
                if frag is not None and rebuilt["fragment"].strip() != frag.strip():
                    report.err("nondeterministic", "embedded fragment does not match a deterministic rebuild from --source")

    browser_checks = run_browser_checks(standalone_path) if args.browser else {
        "ran": False,
        "reason": "not requested",
        "results": [],
    }
    files_report = [
        {"path": str(p), "kind": "fragment" if p.name.endswith(".fragment.html") else "standalone"}
        for p in paths
    ]
    report_dict = {
        "schemaVersion": 1,
        "ok": len(report.errors) == 0,
        "files": files_report,
        "errors": report.errors,
        "warnings": report.warnings,
        "metrics": report.metrics,
        "browserChecks": browser_checks,
    }
    if args.json:
        print(json.dumps(report_dict, ensure_ascii=False, indent=2))
    else:
        for e in report.errors:
            print(f"ERROR [{e['code']}] {e.get('file', '')}: {e['message']}")
        for w in report.warnings:
            print(f"WARNING [{w['code']}] {w.get('file', '')}: {w['message']}")
        m = report.metrics
        print(
            f"checked: headings={m['headings']} links={m['links']} images={m['images']} "
            f"tables={m['tables']} figures={m['figures']} charts={m['charts']} diagrams={m['diagrams']} "
            f"bytes={m['bytes']}"
        )
        print(f"result: {'PASS' if not report.errors else 'FAIL'} ({len(report.errors)} errors, {len(report.warnings)} warnings)")
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
