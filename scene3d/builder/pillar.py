"""The pillar of the lateral dolly (F3, bpy): where a room meets its neighbour, the partition comes
forward from the open fourth wall to the pillar face, `clearance` metres in front of the camera
track (scene3d.lint.dolly explains the layout and why the pillar keeps each take's pixels its own).

In a take's session only its own room exists, at the origin. On each side with a neighbour:
- the room's side wall runs from the back wall to the pillar face instead of to behind the camera
  (apron_sides; kits.shell reads it), so the camera can pass the room's edge;
- the pillar face is a quad pillarWidth wide, from the floor to registry.DOLLY["pillarHeight"],
  facing the camera, from the room's wall line outwards. The neighbour's session builds the same
  face from its own side, at the same place of the scene.

The face is pure emission of registry.DOLLY["pillarColor"] (no BSDF, so no light reaches it): lit
by each room's lamps it would change at the very cut it hides. Its colour is also what the F3
measurement uses to count the pillar's pixels in a render. It casts no shadow (a flat card in
front of the rooms must not darken their apron floor differently from take to take).
"""
from __future__ import annotations

from scene3d.lint import dolly
from scene3d.validate import registry as R

from . import plan

try:
    import bpy
    import bmesh
except ImportError:          # imported by the pure-Python tests (implementation tables) only
    bpy = None


def apron_sides(camera: dict, path, apron: float) -> tuple[float, float]:
    """How far past the open fourth wall (towards the camera) the left and right side walls go:
    to the pillar face on a side with a neighbour, to behind the camera (`apron`) otherwise."""
    to_pillar = dolly.pillar_z(camera)
    return (to_pillar if path.pillar_left else apron, to_pillar if path.pillar_right else apron)


def _material(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*R.DOLLY["pillarColor"], 1.0)
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mat.diffuse_color = (*R.DOLLY["pillarColor"], 1.0)
    return mat


def build(ctx, camera: dict, path) -> list[dict]:
    """The pillar faces of a room (none for a lone room or hiddenCut none)."""
    faces = []
    mat = None
    z = dolly.pillar_z(camera)
    top = R.DOLLY["pillarHeight"]
    for side, has in (("left", path.pillar_left), ("right", path.pillar_right)):
        if not has:
            continue
        mat = mat or _material(f"{ctx.room_id}-pillar")
        x0, x1 = dolly.pillar_span(camera, path, side)
        # counter-clockwise seen from the camera (Blender -Y side), so the normal faces it
        corners = [plan.to_blender(p) for p in ((x0, 0.0, z), (x1, 0.0, z), (x1, top, z), (x0, top, z))]
        mesh = bpy.data.meshes.new(f"pillar-{side}")
        bm = bmesh.new()
        verts = [bm.verts.new(c) for c in corners]
        bm.faces.new(verts)
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(f"pillar-{side}", mesh)
        ctx.collection.objects.link(obj)
        obj.visible_shadow = False
        faces.append({"side": side, "x": [round(x0, 4), round(x1, 4)], "z": round(z, 4), "height": top})
    return faces
