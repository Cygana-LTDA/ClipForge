"""Room kits of registry.KITS (bpy): the parametric shell and the signs of use of each kit.

Shell. Floor, ceiling, back wall and the two side walls, built as meshes directly in world
coordinates (identity transforms), so the procedural wear in materials.py can read the height and
the distance to the walls from the world position. The document's fourth wall (z = 0) is open;
the floor, the ceiling and the side walls go on past it by `apron` metres, to behind the camera,
so a camera standing outside the room's depth never sees the void at the frame edges. The back of
that apron stays open: the look's HDRI enters the room from behind the camera, like the F0 room.
On the lateral dolly (F3) a side wall facing a neighbour room stops at the pillar face instead
(Room.apron_sides, builder/pillar.py).

Surfaces. A `surfaces` asset of the document (a catalog material) replaces the kit's own material
on that surface; each surface gets its own copy of the material (the images are shared, so a copy
costs no texture memory) because the wear differs between walls, floor and ceiling.

Use (docs/index.html#cenario-3d-regras, «Realismo»: a clean, empty room reads as a scale model). Besides
the grime and dust of materials.add_wear, each kit lays out, from plan.wear_layout (seeded,
avoiding the props and the cast marks): baseboards, wall outlets, a stack of cardboard boxes with
one out of line, loose cables on the floor and, per kit, a ceiling cable tray, conduit with a
junction box, worn floor tape, a split air conditioner and a smoke detector (server room) or a
cork board with papers, a bin, a sheet on the floor and a light switch (small office). Nothing
carries a third-party brand (section 4).
"""
from __future__ import annotations

import math

from . import plan

try:
    import bpy
    import bmesh
except ImportError:          # imported by the pure-Python tests (implementation tables) only
    bpy = None

from . import materials as M

# Kit palettes: the kit's own surface materials when the document names no catalog material.
PALETTES = {
    "sala-servidor": {
        "walls": ("paint", (0.6, 0.63, 0.645)),
        "floor": ("tiles", ((0.47, 0.48, 0.49), (0.43, 0.44, 0.45)), (0.1, 0.1, 0.1), 0.6, 0.004),
        "ceiling": ("tiles", ((0.78, 0.78, 0.76), (0.75, 0.75, 0.73)), (0.5, 0.5, 0.49), 0.6, 0.012),
        "baseboard": (0.12, 0.12, 0.13),
    },
    "escritorio-pequeno": {
        "walls": ("paint", (0.6, 0.57, 0.52)),
        "floor": ("speckled", (0.2, 0.18, 0.155)),
        "ceiling": ("paint", (0.72, 0.71, 0.68)),
        "baseboard": (0.8, 0.78, 0.74),
    },
}


class Room:
    """What the kit needs to know about the room being built."""

    def __init__(self, kit: str, size, collection, seed: int, room_id: str, apron: float, footprints: list,
                 shelves: list | None = None):
        self.kit = kit
        self.size = tuple(float(v) for v in size)
        self.collection = collection
        self.seed = seed
        self.room_id = room_id
        self.apron = apron
        self.footprints = footprints
        self.shelves = shelves or []
        # (left, right) extent of the side walls past the open fourth wall; None = `apron` on both.
        # The lateral dolly (F3) stops a side wall at the pillar face where a neighbour room stands
        # (builder/pillar.py), so the camera can slide past the room's edge.
        self.apron_sides: tuple[float, float] | None = None
        self.facts: dict = {}


# ---------------------------------------------------------------- mesh helpers


def _mesh_object(ctx: Room, name: str, verts, faces, uvs, material):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bv = [bm.verts.new(v) for v in verts]
    layer = bm.loops.layers.uv.new("UVMap")
    for f, fuv in zip(faces, uvs):
        face = bm.faces.new([bv[i] for i in f])
        for loop, uv in zip(face.loops, fuv):
            loop[layer].uv = uv
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    ctx.collection.objects.link(obj)
    return obj


def _quad(ctx: Room, name: str, corners, uv_of, material):
    """One quad from 4 corners in counter-clockwise order seen from the side it faces."""
    return _mesh_object(ctx, name, corners, [(0, 1, 2, 3)], [[uv_of(c) for c in corners]], material)


def box(ctx: Room, name: str, center, size, material, rot_z: float = 0.0, bevel: float = 0.0):
    """Axis-aligned box (Blender axes) of `size` centred at `center`, turned by rot_z degrees."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    ctx.collection.objects.link(obj)
    obj.location = center
    obj.rotation_euler = (0.0, 0.0, math.radians(rot_z))
    return obj


def cylinder(ctx: Room, name: str, center, radius: float, depth: float, material, axis: str = "Z",
             segments: int = 12, cap: bool = True):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, segments=segments, radius1=radius, radius2=radius, depth=depth)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    ctx.collection.objects.link(obj)
    obj.location = center
    obj.rotation_euler = {"Z": (0, 0, 0), "X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0)}[axis]
    return obj


def cable(ctx: Room, name: str, points_bl, radius: float, material):
    """Round cable through Blender points (a Bezier curve with automatic handles)."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    curve.resolution_u = 6
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points_bl) - 1)
    for bp, p in zip(spline.bezier_points, points_bl):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    curve.materials.append(material)
    obj = bpy.data.objects.new(name, curve)
    ctx.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------- shell


def _surface_material(ctx: Room, surface: str, catalog_mat, tile: float | None):
    if catalog_mat is not None:
        mat = catalog_mat.copy()
        mat.name = f"{ctx.room_id}-{surface}-{catalog_mat.name}"
        scale = 1.0
    else:
        spec = PALETTES[ctx.kit][surface]
        name = f"{ctx.room_id}-{surface}"
        if spec[0] == "paint":
            mat = M.paint(name, spec[1], ctx.seed)
        elif spec[0] == "tiles":
            mat = M.tiles(name, spec[1], spec[2], spec[3], ctx.seed, mortar_size=spec[4])
        else:
            mat = M.speckled(name, spec[1], ctx.seed)
        tile = None
    w, d, _ = ctx.size
    M.add_wear(mat, surface, w, d, ctx.seed)
    return mat, tile


def shell(ctx: Room, surfaces: dict) -> dict:
    """Floor, ceiling and three walls (module docstring). `surfaces` maps floor/walls/ceiling to
    (catalog material or None, tile metres or None)."""
    w, d, h = ctx.size
    hw, a = w / 2, ctx.apron
    al, ar = ctx.apron_sides or (a, a)
    mats = {s: _surface_material(ctx, s, *surfaces.get(s, (None, None))) for s in ("floor", "walls", "ceiling")}

    def uv(tile, fu, fv):
        t = tile or 1.0
        return lambda c: (fu(c) / t, fv(c) / t)

    fm, ft = mats["floor"]
    _quad(ctx, "floor", [(-hw, -a, 0), (hw, -a, 0), (hw, d, 0), (-hw, d, 0)], uv(ft, lambda c: c[0], lambda c: c[1]), fm)
    cm, ct = mats["ceiling"]
    _quad(ctx, "ceiling", [(-hw, -a, h), (-hw, d, h), (hw, d, h), (hw, -a, h)], uv(ct, lambda c: c[0], lambda c: c[1]), cm)
    wm, wt = mats["walls"]
    _quad(ctx, "wall-back", [(-hw, d, 0), (hw, d, 0), (hw, d, h), (-hw, d, h)], uv(wt, lambda c: c[0], lambda c: c[2]), wm)
    _quad(ctx, "wall-left", [(-hw, -al, 0), (-hw, d, 0), (-hw, d, h), (-hw, -al, h)], uv(wt, lambda c: c[1], lambda c: c[2]), wm)
    _quad(ctx, "wall-right", [(hw, d, 0), (hw, -ar, 0), (hw, -ar, h), (hw, d, h)], uv(wt, lambda c: -c[1], lambda c: c[2]), wm)
    for m, t in mats.values():
        if t is not None:
            _set_mapping_scale(m, 1.0)
    # baseboards along the three walls (the apron side walls too)
    base = M.plain(f"{ctx.room_id}-baseboard", PALETTES[ctx.kit]["baseboard"], 0.55)
    bh, bt = 0.08, 0.012
    box(ctx, "baseboard-back", (0, d - bt / 2, bh / 2), (w, bt, bh), base)
    box(ctx, "baseboard-left", (-hw + bt / 2, (d - al) / 2, bh / 2), (bt, d + al, bh), base)
    box(ctx, "baseboard-right", (hw - bt / 2, (d - ar) / 2, bh / 2), (bt, d + ar, bh), base)
    return {s: (m.name, t) for s, (m, t) in mats.items()}


def _set_mapping_scale(mat, scale: float) -> None:
    """Poly Haven materials scale their UVs with a Mapping node; the shell's UVs are already in
    tiles of the catalog's `tile` metres, so the mapping stays at 1 (a different authored value
    would silently change the texture's real-world size)."""
    for n in mat.node_tree.nodes:
        if n.bl_idname == "ShaderNodeMapping":
            n.inputs["Scale"].default_value = (scale, scale, scale)


# ---------------------------------------------------------------- signs of use


def _wall_point(ctx: Room, wall: str, u: float, y: float, out: float):
    """Blender point on a wall: `u` along it (document x on the back wall, document z on the
    side walls), `y` height, `out` metres off the wall into the room."""
    w, d, h = ctx.size
    if wall == "back":
        return plan.to_blender((u, y, -d + out))
    if wall == "left":
        return plan.to_blender((-w / 2 + out, y, u))
    return plan.to_blender((w / 2 - out, y, u))


def _plate(ctx: Room, name: str, wall: str, u: float, y: float, size, material):
    c = _wall_point(ctx, wall, u, y, 0.004)
    dims = (size[0], 0.008, size[1]) if wall == "back" else (0.008, size[0], size[1])
    return box(ctx, name, c, dims, material, bevel=0.0015)


def use_details(ctx: Room) -> dict:
    w, d, h = ctx.size
    lay = plan.wear_layout(ctx.kit, ctx.size, ctx.footprints, ctx.seed, ctx.room_id, ctx.shelves)
    plastic = M.plain(f"{ctx.room_id}-plastic", (0.82, 0.81, 0.77), 0.45)
    dark = M.plain(f"{ctx.room_id}-dark", (0.03, 0.03, 0.03), 0.6)
    for i, (wall, u, y) in enumerate(lay["outlets"]):
        _plate(ctx, f"outlet-{i}", wall, u, y, (0.085, 0.085), plastic)
        for k, du in enumerate((-0.017, 0.017)):
            _plate(ctx, f"outlet-{i}-hole-{k}", wall, u + du, y, (0.012, 0.012), dark).location += _out_vec(wall, 0.0045)
    card = M.cardboard(f"{ctx.room_id}-cardboard", ctx.seed)
    tape = M.plain(f"{ctx.room_id}-packing-tape", (0.6, 0.47, 0.3), 0.3)
    for i, (x, z, bw, bd, bh, rot, y) in enumerate(lay["boxes"]):
        c = plan.to_blender((x, y + bh / 2, z))
        box(ctx, f"box-{i}", c, (bw, bd, bh), card, rot, bevel=0.006)
        box(ctx, f"box-{i}-tape", (c[0], c[1], y + bh + 0.0006), (bw * 0.995, 0.05, 0.0012), tape, rot)
    binders = [M.plain(f"{ctx.room_id}-binder-{k}", col, 0.5) for k, col in
               enumerate(((0.04, 0.07, 0.16), (0.03, 0.03, 0.03), (0.25, 0.26, 0.27), (0.22, 0.05, 0.04)))]
    for i, (x, y, z, bw, bd, bh, rot) in enumerate(lay["shelf_items"]):
        rng = plan.seeded("shelf-item", ctx.seed, ctx.room_id, i)
        if rng.random() < 0.3:
            # a row of upright binders instead of a box; the last one leans
            n = max(2, int(bw / 0.06))
            for k in range(n):
                dx = -bw / 2 + (k + 0.5) * bw / n
                hb = rng.uniform(0.28, 0.32)
                cx, cz = x + dx * plan.math.cos(plan.math.radians(rot)), z - dx * plan.math.sin(plan.math.radians(rot))
                b = box(ctx, f"shelf-binder-{i}-{k}", plan.to_blender((cx, y + hb / 2, cz)),
                        (bw / n * 0.92, min(bd, 0.26), hb), binders[rng.randrange(len(binders))], rot, bevel=0.003)
                if k == n - 1:
                    b.rotation_euler[1] = plan.math.radians(rng.uniform(6, 12))
        else:
            box(ctx, f"shelf-box-{i}", plan.to_blender((x, y + bh / 2, z)), (bw, bd, bh), card, rot, bevel=0.005)
    colors = [(0.02, 0.05, 0.2), (0.15, 0.15, 0.16), (0.55, 0.5, 0.08), (0.02, 0.02, 0.02)]
    for i, pts in enumerate(lay["cables"]):
        mat = M.plain(f"{ctx.room_id}-cable-{i}", colors[i % len(colors)], 0.45)
        cable(ctx, f"cable-{i}", [plan.to_blender((x, 0.0045, z)) for x, z in pts], 0.0045, mat)
    if "tray" in lay:
        _tray(ctx, lay["tray"])
    if "conduit" in lay:
        _conduit(ctx, lay["conduit"])
    if "tape" in lay:
        t = lay["tape"]
        stripes = M.stripes(f"{ctx.room_id}-floor-tape", (0.75, 0.6, 0.02), (0.02, 0.02, 0.02), 0.1, ctx.seed)
        x0, x1 = t["x0"], t["x1"]
        box(ctx, "floor-tape", plan.to_blender(((x0 + x1) / 2, 0.0008, t["z"])), (x1 - x0, t["width"], 0.0016), stripes)
    if "ac" in lay:
        _air_conditioner(ctx, lay["ac"], plastic, dark)
    if "detector" in lay:
        q = lay["detector"]
        cylinder(ctx, "smoke-detector", plan.to_blender((q["x"], h - 0.018, q["z"])), 0.06, 0.035, plastic, segments=20)
    if "board" in lay:
        _board(ctx, lay["board"])
    if "bin" in lay:
        q = lay["bin"]
        binmat = M.plain(f"{ctx.room_id}-bin", (0.08, 0.09, 0.1), 0.55)
        cylinder(ctx, "bin", plan.to_blender((q["x"], 0.16, q["z"])), 0.14, 0.32, binmat, segments=20, cap=False)
        cylinder(ctx, "bin-bottom", plan.to_blender((q["x"], 0.003, q["z"])), 0.14, 0.006, binmat, segments=20)
    paper = M.plain(f"{ctx.room_id}-paper", (0.86, 0.85, 0.8), 0.7)
    if "paper" in lay:
        q = lay["paper"]
        box(ctx, "paper-floor", plan.to_blender((q["x"], 0.0006, q["z"])), (0.21, 0.297, 0.0008), paper, q["rotation"])
    if "switch" in lay:
        q = lay["switch"]
        _plate(ctx, "light-switch", q["wall"], q["z"], q["y"], (0.08, 0.12), plastic)
    return lay


def _out_vec(wall: str, amount: float):
    from mathutils import Vector
    return Vector({"back": (0, -amount, 0), "left": (amount, 0, 0), "right": (-amount, 0, 0)}[wall])


def _tray(ctx: Room, t: dict) -> None:
    """Ladder cable tray across the room under the ceiling, hung on threaded rods, with cables."""
    w, d, h = ctx.size
    steel = M.metal(f"{ctx.room_id}-tray", (0.6, 0.61, 0.6), 0.38, ctx.seed)
    _, yb, _ = plan.to_blender((0, 0, t["z"]))
    z, half = t["y"], t["width"] / 2
    box(ctx, "tray-rail-a", (0, yb - half, z + 0.03), (w, 0.004, 0.06), steel)
    box(ctx, "tray-rail-b", (0, yb + half, z + 0.03), (w, 0.004, 0.06), steel)
    n = int(w / 0.3)
    for i in range(n + 1):
        x = -w / 2 + 0.05 + i * (w - 0.1) / max(1, n)
        box(ctx, f"tray-rung-{i}", (x, yb, z + 0.004), (0.025, t["width"], 0.008), steel)
    for i, x in enumerate((-w / 2 + 0.6, 0.0, w / 2 - 0.6)):
        if abs(x) < w / 2:
            cylinder(ctx, f"tray-rod-{i}-a", (x, yb - half - 0.01, (z + h) / 2), 0.004, h - z, steel, segments=6)
            cylinder(ctx, f"tray-rod-{i}-b", (x, yb + half + 0.01, (z + h) / 2), 0.004, h - z, steel, segments=6)
    colors = [(0.02, 0.08, 0.3), (0.3, 0.3, 0.31), (0.03, 0.03, 0.03), (0.02, 0.08, 0.3), (0.6, 0.55, 0.1)]
    rng = plan.seeded("tray-cables", ctx.seed, ctx.room_id)
    for i, col in enumerate(colors):
        mat = M.plain(f"{ctx.room_id}-tray-cable-{i}", col, 0.45)
        y0 = yb - half + 0.03 + i * (t["width"] - 0.06) / (len(colors) - 1)
        pts = [(-w / 2, y0 + rng.uniform(-0.01, 0.01), z + 0.016),
               (-w / 6, y0 + rng.uniform(-0.02, 0.02), z + 0.016 + rng.uniform(0, 0.01)),
               (w / 6, y0 + rng.uniform(-0.02, 0.02), z + 0.016 + rng.uniform(0, 0.01)),
               (w / 2, y0 + rng.uniform(-0.01, 0.01), z + 0.016)]
        cable(ctx, f"tray-cable-{i}", pts, 0.006, mat)


def _conduit(ctx: Room, c: dict) -> None:
    w, d, h = ctx.size
    pipe = M.plain(f"{ctx.room_id}-conduit", (0.7, 0.7, 0.68), 0.5)
    x, yb, top = c["x"], d - 0.02, c["topY"]
    cylinder(ctx, "conduit-down", (x, yb, (c["boxY"] + top) / 2), 0.012, top - c["boxY"], pipe)
    cylinder(ctx, "conduit-run", (0, yb, top), 0.012, w, pipe, axis="X")
    box(ctx, "conduit-box", (x, d - 0.03, c["boxY"] - 0.06), (0.12, 0.06, 0.12), pipe, bevel=0.004)
    low = c["boxY"] - 0.12
    cylinder(ctx, "conduit-out", (x, yb, low / 2), 0.012, low, pipe)


def _air_conditioner(ctx: Room, a: dict, plastic, dark) -> None:
    """Wall split unit: body, a dark louver slot and a short condensate pipe."""
    w, d, h = ctx.size
    side = 1 if a["wall"] == "right" else -1
    x = side * (w / 2 - 0.11)
    _, yb, _ = plan.to_blender((0, 0, a["z"]))
    box(ctx, "ac-body", (x, yb, a["y"]), (0.22, 0.85, 0.29), plastic, bevel=0.02)
    box(ctx, "ac-louver", (x - side * 0.111, yb, a["y"] - 0.1), (0.004, 0.7, 0.035), dark)
    pipe = M.plain(f"{ctx.room_id}-ac-pipe", (0.85, 0.84, 0.8), 0.5)
    cylinder(ctx, "ac-pipe", (side * (w / 2 - 0.02), yb + 0.38, a["y"] - 0.75), 0.008, 1.2, pipe, segments=8)


def _board(ctx: Room, b: dict) -> None:
    w, d, h = ctx.size
    cork = M.speckled(f"{ctx.room_id}-cork", (0.5, 0.33, 0.18), ctx.seed, 0.9, 60.0, 0.2)
    frame = M.plain(f"{ctx.room_id}-board-frame", (0.55, 0.5, 0.42), 0.6)
    c = plan.to_blender((b["x"], b["y"], -d + 0.012))
    box(ctx, "board-frame", (c[0], c[1] - 0.001, c[2]), (0.92, 0.018, 0.62), frame)
    box(ctx, "board-cork", (c[0], c[1] - 0.004, c[2]), (0.88, 0.018, 0.58), cork)
    papers = [M.plain(f"{ctx.room_id}-sheet-{k}", col, 0.75) for k, col in
              enumerate(((0.86, 0.85, 0.8), (0.85, 0.8, 0.45), (0.8, 0.84, 0.86)))]
    for i, (dx, dz, rot, (pw, ph)) in enumerate(b["papers"]):
        sheet = box(ctx, f"board-paper-{i}", (c[0] + dx, c[1] - 0.0145, c[2] + dz), (pw, 0.0008, ph), papers[i % 3])
        sheet.rotation_euler = (0.0, math.radians(rot), 0.0)


def build(ctx: Room, surfaces: dict) -> dict:
    facts = {"surfaces": shell(ctx, surfaces)}
    facts["use"] = use_details(ctx)
    return facts


# registry.KITS -> builder (test_builder keeps the keys equal). Both kits share the shell and the
# layout code; what differs is the palette and the details plan.wear_layout picks per kit.
KITS = {"sala-servidor": build, "escritorio-pequeno": build}
SURFACES = ("floor", "walls", "ceiling")
