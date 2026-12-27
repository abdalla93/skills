#!/usr/bin/env python3
"""Genericity self-test — prove the pipeline is session-agnostic.

Builds a synthetic 4-session tracker (Push / Pull / Legs / Full body) from scratch:
  <out>/config.json          valid config with 4 days, mixed section counts, 13 exercises
  <out>/screenshots/*.jpg    synthetic 480x270 stills (solid gradient + label)
  <out>/workout-tracker.html built via build_app.py --strict
  <out>/pwa/ + pwa.zip       installable PWA bundle via build_pwa.py
With --qa it also runs scripts/qa_tracker.mjs and scripts/qa_pwa.mjs against the synthetic build.

  python selftest_generic.py --out ../work/generic-selftest --qa
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(SKILL_DIR, "scripts")

DAYS = [
    ("push", "Push day", "Push", "day", "cobalt", "Chest, shoulders, and triceps.",
     [("stpushVid01", "Band pull-apart", "Shoulder mobility", False,
       {"back-deltoids": 3, "trapezius": 2, "upper-back": 1},
       {"back-deltoids": "Rear delts", "trapezius": "Mid traps", "upper-back": "Rhomboids"}),
      ("stpushVid02", "Push-up", "Chest", False,
       {"chest": 3, "front-deltoids": 2, "triceps": 2, "abs": 1},
       {"chest": "Chest — pectorals", "front-deltoids": "Front shoulders", "triceps": "Triceps", "abs": "Core"}),
      ("stpushVid03", "Overhead press", "Shoulders", True,
       {"front-deltoids": 3, "triceps": 2, "trapezius": 1},
       {"front-deltoids": "Front delts", "triceps": "Triceps", "trapezius": "Upper traps"})]),
    ("pull", "Pull day", "Pull", "day", "plum", "Back and biceps.",
     [("stpullVid01", "Scapular pull-up", "Warm-up", False,
       {"upper-back": 2, "trapezius": 2, "forearm": 1},
       {"upper-back": "Lats & upper back", "trapezius": "Mid traps", "forearm": "Grip"}),
      ("stpullVid02", "Lat pulldown", "Lats", False,
       {"upper-back": 3, "biceps": 2, "back-deltoids": 1},
       {"upper-back": "Lats", "biceps": "Biceps", "back-deltoids": "Rear delts"}),
      ("stpullVid03", "Dumbbell row", "Mid-back", False,
       {"upper-back": 3, "trapezius": 2, "biceps": 2, "lower-back": 1},
       {"upper-back": "Lats", "trapezius": "Rhomboids", "biceps": "Biceps", "lower-back": "Lower back"})]),
    ("legs", "Leg day", "Legs", "day", "moss", "Quads, glutes, hamstrings, calves.",
     [("stlegsVid01", "Ankle rocks", "Ankle mobility", False,
       {"shins": 2, "calves": 2, "soleus": 2},
       {"shins": "Tibialis anterior", "calves": "Calves", "soleus": "Soleus"}),
      ("stlegsVid02", "Back squat", "Quads & glutes", True,
       {"quadriceps": 3, "gluteal": 3, "adductor": 2, "abs": 1, "lower-back": 1},
       {"quadriceps": "Quadriceps", "gluteal": "Glutes", "adductor": "Adductors", "abs": "Core", "lower-back": "Erectors"}),
      ("stlegsVid03", "Hip thrust", "Glutes", False,
       {"gluteal": 3, "hamstring": 2, "quadriceps": 1},
       {"gluteal": "Glutes", "hamstring": "Hamstrings", "quadriceps": "Quads"}),
      ("stlegsVid04", "Standing calf raise", "Calves", False,
       {"calves": 3, "soleus": 3},
       {"calves": "Gastrocnemius", "soleus": "Soleus"})]),
    ("full", "Full body", "Full", "body", "ember", "One kettlebell, everything.",
     [("stfullVid01", "World's greatest stretch", "Mobility", False,
       {"quadriceps": 2, "gluteal": 2, "front-deltoids": 1, "trapezius": 1},
       {"quadriceps": "Hip flexors", "gluteal": "Glutes", "front-deltoids": "Shoulders", "trapezius": "T-spine"}),
      ("stfullVid02", "Kettlebell swing", "Posterior chain", True,
       {"hamstring": 3, "gluteal": 3, "lower-back": 2, "forearm": 1},
       {"hamstring": "Hamstrings", "gluteal": "Glutes", "lower-back": "Lower back", "forearm": "Grip"}),
      ("stfullVid03", "Farmer carry", "Grip & core", False,
       {"forearm": 3, "abs": 2, "trapezius": 1, "obliques": 1},
       {"forearm": "Forearms & grip", "abs": "Abdominals", "trapezius": "Upper traps", "obliques": "Obliques"})]),
]


def font(size: int):
    for p in (r"C:\Windows\Fonts\segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:  # noqa: BLE001
                pass
    return ImageFont.load_default()


def make_still(path: str, top: str, bottom: str, hue: int, idx: int) -> None:
    img = Image.new("RGB", (480, 270), (24, 30, 27))
    d = ImageDraw.Draw(img)
    for y in range(270):
        t = y / 269
        r = int(30 + 40 * t + (hue % 60))
        g = int(70 + 60 * (1 - abs(t - 0.4)) + (hue % 40))
        b = int(90 + 80 * t)
        d.line([(0, y), (480, y)], fill=(min(255, r), min(255, g), min(255, b)))
    d.ellipse([300 + (idx * 17) % 110, 40, 460 + (idx * 17) % 20, 200], outline=(255, 255, 255), width=3)
    f1, f2 = font(30), font(17)
    d.rectangle([0, 150, 480, 270], fill=(15, 20, 18))
    d.text((22, 166), top[:26], font=f1, fill=(244, 246, 243))
    d.text((22, 212), bottom[:44], font=f2, fill=(255, 209, 102))
    img.save(path, "JPEG", quality=86, optimize=True)


def build_config() -> dict:
    days = []
    for di, (did, label, word, suffix, theme, desc, exercises) in enumerate(DAYS):
        ex_out = []
        for ei, (vid, name, tag, tip, heat, labels) in enumerate(exercises):
            ex_out.append({
                "id": vid, "name": name, "tag": tag, "tip": tip,
                "channel": f"Demo Channel {di + 1}", "duration": f"0:{10 + ei * 7}",
                "sourceTitle": f"{name} — technique demo ({did})",
                "heat": heat, "heatLabels": labels,
            })
        days.append({
            "id": did, "tabLabel": label, "tabShort": word, "title": label,
            "heroWord": word, "heroSuffix": suffix, "description": desc,
            "playlistName": f"Demo {label} playlist", "playlistId": f"PLselftest{did}01",
            "playlistUrl": f"https://www.youtube.com/playlist?list=PLselftest{did}01",
            "theme": theme,
            "sections": [
                {"id": "warmup", "title": "Warm-up", "blurb": "Quick prep before the main lifts.", "exercises": ex_out[:1]},
                {"id": "main", "title": "Main workout", "blurb": "Working sets in playlist order.", "exercises": ex_out[1:]},
            ],
        })
    return {
        "schemaVersion": 1,
        "app": {
            "name": "Session Lab", "title": "Session Lab — Push / Pull / Legs / Full body",
            "description": "Genericity self-test tracker: four training sessions, arbitrary naming.",
            "storageKey": "session-lab-selftest-v1", "exportPrefix": "session-lab-backup",
            "exportApp": "session-lab-selftest", "defaultDay": "push", "defaultUnit": "kg",
            "kicker": "Self-test log", "brandIcon": "dumbbell",
            "footerNote": "Self-test artifact — synthetic data for pipeline validation.",
            "credit": "Synthetic stills generated by selftest_generic.py. Muscle diagrams adapted from react-body-highlighter (MIT).",
        },
        "days": days,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(os.getcwd(), "generic-selftest"))
    ap.add_argument("--qa", action="store_true", help="Also run scripts/qa_tracker.mjs against the synthetic build")
    ap.add_argument("--playwright-module", default=os.environ.get("PLAYWRIGHT_MODULE", ""))
    ap.add_argument("--node", default="node")
    args = ap.parse_args()

    out = os.path.abspath(args.out)
    shots = os.path.join(out, "screenshots")
    if os.path.isdir(out) and os.path.basename(out) not in ("", "generic-selftest"):
        # Be careful with --out pointing at an existing non-selftest folder.
        for sub in ("screenshots", "evidence", "pwa"):
            p = os.path.join(out, sub)
            if os.path.isdir(p):
                shutil.rmtree(p)
        if os.path.exists(os.path.join(out, "pwa.zip")):
            os.remove(os.path.join(out, "pwa.zip"))
    os.makedirs(shots, exist_ok=True)

    cfg = build_config()
    cfg_path = os.path.join(out, "config.json")
    with open(cfg_path, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2)
        fh.write("\n")

    n = 0
    for di, day in enumerate(cfg["days"]):
        for sec in day["sections"]:
            for ex in sec["exercises"]:
                n += 1
                make_still(os.path.join(shots, ex["id"] + ".jpg"), ex["name"], f"{day['tabLabel']} · {sec['title']}", 37 * n, n)
    print(f"Synthetic config + {n} stills -> {out}")

    html_path = os.path.join(out, "workout-tracker.html")
    cmd = [sys.executable, os.path.join(SCRIPTS, "build_app.py"), "--config", cfg_path,
           "--screenshots", shots, "--out", html_path, "--strict"]
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print("build_app failed for synthetic config", file=sys.stderr)
        return 1

    pwa_dir = os.path.join(out, "pwa")
    pwa_cmd = [sys.executable, os.path.join(SCRIPTS, "build_pwa.py"), "--html", html_path, "--out", pwa_dir]
    r = subprocess.run(pwa_cmd)
    if r.returncode != 0:
        print("build_pwa failed for synthetic config", file=sys.stderr)
        return 1
    if not args.qa:
        print("Built. Re-run with --qa to execute the Playwright suites against it.")
        return 0

    env = dict(os.environ)
    if args.playwright_module:
        env["PLAYWRIGHT_MODULE"] = args.playwright_module
    pw = ["--playwright", args.playwright_module] if args.playwright_module else []
    qa = [args.node, os.path.join(SCRIPTS, "qa_tracker.mjs"), "--html", html_path, "--config", cfg_path,
          "--out", os.path.join(out, "evidence"), "--no-screenshots"] + pw
    print("Running QA (single-file):", " ".join(qa))
    rc = subprocess.run(qa, env=env).returncode
    if rc != 0:
        return rc
    qa_pwa = [args.node, os.path.join(SCRIPTS, "qa_pwa.mjs"), "--pwa", pwa_dir,
              "--out", os.path.join(out, "evidence", "pwa"), "--no-screenshots"] + pw
    print("Running QA (PWA):", " ".join(qa_pwa))
    return subprocess.run(qa_pwa, env=env).returncode


if __name__ == "__main__":
    sys.exit(main())
