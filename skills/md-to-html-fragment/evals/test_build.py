#!/usr/bin/env python3
"""Tests for scripts/build.py (stdlib unittest; black-box CLI; no network)."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdoc_testlib as T  # noqa: E402

NO_TOOLS_ENV = dict(os.environ, PATH="", PATHEXT="")


class BuildTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def _validate(self, data, extra=()):
        args = [data["outputs"]["standalone"]] + list(extra)
        cp, report = T.validate(args)
        return cp, report

    def test_basic_build_contract_and_validate(self):
        data, src = T.build_ok(self.tmp, "# Hello\n\nA paragraph with **bold** and `code`.\n")
        self.assertTrue(data["ok"])
        standalone = Path(data["outputs"]["standalone"])
        fragment_path = Path(data["outputs"]["fragment"])
        self.assertTrue(standalone.is_file() and fragment_path.is_file())
        frag = fragment_path.read_text(encoding="utf-8")
        m = re.match(r'<article class="mdoc" data-md-fragment="md-([0-9a-f]{8})" data-preset="technical" lang="en" dir="ltr">', frag)
        self.assertIsNotNone(m, frag[:200])
        h = m.group(1)
        self.assertEqual(h, data["hash"])
        # style is the first child and uses one top-level @scope pinned to the fragment root;
        # the root rule must use :scope (inside @scope, a .mdoc[...] selector does not match the root)
        self.assertRegex(frag, r'<article[^>]*>\s*<style id="mdoc-' + h + r'-fragment-style">')
        self.assertIn(f'@scope (.mdoc[data-md-fragment="md-{h}"]) {{\n:scope {{', frag)
        self.assertNotRegex(frag, r'@scope[^{]*\{\s*\.mdoc\[data-md-fragment=')
        self.assertNotRegex(frag, r"<html|<head|<body|<!doctype|<meta|<link")
        # script last child
        self.assertIsNotNone(re.search(r'<script id="mdoc-' + h + r'-fragment-script">.*?</script>\s*</article>\s*$', frag, re.S))
        # standalone wrapper
        html = standalone.read_text(encoding="utf-8")
        self.assertTrue(html.lstrip().lower().startswith("<!doctype html>"))
        self.assertIn('<meta name="color-scheme" content="light dark">', html)
        self.assertIn("<!-- MDOC FRAGMENT START -->", html)
        self.assertIn("<!-- MDOC FRAGMENT END -->", html)
        self.assertIn("<title>Hello</title>", html)
        # deterministic rebuild via --source
        cp, report = self._validate(data, ["--source", src])
        self.assertEqual(cp.returncode, 0, report)
        self.assertTrue(report["ok"])
        self.assertEqual(report["errors"], [])
        # rebuilding twice is byte-identical
        out2 = self.tmp / "again"
        cp2, data2, _ = T.build(self.tmp, "# Hello\n\nA paragraph with **bold** and `code`.\n", name="again", extra=["--out-dir", out2])
        self.assertEqual(cp2.returncode, 0)
        self.assertEqual(Path(data2["outputs"]["standalone"]).read_text(encoding="utf-8"), html)
        self.assertEqual(Path(data2["outputs"]["fragment"]).read_text(encoding="utf-8"), frag)
        # fragment-only validation also passes
        cp3, report3 = T.validate([fragment_path])
        self.assertEqual(cp3.returncode, 0, report3)

    def test_markdown_features_and_safety(self):
        md = """---
title: Feature Test
language: en
description: Feature coverage.
ignored: value
---

# Feature Test

Inline raw <span onclick="bad()">span</span> and <script>alert(1)</script> stay text.

<div onclick="evil()">block html</div>

## Foo

## Foo

## Foo 1

## !!!

## مرحبا

## Code

```python
print("hello")
```

| Name | Count |
| --- | ---: |
| Alpha | 2 |
| Beta | 3 |

- [ ] todo
- [x] done

~~gone~~ and https://example.org/path and <https://example.net>.

Math $x^2$ and

$$
a^2 + b^2 = c^2
$$

Footnote ref[^n1].

[^n1]: Footnote body.
"""
        data, src = T.build_ok(self.tmp, md)
        frag_path = Path(data["outputs"]["fragment"])
        frag = frag_path.read_text(encoding="utf-8")
        h = data["hash"]
        # raw HTML escaped: no live script/onclick attribute/tag
        self.assertNotIn("<script>alert", frag)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", frag)
        self.assertNotIn("<span onclick", frag)
        self.assertNotIn('<div onclick="evil()">', frag)
        self.assertIn('&lt;div onclick="evil()"&gt;', frag)
        # markdown features
        self.assertIn("<del>gone</del>", frag)
        self.assertIn('href="https://example.org/path"', frag)
        self.assertIn('href="https://example.net"', frag)
        self.assertIn('class="language-python"', frag)
        self.assertIn('<input type="checkbox"', frag)
        self.assertIn("<caption>Code</caption>", frag)
        self.assertIn('scope="col"', frag)
        # math fallback + note
        self.assertIn("math-fallback", frag)
        self.assertIn("math-note", frag)
        # footnotes
        self.assertIn(f'id="mdoc-{h}-fn-n1"', frag)
        self.assertIn(f'id="mdoc-{h}-fnref-n1"', frag)
        # unique heading ids with expected dedupe
        ids = re.findall(r'\bid="([^"]+)"', frag)
        self.assertEqual(len(ids), len(set(ids)), "duplicate ids")
        self.assertIn(f'id="mdoc-{h}-foo"', frag)
        self.assertIn(f'id="mdoc-{h}-foo-2"', frag)
        self.assertIn(f'id="mdoc-{h}-foo-1"', frag)
        self.assertRegex(frag, r'id="mdoc-' + h + r'-section-\d+"')
        self.assertIn("مرحبا", frag)
        # TOC exists with resolved links
        self.assertRegex(frag, r'<nav class="md-[0-9a-f]{8}-toc" aria-labelledby="mdoc-[0-9a-f]{8}-toc-title">')
        cp, report = self._validate(data, ["--source", src])
        self.assertEqual(cp.returncode, 0, report)
        self.assertTrue(report["ok"], report["errors"])
        # h1 -> h3 skip is a warning (downward only), clean build has warnings allowed
        md_skip = "# Top\n\n### Deep\n\n## Up\n"
        data2, src2 = T.build_ok(self.tmp, md_skip, name="skip")
        cp2, report2 = self._validate(data2, ["--source", src2])
        self.assertEqual(cp2.returncode, 0, report2)
        self.assertIn("heading-skip", T.warning_codes(report2))

    def test_accessibility_markup_and_js(self):
        md = "# Title\n\nBody.\n\n## Section A\n\nText.\n\n## Section B\n\nMore.\n"
        data, _ = T.build_ok(self.tmp, md)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        self.assertIn('href="#mdoc-' + data["hash"] + '-main"', frag)
        self.assertIn("<main ", frag)
        self.assertIn("<nav ", frag)
        self.assertIn("aria-labelledby=", frag)
        self.assertEqual(len(re.findall(r"<h1\b", frag)), 1)
        # theme control hidden until JS reveals it; JS is inline and safe
        self.assertRegex(frag, r'<button type="button" class="md-[0-9a-f]{8}-theme" hidden>')
        self.assertIn("themeBtn.hidden = false", frag)
        self.assertIn("root.querySelector", frag)
        for forbidden in ("fetch(", "XMLHttpRequest", "eval(", "innerHTML", "document.write"):
            self.assertNotIn(forbidden, frag)
        # no anchor/class leakage outside the hash namespace
        classes = re.findall(r'class="([^"]+)"', frag)
        tokens = {c for cl in classes for c in cl.split()}
        for tok in tokens:
            self.assertTrue(tok == "mdoc" or tok.startswith(f"md-{data['hash']}-") or tok.startswith("language-"), tok)

    def test_chart_json_and_policy_errors(self):
        spec = {
            "type": "bar",
            "title": "Requests per minute, 2026",
            "subtitle": "Synthetic fixture, 2026-01-15",
            "unit": "req/s",
            "categories": ["Q1", "Q2", "Q3"],
            "series": [
                {"name": "Alpha", "values": [10, 20, 30]},
                {"name": "Beta", "values": [5, 8, 13]},
            ],
            "source": {"name": "Fixture data", "url": "https://example.com/data", "asOf": "2026-01-15", "geography": "Global"},
            "alt": "Bar chart of requests per second by quarter.",
            "longDescription": "Alpha rises from 10 to 30 req/s while Beta rises from 5 to 13.",
            "generatedByAgent": True,
        }
        md = "# Charts\n\n## Data\n\n```chart\n" + json.dumps(spec) + "\n```\n"
        data, src = T.build_ok(self.tmp, md, env=NO_TOOLS_ENV)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        self.assertEqual(data["counts"]["charts"], 1)
        self.assertIn("<figure ", frag)
        self.assertIn('role="img"', frag)
        self.assertIn("<title ", frag)
        self.assertIn("<desc ", frag)
        self.assertIn("<table ", frag)
        self.assertIn("Agent-generated visual", frag)
        self.assertIn("data-mdoc-chart-data=", frag)
        self.assertIn("<caption>", frag)
        cp, report = self._validate(data, ["--source", src])
        self.assertEqual(cp.returncode, 0, report)

        bad_pie = dict(spec)
        bad_pie["type"] = "donut"
        bad_pie["items"] = [{"label": f"L{i}", "value": i + 1} for i in range(6)]
        cp, data_bad, _ = T.build(self.tmp, "# X\n\n## Y\n\n```chart\n" + json.dumps(bad_pie) + "\n```\n", name="badpie")
        self.assertEqual(cp.returncode, 1)
        self.assertIn("at most 5", cp.stderr)
        cp, data_missing, _ = T.build(self.tmp, "# X\n\n## Y\n\n```chart\n" + json.dumps({"type": "bar", "title": "T"}) + "\n```\n", name="badchart")
        self.assertEqual(cp.returncode, 1)

    def test_chart_csv_and_markdown_table_forms(self):
        csv_block = """```chart
type: column
title: Quarterly totals, 2026
subtitle: Demo data, 2026-01-15
unit: units
source: Internal fixture
source-url: https://example.com/source
asOf: 2026-01-15
geography: Global
alt: Column chart of quarterly totals.
longDescription: Q1 is 1, Q2 is 2.

Category,Alpha,Beta
Q1,1,4
Q2,2,5
```"""
        table_block = """```chart
type: line
title: Trend, 2026
subtitle: Demo data, 2026-01-15
unit: units
source: Internal fixture
source-url: https://example.com/source2
asOf: 2026-01-15
geography: Global
alt: Line chart of trend values.
longDescription: Values rise from 3 to 4.
---
| Category | Value |
| --- | --- |
| Q1 | 3 |
| Q2 | 4 |
```"""
        md = "# Charts\n\n## A\n\n" + csv_block + "\n\n## B\n\n" + table_block + "\n"
        data, src = T.build_ok(self.tmp, md, env=NO_TOOLS_ENV)
        self.assertEqual(data["counts"]["charts"], 2)
        cp, report = self._validate(data, ["--source", src])
        self.assertEqual(cp.returncode, 0, report)

    def test_diagram_fallbacks_when_tools_absent(self):
        md = """# Diagrams

## Mermaid

```mermaid
flowchart LR
  A[Start] --> B[End]
```

## Others

```plantuml
@startuml
Alice -> Bob
@enduml
```

```dot
digraph G { a -> b; }
```

```d2
a -> b
```
"""
        data, src = T.build_ok(self.tmp, md, name="diagrams", env=NO_TOOLS_ENV)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        self.assertEqual(data["counts"]["diagrams"], 4)
        self.assertEqual(len(data["renderers"]), 4)
        self.assertTrue(all(r["status"] == "fallback" for r in data["renderers"]))
        for kind in ("mermaid", "plantuml", "dot", "d2"):
            self.assertIn(f'data-mdoc-renderer="{kind}"', frag)
        self.assertIn("diagram-fallback", frag)
        self.assertIn("Diagram renderer unavailable", frag)
        self.assertIn("Diagram source has", frag)
        self.assertIn("language-mermaid", frag)
        cp, report = self._validate(data, ["--source", src])
        self.assertEqual(cp.returncode, 0, report)

    def test_custom_css_scoping_and_rejection(self):
        md = "# Custom\n\n## One\n\nText.\n\n## Two\n\nMore.\n"
        css = self.tmp / "custom.css"
        css.write_text("--accent: #114488;\n--radius: 6px;\n", encoding="utf-8")
        data, src = T.build_ok(self.tmp, md, extra=["--custom-css", css], env=NO_TOOLS_ENV)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        self.assertIn(f"--md-{data['hash']}-accent: #114488;", frag)
        self.assertIn(f"--md-{data['hash']}-radius: 6px;", frag)
        cp, report = self._validate(data, ["--source", src, "--custom-css", css])
        self.assertEqual(cp.returncode, 0, report)
        self.assertLess(frag.index(f"--md-{data['hash']}-accent: #114488;"), frag.index("@media print {"))

        css.write_text("a { color: #114488; }\n", encoding="utf-8")
        data2, _ = T.build_ok(self.tmp, md, name="custom2", extra=["--custom-css", css], env=NO_TOOLS_ENV)
        frag2 = Path(data2["outputs"]["fragment"]).read_text(encoding="utf-8")
        self.assertIn(":scope a { color: #114488; }", frag2)
        self.assertNotIn(f'.mdoc[data-md-fragment="md-{data2["hash"]}"] a', frag2)
        cp_plain, report_plain = T.validate([data2["outputs"]["standalone"], "--custom-css", css])
        self.assertEqual(cp_plain.returncode, 0, report_plain)
        bad_css = self.tmp / "bad-validate.css"
        bad_css.write_text("@import url(x.css);\n", encoding="utf-8")
        cp_bad, report_bad = T.validate([data2["outputs"]["standalone"], "--custom-css", bad_css])
        self.assertNotEqual(cp_bad.returncode, 0)
        self.assertIn("custom-css", T.error_codes(report_bad))

        for bad in ("a { background: url(https://example.com/x.png); }", "@import url(x.css);", "body { color: red; }", "a { color: red; "):
            css.write_text(bad, encoding="utf-8")
            cp, _, _ = T.build(self.tmp, md, name="badcss", extra=["--custom-css", css, "--out-dir", str(self.tmp / "bad")], env=NO_TOOLS_ENV)
            self.assertEqual(cp.returncode, 1, f"expected rejection for {bad!r}: {cp.stdout} {cp.stderr}")

    def test_no_overwrite_naming_and_translation_metadata(self):
        md = "# Title\n\nBody.\n"
        data1, src = T.build_ok(self.tmp, md, name="note")
        original = Path(data1["outputs"]["standalone"]).read_bytes()
        cp2, data2, _ = T.build(self.tmp, md, name="note")
        self.assertEqual(cp2.returncode, 0)
        self.assertNotEqual(data2["outputs"]["standalone"], data1["outputs"]["standalone"])
        self.assertTrue(data2["outputs"]["standalone"].endswith("-2.html"))
        self.assertEqual(Path(data1["outputs"]["standalone"]).read_bytes(), original)

        source_file = self.tmp / "source.md"
        source_file.write_text("# المصدر\n\nنص.\n", encoding="utf-8")
        cp3, data3, _ = T.build(
            self.tmp, "# ترجمة\n\nنص عربي.\n", name="translated",
            extra=["--lang", "ar", "--dir", "rtl", "--source-file", source_file, "--out-name", "report.ar"],
        )
        self.assertEqual(cp3.returncode, 0, cp3.stderr)
        self.assertTrue(data3["outputs"]["standalone"].endswith("report.ar.html"))
        self.assertTrue(data3["outputs"]["fragment"].endswith("report.ar.fragment.html"))
        sha = hashlib.sha256(source_file.read_bytes()).hexdigest()
        html = Path(data3["outputs"]["standalone"]).read_text(encoding="utf-8")
        frag = Path(data3["outputs"]["fragment"]).read_text(encoding="utf-8")
        self.assertIn(f'<meta name="mdoc-source-hash" content="{sha}">', html)
        self.assertIn(f'data-md-source-hash="{sha}"', frag)
        self.assertIn('lang="ar" dir="rtl"', frag)
        cp, report = T.validate([data3["outputs"]["standalone"]])
        self.assertEqual(cp.returncode, 0, report)

    def test_local_image_embed_and_remote_image_placeholder(self):
        # 1x1 transparent PNG
        png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
        (self.tmp / "pixel.png").write_bytes(png)
        md = "# Images\n\n## Local\n\n![Pixel](pixel.png)\n\n## Remote\n\n![Remote](https://example.com/remote.png)\n"
        data, src = T.build_ok(self.tmp, md, env=NO_TOOLS_ENV)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        self.assertIn('src="data:image/png;base64,', frag)
        self.assertIn('alt="Pixel"', frag)
        self.assertNotIn('src="https://example.com/remote.png"', frag)
        self.assertIn("img-missing", frag)
        cp, report = self._validate(data, ["--source", src])
        self.assertEqual(cp.returncode, 0, report)

    def test_presets_render_and_meet_contrast(self):
        data = json.loads((T.SKILL_DIR / "assets" / "presets.json").read_text(encoding="utf-8"))
        self.assertEqual(set(data["presets"].keys()), {"technical", "editorial", "minimal"})

        def lum(hex_color):
            h = hex_color.lstrip("#")
            vals = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            vals = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in vals]
            return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]

        def ratio(a, b):
            la, lb = lum(a), lum(b)
            if la < lb:
                la, lb = lb, la
            return (la + 0.05) / (lb + 0.05)

        for name, preset in data["presets"].items():
            self.assertEqual(set(preset.keys()), {"light", "dark"}, name)
            self.assertEqual(set(preset["light"].keys()), set(preset["dark"].keys()), name)
            for mode in ("light", "dark"):
                tokens = preset[mode]
                self.assertGreaterEqual(ratio(tokens["ink"], tokens["bg"]), 7.0, f"{name}/{mode} ink")
                self.assertGreaterEqual(ratio(tokens["muted"], tokens["bg"]), 4.5, f"{name}/{mode} muted")
                self.assertGreaterEqual(ratio(tokens["accent"], tokens["bg"]), 4.5, f"{name}/{mode} accent")
                self.assertGreaterEqual(ratio(tokens["accent_ink"], tokens["accent"]), 4.5, f"{name}/{mode} accent ink")
                self.assertGreaterEqual(ratio(tokens["code_ink"], tokens["code_bg"]), 7.0, f"{name}/{mode} code")
            cp, out, src = T.build(self.tmp, f"# {name} title\n\n## One\n\nText.\n\n## Two\n\nMore.\n", name=f"preset-{name}", extra=["--preset", name], env=NO_TOOLS_ENV)
            self.assertEqual(cp.returncode, 0, out)
            self.assertIn(f'data-preset="{name}"', Path(out["outputs"]["fragment"]).read_text(encoding="utf-8"))
            cpv, rep = T.validate([out["outputs"]["standalone"]])
            self.assertEqual(cpv.returncode, 0, rep)

    def test_arabic_digits_explicit_anchor_and_bidi_title(self):
        md = """---
title: API guide
language: ar
description: دليل عربي.
---

# دليل API {#my-anchor}

العدد 123 في النص مع `code 123` ورابط [إلى القسم](#my-anchor).

## القسم الثاني

نص عادي.
"""
        data, src = T.build_ok(
            self.tmp, md, name="arctl", extra=["--lang", "ar", "--dir", "rtl", "--digits", "arabic-indic"], env=NO_TOOLS_ENV
        )
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        html = Path(data["outputs"]["standalone"]).read_text(encoding="utf-8")
        self.assertEqual(data["digits"], "arabic-indic")
        self.assertIn('data-digits="arabic-indic"', frag)
        self.assertIn("١٢٣", frag)
        self.assertIn(">code 123</code>", frag)
        self.assertIn(f'id="mdoc-{data["hash"]}-my-anchor"', frag)
        self.assertIn(f'href="#mdoc-{data["hash"]}-my-anchor"', frag)
        # Latin-leading title in an RTL document gets a leading RLM isolate
        self.assertIn("<title>\u200fAPI guide</title>", html)
        cp, report = self._validate(data, ["--source", src])
        self.assertEqual(cp.returncode, 0, report)

    def test_xss_corpus_fixture(self):
        src = T.FIXTURES / "xss-corpus.md"
        out = self.tmp / "xss"
        cp = T.run_script("build.py", [src, "--out-dir", out, "--out-name", "xss", "--json"], env=NO_TOOLS_ENV)
        self.assertEqual(cp.returncode, 0, cp.stderr + cp.stdout)
        data = json.loads(cp.stdout)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        self.assertEqual(data["sanitizer"], "escape")
        for live in ("<script>alert", "<iframe", "<object", "<embed", "<form", "<base", "<meta http-equiv"):
            self.assertNotIn(live, frag)
        self.assertIn("&lt;script&gt;", frag)
        self.assertIn("&lt;img src=", frag)
        self.assertNotIn("<img src=", frag)
        self.assertIn("&lt;img src=x onerror=alert(3)&gt;", frag)
        self.assertNotIn("<img src=x onerror", frag)
        self.assertNotIn('<a href="javascript:', frag)
        self.assertNotIn('<a href="data:text/html', frag)
        self.assertNotIn('<a href="vbscript:', frag)
        # only the allowed real external link remains clickable
        self.assertIn('href="https://example.com/ok-link"', frag)
        cpv, report = T.validate([data["outputs"]["standalone"]])
        self.assertEqual(cpv.returncode, 0, report)

    def test_arabic_chart_headers_flagged_and_invalid_csv_rejected(self):
        src = T.FIXTURES / "chart.ar.md"
        out = self.tmp / "chartar"
        cp = T.run_script(
            "build.py",
            [src, "--lang", "ar", "--dir", "rtl", "--out-dir", out, "--out-name", "chart.ar", "--json"],
            env=NO_TOOLS_ENV,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr + cp.stdout)
        data = json.loads(cp.stdout)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        self.assertIn('data-mdoc-unverified-ui="true">Category</span>', frag)
        self.assertIn("unverified UI string — needs Arabic human review: Category", frag)
        self.assertIn('<text direction="ltr"', frag)
        cpv, report = T.validate([data["outputs"]["standalone"]])
        self.assertEqual(cpv.returncode, 0, report)

        bad_csv = """# Bad chart

## Data

```chart
type: bar
title: Bad cell
subtitle: Demo, 2026-01-15
unit: units
source: Fixture
source-url: https://example.com/s
asOf: 2026-01-15
geography: Global
alt: Alt text.
longDescription: Long description.
Category,Alpha
Q1,not-a-number
```
"""
        cp2, _, _ = T.build(self.tmp, bad_csv, name="badcsv", env=NO_TOOLS_ENV)
        self.assertEqual(cp2.returncode, 1)
        self.assertIn("invalid numeric chart cell", cp2.stderr)

    def test_currency_dollars_are_not_math_and_math_still_works(self):
        md = (
            "# Pricing\n\n"
            "Flash is $0.15 input / $0.60 output off-peak (peak double: $0.30/$1.20); Pro is $0.66/$1.98.\n\n"
            "Go, Go Plus and Go Teams cost $10, $40 and $20 per member per month.\n\n"
            "Brazil day traders lost R$9.9 billion; costs $5 and $10 totals.\n\n"
            "Inline math $x^2$ and $2^n$ stays math, and \\$5 is literal.\n"
        )
        data, src = T.build_ok(self.tmp, md, env=NO_TOOLS_ENV)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        for literal in ("$0.15 input", "$0.60 output", "$0.30/$1.20", "$10, $40 and $20", "R$9.9 billion", "$5 and $10"):
            self.assertIn(literal, frag)
        math_spans = re.findall(r'<code class="md-[0-9a-f]+-math md-[0-9a-f]+-math-fallback" dir="ltr">([^<]*)</code>', frag)
        self.assertEqual(math_spans, ["x^2", "2^n"])
        cp, report = self._validate(data, ["--source", src])
        self.assertEqual(cp.returncode, 0, report)

    def _find_local_browser(self):
        import shutil

        cands = []
        for env_name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_name)
            if not base:
                continue
            cands += [
                Path(base) / "Google/Chrome/Application/chrome.exe",
                Path(base) / "Microsoft/Edge/Application/msedge.exe",
            ]
        for exe in ("chrome", "msedge", "chromium", "google-chrome", "chromium-browser"):
            found = shutil.which(exe)
            if found:
                cands.append(Path(found))
        for c in cands:
            if c.is_file():
                return str(c)
        return None

    def test_root_css_and_theme_script_apply_in_real_browser(self):
        browser = self._find_local_browser()
        if not browser:
            self.skipTest("no local Chromium-based browser available")
        import subprocess

        md = "# Styled title\n\n## Section\n\nBody text with `code`.\n\n```python\nx = 1\n```\n"
        data, _ = T.build_ok(self.tmp, md, name="browsercheck", env=NO_TOOLS_ENV)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        h = data["hash"]
        probe_js = (
            "<pre id='probe-out'></pre><script>"
            "(function(){var r=document.querySelector('article.mdoc');var h1=r.querySelector('h1');"
            "var btn=r.querySelector('button');var pre=r.querySelector('pre');"
            "var cs=getComputedStyle(r);var out={rootColor:cs.color,rootBg:cs.backgroundColor,"
            "rootFont:cs.fontFamily,token:cs.getPropertyValue('--md-" + h + "-bg').trim(),"
            "h1Size:h1?getComputedStyle(h1).fontSize:'',themeHidden:btn?btn.hidden:null,"
            "copyButtons:r.querySelectorAll('.md-" + h + "-copy').length,"
            "preColor:pre?getComputedStyle(pre).color:''};"
            "if(btn){btn.click();out.themeAfter=r.getAttribute('data-theme');"
            "out.bgAfter=getComputedStyle(r).backgroundColor;btn.click();"
            "out.themeAfter2=r.getAttribute('data-theme');out.bgAfter2=getComputedStyle(r).backgroundColor;}"
            "document.getElementById('probe-out').textContent=JSON.stringify(out);})();"
            "</script>"
        )
        page = self.tmp / "browser_probe.html"
        page.write_text("<!doctype html><html><body>\n" + frag + "\n" + probe_js + "\n</body></html>", encoding="utf-8")
        cp = subprocess.run(
            [browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--dump-dom", page.resolve().as_uri()],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
        )
        m = re.search(r"<pre id=\"probe-out\">(.*?)</pre>", cp.stdout, re.S)
        self.assertIsNotNone(m, f"browser produced no probe output (exit {cp.returncode})")
        import html as html_lib

        info = json.loads(html_lib.unescape(m.group(1)))
        # The root rule MUST apply: tokens defined, palette applied, h1 sized, button themed.
        self.assertTrue(info["token"].startswith("#"), info)
        self.assertIn(info["rootBg"], ("rgb(247, 249, 252)", "rgb(13, 17, 23)"), info)
        self.assertIn(info["rootColor"], ("rgb(23, 32, 44)", "rgb(230, 237, 243)"), info)
        self.assertNotIn("Times New Roman", info["rootFont"])
        self.assertEqual(info["h1Size"], "32px")
        self.assertFalse(info["themeHidden"])
        self.assertGreaterEqual(info["copyButtons"], 1)
        self.assertEqual(info["preColor"], "rgb(230, 237, 243)" if info["rootBg"] == "rgb(13, 17, 23)" else "rgb(232, 238, 246)")
        self.assertEqual(info["themeAfter"], "dark")
        self.assertEqual(info["themeAfter2"], "light")
        self.assertEqual(info["bgAfter2"], "rgb(247, 249, 252)")

    def test_rtl_bidi_runs_are_grouped(self):
        md = (
            "# اختبار الاتجاه\n\n"
            "التكلفة 50,000 جنيه (0.368%) لبيع T+2، ومؤشر EGX30 +40.65%، واسم Beltone Asset Management، "
            "وفترة 2004–2024، و«Providing the serves of Robo - advisor to traders» و«'5X'd real money»، "
            "و«introduce software … to … generate queries»، وMenthum Wealth+ و300+ وClaude 4.7+، "
            "وهبطت 6.54 → 1.22 (2021–2024)، و±20% وو+14.1%، وأواخر-2026.\n"
        )
        data, _ = T.build_ok(self.tmp, md, name="bidi", extra=["--lang", "ar", "--dir", "rtl"], env=NO_TOOLS_ENV)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        self.assertIn('<bdi dir="ltr">50,000</bdi>', frag)
        self.assertNotIn("<bdi dir=\"ltr\">50</bdi>,", frag)
        self.assertIn('<bdi dir="ltr">(0.368%)</bdi>', frag)
        self.assertIn('<bdi dir="ltr">EGX30 +40.65%</bdi>', frag)
        self.assertIn('<bdi dir="ltr">Beltone Asset Management</bdi>', frag)
        self.assertIn('<bdi dir="ltr">2004–2024</bdi>', frag)
        self.assertIn('<bdi dir="ltr">Menthum Wealth+</bdi>', frag)
        self.assertIn('<bdi dir="ltr">300+</bdi>', frag)
        self.assertIn('<bdi dir="ltr">Claude 4.7+</bdi>', frag)
        self.assertIn('<bdi dir="ltr">6.54 → 1.22 (2021–2024)</bdi>', frag)
        self.assertIn('<bdi dir="ltr">±20%</bdi>', frag)
        self.assertIn('<bdi dir="ltr">+14.1%</bdi>', frag)
        self.assertIn('<bdi dir="ltr">introduce software … to … generate queries</bdi>', frag)
        self.assertIn('<bdi dir="ltr">Providing the serves of Robo - advisor to traders</bdi>', frag)
        self.assertIn("<bdi dir=\"ltr\">'5X'd real money</bdi>", frag)
        # hyphen glued to an Arabic word stays in RTL context; the digits remain one isolate
        self.assertIn("وأواخر-<bdi dir=\"ltr\">2026</bdi>", frag)
        # skip link must be visually hidden without direction-dependent off-screen offsets
        self.assertNotIn("-9999px", frag)
        self.assertIn("clip-path: inset(50%)", frag)
        cp, report = self._validate(data)
        self.assertEqual(cp.returncode, 0, report)

    def test_browser_rtl_page_has_no_horizontal_overflow(self):
        browser = self._find_local_browser()
        if not browser:
            self.skipTest("no local Chromium-based browser available")
        md = (
            "# صفحة عربية للاختبار\n\n"
            "## القسم\n\n"
            "نص عربي مع رقم 50,000 ورابط https://example.com/very/long/path/that/keeps/going/and/going "
            "و`code_token` و\"English quote with 14% and (ASR) text\" ثم المزيد من النص العربي.\n\n"
            "| العمود | القيمة |\n| --- | --- |\n| صف | 0.368% |\n"
        )
        data, _ = T.build_ok(self.tmp, md, name="rtlbrowser", extra=["--lang", "ar", "--dir", "rtl"], env=NO_TOOLS_ENV)
        frag = Path(data["outputs"]["fragment"]).read_text(encoding="utf-8")
        probe_js = (
            "<pre id='probe-out'></pre><script>(function(){var r=document.querySelector('article.mdoc');"
            "var out={dir:r.getAttribute('dir'),scrollW:document.documentElement.scrollWidth,"
            "clientW:document.documentElement.clientWidth,"
            "overflow:document.documentElement.scrollWidth>document.documentElement.clientWidth+1,"
            "bdi:r.querySelectorAll('bdi[dir=\"ltr\"]').length};"
            "document.getElementById('probe-out').textContent=JSON.stringify(out);})();</script>"
        )
        page = self.tmp / "rtl_browser_probe.html"
        page.write_text("<!doctype html><html><body>\n" + frag + "\n" + probe_js + "\n</body></html>", encoding="utf-8")
        import subprocess

        cp = subprocess.run(
            [browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--window-size=1280,900", "--dump-dom", page.resolve().as_uri()],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
        )
        m = re.search(r"<pre id=\"probe-out\">(.*?)</pre>", cp.stdout, re.S)
        self.assertIsNotNone(m, "browser produced no RTL probe output")
        import html as html_lib

        info = json.loads(html_lib.unescape(m.group(1)))
        self.assertEqual(info["dir"], "rtl")
        self.assertFalse(info["overflow"], info)
        self.assertGreater(info["bdi"], 3)

    def test_missing_input_exit_codes(self):
        cp = T.run_script("build.py", [self.tmp / "missing.md"])
        self.assertEqual(cp.returncode, 2)


if __name__ == "__main__":
    unittest.main()
