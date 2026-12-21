#!/usr/bin/env python3
"""Extract the shareable HTML fragment from a research-report file.

The fragment is everything between the REPORT FRAGMENT START and REPORT
FRAGMENT END comments: a scoped <style>, the <article class="rr-report">
element and the inline <script>. Paste it into any HTML page (one report per
page; ids are fixed).

Usage:
  python extract_fragment.py report.html
  python extract_fragment.py report.html --out share/report-fragment.html

Exit codes: 0 = written, 1 = markers/fragment problem, 2 = unreadable input.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from validate_report import check_fragment_css

COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def extract_fragment(raw: str) -> str:
    starts = [m for m in COMMENT_RE.finditer(raw) if "REPORT FRAGMENT START" in m.group(0)]
    ends = [m for m in COMMENT_RE.finditer(raw) if "REPORT FRAGMENT END" in m.group(0)]
    if len(starts) != 1 or len(ends) != 1:
        raise ValueError(
            f"expected exactly one REPORT FRAGMENT START and one REPORT FRAGMENT END marker "
            f"(found {len(starts)} start, {len(ends)} end)"
        )
    if starts[0].end() > ends[0].start():
        raise ValueError("REPORT FRAGMENT START appears after REPORT FRAGMENT END")
    return raw[starts[0].end() : ends[0].start()].strip() + "\n"


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Extract the copy-paste fragment from a research-report HTML file.")
    parser.add_argument("file", help="path to the full report HTML file")
    parser.add_argument("--out", help="output path (default: <input>.fragment.html next to the input)")
    args = parser.parse_args(argv)

    src = Path(args.file)
    try:
        raw = src.read_bytes().decode("utf-8-sig")
    except FileNotFoundError:
        print(f"error: file not found: {src}", file=sys.stderr)
        return 2
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: could not read {src}: {exc}", file=sys.stderr)
        return 2

    try:
        fragment = extract_fragment(raw)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    # Sanity-check the scoped CSS before handing the fragment over.
    style_match = re.search(r"<style\b[^>]*>(.*?)</style>", fragment, re.S | re.I)
    if style_match:
        _, _, problems = check_fragment_css(style_match.group(1))
        if problems:
            print(f"error: fragment CSS is not fully scoped under .rr-report ({len(problems)} problem(s)):", file=sys.stderr)
            for problem in problems[:5]:
                print(f"  - {problem}", file=sys.stderr)
            return 1
    if "<article" not in fragment or 'class="rr-report"' not in fragment:
        print("error: fragment does not contain the <article class=\"rr-report\"> element", file=sys.stderr)
        return 1

    out = Path(args.out) if args.out else src.with_suffix(".fragment.html")
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(fragment, encoding="utf-8", newline="\n")
    except OSError as exc:
        print(f"error: could not write {out}: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {out} ({len(fragment.encode('utf-8')):,} bytes)")
    print("Paste it into any HTML page's <body>; styles are scoped to .rr-report and JS is optional.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
