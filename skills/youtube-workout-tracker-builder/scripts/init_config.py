#!/usr/bin/env python3
"""Turn playlist-meta.json into a draft config.json for the tracker builder.

The draft already has: day shells, playlist links, exercise order, channel names,
durations, real video titles and a warm-up / main split (explicit counts or a
keyword heuristic). A human/agent then curates display names, tags, blurbs, heat
maps and screenshot selections. Re-running with --merge preserves curated fields
for exercises that still exist.

Example:
  python init_config.py --meta work/playlist-meta.json --out config.json \
    --app-name "Session Log" --storage-key "session-log-v1" \
    --day "push=Push day:cobalt" --day "pull=Pull day:plum" --day "legs=Leg day:moss" \
    --warmup "push=2,pull=2,legs=2"
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata

THEME_CYCLE = ["cobalt", "ember", "moss", "plum", "teal", "graphite"]
WARMUP_HINTS = (
    "warm", "mobility", "stretch", "activation", "cardio", "circles", "swing",
    "rotate", "rotation", "pendulum", "bands", "dorsiflexion", "tibialis", "tabata",
)
LEADING_NOISE = [
    r"^how to do an?\s+", r"^how to\s+", r"^the perfect\s+", r"^perfect\s+",
    r"^✅\s*", r"^❌\s*", r"^⭐\s*", r"^🔥\s*",
]


def _utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass


def strip_emoji(text: str) -> str:
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat in ("So", "Sk", "Cf", "Cs", "Mn") and ord(ch) > 0x2000:
            continue
        if ord(ch) >= 0x1F000:
            continue
        out.append(ch)
    return "".join(out)


def clean_name(title: str) -> str:
    t = strip_emoji(title or "")
    t = re.sub(r"#\w+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    for pat in LEADING_NOISE:
        t = re.sub(pat, "", t, flags=re.I).strip()
    # Drop trailing parentheticals / promo suffixes: " (...)", " | ...", " - ..."
    t = re.split(r"\s*[\(\[|]\s*|\s+-\s+", t)[0].strip()
    # Titles that are really descriptions: keep the first sentence.
    t = re.split(r"(?<=[a-z0-9\)])\.\s+", t)[0].strip(" .!-")
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return (title or "Exercise").strip()
    # Sentence case (keep short all-caps acronyms of <=4 letters intact).
    words = t.split(" ")
    fixed = []
    for i, w in enumerate(words):
        core = re.sub(r"[^A-Za-z]", "", w)
        if i > 0 and core.isupper() and 1 < len(core) <= 4:
            fixed.append(w)
        elif i == 0:
            fixed.append(w[:1].upper() + w[1:].lower() if w.isupper() and len(w) > 1 else w[:1].upper() + w[1:])
        else:
            fixed.append(w.lower() if w.isupper() and len(w) > 1 else w)
    return " ".join(fixed)


def hero_parts(tab_label: str) -> tuple[str, str]:
    words = tab_label.split()
    if len(words) <= 1:
        return tab_label, ""
    return words[0], " ".join(words[1:])


def looks_warmup(title: str) -> bool:
    t = (title or "").lower()
    return any(h in t for h in WARMUP_HINTS)


def parse_kv(values) -> dict[str, str]:
    if values is None:
        return {}
    if isinstance(values, str):
        values = [values]
    out: dict[str, str] = {}
    for value in values:
        for chunk in str(value).split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            if "=" not in chunk:
                raise SystemExit(f"Expected key=value, got: {chunk}")
            k, v = chunk.split("=", 1)
            out[k.strip().lower()] = v.strip()
    return out


def build_draft(meta: dict, args) -> dict:
    day_specs = {}
    for item in args.day or []:
        # "upper=Upper day:cobalt"
        left, _, theme = item.partition(":")
        key, _, label = left.partition("=")
        if not key or not label:
            raise SystemExit(f"--day expects ID=Tab label[:theme], got: {item}")
        day_specs[key.strip().lower()] = (label.strip(), (theme or "").strip())

    warmup_counts: dict[str, int] = {}
    for k, v in parse_kv(args.warmup).items():
        try:
            warmup_counts[k] = int(v)
        except ValueError:
            raise SystemExit(f"--warmup count for {k} must be an integer, got {v!r}")

    playlists = meta.get("playlists") or {}
    if not playlists:
        raise SystemExit("playlist-meta.json has no playlists")

    days = []
    theme_i = 0
    for day_id, pl in playlists.items():
        entries = pl.get("entries") or []
        if entries and entries[0].get("index") != 1:
            entries = sorted(entries, key=lambda e: e.get("index", 0))
        label, theme = day_specs.get(day_id, (day_id.replace("-", " ").title(), ""))
        if not theme:
            theme = THEME_CYCLE[theme_i % len(THEME_CYCLE)]
        theme_i += 1
        if day_id in warmup_counts:
            warm = max(0, min(len(entries), warmup_counts[day_id]))
        else:
            warm = 0
            for e in entries:
                if looks_warmup(e.get("title", "")):
                    warm += 1
                else:
                    break
        hero_word, hero_suffix = hero_parts(label)

        def make_ex(e: dict) -> dict:
            return {
                "id": e["id"],
                "name": clean_name(e.get("title", "")),
                "tag": "General",
                "channel": e.get("channel", ""),
                "duration": e.get("duration", ""),
                "sourceTitle": e.get("title", ""),
                "heat": {},
                "heatLabels": {},
            }

        warm_ex = [make_ex(e) for e in entries[:warm]]
        main_ex = [make_ex(e) for e in entries[warm:]]
        days.append({
            "id": day_id,
            "tabLabel": label,
            "title": label,
            "heroWord": hero_word,
            "heroSuffix": hero_suffix,
            "description": "",
            "playlistName": pl.get("playlistName", ""),
            "playlistId": pl.get("playlistId", ""),
            "playlistUrl": pl.get("url", ""),
            "theme": theme,
            "sections": [
                {
                    "id": "warmup",
                    "title": "Warm-up",
                    "blurb": "Mobility, activation and a pulse raiser before the working sets.",
                    "exercises": warm_ex,
                },
                {
                    "id": "main",
                    "title": "Main workout",
                    "blurb": f"{len(main_ex)} exercises in playlist order.",
                    "exercises": main_ex,
                },
            ],
        })

    return {
        "schemaVersion": 1,
        "app": {
            "name": args.app_name,
            "title": args.title or f"{args.app_name}",
            "description": args.description or "A clean upper / lower workout tracker built from YouTube playlists.",
            "storageKey": args.storage_key,
            "exportPrefix": args.export_prefix,
            "exportApp": args.export_app,
            "defaultDay": args.default_day or days[0]["id"],
            "defaultUnit": args.default_unit,
            "brandIcon": "dumbbell",
            "footerNote": "Saved in this browser only. Back up or reset your data from History.",
            "credit": "Muscle diagrams adapted from react-body-highlighter (MIT). Screenshots are stills from the linked YouTube videos.",
        },
        "days": days,
    }


def merge_curated(draft: dict, old: dict) -> dict:
    """Keep curated fields from an existing config, refresh playlist facts."""
    old_days = {d.get("id"): d for d in old.get("days", []) if isinstance(d, dict)}
    old_ex: dict[str, dict] = {}
    old_section_of: dict[str, str] = {}
    for d in old.get("days", []):
        for sec in d.get("sections", []):
            for ex in sec.get("exercises", []):
                if isinstance(ex, dict) and ex.get("id"):
                    old_ex[ex["id"]] = ex
                    old_section_of[ex["id"]] = sec.get("id", "")

    kEEP = ("name", "tag", "tip", "heat", "heatLabels", "shot", "sourceTitle")
    merged_any = 0
    for day in draft["days"]:
        od = old_days.get(day["id"])
        if od:
            for key in ("tabLabel", "title", "heroWord", "heroSuffix", "description",
                        "playlistName", "theme"):
                if od.get(key) not in (None, ""):
                    day[key] = od[key]
            old_secs = {s.get("id"): s for s in od.get("sections", [])}
            for sec in day["sections"]:
                os_ = old_secs.get(sec["id"])
                if os_:
                    for key in ("title", "blurb"):
                        if os_.get(key):
                            sec[key] = os_[key]
        for sec in day["sections"]:
            for ex in sec["exercises"]:
                oe = old_ex.get(ex["id"])
                if not oe:
                    continue
                for key in kEEP:
                    if key in oe:
                        ex[key] = oe[key]
                merged_any += 1
    # App-level curated values survive unless the CLI explicitly changed them.
    old_app = old.get("app", {})
    for key in ("name", "title", "description", "storageKey", "exportPrefix",
                "exportApp", "defaultDay", "defaultUnit", "brandIcon",
                "footerNote", "credit"):
        if key in old_app and key not in draft.get("_explicit_app", []):
            draft["app"][key] = old_app[key]
    draft.pop("_explicit_app", None)
    print(f"  merged curated fields for {merged_any} exercises")
    return draft


def main() -> int:
    _utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--app-name", default="Workout Log")
    ap.add_argument("--title", default="")
    ap.add_argument("--description", default="")
    ap.add_argument("--storage-key", default="workout-log-v1")
    ap.add_argument("--export-prefix", default="workout-log-backup")
    ap.add_argument("--export-app", default="workout-log")
    ap.add_argument("--default-day", default="")
    ap.add_argument("--default-unit", choices=["kg", "lb"], default="kg")
    ap.add_argument("--day", action="append", help="ID=Tab label[:theme] (repeatable)")
    ap.add_argument("--warmup", default="", help="ID=count pairs, e.g. upper=7,lower=6")
    ap.add_argument("--merge", action="store_true", help="Preserve curated fields from an existing --out file")
    args = ap.parse_args()

    with open(args.meta, encoding="utf-8") as fh:
        meta = json.load(fh)
    draft = build_draft(meta, args)
    if args.merge and os.path.exists(args.out):
        with open(args.out, encoding="utf-8") as fh:
            old = json.load(fh)
        draft = merge_curated(draft, old)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(draft, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    total = sum(len(s["exercises"]) for d in draft["days"] for s in d["sections"])
    print(f"Draft config written -> {args.out} ({len(draft['days'])} days, {total} exercises)")
    for d in draft["days"]:
        parts = ", ".join(f"{s['id']}={len(s['exercises'])}" for s in d["sections"])
        print(f"  {d['id']}: {parts} | theme={d['theme']} | tab={d['tabLabel']!r}")
    print("\nNext, curate in config.json: display names, tags, tip flags, section blurbs,")
    print("day description, heat + heatLabels (references/muscle-mapping.md) and shot")
    print("overrides (references/screenshot-curation.md). Build with --strict to see gaps.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
