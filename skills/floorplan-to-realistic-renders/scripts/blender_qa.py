"""Read-only Blender scene QA for floorplan-to-realistic-renders.

Usage:
  blender -b scene.blend -P blender_qa.py -- --spec plan_spec.json [--targets camera_targets.json] [--out qa_scene.json]

Checks:
  CEILING_MASK  ceiling/roof objects correspond only to rooms[].enclosure == 'enclosed' (eye model must be exact; cut models may omit ceilings)
  DAYLIGHT      upward rays above wall height from open_sky/void rooms hit nothing; required sun-facing openings have clear rays
  CAMERA        (when --targets is given and model is the full eye model) per-view clearance >=0.05 m, focus-target visibility, near-foreground blockers
  OUTDOOR       no daybed/bunk/crib object names globally; no pillow/throw/cushion/mattress/sofa/seat/bench-like named objects centred inside open_sky rooms
Exit 0 = PASS, 1 = FAIL. This is a generic helper; project-specific focus targets live in a JSON file.
"""
import bpy, sys, json, argparse, math
from pathlib import Path
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--spec", default="plan_spec.json")
ap.add_argument("--targets", default=None)
ap.add_argument("--out", default="qa_scene.json")
args = ap.parse_args(argv)

SPEC_PATH = Path(args.spec)
if not SPEC_PATH.is_absolute():
    SPEC_PATH = Path.cwd() / SPEC_PATH
SPEC = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
TARGETS = json.loads(Path(args.targets).read_text(encoding="utf-8")) if args.targets else {}
SCENE = bpy.context.scene
DG = bpy.context.evaluated_depsgraph_get()
BLEND = Path(bpy.data.filepath).name.lower()
MODE = "eye" if ("3d" in BLEND or "eye" in BLEND or "full" in BLEND) else ("plan" if "plan" in BLEND else ("dollhouse" if "doll" in BLEND else "unknown"))
rooms = {r["id"]: r for r in SPEC.get("rooms", [])}
expected_enclosed = sorted([rid for rid, r in rooms.items() if r.get("enclosure") == "enclosed"])
open_rooms = sorted([rid for rid, r in rooms.items() if r.get("enclosure") in ("open_sky", "void")])


def point_in_poly(x, y, poly):
    inside = False; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            if x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: inside = not inside
    return inside


def sample_points(poly, n=5):
    xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    return [(x0 + (x1 - x0) * (i + .5) / n, y0 + (y1 - y0) * (j + .5) / n)
            for i in range(n) for j in range(n)
            if point_in_poly(x0 + (x1 - x0) * (i + .5) / n, y0 + (y1 - y0) * (j + .5) / n, poly)]


def cast_ray(origin, direction, max_dist=60.0):
    d = Vector(direction).normalized()
    hit, loc, normal, idx, obj, mat = SCENE.ray_cast(DG, Vector(origin), d, distance=max_dist)
    if not hit: return False, None, None, None
    return True, loc, (obj.name if obj else None), (Vector(loc) - Vector(origin)).length


def transparent(name):
    n = (name or "").lower(); return "glass" in n or "curtain" in n


def obj_center(name):
    ob = bpy.data.objects.get(name)
    if ob is None: return None
    try:
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        if len(pts) >= 2: return sum(pts, Vector((0, 0, 0))) / len(pts)
    except Exception: pass
    return ob.matrix_world.translation.copy()


def visibility(origin, target_point, target_name, target_group):
    origin = Vector(origin); target = Vector(target_point); dist = (target - origin).length
    step = origin.copy(); rem = dist + 0.50
    for _ in range(8):
        hit, loc, name, d = cast_ray(step, target - step, rem)
        if not hit: return {"pass": True, "hit": None}
        if name == target_name or (target_group and name and name.startswith(target_group)):
            return {"pass": True, "hit": name}
        if transparent(name):
            step = Vector(loc) + (target - step).normalized() * 0.012; rem = max(0.05, rem - d - 0.012); continue
        if d >= dist - 0.45: return {"pass": True, "hit": name, "tolerance": True}
        return {"pass": False, "hit": name, "dist": round(d, 3), "target_dist": round(dist, 3)}
    return {"pass": False, "hit": "transparent-loop"}


# 1 ceilings / roofs
ceil_objs = sorted(o.name for o in bpy.data.objects if o.name.startswith("Ceiling_") or o.name.startswith("Roof"))
actual = sorted(o.name[len("Ceiling_"):] for o in bpy.data.objects if o.name.startswith("Ceiling_"))
roof_objs = sorted(o.name for o in bpy.data.objects if "roof" in o.name.lower())
forbidden = sorted(set(actual) - set(expected_enclosed))
missing = sorted(set(expected_enclosed) - set(actual)) if MODE == "eye" else []
ceiling_pass = not forbidden and not roof_objs and not (MODE == "eye" and missing)
ceiling = {"pass": ceiling_pass, "mode": MODE, "expected_enclosed": expected_enclosed, "open_sky_or_void": open_rooms, "ceiling_objects": ceil_objs, "roof_objects": roof_objs, "forbidden_over_open_or_void": forbidden, "missing_in_eye": missing}

# 2 daylight
sky_total = 0; sky_blocked = []
for rid in open_rooms:
    for (x, y) in sample_points(rooms[rid]["polygon"], 5):
        hit, loc, name, d = cast_ray((x, y, 2.82), (0, 0, 1), 80.0); sky_total += 1
        if hit: sky_blocked.append({"room": rid, "point": [round(x, 2), round(y, 2)], "hit": name})
sun_toward = Vector(TARGETS.get("sun_toward", [0, 0, 1])).normalized()
opening_res = {}; walls_by_id = {w["id"]: w for w in SPEC.get("walls", [])}
for o in SPEC.get("openings", []):
    if o.get("kind") not in ("window", "sliding_door", "louver_window"): continue
    w = walls_by_id.get(o.get("wall"))
    if w is None: continue
    x0, y0, x1, y1 = w["rect_m"]; z0, z1 = o.get("sill_m", 0.9) + 0.08, o.get("head_m", 2.1) - 0.08
    clear = 0; total = 0
    for iu in range(3):
        for iz in range(3):
            fu = (iu + .5) / 3; fz = (iz + .5) / 3
            if o.get("along_axis") == "x": origin = Vector((o["a"] + (o["b"] - o["a"]) * fu, (y0 + y1) / 2, z0 + (z1 - z0) * fz))
            else: origin = Vector(((x0 + x1) / 2, o["a"] + (o["b"] - o["a"]) * fu, z0 + (z1 - z0) * fz))
            total += 1; step = origin.copy(); rem = 60.0; blocked = False
            for _ in range(6):
                hit, loc, name, d = cast_ray(step, sun_toward, rem)
                if not hit: break
                if transparent(name) or (name and name.startswith(o["id"] + "_")):
                    step = Vector(loc) + sun_toward * 0.015; rem -= (d + 0.015); continue
                if name and (name.startswith("Wall") or name.startswith("Ceiling") or name.startswith("Roof") or name.startswith("BaseSlab") or (name.startswith("O_") and name.endswith("_leaf"))):
                    blocked = True
                break
            if not blocked: clear += 1
    opening_res[o["id"]] = {"clear": clear, "total": total}
required = TARGETS.get("required_direct_sun_openings", [])
req_ok = all(opening_res.get(i, {}).get("clear", 0) >= 1 for i in required)
daylight_pass = not sky_blocked and req_ok
daylight = {"pass": daylight_pass, "sky_rays": sky_total, "sky_blocked": sky_blocked, "required_sun_openings": required, "required_ok": req_ok, "openings": opening_res, "note": "if --targets sun_toward is absent, sun-opening check is informational/empty"}

# 3 cameras (only full eye blend + targets)
cam_res = {}; cam_clear = True; cam_occ = True; cam_pass = True
if MODE == "eye" and TARGETS.get("views"):
    near_lim = float(TARGETS.get("near_foreground_limit_m", 0.55)); sw = float(TARGETS.get("sensor_width_mm", 36.0))
    for vn, view in TARGETS["views"].items():
        loc = view["loc"]; margin = 0.05; wh = []; ih = []
        for w in SPEC.get("walls", []):
            x0, y0, x1, y1 = w["rect_m"]
            if x0 - margin < loc[0] < x1 + margin and y0 - margin < loc[1] < y1 + margin: wh.append(w["id"])
        for grp in ("fixtures", "plan_furniture", "added_furniture"):
            for it in SPEC.get(grp, []) or []:
                if it.get("rect_m"):
                    x0, y0, x1, y1 = it["rect_m"]
                    if x0 - margin < loc[0] < x1 + margin and y0 - margin < loc[1] < y1 + margin: ih.append(it["id"])
                elif it.get("center_m"):
                    cx, cy = it["center_m"]; r = it.get("radius_m", max(it.get("width_m", .4), it.get("depth_m", .5)) / 2)
                    if (cx - loc[0]) ** 2 + (cy - loc[1]) ** 2 < (r + margin) ** 2: ih.append(it["id"])
        f_out = []
        for ft in view.get("focus", []):
            c = obj_center(ft["object"])
            if c is None: f_out.append({"name": ft.get("name"), "pass": False, "note": "target not found"}); continue
            r = visibility(loc, c, ft["object"], ft.get("group")); r.update({"name": ft.get("name"), "target": ft["object"]}); f_out.append(r)
        # near foreground central frustum
        tgt = Vector(view["target"]); fwd = Vector((tgt.x - loc[0], tgt.y - loc[1], 0.0))
        if fwd.length < 1e-6: fwd = Vector((0, 1, 0))
        fwd.normalize(); up = Vector((0, 0, 1)); right = fwd.cross(up).normalized()
        lens = float(view.get("lens", 20.0)); aspect = view.get("aspect", [3, 2]); tan_h = (sw * .5) / lens; tan_v = tan_h * aspect[1] / aspect[0]
        blockers = []
        for i in range(5):
            for j in range(5):
                u = ((i + .5) / 5 - .5) * .60; v = ((j + .5) / 5 - .5) * .60
                d = (fwd + right * (u * 2 * tan_h) + up * (v * 2 * tan_v)).normalized()
                hit, hloc, hname, hd = cast_ray(loc, d, near_lim + 0.05)
                if hit and hd < near_lim and hname and not transparent(hname) and not hname.startswith(("Floor_", "Ceiling_", "BaseSlab", "Threshold_")):
                    blockers.append({"object": hname, "dist": round(hd, 2)})
        vp = (not wh and not ih and all(f.get("pass") for f in f_out) and not blockers)
        cam_res[vn] = {"pass": vp, "wall_hits": wh, "item_hits": ih, "focus": f_out, "foreground_blockers": blockers}
    cam_clear = all((not v["wall_hits"] and not v["item_hits"]) for v in cam_res.values())
    cam_occ = all((all(f.get("pass") for f in v["focus"]) and not v["foreground_blockers"]) for v in cam_res.values())
    cam_pass = cam_clear and cam_occ
camera = {"pass": cam_pass, "mode": MODE, "views_checked": len(cam_res), "clearance_pass": cam_clear, "occlusion_pass": cam_occ, "views": cam_res,
          "note": "camera checks require full eye blend + --targets JSON; skipped in cut models / when no targets supplied"}

# 4 outdoor / bed-like scan
outdoor_rooms = [r for r in rooms.values() if r.get("enclosure") == "open_sky"]
names = [o.name for o in bpy.data.objects]
daybed_names = sorted([n for n in names if any(k in n.lower() for k in ("daybed", "bunk", "crib", "mattress", "headboard")) and not any(n.startswith(p) for p in ("MasterBed_", "Bed2_", "MBed_", "Bed_", "Bedroom_", "Art_Bed", "Curtain_Bed", "CurtainRod_Bed", "O_BED"))])
outdoor_soft = []
for ob in bpy.data.objects:
    if ob.type not in ("MESH", "CURVE"): continue
    c = obj_center(ob.name)
    if c is None: continue
    if any(point_in_poly(c.x, c.y, r["polygon"]) for r in outdoor_rooms):
        if any(k in ob.name.lower() for k in ("pillow", "throw", "cush", "mattress", "headboard", "sofa", "bench", "seat", "lounger", "backrest", "soft")):
            outdoor_soft.append(ob.name)
outdoor_soft = sorted(set(outdoor_soft))
outdoor_pass = not daybed_names and not outdoor_soft
outdoor = {"pass": outdoor_pass, "daybed_bunk_etc_names": daybed_names, "soft_or_seating_in_open_sky_bbox_center": outdoor_soft, "soft_count": len(outdoor_soft), "open_sky_rooms": [r["id"] for r in outdoor_rooms]}

all_pass = ceiling_pass and daylight_pass and cam_pass and outdoor_pass
res = {"blend": BLEND, "mode": MODE, "all_pass": all_pass,
       "summary": {"CEILING_MASK": "PASS" if ceiling_pass else "FAIL", "DAYLIGHT": "PASS" if daylight_pass else "FAIL",
                   "CAMERA_CLEARANCE": ("PASS" if cam_clear else "FAIL"), "CAMERA_OCCLUSION": ("PASS" if cam_occ else "FAIL"),
                   "OUTDOOR_BEDLIKE": "PASS" if outdoor_pass else "FAIL", "OUTDOOR_SOFT_OBJECTS": len(outdoor_soft)},
       "checks": {"ceiling_mask": ceiling, "daylight": daylight, "camera": camera, "outdoor": outdoor}}
outp = Path(args.out)
if not outp.is_absolute(): outp = Path.cwd() / outp
outp.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
for k, v in res["summary"].items(): print(f"QA {MODE}: {k}: {v}")
print(f"QA {MODE}: ALL_PASS={all_pass} -> {outp.name}")
if not all_pass:
    if not ceiling_pass: print(" ceiling:", forbidden, roof_objs, missing)
    if not daylight_pass: print(" daylight: sky_blocked", sky_blocked[:4], "required_ok", req_ok, opening_res)
    if not cam_pass: print(" camera fails:", [k for k, v in cam_res.items() if not v["pass"]])
    if not outdoor_pass: print(" outdoor:", daybed_names[:6], outdoor_soft[:6])
    raise SystemExit(1)
