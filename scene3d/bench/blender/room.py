"""Test room of the Cenário 3D F0 benchmarks, built with bpy inside `blender -b`.

This is measurement scaffolding, not the F1 builder: it only needs to be a
plausible "typical room" (closed walls, PBR materials, a few CC0 props, practical
ceiling lights, an HDRI) so that time per frame, VRAM and noise are
representative. Every asset comes from the local Poly Haven cache listed in
`polyhaven-f0-manifest.json`; nothing is downloaded here.

Layout (metres, Blender Z-up): the room spans x in [-2, 2], y in [-2.5, 2.5],
z in [0, 2.8]. The wall at y = -2.5 is left open so the HDRI enters like an
open door behind the camera. The camera stands at y = -2.0, 1.35 m high, looking
towards +y.
"""

from __future__ import annotations

import math
import os

import bmesh
import bpy
from mathutils import Vector

ROOM_W, ROOM_D, ROOM_H = 4.0, 5.0, 2.8
CAMERA_HEIGHT = 1.35
CAMERA_FOCAL = 26.0  # iPhone 1x, 35 mm equivalent on the long side of the frame
PERSON_MARK = (0.15, 0.55)  # where the cast member stands, in front of the desk
PERSON_SIZE = (0.95, 1.80)  # card width x height in metres


def _link(obj: bpy.types.Object) -> bpy.types.Object:
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _textured_plane(name: str, size_x: float, size_y: float, location, rotation, material, tile: float) -> bpy.types.Object:
    """Single quad with UVs in metres / `tile`, so 2k textures repeat at a real-world scale."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    hx, hy = size_x / 2, size_y / 2
    face = bm.faces.new([bm.verts.new((x, y, 0.0)) for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))])
    uv = bm.loops.layers.uv.new("UVMap")
    for loop in face.loops:
        loop[uv].uv = ((loop.vert.co.x + hx) / tile, (loop.vert.co.y + hy) / tile)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    obj = _link(bpy.data.objects.new(name, mesh))
    obj.location = location
    obj.rotation_euler = rotation
    return obj


def _append_material(blend_path: str) -> bpy.types.Material:
    """Appends the (single) material of a Poly Haven texture .blend and makes its image paths absolute.

    Poly Haven stores the images as `//textures/...`, relative to the source
    .blend. After an append they would resolve against the unsaved benchmark
    file and render pink, so they are rebased on the source folder.
    """
    with bpy.data.libraries.load(blend_path, link=False) as (src, dst):
        dst.materials = list(src.materials)
    material = dst.materials[0]
    folder = os.path.dirname(blend_path)
    for image in bpy.data.images:
        if image.filepath.startswith("//") and image.library is None:
            candidate = os.path.normpath(os.path.join(folder, image.filepath[2:]))
            if os.path.exists(candidate):
                image.filepath = candidate
                image.reload()
    missing = [i.name for i in bpy.data.images if i.source == "FILE" and not os.path.exists(bpy.path.abspath(i.filepath))]
    if missing:
        raise RuntimeError(f"images not found after appending {blend_path}: {missing}")
    return material


# steel_frame_shelves_01 (Poly Haven, checked 16/12/2026) is authored ten times too large: its
# accessors span 11.0 x 5.0 x 21.4 units for a ~2.1 m shelf. The F1 catalog must record a
# per-asset scale (and the validator should flag implausible sizes) instead of trusting units.
ASSET_SCALE = {"steel_frame_shelves_01": 0.1}


def _import_gltf(path: str, name: str, scale: float = 1.0) -> tuple[bpy.types.Object, Vector]:
    """Imports a glTF under an empty whose origin is the bottom centre of the asset's bounding box."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    if not any(o.type == "MESH" for o in new):
        raise RuntimeError(f"glTF without meshes: {path}")
    if scale != 1.0:
        for obj in new:
            if obj.parent is None:
                obj.scale = obj.scale * scale
                obj.location = obj.location * scale
    bpy.context.view_layer.update()
    points = [o.matrix_world @ Vector(corner) for o in new if o.type == "MESH" for corner in o.bound_box]
    low = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    high = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    offset = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    root = _link(bpy.data.objects.new(name, None))
    for obj in new:
        if obj.parent is None:
            obj.parent = root  # the root is at the identity, so the local transform stays the world one
            obj.location = obj.location - offset
    return root, high - low


def _instance(root: bpy.types.Object, name: str) -> bpy.types.Object:
    """Linked duplicate of an imported hierarchy (shares meshes and images: no extra VRAM for textures)."""
    copy = _link(bpy.data.objects.new(name, None))
    for child in root.children:
        dup = child.copy()
        _link(dup)
        dup.parent = copy
    return copy


def _area_light(name: str, location, size, power: float, color) -> None:
    data = bpy.data.lights.new(name, "AREA")
    data.shape = "RECTANGLE"
    data.size, data.size_y = size
    data.energy = power
    data.color = color
    light = _link(bpy.data.objects.new(name, data))
    light.location = location  # area lights point down -Z by default


def build_room(assets: str) -> dict:
    """Builds the room into the current (empty) scene and returns facts for the result JSON."""
    ph = os.path.join(assets, "polyhaven")
    floor = _append_material(os.path.join(ph, "concrete_floor_worn_001", "2k", "concrete_floor_worn_001_2k.blend"))
    wall = _append_material(os.path.join(ph, "painted_plaster_wall", "2k", "painted_plaster_wall_2k.blend"))

    hx, hy = ROOM_W / 2, ROOM_D / 2
    _textured_plane("floor", ROOM_W, ROOM_D, (0, 0, 0), (0, 0, 0), floor, tile=2.0)
    _textured_plane("ceiling", ROOM_W, ROOM_D, (0, 0, ROOM_H), (math.pi, 0, 0), wall, tile=2.0)
    _textured_plane("wall_back", ROOM_W, ROOM_H, (0, hy, ROOM_H / 2), (math.pi / 2, 0, 0), wall, tile=2.0)
    _textured_plane("wall_left", ROOM_D, ROOM_H, (-hx, 0, ROOM_H / 2), (math.pi / 2, 0, math.pi / 2), wall, tile=2.0)
    _textured_plane("wall_right", ROOM_D, ROOM_H, (hx, 0, ROOM_H / 2), (math.pi / 2, 0, -math.pi / 2), wall, tile=2.0)

    def gltf(asset_id: str) -> str:
        return os.path.join(ph, asset_id, "2k", f"{asset_id}_2k.gltf")

    desk, desk_size = _import_gltf(gltf("metal_office_desk"), "desk")
    desk.location = (0.35, hy - desk_size.y / 2 - 0.05, 0)
    shelves, shelves_size = _import_gltf(gltf("steel_frame_shelves_01"), "shelves", ASSET_SCALE["steel_frame_shelves_01"])
    shelves.rotation_euler = (0, 0, math.pi / 2)  # front (-Y after the glTF import) turned to +X, away from the left wall
    shelves.location = (-hx + shelves_size.y / 2 + 0.05, 1.3, 0)
    power, power_size = _import_gltf(gltf("power_box_01"), "power_box")
    power.rotation_euler = (0, 0, -math.pi / 2)  # front turned to -X, away from the right wall
    power.location = (hx - power_size.y / 2 - 0.01, 0.9, 1.2)
    lamp, lamp_size = _import_gltf(gltf("mounted_fluorescent_lights"), "lamp_0")
    lamp.location = (0, 1.4, ROOM_H - lamp_size.z)
    lamp_b = _instance(lamp, "lamp_1")
    lamp_b.location = (0, -0.6, ROOM_H - lamp_size.z)

    # The fixtures' emission textures alone light a closed room very noisily; an area
    # light under each tube is what a real kit preset would do too.
    for index, y in enumerate((1.4, -0.6)):
        _area_light(f"tube_{index}", (0, y, ROOM_H - lamp_size.z - 0.02), (max(lamp_size.x, 0.4), max(lamp_size.y, 0.15)),
                    power=220.0, color=(0.92, 0.96, 1.0))

    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    background = nodes.get("Background")
    environment = nodes.new("ShaderNodeTexEnvironment")
    environment.image = bpy.data.images.load(os.path.join(ph, "storeroom", "2k", "storeroom_2k.exr"))
    links.new(environment.outputs["Color"], background.inputs["Color"])
    background.inputs["Strength"].default_value = 0.6
    bpy.context.scene.world = world

    return {"assets": ["metal_office_desk", "steel_frame_shelves_01", "power_box_01", "mounted_fluorescent_lights",
                       "concrete_floor_worn_001", "painted_plaster_wall", "storeroom"],
            "assetScale": ASSET_SCALE,
            "sizes": {"desk": list(desk_size), "shelves": list(shelves_size), "power_box": list(power_size), "lamp": list(lamp_size)}}


def add_floor_only() -> None:
    """A grey floor and one area light: what is left when the budget run measures the engine alone."""
    material = bpy.data.materials.new("grey")
    _textured_plane("floor", ROOM_W, ROOM_D, (0, 0, 0), (0, 0, 0), material, tile=2.0)
    _area_light("key", (0, 0, ROOM_H), (1.0, 1.0), power=200.0, color=(1, 1, 1))


def add_camera(motion: str, frame_count: int) -> bpy.types.Object:
    """Camera at the doc's default rig height and lens. `dolly` slides 0.30 m to the right over the range
    (slow, ~0.15 m/s at 30 fps for 60 frames), the speed used by the flicker check."""
    data = bpy.data.cameras.new("camera")
    data.lens = CAMERA_FOCAL
    data.sensor_width = 36.0
    data.sensor_fit = "AUTO"  # AUTO applies the 36 mm to the longer side: the 1920 px height
    camera = _link(bpy.data.objects.new("camera", data))
    camera.rotation_euler = (math.radians(88.0), 0, 0)
    camera.location = (-0.15, -2.0, CAMERA_HEIGHT)
    bpy.context.scene.camera = camera
    if motion == "dolly":
        scene = bpy.context.scene
        camera.keyframe_insert("location", frame=1)
        camera.location.x += 0.30
        camera.keyframe_insert("location", frame=max(2, frame_count))
        _linear_slots(camera)
        scene.frame_start, scene.frame_end = 1, max(2, frame_count)
    return camera


def _linear_slots(obj: bpy.types.Object) -> None:
    # Blender 5.x layered actions keep the F-curves in channelbags instead of action.fcurves;
    # make every key linear so the dolly speed is constant whichever API holds them.
    action = obj.animation_data.action if obj.animation_data else None
    if action is None:
        return
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                for fcurve in bag.fcurves:
                    for point in fcurve.keyframe_points:
                        point.interpolation = "LINEAR"


def _person_image(width: int = 380, height: int = 720) -> bpy.types.Image:
    """Synthetic standing silhouette with an anti-aliased alpha (no real footage exists on this machine).

    Drawn at 3x and box-filtered down, so the edge has the soft alpha an RVM matte has.
    Rows go bottom-up, as Blender stores pixels.
    """
    import numpy as np

    s = 3
    h, w = height * s, width * s
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    top = h - 1 - yy  # distance from the top edge
    cx = w / 2
    head = ((xx - cx) ** 2 + (top - 0.085 * h) ** 2) < (0.065 * h) ** 2
    neck = (abs(xx - cx) < 0.035 * w * 2) & (top > 0.13 * h) & (top < 0.18 * h)
    torso_half = 0.30 * w - (top - 0.17 * h) * 0.06
    torso = (top >= 0.17 * h) & (top < 0.56 * h) & (abs(xx - cx) < torso_half)
    arms = (top >= 0.19 * h) & (top < 0.53 * h) & (abs(xx - cx) >= torso_half) & (abs(xx - cx) < torso_half + 0.075 * w)
    legs = (top >= 0.55 * h) & (top < 0.995 * h) & (abs(xx - cx) < 0.20 * w) & (abs(xx - cx) > 0.012 * w)
    skin = head | neck
    shirt = torso | arms
    alpha = (skin | shirt | legs).astype(np.float32)
    rgb = np.zeros((h, w, 3), np.float32)
    rgb[skin] = (0.72, 0.50, 0.40)
    rgb[shirt] = (0.12, 0.20, 0.34)
    rgb[legs] = (0.20, 0.20, 0.22)
    rgba = np.dstack([rgb, alpha]).reshape(height, s, width, s, 4).mean(axis=(1, 3))
    image = bpy.data.images.new("person", width, height, alpha=True)
    image.pixels.foreach_set(rgba.astype(np.float32).ravel())
    image.pack()
    return image


def add_person(mode: str) -> dict:
    """Places the cast member as a vertical card at PERSON_MARK, facing the camera.

    mode `card`: the card is visible and renders the footage as emission (the plate already carries
    its own lighting), with alpha-transparent shadows.
    mode `layer`: the same card is invisible to the camera and to every ray except shadow rays, so
    the room render carries the person's shadow and the 2D layer is composited on top later.
    Returns the facts needed to composite and to explain what each engine honoured.
    """
    image = _person_image()
    material = bpy.data.materials.new("person")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    for node in list(nodes):
        nodes.remove(node)
    out = nodes.new("ShaderNodeOutputMaterial")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.interpolation = "Linear"
    emission = nodes.new("ShaderNodeEmission")
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(tex.outputs["Color"], emission.inputs["Color"])
    links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    links.new(transparent.outputs["BSDF"], mix.inputs[1])
    links.new(emission.outputs["Emission"], mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])
    # EEVEE: alpha needs the dithered path, and shadows must read the alpha (otherwise the
    # shadow is the full rectangle of the card).
    if hasattr(material, "surface_render_method"):
        material.surface_render_method = "DITHERED"
    if hasattr(material, "use_transparent_shadow"):
        material.use_transparent_shadow = True

    mesh = bpy.data.meshes.new("person")
    bm = bmesh.new()
    w, h = PERSON_SIZE
    face = bm.faces.new([bm.verts.new(v) for v in ((-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h))])
    uv = bm.loops.layers.uv.new("UVMap")
    for loop, coords in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = coords
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    card = _link(bpy.data.objects.new("person", mesh))
    card.location = (PERSON_MARK[0], PERSON_MARK[1], 0.0)
    if mode == "layer":
        card.visible_camera = False
        card.visible_diffuse = False
        card.visible_glossy = False
        card.visible_transmission = False
        card.visible_volume_scatter = False
        card.visible_shadow = True
    return {"mode": mode, "image": [image.size[0], image.size[1]]}


def add_stress(textures: int, triangles: int) -> dict:
    """Extra load for the VRAM budget slope: `textures` distinct 2048x2048 8-bit images and a
    grid of about `triangles` triangles, all inside the camera frustum (EEVEE only uploads what
    it draws). Tiny and on the floor, so the picture barely changes."""
    facts = {"textures": textures, "triangles": 0}
    for index in range(textures):
        image = bpy.data.images.new(f"stress_{index}", 2048, 2048, alpha=True)
        image.generated_type = "COLOR_GRID" if index % 2 else "UV_GRID"
        material = bpy.data.materials.new(f"stress_{index}")
        material.use_nodes = True
        tex = material.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        bsdf = material.node_tree.nodes.get("Principled BSDF")
        material.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bpy.ops.mesh.primitive_plane_add(size=0.03, location=(-0.9 + (index % 30) * 0.04, -0.9 - (index // 30) * 0.04, 0.001))
        bpy.context.active_object.data.materials.append(material)
    if triangles > 0:
        side = max(2, int(math.sqrt(triangles / 2)))
        mesh = bpy.data.meshes.new("stress_grid")
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=side, y_segments=side, size=0.25)
        bm.to_mesh(mesh)
        facts["triangles"] = 2 * len(bm.faces)
        bm.free()
        grid = _link(bpy.data.objects.new("stress_grid", mesh))
        grid.location = (0.9, -0.6, 0.002)
    return facts
