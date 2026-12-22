"""Camera rigs of registry.RIGS that are available (bpy).

The field of view comes from scene3d.lint.projection.blender_camera(), the same model the N0 lint
projects with: `focal` is the 35 mm-equivalent focal length on the frame diagonal, set in Blender
as lens + VERTICAL sensor fit + the sensor height that gives the same focal length in pixels. A
test pins blender_camera() to the lint's focal_px(); if they drifted apart, the lint would check
a frame the render does not show.

Position: document (x, height, distance) -> Blender (x, -distance, height). The camera looks
along Blender +Y (the document's -z), tilted up by `tilt` degrees, no roll and no pan in v1.

Lateral dolly (F3): the same camera, moved to the path's x before every frame (place(), called by
run.frame_setup). The path is scene3d.lint.dolly.RoomPath, in the room's own coordinates: each
take's session builds only its room at the origin, so the camera slides past it instead of the
rooms moving (the materials' procedural wear reads world positions, and a room must render the
same pixels wherever it sits in the layout; its offset still enters the take hash). No keyframes
and no motion blur: each frame is a still at its own position, exactly the one the lint projects.

Push-in and orbit: the same, with the position and the rotation of validate/moves.camera_of(), the
function the N0 projects with.
run.py refuses any rig missing from RIGS.
"""
from __future__ import annotations

import math

from scene3d.lint.projection import blender_camera
from scene3d.validate import moves
from scene3d.validate import registry as R

from . import plan

try:
    import bpy
except ImportError:          # imported by the pure-Python tests (implementation tables) only
    bpy = None


def static(scene, camera: dict, width: int, height: int, path=None):
    spec = blender_camera(float(camera["focal"]), width, height)
    data = bpy.data.cameras.new("camera")
    data.lens = spec["lens"]
    data.sensor_fit = spec["sensor_fit"]
    data.sensor_height = spec["sensor_height"]
    data.clip_start = 0.02
    data.clip_end = 200.0
    obj = bpy.data.objects.new("camera", data)
    scene.collection.objects.link(obj)
    obj.location = plan.to_blender((float(camera.get("x", 0.0)), float(camera["height"]), float(camera["distance"])))
    obj.rotation_euler = (math.radians(90.0 + float(camera.get("tilt", 0.0))), 0.0, 0.0)
    scene.camera = obj
    return obj


def place(obj, camera: dict, path, k: int) -> None:
    """Puts the dolly camera on frame k of the room's path (room coordinates)."""
    obj.location = plan.to_blender((path.x(k), float(camera["height"]), float(camera["distance"])))


def dolly_lateral(scene, camera: dict, width: int, height: int, path=None):
    if path is None:
        raise ValueError("o deslize lateral precisa do caminho da sala (scene3d.lint.dolly.scene_paths)")
    obj = static(scene, {**camera, "x": path.x(0)}, width, height)
    place(obj, camera, path, 0)
    return obj


def place_move(obj, camera: dict, k: int, frames: int) -> None:
    """Puts a moving camera (validate/moves.py) on frame k of its room. Blender turns about +z
    counter-clockwise seen from above, the document's pan clockwise, hence the sign."""
    cam = moves.camera_of(camera, k, frames)
    obj.location = plan.to_blender(cam.position)
    obj.rotation_euler = (math.radians(90.0 + cam.tilt_deg), 0.0, math.radians(-cam.pan_deg))


def moving(scene, camera: dict, width: int, height: int, path=None):
    """Push-in and orbit: run.frame_setup places the camera before every frame."""
    return static(scene, camera, width, height)


# registry.RIGS (available ones) -> builder
RIGS = {rig: build for rig, build in {"static": static, "dolly-lateral": dolly_lateral,
                                      **{r: moving for r in moves.RIGS}}.items() if R.RIGS[rig]["available"]}
