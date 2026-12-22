"""Camera model shared by the N0 lint and, later, the `bpy` builder (pure Python, no numpy, so it
also runs inside Blender's Python).

Focal length: `camera.focal` is the 35 mm-equivalent focal length measured on the DIAGONAL of the
full-frame sensor (43.27 mm), the convention of phone cameras (iPhone 1x = 26 mm). The recording
sheet (F2) tells the user the same number, so the person and the room share the field of view.
On a W x H output frame the focal length in pixels is

    f_px = focal_mm * hypot(W, H) / 43.2666

and the builder must configure Blender to the same field of view: blender_camera() returns the
lens, sensor fit and sensor size that do it. If the two drift apart the lint checks a frame the
render does not show, so a test pins blender_camera() to f_px.

Coordinates are the scene document's (metres, Y up, z towards the camera); the camera looks
towards -z, tilted up by `tilt` degrees (negative = down), with no roll and no pan in v1.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

FULL_FRAME_DIAGONAL_MM = math.hypot(36.0, 24.0)     # 43.2666 mm
NEAR_M = 0.05                                        # points closer than this are "behind" the lens


def focal_px(focal_mm: float, width: int, height: int) -> float:
    return focal_mm * math.hypot(width, height) / FULL_FRAME_DIAGONAL_MM


def blender_camera(focal_mm: float, width: int, height: int) -> dict:
    """Blender camera settings with the same field of view as focal_px(): with sensor_fit
    VERTICAL, f_px = lens * height / sensor_height."""
    return {"lens": focal_mm, "sensor_fit": "VERTICAL",
            "sensor_height": FULL_FRAME_DIAGONAL_MM * height / math.hypot(width, height)}


@dataclass(frozen=True)
class Camera:
    position: tuple[float, float, float]
    tilt_deg: float
    focal_mm: float

    def project(self, p, width: int, height: int) -> tuple[float, float, float]:
        """(u, v, depth): output pixel (origin top-left, v down) and the distance along the view
        axis. depth <= NEAR_M means the point is behind (or at) the lens and u, v are meaningless."""
        t = math.radians(self.tilt_deg)
        fwd = (0.0, math.sin(t), -math.cos(t))
        up = (0.0, math.cos(t), math.sin(t))
        d = (p[0] - self.position[0], p[1] - self.position[1], p[2] - self.position[2])
        depth = d[0] * fwd[0] + d[1] * fwd[1] + d[2] * fwd[2]
        if depth <= NEAR_M:
            return (math.nan, math.nan, depth)
        xc = d[0]
        yc = d[0] * up[0] + d[1] * up[1] + d[2] * up[2]
        f = focal_px(self.focal_mm, width, height)
        return (width / 2 + f * xc / depth, height / 2 - f * yc / depth, depth)


def camera_at(camera: dict, frame_in_room: int, room_frames: int, path=None) -> Camera:
    """The camera of one frame of a room, in the room's own coordinates. The static rig ignores
    the frame; the lateral dolly (F3) needs the room's path (scene3d.lint.dolly.RoomPath), which
    moves `x` frame by frame; the push-in and the orbit are functions of the frame (validate/moves.py).
    Every check runs on the frame the render shows."""
    rig = camera["rig"]
    if rig == "static":
        return Camera((float(camera.get("x", 0.0)), float(camera["height"]), float(camera["distance"])),
                      float(camera.get("tilt", 0.0)), float(camera["focal"]))
    if rig == "dolly-lateral":
        if path is None:
            raise ValueError("o deslize lateral precisa do caminho da sala (scene3d.lint.dolly.scene_paths)")
        return Camera((path.x(frame_in_room), float(camera["height"]), float(camera["distance"])),
                      float(camera.get("tilt", 0.0)), float(camera["focal"]))
    from scene3d.validate import moves                     # lazy: moves builds on this module
    if rig in moves.RIGS:
        return moves.camera_of(camera, frame_in_room, room_frames)
    raise NotImplementedError(f"rig {rig!r} sem projeção por quadro")
