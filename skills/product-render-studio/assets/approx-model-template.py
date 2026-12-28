# Approximate-model builder starting point (lathe profile; adapt or replace per product).
# Run: blender -b --factory-startup --python approx-model-template.py -- --out <model.glb> [--blend <model.blend>]
# Eligible only for rigid, simple hard-surface products after explicit user opt-in.
import argparse
import math
import sys

import bmesh
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default="work/product-model.glb")
ap.add_argument("--blend", default="")
args = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
# (radius, height) in metres, from the Product Lock or a plausible stated size.
profile = [(0.0, 0.0), (0.045, 0.0), (0.050, 0.006), (0.054, 0.092),
           (0.050, 0.092), (0.046, 0.010), (0.0, 0.010)]
segments = 64
verts = [(r * math.cos(2 * math.pi * s / segments), r * math.sin(2 * math.pi * s / segments), z)
         for r, z in profile for s in range(segments)]
faces = []
for i in range(len(profile) - 1):
    for s in range(segments):
        a = i * segments + s
        b = i * segments + (s + 1) % segments
        faces.append((a, b, b + segments, a + segments))
mesh = bpy.data.meshes.new("ProductMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()
obj = bpy.data.objects.new("Product", mesh)
bpy.context.scene.collection.objects.link(obj)
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

mat = bpy.data.materials.new("Surface")
mat.use_nodes = True
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Base Color"].default_value = (0.72, 0.69, 0.63, 1.0)  # linear colour from the Lock
bsdf.inputs["Roughness"].default_value = 0.35
mesh.materials.append(mat)

# Add product-specific parts (bounds, counts, labels) in this script; keep it beside the deliverable.
if args.blend:
    bpy.ops.wm.save_as_mainfile(filepath=args.blend)
bpy.ops.export_scene.gltf(filepath=args.out, export_format="GLB")
print("WROTE", args.out)
