#!/usr/bin/env python3
"""Turn curated still selections into 480x270 JPEG screenshots for embedding.

Reads each exercise's `shot` override from config.json:

  "shot": { "source": "frame", "frame": 5, "fit": "crop", "focus": [0.5, 0.42], "zoom": 1.0 }
  "shot": { "source": "frame", "frame": 3, "fit": "blur-pad" }        # portrait clips
  "shot": { "source": "thumbnail", "variant": "maxres" }              # fallback (no clip)
  optional: "rotate": 90|180|270, "flip": true, "path": "relative/or/abs.jpg"

Outputs screenshots/<videoId>.jpg (480x270, q82 default; 80-85 recommended, progressive) and manifest.json,
plus an all-in-one contact sheet for a final visual check.

Usage:
  python process_stills.py --config config.json --work work/stills --out screenshots
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
THUMB_VARIANTS = ("maxresdefault", "sddefault", "hqdefault")


def _utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass


def font(size: int, bold: bool = False):
    paths = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:  # noqa: BLE001
                pass
    return ImageFont.load_default()


def load_exercises(config_path: str) -> list[dict]:
    with open(config_path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    out = []
    for day in cfg.get("days", []):
        for sec in day.get("sections", []):
            for ex in sec.get("exercises", []):
                out.append({**ex, "_day": day.get("id", ""), "_section": sec.get("id", "")})
    return out


def read_index(work: str) -> dict:
    p = os.path.join(work, "stills-index.json")
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:  # noqa: BLE001
            return {}
    return {}


def download_thumbnail(vid: str, work: str, variant: str = "maxres") -> str:
    dest_dir = os.path.join(work, "thumbs")
    os.makedirs(dest_dir, exist_ok=True)
    order = list(THUMB_VARIANTS)
    if variant in ("hq", "high"):
        order = ["hqdefault", "sddefault", "maxresdefault"]
    elif variant == "sd":
        order = ["sddefault", "hqdefault", "maxresdefault"]
    for name in order:
        url = f"https://i.ytimg.com/vi/{vid}/{name}.jpg"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()
            if len(data) > 8000:
                dest = os.path.join(dest_dir, f"{vid}-{name}.jpg")
                with open(dest, "wb") as fh:
                    fh.write(data)
                return dest
        except Exception:  # noqa: BLE001
            continue
    raise RuntimeError(f"no thumbnail could be downloaded for {vid}")


def crop_cover(img: Image.Image, tw: int, th: int, focus=(0.5, 0.5), zoom: float = 1.0) -> Image.Image:
    sw, sh = img.size
    target_ar = tw / th
    if sw / sh > target_ar:
        ch = float(sh)
        cw = sh * target_ar
    else:
        cw = float(sw)
        ch = sw / target_ar
    z = max(1.0, float(zoom or 1.0))
    cw /= z
    ch /= z
    fx = min(1.0, max(0.0, float(focus[0])))
    fy = min(1.0, max(0.0, float(focus[1])))
    cx = fx * sw
    cy = fy * sh
    left = min(max(0.0, cx - cw / 2), sw - cw)
    top = min(max(0.0, cy - ch / 2), sh - ch)
    box = (int(round(left)), int(round(top)), int(round(left + cw)), int(round(top + ch)))
    return img.crop(box).resize((tw, th), Image.LANCZOS)


def blur_pad(img: Image.Image, tw: int, th: int, focus=(0.5, 0.5)) -> Image.Image:
    bg = crop_cover(img, tw, th, focus, 1.0)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=16))
    bg = ImageEnhance.Brightness(bg).enhance(0.6)
    bg = ImageEnhance.Color(bg).enhance(0.85)
    scale = th / img.height
    fw = max(1, int(round(img.width * scale)))
    fg = img.resize((fw, th), Image.LANCZOS)
    if fw > tw:
        left = int((fw - tw) * min(1.0, max(0.0, focus[0])))
        fg = fg.crop((left, 0, left + tw, th))
        x = 0
    else:
        x = (tw - fw) // 2
    bg.paste(fg, (x, 0))
    # subtle edge shading so the pasted panel reads as a deliberate card
    draw = ImageDraw.Draw(bg, "RGBA")
    if x > 0:
        draw.line([(x, 0), (x, th)], fill=(255, 255, 255, 28), width=1)
        draw.line([(x + fw - 1, 0), (x + fw - 1, th)], fill=(0, 0, 0, 70), width=1)
    return bg


def contain_pad(img: Image.Image, tw: int, th: int) -> Image.Image:
    canvas = Image.new("RGB", (tw, th), (15, 20, 18))
    scale = min(tw / img.width, th / img.height)
    fw, fh = max(1, int(round(img.width * scale))), max(1, int(round(img.height * scale)))
    fg = img.resize((fw, fh), Image.LANCZOS)
    canvas.paste(fg, ((tw - fw) // 2, (th - fh) // 2))
    return canvas


def render_shot(src_path: str, shot: dict, tw: int, th: int) -> Image.Image:
    img = Image.open(src_path).convert("RGB")
    rotate = int(shot.get("rotate") or 0) % 360
    if rotate:
        img = img.rotate(-rotate, expand=True)  # positive = clockwise
    if shot.get("flip"):
        img = ImageOps.mirror(img)
    focus = shot.get("focus") or [0.5, 0.5]
    if not isinstance(focus, (list, tuple)) or len(focus) != 2:
        focus = [0.5, 0.5]
    fit = shot.get("fit") or "crop"
    if fit == "blur-pad":
        out = blur_pad(img, tw, th, focus)
    elif fit == "contain":
        out = contain_pad(img, tw, th)
    else:
        out = crop_cover(img, tw, th, focus, shot.get("zoom") or 1.0)
    return out


def build_contact_sheet(entries: list[dict], out_path: str, cols: int = 6, tw: int = 240, th: int = 135) -> None:
    if not entries:
        return
    gap, label_h, header_h = 10, 30, 44
    rows = (len(entries) + cols - 1) // cols
    W = cols * tw + (cols + 1) * gap
    H = header_h + rows * (th + label_h + gap) + gap
    sheet = Image.new("RGB", (W, H), (15, 20, 18))
    d = ImageDraw.Draw(sheet)
    f_h = font(16, bold=True)
    f_t = font(11, bold=True)
    f_s = font(10)
    d.text((gap + 2, 12), f"Final screenshots  ·  {len(entries)} embedded stills  ·  {tw}x{th} preview of 480x270 outputs", font=f_h, fill=(244, 246, 243))
    for i, e in enumerate(entries):
        r, c = divmod(i, cols)
        x = gap + c * (tw + gap)
        y = header_h + r * (th + label_h + gap)
        try:
            im = Image.open(e["outPath"]).convert("RGB").resize((tw, th), Image.LANCZOS)
            sheet.paste(im, (x, y))
        except Exception:  # noqa: BLE001
            d.rectangle([x, y, x + tw, y + th], outline=(200, 60, 60))
        d.rectangle([x, y + th + 2, x + tw, y + th + label_h - 4], fill=(24, 31, 27))
        title = f"{e['id']}  ·  {e['name']}"
        while d.textlength(title, font=f_t) > tw - 10 and len(title) > 4:
            title = title[:-2]
        d.text((x + 5, y + th + 5), title, font=f_t, fill=(244, 246, 243))
        sub = e.get("detail", "")
        d.text((x + 5, y + th + 18), sub[:52], font=f_s, fill=(158, 170, 162))
    sheet.save(out_path, "JPEG", quality=88, optimize=True)


def main() -> int:
    _utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--work", required=True, help="Stills work dir created by fetch_stills.py")
    ap.add_argument("--out", required=True, help="Output dir for final JPEGs + manifest")
    ap.add_argument("--only", default="")
    ap.add_argument("--width", type=int, default=480)
    ap.add_argument("--height", type=int, default=270)
    ap.add_argument("--quality", type=int, default=82)
    ap.add_argument("--strict", action="store_true", help="Fail when a shot is missing/invalid instead of falling back")
    ap.add_argument("--no-contact-sheet", action="store_true")
    args = ap.parse_args()

    work = os.path.abspath(args.work)
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)
    index = read_index(work).get("videos", {})
    exercises = load_exercises(args.config)
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    if only:
        exercises = [e for e in exercises if e["id"] in only]

    manifest_path = os.path.join(out_dir, "manifest.json")
    old_manifest = {}
    if os.path.exists(manifest_path) and only:
        try:
            with open(manifest_path, encoding="utf-8") as fh:
                old_manifest = json.load(fh).get("shots", {})
        except Exception:  # noqa: BLE001
            old_manifest = {}

    shots: dict = dict(old_manifest)
    entries: list[dict] = []
    errors: list[str] = []
    total_bytes = 0

    for ex in exercises:
        vid = ex["id"]
        shot = dict(ex.get("shot") or {})
        meta = index.get(vid, {})
        note = ""
        if not shot:
            if meta.get("status") == "thumbnail-only":
                shot = {"source": "thumbnail"}
                note = "no shot override; video was thumbnail-only"
            elif meta.get("sampled"):
                shot = {"source": "frame", "frame": 0}
                note = "no shot override; defaulted to frame 0"
            else:
                shot = {"source": "thumbnail"}

        src_kind = shot.get("source") or "frame"
        src_path = ""
        detail = ""
        frame_idx = None
        frame_t = None
        try:
            if src_kind == "frame":
                if shot.get("path"):
                    src_path = shot["path"] if os.path.isabs(shot["path"]) else os.path.join(work, shot["path"])
                    if not os.path.exists(src_path):
                        raise FileNotFoundError(f"shot.path not found: {src_path}")
                else:
                    frame_idx = int(shot.get("frame", 0))
                    cand_dir = os.path.join(work, "candidates", vid)
                    src_path = os.path.join(cand_dir, f"frame-{frame_idx:02d}.jpg")
                    if not os.path.exists(src_path):
                        cands = sorted(f for f in os.listdir(cand_dir) if f.startswith("frame-")) if os.path.isdir(cand_dir) else []
                        if cands and not args.strict:
                            frame_idx = int(cands[0].split("-")[1].split(".")[0])
                            src_path = os.path.join(cand_dir, cands[0])
                            note = f"frame {shot.get('frame')} missing; used {cands[0]}"
                        else:
                            raise FileNotFoundError(
                                f"frame {frame_idx} not found for {vid} (available: {len(cands)} candidates). "
                                f"Run fetch_stills.py or fix shot.frame.")
                sampled = meta.get("sampled") or []
                if frame_idx is not None and 0 <= frame_idx < len(sampled):
                    frame_t = sampled[frame_idx].get("t")
                detail = f"frame #{frame_idx}" + (f" t={frame_t:.2f}s" if frame_t is not None else "")
            elif src_kind == "thumbnail":
                cached = os.path.join(work, "thumbs", f"{vid}.jpg")
                src_path = download_thumbnail(vid, work, shot.get("variant") or "maxres")
                if os.path.exists(cached) and os.path.abspath(cached) != os.path.abspath(src_path) and not shot.get("variant"):
                    # fetch_stills may already have cached the same file under <id>.jpg
                    pass
                detail = f"thumbnail {os.path.basename(src_path)}"
            else:
                raise ValueError(f"unknown shot.source {src_kind!r}")

            img = Image.open(src_path).convert("RGB")
            src_dims = [img.width, img.height]
            out_img = render_shot(src_path, shot, args.width, args.height)
            out_path = os.path.join(out_dir, f"{vid}.jpg")
            out_img.save(out_path, "JPEG", quality=args.quality, optimize=True, progressive=True)
            data = open(out_path, "rb").read()
            size = len(data)
            sha = hashlib.sha256(data).hexdigest()[:16]
            total_bytes += size
            entry = {
                "id": vid,
                "name": ex.get("name", ""),
                "file": f"{vid}.jpg",
                "outPath": out_path,
                "source": src_kind,
                "frame": frame_idx,
                "t": frame_t,
                "fit": shot.get("fit") or "crop",
                "focus": shot.get("focus") or [0.5, 0.5],
                "zoom": shot.get("zoom") or 1.0,
                "srcPath": os.path.relpath(src_path, work) if src_path.startswith(work) else src_path,
                "srcDims": src_dims,
                "width": args.width,
                "height": args.height,
                "quality": args.quality,
                "bytes": size,
                "sha256": sha,
                "note": note,
            }
            entries.append(entry)
            shots[vid] = {k: v for k, v in entry.items() if k not in ("outPath",)}
            flag = "  ! large" if size > 45000 else ""
            print(f"{vid}  {detail:<26} fit={entry['fit']:<8} src={src_dims[0]}x{src_dims[1]:<5} -> {size/1024:5.1f} KB{flag}"
                  + (f"  [{note}]" if note else ""))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{vid}: {exc}")
            print(f"{vid}  ERROR: {exc}")

    manifest = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "width": args.width,
        "height": args.height,
        "quality": args.quality,
        "count": len(shots),
        "totalBytes": sum(s.get("bytes", 0) for s in shots.values()),
        "shots": shots,
    }
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)

    if not args.no_contact_sheet and not only and entries:
        all_entries = []
        for ex in load_exercises(args.config):
            s = shots.get(ex["id"])
            p = os.path.join(out_dir, f"{ex['id']}.jpg")
            if s and os.path.exists(p):
                all_entries.append({"id": ex["id"], "name": ex.get("name", ""), "outPath": p,
                                    "detail": f"#{s.get('frame')} {s.get('fit')} {s.get('bytes', 0)//1024}KB src {s.get('srcDims', ['?','?'])[0]}x{s.get('srcDims', ['?','?'])[1]}"})
        build_contact_sheet(all_entries, os.path.join(out_dir, "contact-sheet.jpg"))

    print(f"\nProcessed {len(entries)} shots, {total_bytes/1024:.1f} KB total -> {out_dir}")
    if errors:
        print(f"{len(errors)} error(s):")
        for e in errors:
            print("  -", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
