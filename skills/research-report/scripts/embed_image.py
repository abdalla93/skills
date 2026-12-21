#!/usr/bin/env python3
"""Resize an image and emit a ready-to-paste inline <img> snippet for a research-report.

Needs Pillow (pip install pillow). The report itself must not load remote
images, so every illustration is embedded as a data: URI. This script resizes,
compresses and base64-encodes the image so the report stays small.

Usage:
  python embed_image.py --image cover.png --alt "AI-generated illustration of ..." \
      --out cover.img.html --image-out cover.embed.jpg

Prints the <img> snippet to stdout (or writes it to --out) and reports sizes.
Exit codes: 0 ok, 1 processing problem, 2 usage/missing dependency.
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover - exercised only without Pillow
    Image = None  # type: ignore[assignment]


def human(n: int) -> str:
    return f"{n / 1024:.0f} KB" if n < 1024 * 1024 else f"{n / 1048576:.2f} MB"


def encode(image: "Image.Image", fmt: str, quality: int, background: str) -> tuple[bytes, str]:
    buf = io.BytesIO()
    if fmt == "jpeg":
        if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
            rgba = image.convert("RGBA")
            flat = Image.new("RGB", rgba.size, background)
            flat.paste(rgba, mask=rgba.split()[-1])
            image = flat
        elif image.mode != "RGB":
            image = image.convert("RGB")
        image.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
        return buf.getvalue(), "image/jpeg"
    if fmt == "webp":
        image.save(buf, format="WEBP", quality=quality, method=6)
        return buf.getvalue(), "image/webp"
    image.save(buf, format="PNG", optimize=True)
    return buf.getvalue(), "image/png"


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Resize an image and emit an inline data-URI <img> snippet for a research report.")
    parser.add_argument("--image", required=True, help="source image file (PNG, JPEG, WebP, …)")
    parser.add_argument("--alt", required=True, help="alt text describing what the illustration shows (not 'image of …')")
    parser.add_argument("--out", help="write the <img> HTML snippet to this file")
    parser.add_argument("--image-out", help="write the optimised image to this file (default: <image>.embed.jpg)")
    parser.add_argument("--max-width", type=int, default=1400, help="maximum width in pixels (default 1400)")
    parser.add_argument("--quality", type=int, default=72, help="JPEG/WebP quality 40–90 (default 72)")
    parser.add_argument("--format", choices=("jpeg", "webp", "png"), default="jpeg", help="output format (default jpeg)")
    parser.add_argument("--max-kb", type=int, default=450, help="try to keep the encoded image at or below this size (default 450)")
    parser.add_argument("--bg", default="#f6f3ec", help="background for transparent areas when flattening to JPEG (default paper #f6f3ec)")
    parser.add_argument("--loading", choices=("lazy", "eager"), default="lazy", help="img loading attribute (default lazy; use eager for the cover)")
    args = parser.parse_args(argv)

    if Image is None:
        print("error: Pillow is not installed. Install it with: pip install pillow", file=sys.stderr)
        print("       (or embed a generated image smaller than 800 KB by hand; the validator warns above 2.5 MB total)", file=sys.stderr)
        return 2
    alt = " ".join(args.alt.split())
    if len(alt) < 8:
        print("error: --alt must describe what the illustration shows (at least 8 characters; never 'image')", file=sys.stderr)
        return 2
    if not (40 <= args.quality <= 90):
        print("error: --quality must be between 40 and 90", file=sys.stderr)
        return 2
    src = Path(args.image)
    if not src.is_file():
        print(f"error: image not found: {src}", file=sys.stderr)
        return 2

    try:
        with Image.open(src) as opened:
            opened.load()
            image = opened.copy()
    except Exception as exc:  # noqa: BLE001 - surface any decoder error plainly
        print(f"error: could not read image {src}: {exc}", file=sys.stderr)
        return 1

    max_width = max(320, min(2400, args.max_width))
    if image.width > max_width:
        new_h = max(1, round(image.height * max_width / image.width))
        image = image.resize((max_width, new_h), Image.Resampling.LANCZOS)

    fmt = args.format
    max_bytes = max(60, args.max_kb) * 1024
    quality = args.quality
    data, mime = encode(image, fmt, quality, args.bg)
    if fmt == "png":
        max_bytes = max(max_bytes, 900 * 1024)  # PNG has no quality knob; allow up to 900 KB by default
    # Shrink (quality, then width) until it fits or we hit a floor.
    guard = 0
    while len(data) > max_bytes and fmt != "png" and guard < 8:
        guard += 1
        if quality > 46:
            quality = max(45, quality - 10)
        else:
            new_w = max(560, round(image.width * 0.84))
            if new_w >= image.width:
                break
            image = image.resize((new_w, max(1, round(image.height * new_w / image.width))), Image.Resampling.LANCZOS)
        data, mime = encode(image, fmt, quality, args.bg)

    b64 = base64.b64encode(data).decode("ascii")
    snippet = (
        f'<img class="rr-img" src="data:{mime};base64,{b64}" alt="{html.escape(alt, quote=True)}" '
        f'width="{image.width}" height="{image.height}" loading="{args.loading}" decoding="async">'
    )

    image_out = Path(args.image_out) if args.image_out else src.with_suffix(".embed." + ("jpg" if fmt == "jpeg" else fmt))
    try:
        image_out.write_bytes(data)
    except OSError as exc:
        print(f"error: could not write {image_out}: {exc}", file=sys.stderr)
        return 1
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(snippet + "\n", encoding="utf-8", newline="\n")
        print(f"wrote snippet {out_path} ({len(snippet):,} chars)")
    else:
        print(snippet)

    print(
        f"image: {src.name} -> {image.width}x{image.height} {fmt.upper()}, quality {quality} | "
        f"{human(len(data))} raw | {human(len(b64))} base64 | target <= {args.max_kb} KB"
        + ("" if len(data) <= max_bytes else " (still over target — lower --max-width or --quality)"),
        file=sys.stderr,
    )
    print(f"wrote image {image_out}", file=sys.stderr)
    print(
        "caption reminder: put <span class=\"rr-ai-note\">AI-generated illustration</span> in the figure's <figcaption> "
        "and a .rr-fig__source line such as 'Illustration: AI-generated with <tool>, <date>.'",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
