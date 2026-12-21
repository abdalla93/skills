#!/usr/bin/env python3
"""Download short low-res clips with yt-dlp, sample candidate stills and build
timestamped contact sheets for visual curation.

For every exercise in config.json:
  work/stills/clips/<id>.mp4         temporary clip (deleted after sampling unless --keep-clips)
  work/stills/candidates/<id>/frame-NN.jpg   native-resolution candidate frames
  work/stills/sheets/<id>.jpg        4x4 contact sheet with frame index + timestamp
  work/stills/stills-index.json      resumable index (dims, fps, sampled frames, errors)

If a clip cannot be downloaded (bot check / geo / removal), the script tries an
alternate extractor client and finally records the video as thumbnail-only so
process_stills.py can use `{"source": "thumbnail"}` as a fallback.

Usage:
  python fetch_stills.py --config config.json --work work/stills
  python fetch_stills.py --config config.json --work work/stills --only hkU6fSHcslw,lyDp3tbx3qU --force
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone

import cv2
from PIL import Image, ImageDraw, ImageFont

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
# Pick ~480p+ sources: landscape 854x480/1280x720 and portrait 480x854/608x1080/720x1280
# (yt-dlp's height filter alone would restrict portrait videos to 240x426).
FORMAT_MAIN = (
    "bv*[ext=mp4][width<=1080][height<=1080][width>=480]+ba[ext=m4a]/"
    "bv*[ext=mp4][width<=1280][height<=1280][height>=480]+ba[ext=m4a]/"
    "b[ext=mp4][width<=1280][height<=1280]/bv*+ba/b"
)
FORMAT_ALT = "18/best[height<=480]/worst"

BG = (15, 20, 18)
INK = (244, 246, 243)
MUTED = (154, 166, 158)
ACCENT = (255, 209, 102)


def _utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass


def parse_duration(text: str) -> int:
    if not text:
        return 0
    parts = [p for p in str(text).split(":") if p.strip().isdigit()]
    total = 0
    for p in parts:
        total = total * 60 + int(p)
    return total


def load_exercises(config_path: str) -> list[dict]:
    with open(config_path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    out = []
    for day in cfg.get("days", []):
        for sec in day.get("sections", []):
            for ex in sec.get("exercises", []):
                out.append({
                    "id": ex["id"],
                    "name": ex.get("name", ex["id"]),
                    "sourceTitle": ex.get("sourceTitle", ""),
                    "duration": ex.get("duration", ""),
                    "section": sec.get("title", ""),
                    "day": day.get("id", ""),
                })
    return out


def font(size: int, bold: bool = False):
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:  # noqa: BLE001
                pass
    return ImageFont.load_default()


def fit_text(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> str:
    if draw.textlength(text, font=fnt) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=fnt) > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


def download_clip(vid: str, clips_dir: str, cap_seconds: int, max_seconds: int) -> tuple[str | None, list[dict], str]:
    """Try two yt-dlp strategies. Returns (clip_path|None, attempts, error)."""
    out_tpl = os.path.join(clips_dir, "%(id)s.%(ext)s")
    base = [
        sys.executable, "-m", "yt_dlp", "--no-playlist", "--no-warnings", "--no-progress",
        "--socket-timeout", "20", "--retries", "2", "--merge-output-format", "mp4",
        "-o", out_tpl,
    ]
    section = ["--download-sections", f"*0-{max_seconds}"] if cap_seconds > max_seconds else []
    attempts_spec = [
        ("default", ["-f", FORMAT_MAIN] + section + [f"https://www.youtube.com/watch?v={vid}"]),
        ("web_safari", ["--extractor-args", "youtube:player_client=web_safari", "-f", FORMAT_MAIN] + section
         + [f"https://www.youtube.com/watch?v={vid}"]),
        ("android_vr", ["--extractor-args", "youtube:player_client=android_vr", "-f", FORMAT_ALT] + section
         + [f"https://www.youtube.com/watch?v={vid}"]),
    ]
    attempts: list[dict] = []
    last_err = ""
    for name, extra in attempts_spec:
        cmd = base + extra
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240,
                                  encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            attempts.append({"strategy": name, "ok": False, "error": "timeout"})
            last_err = "timeout"
            continue
        if proc.returncode == 0:
            attempts.append({"strategy": name, "ok": True})
            for ext in (".mp4", ".mkv", ".webm", ".mov"):
                cand = os.path.join(clips_dir, vid + ext)
                if os.path.exists(cand) and os.path.getsize(cand) > 2048:
                    return cand, attempts, ""
            last_err = "yt-dlp succeeded but produced no clip file"
            attempts.append({"strategy": name, "ok": False, "error": last_err})
        else:
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-3:]
            last_err = " | ".join(tail)[-300:]
            attempts.append({"strategy": name, "ok": False, "error": last_err})
    return None, attempts, last_err or "download failed"


def fetch_thumbnail(vid: str, dest: str) -> tuple[bool, str]:
    for name in ("maxresdefault", "sddefault", "hqdefault"):
        url = f"https://i.ytimg.com/vi/{vid}/{name}.jpg"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()
            if len(data) > 8000:
                with open(dest, "wb") as fh:
                    fh.write(data)
                return True, f"{name}.jpg ({len(data)//1024} KB)"
        except Exception:  # noqa: BLE001 - try next size
            continue
    return False, ""


def probe_and_sample(clip: str, cand_dir: str, k: int) -> dict:
    cap = cv2.VideoCapture(clip)
    if not cap.isOpened():
        raise RuntimeError("OpenCV could not open the downloaded clip")
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    nframes = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    if fps <= 0.1:
        fps = 30.0
    duration = nframes / fps if nframes > 0 else 0.0
    if duration <= 0.2:
        duration = 1.0
    os.makedirs(cand_dir, exist_ok=True)
    for old in os.listdir(cand_dir):
        if re.match(r"frame-\d+\.jpg$", old):
            os.remove(os.path.join(cand_dir, old))

    k = max(1, k)
    if duration < 1.6:
        targets = [duration * 0.5]
    elif k == 1:
        targets = [duration * 0.5]
    else:
        start = min(0.4, duration * 0.06)
        end = max(start + 0.1, duration - 0.35)
        targets = [start + i * (end - start) / (k - 1) for i in range(k)]

    sampled: list[dict] = []
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    idx = 0
    ti = 0
    while ti < len(targets):
        ok = cap.grab()
        if not ok:
            break
        t = idx / fps
        if t >= targets[ti] - 1e-6:
            ok2, frame = cap.retrieve()
            if ok2 and frame is not None:
                # Guard against a shortened clip: stop sampling far past the end.
                fname = f"frame-{len(sampled):02d}.jpg"
                fpath = os.path.join(cand_dir, fname)
                cv2.imwrite(fpath, frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
                sampled.append({
                    "frame": len(sampled),
                    "t": round(float(t), 2),
                    "file": fpath,
                    "width": int(frame.shape[1]),
                    "height": int(frame.shape[0]),
                })
            ti += 1
        idx += 1
    cap.release()
    if not sampled:
        # Last resort: first frame.
        cap = cv2.VideoCapture(clip)
        ok, frame = cap.read()
        cap.release()
        if ok and frame is not None:
            fpath = os.path.join(cand_dir, "frame-00.jpg")
            cv2.imwrite(fpath, frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
            sampled.append({"frame": 0, "t": 0.0, "file": fpath,
                            "width": int(frame.shape[1]), "height": int(frame.shape[0])})
    if not sampled:
        raise RuntimeError("no frames could be decoded from the clip")
    return {
        "fps": round(fps, 3),
        "frames": nframes,
        "duration": round(duration, 2),
        "width": width,
        "height": height,
        "sampled": sampled,
    }


def build_sheet(meta: dict, sheet_path: str, cols: int = 4, tile_w: int = 320, tile_h: int = 180, gap: int = 10) -> None:
    sampled = meta.get("sampled") or []
    rows = max(1, (len(sampled) + cols - 1) // cols)
    header_h = 54
    width = cols * tile_w + (cols + 1) * gap
    height = header_h + rows * (tile_h + 26) + (rows - 1) * gap + gap
    sheet = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(sheet)
    f_title = font(17, bold=True)
    f_sub = font(12)
    f_lab = font(13, bold=True)

    info = f"#{0}  {meta['id']}  ·  {meta.get('width')}x{meta.get('height')}  ·  {meta.get('duration')}s  ·  {len(sampled)} frames"
    draw.text((gap + 2, 8), fit_text(draw, info, f_title, width - 2 * gap - 4), font=f_title, fill=INK)
    sub = meta.get("sourceTitle") or meta.get("name") or ""
    draw.text((gap + 2, 31), fit_text(draw, sub, f_sub, width - 2 * gap - 4), font=f_sub, fill=MUTED)

    for i, item in enumerate(sampled):
        r, c = divmod(i, cols)
        x = gap + c * (tile_w + gap)
        y = header_h + r * (tile_h + 26 + gap)
        cell = Image.new("RGB", (tile_w, tile_h), (8, 11, 10))
        try:
            img = Image.open(item["file"]).convert("RGB")
            img.thumbnail((tile_w, tile_h), Image.LANCZOS)
            cell.paste(img, ((tile_w - img.width) // 2, (tile_h - img.height) // 2))
        except Exception:  # noqa: BLE001
            pass
        sheet.paste(cell, (x, y))
        # label strip
        label = f"#{item['frame']}  t={item['t']:.2f}s"
        tw = int(draw.textlength(label, font=f_lab))
        draw.rectangle([x, y, x + tw + 14, y + 21], fill=(10, 14, 12))
        draw.text((x + 7, y + 3), label, font=f_lab, fill=ACCENT)
        draw.rectangle([x, y, x + tile_w - 1, y + tile_h - 1], outline=(52, 62, 56))
    os.makedirs(os.path.dirname(sheet_path), exist_ok=True)
    sheet.save(sheet_path, "JPEG", quality=88, optimize=True)


def sheet_for_thumbnail(meta: dict, sheet_path: str) -> None:
    img = Image.open(meta["thumb"]).convert("RGB")
    w = 640
    h = int(round(img.height * w / img.width))
    canvas = Image.new("RGB", (w, h + 46), BG)
    canvas.paste(img.resize((w, h), Image.LANCZOS), (0, 46))
    draw = ImageDraw.Draw(canvas)
    f = font(15, bold=True)
    draw.text((12, 8), fit_text(draw, f"#0  {meta['id']}  ·  thumbnail fallback {img.width}x{img.height}", f, w - 24), font=f, fill=ACCENT)
    os.makedirs(os.path.dirname(sheet_path), exist_ok=True)
    canvas.save(sheet_path, "JPEG", quality=88, optimize=True)


def main() -> int:
    _utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--work", required=True, help="Working directory for stills (clips, candidates, sheets)")
    ap.add_argument("--only", default="", help="Comma-separated exercise ids")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--frames", type=int, default=16)
    ap.add_argument("--max-seconds", type=int, default=120, help="Download cap for long videos (default 120s)")
    ap.add_argument("--keep-clips", action="store_true")
    args = ap.parse_args()

    work = os.path.abspath(args.work)
    clips_dir = os.path.join(work, "clips")
    cand_root = os.path.join(work, "candidates")
    sheets_dir = os.path.join(work, "sheets")
    thumbs_dir = os.path.join(work, "thumbs")
    for d in (clips_dir, cand_root, sheets_dir, thumbs_dir):
        os.makedirs(d, exist_ok=True)
    index_path = os.path.join(work, "stills-index.json")
    index: dict = {"generatedAt": "", "videos": {}}
    if os.path.exists(index_path):
        try:
            with open(index_path, encoding="utf-8") as fh:
                index = json.load(fh)
            index.setdefault("videos", {})
        except Exception:  # noqa: BLE001
            index = {"generatedAt": "", "videos": {}}

    exercises = load_exercises(args.config)
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    if only:
        exercises = [e for e in exercises if e["id"] in only]

    failures = 0
    for n, ex in enumerate(exercises, 1):
        vid = ex["id"]
        prev = index["videos"].get(vid)
        sheet_path = os.path.join(sheets_dir, f"{vid}.jpg")
        cand_dir = os.path.join(cand_root, vid)
        if (not args.force and prev and prev.get("status") in ("ok", "thumbnail-only")
                and os.path.exists(sheet_path)
                and (prev.get("status") == "thumbnail-only" or (os.path.isdir(cand_dir) and os.listdir(cand_dir)))):
            print(f"[{n:>2}/{len(exercises)}] {vid}  cached ({prev['status']}, {len(prev.get('sampled', []))} frames)")
            continue
        print(f"[{n:>2}/{len(exercises)}] {vid}  {ex['name']}  ({ex['duration']}) ...", flush=True)
        cap_seconds = parse_duration(ex["duration"])
        clip, attempts, err = download_clip(vid, clips_dir, cap_seconds, args.max_seconds)
        entry: dict = {
            "id": vid, "name": ex["name"], "sourceTitle": ex["sourceTitle"],
            "duration": ex["duration"], "attempts": attempts, "fetchedAt": datetime.now(timezone.utc).isoformat(),
        }
        if clip:
            try:
                probed = probe_and_sample(clip, cand_dir, args.frames)
                entry.update(probed)
                entry.update({"status": "ok", "sheet": sheet_path, "error": ""})
                clip_info = {"file": os.path.basename(clip), "bytes": os.path.getsize(clip)}
                entry["clip"] = clip_info
                if not args.keep_clips:
                    try:
                        os.remove(clip)
                        entry["clip"]["removed"] = True
                    except OSError:
                        pass
                build_sheet({**entry, "sourceTitle": ex["sourceTitle"] or ex["name"]}, sheet_path)
                print(f"      ok  {entry['width']}x{entry['height']}  {entry['duration']}s  -> {len(entry['sampled'])} frames, sheet saved")
            except Exception as exc:  # noqa: BLE001
                entry.update({"status": "failed", "error": f"sample failed: {exc}", "sheet": ""})
                failures += 1
                print(f"      FAILED: {exc}")
        else:
            thumb_path = os.path.join(thumbs_dir, f"{vid}.jpg")
            ok_thumb, thumb_info = fetch_thumbnail(vid, thumb_path)
            entry.update({"status": "thumbnail-only" if ok_thumb else "failed",
                          "error": "" if ok_thumb else err, "clip": None})
            if ok_thumb:
                entry["thumb"] = thumb_path
                entry["thumbInfo"] = thumb_info
                sheet_for_thumbnail(entry, sheet_path)
                entry["sheet"] = sheet_path
                print(f"      clip failed ({err[:90]}); thumbnail fallback saved ({thumb_info})")
            else:
                failures += 1
                print(f"      FAILED: {err[:160]}")
        index["videos"][vid] = entry
        index["generatedAt"] = datetime.now(timezone.utc).isoformat()
        with open(index_path, "w", encoding="utf-8") as fh:
            json.dump(index, fh, ensure_ascii=False, indent=2)

    ok = sum(1 for v in index["videos"].values() if v.get("status") == "ok")
    thumb = sum(1 for v in index["videos"].values() if v.get("status") == "thumbnail-only")
    failed = sum(1 for v in index["videos"].values() if v.get("status") == "failed")
    print(f"\nIndex: {index_path}")
    print(f"Summary: ok={ok}  thumbnail-only={thumb}  failed={failed}  (this run failures={failures})")
    print(f"Next: open {sheets_dir} and pick a frame index per exercise for config.json -> shot.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
