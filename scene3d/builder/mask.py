"""The occlusion mask of a room (bpy): white where the furniture of `props[].front` covers the person,
black everywhere else (docs/index.html#cenario-3d-frente).

Drawn by the Workbench from the very objects of the room, seen by the very camera of the render: flat
light, one colour per object, black world. It depends on no light, repeats bit for bit and serves a room
rendered in any engine. An object nearer than the counter stays black, so it goes on hiding the counter.
`Raw` as the view transform keeps the anti-aliased edge linear: the grey of an edge pixel is its coverage.

The top of the counter is cut by its real geometry: its upward faces go to an object of their own, in black,
so the white starts at the front edge of the top, at any rotation (validate/front.py says why there).

It runs after every frame of the room is done, on objects nobody uses again: the next room starts empty.
"""
from __future__ import annotations

from scene3d.validate import registry as R

try:
    import bpy
    import bmesh
except ImportError:          # imported by the pure-Python tests only
    bpy = None

BLACK, WHITE = (0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0, 1.0)
# What counts as the top: faces that look up, this near the highest point of the piece, and the chamfers
# (45 degrees) that lean away from the camera, on the sides. The chamfer of the front edge leans to it and
# stays with the front, so the white begins at the outline of the piece.
TOP_NORMAL = 0.9
CHAMFER_NORMAL = 0.5
TOP_DEPTH_M = 0.02
SAMPLES = "32"
# The Workbench averages its samples to 0.99 of the colour (252.5 of 255, measured on the RX): this much more
# exposure makes the inside of the counter a full 255, so nothing of the person shows through it.
WHITE_EXPOSURE = 0.02


def _family(root) -> list:
    """The object and everything under it."""
    out = [root]
    for o in out:
        out.extend(o.children)
    return [o for o in out if o.type in ("MESH", "CURVE")]


def _cut_top(objects: list, collection, eye) -> int:
    """Moves the top faces of a piece to black copies; returns how many faces that was."""
    meshes = [o for o in objects if o.type == "MESH" and o.data.vertices]
    top = max((o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices)
    count = 0
    for o in meshes:
        world = o.matrix_world
        turn = world.to_3x3().inverted().transposed()

        def looks_up(p) -> bool:
            n, to_eye = (turn @ p.normal).normalized(), eye - world @ p.center
            return n.z > TOP_NORMAL or n.z > CHAMFER_NORMAL and n.x * to_eye.x + n.y * to_eye.y < 0
        faces = {p.index for p in o.data.polygons if looks_up(p)
                 and all((world @ o.data.vertices[i].co).z >= top - TOP_DEPTH_M for i in p.vertices)}
        if not faces:
            continue
        count += len(faces)
        lid = o.copy()
        collection.objects.link(lid)
        lid.matrix_world = world
        lid.color = BLACK
        source = o.data                      # may be shared with other copies of the model
        for obj, keep in ((o, False), (lid, True)):
            obj.data = source.copy()
            bm = bmesh.new()
            bm.from_mesh(source)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.index in faces) != keep], context="FACES")
            bm.to_mesh(obj.data)
            bm.free()
    return count


def render(scene_bl, roots: dict, front: dict, path) -> dict:
    """`roots` {prop id: its root object}; `front` validate/front.front_props of the room."""
    for o in scene_bl.objects:
        o.color = BLACK
    faces = 0
    bpy.context.view_layer.update()
    for pid, on_floor in front.items():
        family = _family(roots[pid])
        for o in family:
            o.color = WHITE
        if on_floor:
            faces += _cut_top(family, scene_bl.collection, scene_bl.camera.matrix_world.translation)
    r = scene_bl.render
    r.engine = "BLENDER_WORKBENCH"
    r.resolution_x, r.resolution_y = R.FRAME["width"], R.FRAME["height"]
    r.film_transparent = False
    r.image_settings.color_mode = "BW"
    r.dither_intensity = 0.0               # noise would let the person through the counter, one level at a time
    world = bpy.data.worlds.new("mask")
    world.color = BLACK[:3]
    scene_bl.world = world
    sh = scene_bl.display.shading
    sh.light = "FLAT"
    sh.color_type = "OBJECT"
    for off in ("show_cavity", "show_shadows", "show_object_outline", "show_specular_highlight", "show_xray",
                "show_backface_culling", "use_dof"):
        setattr(sh, off, False)
    scene_bl.display.render_aa = SAMPLES
    vs = scene_bl.view_settings
    vs.view_transform, vs.look = "Raw", "None"
    vs.exposure, vs.gamma = WHITE_EXPOSURE, 1.0
    r.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return {"props": list(front), "topFaces": faces}
