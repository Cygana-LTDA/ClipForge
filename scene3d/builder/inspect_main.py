"""Entry point of `python -m scene3d.library inspect` inside Blender (scene3d/library/inspection.py
writes the job and starts it through the machine queue, like every Blender session).

    blender -b --factory-startup ... -P scene3d/builder/inspect_main.py -- --input <job.json>

For each model of the job: imports it exactly as the room builder does (assets.Models: hashed files
only, `nodes`/`exclude`, the size check), renders the views the job asks (front, back, top, side) in
Workbench with an orthographic camera, and measures the area of its horizontal faces by height. A material
goes, in tiles of the catalog's size as on the room's own surfaces, on a wall lit from one side (EEVEE):
the whole wall, half a metre of it and a floor seen by a person standing on it. The result goes to
`<out>/result.json` in the builder's own shape (ok, error, one entry per asset), written atomically.
"""
import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from scene3d.builder import assets, kits  # noqa: E402
from scene3d.library.catalog import load_library  # noqa: E402

# view -> (camera direction from the model's centre, camera rotation). The document's front is +z,
# Blender's -Y (plan.to_blender).
VIEWS = {"frente": ((0.0, -1.0, 0.0), (math.radians(90), 0.0, 0.0)),
         "fundo": ((0.0, 1.0, 0.0), (math.radians(90), 0.0, math.radians(180))),
         "lado": ((1.0, 0.0, 0.0), (math.radians(90), 0.0, math.radians(90))),
         "cima": ((0.0, 0.0, 1.0), (0.0, 0.0, 0.0))}
SPAN = {"frente": lambda w, d, h: max(w, h), "fundo": lambda w, d, h: max(w, h), "lado": lambda w, d, h: max(d, h),
        "cima": lambda w, d, h: max(w, d)}
UP_NORMAL = 0.98          # a face this close to level counts as horizontal (about 11 degrees)
BIN_M = 0.005


def _hashed(files: list) -> None:
    for f in files:
        if hashlib.sha256(Path(f["path"]).read_bytes()).hexdigest() != f["sha256"]:
            raise RuntimeError(f"{f['path']}: SHA-256 diferente do catálogo")


def _horizontal(objects) -> dict:
    """{height bin (integer, BIN_M each): area in m2 of the faces that look up}, in the room's metres."""
    out: dict = {}
    dg = bpy.context.evaluated_depsgraph_get()
    for obj in objects:
        if obj.type != "MESH":
            continue
        ev = obj.evaluated_get(dg)
        mesh = ev.to_mesh()
        mesh.calc_loop_triangles()
        world = obj.matrix_world
        points = [world @ v.co for v in mesh.vertices]
        for t in mesh.loop_triangles:
            a, b, c = (points[i] for i in t.vertices)
            n = (b - a).cross(c - a)
            area = n.length / 2
            if area > 0 and n.z / (2 * area) >= UP_NORMAL:
                k = round((a.z + b.z + c.z) / 3 / BIN_M)
                out[k] = out.get(k, 0.0) + area
        ev.to_mesh_clear()
    return out


def _scene(engine: str, size_px: int):
    """(scene, camera) of an empty file that renders square PNGs."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    r = scene.render
    r.engine = engine
    r.resolution_x = r.resolution_y = size_px
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.clip_end = 100.0
    return scene, cam


def _shoot(scene, path: Path) -> str:
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return path.name


def _plane(scene, name: str, corners: list, uvs: list, material) -> None:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(corners, [], [(0, 1, 2, 3)])
    layer = mesh.uv_layers.new(name="UVMap")
    for loop, uv in zip(layer.data, uvs):
        loop.uv = uv
    mesh.materials.append(material)
    scene.collection.objects.link(bpy.data.objects.new(name, mesh))


def _sample(asset, files: list, out: Path, size_px: int, wall_m: float, near_m: float) -> dict:
    scene, cam = _scene("BLENDER_EEVEE", size_px)
    scene.eevee.taa_render_samples = 32
    scene.view_settings.view_transform = "AgX"           # the rooms' own (looks.py)
    world = bpy.data.worlds.new("luz")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.8, 0.85, 1.0, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
    scene.world = world
    _hashed(files)
    mat = assets.load_material(asset, {"id": asset.id, "files": files})
    kits._set_mapping_scale(mat, 1.0)                    # as kits.shell: the UVs below are already in tiles
    t, half, far = asset.tile, wall_m, 6.0
    _plane(scene, "parede", [(-half, 0, -0.5), (half, 0, -0.5), (half, 0, wall_m + 0.5), (-half, 0, wall_m + 0.5)],
           [(-half / t, -0.5 / t), (half / t, -0.5 / t), (half / t, (wall_m + 0.5) / t), (-half / t, (wall_m + 0.5) / t)], mat)
    # the lamp grazes the wall from the upper left, so the relief and the shine show
    lamp = bpy.data.objects.new("lampada", bpy.data.lights.new("lampada", "AREA"))
    lamp.data.energy, lamp.data.size = 70.0, 0.8
    lamp.location = (-1.5, -1.1, wall_m + 0.2)
    lamp.rotation_euler = (Vector((0.2, 0.0, wall_m / 2)) - lamp.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(lamp)
    cam.data.type = "ORTHO"
    cam.location, cam.rotation_euler = (0.0, -3.0, wall_m / 2), (math.radians(90), 0.0, 0.0)
    images = {}
    for name, span in (("parede", wall_m), ("perto", near_m)):
        cam.data.ortho_scale = span
        images[name] = _shoot(scene, out / f"{asset.id}-{name}.png")
    bpy.data.objects.remove(bpy.data.objects["parede"])
    _plane(scene, "chao", [(-far, -2.0, 0), (far, -2.0, 0), (far, far, 0), (-far, far, 0)],
           [(-far / t, -2.0 / t), (far / t, -2.0 / t), (far / t, far / t), (-far / t, far / t)], mat)
    cam.data.type, cam.data.lens = "PERSP", 26.0
    cam.location = (0.0, -1.0, 1.6)
    cam.rotation_euler = (Vector((0.0, 1.2, 0.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    images["chao"] = _shoot(scene, out / f"{asset.id}-chao.png")
    return {"id": asset.id, "images": images}


def _inspect(asset, files: list, out: Path, size_px: int, views: list) -> dict:
    scene, cam = _scene("BLENDER_WORKBENCH", size_px)
    sh = scene.display.shading
    sh.light, sh.color_type, sh.show_cavity = "STUDIO", "TEXTURE", True
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("fundo")
    world.color = (0.32, 0.34, 0.37)
    scene.world = world
    _hashed(files)
    models = assets.Models(scene.collection)
    root = models.place(asset, {"id": asset.id, "files": files}, asset.id)
    bpy.context.view_layer.update()
    w, d, h = asset.size
    cam.data.type = "ORTHO"
    images = {}
    for name in views:
        direction, rotation = VIEWS[name]
        cam.data.ortho_scale = 1.1 * SPAN[name](w, d, h)      # inspection.view_span is the same number
        cam.location = Vector((0.0, 0.0, h / 2)) + Vector(direction) * (max(w, d, h) + 2.0)
        cam.rotation_euler = rotation
        images[name] = _shoot(scene, out / f"{asset.id}-{name}.png")
    return {"id": asset.id, "measured": [round(v, 4) for v in models.loaded[asset.id][1]], "images": images,
            "bin": BIN_M, "horizontal": {str(k): round(v, 6) for k, v in sorted(_horizontal(root.children_recursive).items())}}


def main() -> int:
    ap = argparse.ArgumentParser(prog="scene3d/builder/inspect_main.py")
    ap.add_argument("--input", required=True)
    job = json.loads(Path(ap.parse_args(sys.argv[sys.argv.index("--") + 1:]).input).read_text(encoding="utf-8"))
    out = Path(job["out"])
    result: dict = {"ok": True, "assets": []}
    try:
        library = load_library(Path(job["library"]))
        for item in job["assets"]:
            try:
                asset = library.get(item["id"])
                if asset.kind == "material":
                    found = _sample(asset, item["files"], out, job["pixels"], job["wall"], job["near"])
                else:
                    found = _inspect(asset, item["files"], out, job["pixels"], item["views"])
                result["assets"].append(found)
            except assets.AssetError as e:         # one bad model does not hide what the others show
                result["assets"].append({"id": item["id"], "error": str(e)})
    except Exception as e:      # noqa: BLE001 - every failure must reach result.json
        result.update(ok=False, error=f"{type(e).__name__}: {e}")
    tmp = out / "result.tmp"
    tmp.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, out / "result.json")
    return 0 if result["ok"] else 3


sys.exit(main())
