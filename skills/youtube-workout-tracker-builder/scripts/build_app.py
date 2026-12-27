#!/usr/bin/env python3
"""Validate config.json + processed screenshots and build the single-file tracker.

  python build_app.py --config config.json --screenshots screenshots \
                      --out workout-tracker.html [--strict]

The template (assets/template.html) receives:
  __DOC_TITLE__ __META_DESCRIPTION__ __APP_NAME__ __FOOTER_NOTE__ __CREDIT__
  /*__FONTS_CSS__*/  embedded Archivo + DM Sans @font-face rules (assets/fonts/, base64 woff2)
  /*__THEME_CSS__*/  per-day accent palettes keyed by body[data-day="<id>"]
  /*__BOOT_JSON__*/  app + days + sections + exercises (no screenshots)
  /*__SHOTS_JSON__*/ { "<videoId>": "data:image/jpeg;base64,..." }

Exit code 0 = built, 1 = validation errors (with --strict or any structural error).
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import os
import re
import sys

from PIL import Image

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_TEMPLATE = os.path.join(SKILL_DIR, "assets", "template.html")
FONTS_DIR = os.path.join(SKILL_DIR, "assets", "fonts")
FONTS_JSON = os.path.join(FONTS_DIR, "fonts.json")

THEMES = {
    "cobalt":   {"accent": "#2547F5", "deep": "#1B37CE", "soft": "#E8ECFF", "ring": "rgba(37, 71, 245, .26)",  "done": "#F4F6FF", "on_dark": "#BFCBFF"},
    "ember":    {"accent": "#C2410C", "deep": "#9A3412", "soft": "#FCE9E1", "ring": "rgba(194, 65, 12, .26)",  "done": "#FEF5F0", "on_dark": "#FFC2A8"},
    "moss":     {"accent": "#2F6B45", "deep": "#245536", "soft": "#E4F2E9", "ring": "rgba(47, 107, 69, .24)",  "done": "#F2F8F4", "on_dark": "#B7E3C6"},
    "plum":     {"accent": "#7C3AED", "deep": "#6425D0", "soft": "#F0E9FF", "ring": "rgba(124, 58, 237, .24)", "done": "#F7F3FF", "on_dark": "#D6C4FF"},
    "teal":     {"accent": "#0F766E", "deep": "#115E59", "soft": "#E0F2F0", "ring": "rgba(15, 118, 110, .24)", "done": "#F0F9F8", "on_dark": "#A7E3DD"},
    "graphite": {"accent": "#2B3330", "deep": "#1C2220", "soft": "#E9ECEA", "ring": "rgba(43, 51, 48, .22)",   "done": "#F3F5F4", "on_dark": "#C3CCC7"},
}

# 22 muscle regions understood by the template's SVG geometry (front + back silhouettes,
# including separate shins / tibialis anterior and soleus polygons).
MUSCLE_KEYS = {
    "chest", "obliques", "abs", "biceps", "triceps", "front-deltoids", "neck", "head",
    "abductors", "quadriceps", "knees", "forearm", "calves", "shins",
    "trapezius", "back-deltoids", "upper-back", "lower-back", "gluteal", "adductor",
    "hamstring", "soleus",
}
VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PLACEHOLDER_RE = re.compile(r"__(?:[A-Z][A-Z0-9_]{2,})__|/\*__[A-Z_]+__\*/")


def _utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass


def js_json(value) -> str:
    """JSON safe to embed inside an inline <script> element."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return (text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
                .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def fonts_css() -> str:
    """@font-face rules for the embedded Archivo + DM Sans variable faces (latin + latin-ext).

    Fonts are read from assets/fonts/ (woff2, SIL Open Font License 1.1) and inlined as base64
    data URIs so every artifact — single-file HTML, PWA bundle and wrapped older builds — renders
    its designed typography with no network access. Shared with build_pwa.py.
    """
    if not os.path.exists(FONTS_JSON):
        raise FileNotFoundError(f"embedded font manifest missing: {FONTS_JSON}")
    with open(FONTS_JSON, encoding="utf-8") as fh:
        meta = json.load(fh)
    rules = ["  /* Archivo + DM Sans (variable woff2, latin + latin-ext) embedded from assets/fonts/ — SIL OFL 1.1 */"]
    for face in meta["fonts"]:
        path = os.path.join(FONTS_DIR, face["file"])
        with open(path, "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode("ascii")
        rules.append(
            "  @font-face {\n"
            f"    font-family: \"{face['family']}\";\n"
            f"    font-style: {face.get('style', 'normal')};\n"
            f"    font-weight: {face['weight']};\n"
            "    font-display: swap;\n"
            f"    src: url(data:font/woff2;base64,{b64}) format(\"woff2\");\n"
            f"    unicode-range: {face['unicodeRange']};\n"
            "  }"
        )
    return "\n".join(rules)


def theme_css(day_themes: list[tuple[str, str]]) -> str:
    def block(sel: str, t: dict) -> str:
        return (
            f"  {sel} {{\n"
            f"    --accent: {t['accent']};\n"
            f"    --accent-deep: {t['deep']};\n"
            f"    --accent-soft: {t['soft']};\n"
            f"    --accent-ring: {t['ring']};\n"
            f"    --done-bg: {t['done']};\n"
            f"    --on-dark-accent: {t['on_dark']};\n"
            f"  }}"
        )
    lines = ["  /* Day accent themes generated by build_app.py from config.json */"]
    if day_themes:
        first = THEMES[day_themes[0][1]]
        lines.append(block(":root", first))
    for day_id, theme in day_themes:
        lines.append(block(f'body[data-day="{day_id}"]', THEMES[theme]))
    return "\n".join(lines)


def short_label(day: dict) -> str:
    explicit = day.get("tabShort")
    if explicit:
        return str(explicit)
    label = day.get("tabLabel") or day.get("title") or day.get("id", "")
    m = re.match(r"^(.*?)\s+(?:day|session)$", label, re.I)
    if m and m.group(1):
        return m.group(1)
    return label.split()[0] if label.split() else label


def normalize_heat(raw_heat, raw_labels, errors: list[str], where: str) -> tuple[dict, dict]:
    heat, labels = {}, {}
    if not isinstance(raw_heat, dict) or not raw_heat:
        errors.append(f"{where}: heat map is empty (add heat levels + heatLabels)")
        return heat, labels
    if not isinstance(raw_labels, dict):
        raw_labels = {}
    for key, level in raw_heat.items():
        if key not in MUSCLE_KEYS:
            errors.append(f"{where}: unknown muscle key {key!r}")
            continue
        if level not in (1, 2, 3) or isinstance(level, bool):
            errors.append(f"{where}: heat[{key!r}] must be 1, 2 or 3 (got {level!r})")
            continue
        label = raw_labels.get(key)
        if not isinstance(label, str) or not label.strip():
            errors.append(f"{where}: missing heatLabels[{key!r}] (contextual label for the dialog)")
            label = key
        heat[key] = int(level)
        labels[key] = label.strip()
    return heat, labels


def build_boot(cfg: dict, errors: list[str], warnings: list[str]) -> dict:
    app = cfg.get("app") or {}
    for key in ("name", "title", "description", "storageKey", "exportPrefix", "exportApp", "defaultDay", "defaultUnit"):
        if not isinstance(app.get(key), str) or not app.get(key).strip():
            errors.append(f"app.{key} is required and must be a non-empty string")
    if app.get("defaultUnit") not in ("kg", "lb"):
        errors.append("app.defaultUnit must be 'kg' or 'lb'")
    if app.get("storageKey") and not re.match(r"^[A-Za-z0-9_.:-]{3,80}$", str(app.get("storageKey"))):
        errors.append("app.storageKey may only contain letters, digits, _ . : - (3-80 chars)")

    days = cfg.get("days") or []
    if not isinstance(days, list) or not days:
        errors.append("days must be a non-empty list of training sessions")
        return {}
    if len(days) > 6:
        errors.append(f"{len(days)} days configured; the tab bar supports up to 6 sessions")

    boot_days = []
    seen_days: set[str] = set()
    seen_ex: dict[str, str] = {}
    for di, day in enumerate(days):
        if not isinstance(day, dict):
            errors.append(f"days[{di}] must be an object")
            continue
        did = str(day.get("id", ""))
        where_day = f"day[{did or di}]"
        if not SLUG_RE.match(did):
            errors.append(f"{where_day}: id must be a lowercase slug (a-z, 0-9, -)")
        if did in seen_days:
            errors.append(f"{where_day}: duplicate day id")
        seen_days.add(did)
        for key in ("tabLabel", "title", "heroWord"):
            if not isinstance(day.get(key), str) or not day.get(key).strip():
                errors.append(f"{where_day}: {key} is required")
        theme = day.get("theme")
        if theme not in THEMES:
            errors.append(f"{where_day}: theme {theme!r} not in {sorted(THEMES)}")
            theme = "cobalt"
        playlist_id = str(day.get("playlistId") or "")
        playlist_url = str(day.get("playlistUrl") or "")
        if not playlist_id and "list=" in playlist_url:
            playlist_id = playlist_url.split("list=", 1)[1].split("&", 1)[0]
        if not playlist_id:
            errors.append(f"{where_day}: playlistId (or playlistUrl with list=) is required for YouTube links")

        sections_in = day.get("sections") or []
        if not isinstance(sections_in, list) or not sections_in:
            errors.append(f"{where_day}: sections must be a non-empty list")
            continue
        sections_out = []
        seen_sections: set[str] = set()
        for si, sec in enumerate(sections_in):
            sid = str(sec.get("id", ""))
            where_sec = f"{where_day}.{sid or si}"
            if not SLUG_RE.match(sid):
                errors.append(f"{where_sec}: section id must be a lowercase slug")
            if sid in seen_sections:
                errors.append(f"{where_sec}: duplicate section id")
            seen_sections.add(sid)
            if not str(sec.get("title") or "").strip():
                errors.append(f"{where_sec}: title is required")
            meta_label = sec.get("metaLabel") or (
                "Warm-up" if si == 0 else ("Workout" if sid == "main" else str(sec.get("title") or ""))
            )
            ex_out = []
            ex_in = sec.get("exercises") or []
            if not isinstance(ex_in, list) or not ex_in:
                errors.append(f"{where_sec}: at least one exercise is required")
                continue
            for ei, ex in enumerate(ex_in):
                vid = str(ex.get("id", ""))
                where_ex = f"{where_sec}[{vid or ei}]"
                if not VIDEO_ID_RE.match(vid):
                    errors.append(f"{where_ex}: id must be an 11-character YouTube video id")
                if vid in seen_ex:
                    errors.append(f"{where_ex}: duplicate exercise id (also in {seen_ex[vid]})")
                seen_ex[vid] = where_sec
                for key in ("name", "tag", "channel", "duration"):
                    if not isinstance(ex.get(key), str) or not ex.get(key).strip():
                        errors.append(f"{where_ex}: {key} is required")
                heat, labels = normalize_heat(ex.get("heat"), ex.get("heatLabels"), errors, where_ex)
                ex_out.append({
                    "id": vid,
                    "name": str(ex.get("name") or "").strip(),
                    "tag": str(ex.get("tag") or "").strip(),
                    "tip": bool(ex.get("tip")),
                    "channel": str(ex.get("channel") or "").strip(),
                    "duration": str(ex.get("duration") or "").strip(),
                    "sourceTitle": str(ex.get("sourceTitle") or ex.get("name") or "").strip(),
                    "heat": heat,
                    "heatLabels": labels,
                })
            sections_out.append({
                "id": sid,
                "title": str(sec.get("title") or "").strip(),
                "blurb": str(sec.get("blurb") or "").strip(),
                "metaLabel": str(meta_label).strip(),
                "exercises": ex_out,
            })
        boot_days.append({
            "id": did,
            "tabLabel": str(day.get("tabLabel") or "").strip(),
            "tabShort": short_label(day),
            "title": str(day.get("title") or "").strip(),
            "heroWord": str(day.get("heroWord") or "").strip(),
            "heroSuffix": str(day.get("heroSuffix") or "").strip(),
            "description": str(day.get("description") or "").strip(),
            "playlistName": str(day.get("playlistName") or "").strip(),
            "playlistId": playlist_id,
            "playlistUrl": playlist_url,
            "theme": theme,
            "sections": sections_out,
        })

    default_day = app.get("defaultDay")
    if default_day and default_day not in seen_days:
        errors.append(f"app.defaultDay {default_day!r} is not one of the day ids {sorted(seen_days)}")
        if boot_days:
            app = {**app, "defaultDay": boot_days[0]["id"]}

    if app.get("storageKey") == "dud-log-v1":
        warnings.append("app.storageKey equals the reference baseline key 'dud-log-v1' — use a distinct key for test builds")

    return {
        "appName": str(app.get("name") or "Workout Log"),
        "kicker": str(app.get("kicker") or "Training log"),
        "storageKey": str(app.get("storageKey") or "workout-log-v1"),
        "exportApp": str(app.get("exportApp") or "workout-log"),
        "exportPrefix": str(app.get("exportPrefix") or "workout-log-backup"),
        "defaultDay": str(app.get("defaultDay") or (boot_days[0]["id"] if boot_days else "")),
        "defaultUnit": app.get("defaultUnit") if app.get("defaultUnit") in ("kg", "lb") else "kg",
        "days": boot_days,
    }


def load_shots(exercises: list[dict], shots_dir: str, errors: list[str], warnings: list[str],
               allow_missing: bool, max_shot_kb: int) -> tuple[dict, list[dict]]:
    shots: dict[str, str] = {}
    report: list[dict] = []
    for ex in exercises:
        vid = ex["id"]
        path = os.path.join(shots_dir, f"{vid}.jpg")
        if not os.path.exists(path):
            msg = f"missing screenshot {path} (run process_stills.py or set a shot override)"
            if allow_missing:
                warnings.append(msg + " — embedded as empty image")
                shots[vid] = ""
            else:
                errors.append(msg)
            continue
        raw = open(path, "rb").read()
        try:
            with Image.open(io.BytesIO(raw)) as im:
                dims = im.size
                fmt = im.format
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{path}: not a readable image ({exc})")
            continue
        if dims != (480, 270):
            errors.append(f"{path}: must be 480x270, found {dims[0]}x{dims[1]}")
        if fmt != "JPEG":
            warnings.append(f"{path}: expected JPEG, found {fmt}")
        if len(raw) > max_shot_kb * 1024:
            warnings.append(f"{path}: {len(raw)//1024} KB is above the {max_shot_kb} KB target — raise zoom/quality trade-off or pick a simpler frame")
        shots[vid] = "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")
        report.append({"id": vid, "bytes": len(raw), "width": dims[0], "height": dims[1]})
    return shots, report


def main() -> int:
    _utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--template", default=DEFAULT_TEMPLATE)
    ap.add_argument("--screenshots", required=True, help="Directory with <videoId>.jpg files")
    ap.add_argument("--out", required=True, help="Output single-file HTML path")
    ap.add_argument("--allow-missing-shots", action="store_true", help="Build even if screenshots are missing (draft only)")
    ap.add_argument("--forbid-storage-key", action="append", default=[], help="Fail if app.storageKey equals this value")
    ap.add_argument("--max-shot-kb", type=int, default=60)
    ap.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    args = ap.parse_args()

    with open(args.config, encoding="utf-8") as fh:
        cfg = json.load(fh)
    template = open(args.template, encoding="utf-8").read()

    errors: list[str] = []
    warnings: list[str] = []
    boot = build_boot(cfg, errors, warnings)

    if boot.get("storageKey") in args.forbid_storage_key:
        errors.append(f"app.storageKey {boot['storageKey']!r} is forbidden for this build (--forbid-storage-key)")

    all_ex = [ex for d in boot.get("days", []) for s in d["sections"] for ex in s["exercises"]]
    shots, shot_report = load_shots(all_ex, args.screenshots, errors, warnings, args.allow_missing_shots, args.max_shot_kb)

    if args.strict:
        errors.extend(f"warning (strict): {w}" for w in warnings)
        warnings = []

    print(f"Config: {args.config}")
    print(f"Template: {args.template}")
    for d in boot.get("days", []):
        parts = ", ".join(f"{s['id']}={len(s['exercises'])}" for s in d["sections"])
        print(f"  day {d['id']:<12} theme={d['theme']:<8} sections: {parts}  (tab short: {d['tabShort']!r})")
    print(f"  storageKey={boot.get('storageKey')}  exportApp={boot.get('exportApp')}  defaultDay={boot.get('defaultDay')}  unit={boot.get('defaultUnit')}")
    shot_bytes = sum(s["bytes"] for s in shot_report)
    print(f"Shots: {len(shots)}/{len(all_ex)} embedded, {shot_bytes/1024:.1f} KB raw ({len(shots)} ids)")

    if errors:
        print(f"\n{len(errors)} validation error(s):")
        for e in errors:
            print("  ERROR:", e)
        for w in warnings:
            print("  warn: ", w)
        print("\nBuild aborted. Fix config/screenshots and run again.")
        return 1

    if warnings:
        print(f"\n{len(warnings)} warning(s):")
        for w in warnings:
            print("  warn:", w)

    day_themes = [(d["id"], d["theme"]) for d in boot["days"]]
    app = cfg.get("app") or {}
    footer_note = app.get("footerNote") or "Saved in this browser only. Back up or reset your data from History."
    credit = app.get("credit") or "Muscle diagrams adapted from react-body-highlighter (MIT). Screenshots are stills from the linked YouTube videos."

    replacements = {
        "__DOC_TITLE__": html.escape(boot.get("appName", "") + " — " + (boot["days"][0]["title"] if boot["days"] else "")) if not app.get("title") else html.escape(str(app["title"])),
        "__META_DESCRIPTION__": html.escape(str(app.get("description") or "")),
        "__APP_NAME__": html.escape(boot.get("appName") or ""),
        "__FOOTER_NOTE__": html.escape(footer_note),
        "__CREDIT__": html.escape(credit),
        "/*__FONTS_CSS__*/": fonts_css(),
        "/*__THEME_CSS__*/": theme_css(day_themes),
        "/*__BOOT_JSON__*/": js_json(boot),
        "/*__SHOTS_JSON__*/": js_json(shots),
    }
    out_html = template
    for needle, value in replacements.items():
        if needle not in out_html:
            print(f"  ERROR: template placeholder {needle} not found")
            return 1
        out_html = out_html.replace(needle, value)

    leftovers = PLACEHOLDER_RE.findall(out_html)
    if leftovers:
        print("  ERROR: unreplaced template placeholders:", sorted(set(leftovers)))
        return 1

    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(out_html)

    size = os.path.getsize(args.out)
    print(f"\nBuilt {args.out}")
    print(f"  size: {size/1024:.1f} KB  (screenshots {shot_bytes/1024:.1f} KB, embedded as base64)")
    print(f"  exercises: {len(all_ex)}  shots embedded: {len(shots)}  validation: passed")
    big = sorted(shot_report, key=lambda s: -s["bytes"])[:3]
    if big:
        print("  largest shots: " + ", ".join(f"{s['id']} {s['bytes']/1024:.1f} KB" for s in big))
    return 0


if __name__ == "__main__":
    sys.exit(main())
