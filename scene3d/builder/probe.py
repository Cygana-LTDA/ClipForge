"""The light that reaches the filmed person, frame by frame (bpy; docs/index.html#cenario-3d-luz-pessoa).

A matte grey column stands on the mark, from the hips to the top of the head, in the room without her
shadow, and Cycles measures how much light it sends to the front. Light adds up, so one picture with the
lights the events never touch plus one per light they do gives every frame of the room by a sum, whatever
level a flicker asks for: the cost is per light, not per frame.

The measure then goes through the room's own view transform (AgX, look and exposure), and the result is the
ratio of display values against the room with every light on: a mid tone of the person darkens as much as the
same tone of the room does. Per channel, so a room left with a blue screen turns her blue.

It runs after the frames of the session, on a room nobody renders again.

The EEVEE Light Probe Volume was left out: its bake is static, so it cannot follow the light
events, and Python cannot read the result back.
"""
from __future__ import annotations

import math

from . import engines, plan

try:
    import bpy
    import numpy as np
except ImportError:          # imported by the pure-Python tests only
    bpy = np = None

SIZE = (48, 96)
SAMPLES = 512
RADIUS_M = 0.2
FROM_SHARE = 0.5             # of her height: what the viewer judges is the torso and the face
GREY = 0.5                   # reflectance of the column
TONE = 0.3                   # reflectance the display ratio is read at: between skin and clothes
# With little light she is dark but still seen, and gone only without any (the user's decision). The measure
# alone would leave a silhouette in a room that still shows its screens and LEDs: they light the picture, not
# her. Chosen by eye on a room with the lamps off, where 3/255 was measured, after the ad's default grade:
# it crushes the blacks, and at 40 she was fine on the boards and gone in the ad.
FLOOR = 96
FLOOR_SHARE = 0.002          # of the full light: the floor fades to nothing below it


def visible(gain, share: float) -> list[int]:
    """`gain` (0-255) not below the floor, while `share` of the room's full light still reaches her."""
    floor = round(FLOOR * min(1.0, max(0.0, share) / FLOOR_SHARE))
    return [max(int(v), floor) for v in gain]


def _column(collection, mark, height: float):
    lo = height * FROM_SHARE
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=RADIUS_M, depth=height - lo)
    obj = bpy.context.active_object
    obj.location = plan.to_blender((mark[0], mark[1] + (lo + height) / 2, mark[2]))
    for p in obj.data.polygons:
        p.use_smooth = True
    mat = bpy.data.materials.new("probe")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    diffuse = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = (GREY, GREY, GREY, 1.0)
    nt.links.new(diffuse.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    obj.data.materials.append(mat)
    return obj


def _setup(scene_bl, mark, height: float, seed: int, gpu_name: str):
    """Only the column is seen; everything else goes on lighting and shading it."""
    for o in scene_bl.objects:
        o.visible_camera = False
    column = _column(scene_bl.collection, mark, height)
    engines.cycles(scene_bl, {"width": SIZE[0], "height": SIZE[1], "samples": SAMPLES,
                              "threads": scene_bl.render.threads}, seed, gpu_name)
    scene_bl.cycles.use_denoising = False                 # the mean of the column is the measure
    r = scene_bl.render
    r.film_transparent = True
    r.image_settings.file_format = "OPEN_EXR"             # scene light, before the view transform
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "32"
    cam = bpy.data.cameras.new("probe")
    cam.type = "ORTHO"
    cam.ortho_scale = height * (1 - FROM_SHARE) * 1.1
    obj = bpy.data.objects.new("probe", cam)
    scene_bl.collection.objects.link(obj)
    obj.location = plan.to_blender((mark[0], mark[1] + height * (1 + FROM_SHARE) / 2, mark[2] + 1.0))
    obj.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene_bl.camera = obj
    return column


def _measure(scene_bl, path) -> "np.ndarray":
    """Mean linear RGB of the column."""
    scene_bl.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(str(path))
    px = np.empty(SIZE[0] * SIZE[1] * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    path.unlink()
    px = px.reshape(-1, 4)                                # colour premultiplied by the alpha
    return px[:, :3].sum(axis=0) / max(float(px[:, 3].sum()), 1e-6)


def _display(scene_bl, linear: "np.ndarray", path) -> "np.ndarray":
    """What the room's view transform shows for each linear RGB (n, 3), in 0-1."""
    n = len(linear)
    img = bpy.data.images.new("probe-tones", n, 1, float_buffer=True)
    img.pixels.foreach_set(np.concatenate([linear, np.ones((n, 1))], axis=1).astype(np.float32).ravel())
    s = scene_bl.render.image_settings
    s.file_format, s.color_mode, s.color_depth = "PNG", "RGB", "16"
    img.save_render(str(path), scene=scene_bl)
    bpy.data.images.remove(img)
    out = bpy.data.images.load(str(path))
    out.colorspace_settings.name = "Non-Color"            # the codes as written
    px = np.empty(n * 4, np.float32)
    out.pixels.foreach_get(px)
    bpy.data.images.remove(out)
    path.unlink()
    return px.reshape(-1, 4)[:, :3]


def measure(scene_bl, rig, room_in: dict, mark, height: float, seed: int, gpu_name: str, folder) -> dict:
    """{"gains": [[r, g, b] in 0-255 per frame of the room], "light": linear facts}."""
    frames = room_in["frames"]
    levels, black = plan.light_levels(room_in["events"], list(rig), frames, seed, room_in["id"])
    moved = [lid for lid in rig if any(v != 1.0 for v in levels[lid])]
    if getattr(rig, "leds", None) is not None:
        rig.leds.set_frame(0)
    for screen in getattr(rig, "screens", ()):
        screen.load(0)
    column = _setup(scene_bl, mark, height, seed, gpu_name)

    def shot(on):
        for lid, light in rig.items():
            light.set_level(1.0 if lid not in moved or lid == on else 0.0)
        return _measure(scene_bl, folder / "probe.exr")
    base = shot(None)
    parts = {lid: np.maximum(shot(lid) - base, 0.0) for lid in moved}
    lit = np.array([base + sum((parts[lid] * levels[lid][k] for lid in moved), np.zeros(3)) for k in range(frames)])
    full = base + sum(parts.values(), np.zeros(3))
    shown = _display(scene_bl, np.vstack([full, lit]) * TONE / GREY, folder / "probe.png")
    gains = np.clip(shown[1:] / np.maximum(shown[0], 1e-4), 0.0, 1.0)
    for o in (column, scene_bl.camera):                   # the next person of the room is measured without this one
        bpy.data.objects.remove(o)
    share = lit.mean(axis=1) / max(float(full.mean()), 1e-9)
    return {"gains": [[0, 0, 0] if k in black else visible(np.rint(g * 255), float(share[k])) for k, g in enumerate(gains)],
            "light": {"rest": [round(float(v), 5) for v in base],
                      "lights": {lid: [round(float(v), 5) for v in e] for lid, e in parts.items()},
                      "shown": [round(float(v), 4) for v in shown[0]]}}
