"""Read-only Blender scene QA for floorplan-to-realistic-renders.

Usage:
  blender -b scene.blend -P blender_qa.py -- --spec plan_spec.json --mode eye --targets camera_targets.json [--out qa_scene.json]
  blender -b plan_cut.blend -P blender_qa.py -- --spec plan_spec.json --mode plan
  blender -b scene.blend -P blender_qa.py -- --spec plan_spec.json            # --mode auto (infers; fails if ambiguous)

Checks:
  CEILING_MASK  ceiling/roof objects correspond only to rooms[].enclosure == 'enclosed' (eye model must be exact; cut models may omit ceilings)
  DAYLIGHT      upward rays above wall height from open_sky/void rooms hit nothing; required sun-facing openings have clear rays
  CAMERA        eye mode: --targets JSON with views is REQUIRED (missing -> FAIL, never silently skipped).
                per-view clearance >=0.05 m, focus-target visibility (multi-point bbox sampling or explicit anchor/samples),
                near-foreground blockers. In plan/dollhouse mode the camera gate is not applicable.
  OUTDOOR       no daybed/bunk/crib/mattress/headboard-like objects outside bedrooms; no soft/seating objects in open_sky rooms

Metadata-driven (preferred):
  Builders should set custom properties on objects (children may inherit from parent):
    fp_room       room id from plan_spec.json, e.g. "balcony" / "master_bedroom"
    fp_category   registry category, e.g. "bed" / "sofa_3seat" / "planter_pot"
    fp_group      optional grouping key for focus targets (hit objects with the same key count as the target)
    fp_kind       optional "ceiling" / "roof" for structure objects
    fp_transparent  optional truthy for glass-like objects whose names do not contain glass/curtain
  Scene-level `scene["fp_model_kind"]` = "eye" | "plan" | "dollhouse" lets --mode auto resolve without filename hints.
  Objects without metadata fall back to the legacy name heuristics (Ceiling_*, daybed/bunk words, soft words).

Focus targets in the --targets JSON:
  {"object": "nightstand_master_r_top", "name": "right nightstand"}            -> samples center + top face + top corners
  {"object": "...", "anchor": [x, y, z]}                                      -> explicit single point (world metres)
  {"object": "...", "samples": [[x,y,z], ...]}                                -> explicit points; pass if ANY point is visible
  {"object": "...", "group": "prefix_or_tag", "name": "..."}                   -> hits starting with object/group or sharing fp_group count

Exit 0 = PASS, 1 = FAIL, 2 = usage/setup error. This is a generic helper; project focus targets live in a JSON file.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--spec", default="plan_spec.json")
ap.add_argument("--targets", default=None)
ap.add_argument("--out", default="qa_scene.json")
ap.add_argument("--mode", choices=("auto", "eye", "plan", "dollhouse"), default="auto",
                help="scene kind; eye enforces the camera gate and requires --targets with views (auto infers, fails if unknown)")
args = ap.parse_args(argv)

SPEC_PATH = Path(args.spec)
if not SPEC_PATH.is_absolute():
    SPEC_PATH = Path.cwd() / SPEC_PATH
if not SPEC_PATH.exists():
    print(f"QA ERROR: spec not found: {SPEC_PATH}")
    raise SystemExit(2)
SPEC = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
TARGETS = {}
if args.targets:
    tp = Path(args.targets)
    if not tp.is_absolute():
        tp = Path.cwd() / tp
    if not tp.exists():
        print(f"QA ERROR: targets JSON not found: {tp}")
        raise SystemExit(2)
    TARGETS = json.loads(tp.read_text(encoding="utf-8"))

SCENE = bpy.context.scene
DG = bpy.context.evaluated_depsgraph_get()
BLEND = Path(bpy.data.filepath).name.lower()
rooms = {r["id"]: r for r in SPEC.get("rooms", [])}
expected_enclosed = sorted([rid for rid, r in rooms.items() if r.get("enclosure") == "enclosed"])
open_rooms = sorted([rid for rid, r in rooms.items() if r.get("enclosure") in ("open_sky", "void")])
open_sky_rooms = {rid for rid, r in rooms.items() if r.get("enclosure") == "open_sky"}


# ---------------------------------------------------------------------------
# Mode resolution (explicit or inferred; ambiguous/invalid fails loudly)
# ---------------------------------------------------------------------------
def resolve_mode():
    if args.mode != "auto":
        return args.mode, "cli"
    scene_kind = SCENE.get("fp_model_kind")
    if scene_kind in ("eye", "plan", "dollhouse"):
        return scene_kind, "scene.fp_model_kind"
    if "3d" in BLEND or "eye" in BLEND or "full" in BLEND:
        return "eye", "filename"
    if "plan" in BLEND:
        return "plan", "filename"
    if "doll" in BLEND:
        return "dollhouse", "filename"
    if any(o.name.startswith("Ceiling_") or any(m == "ceiling" for m in meta_values(o, "fp_kind")) for o in bpy.data.objects):
        return "eye", "auto:ceiling_objects"
    if any(o.name.startswith("TopCap_") for o in bpy.data.objects):
        return "plan", "auto:topcap_objects"
    return None, "unknown"


def meta_values(ob, key):
    """All values of an object metadata key up the parent chain."""
    vals = []
    cur = ob
    seen = set()
    while cur is not None and cur.as_pointer() not in seen:
        seen.add(cur.as_pointer())
        if key in cur:
            v = cur[key]
            if v not in (None, ""):
                vals.append(v)
        cur = cur.parent
    return vals


def meta(ob, key, default=None):
    vals = meta_values(ob, key)
    return vals[0] if vals else default


MODE, MODE_SOURCE = resolve_mode()
if MODE is None:
    print("QA ERROR: cannot infer model kind from filename/scene metadata. Pass --mode eye|plan|dollhouse.")
    print("  Tip: set scene['fp_model_kind'] = 'eye' | 'plan' | 'dollhouse' in the builder.")
    raise SystemExit(2)

# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------
def point_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            if x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                inside = not inside
    return inside


def sample_points(poly, n=5):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    return [(x0 + (x1 - x0) * (i + .5) / n, y0 + (y1 - y0) * (j + .5) / n)
            for i in range(n) for j in range(n)
            if point_in_poly(x0 + (x1 - x0) * (i + .5) / n, y0 + (y1 - y0) * (j + .5) / n, poly)]


def cast_ray(origin, direction, max_dist=60.0):
    d = Vector(direction).normalized()
    hit, loc, normal, idx, obj, mat = SCENE.ray_cast(DG, Vector(origin), d, distance=max_dist)
    if not hit:
        return False, None, None, None
    return True, loc, (obj.name if obj else None), (Vector(loc) - Vector(origin)).length


def transparent(name):
    n = (name or "").lower()
    if "glass" in n or "curtain" in n:
        return True
    ob = bpy.data.objects.get(name) if name else None
    if ob is not None and (meta(ob, "fp_transparent") is True or str(meta(ob, "fp_transparent", "")).lower() in ("1", "true", "yes")):
        return True
    return False


def obj_center(name):
    ob = bpy.data.objects.get(name)
    if ob is None:
        return None
    return obj_center_of(ob)


def obj_center_of(ob):
    try:
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        if len(pts) >= 2:
            return sum(pts, Vector((0, 0, 0))) / len(pts)
    except Exception:
        pass
    return ob.matrix_world.translation.copy()


def room_of_object(ob):
    """Metadata fp_room if valid, else point-in-room-polygon at object bbox centre."""
    rid = meta(ob, "fp_room")
    if rid in rooms:
        return rid
    c = obj_center_of(ob)
    for r in SPEC.get("rooms", []):
        if point_in_poly(c.x, c.y, r["polygon"]):
            return r["id"]
    return None


def same_target_hit(name, target_name, target_group, target_tag):
    if not name:
        return False
    if name == target_name or name.startswith(target_name):
        return True
    if target_group and name.startswith(target_group):
        return True
    if target_tag:
        hob = bpy.data.objects.get(name)
        if hob is not None and str(meta(hob, "fp_group", "")) == str(target_tag):
            return True
    return False


def visible_from(origin, point, target_name, target_group, target_tag):
    """One ray visibility test with tolerance and transparent stepping."""
    origin = Vector(origin)
    target = Vector(point)
    dist = (target - origin).length
    if dist < 1e-6:
        return {"pass": False, "hit": None, "note": "degenerate target point"}
    step = origin.copy()
    rem = dist + 0.50
    for _ in range(8):
        hit, loc, name, d = cast_ray(step, target - step, rem)
        if not hit:
            return {"pass": True, "hit": None}
        if same_target_hit(name, target_name, target_group, target_tag):
            return {"pass": True, "hit": name}
        if transparent(name):
            step = Vector(loc) + (target - step).normalized() * 0.012
            rem = max(0.05, rem - d - 0.012)
            continue
        if d >= dist - 0.45:
            return {"pass": True, "hit": name, "tolerance": True}
        return {"pass": False, "hit": name, "dist": round(d, 3), "target_dist": round(dist, 3)}
    return {"pass": False, "hit": "transparent-loop"}


def target_points(ob, ft):
    """Sample points on a focus object: explicit anchor/samples, else centre + top-face grid.

    A low object whose centre is hidden behind a taller neighbour can still pass when its
    top surface is visible; this avoids the old single-centre false negative.
    """
    if ft.get("samples"):
        return [Vector(p) for p in ft["samples"]], "explicit_samples"
    if ft.get("anchor"):
        return [Vector(ft["anchor"])], "explicit_anchor"
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    out = [sum(pts, Vector((0, 0, 0))) / len(pts), Vector((cx, cy, z1))]
    for fx, fy in ((0.2, 0.2), (0.8, 0.2), (0.2, 0.8), (0.8, 0.8)):
        out.append(Vector((x0 + fx * (x1 - x0), y0 + fy * (y1 - y0), z1)))
    return out, "bbox_center_plus_top_face"


def focus_visibility(origin, ob, target_name, ft):
    target_group = ft.get("group")
    target_tag = meta(ob, "fp_group")
    points, sampling = target_points(ob, ft)
    tests = []
    first_pass = None
    for i, p in enumerate(points):
        r = visible_from(origin, p, target_name, target_group, target_tag)
        rec = {"i": i, "point": [round(p.x, 3), round(p.y, 3), round(p.z, 3)], "pass": bool(r.get("pass")),
               "hit": r.get("hit")}
        if "dist" in r:
            rec.update({"dist": r["dist"], "target_dist": r["target_dist"]})
        if "tolerance" in r:
            rec["tolerance"] = True
        tests.append(rec)
        if r.get("pass") and first_pass is None:
            first_pass = rec
    visible_n = sum(1 for t in tests if t["pass"])
    out = {"pass": visible_n > 0, "sampling": sampling, "points_tested": len(points), "points_visible": visible_n,
           "tests": tests[:6]}
    if first_pass:
        out["hit"] = first_pass.get("hit")
        if first_pass.get("tolerance"):
            out["tolerance"] = True
    else:
        # report the blocked test with the largest relative clearance as the representative failure
        fails = [t for t in tests if not t["pass"] and "dist" in t]
        if fails:
            best = max(fails, key=lambda t: t["dist"] / max(t["target_dist"], 1e-6))
            out.update({"hit": best.get("hit"), "dist": best.get("dist"), "target_dist": best.get("target_dist")})
        elif tests:
            out["hit"] = tests[0].get("hit")
    return out


# ---------------------------------------------------------------------------
# 1 ceilings / roofs  (names or fp_kind metadata)
# ---------------------------------------------------------------------------
ceil_objs = set()
actual = set()
for ob in bpy.data.objects:
    if ob.name.startswith("Ceiling_"):
        ceil_objs.add(ob.name)
        actual.add(ob.name[len("Ceiling_"):])
    if any(m == "ceiling" for m in meta_values(ob, "fp_kind")):
        ceil_objs.add(ob.name)
        rid = meta(ob, "fp_room")
        if rid:
            actual.add(rid)
roof_objs = sorted(o.name for o in bpy.data.objects
                   if "roof" in o.name.lower() or any(m == "roof" for m in meta_values(o, "fp_kind")))
actual = sorted(actual)
ceil_objs = sorted(ceil_objs)
forbidden = sorted(set(actual) - set(expected_enclosed))
missing = sorted(set(expected_enclosed) - set(actual)) if MODE == "eye" else []
ceiling_pass = not forbidden and not roof_objs and not (MODE == "eye" and missing)
ceiling = {"pass": ceiling_pass, "mode": MODE, "expected_enclosed": expected_enclosed, "open_sky_or_void": open_rooms,
           "ceiling_objects": ceil_objs, "roof_objects": roof_objs, "forbidden_over_open_or_void": forbidden,
           "missing_in_eye": missing}

# ---------------------------------------------------------------------------
# 2 daylight
# ---------------------------------------------------------------------------
sky_total = 0
sky_blocked = []
for rid in open_rooms:
    for (x, y) in sample_points(rooms[rid]["polygon"], 5):
        hit, loc, name, d = cast_ray((x, y, 2.82), (0, 0, 1), 80.0)
        sky_total += 1
        if hit:
            sky_blocked.append({"room": rid, "point": [round(x, 2), round(y, 2)], "hit": name})
sun_toward = Vector(TARGETS.get("sun_toward", [0, 0, 1])).normalized()
opening_res = {}
walls_by_id = {w["id"]: w for w in SPEC.get("walls", [])}
for o in SPEC.get("openings", []):
    if o.get("kind") not in ("window", "sliding_door", "louver_window"):
        continue
    w = walls_by_id.get(o.get("wall"))
    if w is None:
        continue
    x0, y0, x1, y1 = w["rect_m"]
    z0, z1 = o.get("sill_m", 0.9) + 0.08, o.get("head_m", 2.1) - 0.08
    clear = 0
    total = 0
    for iu in range(3):
        for iz in range(3):
            fu = (iu + .5) / 3
            fz = (iz + .5) / 3
            if o.get("along_axis") == "x":
                origin = Vector((o["a"] + (o["b"] - o["a"]) * fu, (y0 + y1) / 2, z0 + (z1 - z0) * fz))
            else:
                origin = Vector(((x0 + x1) / 2, o["a"] + (o["b"] - o["a"]) * fu, z0 + (z1 - z0) * fz))
            total += 1
            step = origin.copy()
            rem = 60.0
            blocked = False
            for _ in range(6):
                hit, loc, name, d = cast_ray(step, sun_toward, rem)
                if not hit:
                    break
                if transparent(name) or (name and name.startswith(o["id"] + "_")):
                    step = Vector(loc) + sun_toward * 0.015
                    rem -= (d + 0.015)
                    continue
                if name and (name.startswith("Wall") or name.startswith("Ceiling") or name.startswith("Roof")
                             or name.startswith("BaseSlab") or (name.startswith("O_") and name.endswith("_leaf"))):
                    blocked = True
                break
            if not blocked:
                clear += 1
    opening_res[o["id"]] = {"clear": clear, "total": total}
required = TARGETS.get("required_direct_sun_openings", [])
req_ok = all(opening_res.get(i, {}).get("clear", 0) >= 1 for i in required)
daylight_pass = not sky_blocked and req_ok
daylight = {"pass": daylight_pass, "sky_rays": sky_total, "sky_blocked": sky_blocked,
            "required_sun_openings": required, "required_ok": req_ok, "openings": opening_res,
            "note": "if --targets sun_toward is absent, sun-opening check is informational/empty"}

# ---------------------------------------------------------------------------
# 3 cameras  (eye mode: camera gate REQUIRED; no silent skip)
# ---------------------------------------------------------------------------
cam_res = {}
cam_clear = True
cam_occ = True
cam_pass = True
camera_errors = []
if MODE == "eye":
    views = TARGETS.get("views") or {}
    if not TARGETS:
        camera_errors.append("eye mode requires --targets JSON (with views); camera gate NOT skipped")
    elif not views:
        camera_errors.append("--targets JSON has no 'views'; eye-mode camera gate requires at least one view")
    if not camera_errors:
        near_lim = float(TARGETS.get("near_foreground_limit_m", 0.55))
        sw = float(TARGETS.get("sensor_width_mm", 36.0))
        for vn, view in views.items():
            loc = view["loc"]
            margin = 0.05
            wh, ih = [], []
            for w in SPEC.get("walls", []):
                x0, y0, x1, y1 = w["rect_m"]
                if x0 - margin < loc[0] < x1 + margin and y0 - margin < loc[1] < y1 + margin:
                    wh.append(w["id"])
            for grp in ("fixtures", "plan_furniture", "added_furniture"):
                for it in SPEC.get(grp, []) or []:
                    if it.get("rect_m"):
                        x0, y0, x1, y1 = it["rect_m"]
                        if x0 - margin < loc[0] < x1 + margin and y0 - margin < loc[1] < y1 + margin:
                            ih.append(it["id"])
                    elif it.get("center_m"):
                        cx, cy = it["center_m"]
                        r = it.get("radius_m", max(it.get("width_m", .4), it.get("depth_m", .5)) / 2)
                        if (cx - loc[0]) ** 2 + (cy - loc[1]) ** 2 < (r + margin) ** 2:
                            ih.append(it["id"])
            f_out = []
            for ft in view.get("focus", []):
                tob = bpy.data.objects.get(ft.get("object"))
                if tob is None:
                    f_out.append({"name": ft.get("name"), "pass": False, "note": "target not found", "target": ft.get("object")})
                    continue
                r = focus_visibility(loc, tob, ft["object"], ft)
                r.update({"name": ft.get("name"), "target": ft["object"]})
                f_out.append(r)
            # near-foreground central frustum
            tgt = Vector(view["target"])
            fwd = Vector((tgt.x - loc[0], tgt.y - loc[1], 0.0))
            if fwd.length < 1e-6:
                fwd = Vector((0, 1, 0))
            fwd.normalize()
            up = Vector((0, 0, 1))
            right = fwd.cross(up).normalized()
            lens = float(view.get("lens", 20.0))
            aspect = view.get("aspect", [3, 2])
            tan_h = (sw * .5) / lens
            tan_v = tan_h * aspect[1] / aspect[0]
            blockers = []
            for i in range(5):
                for j in range(5):
                    u = ((i + .5) / 5 - .5) * .60
                    v = ((j + .5) / 5 - .5) * .60
                    d = (fwd + right * (u * 2 * tan_h) + up * (v * 2 * tan_v)).normalized()
                    hit, hloc, hname, hd = cast_ray(loc, d, near_lim + 0.05)
                    if hit and hd < near_lim and hname and not transparent(hname) and not hname.startswith(
                            ("Floor_", "Ceiling_", "BaseSlab", "Threshold_")):
                        blockers.append({"object": hname, "dist": round(hd, 2)})
            vp = (not wh and not ih and all(f.get("pass") for f in f_out) and not blockers)
            cam_res[vn] = {"pass": vp, "wall_hits": wh, "item_hits": ih, "focus": f_out, "foreground_blockers": blockers}
        cam_clear = all((not v["wall_hits"] and not v["item_hits"]) for v in cam_res.values())
        cam_occ = all((all(f.get("pass") for f in v["focus"]) and not v["foreground_blockers"]) for v in cam_res.values())
        cam_pass = cam_clear and cam_occ
    else:
        cam_clear = cam_occ = cam_pass = False
    camera = {"pass": cam_pass, "mode": MODE, "applicable": True, "views_checked": len(cam_res),
              "clearance_pass": cam_clear, "occlusion_pass": cam_occ, "views": cam_res,
              "errors": camera_errors,
              "note": "eye mode enforces focus visibility (multi-point sampling or explicit anchor/samples), clearance and near-foreground blockers"}
else:
    camera = {"pass": True, "mode": MODE, "applicable": False, "views_checked": 0,
              "clearance_pass": True, "occlusion_pass": True, "views": {},
              "note": "camera gate not applicable in plan/dollhouse cut mode"}

# ---------------------------------------------------------------------------
# 4 outdoor / bed-like scan  (metadata first, legacy name heuristics fallback)
# ---------------------------------------------------------------------------
SOFT_WORDS = ("pillow", "throw", "cush", "mattress", "headboard", "sofa", "bench", "seat",
              "lounger", "backrest", "soft", "duvet", "bedding")
OUTDOOR_ALLOWED_CATS = {"planter_box", "planter_pot", "outdoor_side_table", "outdoor_bistro_table", "outdoor_bistro_chair"}
BED_CATS = {"bed", "daybed", "bunk", "crib", "mattress", "headboard", "bedding", "duvet", "pillow_stack", "throw_stack"}
BED_NAME_TOKENS = ("daybed", "bunk", "crib", "mattress", "headboard")
LEGACY_BED_PREFIXES = ("MasterBed_", "Bed2_", "MBed_", "Bed_", "Bedroom_", "Art_Bed", "Curtain_Bed", "CurtainRod_Bed", "O_BED")

daybed_names = []
tagged_objects = 0
outdoor_soft = []
outdoor_soft_details = []
for ob in bpy.data.objects:
    keys = ("fp_room", "fp_category", "fp_group", "fp_kind")
    if any(meta_values(ob, k) for k in keys):
        tagged_objects += 1
    name_l = ob.name.lower()
    cat = str(meta(ob, "fp_category", "") or "").strip().lower()
    rid = meta(ob, "fp_room")
    room_type = rooms.get(rid, {}).get("type") if rid in rooms else None
    # --- global bed-like name/category scan ---
    has_bed_name = any(k in name_l for k in BED_NAME_TOKENS)
    if cat:
        if cat in BED_CATS:
            if not (cat == "bed" and room_type == "bedroom"):
                daybed_names.append(ob.name)
        elif has_bed_name:
            daybed_names.append(ob.name)
    else:
        if has_bed_name and not any(ob.name.startswith(p) for p in LEGACY_BED_PREFIXES):
            daybed_names.append(ob.name)
    # --- outdoor soft/seating scan ---
    if ob.type not in ("MESH", "CURVE", "EMPTY"):
        continue
    c = obj_center_of(ob)
    obj_room = rid if rid in rooms else None
    if obj_room is None:
        for r in SPEC.get("rooms", []):
            if r.get("enclosure") == "open_sky" and point_in_poly(c.x, c.y, r["polygon"]):
                obj_room = r["id"]
                break
    if obj_room in open_sky_rooms:
        flagged = False
        if cat:
            if cat in OUTDOOR_ALLOWED_CATS:
                flagged = False
            else:
                flagged = (cat in BED_CATS) or any(w in cat for w in SOFT_WORDS) or any(w in name_l for w in SOFT_WORDS)
        else:
            flagged = any(w in name_l for w in SOFT_WORDS)
        if flagged:
            outdoor_soft.append(ob.name)
            outdoor_soft_details.append({"object": ob.name, "room": obj_room, "category": cat or None})

daybed_names = sorted(set(daybed_names))
outdoor_soft = sorted(set(outdoor_soft))
outdoor_pass = not daybed_names and not outdoor_soft
outdoor = {"pass": outdoor_pass, "daybed_bunk_etc_names": daybed_names,
           "soft_or_seating_in_open_sky": outdoor_soft, "soft_details": outdoor_soft_details,
           "soft_count": len(outdoor_soft), "open_sky_rooms": sorted(open_sky_rooms),
           "metadata_tagged_objects": tagged_objects,
           "policy": "metadata fp_room/fp_category first; legacy object-name heuristic only for untagged objects"}

all_pass = ceiling_pass and daylight_pass and cam_pass and outdoor_pass
res = {"blend": BLEND, "mode": MODE, "mode_source": MODE_SOURCE, "all_pass": all_pass,
       "summary": {"CEILING_MASK": "PASS" if ceiling_pass else "FAIL",
                   "DAYLIGHT": "PASS" if daylight_pass else "FAIL",
                   "CAMERA_CLEARANCE": "PASS" if cam_clear else "FAIL",
                   "CAMERA_OCCLUSION": "PASS" if cam_occ else "FAIL",
                   "OUTDOOR_BEDLIKE": "PASS" if outdoor_pass else "FAIL",
                   "OUTDOOR_SOFT_OBJECTS": len(outdoor_soft)},
       "checks": {"ceiling_mask": ceiling, "daylight": daylight, "camera": camera, "outdoor": outdoor}}
outp = Path(args.out)
if not outp.is_absolute():
    outp = Path.cwd() / outp
outp.parent.mkdir(parents=True, exist_ok=True)
outp.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
for k, v in res["summary"].items():
    print(f"QA {MODE}: {k}: {v}")
print(f"QA {MODE}: mode_source={MODE_SOURCE} metadata_tagged_objects={tagged_objects} -> ALL_PASS={all_pass} -> {outp.name}")
if not all_pass:
    if not ceiling_pass:
        print(" ceiling:", forbidden, roof_objs, missing)
    if not daylight_pass:
        print(" daylight: sky_blocked", sky_blocked[:4], "required_ok", req_ok, opening_res)
    if not cam_pass:
        if camera_errors:
            print(" camera:", "; ".join(camera_errors))
        print(" camera fails:", [k for k, v in cam_res.items() if not v["pass"]])
    if not outdoor_pass:
        print(" outdoor:", daybed_names[:6], outdoor_soft[:6], outdoor_soft_details[:4])
    raise SystemExit(1)
