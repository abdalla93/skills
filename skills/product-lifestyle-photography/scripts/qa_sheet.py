#!/usr/bin/env python3
"""QA helper for product-lifestyle-photography: build a reference-vs-candidate contact sheet.

Usage:
    python qa_sheet.py --refs ref1.jpg ref2.jpg --candidates cand1.jpg cand2.jpg --out qa_sheet.jpg [--height 900]

Layout: one row of reference photos, then one row of generated candidates, every image scaled to
the same height and labelled, so drift in shape, colour, counts and proportions is easy to spot.
Needs Python 3 and Pillow (pip install pillow).
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw, ImageFont


def load_font(size):
    try:
        return ImageFont.load_default(size=size)
    except Exception:  # older Pillow
        return ImageFont.load_default()


def fit_height(path, height):
    im = Image.open(path).convert("RGB")
    w = max(1, int(round(im.width * height / im.height)))
    return im.resize((w, height), Image.LANCZOS)


def make_row(paths, prefix, height, pad, label_h, font):
    tiles = [fit_height(p, height) for p in paths]
    row_w = sum(t.width for t in tiles) + pad * (len(tiles) + 1)
    row_h = height + label_h + pad
    row = Image.new("RGB", (row_w, row_h), (24, 24, 24))
    draw = ImageDraw.Draw(row)
    x = pad
    for i, (tile, path) in enumerate(zip(tiles, paths), start=1):
        draw.text((x + 2, max(2, (label_h - 30) // 2)), f"{prefix} {i}", fill=(240, 240, 240), font=font)
        row.paste(tile, (x, label_h))
        x += tile.width + pad
    return row


def main():
    ap = argparse.ArgumentParser(description="Side-by-side QA sheet: reference photos vs generated candidates.")
    ap.add_argument("--refs", nargs="+", required=True, help="reference product photos (Image 1, Image 2, ...)")
    ap.add_argument("--candidates", nargs="+", required=True, help="generated candidate images")
    ap.add_argument("--out", required=True, help="output sheet path (e.g. qa_sheet.jpg)")
    ap.add_argument("--height", type=int, default=900, help="tile height in pixels; default 900")
    ap.add_argument("--pad", type=int, default=16, help="padding in pixels; default 16")
    ap.add_argument("--label-height", type=int, default=44, help="label strip height; default 44")
    a = ap.parse_args()

    for p in list(a.refs) + list(a.candidates):
        if not os.path.isfile(p):
            print(f"ERROR: file not found: {p}")
            return 2

    font = load_font(max(14, a.label_height - 16))
    try:
        rows = [
            make_row(a.refs, "REF", a.height, a.pad, a.label_height, font),
            make_row(a.candidates, "CAND", a.height, a.pad, a.label_height, font),
        ]
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: cannot build sheet: {exc}")
        return 2

    width = max(r.width for r in rows) + a.pad
    height = sum(r.height for r in rows) + a.pad
    sheet = Image.new("RGB", (width, height), (24, 24, 24))
    y = a.pad
    for r in rows:
        sheet.paste(r, (a.pad, y))
        y += r.height

    out_dir = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(out_dir, exist_ok=True)
    sheet.save(a.out)
    print(f"wrote {a.out} ({width} x {height}): {len(a.refs)} reference(s), {len(a.candidates)} candidate(s)")
    print("Check in this order: silhouette and proportions, counts, colour and finish, signature details, packaging remnants, background realism.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
