#!/usr/bin/env python3
"""Headless studio product render for the product-lifestyle-photography skill.

Run inside Blender (Blender 5.x; see references/blender-render.md):

    blender -b --factory-startup --python blender_studio_render.py -- \
        --model <file.glb|gltf|obj|fbx|stl|blend> --out <render.png> \
        [--size 2048|WxH] [--backdrop neutral|white] \
        [--view three-quarter|front|side|back|iso] [--samples 128] \
        [--engine cycles|eevee] [--margin 1.14] [--seed 7] [--exposure 0]

Sets up a clean studio (seamless cyclorama, soft key/fill/rim lights, contact shadow), frames
the model automatically, renders one still and prints one `RESULT {...}` JSON line with the
Blender version, model bounds and any warnings. It never adds text, props or overlays.

The model is rendered as supplied: the script does not reshape it. Check the render against the
reference photos (references/failure-modes.md) before delivering it.
"""
import argparse
import json
import math
import sys
from pathlib import Path

try:
    import bpy
    from mathutils import Vector
except ImportError:  # running under plain Python
    print(
        "This script must be run inside Blender, e.g.\n"
        "  blender -b --factory-startup --python blender_studio_render.py -- "
        "--model model.glb --out render.png",
        file=sys.stderr,
    )
    raise SystemExit(2)


MODEL_EXTENSIONS = (".glb", ".gltf", ".obj", ".fbx", ".stl", ".blend")

# azimuth (degrees from the front, towards camera-right) and elevation above the horizon
VIEWS = {
    "three-quarter": (35.0, 15.0),
    "front": (0.0, 8.0),
    "side": (90.0, 8.0),
    "back": (180.0, 8.0),
    "iso": (45.0, 35.264),
}


def parse_args(argv):
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(
        prog="blender_studio_render.py",
        description="Render a supplied 3D model as a clean studio product shot (PNG).",
    )
    parser.add_argument("--model", required=True, help="3D model file (glb/gltf, obj, fbx, stl, blend)")
    parser.add_argument("--out", required=True, help="output PNG path")
    parser.add_argument("--size", default="2048", help="2048 (square) or WxH, e.g. 2048x2048")
    parser.add_argument("--backdrop", choices=("neutral", "white"), default="neutral",
                        help="neutral = soft light-grey seamless; white = pure-white backdrop")
    parser.add_argument("--view", choices=tuple(VIEWS), default="three-quarter")
    parser.add_argument("--samples", type=int, default=128)
    parser.add_argument("--engine", choices=("cycles", "eevee"), default="cycles")
    parser.add_argument("--margin", type=float, default=1.14, help="framing margin factor (>= 1.0)")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--exposure", type=float, default=0.0, help="exposure adjustment in stops")
    parser.add_argument("--json", default="", help="optional path to write the result summary JSON")
    return parser.parse_args(argv)


def parse_size(text):
    text = str(text).lower().replace(" ", "")
    if "x" in text:
        w, h = text.split("x", 1)
        w, h = int(w), int(h)
    else:
        w = h = int(text)
    if w < 16 or h < 16:
        raise ValueError("--size must be at least 16x16")
    return w, h


def fail(message):
    print("ERROR: " + message, file=sys.stderr)
    raise SystemExit(2)


def read_model(args, model_path):
    """Import or open the model; return (targets, warnings)."""
    warnings = []
    ext = model_path.suffix.lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(model_path))
        for obj in list(bpy.data.objects):
            if obj.type in {"CAMERA", "LIGHT"}:
                bpy.data.objects.remove(obj, do_unlink=True)
        targets = list(bpy.context.scene.objects)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        try:
            if ext in (".glb", ".gltf"):
                bpy.ops.import_scene.gltf(filepath=str(model_path))
            elif ext == ".obj":
                bpy.ops.wm.obj_import(filepath=str(model_path))
            elif ext == ".fbx":
                bpy.ops.import_scene.fbx(filepath=str(model_path))
            elif ext == ".stl":
                bpy.ops.wm.stl_import(filepath=str(model_path))
            else:  # pragma: no cover - guarded by the extension check in main
                fail("unsupported model format: %s" % ext)
        except Exception as exc:  # noqa: BLE001
            fail("could not import %s: %s" % (model_path, exc))
        targets = list(bpy.context.scene.objects)
    if not targets:
        fail("the model file contains no objects")
    return targets, warnings


def mesh_bbox(objects):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    lo = Vector((float("inf"), float("inf"), float("inf")))
    hi = Vector((float("-inf"), float("-inf"), float("-inf")))
    found = False
    for obj in objects:
        if obj.type != "MESH":
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        for corner in eval_obj.bound_box:
            p = eval_obj.matrix_world @ Vector(corner)
            lo.x, lo.y, lo.z = min(lo.x, p.x), min(lo.y, p.y), min(lo.z, p.z)
            hi.x, hi.y, hi.z = max(hi.x, p.x), max(hi.y, p.y), max(hi.z, p.z)
            found = True
    if not found:
        fail("the model file contains no mesh geometry")
    return lo, hi


def centre_on_floor(objects):
    """Shift root objects so the mesh bounding box sits centred on the world origin floor."""
    lo, hi = mesh_bbox(objects)
    offset = Vector((-(lo.x + hi.x) * 0.5, -(lo.y + hi.y) * 0.5, -lo.z))
    obj_ids = {id(o) for o in objects}
    for obj in objects:
        if obj.parent is None or id(obj.parent) not in obj_ids:
            obj.location = obj.location + offset
    bpy.context.view_layer.update()
    lo, hi = mesh_bbox(objects)
    return lo, hi


def ensure_materials(mesh_objects, warnings):
    default_mat = None
    missing = 0

    def fallback():
        nonlocal default_mat
        if default_mat is None:
            default_mat = make_principled_material("DefaultNeutralGrey", (0.55, 0.55, 0.56, 1.0), 0.6)
        return default_mat

    for obj in mesh_objects:
        mats = obj.data.materials
        if len(mats) == 0:
            missing += 1
            mats.append(fallback())
            continue
        for i, mat in enumerate(mats):
            if mat is None:
                missing += 1
                mats[i] = fallback()
    if missing:
        warnings.append("%d material slot(s) were empty; assigned neutral grey" % missing)


def make_principled_material(name, base_color, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
        spec = bsdf.inputs.get("Specular IOR Level")
        if spec is not None:
            spec.default_value = 0.3
    return mat


def build_cyclorama(radius, backdrop):
    """Seamless floor-to-wall cyclorama behind the product; camera looks from -Y towards +Y."""
    extent = 14.0 * radius
    cove = 1.25 * radius
    wall_height = 6.0 * radius
    flat_end = 1.5 * radius
    profile = [(-extent, 0.0), (flat_end, 0.0)]
    steps = 20
    for i in range(1, steps + 1):
        t = -math.pi * 0.5 + (math.pi * 0.5) * i / steps
        profile.append((flat_end + cove * math.cos(t), cove + cove * math.sin(t)))
    profile.append((flat_end + cove, wall_height))

    verts = []
    for y, z in profile:
        verts.append((-extent, y, z))
        verts.append((extent, y, z))
    faces = []
    for i in range(len(profile) - 1):
        a = i * 2
        faces.append((a, a + 1, a + 3, a + 2))

    mesh = bpy.data.meshes.new("StudioCyclorama")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new("StudioCyclorama", mesh)
    bpy.context.scene.collection.objects.link(obj)
    if backdrop == "white":
        mat = make_principled_material("BackdropWhite", (1.0, 1.0, 1.0, 1.0), 0.75)
    else:
        mat = make_principled_material("BackdropNeutral", (0.78, 0.78, 0.80, 1.0), 0.85)
    mesh.materials.append(mat)
    return obj


def setup_world(backdrop):
    world = bpy.data.worlds.new("StudioWorld")
    world.use_nodes = True
    nodes = world.node_tree.nodes
    bg = next((n for n in nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = nodes.new("ShaderNodeBackground")
        out = next((n for n in nodes if n.type == "OUTPUT_WORLD"), None) or nodes.new("ShaderNodeOutputWorld")
        world.node_tree.links.new(bg.outputs[0], out.inputs[0])
    if backdrop == "white":
        bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs["Strength"].default_value = 1.0
    else:
        bg.inputs["Color"].default_value = (0.72, 0.73, 0.76, 1.0)
        bg.inputs["Strength"].default_value = 0.45
    bpy.context.scene.world = world


def add_area_light(name, centre, radius, azimuth, elevation, distance_factor, size_factor, energy):
    az = math.radians(azimuth)
    el = math.radians(elevation)
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    pos = centre + direction * (distance_factor * radius)
    light = bpy.data.lights.new(name, "AREA")
    light.shape = "DISK"
    light.size = size_factor * radius
    light.energy = energy
    obj = bpy.data.objects.new(name, light)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = pos
    obj.rotation_euler = (centre - pos).to_track_quat("-Z", "Y").to_euler()
    try:
        obj.visible_camera = False
    except Exception:  # noqa: BLE001 - older builds
        pass
    return obj


def setup_lights(centre, radius):
    key_d = 2.7 * radius
    key_e = 110.0 * key_d * key_d
    add_area_light("KeyLight", centre, radius, -40.0, 38.0, 2.7, 1.6, key_e)
    fill_d = 3.0 * radius
    fill_e = 0.40 * key_e * (fill_d / key_d) ** 2
    add_area_light("FillLight", centre, radius, 55.0, 14.0, 3.0, 2.4, fill_e)
    rim_d = 2.6 * radius
    rim_e = 0.90 * key_e * (rim_d / key_d) ** 2
    add_area_light("RimLight", centre, radius, 165.0, 45.0, 2.6, 1.2, rim_e)


def setup_camera(view, centre, radius, width, height, margin):
    azimuth, elevation = VIEWS[view]
    az = math.radians(azimuth)
    el = math.radians(elevation)
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam_data = bpy.data.cameras.new("StudioCamera")
    cam = bpy.data.objects.new("StudioCamera", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    ratio = min(width, height) / float(max(width, height))
    if view == "iso":
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = 2.0 * radius * margin
        distance = 6.0 * radius
        cam_data.clip_start = 0.001 * radius
        cam_data.clip_end = 100.0 * radius
    else:
        cam_data.type = "PERSP"
        cam_data.lens = 50.0
        cam_data.sensor_width = 36.0
        cam_data.sensor_fit = "AUTO"
        half_min_fov = math.atan(cam_data.sensor_width * ratio / (2.0 * cam_data.lens))
        distance = radius / math.sin(half_min_fov) * margin
        cam_data.clip_start = max(1e-4, distance * 0.01)
        cam_data.clip_end = distance * 20.0
    cam.location = centre + direction * distance
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    return cam


def setup_gpu_device():
    """Try to put Cycles on the GPU; return the device label used."""
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except Exception:  # noqa: BLE001
        return "CPU"
    for dev_type in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            gpu_devices = [d for d in prefs.devices if d.type == dev_type]
            if not gpu_devices:
                continue
            for device in prefs.devices:
                device.use = device.type == dev_type
            return dev_type
        except Exception:  # noqa: BLE001
            continue
    return "CPU"


def configure_render(args, width, height, out_path):
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.filepath = str(out_path)
    try:
        scene.view_settings.view_transform = "Standard" if args.backdrop == "white" else "AgX"
    except Exception:  # noqa: BLE001
        pass
    try:
        scene.view_settings.look = "None"
    except Exception:  # noqa: BLE001
        pass
    scene.view_settings.exposure = args.exposure

    engine_used = "CYCLES"
    device = None
    if args.engine == "eevee":
        chosen = None
        for candidate in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                scene.render.engine = candidate
                chosen = candidate
                break
            except Exception:  # noqa: BLE001
                continue
        if chosen is None:
            chosen = "CYCLES"
        engine_used = chosen
        if chosen != "CYCLES":
            try:
                scene.eevee.taa_render_samples = args.samples
            except Exception:  # noqa: BLE001
                pass
            return engine_used, "GPU/EEVEE"
    if engine_used == "CYCLES":
        scene.render.engine = "CYCLES"
        scene.cycles.samples = args.samples
        scene.cycles.seed = args.seed
        try:
            scene.cycles.use_denoising = True
        except Exception:  # noqa: BLE001
            pass
        device = setup_gpu_device()
        try:
            scene.cycles.device = "GPU" if device != "CPU" else "CPU"
        except Exception:  # noqa: BLE001
            device = "CPU"
            try:
                scene.cycles.device = "CPU"
            except Exception:  # noqa: BLE001
                pass
    return engine_used, device


def main(argv=None):
    args = parse_args(sys.argv if argv is None else argv)
    model_path = Path(args.model).expanduser().resolve()
    if not model_path.is_file():
        fail("model not found: %s" % model_path)
    if model_path.suffix.lower() not in MODEL_EXTENSIONS:
        fail("unsupported model format %s (use glb/gltf, obj, fbx, stl or blend)" % model_path.suffix)
    try:
        width, height = parse_size(args.size)
    except ValueError as exc:
        fail(str(exc))
    if args.margin < 1.0:
        fail("--margin must be >= 1.0")
    out_path = Path(args.out).expanduser().resolve()
    if out_path.suffix.lower() != ".png":
        out_path = out_path.with_suffix(".png")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    targets, warnings = read_model(args, model_path)
    mesh_objects = [o for o in targets if o.type == "MESH"]
    if not mesh_objects:
        fail("the model file contains no mesh geometry")
    ensure_materials(mesh_objects, warnings)

    lo, hi = centre_on_floor(mesh_objects)
    dims = hi - lo
    radius = 0.5 * Vector(dims).length
    if not math.isfinite(radius) or radius <= 0.0:
        fail("the model has an empty or invalid bounding box")
    centre = Vector(((lo.x + hi.x) * 0.5, (lo.y + hi.y) * 0.5, (lo.z + hi.z) * 0.5))

    build_cyclorama(radius, args.backdrop)
    setup_world(args.backdrop)
    setup_lights(centre, radius)
    setup_camera(args.view, centre, radius, width, height, args.margin)
    engine_used, device = configure_render(args, width, height, out_path)

    bpy.ops.render.render(write_still=True)
    if not out_path.is_file():
        fail("render finished but no file was written to %s" % out_path)

    result = {
        "out": str(out_path),
        "blender": bpy.app.version_string,
        "engine": engine_used,
        "device": device,
        "backdrop": args.backdrop,
        "view": args.view,
        "size": [width, height],
        "samples": args.samples,
        "model": str(model_path),
        "bounds": {
            "min": [round(v, 6) for v in (lo.x, lo.y, lo.z)],
            "max": [round(v, 6) for v in (hi.x, hi.y, hi.z)],
            "radius": round(radius, 6),
        },
        "warnings": warnings,
    }
    if args.json:
        jp = Path(args.json).expanduser().resolve()
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("RESULT " + json.dumps(result))
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        print("ERROR: %s" % exc, file=sys.stderr)
        code = 1
    sys.exit(code)
