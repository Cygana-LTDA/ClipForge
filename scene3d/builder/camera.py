"""Camera rigs of registry.RIGS that are available (bpy).

The field of view comes from scene3d.lint.projection.blender_camera(), the same model the N0 lint
projects with: `focal` is the 35 mm-equivalent focal length on the frame diagonal, set in Blender
as lens + VERTICAL sensor fit + the sensor height that gives the same focal length in pixels. A
test pins blender_camera() to the lint's focal_px(); if they drifted apart, the lint would check
a frame the render does not show.

Position: document (x, height, distance) -> Blender (x, -distance, height). The camera looks
along Blender +Y (the document's -z), tilted up by `tilt` degrees, no roll and no pan in v1.
The lateral dolly (F3) is not here: the validator refuses it with camera.rig_not_available and
run.py refuses any rig missing from RIGS.
"""
from __future__ import annotations

import math

from scene3d.lint.projection import blender_camera

from . import plan

try:
    import bpy
except ImportError:          # imported by the pure-Python tests (implementation tables) only
    bpy = None


def static(scene, camera: dict, width: int, height: int):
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


# registry.RIGS (available ones) -> builder
RIGS = {"static": static}
