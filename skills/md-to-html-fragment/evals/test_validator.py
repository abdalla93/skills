#!/usr/bin/env python3
"""Seeded-fault tests for scripts/validate.py (stdlib unittest; CLI only)."""
from __future__ import annotations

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

BASE_MD = """# Base

## Section

| A | B |
| --- | --- |
| 1 | 2 |

Text with `code` and note[^n1].

## Second

```python
x = 1
```

[^n1]: Note.
"""

CHART_MD = """# Chart

## Data

```chart
{"type": "bar", "title": "Title", "subtitle": "Sub", "unit": "u", "categories": ["Q1"], "series": [{"name": "A", "values": [10]}], "source": {"name": "S", "url": "https://example.com/s", "asOf": "2026-01-15", "geography": "G"}, "alt": "Alt", "longDescription": "Long"}
```
"""

MATH_MD = "# Math\n\n## Formula\n\nInline $x^2$ and `y`.\n"


class ValidatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._td.name)
        cls.base_data, cls.base_src = T.build_ok(cls.tmp, BASE_MD, name="base", env=NO_TOOLS_ENV)
        cls.base_h = cls.base_data["hash"]
        cls.base_frag_path = Path(cls.base_data["outputs"]["fragment"])
        cls.base_frag = cls.base_frag_path.read_text(encoding="utf-8")
        cls.base_html = Path(cls.base_data["outputs"]["standalone"]).read_text(encoding="utf-8")
        cls.chart_data, cls.chart_src = T.build_ok(cls.tmp, CHART_MD, name="chart", env=NO_TOOLS_ENV)
        cls.chart_h = cls.chart_data["hash"]
        cls.chart_frag = Path(cls.chart_data["outputs"]["fragment"]).read_text(encoding="utf-8")
        cls.math_data, cls.math_src = T.build_ok(cls.tmp, MATH_MD, name="math", env=NO_TOOLS_ENV)
        cls.math_frag = Path(cls.math_data["outputs"]["fragment"]).read_text(encoding="utf-8")
        ar_md = "# عنوان\n\n## القسم\n\n```python\nx = 1\n```\n"
        cls.ar_data, cls.ar_src = T.build_ok(cls.tmp, ar_md, name="ar", extra=["--lang", "ar", "--dir", "rtl"], env=NO_TOOLS_ENV)
        cls.ar_frag = Path(cls.ar_data["outputs"]["fragment"]).read_text(encoding="utf-8")
        cls._counter = 0

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def _write_fragment(self, text):
        type(self)._counter += 1
        p = self.tmp / f"mut{self._counter}.fragment.html"
        p.write_text(text, encoding="utf-8")
        return p

    def _write_html(self, text, name=None):
        type(self)._counter += 1
        p = self.tmp / (name or f"mut{self._counter}.html")
        p.write_text(text, encoding="utf-8")
        return p

    def assert_fault(self, base, mutate, expected_code):
        mutated = mutate(base)
        self.assertNotEqual(mutated, base, "mutation did not change input")
        p = self._write_fragment(mutated)
        cp, report = T.validate([p])
        self.assertNotEqual(cp.returncode, 0, f"expected failure for {expected_code}: {report}")
        self.assertIn(expected_code, T.error_codes(report), json.dumps(report, ensure_ascii=False)[:2000])
        return report

    def test_clean_reports_and_json_schema(self):
        cp, report = T.validate([self.base_data["outputs"]["standalone"], "--source", self.base_src])
        self.assertEqual(cp.returncode, 0, report)
        self.assertEqual(set(report.keys()), {"schemaVersion", "ok", "files", "errors", "warnings", "metrics", "browserChecks"})
        self.assertEqual(report["schemaVersion"], 1)
        self.assertTrue(report["ok"])
        self.assertEqual(report["errors"], [])
        for key in ("files", "bytes", "headings", "links", "images", "tables", "figures", "charts", "diagrams"):
            self.assertIn(key, report["metrics"])
        self.assertFalse(report["browserChecks"]["ran"])
        self.assertIn("reason", report["browserChecks"])
        self.assertIsInstance(report["files"][0], dict)
        self.assertEqual(set(report["files"][0].keys()), {"path", "kind"})
        self.assertEqual(report["files"][0]["kind"], "standalone")
        self.assertGreater(report["metrics"]["tables"], 0)
        self.assertGreater(report["metrics"]["headings"], 0)
        # fragment-only and auto-paired validation both pass
        cp2, report2 = T.validate([self.base_data["outputs"]["fragment"]])
        self.assertEqual(cp2.returncode, 0, report2)
        # warnings allowed: heading rank skip downward only
        data, src = T.build_ok(self.tmp, "# Top\n\n### Deep\n\n## Up\n", name="skipdoc", env=NO_TOOLS_ENV)
        cp3, report3 = T.validate([data["outputs"]["standalone"], "--source", src])
        self.assertEqual(cp3.returncode, 0, report3)
        self.assertIn("heading-skip", T.warning_codes(report3))

    def test_fragment_skeleton_faults(self):
        h = self.base_h
        self.assert_fault(self.base_frag, lambda s: '<meta name="x" content="y">\n' + s, "document-tag-in-fragment")
        self.assert_fault(self.base_frag, lambda s: '<!doctype html>\n' + s, "document-tag-in-fragment")
        self.assert_fault(self.base_frag, lambda s: s.replace(">\n<style id=", f'>\n<p class="md-{h}-p">x</p>\n<style id=', 1), "style-first")
        self.assert_fault(self.base_frag, lambda s: s.replace("data-preset=\"technical\"", "data-preset=\"bogus\"", 1), "root-attributes")
        self.assert_fault(self.base_frag, lambda s: re.sub(r'(<article class="mdoc"[^>]*) lang="en"', r"\1", s, count=1), "lang-dir")
        self.assert_fault(self.base_frag, lambda s: s.replace(f'id="mdoc-{h}-fragment-style"', 'id="fragment-style"', 1), "unprefixed-id")

    def test_css_scoping_faults(self):
        h = self.base_h
        root = f'.mdoc[data-md-fragment="md-{h}"]'
        scope_open = f"@scope ({root}) {{"
        self.assert_fault(self.base_frag, lambda s: s.replace(scope_open, f"{root} {{ color: red; }}\n{scope_open}", 1), "css-unscoped-rule")
        # Old bare `@scope { ... }` (no scope start) and a root rule that is not :scope-anchored must fail:
        # inside @scope, `.mdoc[...]` does not match the scoping root, so the theme silently never applies.
        self.assert_fault(self.base_frag, lambda s: s.replace(scope_open, "@scope {", 1), "css-scope-prelude")
        self.assert_fault(self.base_frag, lambda s: s.replace(scope_open, f"@scope ({root}) to ({root}) {{", 1), "css-scope-prelude")
        self.assert_fault(self.base_frag, lambda s: s.replace(f":scope .md-{h}-p", f"{root} .md-{h}-p", 1), "css-scope")
        self.assert_fault(self.base_frag, lambda s: s.replace(f".md-{h}-p", ".p", 1), "unprefixed-selector-class")
        self.assert_fault(self.base_frag, lambda s: s.replace(":scope {\n  color-scheme", f".md-{h}-forged {{\n  color-scheme", 1), "css-scope")
        self.assert_fault(self.base_frag, lambda s: s.replace(f"--md-{h}-bg:", "--bg:", 1), "unprefixed-custom-property")
        self.assert_fault(self.base_frag, lambda s: s.replace("color: var(--md-" + h + "-ink);", "color: var(--md-" + h + "-ink); background: url(https://example.com/a.png);", 1), "remote-resource")
        self.assert_fault(self.base_frag, lambda s: s.replace(scope_open, f"@import url(x.css);\n{scope_open}", 1), "css-atrule")
        self.assert_fault(self.base_frag, lambda s: s.replace(scope_open, f"@page {{ margin: 0; }}\n{scope_open}", 1), "css-atrule")

    def test_html_security_faults(self):
        h = self.base_h
        self.assert_fault(self.base_frag, lambda s: s.replace("(function () {", "(function () { fetch('https://example.com');", 1), "script-unsafe")
        self.assert_fault(self.base_frag, lambda s: s.replace(f'class="md-{h}-p"', 'class="plain"', 1), "unprefixed-class")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<p class="md-{h}-p" onclick="x()">x</p></main>', 1), "inline-handler")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<a class="md-{h}-p" href="javascript:alert(1)">x</a></main>', 1), "unsafe-url")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<img class="md-{h}-p" src="data:image/png;base64,AAAA"></main>', 1), "missing-alt")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<img class="md-{h}-p" alt="x" src="https://example.com/x.png"></main>', 1), "remote-resource")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<iframe class="md-{h}-p"></iframe></main>', 1), "banned-tag")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<p class="md-{h}-p" hidden>x</p></main>', 1), "hidden-content")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<a class="md-{h}-p" href="data:text/html,<script>alert(1)</script>">x</a></main>', 1), "unsafe-url")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<a class="md-{h}-p" href="ftp://example.com/x">x</a></main>', 1), "unsafe-url")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<p class="md-{h}-p">TODO</p></main>', 1), "placeholder")

    def test_structure_id_and_a11y_faults(self):
        h = self.base_h
        self.assert_fault(self.base_frag, lambda s: s.replace(f'href="#mdoc-{h}-main"', f'href="#mdoc-{h}-missing"', 1), "unresolved-ref")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<span id="mdoc-{h}-main"></span></main>', 1), "duplicate-id")
        self.assert_fault(self.base_frag, lambda s: s.replace('scope="col"', 'scope="bad"', 1), "table-structure")
        self.assert_fault(self.base_frag, lambda s: re.sub(r"<caption>.*?</caption>", "", s, count=1), "table-structure")
        self.assert_fault(self.base_frag, lambda s: s.replace('role="region" aria-label="Section" tabindex="0"', "", 1), "table-wrapper")
        self.assert_fault(self.base_frag, lambda s: s.replace("</main>", f'<p class="md-{h}-p">TODO</p></main>', 1), "placeholder")

    def test_chart_and_math_faults(self):
        h = self.chart_h
        self.assert_fault(self.chart_frag, lambda s: s.replace("<td>10</td>", "<td>999</td>", 1), "chart-mismatch")
        self.assert_fault(
            self.chart_frag,
            lambda s: re.sub(r'(<text\b[^>]*class="md-[0-9a-f]{8}-chart-value"[^>]*>)\s*10(</text>)', r"\g<1>999\g<2>", s, count=1),
            "chart-mismatch",
        )
        self.assert_fault(self.chart_frag, lambda s: re.sub(r"<figcaption.*?</figcaption>", "", s, count=1, flags=re.S), "missing-figcaption")
        self.assert_fault(self.chart_frag, lambda s: s.replace('role="img" ', "", 1), "svg-accessible")
        mh = self.math_data["hash"]
        self.assert_fault(self.math_frag, lambda s: re.sub(r'<(?:p|span) class="md-' + mh + r'-math-note"[^>]*>.*?</(?:p|span)>', "", s, count=1, flags=re.S), "math-fallback")

    def test_print_css_and_token_contrast_faults(self):
        h = self.base_h
        self.assert_fault(self.base_frag, lambda s: s.replace("@media print {", "@media screen {", 1), "print-css")
        self.assert_fault(self.base_frag, lambda s: s.replace(f"--md-{h}-ink: #17202c;", f"--md-{h}-ink: #f7f9fc;", 1), "token-contrast")
        # browser flag reports a structured not-run result when playwright is absent
        cp, report = T.validate([self.base_data["outputs"]["standalone"], "--browser"])
        self.assertEqual(cp.returncode, 0, report)
        if not report["browserChecks"]["ran"]:
            self.assertTrue(report["browserChecks"]["reason"])

    def test_rtl_faults(self):
        self.assert_fault(self.ar_frag, lambda s: s.replace(' dir="ltr"', "", 1), "rtl-isolation")
        self.assert_fault(self.ar_frag, lambda s: s.replace("line-height: 1.6;", "line-height: 1.6; letter-spacing: 1px;", 1), "rtl-letter-spacing")
        self.assert_fault(self.ar_frag, lambda s: s.replace(":lang(ar)", ":lang(xx)", 1), "rtl-css")
        self.assert_fault(self.ar_frag, lambda s: s.replace('dir="rtl"', 'dir="ltr"', 1), "lang-dir")

    def test_standalone_faults(self):
        html = self.base_html
        no_desc = re.sub(r'<meta name="description"[^>]*>\n?', "", html, count=1)
        self.assertNotEqual(no_desc, html)
        p = self._write_html(no_desc)
        cp, report = T.validate([p])
        self.assertNotEqual(cp.returncode, 0)
        self.assertIn("standalone-head", T.error_codes(report))
        bad_dir = html.replace('<html lang="en" dir="ltr">', '<html lang="en" dir="sideways">', 1)
        p2 = self._write_html(bad_dir)
        cp2, report2 = T.validate([p2])
        self.assertNotEqual(cp2.returncode, 0)
        self.assertIn("standalone-lang-dir", T.error_codes(report2))
        # sibling mismatch: mutate fragment file against standalone
        type(self)._counter += 1
        d = self.tmp / f"pair{self._counter}"
        d.mkdir()
        (d / "page.html").write_text(html, encoding="utf-8")
        (d / "page.fragment.html").write_text(self.base_frag.replace("Base", "Changed", 1), encoding="utf-8")
        cp3, report3 = T.validate([d / "page.html"])
        self.assertNotEqual(cp3.returncode, 0)
        self.assertIn("fragment-mismatch", T.error_codes(report3))

    def test_source_rebuild_detects_content_drift(self):
        html = self.base_html.replace(f'class="md-{self.base_h}-td">2</td>', f'class="md-{self.base_h}-td">999</td>', 1)
        self.assertNotEqual(html, self.base_html)
        p = self._write_html(html, name="drift.html")
        cp, report = T.validate([p, "--source", self.base_src])
        self.assertNotEqual(cp.returncode, 0)
        self.assertIn("nondeterministic", T.error_codes(report))
        # wrong source gives hash mismatch too
        other = self.tmp / "other.md"
        other.write_text("# Other\n\nText.\n", encoding="utf-8")
        cp2, report2 = T.validate([self.base_data["outputs"]["standalone"], "--source", other])
        self.assertNotEqual(cp2.returncode, 0)
        self.assertIn("source-hash", T.error_codes(report2))


if __name__ == "__main__":
    unittest.main()
