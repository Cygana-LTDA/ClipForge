"""The moving rigs without a pillar: the slow straight push-in and the short orbit
(docs/index.html#cenario-3d-movimentos).

Pure Python, like scene3d/lint/dolly.py and for the same reason: the validator, the take hash, the N0
projection and the `bpy` builder read the camera of every frame from camera_of(), so the frame the
lint checks is the frame Blender renders. No Follow Path, no Track To and no keyframes: a constraint
is evaluated by Blender only, and nothing outside it could check the picture.

Move. Each room plays the whole move, from start to end, over its own frames; the change of room is a
dry cut. With s = smoothstep(u), u = (k + 0.5) / frames (ease in and out, no jump of speed):

- push-in: the camera starts at (x, height, distance) and advances `travel` metres along its view
  axis, so what is in the centre of the frame stays there;
- orbit: the camera turns `angle` degrees around the vertical axis at (x, pivot), half to each side of
  its document position, always facing that axis: the subject stays in the centre and the background
  slides behind it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from scene3d.lint.projection import NEAR_M, Camera, focal_px

from . import registry as R
from .issues import pointer

RIGS = ("push-in", "orbit")


def is_move(camera) -> bool:
    return isinstance(camera, dict) and camera.get("rig") in RIGS


@dataclass(frozen=True)
class PannedCamera(Camera):
    """Camera that also turns about the vertical axis: `pan_deg` positive looks towards +x."""
    pan_deg: float = 0.0

    def axes(self):
        """(forward, right, up) in document axes."""
        t, p = math.radians(self.tilt_deg), math.radians(self.pan_deg)
        st, ct, sp, cp = math.sin(t), math.cos(t), math.sin(p), math.cos(p)
        return (sp * ct, st, -cp * ct), (cp, 0.0, sp), (-sp * st, ct, cp * st)

    def project(self, p, width: int, height: int) -> tuple[float, float, float]:
        fwd, right, up = self.axes()
        d = [p[i] - self.position[i] for i in range(3)]
        depth = sum(a * b for a, b in zip(d, fwd))
        if depth <= NEAR_M:
            return (math.nan, math.nan, depth)
        f = focal_px(self.focal_mm, width, height)
        return (width / 2 + f * sum(a * b for a, b in zip(d, right)) / depth,
                height / 2 - f * sum(a * b for a, b in zip(d, up)) / depth, depth)

    def ray(self, u: float, v: float, width: int, height: int):
        """Direction (not normalised) of the ray of output pixel (u, v)."""
        f = focal_px(self.focal_mm, width, height)
        fwd, right, up = self.axes()
        a, b = u - width / 2.0, height / 2.0 - v
        return tuple(f * fwd[i] + a * right[i] + b * up[i] for i in range(3))


def params(camera: dict) -> dict:
    """The numbers of the move, with the registry defaults of the optional fields."""
    if camera["rig"] == "push-in":
        return {"travel": float(camera.get("travel", R.MOVES["travel"]))}
    return {"angle": float(camera.get("angle", R.MOVES["angle"])), "pivot": float(camera["pivot"])}


def _at(camera: dict, s: float) -> PannedCamera:
    """The camera at the eased position s (0 to 1) of the move."""
    x, height, distance = float(camera.get("x", 0.0)), float(camera["height"]), float(camera["distance"])
    tilt, focal = float(camera.get("tilt", 0.0)), float(camera["focal"])
    p = params(camera)
    if camera["rig"] == "push-in":
        t = math.radians(tilt)
        go = p["travel"] * s
        return PannedCamera((x, height + go * math.sin(t), distance - go * math.cos(t)), tilt, focal, 0.0)
    a = p["angle"] * (s - 0.5)
    r = distance - p["pivot"]
    return PannedCamera((x + r * math.sin(math.radians(a)), height, p["pivot"] + r * math.cos(math.radians(a))),
                        tilt, focal, -a)


def camera_of(camera: dict, k: int, frames: int) -> PannedCamera:
    """The camera of frame k of a room of `frames` frames, in the room's own coordinates."""
    u = (k + 0.5) / frames
    return _at(camera, u * u * (3.0 - 2.0 * u))


def holds_layer(camera: dict) -> bool:
    """Whether a person in layer mode has one still place in the room during the whole take, so her plane
    and her shadow exist (person/placement.py): the static camera and the push-in, whose picture of her
    is the layer enlarged (layer_zoom). The orbit turns around her and the dolly leaves her behind."""
    return camera.get("rig") in ("static", "push-in")


def layer_gain(camera: dict, mark) -> float:
    """Share of the distance to her plane that the whole push-in covers."""
    doc = _at(camera, 0.0)
    return params(camera)["travel"] / doc.project(tuple(mark), 1080, 1920)[2]


def layer_zoom(camera: dict, mark, frames: int) -> list[float]:
    """How much a person in layer mode grows about the centre of the frame, per room frame of a push-in:
    1 at the document's camera, where her recording was placed. Exact, not an approximation: her plane is
    parallel to the picture and the camera moves along the axis of the lens."""
    start = _at(camera, 0.0).project(tuple(mark), 1080, 1920)[2]
    return [start / camera_of(camera, k, frames).project(tuple(mark), 1080, 1920)[2] for k in range(frames)]


def material(camera: dict) -> dict:
    """What of the move decides pixels beyond the document's own camera (resolve.take_hash_material):
    the defaults it resolved to and the curve, so a new default never reuses an old frame."""
    return {**params(camera), "ease": "smoothstep"}


def image_speed_px(camera: dict, k: int, frames: int, depth: float, width: int = 1080, height: int = 1920) -> float:
    """Fastest image speed, in px per frame, of the back wall (z = -depth) around frame k: the wall
    points seen at a grid of the frame, projected again one frame later."""
    if frames < 2:
        return 0.0
    k = min(k, frames - 2)
    a, b = camera_of(camera, k, frames), camera_of(camera, k + 1, frames)
    best = 0.0
    for u in (0.0, width / 2.0, float(width)):
        for v in (0.0, height / 2.0, float(height)):
            d = a.ray(u, v, width, height)
            s = (-depth - a.position[2]) / d[2] if d[2] < -1e-9 else 0.0
            if s <= 0:
                continue
            u2, v2, dep = b.project(tuple(a.position[i] + s * d[i] for i in range(3)), width, height)
            if dep > NEAR_M:
                best = max(best, math.hypot(u2 - u, v2 - v))
    return best


def feet_slide_px(camera: dict, mark, frames: int, width: int = 1080, height: int = 1920) -> float:
    """How far, in px, the floor under a person in layer mode slides during the room: her picture stands
    still, so the floor point of her mark should too. It is the largest distance between two frames. In
    the orbit it is close to zero only with the mark on the axis, (x, pivot): 0.2 m off already slides
    ~23 px in the default arc."""
    seen = [camera_of(camera, k, frames).project(tuple(mark), width, height)[:2] for k in range(frames)]
    return max(math.dist(a, b) for a in (seen[0], seen[frames // 2], seen[-1]) for b in seen)


def feet_seen(camera: dict, mark, frames: int, width: int = 1080, height: int = 1920) -> bool:
    """Whether the floor point of the mark is inside the picture in some frame: with the feet out of it
    there is no contact with the floor to look wrong."""
    return any(0 <= u <= width and 0 <= v <= height and depth > NEAR_M
               for u, v, depth in (camera_of(camera, k, frames).project(tuple(mark), width, height) for k in range(frames)))


# ---------------------------------------------------------------- validation


def check_fields(c, camera: dict) -> None:
    """Ranges of the fields only these rigs have. `c` is document._Checker."""
    if not is_move(camera):
        return
    c.number(camera, "travel", "/camera", *R.MOVES["travelRange"])
    c.number(camera, "pivot", "/camera", *R.MOVES["pivotRange"])
    angle = c.number(camera, "angle", "/camera", *R.MOVES["angleRange"])
    if angle is not None and abs(angle) < R.MOVES["minAngle"]:
        c.iss.error("value.out_of_range", "/camera/angle",
                    f"a órbita gira pelo menos {R.MOVES['minAngle']:g} grau; sem movimento, use o rig static")


def check_rooms(iss, camera: dict, rooms) -> bool:
    """The move stays inside every room: `rooms` is [(index, id, [w, d, h])]. True when it does."""
    if not is_move(camera):
        return True
    ok = True
    if camera["rig"] == "orbit" and float(camera["distance"]) - float(camera["pivot"]) < R.MOVES["minRadius"]:
        iss.error("camera.path_invalid", "/camera/pivot",
                  f"a câmera fica a menos de {R.MOVES['minRadius']:g} m do eixo da órbita: recue pivot ou distance")
        return False
    gap = R.MOVES["wallMargin"]
    for index, rid, (w, d, h) in rooms:
        for s in (0.0, 0.5, 1.0):          # both moves are monotonic: the ends hold the extremes
            x, y, z = _at(camera, s).position
            if abs(x) > w / 2 - gap or z < -d + gap or not gap <= y <= h - gap:
                iss.error("camera.path_invalid", pointer("rooms", index, "size"),
                          f"na sala {rid!r} o movimento leva a câmera a [{x:.2f}, {y:.2f}, {z:.2f}], fora dela ou a "
                          f"menos de {gap:g} m de uma parede: diminua travel ou angle, ou mude a sala")
                ok = False
                break
    return ok
