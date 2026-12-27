#!/usr/bin/env python3
"""Tests for scripts/translation_parity.py (stdlib unittest; black-box CLI)."""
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
EXPECTED_CATEGORIES = {
    "code_blocks", "inline_code", "commands_identifiers", "urls", "numbers",
    "headings", "structure", "toc_links", "footnotes", "alt_captions",
    "required_untranslated", "glossary", "do_not_translate", "lang_dir",
    "ltr_islands", "source_hash",
}


def mismatch_categories(data):
    return {m["category"] for m in data.get("mismatches", [])}


def build_pair(tmp: Path, source_md: Path, target_md: Path, name: str = "report"):
    cp, data, _ = T.build(
        tmp, target_md.read_text(encoding="utf-8"), name=name + ".ar",
        extra=["--lang", "ar", "--dir", "rtl", "--out-name", name + ".ar", "--source-file", source_md, "--out-dir", tmp],
        env=NO_TOOLS_ENV,
    )
    if cp.returncode != 0:
        raise AssertionError(cp.stderr + cp.stdout)
    return data


class ParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._td.name)
        cls.source = T.FIXTURES / "report.en.md"
        cls.target_md = T.FIXTURES / "report.ar.md"
        cls.built = build_pair(cls.tmp, cls.source, cls.target_md)
        cls.html_path = Path(cls.built["outputs"]["standalone"])
        cls.frag_path = Path(cls.built["outputs"]["fragment"])
        cls.html = cls.html_path.read_text(encoding="utf-8")
        cls.frag = cls.frag_path.read_text(encoding="utf-8")
        cls.hash = cls.built["hash"]
        cls._counter = 0

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def _write(self, name, text, suffix=".html"):
        type(self)._counter += 1
        p = self.tmp / f"{name}-{self._counter}{suffix}"
        p.write_text(text, encoding="utf-8")
        return p

    def parity(self, *args):
        return T.parity(list(args), env=NO_TOOLS_ENV)

    def assert_category_mismatch(self, mutated_html, expected_category, extra=()):
        self.assertNotEqual(mutated_html, self.html)
        p = self._write("mut", mutated_html)
        cp, data = self.parity(self.source, p, *extra)
        self.assertEqual(cp.returncode, 1, f"expected parity failure for {expected_category}: {data}")
        self.assertFalse(data["ok"])
        self.assertIn(expected_category, mismatch_categories(data), json.dumps(data, ensure_ascii=False)[:1800])

    def test_green_parity_schema_and_determinism(self):
        cp, data = self.parity(self.source, self.html_path, "--fragment", self.frag_path, "--glossary", T.SKILL_DIR / "assets" / "glossary.starter.json")
        self.assertEqual(cp.returncode, 0, data)
        self.assertTrue(data["ok"])
        self.assertEqual(data["schemaVersion"], 1)
        self.assertEqual(data["mismatches"], [])
        self.assertEqual(set(data["categories"].keys()) & EXPECTED_CATEGORIES, EXPECTED_CATEGORIES)
        for cat, info in data["categories"].items():
            self.assertEqual(set(info.keys()), {"source", "target", "equal"}, cat)
            self.assertTrue(info["equal"], cat)
        self.assertEqual(data["source"]["sha256"], T.sha256_file(self.source))
        self.assertEqual(len(data["targets"]), 2)
        # deterministic output
        cp2, _ = self.parity(self.source, self.html_path, "--fragment", self.frag_path, "--glossary", T.SKILL_DIR / "assets" / "glossary.starter.json")
        self.assertEqual(cp.stdout, cp2.stdout)

    def test_numbers_mismatch(self):
        self.assert_category_mismatch(self.html.replace('<bdi dir="ltr">25%</bdi>', '<bdi dir="ltr">26%</bdi>', 1), "numbers")

    def test_code_block_mismatch(self):
        self.assert_category_mismatch(self.html.replace("max_workers = 12", "max_workers = 13"), "code_blocks")

    def test_inline_code_mismatch(self):
        self.assert_category_mismatch(self.html.replace(">max_workers</code>", ">workers</code>", 1), "inline_code")

    def test_url_mismatch(self):
        self.assert_category_mismatch(self.html.replace("https://example.com/docs", "https://example.com/other"), "urls")

    def test_footnote_mismatch(self):
        self.assert_category_mismatch(self.html.replace(f'href="#mdoc-{self.hash}-fn-n1"', 'href="#mdoc-missing"', 1), "footnotes")

    def test_alt_captions_mismatch(self):
        injected = self.html.replace("</main>", '<img src="data:image/png;base64,AAAA" alt="">\n</main>', 1)
        self.assert_category_mismatch(injected, "alt_captions")

    def test_toc_links_mismatch(self):
        no_toc = re.sub(r'<nav class="md-[0-9a-f]{8}-toc".*?</nav>', "", self.html, count=1, flags=re.S)
        self.assert_category_mismatch(no_toc, "toc_links")

    def test_lang_dir_and_ltr_island_mismatches(self):
        self.assert_category_mismatch(self.html.replace('lang="ar"', 'lang="en"').replace('dir="rtl"', 'dir="ltr"'), "lang_dir")
        self.assert_category_mismatch(self.html.replace(f'class="md-{self.hash}-pre" dir="ltr"', f'class="md-{self.hash}-pre"', 1), "ltr_islands")

    def test_source_hash_missing_or_stale(self):
        p = self._write("mut", self.html.replace(f'data-md-source-hash="', 'data-md-source-hash="0'))
        cp, data = self.parity(self.source, p)
        self.assertEqual(cp.returncode, 1)
        self.assertIn("source_hash", mismatch_categories(data))
        no_hash = re.sub(r' data-md-source-hash="[0-9a-f]+"', "", self.html, count=1)
        no_hash = re.sub(r'<meta name="mdoc-source-hash"[^>]*>\n?', "", no_hash, count=1)
        self.assertNotEqual(no_hash, self.html)
        p2 = self._write("mut", no_hash)
        cp2, data2 = self.parity(self.source, p2)
        self.assertEqual(cp2.returncode, 1)
        self.assertIn("source_hash", mismatch_categories(data2))

    def test_untranslated_heading_and_allowlist(self):
        ar_text = self.target_md.read_text(encoding="utf-8").replace("## النتائج", "## Results")
        md = self.tmp / "untranslated.ar.md"
        md.write_text(ar_text, encoding="utf-8")
        built = build_pair(self.tmp, self.source, md, name="untrans")
        cp, data = self.parity(self.source, built["outputs"]["standalone"])
        self.assertEqual(cp.returncode, 1)
        self.assertIn("required_untranslated", mismatch_categories(data))

        # allowlist makes an intentionally kept source term pass
        src = self.tmp / "allow.en.md"
        tgt = self.tmp / "allow.ar.md"
        src.write_text("# Kubernetes notes\n\nText about clusters.\n", encoding="utf-8")
        tgt.write_text("# Kubernetes notes\n\nنص عن العناقيد.\n", encoding="utf-8")
        built2 = build_pair(self.tmp, src, tgt, name="allow")
        cp2, data2 = self.parity(src, built2["outputs"]["standalone"])
        self.assertEqual(cp2.returncode, 1)
        self.assertIn("required_untranslated", mismatch_categories(data2))
        allow = self.tmp / "allow.txt"
        allow.write_text("Kubernetes notes\n", encoding="utf-8")
        cp3, data3 = self.parity(src, built2["outputs"]["standalone"], "--allow-untranslated", allow)
        self.assertEqual(cp3.returncode, 0, data3)

    def test_glossary_mismatch(self):
        src = self.tmp / "gloss.en.md"
        tgt = self.tmp / "gloss.ar.md"
        src.write_text("# Guide\n\nCopy the value.\n", encoding="utf-8")
        tgt.write_text("# دليل\n\nانقل القيمة.\n", encoding="utf-8")
        built = build_pair(self.tmp, src, tgt, name="gloss")
        cp, data = self.parity(src, built["outputs"]["standalone"], "--glossary", T.SKILL_DIR / "assets" / "glossary.starter.json")
        self.assertEqual(cp.returncode, 1)
        self.assertIn("glossary", mismatch_categories(data))
        # with the sourced target term present the glossary check passes
        tgt2 = self.tmp / "gloss2.ar.md"
        tgt2.write_text("# دليل\n\nانسخ نسخ القيمة.\n", encoding="utf-8")
        built2 = build_pair(self.tmp, src, tgt2, name="gloss2")
        cp2, data2 = self.parity(src, built2["outputs"]["standalone"], "--glossary", T.SKILL_DIR / "assets" / "glossary.starter.json")
        self.assertEqual(cp2.returncode, 0, data2)

    def test_fragment_mismatch_and_missing_fragment(self):
        other_frag = self.frag.replace("تقرير تجريبي", "تقرير آخر", 1)
        p = self._write("frag", other_frag, suffix=".fragment.html")
        cp, data = self.parity(self.source, self.html_path, "--fragment", p)
        self.assertEqual(cp.returncode, 1)
        self.assertIn("fragment", mismatch_categories(data))

    def test_chart_pair_and_inline_code_url_image_pair_are_green(self):
        # committed chart fixtures: chart values/urls must not cause false number/URL blocks
        built = build_pair(self.tmp, T.FIXTURES / "chart.en.md", T.FIXTURES / "chart.ar.md", name="chartpair")
        cp, data = self.parity(
            T.FIXTURES / "chart.en.md",
            built["outputs"]["standalone"],
            "--fragment",
            built["outputs"]["fragment"],
        )
        self.assertEqual(cp.returncode, 0, json.dumps(data, ensure_ascii=False)[:2500])
        self.assertTrue(data["ok"])

        # inline code URL, local image, fenced '# comment' and Latin inline identifier
        import base64

        png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
        (self.tmp / "logo.png").write_bytes(png)
        src = self.tmp / "mixed.en.md"
        tgt = self.tmp / "mixed.ar.md"
        src.write_text(
            "# Guide\n\n## Part\n\nUse `https://example.com/code` and `max_workers` with 42.\n\n"
            "![Logo](logo.png)\n\n```python\n# not a heading\nx = 1\n```\n\n## Second\n\nDone.\n",
            encoding="utf-8",
        )
        tgt.write_text(
            "# دليل\n\n## الجزء\n\nاستخدم `https://example.com/code` و`max_workers` مع 42.\n\n"
            "![شعار](logo.png)\n\n```python\n# not a heading\nx = 1\n```\n\n## الثاني\n\nتم.\n",
            encoding="utf-8",
        )
        cp2, data_built, _ = T.build(
            self.tmp, tgt.read_text(encoding="utf-8"), name="mixed.ar",
            extra=["--lang", "ar", "--dir", "rtl", "--out-name", "mixed.ar", "--source-file", src, "--out-dir", self.tmp],
            env=NO_TOOLS_ENV,
        )
        self.assertEqual(cp2.returncode, 0, cp2.stderr + cp2.stdout)
        cp3, data3 = self.parity(src, data_built["outputs"]["standalone"])
        self.assertEqual(cp3.returncode, 0, json.dumps(data3, ensure_ascii=False)[:2500])
        self.assertTrue(data3["ok"])

    def test_ordered_list_markers_prose_angle_brackets_and_autolink_pairs_are_green(self):
        # Regression: ordered-list ordinals render as <ol> markers (not text), and
        # "< ... >" prose comparisons must not be stripped as HTML tags across lines.
        src = self.tmp / "lists.en.md"
        tgt = self.tmp / "lists.ar.md"
        src.write_text(
            "---\n"
            "title: List parity\n"
            "language: en\n"
            "description: Ordered list and angle bracket parity fixture.\n"
            "---\n\n"
            "# List parity\n\n"
            "## Steps\n\n"
            "1. First item with 12 units.\n"
            "2. Second item with 25%.\n"
            "   - nested bullet with 3 items\n"
            "3. Third item with 40 units.\n\n"
            "## Ranges\n\n"
            "Cost is < EGP 10mn/week per trader\n"
            "and p-values > 0.05 were ignored; costs rose 15%.\n"
            "Also note <https://example.com/item/2026> and [docs](https://example.com/docs/2026).\n"
            "See [ref] and 7 items.\n\n"
            "1. Alpha 1\n"
            "2. Beta 2\n"
            "3. Gamma 3\n\n"
            "[ref]: https://example.com/2029\n",
            encoding="utf-8",
        )
        tgt.write_text(
            "---\n"
            "title: تكافؤ القوائم\n"
            "language: ar\n"
            "description: نموذج لتكافؤ القوائم والزوايا.\n"
            "---\n\n"
            "# تكافؤ القوائم\n\n"
            "## الخطوات\n\n"
            "1. العنصر الأول بـ 12 وحدة.\n"
            "2. العنصر الثاني بنسبة 25%.\n"
            "   - نقطة فرعية فيها 3 عناصر\n"
            "3. العنصر الثالث بـ 40 وحدة.\n\n"
            "## النطاقات\n\n"
            "التكلفة < EGP 10mn/week لكل متداول\n"
            "و p-values > 0.05 تم تجاهلها؛ ارتفعت التكاليف 15%.\n"
            "لاحظ أيضًا <https://example.com/item/2026> و[الوثائق](https://example.com/docs/2026).\n"
            "انظر [ref] و7 عناصر.\n\n"
            "1. ألفا 1\n"
            "2. بيتا 2\n"
            "3. غاما 3\n\n"
            "[ref]: https://example.com/2029\n",
            encoding="utf-8",
        )
        built = build_pair(self.tmp, src, tgt, name="listpair")
        cp, data = self.parity(src, built["outputs"]["standalone"], "--fragment", built["outputs"]["fragment"])
        self.assertEqual(cp.returncode, 0, json.dumps(data, ensure_ascii=False)[:2500])
        self.assertTrue(data["ok"])
        self.assertTrue(data["categories"]["numbers"]["equal"])
        self.assertTrue(data["categories"]["urls"]["equal"])

    def test_usage_and_unreadable_exit_codes(self):
        cp, _ = self.parity(self.tmp / "missing.md", self.html_path)
        self.assertEqual(cp.returncode, 2)
        cp2, _ = self.parity(self.source, self.tmp / "missing.html")
        self.assertEqual(cp2.returncode, 2)


if __name__ == "__main__":
    unittest.main()
