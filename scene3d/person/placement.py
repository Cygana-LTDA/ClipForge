"""Where the filmed person stands in the room (pure Python: the venv and the notebooks).

The ad composes the person as a 2D layer: the matte frame (W x H, normalized to 1080 px wide)
scaled to `shown` and placed with its top-left corner at (x, y) of the 1080x1920 output
(layer_plan.LayerPlan). The room is rendered by a camera with the lint's model
(scene3d.lint.projection). For the room to carry the person's shadow (layer mode) or to show her
as a card (card mode), the builder needs a plane in the room that projects EXACTLY onto that
layer rectangle. layer_plane() builds it:

- the plane is parallel to the image plane and passes through the floor mark (`cast[].mark`), so
  every point of it is at the mark's depth along the view axis;
- each corner of the layer rectangle is un-projected onto that plane.

Because the plane is parallel to the image plane, the mapping from the plane to the screen is a
uniform scale plus a translation: the texture on the plane lands pixel for pixel on the layer
(no keystone, no triangle seam). With a tilted camera the plane leans by the tilt, which keeps the
projection exact and moves the shadow a little; the recording sheet keeps the tilt at the scene's.

The model of the recording (docs/index.html#cenario-3d-ficha): the phone at the camera's height and
distance from the mark, with the same 35 mm-equivalent focal length (iPhone 1x = 26 mm), in
portrait. Then the identity layer (scale 1, x 0, y 0) already puts the person on the mark, and the
plane stands where she would stand. A layer moved or scaled by the editor moves the plane with it,
so the shadow always follows what the ad shows.
"""
from __future__ import annotations

import math

from scene3d.lint.projection import Camera, camera_at, focal_px
from scene3d.validate import moves
from scene3d.validate import registry as R

OUT_W, OUT_H = R.FRAME["width"], R.FRAME["height"]


def _basis(tilt_deg: float):
    t = math.radians(tilt_deg)
    fwd = (0.0, math.sin(t), -math.cos(t))
    up = (0.0, math.cos(t), math.sin(t))
    right = (1.0, 0.0, 0.0)
    return fwd, up, right


def static_camera(camera: dict) -> Camera:
    """The document's camera, where the recording was placed: the static rig, or the start of the push-in,
    whose person stays on this same plane of the room and is enlarged in the picture (moves.layer_zoom).
    The other rigs have no still plane for her."""
    if not moves.holds_layer(camera):
        raise ValueError(f"o plano da pessoa só existe com a câmera parada ou no push-in (rig {camera.get('rig')!r})")
    return camera_at({**camera, "rig": "static"}, 0, 1)


def depth_of(cam: Camera, p) -> float:
    fwd, _, _ = _basis(cam.tilt_deg)
    return sum((p[i] - cam.position[i]) * fwd[i] for i in range(3))


def unproject(cam: Camera, u: float, v: float, depth: float, width: int = OUT_W, height: int = OUT_H):
    """The point at `depth` along the view axis that projects to output pixel (u, v)."""
    fwd, up, right = _basis(cam.tilt_deg)
    f = focal_px(cam.focal_mm, width, height)
    a, b = (u - width / 2) / f, -(v - height / 2) / f
    return tuple(cam.position[i] + depth * (fwd[i] + a * right[i] + b * up[i]) for i in range(3))


def layer_rect(shown, x: int, y: int) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) of the composed layer in output pixels."""
    return (float(x), float(y), float(x + shown[0]), float(y + shown[1]))


def layer_plane(camera: dict, mark, shown, x: int, y: int) -> list[list[float]]:
    """Corners [top-left, top-right, bottom-right, bottom-left] in document coordinates (metres, Y
    up) of the plane through `mark` that projects onto the layer rectangle. The builder maps the
    whole matte frame on it (UV (0,1), (1,1), (1,0), (0,0))."""
    cam = static_camera(camera)
    d = depth_of(cam, mark)
    if d <= 0.1:
        raise ValueError(f"a marca {list(mark)} fica atrás da câmera ou colada nela (profundidade {d:.2f} m)")
    x0, y0, x1, y1 = layer_rect(shown, x, y)
    return [[round(c, 6) for c in unproject(cam, u, v, d)] for u, v in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def project(camera: dict, p) -> tuple[float, float, float]:
    return static_camera(camera).project(p, OUT_W, OUT_H)


def figure(camera: dict, mark, height: float) -> dict:
    """Where a standing figure of `height` metres on `mark` falls in the output frame (the planned
    framing of the recording sheet): feet and head-top rows, centre column, and the share of the
    body inside the frame. Rows grow downwards; a row past 1920 is below the frame."""
    cam = static_camera(camera)
    feet = cam.project(mark, OUT_W, OUT_H)
    top = cam.project((mark[0], mark[1] + height, mark[2]), OUT_W, OUT_H)
    if feet[2] <= 0.1 or top[2] <= 0.1:
        raise ValueError("a pessoa fica atrás da câmera")
    span = feet[1] - top[1]
    visible_top, visible_bottom = max(0.0, top[1]), min(float(OUT_H), feet[1])
    share = max(0.0, visible_bottom - visible_top) / span if span > 0 else 0.0
    # body height (metres from the floor) at the bottom edge of the frame, when the feet are out
    cut = None
    if feet[1] > OUT_H:
        cut = round(height * (feet[1] - OUT_H) / span, 2)
    return {"feetV": round(feet[1], 1), "topV": round(top[1], 1), "centerU": round(feet[0], 1),
            "pixelHeight": round(span, 1), "visibleShare": round(share, 3), "cutAtMetres": cut,
            "depth": round(feet[2], 3)}


def horizontal_distance(camera: dict, mark) -> float:
    """Floor distance from the camera to the mark (what the user measures with a tape)."""
    dx = float(mark[0]) - float(camera.get("x", 0.0))
    dz = float(mark[2]) - float(camera["distance"])
    return math.hypot(dx, dz)
