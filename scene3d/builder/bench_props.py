"""Procedural props of the technical bench (pure Python): perforated panel with tools, magnifier with a
ring light, open computer case and the work mat (docs/index.html#cenario-3d-procedurais).

Same rules as builder/equipment.py, which registers these generators: plain meshes counted by pytest, no
brand, no logo and no readable text, Blender local axes (x right, y away from the camera, z up), origin at
the bottom centre of the registry box, front to -y. Colours are the ones of the Lotus brands (red, black,
greys, white) plus bare steel and copper.

registry `solids` tells the position rules (scene3d/rooms/positions.py) which parts of a prop are not air:
an articulated lamp leaves most of its box free, and the thing under repair goes there.
"""
from __future__ import annotations

import math

from . import plan


def _eq():
    # equipment.py imports this module for its table of generators; the primitives come from there
    from . import equipment
    return equipment


# ---------------------------------------------------------------- shapes


def put(m, sub, at=(0.0, 0.0, 0.0), rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> None:
    """Appends `sub` to `m`, turned about x, then y, then z (degrees), then moved to `at`."""
    (cx, sx), (cy, sy), (cz, sz) = ((math.cos(math.radians(a)), math.sin(math.radians(a))) for a in (rx, ry, rz))

    def xf(p):
        x, y, z = p
        y, z = y * cx - z * sx, y * sx + z * cx
        x, z = x * cy + z * sy, -x * sy + z * cy
        x, y = x * cz - y * sz, x * sz + y * cz
        return (x + at[0], y + at[1], z + at[2])
    m.extend(sub, xf)


def lathe(m, profile, mat: str, sides: int = 12, at=(0.0, 0.0, 0.0), smooth: bool = True) -> None:
    """Solid of revolution about z through the (radius, z) points, from the bottom up. A radius of 0 at an
    end closes it with a fan; an open end is closed with a flat cap."""
    def circle(r, z):
        return [(at[0] + r * math.cos(2 * math.pi * k / sides), at[1] + r * math.sin(2 * math.pi * k / sides), at[2] + z)
                for k in range(sides)]
    rings = [m.add_verts(circle(r, z) if r > 0 else [(at[0], at[1], at[2] + z)]) for r, z in profile]
    uv = [(0, 0), (0.01, 0), (0.01, 0.01), (0, 0.01)]
    for i in range(len(profile) - 1):
        a, b, point_a, point_b = rings[i], rings[i + 1], profile[i][0] <= 0, profile[i + 1][0] <= 0
        for k in range(sides):
            k2 = (k + 1) % sides
            if point_a:
                m.face_idx([a, b + k2, b + k], mat, uv[:3], smooth)
            elif point_b:
                m.face_idx([a + k, a + k2, b], mat, uv[:3], smooth)
            else:
                m.face_idx([a + k, a + k2, b + k2, b + k], mat, uv, smooth)
    if profile[0][0] > 0:
        m.face(circle(*profile[0])[::-1], mat)
    if profile[-1][0] > 0:
        m.face(circle(*profile[-1]), mat)


def prism(m, outline, y0: float, y1: float, mat: str) -> None:
    """Flat piece: a convex outline [(x, z)], from y0 (front) to y1, whichever way round it is given."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
    if area < 0:
        outline = outline[::-1]
    front, back = [(x, y0, z) for x, z in outline], [(x, y1, z) for x, z in outline]
    m.face(front, mat)
    m.face(back[::-1], mat)
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        m.face([front[j], front[i], back[i], back[j]], mat)


def ring(m, r_in: float, r_out: float, z0: float, z1: float, mat: str, sides: int, led: tuple | None = None) -> None:
    """Annular ring about z; `led` (channel, colour) makes its lower face an LED."""
    def p(r, k, z):
        a = 2 * math.pi * k / sides
        return (r * math.cos(a), r * math.sin(a), z)
    for k in range(sides):
        m.face([p(r_out, k, z0), p(r_out, k + 1, z0), p(r_out, k + 1, z1), p(r_out, k, z1)], mat)
        m.face([p(r_in, k + 1, z0), p(r_in, k, z0), p(r_in, k, z1), p(r_in, k + 1, z1)], mat)
        m.face([p(r_out, k, z1), p(r_out, k + 1, z1), p(r_in, k + 1, z1), p(r_in, k, z1)], mat)
        under = m.face([p(r_in, k, z0), p(r_in, k + 1, z0), p(r_out, k + 1, z0), p(r_out, k, z0)],
                       f"led:{led[0]}" if led else mat)
        if led:
            m.led_colors[under] = tuple(led[1])


def fan(size: float, hub: str = "tool-red", depth: float = 0.025):
    """Computer fan seen from its front: square frame with a round mouth, 7 pitched blades and a hub.
    On the x-z plane, centred, front at y = 0."""
    E = _eq()
    m = E.Mesh()
    s, r, n = size / 2, size * 0.46, 32
    circle = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    square = [(x * s / max(abs(x), abs(z)), z * s / max(abs(x), abs(z))) for x, z in circle]
    for k in range(n):
        j = (k + 1) % n
        (ax, az), (bx, bz), (cx, cz), (dx, dz) = circle[k], circle[j], square[j], square[k]
        m.face([(ax, 0, az), (dx, 0, dz), (cx, 0, cz), (bx, 0, bz)], "fan-frame")
        m.face([(ax, 0, az), (bx, 0, bz), (bx, depth, bz), (ax, depth, az)], "fan-frame")
    E.box(m, (0, depth / 2, 0), (size, depth, size), "fan-frame", skip=("front",), mats={"back": "rack-inner"})
    hr = size * 0.17
    for b in range(7):
        a0 = 2 * math.pi * b / 7
        pts = []
        for r1, sweep in ((hr * 0.9, 0.0), (r * 0.62, 0.22), (r * 0.95, 0.38)):
            for wide, y in ((0.0, depth * 0.75), (0.62, depth * 0.2)):
                pts.append((r1 * math.cos(a0 + sweep + wide), y, r1 * math.sin(a0 + sweep + wide)))
        m.face([pts[0], pts[2], pts[3], pts[1]], "fan-blade")
        m.face([pts[2], pts[4], pts[5], pts[3]], "fan-blade")
    h = E.Mesh()
    lathe(h, [(hr, 0.0), (hr, depth * 0.8), (hr * 0.85, depth * 0.92)], hub, 16)
    put(m, h, (0, depth, 0), rx=90)
    return m


# ---------------------------------------------------------------- hand tools (upright, tip down, origin at the top)


def screwdriver(length: float, radius: float, mat: str):
    m = _eq().Mesh()
    grip = min(0.11, length * 0.45)
    shaft = length - grip
    lathe(m, [(radius * 0.2, 0.0), (radius * 0.24, shaft * 0.1), (radius * 0.24, shaft)], "steel", 8, (0, 0, -length))
    lathe(m, [(radius * 0.55, 0.0), (radius * 0.62, grip * 0.12), (radius, grip * 0.3), (radius, grip * 0.8),
              (radius * 0.8, grip * 0.93), (0.0, grip)], mat, 10, (0, 0, -grip))
    lathe(m, [(radius * 1.04, 0.0), (radius * 1.04, grip * 0.1)], "plastic-black", 10, (0, 0, -grip * 0.4))
    return m


def pliers(length: float, mat: str, nose: float = 0.35):
    """Jaws up, handles down, hung by the joint. Origin at the tip of the jaws."""
    E = _eq()
    m = E.Mesh()
    head = length * nose
    for s in (-1, 1):
        prism(m, [(s * x, z) for x, z in ((0.0006, 0.0), (0.006, 0.0), (0.013, -head * 0.75), (0.011, -head), (0.0006, -head))],
              -0.006, 0.006, "steel")
        E.tube(m, E.catmull_rom([(s * 0.006, 0.0, -head), (s * 0.021, 0.0, -head - 0.03),
                                 (s * 0.028, 0.0, -head - (length - head) * 0.55), (s * 0.021, 0.0, -length + 0.006)], 7),
               0.0075, mat, 6)
        lathe(m, [(0.0, -0.006), (0.0075, 0.0)], mat, 6, (s * 0.021, 0.0, -length + 0.006))
    j = E.Mesh()
    lathe(j, [(0.011, 0.0), (0.011, 0.005)], "steel", 12)
    put(m, j, (0, -0.005, -head), rx=90)
    return m


def tweezers(length: float, mat: str):
    m = _eq().Mesh()
    for s in (-1, 1):
        for part in (((0.0, 0.0), (0.0045, 0.0), (0.0085, -length * 0.45), (0.0055, -length * 0.45)),
                     ((0.0055, -length * 0.45), (0.0085, -length * 0.45), (0.0014, -length), (0.0003, -length))):
            prism(m, [(s * x, z) for x, z in part], -0.0045, 0.0045, mat)
    return m


def wrench(length: float):
    m = _eq().Mesh()
    prism(m, [(-0.009, -length + 0.02), (0.009, -length + 0.02), (0.011, -0.04), (-0.011, -0.04)], -0.004, 0.004, "steel")
    eye = _eq().Mesh()
    ring(eye, 0.007, 0.013, -0.004, 0.004, "steel", 10)
    put(m, eye, (0, 0, -length + 0.013), rx=90)
    prism(m, [(-0.024, -0.042), (0.024, -0.042), (0.027, -0.02), (-0.02, -0.022)], -0.007, 0.007, "steel")
    prism(m, [(-0.02, -0.022), (-0.002, -0.021), (-0.006, 0.0), (-0.017, -0.004)], -0.007, 0.007, "steel")
    prism(m, [(0.008, -0.021), (0.027, -0.02), (0.022, -0.002), (0.012, 0.0)], -0.007, 0.007, "steel")
    return m


def brush(length: float, mat: str):
    m = _eq().Mesh()
    prism(m, [(-0.006, -length + 0.04), (0.006, -length + 0.04), (0.009, 0.0), (-0.009, 0.0)], -0.004, 0.004, mat)
    prism(m, [(-0.022, -length + 0.02), (0.022, -length + 0.02), (0.012, -length + 0.042), (-0.012, -length + 0.042)],
          -0.006, 0.006, mat)
    prism(m, [(-0.024, -length), (0.024, -length), (0.022, -length + 0.02), (-0.022, -length + 0.02)], -0.005, 0.005, "bristle")
    return m


def spool(radius: float, width: float, mat: str):
    """Solder spool: axis along y, front flange at y = 0."""
    m, s = _eq().Mesh(), _eq().Mesh()
    lathe(s, [(radius, 0.0), (radius, 0.003), (radius * 0.72, 0.003), (radius * 0.72, width - 0.003), (radius, width - 0.003),
              (radius, width)], mat, 18, smooth=False)
    lathe(s, [(radius * 0.76, 0.0035), (radius * 0.76, width - 0.0035)], "steel", 18)
    lathe(s, [(radius * 0.28, width), (radius * 0.28, width + 0.0015)], "port", 12)
    put(m, s, (0, width, 0), rx=90)
    return m


def bin_tray(w: float, d: float, h: float, mat: str, rng):
    """Small parts bin hooked on the panel: open top, lower front lip, screws inside. The back is at y = 0,
    the front at y = -d."""
    E = _eq()
    m = E.Mesh()
    t = 0.0025
    E.box(m, (0, -d / 2, t / 2), (w, d, t), mat)
    E.box(m, (0, -t / 2, h / 2), (w, t, h), mat)
    E.box(m, (0, -d + t / 2, h * 0.3), (w, t, h * 0.6), mat)
    side = [(0.0, 0.0), (0.0, h), (-d * 0.35, h), (-d, h * 0.6), (-d, 0.0)]        # (y, z), clockwise seen from +x
    for x in (-w / 2, w / 2 - t):
        near, far = [(x + t, y, z) for y, z in side], [(x, y, z) for y, z in side]
        m.face(near, mat)
        m.face(far[::-1], mat)
        for i in range(len(side)):
            j = (i + 1) % len(side)
            m.face([near[j], near[i], far[i], far[j]], mat)
    top = h * 0.5
    m.face([(-w / 2 + t, -d + t, top * 0.85), (w / 2 - t, -d + t, top * 0.85), (w / 2 - t, -t, top), (-w / 2 + t, -t, top)], "steel-dark")
    for _ in range(6):
        lathe(m, [(0.0045, 0.0), (0.0045, 0.003), (0.0, 0.005)], "steel", 6,
              (rng.uniform(-w * 0.36, w * 0.36), rng.uniform(-d * 0.85, -d * 0.2), top * 0.93))
    return m


# ---------------------------------------------------------------- the props

PANEL = {"width": 1.2, "depth": 0.12, "height": 0.7}


def tool_panel(key):
    """Perforated steel panel on standoffs, with the tools of a repair bench on their pegs: a row of
    screwdrivers by size, pliers and tweezers, parts bins, solder spools and a spare fan."""
    E = _eq()
    rng = plan.seeded("tool-panel", *key)
    m = E.Mesh()
    w, d, h = PANEL["width"], PANEL["depth"], PANEL["height"]
    back = d / 2
    face = back - 0.03                                        # front plane of the sheet
    E.box(m, (0, face + 0.0015, h / 2), (w - 0.02, 0.003, h - 0.02), "pegboard")
    for z in (0.01, h - 0.01):                                # rolled edges of the sheet
        E.box(m, (0, face + 0.006, z), (w, 0.018, 0.02), "panel-edge")
    for x in (-w / 2 + 0.01, w / 2 - 0.01):
        E.box(m, (x, face + 0.006, h / 2), (0.02, 0.018, h - 0.04), "panel-edge")
    for x in (-w / 2 + 0.05, w / 2 - 0.05):
        for z in (0.045, h - 0.045):
            E.cylinder(m, (x, (face + 0.003 + back) / 2, z), 0.012, back - face - 0.003, "panel-edge", "y", 8)
            E.cylinder(m, (x, face - 0.002, z), 0.008, 0.004, "steel", "y", 8)

    def peg(x, z, out=0.045):
        E.tube(m, [(x, face, z), (x, face - out, z), (x, face - out - 0.004, z + 0.012)], 0.0028, "steel", 6)

    # screwdrivers through a holder strip, longest to shortest
    top = h - 0.075
    E.box(m, (-0.32, face - 0.026, top - 0.075), (0.46, 0.052, 0.006), "panel-edge")
    E.box(m, (-0.32, face - 0.004, top - 0.09), (0.46, 0.008, 0.036), "panel-edge")
    sizes = ((0.27, 0.0165), (0.25, 0.0155), (0.225, 0.0145), (0.2, 0.0135), (0.18, 0.0125), (0.16, 0.0115), (0.145, 0.011))
    for i, (length, r) in enumerate(sizes):
        put(m, screwdriver(length, r, "tool-red" if i % 3 != 2 else "tool-dark"),
            (-0.515 + i * 0.065, face - 0.032, top + rng.uniform(-0.002, 0.004)), rz=rng.uniform(0, 60))
    # pliers, tweezers, wrench and brush on pegs
    for i, (length, mat, nose) in enumerate(((0.19, "tool-red", 0.32), (0.175, "tool-dark", 0.42), (0.16, "tool-red", 0.28))):
        x = -0.005 + i * 0.09
        peg(x, top - length * nose - 0.012, 0.03)
        put(m, pliers(length, mat, nose), (x, face - 0.022, top), ry=rng.uniform(-3, 3))
    for i, mat in enumerate(("steel", "tool-dark", "steel")):
        x = 0.27 + i * 0.042
        peg(x, top - 0.004, 0.016)
        put(m, tweezers(0.135, mat), (x, face - 0.012, top), ry=rng.uniform(-2, 2))
    peg(0.43, top - 0.016, 0.02)
    put(m, wrench(0.21), (0.43, face - 0.013, top), ry=rng.uniform(-2, 2))
    peg(0.52, top - 0.004, 0.016)
    put(m, brush(0.19, "tool-red"), (0.52, face - 0.012, top), ry=rng.uniform(-3, 3))
    # a spare fan and the solder spools
    put(m, fan(0.12), (0.46, face - 0.027, 0.27), ry=rng.uniform(-2, 2))
    for i, (r, mat) in enumerate(((0.036, "tool-dark"), (0.03, "tool-red"))):
        x = 0.19 + i * 0.09
        put(m, spool(r, 0.034, mat), (x, face - 0.036, 0.27))
        E.cylinder(m, (x, face - 0.021, 0.27), 0.004, 0.044, "steel", "y", 8)
    # parts bins along the lower edge, and a coil of thin wire
    for i in range(6):
        put(m, bin_tray(0.1, 0.075, 0.075, ("bin-grey", "tool-dark", "tool-red")[i % 3], rng), (-0.5 + i * 0.112, face, 0.05))
    peg(-0.42, 0.315, 0.03)
    for k in range(3):
        E.tube(m, [(-0.42 + 0.05 * math.sin(a), face - 0.01 - 0.005 * k, 0.262 + 0.052 * math.cos(a) + 0.002 * k)
                   for a in (2 * math.pi * j / 20 for j in range(21))], 0.0026, ("cable-red", "cable-grey", "cable-red")[k], 5)
    return m


LAMP = {"base": (-0.2, 0.04), "head": (0.17, -0.03, 0.44), "radius": 0.105, "tilt": 32.0}


def ring_lamp(key):
    """Bench magnifier: weighted round base, two sprung arms and a lens in a ring of LEDs, parked with the
    light side a little to the front. The ring is on the `steady` channel, so an event can turn it off."""
    E = _eq()
    m = E.Mesh()
    bx, by = LAMP["base"]
    hx, hy, hz = LAMP["head"]
    r = LAMP["radius"]
    lathe(m, [(0.1, 0.0), (0.1, 0.018), (0.094, 0.026), (0.02, 0.03), (0.02, 0.05), (0.013, 0.054), (0.013, 0.1)],
          "lamp-white", 32, (bx, by, 0), smooth=False)
    shoulder, elbow = (bx, by, 0.1), (bx - 0.055, by + 0.01, 0.46)
    neck = (hx - r - 0.045, hy + 0.012, hz + 0.075)

    def joint(p, radius=0.018):
        E.cylinder(m, p, radius, 0.044, "tool-dark", "y", 14)
        for s in (-1, 1):
            E.cylinder(m, (p[0], p[1] + s * 0.024, p[2]), radius * 0.55, 0.006, "steel", "y", 10)

    def arm(a, b):
        """Two parallel bars and the spring between them, clear of both."""
        for s in (-1, 1):
            E.tube(m, [E._add(a, (0.0, s * 0.013, 0.0)), E._add(b, (0.0, s * 0.013, 0.0))], 0.0065, "lamp-white", 8)
        t = E._sub(b, a)
        side = E._norm(E._cross(E._norm(t), (0.0, 1.0, 0.0)))
        coil = []
        for i in range(73):
            f = i / 72
            ang = 2 * math.pi * 9 * f
            c = E._add(E._add(a, E._mul(t, 0.12 + 0.36 * f)), E._mul(side, 0.0062 * math.cos(ang)))
            coil.append(E._add(c, (0.0, 0.0050 * math.sin(ang), 0.0)))
        E.tube(m, coil, 0.0011, "steel", 4)
    joint(shoulder)
    joint(elbow)
    joint(neck, 0.015)
    arm(shoulder, elbow)
    arm(elbow, neck)
    head = E.Mesh()
    ring(head, r * 0.70, r, 0.0, 0.03, "lamp-white", 40, led=("steady", E.WHITE))
    ring(head, r * 0.98, r * 1.03, -0.004, 0.034, "lamp-white", 40)
    ring(head, r * 0.68, r * 0.72, -0.003, 0.033, "tool-dark", 40)
    head.face([(r * 0.69 * math.cos(2 * math.pi * k / 40), r * 0.69 * math.sin(2 * math.pi * k / 40), 0.016) for k in range(40)], "lens")
    put(m, head, (hx, hy, hz), rx=-LAMP["tilt"])              # the light, -z, turned towards the front
    E.tube(m, E.catmull_rom([neck, (hx - r - 0.02, hy + 0.012, hz + 0.05), (hx - r * 0.96, hy, hz + 0.016)], 6), 0.007, "tool-dark", 8)
    # its lead, off the back of the base
    E.tube(m, E.catmull_rom([(bx - 0.02, by + 0.03, 0.11), (bx + 0.03, by + 0.075, 0.03), (bx + 0.09, by + 0.09, 0.0055),
                             (bx + 0.2, by + 0.095, 0.0045)], 14), 0.003, "plastic-black", 6)
    return m


CASE = {"width": 0.44, "depth": 0.215, "height": 0.46}


def open_case(key):
    """Mini tower without its side panel, the inside to the camera: board with cooler, memory (one slot
    waiting for its module) and a card, power supply, drive cage, a rear fan and the leads between them."""
    E = _eq()
    rng = plan.seeded("open-case", *key)
    m = E.Mesh()
    w, d, h = CASE["width"], CASE["depth"], CASE["height"]
    t, z0, front, ins = 0.0025, 0.014, 0.035, "case-inner"    # z0: the feet; front: the plastic front, at +x
    x0, x1 = -w / 2, w / 2 - front
    yb = d / 2
    mid, zc, side_h = (x0 + x1) / 2, (z0 + h) / 2, h - z0 - 2 * t
    for sx in (-1, 1):
        for sy in (-1, 1):
            E.cylinder(m, (sx * (w / 2 - 0.05), sy * (d / 2 - 0.03), z0 / 2), 0.014, z0, "rubber", "z", 10)
    E.box(m, (mid, 0, z0 + t / 2), (x1 - x0, d, t), "case-paint", mats={"top": ins})
    E.box(m, (mid, 0, h - t / 2), (x1 - x0, d, t), "case-paint", mats={"bottom": ins})
    E.box(m, (mid, yb - t / 2, zc), (x1 - x0, t, side_h), "case-paint", mats={"front": ins})
    E.box(m, (x0 + t / 2, 0, zc), (t, d, side_h), "case-paint", mats={"right": ins})
    E.box(m, (x1 - t / 2, 0, zc), (t, d, side_h), ins)
    for z in (z0 + 0.0085, h - 0.0085):                       # the folded rim the side panel screws to
        E.box(m, (mid, -d / 2 + 0.001, z), (x1 - x0 - 2 * t, 0.002, 0.012), ins)
    for x in (x0 + 0.0085, x1 - 0.0085):
        E.box(m, (x, -d / 2 + 0.001, zc), (0.012, 0.002, h - z0 - 0.03), ins)
    E.bevel_box(m, (w / 2 - front / 2, 0, zc), (front, d, h - z0), "plastic-black", 0.006)

    # the board on its standoffs; `chip` sets a part on it, x and z from the board's centre
    tray = yb - t
    bw, bh, by = 0.244, 0.244, tray - 0.008
    bx, bz = x0 + 0.016 + bw / 2, h - 0.03 - bh / 2
    E.box(m, (bx, by, bz), (bw, 0.0016, bh), "pcb")
    fy = by - 0.0008

    def chip(x, z, cw, ch, out, mat):
        E.box(m, (bx + x, fy - out / 2, bz + z), (cw, out, ch), mat, skip=("back",))
    for i in range(5):                                        # rear connectors, heatsinks and card slots
        chip(-0.108, 0.1 - i * 0.032, 0.026, 0.025, 0.024 + 0.006 * (i % 2), ("port-shield", "plastic-black")[i % 2])
    chip(-0.076, 0.045, 0.014, 0.085, 0.018, "heatsink")
    chip(-0.03, 0.112, 0.08, 0.014, 0.018, "heatsink")
    chip(0.07, -0.085, 0.042, 0.042, 0.009, "heatsink")
    for i in range(3):
        chip(-0.035, -0.035 - i * 0.034, 0.09, 0.0075, 0.011, ("plastic-black", "bin-grey", "plastic-black")[i])
    chip(0.112, 0.03, 0.01, 0.052, 0.013, "bin-grey")         # main power socket
    for i in range(2):
        chip(0.11, -0.05 - i * 0.02, 0.014, 0.012, 0.01, "tool-red")
    for _ in range(26):                                       # capacitors and small parts
        chip(rng.uniform(0.018, 0.045), rng.uniform(-0.115, -0.045), 0.004, 0.004, 0.0045, "steel")
    for i in range(4):                                        # memory slots; the third one is empty
        x = 0.052 + i * 0.0125
        chip(x, 0.035, 0.0065, 0.135, 0.007, "plastic-black" if i % 2 else "bin-grey")
        if i != 2:
            E.box(m, (bx + x, fy - 0.023, bz + 0.035), (0.0016, 0.032, 0.127), "pcb-green")
            E.box(m, (bx + x, fy - 0.025, bz + 0.035), (0.005, 0.026, 0.115), "tool-red")
    # the cooler: copper base, fins and a fan facing the camera
    cx, cz = bx - 0.012, bz + 0.05
    E.box(m, (cx, fy - 0.01, cz), (0.04, 0.02, 0.04), "copper", skip=("back",))
    for i in range(11):
        E.box(m, (cx, fy - 0.021 - 0.0038 * i, cz), (0.088, 0.0012, 0.088), "heatsink")
    for sx in (-1, 1):
        E.cylinder(m, (cx + sx * 0.03, fy - 0.031, cz), 0.003, 0.06, "copper", "y", 8)
    put(m, fan(0.092), (cx, fy - 0.087, cz))
    # a card across the lower half of the board
    cz2 = bz - 0.035
    E.box(m, (bx - 0.032, fy - 0.058, cz2 + 0.001), (0.17, 0.094, 0.0016), "pcb")
    E.box(m, (bx - 0.024, fy - 0.058, cz2 - 0.0115), (0.145, 0.082, 0.02), "plastic-black")
    E.box(m, (bx - 0.024, fy - 0.0995, cz2 - 0.0115), (0.12, 0.001, 0.004), "tool-red")
    E.box(m, (x0 + 0.004, fy - 0.055, cz2 - 0.008), (0.002, 0.11, 0.02), "steel")

    # supply at the bottom, drive cage in front of it
    pw, pd, ph = 0.15, 0.145, 0.086
    px, py, pz = x0 + 0.006 + pw / 2, tray - 0.004 - pd / 2, z0 + t + 0.003 + ph / 2
    E.box(m, (px, py, pz), (pw, pd, ph), "psu")
    E.rect(m, (px - 0.026, py - pd / 2 - 0.0006, pz), 0.072, 0.072, "vent")
    E.rect(m, (px + 0.045, py - pd / 2 - 0.0006, pz + 0.012), 0.036, 0.04, "label")
    kw, kd, kh = 0.105, 0.148, 0.12
    kx, ky, kz = x1 - 0.008 - kw / 2, tray - 0.004 - kd / 2, z0 + t + kh / 2 + 0.002
    for s in (-1, 1):
        E.box(m, (kx, ky, kz + s * kh / 2), (kw, kd, 0.0016), ins)
        E.box(m, (kx + s * kw / 2, ky, kz), (0.0016, kd, kh - 0.0016), ins)
    bays = [kz - kh / 2 + 0.024 + i * 0.037 for i in range(3)]
    for i, z in enumerate(bays):
        E.bevel_box(m, (kx, ky + 0.004, z), (0.1, kd - 0.012, 0.022 if i < 2 else 0.009), "drive" if i < 2 else "plastic-black", 0.0015)
    E.rect(m, (kx, ky + 0.004 - (kd - 0.012) / 2 - 0.0006, bays[0]), 0.05, 0.012, "label")

    # leads: main power as a flat bundle, the drives' red ones and the front panel's thin ones
    sx, sy, sz = px + pw / 2, py - pd / 2 + 0.03, pz + 0.01
    for i in range(7):
        o = (i - 3) * 0.0052
        E.tube(m, E.catmull_rom([(sx - 0.002, sy + o, sz + 0.012), (sx + 0.03, sy - 0.02 + o, sz + 0.05 + rng.uniform(-0.004, 0.004)),
                                 (bx + 0.142 + o * 0.3, fy - 0.075, bz - 0.055), (bx + 0.142, fy - 0.05, bz + 0.02 + o * 1.4),
                                 (bx + 0.114, fy - 0.013, bz + 0.03 + o * 1.4)], 14), 0.0021,
               "cable-black" if i % 3 else "cable-red", 5)
    for i in range(2):
        E.tube(m, E.catmull_rom([(kx - 0.02, ky - kd / 2 + 0.01, bays[i]), (kx - 0.034, ky - kd / 2 - 0.016, bays[i] + 0.012),
                                 (kx - 0.062, ky - kd / 2 - 0.006, kz + kh / 2 + 0.012 - i * 0.012),
                                 (bx + 0.13, fy - 0.04, bz - 0.075 - i * 0.02), (bx + 0.112, fy - 0.01, bz - 0.05 - i * 0.02)], 14),
               0.0026, "cable-red", 5)
    for i in range(3):
        E.tube(m, E.catmull_rom([(x1 - 0.004, tray - 0.05, h - 0.06 - i * 0.008), (x1 - 0.035, tray - 0.035 - i * 0.006, h - 0.12),
                                 (x1 - 0.045, tray - 0.02, bz - 0.09), (bx + 0.09 - i * 0.01, fy - 0.006, bz - 0.114)], 12),
               0.0013, ("cable-white", "cable-black", "cable-red")[i], 4)
    return m


MAT = {"width": 0.62, "depth": 0.4, "height": 0.05}


def work_mat(key):
    """Antistatic mat in use: a cooler with its fan, two memory modules, a dish of screws, tweezers, a
    screwdriver and a multimeter with its probes."""
    E = _eq()
    rng = plan.seeded("work-mat", *key)
    m = E.Mesh()
    w, d = MAT["width"], MAT["depth"]
    t = 0.003
    E.bevel_box(m, (0, 0, t / 2), (w, d, t), "mat", 0.0012)
    for s in (-1, 1):                                         # the line printed along the border
        E.rect(m, (0, s * (d / 2 - 0.012), t + 0.0003), w - 0.022, 0.0025, "mat-line", "top")
        E.rect(m, (s * (w / 2 - 0.012), 0, t + 0.0003), 0.0025, d - 0.0265, "mat-line", "top")
    # ground stud and its coiled cord
    lathe(m, [(0.009, 0.0), (0.009, 0.003), (0.004, 0.004), (0.004, 0.008)], "steel", 12, (w / 2 - 0.035, d / 2 - 0.035, t))
    coil = []
    for i in range(80):
        f = i / 79
        a = 2 * math.pi * 14 * f
        coil.append((w / 2 - 0.04 - 0.15 * f, d / 2 - 0.037 + 0.005 * math.cos(a) - 0.012 * math.sin(math.pi * f),
                     t + 0.0065 + 0.005 * math.sin(a)))
    E.tube(m, coil, 0.0011, "cable-black", 4)
    # dish of screws
    cx, cy = 0.21, 0.0
    lathe(m, [(0.045, 0.0), (0.05, 0.012), (0.047, 0.012), (0.042, 0.003)], "tool-red", 24, (cx, cy, t))
    for i in range(14):
        a, r = 2.4 * i, 0.034 * math.sqrt((i + 0.5) / 14)
        lathe(m, [(0.0032, 0.0), (0.0032, 0.0025), (0.0, 0.0035)], "steel", 6,
              (cx + r * math.cos(a), cy + r * math.sin(a), t + 0.003 + rng.uniform(0.0, 0.002)))
    # cooler lying with the fan up
    cooler = E.Mesh()
    E.box(cooler, (0, 0, 0.002), (0.092, 0.092, 0.004), "heatsink", skip=("bottom",))
    for i in range(12):
        E.box(cooler, (-0.044 + i * 0.008, 0, 0.011), (0.0014, 0.09, 0.014), "heatsink", skip=("bottom", "top"))
    put(cooler, fan(0.09, depth=0.021), (0, 0, 0.039), rx=-90)
    put(m, cooler, (-0.2, 0.1, t), rz=rng.uniform(8, 16))
    # two memory modules side by side
    for i, y in enumerate((0.13, 0.085)):
        dimm = E.Mesh()
        E.box(dimm, (0, 0, 0.0008), (0.133, 0.031, 0.0014), "pcb-green")
        for k in range(8):
            E.box(dimm, (-0.056 + k * 0.016, 0.002, 0.0021), (0.011, 0.013, 0.0012), "plastic-black", skip=("bottom",))
        E.rect(dimm, (0, -0.0135, 0.0016), 0.128, 0.003, "gold", "top")
        put(m, dimm, (0.0 + 0.012 * i, y, t), rz=(3.0, -4.0)[i] + rng.uniform(-1.5, 1.5))
    # tools lying down: a hung tool with its axis turned to the table (its top goes to -y)
    for tool, at, turn in ((screwdriver(0.19, 0.0125, "tool-red"), (0.17, -0.15, t + 0.0131), rng.uniform(58, 66)),
                           (tweezers(0.135, "steel"), (0.03, 0.03, t + 0.0046), rng.uniform(70, 80))):
        lying = E.Mesh()
        put(lying, tool, rx=90)
        put(m, lying, at, rz=turn)
    # multimeter: holster, body, display, dial and the two leads with their probes
    mm = E.Mesh()
    E.bevel_box(mm, (0, 0, 0.015), (0.084, 0.165, 0.03), "tool-red", 0.007)
    E.bevel_box(mm, (0, 0, 0.0185), (0.068, 0.148, 0.032), "tool-dark", 0.004)
    E.rect(mm, (0, 0.045, 0.0348), 0.054, 0.034, "bin-grey", "top")
    E.rect(mm, (0, 0.045, 0.0352), 0.046, 0.026, "meter-lcd", "top", uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    lathe(mm, [(0.02, 0.0), (0.019, 0.004)], "plastic-black", 20, (0, -0.008, 0.0345))
    E.box(mm, (0, -0.008, 0.0402), (0.006, 0.034, 0.005), "print", skip=("bottom",))
    for i, x in enumerate((-0.018, 0.018)):
        lathe(mm, [(0.0055, 0.0), (0.0055, 0.0015)], ("tool-red", "port")[i], 10, (x, -0.054, 0.0342))
    turn = rng.uniform(4, 9)
    mx, my = -0.215, -0.09
    put(m, mm, (mx, my, t), rz=turn)
    for i in range(2):
        jx, jy, _ = E.rot_z((-0.018 + 0.036 * i, -0.054, 0.0), turn)
        x, y, tip = mx + jx, my + jy, (-0.1 + 0.035 * i, -0.03 - 0.03 * i)
        E.tube(m, E.catmull_rom([(x, y, t + 0.034), (x + 0.004, y - 0.004, t + 0.044), (x + 0.05, y - 0.016 + 0.012 * i, t + 0.022),
                                 (-0.11 + 0.02 * i, -0.15 + 0.02 * i, t + 0.0024), (-0.06 + 0.02 * i, -0.13 + 0.01 * i, t + 0.0024),
                                 (tip[0], tip[1] - 0.05, t + 0.0055)], 26), 0.0021, "cable-red" if i == 0 else "cable-black", 5)
        probe, lying = E.Mesh(), E.Mesh()
        lathe(probe, [(0.002, 0.0), (0.0045, 0.01), (0.0055, 0.06), (0.0045, 0.074), (0.0011, 0.076), (0.0008, 0.094)],
              "tool-red" if i == 0 else "plastic-black", 8)
        put(lying, probe, rx=-90)                             # tip away from the lead, to +y
        put(m, lying, (tip[0], tip[1] - 0.05, t + 0.0056), rz=(6.0, -10.0)[i])
    return m


GENERATORS = {
    "painel-ferramentas": lambda key, ctx: tool_panel(key),
    "lupa-anel-luz": lambda key, ctx: ring_lamp(key),
    "gabinete-aberto": lambda key, ctx: open_case(key),
    "manta-trabalho": lambda key, ctx: work_mat(key),
}
