"""Procedural props inside Blender (bpy): equipment.Mesh -> one object per prop, its materials and
the LED bank of the room.

The geometry comes whole from builder/equipment.py (pure Python, counted by the tests); this module
adds nothing to it, so the triangles Blender measures are the ones the registry budget promised.
Every material is shader nodes (no image, no texture memory), except the catalog material of a
parametric prop's `surface`. The worn look of section 9 ("cara
de maquete") is in the shaders: dust settles on the upward faces of paint and plastic, a little
roughness noise breaks the flat CG sheen, and the floor dust of materials.add_wear stays the
kit's.

LEDs (equipment.led_levels): one material per (channel, targeted chain) whose Emission Strength the
render loop sets every frame, the same mechanism as Light.set_level for the fixtures' diffusers.
The colour of each LED is a face attribute ("led_color"), so a green and an amber LED of the same
channel share a material. An event on a procedural prop scales the LEDs of the prop and of the
units mounted in it: run.py puts a LedGroup in the light rig under the prop's id, so the events
reach it through plan.light_levels like any light.
"""
from __future__ import annotations

try:
    import bpy
except ImportError:          # imported by the pure-Python tests (implementation tables) only
    bpy = None

from . import equipment as E
from . import materials as M

# Emission of a lit LED (Principled "Emission Strength"). Small faces, so they read as bright dots
# without lighting the room; AgX keeps them coloured at this level.
LED_STRENGTH = 6.0
SCREEN_STRENGTH = 1.4
LCD_STRENGTH = 0.9


# ---------------------------------------------------------------- materials


def _dust(mat, seed: int, amount: float = 0.6) -> None:
    """Dust on the faces that look up (world normal z), patchy, lighter and rougher."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    base = M._base_color_source(nt, bsdf)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    up = M._map_range(nt, sep.outputs["Z"], 0.55, 0.95, 0.0, 1.0)
    cloud = M._map_range(nt, M._noise(nt, geo.outputs["Position"], 9.0, 6.0, seed * 0.43 + 51.0), 0.35, 0.7, 0.25, 1.0)
    mask = M._math(nt, "MULTIPLY", M._math(nt, "MULTIPLY", up, cloud), amount)
    col = M._mix(nt, "MIX", mask, base, (0.36, 0.34, 0.31))
    nt.links.new(col, bsdf.inputs["Base Color"])
    rough = bsdf.inputs["Roughness"]
    if not rough.links:
        nt.links.new(M._math(nt, "ADD", rough.default_value, M._math(nt, "MULTIPLY", mask, 0.35), clamp=True), rough)


def _rough_noise(mat, seed: int, base: float, spread: float = 0.12) -> None:
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    pos, *_ = M._position(nt)
    r = M._map_range(nt, M._noise(nt, pos, 14.0, 5.0, seed * 0.37 + 61.0), 0.3, 0.7, base - spread, base + spread)
    nt.links.new(r, bsdf.inputs["Roughness"])


def _holes(nt, density: float, radius: float, uv_scale=(1.0, 1.0)):
    """1 inside a round hole of a square grid in UV metres (perforated sheet), else 0."""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (density * uv_scale[0], density * uv_scale[1], 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    fr = nt.nodes.new("ShaderNodeVectorMath")
    fr.operation = "FRACTION"
    nt.links.new(mp.outputs["Vector"], fr.inputs[0])
    sub = nt.nodes.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    nt.links.new(fr.outputs["Vector"], sub.inputs[0])
    sub.inputs[1].default_value = (0.5, 0.5, 0.0)
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    nt.links.new(sub.outputs["Vector"], ln.inputs[0])
    return M._math(nt, "LESS_THAN", ln.outputs["Value"], radius)


def _perforated(name: str, color, seed: int):
    """Perforated door sheet: round holes you see through (Transparent BSDF), 7 mm pitch."""
    mat = M.plain(name, color, 0.5)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    out = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial")
    hole = _holes(nt, 140.0, 0.32)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(hole, mix.inputs[0])
    nt.links.new(bsdf.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    _dust(mat, seed, 0.4)
    return mat


def _pegboard(name: str, color, seed: int):
    """Perforated tool panel: 6 mm holes every 25 mm, dark (the wall behind is in shadow)."""
    mat = M.plain(name, color, 0.5)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    nt.links.new(M._mix(nt, "MIX", _holes(nt, 40.0, 0.13), tuple(color), (0.012, 0.012, 0.013)), bsdf.inputs["Base Color"])
    _rough_noise(mat, seed, 0.5, 0.08)
    return mat


def _lens(name: str, color, seed: int):
    """Clear lens: mostly see-through, with the reflections of polished glass. No refraction on purpose:
    N6 has to look like N7, and a transparent mix does so in both engines. EEVEE only approximates
    refraction from what is on screen (its ray tracing is on, engines.py), while Cycles traces it."""
    mat = M.plain(name, color, 0.04)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    out = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.2
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(bsdf.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


def _vent(name: str, color, seed: int):
    """Front grille of a unit: a field of dark round holes (not see-through: the unit is closed)."""
    mat = M.plain(name, color, 0.45)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    hole = _holes(nt, 260.0, 0.3)
    col = M._mix(nt, "MIX", hole, tuple(color), (0.0, 0.0, 0.0))
    nt.links.new(col, bsdf.inputs["Base Color"])
    return mat


def _rail(name: str, color, seed: int):
    """Front flange of a 19 in rail: square holes at the rack-unit pitch (UV v in metres)."""
    mat = M.metal(name, color, 0.35, seed)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    v = M._math(nt, "FRACT", M._math(nt, "DIVIDE", sep.outputs["Y"], E.U / 3))
    inside_v = M._math(nt, "LESS_THAN", M._math(nt, "ABSOLUTE", M._math(nt, "SUBTRACT", v, 0.5)), 0.32)
    inside_u = M._math(nt, "LESS_THAN", M._math(nt, "ABSOLUTE", M._math(nt, "SUBTRACT", sep.outputs["X"], 0.5)), 0.3)
    hole = M._math(nt, "MULTIPLY", inside_v, inside_u)
    nt.links.new(M._mix(nt, "MIX", hole, tuple(color), (0.005, 0.005, 0.005)), bsdf.inputs["Base Color"])
    nt.links.new(M._math(nt, "SUBTRACT", 1.0, hole), bsdf.inputs["Metallic"])
    return mat


def _screen(name: str, rows: int, cols: int, strength: float, color, accent):
    """Screen with fictitious text: rows of character-like dots of varying length, a header bar and
    one accent line (an alert). Made of noise and grids in the shader, so it never spells a word,
    a name or a brand (section 4); UV 0..1 over the screen."""
    mat, nt, bsdf = M._new(name)
    bsdf.inputs["Base Color"].default_value = (0.01, 0.012, 0.014, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.18
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    row = M._math(nt, "FLOOR", M._math(nt, "MULTIPLY", v, rows))
    in_row = M._math(nt, "FRACT", M._math(nt, "MULTIPLY", v, rows))
    band = M._math(nt, "MULTIPLY", M._math(nt, "GREATER_THAN", in_row, 0.25), M._math(nt, "LESS_THAN", in_row, 0.8))
    col_i = M._math(nt, "FLOOR", M._math(nt, "MULTIPLY", u, cols))
    in_col = M._math(nt, "FRACT", M._math(nt, "MULTIPLY", u, cols))
    cell = M._math(nt, "LESS_THAN", in_col, 0.72)

    def hash2(a, b, w):
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(a, comb.inputs[0])
        nt.links.new(b, comb.inputs[1])
        wn = nt.nodes.new("ShaderNodeTexWhiteNoise")
        wn.noise_dimensions = "4D"
        wn.inputs["W"].default_value = w
        nt.links.new(comb.outputs[0], wn.inputs["Vector"])
        return wn.outputs["Value"]

    line_len = M._map_range(nt, hash2(row, row, 3.0), 0.0, 1.0, 0.15, 0.95)
    in_line = M._math(nt, "LESS_THAN", u, line_len)
    glyph = M._math(nt, "GREATER_THAN", hash2(col_i, row, 7.0), 0.22)
    margin = M._math(nt, "GREATER_THAN", u, 0.04)
    text = M._math(nt, "MULTIPLY", M._math(nt, "MULTIPLY", band, cell), M._math(nt, "MULTIPLY", glyph, in_line))
    text = M._math(nt, "MULTIPLY", text, margin)
    header = M._math(nt, "GREATER_THAN", v, 1.0 - 1.0 / rows)
    accent_row = M._math(nt, "COMPARE", row, float(rows // 3))
    col = M._mix(nt, "MIX", text, (0.0, 0.0, 0.0), tuple(color))
    col = M._mix(nt, "MIX", M._math(nt, "MULTIPLY", accent_row, text), col, tuple(accent))
    col = M._mix(nt, "MIX", header, col, (0.25, 0.3, 0.38))
    nt.links.new(col, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def _laminate(name: str, color, seed: int, roughness: float):
    """Wood-pattern laminate: long grain along the UV u (metres), broken by a slower figure."""
    mat, nt, bsdf = M._new(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")

    def grain(su, sv, scale, detail, w):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (su, sv, 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        return M._noise(nt, mp.outputs["Vector"], scale, detail, w)
    fine = M._map_range(nt, grain(1.5, 60.0, 2.2, 6.0, seed * 0.29 + 71.0), 0.3, 0.7, 0.72, 1.18)
    figure = M._map_range(nt, grain(0.6, 7.0, 1.6, 4.0, seed * 0.29 + 83.0), 0.3, 0.7, 0.82, 1.12)
    shade = M._math(nt, "MULTIPLY", fine, figure)
    nt.links.new(M._mix(nt, "MULTIPLY", 1.0, tuple(color), M._vec_from_value(nt, shade)), bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    _dust(mat, seed, 0.12)
    return mat


SPECS = {
    # key: (builder, args) - colours linear RGB
    "rack-paint": ("painted", (0.016, 0.017, 0.019), 0.55),
    "rack-inner": ("plain", (0.008, 0.008, 0.009), 0.75),
    "bezel-dark": ("painted", (0.028, 0.03, 0.033), 0.42),
    "bezel-grey": ("painted", (0.16, 0.17, 0.18), 0.42),
    "body-grey": ("painted", (0.3, 0.31, 0.32), 0.4),
    "caddy": ("painted", (0.06, 0.062, 0.066), 0.45),
    "port": ("plain", (0.003, 0.003, 0.003), 0.8),
    "port-shield": ("metal", (0.62, 0.62, 0.6), 0.3),
    "print": ("plain", (0.7, 0.7, 0.68), 0.6),
    "label": ("paper", (0.8, 0.79, 0.74), 0.8),
    "tape": ("paper", (0.66, 0.58, 0.4), 0.7),
    "packing-tape": ("plain", (0.55, 0.42, 0.25), 0.25),
    "ink": ("plain", (0.015, 0.018, 0.045), 0.45),
    "ink-red": ("plain", (0.32, 0.015, 0.015), 0.45),
    "plastic-black": ("painted", (0.02, 0.02, 0.022), 0.45),
    "keys": ("painted", (0.045, 0.045, 0.05), 0.5),
    "rubber": ("plain", (0.015, 0.015, 0.015), 0.85),
    "plug-clear": ("plain", (0.55, 0.57, 0.6), 0.22),
    "chrome": ("metal", (0.75, 0.75, 0.74), 0.22),
    "cart-metal": ("painted", (0.22, 0.24, 0.23), 0.5),
    "caster": ("plain", (0.02, 0.02, 0.02), 0.6),
    "led-off": ("plain", (0.05, 0.06, 0.05), 0.3),
    "cardboard": ("cardboard",),
    # parametric furniture; the surface-* keys only without a `surface` in the document
    "surface-top": ("laminate", (0.3, 0.19, 0.105), 0.42),
    "surface-panel": ("laminate", (0.3, 0.19, 0.105), 0.48),
    "surface-block": ("painted", (0.5, 0.5, 0.48), 0.5),
    "counter-body": ("painted", (0.05, 0.05, 0.053), 0.55),
    "counter-kick": ("painted", (0.02, 0.02, 0.021), 0.5),
    "bench-steel": ("painted", (0.09, 0.1, 0.11), 0.42),
    "perforated": ("perforated", (0.018, 0.019, 0.021)),
    "vent": ("vent", (0.03, 0.032, 0.035)),
    "rail": ("metal", (0.55, 0.56, 0.56), 0.35),
    "rail-front": ("rail", (0.55, 0.56, 0.56)),
    "screen": ("screen", 26, 70, SCREEN_STRENGTH, (0.45, 0.75, 0.5), (0.9, 0.18, 0.12)),
    "lcd": ("screen", 3, 16, LCD_STRENGTH, (0.35, 0.6, 0.95), (0.35, 0.6, 0.95)),
    "cable-blue": ("cable", (0.02, 0.08, 0.38)),
    "cable-yellow": ("cable", (0.62, 0.45, 0.02)),
    "cable-grey": ("cable", (0.3, 0.31, 0.32)),
    "cable-red": ("cable", (0.4, 0.02, 0.02)),
    "cable-green": ("cable", (0.03, 0.26, 0.06)),
    "cable-white": ("cable", (0.72, 0.72, 0.7)),
    "cable-orange": ("cable", (0.62, 0.2, 0.02)),
    "cable-black": ("cable", (0.012, 0.012, 0.013)),
    # the technical bench (builder/bench_props.py)
    "pegboard": ("pegboard", (0.52, 0.53, 0.54)),
    "panel-edge": ("painted", (0.42, 0.43, 0.44), 0.42),
    "tool-red": ("plain", (0.42, 0.012, 0.012), 0.35),
    "tool-dark": ("plain", (0.022, 0.022, 0.024), 0.42),
    "bin-grey": ("plain", (0.4, 0.41, 0.42), 0.45),
    "steel": ("metal", (0.66, 0.66, 0.65), 0.28),
    "steel-dark": ("metal", (0.24, 0.24, 0.24), 0.45),
    "bristle": ("plain", (0.03, 0.03, 0.03), 0.9),
    "fan-frame": ("plain", (0.02, 0.02, 0.022), 0.45),
    "fan-blade": ("plain", (0.1, 0.102, 0.107), 0.35),
    "lamp-white": ("painted", (0.76, 0.76, 0.74), 0.38),
    "lens": ("lens", (0.75, 0.8, 0.82)),
    "case-paint": ("painted", (0.028, 0.029, 0.031), 0.42),
    "case-inner": ("painted", (0.44, 0.45, 0.46), 0.4),
    "pcb": ("plain", (0.014, 0.017, 0.02), 0.38),
    "pcb-green": ("plain", (0.012, 0.085, 0.035), 0.38),
    "heatsink": ("metal", (0.72, 0.73, 0.74), 0.34),
    "copper": ("metal", (0.8, 0.36, 0.2), 0.3),
    "gold": ("metal", (0.86, 0.6, 0.22), 0.3),
    "psu": ("painted", (0.17, 0.175, 0.18), 0.42),
    "drive": ("metal", (0.55, 0.56, 0.57), 0.4),
    "mat": ("plain", (0.012, 0.012, 0.0125), 0.82),
    "mat-line": ("plain", (0.36, 0.36, 0.36), 0.7),
    "meter-lcd": ("plain", (0.3, 0.35, 0.27), 0.2),
}


class Materials:
    """The room's procedural materials, created on first use and shared by every prop."""

    def __init__(self, room_id: str, seed: int):
        self.room_id = room_id
        self.seed = seed
        self.cache: dict = {}

    def get(self, key: str):
        if key not in self.cache:
            self.cache[key] = self._make(key)
        return self.cache[key]

    def _make(self, key: str):
        spec = SPECS[key]
        name = f"{self.room_id}-eq-{key}"
        kind = spec[0]
        if kind == "painted":
            mat = M.plain(name, spec[1], spec[2])
            _rough_noise(mat, self.seed, spec[2])
            _dust(mat, self.seed)
        elif kind == "plain":
            mat = M.plain(name, spec[1], spec[2])
        elif kind == "paper":
            mat = M.speckled(name, spec[1], self.seed, spec[2], 120.0, 0.06)
        elif kind == "laminate":
            mat = _laminate(name, spec[1], self.seed, spec[2])
        elif kind == "metal":
            mat = M.metal(name, spec[1], spec[2], self.seed)
        elif kind == "cable":
            mat = M.plain(name, spec[1], 0.4)
            _rough_noise(mat, self.seed, 0.4, 0.1)
        elif kind == "cardboard":
            mat = M.cardboard(name, self.seed)
            _dust(mat, self.seed, 0.5)
        elif kind == "perforated":
            mat = _perforated(name, spec[1], self.seed)
        elif kind == "pegboard":
            mat = _pegboard(name, spec[1], self.seed)
        elif kind == "lens":
            mat = _lens(name, spec[1], self.seed)
        elif kind == "vent":
            mat = _vent(name, spec[1], self.seed)
        elif kind == "rail":
            mat = _rail(name, spec[1], self.seed)
        elif kind == "screen":
            mat = _screen(name, *spec[1:])
        else:
            raise ValueError(f"material de equipamento desconhecido {key!r}")
        return mat


def _led_material(name: str):
    """LED lens: its colour from the face attribute, a dim coloured lens when off, emission set by
    the render loop (LedBank)."""
    mat, nt, bsdf = M._new(name)
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_type = "GEOMETRY"
    attr.attribute_name = "led_color"
    dim = M._mix(nt, "MULTIPLY", 1.0, attr.outputs["Color"], (0.12, 0.12, 0.12))
    nt.links.new(dim, bsdf.inputs["Base Color"])
    nt.links.new(attr.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Roughness"].default_value = 0.25
    bsdf.inputs["Emission Strength"].default_value = LED_STRENGTH
    return mat, bsdf.inputs["Emission Strength"]


class LedBank:
    """Every LED material of a room and the per-frame levels that drive them."""

    def __init__(self, room_id: str, frames: int, seed: int, black=()):
        self.room_id = room_id
        self.rows = {ch: E.led_levels(ch, frames, seed, room_id, black) for ch in E.LED_CHANNELS}
        self.sockets: dict = {}           # (channel, chain) -> Emission Strength socket
        self.group_level: dict = {}       # targeted prop id -> event level
        self.k = 0

    def material(self, channel: str, chain: tuple):
        key = (channel, chain)
        if key not in self.sockets:
            mat, sock = _led_material(f"{self.room_id}-led-{channel}-{'-'.join(chain) or 'sala'}")
            self.sockets[key] = (mat, sock)
            for g in chain:
                self.group_level.setdefault(g, 1.0)
        return self.sockets[key][0]

    def set_frame(self, k: int) -> None:
        self.k = k
        self.apply()

    def apply(self) -> None:
        for (channel, chain), (_, sock) in self.sockets.items():
            level = self.rows[channel][self.k] if self.k < len(self.rows[channel]) else 1.0
            for g in chain:
                level *= self.group_level[g]
            sock.default_value = LED_STRENGTH * level


class LedGroup:
    """Rig entry of a procedural prop an event targets: Light's set_level() interface, so the render
    loop and plan.light_levels treat it like a light (it casts no light)."""

    def __init__(self, bank: LedBank, prop_id: str):
        self.bank = bank
        self.id = prop_id
        bank.group_level.setdefault(prop_id, 1.0)

    def set_level(self, level: float) -> None:
        self.bank.group_level[self.id] = level
        self.bank.apply()


def surface_material(name: str, catalog_mat, seed: int):
    """A parametric prop's copy of a catalog material: the UVs already come in repeats of the texture
    (build()), so the material's own mapping stays at 1, and dust settles on the top."""
    from .kits import _set_mapping_scale
    mat = catalog_mat.copy()
    mat.name = name
    _set_mapping_scale(mat, 1.0)
    _dust(mat, seed, 0.15)
    return mat


def build(ctx, name: str, mesh: "E.Mesh", mats: Materials, bank: LedBank, chain: tuple, own: dict | None = None):
    """A Blender object with `mesh` (equipment local axes), its materials and LED attribute. `own`
    ({key: (material, tile or None)}) takes the place of the shared material of that key on this prop
    only: the video of a live screen (builder/screen.py) and the catalog material of `surface`, whose
    `tile` (metres per repeat) turns the UVs, in metres, into repeats of the texture."""
    own = own or {}
    me = bpy.data.meshes.new(name)
    me.from_pydata(mesh.verts, [], mesh.faces)
    keys = list(dict.fromkeys(mesh.mats))
    for k in keys:
        if k.startswith("led:"):
            me.materials.append(bank.material(k[4:], chain))
        else:
            me.materials.append(own[k][0] if k in own else mats.get(k))
    index = {k: i for i, k in enumerate(keys)}
    me.polygons.foreach_set("material_index", [index[k] for k in mesh.mats])
    me.polygons.foreach_set("use_smooth", mesh.smooth)
    uv = me.uv_layers.new(name="UVMap")
    tiles = {k: tile for k, (_, tile) in own.items() if tile}
    flat = [c / tiles.get(mat, 1.0) for face_uv, mat in zip(mesh.uvs, mesh.mats) for p in face_uv for c in p]
    uv.data.foreach_set("uv", flat)
    if mesh.led_colors:
        attr = me.color_attributes.new("led_color", "FLOAT_COLOR", "FACE")
        cols = []
        for i in range(len(mesh.faces)):
            c = mesh.led_colors.get(i, (0.0, 0.0, 0.0))
            cols.extend((c[0], c[1], c[2], 1.0))
        attr.data.foreach_set("color", cols)
    me.validate(clean_customdata=False)
    me.update()
    obj = bpy.data.objects.new(name, me)
    ctx.collection.objects.link(obj)
    return obj
