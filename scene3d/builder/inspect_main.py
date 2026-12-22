"""Entry point of `python -m scene3d.library inspect` inside Blender (scene3d/library/inspection.py
writes the job and starts it through the machine queue, like every Blender session).

    blender -b --factory-startup ... -P scene3d/builder/inspect_main.py -- --input <job.json>

For each model of the job: imports it exactly as the room builder does (assets.Models: hashed files
only, `nodes`/`exclude`, the size check), renders the front, the back and the top in Workbench with an
orthographic camera, and measures the area of its horizontal faces by height. The result goes to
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

from scene3d.builder import assets  # noqa: E402
from scene3d.library.catalog import load_library  # noqa: E402

# view -> (camera direction from the model's centre, camera rotation). The document's front is +z,
# Blender's -Y (plan.to_blender).
VIEWS = {"frente": ((0.0, -1.0, 0.0), (math.radians(90), 0.0, 0.0)),
         "fundo": ((0.0, 1.0, 0.0), (math.radians(90), 0.0, math.radians(180))),
         "cima": ((0.0, 0.0, 1.0), (0.0, 0.0, 0.0))}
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


def _inspect(asset, files: list, out: Path, size_px: int) -> dict:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    r = scene.render
    r.engine = "BLENDER_WORKBENCH"
    r.resolution_x = r.resolution_y = size_px
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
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
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    cam.data.clip_end = 100.0
    images = {}
    for name, (direction, rotation) in VIEWS.items():
        cam.data.ortho_scale = 1.1 * (max(w, d) if name == "cima" else max(w, h))
        cam.location = Vector((0.0, 0.0, h / 2)) + Vector(direction) * (max(w, d, h) + 2.0)
        cam.rotation_euler = rotation
        path = out / f"{asset.id}-{name}.png"
        r.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        images[name] = path.name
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
                result["assets"].append(_inspect(library.get(item["id"]), item["files"], out, job["pixels"]))
            except assets.AssetError as e:         # one bad model does not hide what the others show
                result["assets"].append({"id": item["id"], "error": str(e)})
    except Exception as e:      # noqa: BLE001 - every failure must reach result.json
        result.update(ok=False, error=f"{type(e).__name__}: {e}")
    tmp = out / "result.tmp"
    tmp.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, out / "result.json")
    return 0 if result["ok"] else 3


sys.exit(main())
