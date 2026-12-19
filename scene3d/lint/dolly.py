"""The lateral dolly (F3, docs/index.html#cenario-3d-pilastra): rooms side by side,
the camera path of every frame and the pillar that hides each change of room.

Pure Python without numpy, like projection.py: the validator (pillar rule), resolve (take hash),
the N0 lint, the boards and the `bpy` builder all read the dolly from here, so the frame the lint
checks is the frame Blender renders.

Layout. The rooms keep their own coordinates (x in [-w/2, w/2], z in [-depth, 0], the open fourth
wall at z = 0, the camera at z = `distance`). In the scene they stand side by side along x, in scene
order, `pillarWidth` apart: room i+1's centre is room i's centre + w_i/2 + pillarWidth + w_(i+1)/2.
`offset` is the scene x of a room's centre, the sum of the widths (and pillars) before it: the
size of a room shifts every following room, which is why the offset enters the take hash
(resolve.take_hash_material, docs/index.html#cenario-3d-render-input).

Pillar. Between two rooms the partition comes forward from the open fourth walls to
z = distance - clearance, where it ends in the pillar: a flat, dark, unlit face pillarWidth wide
(registry.DOLLY) right in front of the camera track. The camera runs, frame after frame, from the
centre of the pillar on a room's left to the centre of the pillar on its right (on the first and
last room it starts and stops `inset` metres inside the outer side wall instead).

Why the pillar also keeps the cache honest: each take renders in its own Blender session with
ONLY its own room (and its two pillar faces) built. Seen from the camera, a neighbour room can
only appear past the outer edge of a pillar face, and while the pillar covers the whole frame on
both sides of the cut, the frames of take i show room i and the pillar, never room i+1, and the
frames of take i+1 never show room i. So the pixels of a take depend on its own room, the global
fields and its place in the layout, which is what its take hash covers. The pillar rule of the
validator (registry.PILLAR_MIN_*) is therefore also the condition for the per-take cache; a cut
the pillar does not cover is an error, never a render with stale neighbours.

Path. u = (k + 0.5) / frames for frame k of a room, so the two frames around a cut sit half a
step on each side of the pillar centre. "constant": x = x0 + (x1 - x0) u in every room (the speed
may change between rooms while the pillar covers the frame); "smooth": ease in on the first room,
ease out on the last one, both on a single room.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from scene3d.validate import registry as R

from .projection import Camera, focal_px

RIG = "dolly-lateral"


def is_dolly(camera: dict) -> bool:
    return isinstance(camera, dict) and camera.get("rig") == RIG


def params(camera: dict) -> dict:
    """The dolly numbers of a document camera, with the registry defaults of the optional fields."""
    return {"pillarWidth": float(camera.get("pillarWidth", R.DOLLY["pillarWidth"])),
            "inset": float(camera.get("inset", R.DOLLY["inset"])),
            "clearance": R.DOLLY["clearance"], "pillarHeight": R.DOLLY["pillarHeight"],
            "pillarColor": list(R.DOLLY["pillarColor"]), "hiddenCut": camera.get("hiddenCut"),
            "speed": camera.get("speed")}


# ---------------------------------------------------------------- easing


def _ease(kind: str, u: float) -> float:
    if kind == "linear":
        return u
    if kind == "in":
        return 1.0 - math.cos(math.pi * u / 2.0)
    if kind == "out":
        return math.sin(math.pi * u / 2.0)
    if kind == "inout":
        return u * u * (3.0 - 2.0 * u)
    raise ValueError(f"curva desconhecida {kind!r}")


def _ease_slope(kind: str, u: float) -> float:
    if kind == "linear":
        return 1.0
    if kind == "in":
        return math.pi / 2.0 * math.sin(math.pi * u / 2.0)
    if kind == "out":
        return math.pi / 2.0 * math.cos(math.pi * u / 2.0)
    if kind == "inout":
        return 6.0 * u * (1.0 - u)
    raise ValueError(f"curva desconhecida {kind!r}")


# ---------------------------------------------------------------- layout and path


@dataclass(frozen=True)
class RoomPath:
    room: str
    index: int
    frames: int
    size: tuple            # (width, depth, height) of the room, metres
    offset: float          # scene x of the room centre
    x0: float              # room-local camera x at u = 0
    x1: float              # room-local camera x at u = 1
    ease: str              # linear | in | out | inout
    pillar_left: bool      # a pillar between this room and the previous one
    pillar_right: bool     # ... and the next one

    def x(self, k: int) -> float:
        """Room-local camera x of frame k of the room."""
        u = (k + 0.5) / self.frames
        return self.x0 + (self.x1 - self.x0) * _ease(self.ease, u)

    def speed(self, k: int) -> float:
        """Camera speed at frame k, metres per frame (the derivative of the path)."""
        u = (k + 0.5) / self.frames
        return abs(self.x1 - self.x0) * _ease_slope(self.ease, u) / self.frames

    def material(self) -> dict:
        """What of the path decides the pixels of the room's take (resolve.take_hash_material)."""
        return {"offset": round(self.offset, 6), "x0": round(self.x0, 6), "x1": round(self.x1, 6),
                "ease": self.ease, "pillars": [self.pillar_left, self.pillar_right]}


def layout(camera: dict, rooms: list) -> list[RoomPath]:
    """Paths of the rooms of a dolly scene. `rooms`: [(id, [w, d, h], frames)] in scene order."""
    p = params(camera)
    gap = p["pillarWidth"]
    inset = p["inset"]
    smooth = camera.get("speed") == "smooth"
    n = len(rooms)
    out = []
    offset = 0.0
    for i, (rid, size, frames) in enumerate(rooms):
        w = float(size[0])
        if i > 0:
            offset += float(rooms[i - 1][1][0]) / 2.0 + gap + w / 2.0
        first, last = i == 0, i == n - 1
        x0 = -w / 2.0 + inset if first else -w / 2.0 - gap / 2.0
        x1 = w / 2.0 - inset if last else w / 2.0 + gap / 2.0
        ease = "linear"
        if smooth:
            ease = "inout" if first and last else "in" if first else "out" if last else "linear"
        out.append(RoomPath(rid, i, int(frames), tuple(float(v) for v in size), offset, x0, x1, ease,
                            not first, not last))
    return out


def scene_paths(scene) -> dict[str, RoomPath]:
    """{room id: path} of a resolved scene (validate.document.ResolvedScene); {} for other rigs."""
    camera = scene.data["camera"]
    if not is_dolly(camera):
        return {}
    return {pth.room: pth for pth in layout(camera, [(r.id, r.data["size"], r.frames) for r in scene.rooms])}


def camera_of(camera: dict, path: RoomPath, k: int) -> Camera:
    """The camera of frame k of a room, in the room's own coordinates."""
    return Camera((path.x(k), float(camera["height"]), float(camera["distance"])),
                  float(camera.get("tilt", 0.0)), float(camera["focal"]))


# ---------------------------------------------------------------- the pillar faces


def pillar_z(camera: dict) -> float:
    """z of the pillar faces (room coordinates): `clearance` in front of the camera track."""
    return float(camera["distance"]) - R.DOLLY["clearance"]


def pillar_span(camera: dict, path: RoomPath, side: str) -> tuple[float, float]:
    """Room-local x span of the pillar face on `side` ("left" or "right") of a room."""
    gap = params(camera)["pillarWidth"]
    hw = path.size[0] / 2.0
    return (hw, hw + gap) if side == "right" else (-hw - gap, -hw)


def ray_hit(cam: Camera, u: float, v: float, width: int, height: int, plane_z: float):
    """(x, y) where the ray of output pixel (u, v) meets the plane z = plane_z, or None when the
    plane is behind the camera along that ray. Inverse of projection.Camera.project."""
    t = math.radians(cam.tilt_deg)
    f = focal_px(cam.focal_mm, width, height)
    fwd = (0.0, math.sin(t), -math.cos(t))
    up = (0.0, math.cos(t), math.sin(t))
    a, b = u - width / 2.0, height / 2.0 - v
    d = (a, fwd[1] * f + up[1] * b, fwd[2] * f + up[2] * b)
    if abs(d[2]) < 1e-12:
        return None
    s = (plane_z - cam.position[2]) / d[2]
    if s <= 0:
        return None
    return (cam.position[0] + s * d[0], cam.position[1] + s * d[1])


def _on_face(hit, span, top: float) -> bool:
    return hit is not None and span[0] <= hit[0] <= span[1] and 0.0 <= hit[1] <= top


def covered(camera: dict, path: RoomPath, k: int, side: str, width: int = 1080, height: int = 1920,
            margin_px: float | None = None) -> bool:
    """True when the pillar face on `side` fills the whole frame k, with `margin_px` to spare on
    every edge. The face is a convex polygon in front of the camera, so the frame is inside its
    image when the four (expanded) corners of the frame are."""
    m = R.PILLAR_MARGIN_PX * width / 1080.0 if margin_px is None else margin_px
    cam = camera_of(camera, path, k)
    span, z, top = pillar_span(camera, path, side), pillar_z(camera), R.DOLLY["pillarHeight"]
    return all(_on_face(ray_hit(cam, u, v, width, height, z), span, top)
               for u in (-m, width + m) for v in (-m, height + m))


def visible(camera: dict, path: RoomPath, k: int, side: str, width: int = 1080, height: int = 1920) -> bool:
    """True when some of the pillar face on `side` shows in frame k. Along a row of the image the
    hit point on the face's plane moves linearly in x, so three rows (top, centre, bottom) and the
    row's x interval tell it."""
    cam = camera_of(camera, path, k)
    span, z, top = pillar_span(camera, path, side), pillar_z(camera), R.DOLLY["pillarHeight"]
    for v in (0.0, height / 2.0, float(height)):
        a, b = ray_hit(cam, 0.0, v, width, height, z), ray_hit(cam, float(width), v, width, height, z)
        if a is None or b is None or not 0.0 <= a[1] <= top:
            continue
        if min(a[0], b[0]) <= span[1] and max(a[0], b[0]) >= span[0]:
            return True
    return False


@dataclass
class Cut:
    """The cut between two rooms of the dolly, in frames of each room."""
    index: int                   # the cut follows rooms[index]
    left: str                    # room before the cut
    right: str                   # room after the cut
    cover_before: int            # covered frames in a row ending on the left room's last frame
    cover_after: int             # covered frames in a row starting on the right room's first frame
    enter: int | None            # first frame of the left room from which the pillar stays visible
    exit: int | None             # last frame of the right room up to which it stays visible
    speed_before: float          # m/frame on the last frame of the left room
    speed_after: float           # m/frame on the first frame of the right room

    @property
    def cover(self) -> int:
        return self.cover_before + self.cover_after


def cuts(camera: dict, paths: list[RoomPath], width: int = 1080, height: int = 1920,
         margin_px: float | None = None) -> list[Cut]:
    """Every cut of a dolly scene (paths in scene order). Frames are checked one by one from the
    cut outwards: the run of covered frames must touch the cut to count."""
    out = []
    for i in range(len(paths) - 1):
        a, b = paths[i], paths[i + 1]
        before = 0
        for k in range(a.frames - 1, -1, -1):
            if not covered(camera, a, k, "right", width, height, margin_px):
                break
            before += 1
        after = 0
        for k in range(b.frames):
            if not covered(camera, b, k, "left", width, height, margin_px):
                break
            after += 1
        enter = None
        for k in range(a.frames - 1, -1, -1):
            if not visible(camera, a, k, "right", width, height):
                break
            enter = k
        leave = None
        for k in range(b.frames):
            if not visible(camera, b, k, "left", width, height):
                break
            leave = k
        out.append(Cut(i, a.room, b.room, before, after, enter, leave, a.speed(a.frames - 1), b.speed(0)))
    return out


def image_speed_px(camera: dict, path: RoomPath, k: int, depth_m: float, width: int = 1080,
                   height: int = 1920) -> float:
    """Image speed in px per frame of a point `depth_m` in front of the camera at frame k."""
    return focal_px(float(camera["focal"]), width, height) * path.speed(k) / max(depth_m, 1e-6)
