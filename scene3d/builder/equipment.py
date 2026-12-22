"""Procedural props of registry.PROCEDURAL_PROPS: network equipment modelled by code (pure Python).

Why by code (docs/index.html#cenario-3d-procedurais): there is no modern electronics in CC0, and the
CC BY models carry third-party brands. So the rack, the servers, the patch panel, the switch, the
cable manager, the UPS, the patch cords, the crash cart and the open box are drawn here, without any
brand, logo or recognisable product, and every label and screen shows fictitious data only
(section 4).

Pure Python on purpose (like plan.py): the geometry is plain lists, so the triangle budget the
validator counts (registry.PROCEDURAL_PROPS[...]["triangles"]) is checked against the real
geometry by pytest without Blender (test_equipment.py), and the E2E checks the same numbers inside
Blender. builder/procedural.py only turns a Mesh into a Blender object and its materials.

Axes: Blender local axes of the prop (x right, y away from the camera, z up), origin at the bottom
centre of the prop's registry box [width, depth, height]; the front faces the camera (-y) at
rotation 0, like the catalog models. Rack-mount items put their ears (front plane) at y = -d/2;
handles and cable-manager fingers stand a little in front of it.

Determinism: every random choice comes from plan.seeded(...) keyed by the scene seed, the room and
the prop id, so the same input builds the same equipment on every render.

LEDs: an LED is a small face whose material is "led:<channel>" and whose colour sits in
Mesh.led_colors. The channels blink by led_levels() (activity holds of at least LED_MIN_HOLD
frames, so a blinking LED can never break the flash rule even if it filled the whole frame), an
event on the equipment (off / on / flicker, registry.EVENT_ACTIONS) multiplies its LEDs, and a
blackout frame is black anyway (run.render_frames writes it without rendering).
"""
from __future__ import annotations

import math

from scene3d.validate import registry as R

from . import bench_props, plan

U = 0.04445                     # one rack unit (1.75 in)
EAR_WIDTH = 0.4826              # 19 in panel width, ears included

# ---------------------------------------------------------------- mesh


class Mesh:
    """Faces with a material key each and per-loop UVs in metres (or explicit 0..1 UVs)."""

    def __init__(self):
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []
        self.mats: list[str] = []
        self.uvs: list[list[tuple[float, float]]] = []
        self.smooth: list[bool] = []
        self.led_colors: dict[int, tuple[float, float, float]] = {}

    @property
    def triangles(self) -> int:
        return sum(len(f) - 2 for f in self.faces)

    def face(self, pts, mat: str, uv=None) -> int:
        base = len(self.verts)
        self.verts.extend(tuple(float(c) for c in p) for p in pts)
        idx = tuple(range(base, base + len(pts)))
        self.faces.append(idx)
        self.mats.append(mat)
        self.uvs.append(list(uv) if uv is not None else _planar_uv(pts))
        self.smooth.append(False)
        return len(self.faces) - 1

    def add_verts(self, pts) -> int:
        base = len(self.verts)
        self.verts.extend(tuple(float(c) for c in p) for p in pts)
        return base

    def face_idx(self, idx, mat: str, uv, smooth: bool = True) -> int:
        """A face on vertices already added (shared with its neighbours: smooth shading)."""
        self.faces.append(tuple(idx))
        self.mats.append(mat)
        self.uvs.append(list(uv))
        self.smooth.append(smooth)
        return len(self.faces) - 1

    def extend(self, other: "Mesh", xf=None) -> None:
        """Append `other`, its points mapped by xf(p) (default identity)."""
        base = len(self.verts)
        self.verts.extend(xf(v) if xf else v for v in other.verts)
        n0 = len(self.faces)
        self.faces.extend(tuple(i + base for i in f) for f in other.faces)
        self.mats.extend(other.mats)
        self.uvs.extend(other.uvs)
        self.smooth.extend(other.smooth)
        for k, c in other.led_colors.items():
            self.led_colors[k + n0] = c


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 0.0, 1.0)


def _planar_uv(pts):
    """UVs in metres on the plane of the face's dominant normal axis (the shaders of vents and
    holes read metres, so a grille keeps its real pitch on any face size)."""
    n = (0.0, 0.0, 0.0)
    for i in range(1, len(pts) - 1):
        n = _add(n, _cross(_sub(pts[i], pts[0]), _sub(pts[i + 1], pts[0])))
    ax = max(range(3), key=lambda k: abs(n[k]))
    a, b = {0: (1, 2), 1: (0, 2), 2: (0, 1)}[ax]
    return [(p[a], p[b]) for p in pts]


def rot_z(p, degrees: float, pivot=(0.0, 0.0, 0.0)):
    t = math.radians(degrees)
    c, s = math.cos(t), math.sin(t)
    x, y = p[0] - pivot[0], p[1] - pivot[1]
    return (pivot[0] + x * c - y * s, pivot[1] + x * s + y * c, p[2])


# ---------------------------------------------------------------- primitives

_BOX_FACES = {
    "left": ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)),
    "right": ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)),
    "front": ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)),
    "back": ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)),
    "bottom": ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)),
    "top": ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),
}


def box(m: Mesh, center, size, mat: str, skip=(), mats: dict | None = None) -> None:
    """Axis-aligned box, outward faces (12 triangles minus the skipped faces). `mats` gives some
    faces another material (the front plate of a unit, for example)."""
    lo = tuple(center[k] - size[k] / 2 for k in range(3))
    for name, corners in _BOX_FACES.items():
        if name in skip:
            continue
        pts = [tuple(lo[k] + c[k] * size[k] for k in range(3)) for c in corners]
        m.face(pts, (mats or {}).get(name, mat))


def rect(m: Mesh, center, w: float, h: float, mat: str, facing: str = "front", uv=None) -> int:
    """Flat quad of w x h facing -y (front), +z (top), -x (left) or +x (right)."""
    cx, cy, cz = center
    hw, hh = w / 2, h / 2
    if facing == "front":
        pts = [(cx - hw, cy, cz - hh), (cx + hw, cy, cz - hh), (cx + hw, cy, cz + hh), (cx - hw, cy, cz + hh)]
    elif facing == "top":
        pts = [(cx - hw, cy - hh, cz), (cx + hw, cy - hh, cz), (cx + hw, cy + hh, cz), (cx - hw, cy + hh, cz)]
    elif facing == "left":
        pts = [(cx, cy + hw, cz - hh), (cx, cy - hw, cz - hh), (cx, cy - hw, cz + hh), (cx, cy + hw, cz + hh)]
    else:
        pts = [(cx, cy - hw, cz - hh), (cx, cy + hw, cz - hh), (cx, cy + hw, cz + hh), (cx, cy - hw, cz + hh)]
    return m.face(pts, mat, uv)


def led(m: Mesh, center, w: float, h: float, channel: str, color) -> None:
    i = rect(m, center, w, h, f"led:{channel}")
    m.led_colors[i] = tuple(color)


def _ring(p, n, b, r, sides):
    return [_add(p, _add(_mul(n, r * math.cos(2 * math.pi * k / sides)), _mul(b, r * math.sin(2 * math.pi * k / sides))))
            for k in range(sides)]


def tube(m: Mesh, pts, radius: float, mat: str, sides: int = 6, smooth: bool = True) -> None:
    """Round tube through the points (already sampled), parallel-transport frames, no caps:
    (len(pts) - 1) x sides x 2 triangles. The rings share vertices, so the cable shades round."""
    tangents = []
    for i in range(len(pts)):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        tangents.append(_norm(_sub(b, a)))
    t0 = tangents[0]
    ref = (0.0, 0.0, 1.0) if abs(t0[2]) < 0.9 else (1.0, 0.0, 0.0)
    n = _norm(_cross(_cross(t0, ref), t0))
    rings = []
    for p, t in zip(pts, tangents):
        n = _sub(n, _mul(t, _dot(n, t)))
        if _dot(n, n) < 1e-10:
            ref = (0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (1.0, 0.0, 0.0)
            n = _cross(_cross(t, ref), t)
        n = _norm(n)
        b = _cross(t, n)
        rings.append(m.add_verts(_ring(p, n, b, radius, sides)))
    for i in range(len(rings) - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            m.face_idx([rings[i] + k, rings[i] + k2, rings[i + 1] + k2, rings[i + 1] + k], mat,
                       [(k / sides, i * 0.05), ((k + 1) / sides, i * 0.05), ((k + 1) / sides, (i + 1) * 0.05),
                        (k / sides, (i + 1) * 0.05)], smooth)


def cylinder(m: Mesh, center, radius: float, length: float, mat: str, axis: str = "z", sides: int = 10,
             caps: bool = True) -> None:
    d = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}[axis]
    a, b = _sub(center, _mul(d, length / 2)), _add(center, _mul(d, length / 2))
    tube(m, [a, b], radius, mat, sides)
    if caps:
        ref = (0.0, 0.0, 1.0) if axis != "z" else (1.0, 0.0, 0.0)
        n = _norm(_cross(_cross(d, ref), d))
        bn = _cross(d, n)
        m.face(list(reversed(_ring(a, n, bn, radius, sides))), mat)
        m.face(_ring(b, n, bn, radius, sides), mat)


def catmull_rom(ctrl, samples: int) -> list[tuple[float, float, float]]:
    """`samples` points along a uniform Catmull-Rom spline through the control points (ends
    repeated), evenly spread in the spline parameter: a fixed point count per cable keeps its
    triangle count fixed, whatever the route."""
    p = [ctrl[0]] + list(ctrl) + [ctrl[-1]]
    nseg = len(ctrl) - 1
    out = []
    for i in range(samples):
        t = i / (samples - 1) * nseg
        s = min(nseg - 1, int(t))
        u = t - s
        p0, p1, p2, p3 = p[s], p[s + 1], p[s + 2], p[s + 3]
        u2, u3 = u * u, u * u * u
        out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * u + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * u2
                                + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * u3) for k in range(3)))
    return out


# ---------------------------------------------------------------- stroke font (labels by hand)

# Polylines on a 4 x 6 grid (x right, y up). Drawn as flat strips, they read as marker or print at
# the sizes a label has in the frame; the jitter of hand_text() makes the "by hand" version. Own
# glyphs, no font file: the triangle count stays countable in pure Python.
GLYPHS = {
    "0": [[(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)], [(0.5, 1), (3.5, 5)]],
    "1": [[(1, 5), (2, 6), (2, 0)], [(1, 0), (3, 0)]],
    "2": [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (0, 0), (4, 0)]],
    "3": [[(0, 6), (4, 6), (2, 3.6), (3.5, 3), (4, 1.5), (3, 0), (0, 0)]],
    "4": [[(3, 0), (3, 6), (0, 2), (4, 2)]],
    "5": [[(4, 6), (0, 6), (0, 3.5), (3, 3.5), (4, 2.5), (4, 1), (3, 0), (0, 0)]],
    "6": [[(4, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2.5), (3, 3.5), (0, 3.5)]],
    "7": [[(0, 6), (4, 6), (1.5, 0)]],
    "8": [[(1, 3.2), (0, 4.3), (0, 5.3), (1, 6), (3, 6), (4, 5.3), (4, 4.3), (3, 3.2), (1, 3.2), (0, 2.2), (0, 0.8),
           (1, 0), (3, 0), (4, 0.8), (4, 2.2), (3, 3.2)]],
    "9": [[(0, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 3.5), (1, 2.5), (4, 2.5)]],
    "A": [[(0, 0), (2, 6), (4, 0)], [(0.7, 2), (3.3, 2)]],
    "B": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3.2), (0, 3.2)], [(3, 3.2), (4, 2.2), (4, 1), (3, 0), (0, 0)]],
    "C": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1)]],
    "D": [[(0, 0), (0, 6), (2.5, 6), (4, 4.5), (4, 1.5), (2.5, 0), (0, 0)]],
    "E": [[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3), (3, 3)]],
    "F": [[(4, 6), (0, 6), (0, 0)], [(0, 3), (3, 3)]],
    "G": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 3), (2, 3)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(1, 6), (3, 6)], [(2, 6), (2, 0)], [(1, 0), (3, 0)]],
    "J": [[(4, 6), (4, 1), (3, 0), (1, 0), (0, 1)]],
    "K": [[(0, 0), (0, 6)], [(4, 6), (0, 2.5)], [(1.3, 3.5), (4, 0)]],
    "L": [[(0, 6), (0, 0), (4, 0)]],
    "M": [[(0, 0), (0, 6), (2, 3), (4, 6), (4, 0)]],
    "N": [[(0, 0), (0, 6), (4, 0), (4, 6)]],
    "O": [[(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)]],
    "P": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)]],
    "R": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(2, 3), (4, 0)]],
    "S": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 4), (1, 3), (3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    "T": [[(0, 6), (4, 6)], [(2, 6), (2, 0)]],
    "U": [[(0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6)]],
    "V": [[(0, 6), (2, 0), (4, 6)]],
    "W": [[(0, 6), (1, 0), (2, 4), (3, 0), (4, 6)]],
    "X": [[(0, 0), (4, 6)], [(0, 6), (4, 0)]],
    "Y": [[(0, 6), (2, 3), (4, 6)], [(2, 3), (2, 0)]],
    "Z": [[(0, 6), (4, 6), (0, 0), (4, 0)]],
    "Ã": [[(0, 0), (2, 6), (4, 0)], [(0.7, 2), (3.3, 2)], [(0.6, 7.2), (1.4, 7.8), (2.6, 7.2), (3.4, 7.8)]],
    "-": [[(0.5, 3), (3.5, 3)]],
    "/": [[(0, 0), (4, 6)]],
    "?": [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (2, 2.5), (2, 1.4)], [(2, 0.5), (2, 0)]],
    "!": [[(2, 6), (2, 1.4)], [(2, 0.5), (2, 0)]],
    ".": [[(2, 0), (2, 0.5)]],
    " ": [],
}


def glyph_segments(text: str) -> int:
    return sum(len(s) - 1 for ch in text for s in GLYPHS[ch])


def text_strokes(m: Mesh, text: str, origin, u_axis, v_axis, height: float, mat: str, rng=None,
                 weight: float = 0.11) -> float:
    """Draws `text` on the plane through `origin` (bottom-left of the first glyph) spanned by u (right)
    and v (up); one quad per stroke segment (2 triangles). With `rng` the hand wobbles: per glyph
    a little rotation, size and baseline drift, per point a small jitter (marker on tape). Returns
    the width drawn, in metres."""
    s = height / 6.0
    thick = height * weight
    x = 0.0
    drift = 0.0
    nrm = _norm(_cross(u_axis, v_axis))
    for ch in text:
        g = GLYPHS[ch]
        rot = math.radians(rng.uniform(-5, 5)) if rng else 0.0
        sc = rng.uniform(0.92, 1.08) if rng else 1.0
        if rng:
            drift += rng.uniform(-0.25, 0.25)
        cr, sr = math.cos(rot), math.sin(rot)
        for stroke in g:
            pts2 = []
            for gx, gy in stroke:
                jx = rng.uniform(-0.12, 0.12) if rng else 0.0
                jy = rng.uniform(-0.12, 0.12) if rng else 0.0
                lx, ly = (gx - 2) * sc + jx, (gy - 3) * sc + jy
                pts2.append((x + 2 + lx * cr - ly * sr, 3 + drift + lx * sr + ly * cr))
            for (ax, ay), (bx, by) in zip(pts2, pts2[1:]):
                dx, dy = bx - ax, by - ay
                ln = math.hypot(dx, dy) or 1.0
                # each strip runs half a stroke past both ends so the joints close
                ex, ey = dx / ln * thick / (2 * s), dy / ln * thick / (2 * s)
                px, py = -dy / ln * thick / (2 * s), dx / ln * thick / (2 * s)
                quad = [(ax - ex - px, ay - ey - py), (bx + ex - px, by + ey - py),
                        (bx + ex + px, by + ey + py), (ax - ex + px, ay - ey + py)]
                pts3 = [_add(origin, _add(_mul(u_axis, qx * s), _mul(v_axis, qy * s))) for qx, qy in quad]
                if _dot(_cross(_sub(pts3[1], pts3[0]), _sub(pts3[2], pts3[0])), nrm) < 0:
                    pts3.reverse()
                m.face(pts3, mat)
        x += 5.2 if ch != " " else 3.5
    return x * s


# ---------------------------------------------------------------- LEDs

LED_CHANNELS = ("steady", "act-0", "act-1", "act-2", "act-3", "alarm")
# Activity LEDs hold each state LED_MIN_HOLD..LED_MAX_HOLD frames. With holds of at least 6 frames
# any 30 frames (one second at 30 fps) hold at most 5 changes, 2.5 flashes: under the 3 flashes per
# second of scene3d.lint.flash even for an LED that filled the whole frame. The alarm LED blinks at
# 1 Hz. test_equipment feeds every channel to the FlashDetector as a full frame.
LED_MIN_HOLD = 6
LED_MAX_HOLD = (14, 30)          # longest off, longest on (a busy port is on more than off)
ALARM_HALF_PERIOD = 15
GREEN, AMBER, BLUE, WHITE = (0.15, 1.0, 0.2), (1.0, 0.45, 0.02), (0.1, 0.35, 1.0), (0.85, 0.9, 1.0)


def led_levels(channel: str, frames: int, seed: int, room_id: str, black=()) -> list[float]:
    """0/1 level of an LED channel on every frame of a room (0 on blackout frames)."""
    if channel == "steady":
        out = [1.0] * frames
    elif channel == "alarm":
        out = [1.0 if (k // ALARM_HALF_PERIOD) % 2 == 0 else 0.0 for k in range(frames)]
    else:
        rng = plan.seeded("led", channel, seed, room_id)
        out = []
        on = rng.random() < 0.6
        while len(out) < frames:
            hold = rng.randint(LED_MIN_HOLD, LED_MAX_HOLD[1 if on else 0])
            out.extend([1.0 if on else 0.0] * hold)
            on = not on
        out = out[:frames]
    for k in black:
        if 0 <= k < frames:
            out[k] = 0.0
    return out


def _activity(rng) -> str:
    return rng.choice(("act-0", "act-1", "act-2", "act-3", "act-0", "steady"))


# ---------------------------------------------------------------- the equipment

# 42U of 44.45 mm = 1.8669 m between the plinth and the top panel (test_equipment keeps them apart)
RACK = {"width": 0.6, "depth": 0.8, "height": 2.0, "plinth": 0.1, "units": 42, "top": 0.033}
RAIL_SETBACK = 0.12               # front rails behind the door plane


def rack_ear_y() -> float:
    """y of the equipment ears in the rack's local frame (just in front of the front rails)."""
    return -RACK["depth"] / 2 + RAIL_SETBACK - 0.002


def rack_slot_offset(child_size, slot: int) -> tuple[float, float, float]:
    """Document-axes offset (x, y up, z towards the camera) from the rack's origin to the origin of a
    rack-mount child whose bottom U is `slot` (1 = lowest): the child's ears on the rack's ears plane."""
    y_bl = rack_ear_y() + child_size[1] / 2
    return (0.0, RACK["plinth"] + (slot - 1) * U, -y_bl)


def rack(key, door_open: bool) -> Mesh:
    rng = plan.seeded("rack", *key)
    m = Mesh()
    W, D, H = RACK["width"], RACK["depth"], RACK["height"]
    hw, hd = W / 2, D / 2
    pl, top = RACK["plinth"], RACK["top"]
    inner_h = H - pl - top
    zc = pl + inner_h / 2
    box(m, (0, 0, pl / 2), (W - 0.01, D - 0.01, pl), "rack-paint", skip=("bottom",))
    box(m, (0, 0, H - top / 2), (W, D, top), "rack-paint", skip=("bottom",))
    for sx in (-1, 1):
        box(m, (sx * (hw - 0.008), 0.01, zc), (0.016, D - 0.04, inner_h), "rack-paint")
        box(m, (sx * (hw - 0.02), -hd + 0.02, zc), (0.04, 0.04, inner_h), "rack-paint")
    box(m, (0, hd - 0.01, zc), (W - 0.032, 0.02, inner_h), "rack-inner", skip=("back",))
    # 19 in rails (front and back) and the strip that carries the U numbers
    yr = -hd + RAIL_SETBACK
    rail_h = RACK["units"] * U
    for sx in (-1, 1):
        x0 = sx * 0.2329
        m.face(*_rail_face(x0, yr, pl, rail_h))
        box(m, (sx * 0.2409, yr + 0.015, pl + rail_h / 2), (0.002, 0.03, rail_h), "rail", skip=("front", "back"))
        box(m, (sx * 0.258, yr + 0.001, pl + rail_h / 2), (0.034, 0.002, rail_h), "rack-paint", skip=("back",))
        box(m, (x0, yr + 0.6, pl + rail_h / 2), (0.016, 0.002, rail_h), "rail", skip=("back",))
    for u in range(1, RACK["units"] + 1):
        label = str(u)
        hgt = 0.0055
        width = len(label) * 5.2 * hgt / 6
        text_strokes(m, label, (-0.258 - width / 2, yr - 0.0005, pl + (u - 0.5) * U - hgt / 2),
                     (1, 0, 0), (0, 0, 1), hgt, "print")
    # front door (perforated), hinged on the right; open: swung 105 degrees towards the camera
    door = Mesh()
    dz0, dz1 = pl + 0.005, H - top - 0.005
    dy = -hd - 0.012
    fw = 0.035
    for x0, x1 in ((-hw, -hw + fw), (hw - fw, hw)):
        box(door, ((x0 + x1) / 2, dy, (dz0 + dz1) / 2), (x1 - x0, 0.02, dz1 - dz0), "rack-paint")
    for z0, z1 in ((dz0, dz0 + fw), (dz1 - fw, dz1)):
        box(door, (0, dy, (z0 + z1) / 2), (W - 2 * fw, 0.02, z1 - z0), "rack-paint")
    box(door, (0, dy + 0.004, (dz0 + dz1) / 2), (W - 2 * fw, 0.002, dz1 - dz0 - 2 * fw), "perforated",
        skip=("left", "right", "top", "bottom"))
    box(door, (-hw + 0.018, dy - 0.02, 1.05), (0.016, 0.02, 0.16), "plastic-black")       # handle
    cylinder(door, (-hw + 0.018, dy - 0.031, 1.16), 0.007, 0.004, "chrome", axis="y", sides=8)
    hinge = (hw, dy, 0.0)
    m.extend(door, (lambda p: rot_z(p, 105.0, hinge)) if door_open else None)
    # hand label on the top frame and on the left side panel (fictitious, no brand)
    _tape_label(m, rng.choice(("NÃO DESLIGAR", "NÃO MEXER", "RACK 01")), (0.0, -hd - 0.0005, H - top / 2), "front",
                0.016, rng)
    _tape_label(m, rng.choice(("RACK 01", "TI - SALA 2", "SALA 2")), (-hw - 0.0005, -0.1, 1.55), "left", 0.028, rng)
    # what ends up on top of a rack: a coiled spare cord and a small box
    coil = []
    cx, cy = rng.uniform(-0.1, 0.1), rng.uniform(0.0, 0.2)
    for i in range(40):
        a = i / 39 * 2.6 * 2 * math.pi
        rr = 0.11 + 0.012 * math.sin(a * 1.7)
        coil.append((cx + rr * math.cos(a), cy + rr * math.sin(a), H + 0.004 + i * 0.0003))
    tube(m, coil, 0.003, rng.choice(("cable-yellow", "cable-blue", "cable-grey")))
    box(m, (rng.uniform(-0.12, 0.12), rng.uniform(-0.25, -0.15), H + 0.06), (0.22, 0.16, 0.12), "cardboard",
        skip=("bottom",))
    return m


def _rail_face(x0, yr, z0, h):
    """Front flange of a rail with explicit UVs (u across the 15.9 mm flange, v = metres up from U1)
    so the shader punches the square holes at the rack-unit pitch."""
    w = 0.0159
    pts = [(x0 - w / 2, yr, z0), (x0 + w / 2, yr, z0), (x0 + w / 2, yr, z0 + h), (x0 - w / 2, yr, z0 + h)]
    return pts, "rail-front", [(0.0, 0.0), (1.0, 0.0), (1.0, h), (0.0, h)]


def _tape_label(m: Mesh, text: str, center, facing: str, height: float, rng) -> None:
    """A strip of masking tape with marker writing (the handwritten labels of a messy room)."""
    width = len(text) * 5.2 * height / 6 + height * 0.8
    tape_h = height * 1.7
    rect(m, center, width, tape_h, "tape", facing)
    off = 0.0004
    if facing == "front":
        origin, u, v = (center[0] - width / 2 + height * 0.4, center[1] - off, center[2] - height / 2), (1, 0, 0), (0, 0, 1)
    elif facing == "left":
        origin, u, v = (center[0] - off, center[1] + width / 2 - height * 0.4, center[2] - height / 2), (0, -1, 0), (0, 0, 1)
    else:
        origin, u, v = (center[0] + off, center[1] - width / 2 + height * 0.4, center[2] - height / 2), (0, 1, 0), (0, 0, 1)
    text_strokes(m, text, origin, u, v, height, rng.choice(("ink", "ink", "ink-red")), rng, weight=0.13)


def _plate(m: Mesh, d: float, h: float, mat: str) -> float:
    """Front plate (ears included) of a rack-mount unit; returns the y of its front face."""
    y = -d / 2
    box(m, (0, y + 0.002, h / 2), (EAR_WIDTH, 0.004, h - 0.0008), mat, skip=("back",))
    return y - 0.0003


def _body(m: Mesh, d: float, h: float, mat: str) -> None:
    box(m, (0, 0.0025, h / 2), (0.44, d - 0.005, h - 0.002), mat, skip=("front",))


def _ears(m: Mesh, yf: float, h: float, handles: bool) -> None:
    if handles:
        for sx in (-1, 1):
            box(m, (sx * 0.226, yf - 0.009, h / 2), (0.01, 0.018, h * 0.62), "chrome", skip=("back",))


def server(key, units: int) -> Mesh:
    rng = plan.seeded("server", units, *key)
    m = Mesh()
    d, h = (0.70, U) if units == 1 else (0.72, 2 * U)
    _body(m, d, h, "body-grey")
    yf = _plate(m, d, h, "bezel-dark")
    _ears(m, yf, h, True)
    fault = rng.random() < 0.35            # the room where everything breaks: an amber fault LED
    if units == 1:
        bay_list = [(-0.1625 + i * 0.0825, h / 2, 0.075, 0.028) for i in range(4)]
        rect(m, (0.155, yf, h / 2), 0.06, h * 0.7, "vent")
    else:
        bay_list = [(-0.205 + i * 0.0205 + 0.009, h / 2, 0.018, 0.074) for i in range(8)]
        rect(m, (0.05, yf, h / 2), 0.17, h * 0.78, "vent")
    for i, (x, z, bw, bh) in enumerate(bay_list):
        rect(m, (x, yf - 0.0004, z), bw, bh, "caddy")
        if units == 1:
            rect(m, (x - bw * 0.15, yf - 0.0008, z), bw * 0.55, bh * 0.25, "plastic-black")
            led(m, (x + bw * 0.38, yf - 0.001, z + bh * 0.2), 0.003, 0.002, _activity(rng), GREEN)
            led(m, (x + bw * 0.38, yf - 0.001, z - bh * 0.2), 0.003, 0.002,
                "alarm" if fault and i == 1 else "steady", AMBER if fault and i == 1 else GREEN)
        else:
            rect(m, (x, yf - 0.0008, z - bh * 0.15), bw * 0.55, bh * 0.5, "plastic-black")
            led(m, (x - bw * 0.2, yf - 0.001, z + bh * 0.42), 0.0025, 0.002, _activity(rng), GREEN)
            led(m, (x + bw * 0.2, yf - 0.001, z + bh * 0.42), 0.0025, 0.002,
                "alarm" if fault and i == 5 else "steady", AMBER if fault and i == 5 else BLUE)
    # control panel: power button with its LED, an ID LED, a white asset sticker with a hand code
    px = 0.205
    cylinder(m, (px, yf - 0.002, h * 0.55), 0.004, 0.004, "plastic-black", axis="y", sides=8)
    led(m, (px, yf - 0.0045, h * 0.55), 0.002, 0.002, "steady", GREEN)
    led(m, (px, yf - 0.001, h * 0.22), 0.002, 0.0015, "steady", BLUE if rng.random() < 0.5 else GREEN)
    if units == 2:
        rect(m, (0.17, yf - 0.0005, h * 0.75), 0.03, 0.012, "label")
        text_strokes(m, f"SRV{rng.randint(1, 9)}", (0.157, yf - 0.0009, h * 0.75 - 0.004), (1, 0, 0), (0, 0, 1),
                     0.008, "ink", rng, weight=0.13)
    return m


def port_grid(kind: str) -> list[tuple[float, float]]:
    """(x, z) of the front ports of a unit, in its local frame (shared with the cabling)."""
    if kind == "patch-panel-24":
        return [(-0.1925 + i * 0.0158 + (0.012 if i >= 12 else 0.0), 0.019) for i in range(24)]
    if kind in ("switch-24", "switch-48"):
        n = 24 if kind == "switch-24" else 48
        cols = n // 2
        out = []
        for c in range(cols):
            x = -0.175 + c * 0.0142 + (c // 6) * 0.006
            out.append((x, 0.029))
            out.append((x, 0.0135))
        return out
    return []


def used_ports(kind: str, key) -> list[int]:
    """Which ports have a cord (the same answer for the unit's LEDs and the rack cabling)."""
    n = len(port_grid(kind))
    rng = plan.seeded("ports", kind, *key)
    share = rng.uniform(0.55, 0.85)
    return [i for i in range(n) if rng.random() < share]


def patch_panel(key) -> Mesh:
    rng = plan.seeded("patch", *key)
    m = Mesh()
    d, h = 0.12, U
    _body(m, d, h, "rack-inner")
    yf = _plate(m, d, h, "bezel-dark")
    for i, (x, z) in enumerate(port_grid("patch-panel-24")):
        rect(m, (x, yf - 0.0003, z), 0.0117, 0.0085, "port")
        rect(m, (x, yf - 0.0005, z + 0.0035), 0.009, 0.0012, "port-shield")
        label = str(i + 1)
        hgt = 0.0035
        text_strokes(m, label, (x - len(label) * 5.2 * hgt / 12, yf - 0.0006, z + 0.0075), (1, 0, 0), (0, 0, 1),
                     hgt, "print")
    # the white strip under the ports, with a few hand codes
    rect(m, (0.0, yf - 0.0004, 0.0062), 0.39, 0.0045, "label")
    for k in range(4):
        x = -0.18 + k * 0.1 + rng.uniform(0, 0.03)
        code = rng.choice(("A", "B", "S", "T")) + str(rng.randint(1, 30))
        text_strokes(m, code, (x, yf - 0.0007, 0.0047), (1, 0, 0), (0, 0, 1), 0.0032, "ink", rng, weight=0.14)
    return m


def switch(key, ports: int) -> Mesh:
    rng = plan.seeded("switch", ports, *key)
    kind = f"switch-{ports}"
    m = Mesh()
    d, h = 0.30, U
    _body(m, d, h, "body-grey")
    yf = _plate(m, d, h, "bezel-grey")
    used = set(used_ports(kind, key))
    for i, (x, z) in enumerate(port_grid(kind)):
        rect(m, (x, yf - 0.0003, z), 0.0115, 0.0085, "port")
        up = z > 0.02
        lz = z + (0.0058 if up else -0.0058)
        if i in used:
            led(m, (x - 0.004, yf - 0.0006, lz), 0.0028, 0.0018, _activity(rng), GREEN if rng.random() < 0.85 else AMBER)
        else:
            rect(m, (x - 0.004, yf - 0.0006, lz), 0.0028, 0.0018, "led-off")
    for k in range(4):                     # SFP cages, the last two with their LEDs
        x = 0.155 + (k % 2) * 0.016
        z = 0.029 if k < 2 else 0.0135
        rect(m, (x, yf - 0.0003, z), 0.0138, 0.0095, "port-shield")
        rect(m, (x, yf - 0.0005, z), 0.011, 0.006, "port")
        if k >= 2:
            led(m, (x + 0.009, yf - 0.0006, z), 0.002, 0.002, _activity(rng), GREEN)
    for j, ch in enumerate(("steady", "steady", "act-2")):      # system, fan, uplink
        led(m, (-0.205, yf - 0.0006, 0.03 - j * 0.0075), 0.0025, 0.0025, ch, GREEN)
    rect(m, (-0.195, yf - 0.0004, 0.006), 0.012, 0.004, "port")                # console port
    return m


def cable_manager(key) -> Mesh:
    m = Mesh()
    d, h = 0.09, U
    yf = _plate(m, d, h, "plastic-black")
    for k in range(6):
        x = -0.19 + k * 0.076
        box(m, (x, yf - 0.035, h / 2), (0.012, 0.07, h * 0.78), "plastic-black", skip=("back",))
        box(m, (x, yf - 0.068, h / 2), (0.03, 0.006, h * 0.78), "plastic-black", skip=("back",))
    return m


def ups_rack(key) -> Mesh:
    rng = plan.seeded("ups", *key)
    m = Mesh()
    d, h = 0.55, 2 * U
    _body(m, d, h, "body-grey")
    yf = _plate(m, d, h, "plastic-black")
    _ears(m, yf, h, True)
    box(m, (0.0, yf - 0.006, h / 2), (0.38, 0.012, h * 0.86), "bezel-dark", skip=("back",))
    yp = yf - 0.0125
    rect(m, (-0.09, yp, h * 0.6), 0.062, 0.024, "lcd", uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    for k in range(4):
        box(m, (-0.035 + k * 0.016, yp - 0.002, h * 0.6), (0.01, 0.004, 0.007), "bezel-grey", skip=("back",))
    led(m, (0.06, yp - 0.0005, h * 0.66), 0.004, 0.003, "steady", GREEN)
    led(m, (0.075, yp - 0.0005, h * 0.66), 0.004, 0.003, "steady" if rng.random() < 0.5 else "act-1", AMBER)
    led(m, (0.09, yp - 0.0005, h * 0.66), 0.004, 0.003, "alarm", AMBER)
    rect(m, (0.0, yp, h * 0.18), 0.34, 0.012, "vent")
    return m


def ups_tower(key) -> Mesh:
    rng = plan.seeded("ups-tower", *key)
    m = Mesh()
    w, d, h = 0.19, 0.42, 0.33
    box(m, (0, 0, h / 2 + 0.008), (w, d, h - 0.016), "plastic-black", skip=("bottom",))
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(m, (sx * (w / 2 - 0.02), sy * (d / 2 - 0.03), 0.004), (0.03, 0.04, 0.008), "rubber", skip=("bottom",))
    yf = -d / 2 - 0.0005
    rect(m, (0, yf, h * 0.72), 0.07, 0.035, "lcd", uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    cylinder(m, (0, yf - 0.002, h * 0.5), 0.011, 0.004, "bezel-grey", axis="y", sides=12)
    led(m, (-0.025, yf - 0.001, h * 0.6), 0.004, 0.004, "steady", GREEN)
    led(m, (0.025, yf - 0.001, h * 0.6), 0.004, 0.004, "alarm" if rng.random() < 0.6 else "steady", AMBER)
    rect(m, (0, yf, h * 0.2), 0.14, 0.05, "vent")
    rect(m, (0, 0.05, h + 0.0005), 0.15, 0.2, "vent", "top")
    rect(m, (0.04, yf - 0.0006, h * 0.9), 0.05, 0.016, "tape")
    text_strokes(m, rng.choice(("UPS 2", "NB-02", "TI")), (0.02, yf - 0.001, h * 0.9 - 0.005), (1, 0, 0), (0, 0, 1),
                 0.01, "ink", rng, weight=0.13)
    return m


# -------- cords

CORD_SAMPLES = 18
CORD_SIDES = 6
CORD_RADIUS = 0.0028
MAX_CORDS = 48
MAX_LOOSE = 4
MAX_FLOOR = 3
FLOOR_SAMPLES = 40
CORD_COLORS = ("cable-blue", "cable-blue", "cable-blue", "cable-blue", "cable-grey", "cable-grey", "cable-yellow",
               "cable-red", "cable-green", "cable-white", "cable-orange")


def _plug(m: Mesh, p, axis: str, mat_boot: str) -> None:
    """RJ45 plug and its boot, lying along `axis` (y: out of a port; z: hanging)."""
    if axis == "y":
        box(m, (p[0], p[1] - 0.006, p[2]), (0.0115, 0.012, 0.0082), "plug-clear")
        box(m, (p[0], p[1] - 0.019, p[2]), (0.0095, 0.014, 0.0072), mat_boot)
    else:
        box(m, (p[0], p[1], p[2] - 0.006), (0.0115, 0.0082, 0.012), "plug-clear")
        box(m, (p[0], p[1], p[2] + 0.007), (0.0095, 0.0072, 0.014), mat_boot)


def _plug_flat(m: Mesh, pts, mat_boot: str) -> None:
    """The RJ45 plug at the free end of a cord lying on the floor, along the cord's last stretch."""
    p, q = pts[-1], pts[-2]
    ang = math.degrees(math.atan2(p[1] - q[1], p[0] - q[0]))
    part = Mesh()
    box(part, (0.006, 0.0, 0.0041), (0.012, 0.0115, 0.0082), "plug-clear", skip=("bottom",))
    box(part, (-0.007, 0.0, 0.0036), (0.014, 0.0095, 0.0072), mat_boot, skip=("bottom",))
    m.extend(part, lambda v: _add(rot_z(v, ang), (p[0], p[1], 0.0)))


def _flag(m: Mesh, p, rng) -> None:
    """A hand-written cable label wrapped on the cord near the plug (fictitious codes)."""
    box(m, (p[0], p[1], p[2] + 0.011), (0.022, 0.0008, 0.011), "label")
    code = rng.choice(("A", "B", "C", "S", "V", "P")) + str(rng.randint(1, 48))
    text_strokes(m, code[:3], (p[0] - 0.009, p[1] - 0.0006, p[2] + 0.0075), (1, 0, 0), (0, 0, 1), 0.0065, "ink", rng,
                 weight=0.14)


def rack_cabling(key, children: list[tuple[str, int, tuple]], door_open: bool) -> Mesh:
    """Patch cords of a rack (the `cabos-rack` prop), from the units the document mounts in it:
    `children` is [(kind, bottom slot, key of the child)]. Each used patch-panel port is wired to a
    used switch port, the cord dropping in a loop in front of the units (spaghetti); the left-over
    ends hang loose with their plug; with the door open a few cords spill out of the rack's foot to
    the floor in front of it. Some cords carry a hand-written flag."""
    rng = plan.seeded("cabling", *key)
    m = Mesh()
    ear = rack_ear_y()

    def ports_of(kind, slot, ck):
        base_z = RACK["plinth"] + (slot - 1) * U
        grid = port_grid(kind)
        return [(grid[i][0], ear - 0.0006, base_z + grid[i][1]) for i in used_ports(kind, ck)]

    panels = [p for kind, slot, ck in children if kind == "patch-panel-24" for p in ports_of(kind, slot, ck)]
    switches = [p for kind, slot, ck in children if kind.startswith("switch-") for p in ports_of(kind, slot, ck)]
    rng.shuffle(switches)
    cords = 0
    for a in panels:
        if cords >= MAX_CORDS or not switches:
            break
        b = min(switches, key=lambda q: abs(q[0] - a[0]) + abs(q[2] - a[2]) * 0.5 + rng.uniform(0, 0.08))
        switches.remove(b)
        low = min(a[2], b[2])
        r = rng.random()
        # most cords droop a little; some hang in a long loop (the mess of the room)
        sag = rng.uniform(0.01, 0.06) if r < 0.65 else rng.uniform(0.07, 0.15) if r < 0.93 else rng.uniform(0.18, 0.3)
        bulge = rng.uniform(0.025, 0.07)
        if rng.random() < 0.4:
            # through the side channel, by the rails (an attempt at order)
            side = 1 if a[0] + b[0] > 0 else -1
            mid = [(side * rng.uniform(0.2, 0.235), ear - bulge, (a[2] + b[2]) / 2 - sag * 0.5)]
        else:
            mid = [((a[0] + b[0]) / 2 + rng.uniform(-0.05, 0.05), ear - bulge, max(0.12, low - sag))]
        ctrl = [a, (a[0], a[1] - 0.03, a[2]), *mid, (b[0], b[1] - 0.03, b[2]), b]
        col = rng.choice(CORD_COLORS)
        tube(m, catmull_rom(ctrl, CORD_SAMPLES), CORD_RADIUS, col, CORD_SIDES)
        _plug(m, a, "y", col)
        _plug(m, b, "y", col)
        if rng.random() < 0.3:
            _flag(m, (a[0], a[1] - 0.028, a[2]), rng)
        cords += 1
    # loose ends: unplugged at one side, hanging
    rest = [p for p in panels[cords:]] + switches
    rng.shuffle(rest)
    for a in rest[:MAX_LOOSE]:
        drop = rng.uniform(0.15, 0.45)
        end = (a[0] + rng.uniform(-0.05, 0.05), ear - rng.uniform(0.04, 0.1), max(0.13, a[2] - drop))
        ctrl = [a, (a[0], a[1] - 0.03, a[2]), ((a[0] + end[0]) / 2, ear - 0.07, (a[2] + end[2]) / 2 + 0.03), end]
        col = rng.choice(CORD_COLORS)
        tube(m, catmull_rom(ctrl, CORD_SAMPLES), CORD_RADIUS, col, CORD_SIDES)
        _plug(m, a, "y", col)
        _plug(m, end, "z", col)
    if door_open:
        # uplinks out of the rack's foot onto the floor in front of it
        for k in range(MAX_FLOOR):
            x0 = 0.22 - k * 0.025
            far = (rng.uniform(-0.7, -0.3), -RACK["depth"] / 2 - rng.uniform(0.35, 0.7))
            ctrl = [(x0, ear + 0.05, 1.0 - k * 0.1), (0.26, ear + 0.02, 0.6), (0.24 - k * 0.02, ear - 0.02, RACK["plinth"] + 0.02),
                    (0.2 - k * 0.03, -RACK["depth"] / 2 - 0.05, CORD_RADIUS * (1 + k)),
                    ((0.2 + far[0]) / 2, (far[1] - 0.4) / 2 + rng.uniform(-0.1, 0.1), CORD_RADIUS * (1 + k)),
                    (far[0], far[1], CORD_RADIUS * (1 + k))]
            col = rng.choice(CORD_COLORS)
            pts = catmull_rom(ctrl, FLOOR_SAMPLES)
            tube(m, pts, CORD_RADIUS, col, CORD_SIDES)
            _plug_flat(m, pts, col)
    return m


def floor_cables(key) -> Mesh:
    """A bundle of loose network cables on the floor (the `cabos-chao` prop): 6 cables snaking along
    local x over the 1.8 m of the prop, a few crossing, one ending in a loose coil, two velcro ties."""
    rng = plan.seeded("floor-cables", *key)
    m = Mesh()
    r = 0.0032
    for i in range(6):
        y0 = rng.uniform(-0.06, 0.06)
        ctrl = []
        for k in range(6):
            x = -0.9 + k * 0.36
            y = y0 + math.sin(k * 1.3 + i) * rng.uniform(0.03, 0.12) + (0.15 * i / 5 - 0.07) * (k / 5)
            ctrl.append((x, y, r * (1 + 0.85 * (i % 3))))
        col = CORD_COLORS[(i * 4 + rng.randint(0, 3)) % len(CORD_COLORS)]
        pts = catmull_rom(ctrl, FLOOR_SAMPLES)
        tube(m, pts, r, col, CORD_SIDES)
        _plug_flat(m, pts, col)                      # one end with its plug, the other cut

    coil = []
    for i in range(36):
        a = i / 35 * 2.2 * 2 * math.pi
        rr = 0.13 + 0.015 * math.sin(a * 2.3)
        coil.append((0.75 + rr * math.cos(a), 0.12 + rr * math.sin(a) * 0.8, r + 0.0015 * (i // 14)))
    tube(m, coil, r, "cable-grey", CORD_SIDES)
    for x in (-0.35, 0.25):
        box(m, (x, 0.0, 0.012), (0.025, 0.06, 0.02), "plastic-black", skip=("bottom",))
    return m


def crash_cart(key) -> Mesh:
    """Trolley with a monitor (fictitious terminal on screen), keyboard, mouse and a coiled cord."""
    rng = plan.seeded("cart", *key)
    m = Mesh()
    w, d = 0.6, 0.45
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(m, (sx * (w / 2 - 0.02), sy * (d / 2 - 0.02), 0.47), (0.025, 0.025, 0.86), "cart-metal")
            cylinder(m, (sx * (w / 2 - 0.02), sy * (d / 2 - 0.02), 0.035), 0.035, 0.022, "caster", axis="x", sides=10)
    for z in (0.18, 0.86):
        box(m, (0, 0, z), (w, d, 0.02), "cart-metal")
    cylinder(m, (0, d / 2 - 0.02, 0.98), 0.012, w - 0.04, "chrome", axis="x", sides=8, caps=False)
    for sx in (-1, 1):
        box(m, (sx * (w / 2 - 0.02), d / 2 - 0.02, 0.93), (0.02, 0.02, 0.12), "cart-metal", skip=("bottom",))
    top = 0.87
    # keyboard: base and 4 rows of keys, then a space bar
    kx, ky = -0.02, -0.12
    box(m, (kx, ky, top + 0.008), (0.42, 0.14, 0.016), "plastic-black", skip=("bottom",))
    for row in range(4):
        for c in range(15):
            box(m, (kx - 0.196 + c * 0.028, ky - 0.045 + row * 0.027, top + 0.02), (0.022, 0.021, 0.008), "keys",
                skip=("bottom",))
    box(m, (kx, ky - 0.045 - 0.027, top + 0.02), (0.15, 0.021, 0.008), "keys", skip=("bottom",))
    box(m, (0.24, -0.12, top + 0.013), (0.06, 0.1, 0.026), "plastic-black", skip=("bottom",))       # mouse
    # monitor
    box(m, (0, 0.08, top + 0.006), (0.22, 0.17, 0.012), "plastic-black", skip=("bottom",))
    box(m, (0, 0.1, top + 0.14), (0.05, 0.03, 0.26), "plastic-black", skip=("bottom",))
    mw, mh, mz = 0.56, 0.34, top + 0.33
    box(m, (0, 0.07, mz), (mw, 0.035, mh), "plastic-black")
    rect(m, (0, 0.0515, mz + 0.008), mw - 0.024, mh - 0.04, "screen", uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    led(m, (mw / 2 - 0.03, 0.0515, mz - mh / 2 + 0.008), 0.004, 0.002, "steady", WHITE)
    # lower shelf: a coiled cord and a few loose sheets
    coil = []
    for i in range(30):
        a = i / 29 * 2.4 * 2 * math.pi
        coil.append((0.12 + 0.1 * math.cos(a), 0.05 + 0.08 * math.sin(a), 0.195 + 0.0005 * i))
    tube(m, coil, 0.003, rng.choice(("cable-yellow", "cable-blue")))
    for k in range(3):
        a = rng.uniform(-15, 15)
        c = (-0.14 + rng.uniform(-0.03, 0.03), rng.uniform(-0.05, 0.05), 0.1905 + k * 0.0008)
        pts = [rot_z((c[0] + dx, c[1] + dy, c[2]), a, c) for dx, dy in ((-0.105, -0.148), (0.105, -0.148), (0.105, 0.148), (-0.105, 0.148))]
        m.face(pts, "label")
    return m


def open_box(key) -> Mesh:
    """Cardboard box with the flaps open and cords and sheets inside (the half-unpacked delivery)."""
    rng = plan.seeded("open-box", *key)
    m = Mesh()
    w, d, h, t = 0.45, 0.35, 0.3, 0.004
    box(m, (0, 0, t / 2), (w, d, t), "cardboard", skip=("bottom",))
    box(m, (0, -d / 2 + t / 2, h / 2), (w, t, h), "cardboard")
    box(m, (0, d / 2 - t / 2, h / 2), (w, t, h), "cardboard")
    box(m, (-w / 2 + t / 2, 0, h / 2), (t, d, h), "cardboard")
    box(m, (w / 2 - t / 2, 0, h / 2), (t, d, h), "cardboard")
    flaps = [((0, -d / 2, h), (w, d / 2), "x", -1), ((0, d / 2, h), (w, d / 2), "x", 1),
             ((-w / 2, 0, h), (d, w / 2), "y", -1), ((w / 2, 0, h), (d, w / 2), "y", 1)]
    for (cx, cy, cz), (length, depth), along, side in flaps:
        ang = math.radians(rng.uniform(95, 140))
        # a flap turned outwards about the top edge by `ang` from closed
        out_h = depth * math.cos(math.pi - ang)
        out_v = depth * math.sin(math.pi - ang)
        if along == "x":
            p0, p1 = (cx - length / 2, cy, cz), (cx + length / 2, cy, cz)
            q0 = (p0[0], cy + side * out_h, cz + out_v)
            q1 = (p1[0], cy + side * out_h, cz + out_v)
        else:
            p0, p1 = (cx, cy - length / 2, cz), (cx, cy + length / 2, cz)
            q0 = (cx + side * out_h, p0[1], cz + out_v)
            q1 = (cx + side * out_h, p1[1], cz + out_v)
        m.face([p0, p1, q1, q0], "cardboard")
        m.face([q0, q1, p1, p0], "cardboard")
        if along == "x":
            m.face([(cx - 0.025, cy - 0.0005 * side, cz - 0.06), (cx + 0.025, cy - 0.0005 * side, cz - 0.06),
                    (cx + 0.025, cy - 0.0005 * side, cz), (cx - 0.025, cy - 0.0005 * side, cz)], "packing-tape")
    for i in range(3):
        coil = []
        cx, cy = rng.uniform(-0.1, 0.1), rng.uniform(-0.06, 0.06)
        for k in range(24):
            a = k / 23 * 2.2 * 2 * math.pi
            coil.append((cx + 0.09 * math.cos(a), cy + 0.07 * math.sin(a), 0.03 + 0.06 * i + 0.002 * math.sin(a * 3)))
        tube(m, coil, 0.003, CORD_COLORS[rng.randrange(len(CORD_COLORS))])
    a = rng.uniform(-30, 30)
    c = (0.0, 0.0, 0.215)
    m.face([rot_z((c[0] + dx, c[1] + dy, c[2] + dz), a, c) for dx, dy, dz in
            ((-0.1, -0.14, 0.0), (0.1, -0.14, 0.0), (0.1, 0.12, 0.05), (-0.1, 0.12, 0.05))], "label")
    return m


# ---------------------------------------------------------------- parametric furniture

# Material keys the catalog material of `props[].surface` takes over (builder/run.py). Their UVs are in
# metres, and procedural.build divides them by the material's `tile`, so nothing stretches at any size.
SURFACE_KEYS = ("surface-top", "surface-panel", "surface-block")


def bevel_box(m: Mesh, center, size, mat: str, bevel: float = 0.003, uv_offset=(0.0, 0.0)) -> None:
    """Box with every edge chamfered (44 triangles): the thin highlight along the edges is what tells
    furniture from a scale model. `uv_offset` in metres keeps two pieces of the same material from
    showing the same knots."""
    half = [s / 2 for s in size]
    b = min(bevel, *(h * 0.45 for h in half))
    # each corner has three points, one on each face: the one on the face of axis k is pulled in on the others
    idx = {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                s = (sx, sy, sz)
                for k in range(3):
                    p = tuple(center[a] + s[a] * (half[a] - (0.0 if a == k else b)) for a in range(3))
                    idx[(s, k)] = p

    def face(pts):
        n = _cross(_sub(pts[1], pts[0]), _sub(pts[2], pts[0]))
        mid = tuple(sum(p[a] for p in pts) / len(pts) for a in range(3))
        if _dot(n, _sub(mid, center)) < 0:
            pts = pts[::-1]
        m.face(pts, mat, [(u + uv_offset[0], v + uv_offset[1]) for u, v in _planar_uv(pts)])

    for k in range(3):
        i, j = [a for a in range(3) if a != k]
        for sk in (-1, 1):
            def s_of(si, sj):
                s = [0, 0, 0]
                s[i], s[j], s[k] = si, sj, sk
                return tuple(s)
            face([idx[(s_of(*c), k)] for c in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for k in range(3):                      # the 4 edges parallel to axis k
        i, j = [a for a in range(3) if a != k]
        for si in (-1, 1):
            for sj in (-1, 1):
                ends = []
                for sk in (-1, 1):
                    s = [0, 0, 0]
                    s[i], s[j], s[k] = si, sj, sk
                    ends.append(tuple(s))
                face([idx[(ends[0], i)], idx[(ends[1], i)], idx[(ends[1], j)], idx[(ends[0], j)]])
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                face([idx[((sx, sy, sz), k)] for k in range(3)])


def counter(key, dims) -> Mesh:
    """Closed service counter: top with an overhang, front in panels with a gap between them, end panels
    and a recessed dark baseboard. The front (the customer's side) faces +z of the document."""
    rng = plan.seeded("counter", *key)
    m = Mesh()
    w, d, h = dims
    top, kick, out, gap, sheet = 0.04, 0.09, 0.02, 0.004, 0.018

    def grain():
        return rng.uniform(0.0, 2.0), rng.uniform(0.0, 2.0)
    bevel_box(m, (0, 0, h - top / 2), (w, d, top), "surface-top", 0.004, grain())
    body_w, body_d, body_h = w - 2 * (out + sheet), d - 2 * out - sheet, h - top - kick
    y0 = -d / 2 + out + sheet                               # front of the body, behind the panels
    zc = kick + body_h / 2
    box(m, (0, y0 + body_d / 2, zc), (body_w, body_d, body_h), "counter-body", skip=("top",))
    box(m, (0, y0 + 0.05 + (body_d - 0.05) / 2, kick / 2), (body_w - 0.02, body_d - 0.05, kick), "counter-kick",
        skip=("top", "bottom"))
    for sx in (-1, 1):
        bevel_box(m, (sx * (body_w + sheet) / 2, y0 + body_d / 2, zc), (sheet, body_d, body_h), "surface-panel",
                  0.0015, grain())
    n = max(1, min(6, round(w / 0.62)))
    full = body_w + 2 * sheet
    pw = (full - (n - 1) * gap) / n
    for i in range(n):
        bevel_box(m, (-full / 2 + pw / 2 + i * (pw + gap), y0 - sheet / 2, zc), (pw, sheet, body_h - gap),
                  "surface-panel", 0.0015, grain())
    return m


def workbench(key, dims) -> Mesh:
    """Workbench: thick top, square steel legs on levelling feet, an apron under the top and a steel
    shelf near the floor. Above 2 m wide it has legs in the middle."""
    rng = plan.seeded("workbench", *key)
    m = Mesh()
    w, d, h = dims
    top, leg, foot, apron = 0.045, 0.045, 0.025, 0.06
    bevel_box(m, (0, 0, h - top / 2), (w, d, top), "surface-top", 0.004, (rng.uniform(0.0, 2.0), rng.uniform(0.0, 2.0)))
    lx, ly = w / 2 - 0.05 - leg / 2, d / 2 - 0.04 - leg / 2
    xs = (-lx, lx) if w <= 2.0 else (-lx, 0.0, lx)
    under = h - top
    for x in xs:
        for y in (-ly, ly):
            bevel_box(m, (x, y, foot + (under - foot) / 2), (leg, leg, under - foot), "bench-steel", 0.003)
            cylinder(m, (x, y, foot / 2), 0.018, foot, "rubber", sides=8)
    for y in (-ly, ly):
        bevel_box(m, (0, y, under - apron / 2 - 0.002), (2 * lx - leg, 0.03, apron), "bench-steel", 0.002)
    for x in (-lx, lx):
        bevel_box(m, (x, 0, under - apron / 2 - 0.002), (0.03, 2 * ly - leg, apron), "bench-steel", 0.002)
    shelf = min(0.18, h * 0.3)
    bevel_box(m, (0, 0, shelf), (2 * lx - leg - 0.002, 2 * ly + leg, 0.025), "bench-steel", 0.003)
    return m


def closed_box(key, dims, surfaced: bool) -> Mesh:
    """Closed cardboard box with its seam, packing tape and a blank label. With a `surface`, a plain
    block of that material (a plinth, a platform, a package)."""
    m = Mesh()
    w, d, h = dims
    if surfaced:
        bevel_box(m, (0, 0, h / 2), (w, d, h), "surface-block", 0.004)
        return m
    rng = plan.seeded("closed-box", *key)
    bevel_box(m, (0, 0, h / 2), (w, d, h), "cardboard", 0.0025)
    e = 0.0006
    tape = min(0.05, d * 0.3)
    tail = min(0.07, h * 0.4)
    rect(m, (0, 0, h + e), w - 0.005, 0.003, "ink", "top")                    # the seam of the flaps
    rect(m, (0, 0, h + 2 * e), w - 0.005, tape, "packing-tape", "top")
    for side, sx in (("left", -1), ("right", 1)):
        rect(m, (sx * (w / 2 + e), 0, h - 0.0025 - tail / 2), tape, tail, "packing-tape", side)
    lw, lh = min(0.1, w * 0.4), min(0.07, h * 0.4)
    rect(m, (rng.uniform(-0.2, 0.2) * w, -d / 2 - e, h * rng.uniform(0.5, 0.65)), lw, lh, "label")
    return m


# registry.PROCEDURAL_PROPS -> generator(key, context). `context` carries what a prop needs from
# the document besides its own key: the rack's door state for the cabling, the units mounted in it, the
# `dims` of a parametric prop and whether it has a `surface`.
GENERATORS = {
    "rack-19": lambda key, ctx: rack(key, False),
    "rack-19-aberto": lambda key, ctx: rack(key, True),
    "servidor-1u": lambda key, ctx: server(key, 1),
    "servidor-2u": lambda key, ctx: server(key, 2),
    "patch-panel-24": lambda key, ctx: patch_panel(key),
    "switch-24": lambda key, ctx: switch(key, 24),
    "switch-48": lambda key, ctx: switch(key, 48),
    "organizador-cabos": lambda key, ctx: cable_manager(key),
    "nobreak-2u": lambda key, ctx: ups_rack(key),
    "nobreak-torre": lambda key, ctx: ups_tower(key),
    "cabos-rack": lambda key, ctx: rack_cabling(key, ctx.get("children", []), ctx.get("doorOpen", False)),
    "cabos-chao": lambda key, ctx: floor_cables(key),
    "carrinho-monitor": lambda key, ctx: crash_cart(key),
    "caixa-aberta": lambda key, ctx: open_box(key),
    "balcao": lambda key, ctx: counter(key, ctx.get("dims") or R.PROCEDURAL_PROPS["balcao"]["size"]),
    "bancada": lambda key, ctx: workbench(key, ctx.get("dims") or R.PROCEDURAL_PROPS["bancada"]["size"]),
    "caixa": lambda key, ctx: closed_box(key, ctx.get("dims") or R.PROCEDURAL_PROPS["caixa"]["size"],
                                         bool(ctx.get("surface"))),
    **bench_props.GENERATORS,
}


def prop_key(seed: int, room_id: str, prop_id: str) -> tuple:
    return (int(seed), room_id, prop_id)


def generate(kind: str, key, context: dict | None = None) -> Mesh:
    return GENERATORS[kind](key, context or {})
