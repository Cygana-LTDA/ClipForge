"""Light presets of registry.LIGHT_PRESETS (bpy): the light, its visible fixture and its level.

Each preset is a real light plus, for the ceiling ones, the fixture a viewer expects to see (a
surface-mounted tube housing, a pendant bulb with its cord). The fixture's emissive part is driven
with the light: Light.set_level() scales both, so a flicker event dims the tube the camera sees
together with the light it casts. The power numbers are F0's (two 220 W area lights for the test
room's tubes, benchmarks.md "Sala de teste"); colours come from plan.kelvin_rgb, never from
Blender's light temperature, so EEVEE and Cycles get identical colours.

`at` is where the document puts the light (document axes); without it each preset has a default
spot in the room. Orientation follows the preset: ceiling lights point down, the screen light
faces the camera (+z), and the window light faces away from the wall nearest to it.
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


class Light:
    def __init__(self, light_id: str, objects: list, energy: list, emitters: list):
        self.id = light_id
        self.objects = objects          # light objects
        self.energy = energy            # base energy of each light object
        self.emitters = emitters        # [(Emission Strength socket, base strength)]

    def scale(self, factor: float) -> None:
        """The look's power multiplier (looks.power), applied once before any event level."""
        self.energy = [e * factor for e in self.energy]
        self.emitters = [(n, s * factor) for n, s in self.emitters]
        self.set_level(1.0)

    def set_level(self, level: float) -> None:
        for obj, e in zip(self.objects, self.energy):
            obj.data.energy = e * level
        for socket, s in self.emitters:
            socket.default_value = s * level


def _light(collection, name: str, kind: str, energy: float, color, location_doc, rotation=(0.0, 0.0, 0.0)):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = color
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = plan.to_blender(location_doc)
    obj.rotation_euler = rotation
    return obj


def _box(collection, name: str, center_bl, size_bl, material):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size_bl[0]
        v.co.y *= size_bl[1]
        v.co.z *= size_bl[2]
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = center_bl
    return obj


def _cylinder(collection, name: str, center_bl, radius: float, depth: float, material, segments: int = 12):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius, radius2=radius, depth=depth)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = center_bl
    return obj


def _no_shadow(obj) -> None:
    # The fixture must not block its own light (the light sits just under the diffuser).
    obj.visible_shadow = False


def ceiling_tube(ctx, light_id: str, at, kelvin: float):
    """Surface-mounted fluorescent fitting: 1.22 x 0.16 m housing on the ceiling (with rods when
    `at` hangs lower), an emissive diffuser under it, and a 220 W rectangular area light."""
    w, d, h = ctx.size
    at = at or (0.0, h - 0.06, -d * 0.5)
    color = plan.kelvin_rgb(kelvin)
    col = ctx.collection
    housing = M.plain(f"{light_id}-housing", (0.82, 0.82, 0.8), 0.45)
    diffuser, em = M.emissive(f"{light_id}-diffuser", color, 9.0)
    x, y, z = plan.to_blender(at)
    _box(col, f"{light_id}-housing", (x, y, z + 0.035), (1.22, 0.16, 0.05), housing)
    dif = _box(col, f"{light_id}-diffuser", (x, y, z + 0.004), (1.18, 0.12, 0.012), diffuser)
    _no_shadow(dif)
    drop = h - (at[1] + 0.06)
    if drop > 0.02:
        rod = M.metal(f"{light_id}-rod", roughness=0.35)
        for dx in (-0.45, 0.45):
            _cylinder(col, f"{light_id}-rod", (x + dx, y, at[1] + 0.06 + drop / 2), 0.004, drop, rod, 6)
    watts = plan.PRESET_WATTS["teto-fluorescente"]
    obj = _light(col, light_id, "AREA", watts, color, (at[0], at[1] - 0.012, at[2]))
    obj.data.shape = "RECTANGLE"
    obj.data.size, obj.data.size_y = 1.16, 0.12
    return Light(light_id, [obj], [watts], [(em, 9.0)])


def pendant_bulb(ctx, light_id: str, at, kelvin: float):
    """Practical pendant: cord from the ceiling, a metal shade and a bare warm bulb (80 W point)."""
    w, d, h = ctx.size
    at = at or (0.0, h - 0.65, -d * 0.5)
    color = plan.kelvin_rgb(kelvin)
    col = ctx.collection
    x, y, z = plan.to_blender(at)
    cord = M.plain(f"{light_id}-cord", (0.02, 0.02, 0.02), 0.6)
    drop = max(0.05, h - at[1] - 0.12)
    _cylinder(col, f"{light_id}-cord", (x, y, h - drop / 2), 0.003, drop, cord, 6)
    shade_mat = M.metal(f"{light_id}-shade", (0.08, 0.09, 0.08), 0.5)
    mesh = bpy.data.meshes.new(f"{light_id}-shade")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=0.17, radius2=0.05, depth=0.14)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(shade_mat)
    shade = bpy.data.objects.new(f"{light_id}-shade", mesh)
    col.objects.link(shade)
    shade.location = (x, y, z + 0.05)
    bulb_mat, em = M.emissive(f"{light_id}-bulb", color, 25.0)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.035)
    mesh = bpy.data.meshes.new(f"{light_id}-bulb")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(bulb_mat)
    bulb = bpy.data.objects.new(f"{light_id}-bulb", mesh)
    col.objects.link(bulb)
    bulb.location = (x, y, z - 0.03)
    _no_shadow(bulb)
    watts = plan.PRESET_WATTS["luz-pratica-teto"]
    obj = _light(col, light_id, "POINT", watts, color, (at[0], at[1] - 0.03, at[2]))
    obj.data.shadow_soft_size = 0.035
    return Light(light_id, [obj], [watts], [(em, 25.0)])


def screen_glow(ctx, light_id: str, at, kelvin: float):
    """The light a monitor throws on whoever faces it: a small cool area light facing +z."""
    w, d, h = ctx.size
    at = at or (0.0, 1.1, -d * 0.6)
    color = plan.kelvin_rgb(kelvin)
    # Blender area lights shine along their local -Z; -90 deg about X turns that to Blender -Y,
    # which is the document's +z (towards the camera).
    watts = plan.PRESET_WATTS["luz-de-tela"]
    obj = _light(ctx.collection, light_id, "AREA", watts, color, at, (math.radians(-90.0), 0.0, 0.0))
    obj.data.shape = "RECTANGLE"
    obj.data.size, obj.data.size_y = 0.55, 0.32
    return Light(light_id, [obj], [watts], [])


def window_day(ctx, light_id: str, at, kelvin: float):
    """Daylight through an off-screen window: a 1.4 x 1.2 m, 400 W area light close to a wall,
    facing away from the nearest wall (left, right or back)."""
    w, d, h = ctx.size
    at = at or (-w / 2 + 0.05, min(1.6, h - 0.7), -d * 0.5)
    color = plan.kelvin_rgb(kelvin)
    gaps = {"left": at[0] + w / 2, "right": w / 2 - at[0], "back": at[2] + d}
    wall = min(gaps, key=gaps.get)
    # local -Z of the area light towards: +x (left wall), -x (right wall), +z doc = Blender -Y (back wall)
    rot = {"left": (0.0, math.radians(-90.0), 0.0), "right": (0.0, math.radians(90.0), 0.0),
           "back": (math.radians(-90.0), 0.0, 0.0)}[wall]
    watts = plan.PRESET_WATTS["janela-dia"]
    obj = _light(ctx.collection, light_id, "AREA", watts, color, at, rot)
    obj.data.shape = "RECTANGLE"
    obj.data.size, obj.data.size_y = 1.4, 1.2
    return Light(light_id, [obj], [watts], [])


def magnifier(ctx, light_id: str, at, kelvin: float):
    """What the ring of the bench magnifier throws on the work under it: a 17 cm, 6 W disc facing down. The
    ring the camera sees is the prop's (`lupa-anel-luz`), whose LEDs alone light nothing."""
    w, d, h = ctx.size
    at = at or (0.0, min(1.3, h - 0.5), -d * 0.8)
    watts = plan.PRESET_WATTS["luz-de-lupa"]
    obj = _light(ctx.collection, light_id, "AREA", watts, plan.kelvin_rgb(kelvin), at)
    obj.data.shape = "DISK"
    obj.data.size = 0.17
    return Light(light_id, [obj], [watts], [])


# registry.LIGHT_PRESETS -> builder (test_builder keeps the keys equal)
PRESETS = {
    "teto-fluorescente": ceiling_tube,
    "luz-pratica-teto": pendant_bulb,
    "luz-de-tela": screen_glow,
    "janela-dia": window_day,
    "luz-de-lupa": magnifier,
}
