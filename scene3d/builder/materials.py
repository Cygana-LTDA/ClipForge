"""Procedural materials of the kits and the wear layer added to every room surface (bpy).

No image is generated or downloaded here: the kits' own materials are shader nodes, so they cost
no texture memory (registry.ROOM_BUDGET counts only catalog images). Procedural patterns read the
world position (Geometry > Position, Blender metres): the shell meshes are built in world
coordinates, so one material shared by three walls still knows the height of every point.

Wear (section 9 of docs/modulo-cenario-3d.md, "cara de maquete"): add_wear() multiplies the base
colour of a surface by a mask of grime near the floor and scuffs at chair height on walls, and
mixes dust into the floor along the walls, on top of the catalog material or the kit's own one.
Every noise takes a `W` offset from the scene seed, so the dirt is the same on every render of
the same input and moves when the seed changes.
"""
from __future__ import annotations

try:
    import bpy
except ImportError:          # imported by the pure-Python tests (implementation tables) only
    bpy = None


def _new(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    return mat, nt, bsdf


def _link(nt, a, b):
    nt.links.new(a, b)


def _node(nt, kind: str, **inputs):
    n = nt.nodes.new(kind)
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def _math(nt, op: str, a, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _map_range(nt, value, a, b, c=0.0, d=1.0):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.clamp = True
    nt.links.new(value, n.inputs["Value"])
    n.inputs["From Min"].default_value = a
    n.inputs["From Max"].default_value = b
    n.inputs["To Min"].default_value = c
    n.inputs["To Max"].default_value = d
    return n.outputs["Result"]


def _position(nt):
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
    return geo.outputs["Position"], sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"]


def _noise(nt, vector, scale: float, detail: float, w: float, stretch=None, roughness: float = 0.55):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.noise_dimensions = "4D"
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["W"].default_value = w
    if stretch is not None:
        m = nt.nodes.new("ShaderNodeMapping")
        m.inputs["Scale"].default_value = stretch
        nt.links.new(vector, m.inputs["Vector"])
        vector = m.outputs["Vector"]
    nt.links.new(vector, n.inputs["Vector"])
    return n.outputs["Fac"]


def _mix(nt, blend: str, factor, a, b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.blend_type = blend
    n.clamp_result = True
    if isinstance(factor, (int, float)):
        n.inputs[0].default_value = factor
    else:
        nt.links.new(factor, n.inputs[0])
    for sock, v in ((n.inputs[6], a), (n.inputs[7], b)):     # A, B of the RGBA mix
        if isinstance(v, tuple):
            sock.default_value = (*v, 1.0) if len(v) == 3 else v
        else:
            nt.links.new(v, sock)
    return n.outputs[2]                                          # Result (RGBA)


def _base_color_source(nt, bsdf):
    sock = bsdf.inputs["Base Color"]
    if sock.links:
        return sock.links[0].from_socket
    rgb = nt.nodes.new("ShaderNodeRGB")
    rgb.outputs[0].default_value = tuple(sock.default_value)
    return rgb.outputs[0]


def _bump(nt, bsdf, height, strength: float, distance: float = 0.01):
    """Bump from `height` chained before whatever normal the material already has."""
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    nt.links.new(height, b.inputs["Height"])
    normal = bsdf.inputs["Normal"]
    if normal.links:
        nt.links.new(normal.links[0].from_socket, b.inputs["Normal"])
    nt.links.new(b.outputs["Normal"], normal)


# ---------------------------------------------------------------- kit materials


def paint(name: str, color, seed: int, roughness: float = 0.78):
    """Matte wall paint: low-frequency patchiness of the roller, fine orange peel as bump."""
    mat, nt, bsdf = _new(name)
    pos, *_ = _position(nt)
    patch = _noise(nt, pos, 0.9, 4.0, seed * 0.37 + 1.0)
    shade = _map_range(nt, patch, 0.3, 0.7, 0.93, 1.04)
    col = _mix(nt, "MULTIPLY", 1.0, tuple(color), _vec_from_value(nt, shade))
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    fine = _noise(nt, pos, 180.0, 2.0, seed * 0.11 + 3.0)
    _bump(nt, bsdf, fine, 0.06, 0.002)
    return mat


def _vec_from_value(nt, value):
    c = nt.nodes.new("ShaderNodeCombineColor")
    for i in range(3):
        nt.links.new(value, c.inputs[i])
    return c.outputs[0]


def tiles(name: str, colors, mortar, size: float, seed: int, roughness: float = 0.55, mortar_size: float = 0.004):
    """Square tiles of `size` metres in world X/Y (raised-floor panels, ceiling tiles), each tile a
    slightly different tone, with a dark joint and a little bump on the joint."""
    mat, nt, bsdf = _new(name)
    pos, *_ = _position(nt)
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.squash = 1.0
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Brick Width"].default_value = size
    brick.inputs["Row Height"].default_value = size
    brick.inputs["Mortar Size"].default_value = mortar_size
    brick.inputs["Mortar Smooth"].default_value = 0.2
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Color1"].default_value = (*colors[0], 1.0)
    brick.inputs["Color2"].default_value = (*colors[1], 1.0)
    brick.inputs["Mortar"].default_value = (*mortar, 1.0)
    nt.links.new(pos, brick.inputs["Vector"])
    speck = _noise(nt, pos, 40.0, 6.0, seed * 0.23 + 5.0)
    shade = _map_range(nt, speck, 0.35, 0.65, 0.95, 1.05)
    nt.links.new(_mix(nt, "MULTIPLY", 1.0, brick.outputs["Color"], _vec_from_value(nt, shade)), bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    _bump(nt, bsdf, brick.outputs["Fac"], 0.25, 0.003)
    return mat


def speckled(name: str, color, seed: int, roughness: float = 0.6, scale: float = 25.0, amount: float = 0.08):
    """Vinyl floor, plastic or rubber: one colour with fine speckle."""
    mat, nt, bsdf = _new(name)
    pos, *_ = _position(nt)
    n = _noise(nt, pos, scale, 8.0, seed * 0.19 + 2.0)
    shade = _map_range(nt, n, 0.3, 0.7, 1.0 - amount, 1.0 + amount)
    nt.links.new(_mix(nt, "MULTIPLY", 1.0, tuple(color), _vec_from_value(nt, shade)), bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def metal(name: str, color=(0.55, 0.56, 0.57), roughness: float = 0.42, seed: int = 0):
    mat, nt, bsdf = _new(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    pos, *_ = _position(nt)
    r = _map_range(nt, _noise(nt, pos, 6.0, 6.0, seed * 0.29 + 7.0), 0.3, 0.7, roughness - 0.12, roughness + 0.15)
    nt.links.new(r, bsdf.inputs["Roughness"])
    return mat


def cardboard(name: str, seed: int):
    """Corrugated cardboard: brown with stains, rougher at the creases (bump of fine flutes)."""
    mat, nt, bsdf = _new(name)
    pos, *_ = _position(nt)
    stain = _noise(nt, pos, 4.0, 6.0, seed * 0.31 + 11.0)
    shade = _map_range(nt, stain, 0.35, 0.75, 1.06, 0.82)
    nt.links.new(_mix(nt, "MULTIPLY", 1.0, (0.42, 0.29, 0.17), _vec_from_value(nt, shade)), bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88
    return mat


def stripes(name: str, color_a, color_b, period: float, seed: int, wear: float = 0.5):
    """Warning tape: diagonal stripes of a and b along world X, worn by foot traffic (grey where
    the noise is high)."""
    mat, nt, bsdf = _new(name)
    pos, x, y, z = _position(nt)
    diag = _math(nt, "ADD", x, y)
    saw = _math(nt, "FRACT", _math(nt, "DIVIDE", diag, period))
    band = _math(nt, "GREATER_THAN", saw, 0.5)
    col = _mix(nt, "MIX", band, tuple(color_a), tuple(color_b))
    worn = _map_range(nt, _noise(nt, pos, 9.0, 8.0, seed * 0.41 + 13.0), 0.48, 0.62, 0.0, wear)
    col = _mix(nt, "MIX", worn, col, (0.33, 0.33, 0.32))
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.5
    return mat


def emissive(name: str, color, strength: float, base=(0.86, 0.86, 0.84)):
    """Diffuser of a light fixture: white plastic that also emits. lights.py keeps the returned
    Emission Strength socket and scales it with the light's level every frame, so a tube that is
    off (an `off` event, a flicker drop) reads as unlit plastic, not as a black hole."""
    mat, nt, bsdf = _new(name)
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.45
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat, bsdf.inputs["Emission Strength"]


def plain(name: str, color, roughness: float = 0.5, metallic: float = 0.0):
    mat, nt, bsdf = _new(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


# ---------------------------------------------------------------- wear on any surface


def add_wear(mat, surface: str, room_w: float, room_d: float, seed: int, amount: float = 1.0) -> None:
    """Grime and dust on a room surface material (module docstring). `surface` is walls, floor or
    ceiling; room_w and room_d are the room's width and depth (Blender X and Y, back wall at
    Y = room_d). Works on a catalog material too: it wraps whatever feeds the Base Color."""
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if bsdf is None:
        raise RuntimeError(f"material {mat.name!r} sem Principled BSDF: o desgaste não sabe onde entrar")
    base = _base_color_source(nt, bsdf)
    pos, x, y, z = _position(nt)
    if surface == "walls":
        # grime rising from the floor, uneven along the wall
        low = _map_range(nt, z, 0.0, 0.6, 1.0, 0.0)
        cloud = _map_range(nt, _noise(nt, pos, 2.2, 6.0, seed * 0.13 + 17.0), 0.35, 0.7, 0.25, 1.0)
        grime = _math(nt, "MULTIPLY", low, cloud)
        # scuffs at chair and trolley height: thin horizontal streaks
        band = _math(nt, "MULTIPLY", _map_range(nt, z, 0.5, 0.62, 0.0, 1.0), _map_range(nt, z, 0.85, 1.0, 1.0, 0.0))
        streak = _map_range(nt, _noise(nt, pos, 3.0, 4.0, seed * 0.07 + 19.0, stretch=(3.0, 3.0, 28.0)), 0.6, 0.7, 0.0, 1.0)
        scuff = _math(nt, "MULTIPLY", band, streak)
        # faint vertical run marks from the ceiling (condensation, old leaks), patchy along the wall
        runs = _map_range(nt, _noise(nt, pos, 2.5, 5.0, seed * 0.09 + 37.0, stretch=(6.0, 6.0, 0.35)), 0.58, 0.75, 0.0, 1.0)
        runs = _math(nt, "MULTIPLY", runs, _map_range(nt, _noise(nt, pos, 0.6, 2.0, seed * 0.21 + 41.0), 0.45, 0.6, 0.0, 1.0))
        mask = _math(nt, "ADD", _math(nt, "MULTIPLY", grime, 0.6 * amount), _math(nt, "MULTIPLY", scuff, 0.4 * amount), clamp=True)
        mask = _math(nt, "ADD", mask, _math(nt, "MULTIPLY", runs, 0.18 * amount), clamp=True)
        col = _mix(nt, "MULTIPLY", mask, base, (0.42, 0.38, 0.33))
    elif surface == "floor":
        # dust gathers along the walls, foot traffic darkens the middle
        hw = room_w / 2
        dist_side = _math(nt, "SUBTRACT", hw, _math(nt, "ABSOLUTE", x))
        dist_back = _math(nt, "SUBTRACT", room_d, y)
        edge = _map_range(nt, _math(nt, "MINIMUM", dist_side, dist_back), 0.0, 0.35, 1.0, 0.0)
        cloud = _map_range(nt, _noise(nt, pos, 3.0, 8.0, seed * 0.17 + 23.0), 0.35, 0.7, 0.2, 1.0)
        dust = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", edge, cloud), 0.55 * amount)
        traffic = _map_range(nt, _noise(nt, pos, 0.7, 3.0, seed * 0.05 + 29.0), 0.4, 0.65, 0.0, 0.22 * amount)
        col = _mix(nt, "MULTIPLY", traffic, base, (0.55, 0.52, 0.48))
        col = _mix(nt, "MIX", dust, col, (0.46, 0.44, 0.41))
        rough = bsdf.inputs["Roughness"]
        if not rough.links:
            r = _math(nt, "ADD", rough.default_value, _math(nt, "MULTIPLY", dust, 0.4), clamp=True)
            nt.links.new(r, rough)
    else:
        # ceilings yellow a little and collect a faint cloud
        cloud = _map_range(nt, _noise(nt, pos, 1.2, 4.0, seed * 0.03 + 31.0), 0.35, 0.7, 0.0, 0.18 * amount)
        col = _mix(nt, "MULTIPLY", cloud, base, (0.8, 0.74, 0.62))
    nt.links.new(col, bsdf.inputs["Base Color"])
