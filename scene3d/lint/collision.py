"""Boxes of the props against the room, each other and the person (docs/index.html#cenario-3d-lint).

The validator checks the point a prop stands on; here its whole box (boxes.py) is checked:

- prop.box_out_of_room: the box crosses a side wall, the back wall, the floor or the ceiling. The open
  fourth wall (z = 0) is no wall: the floor goes on under the camera. The detail says whether the
  crossing itself reaches a frame, because a wall hides what is behind it: only the cut shows;
- prop.overlap: two boxes go into each other;
- prop.person_overlap: a box stands where the person does (a cylinder on the floor mark);
- prop.hides_person: a box is between the camera and the person's head. In layer mode the ad
  composes the person over the room, so she would show in front of an object that is nearer. A prop
  with `front` (validate/front.py) does cover her: over the head that is prop.front_hides_head;
- prop.out_of_frame: the box is in no frame of the take, so nobody sees the prop (its shadow and what
  it reflects may still show). A box only cut by the edge is no warning: frame_view tells the two
  apart, and the N0 lists the cut ones. What hangs on a prop that is out (`parent`) is not repeated.

Everything here is a warning and never an error: a box is not the object (the space under a table
belongs to its box), and a prop may cross a wall on purpose, outside the frame. What is
certainly meant is left out: a prop and what hangs on it (`parent`), the children of one parent, and
flat things on the floor (loose cables), which one stands on.

The tolerances were measured on 21/12/2026, before the warnings were turned on, over the pilot, the
valid fixtures, the E2E scenes and the rooms of the occlusion and decoration tests (14 documents, 163
props). With every tolerance at zero there were 34 warnings, 23 of them false: loose floor cables
(14) and panels set into the wall or things leaning on it (9). With the numbers below 11 remain, all
of boxes that do cross; in the pilot, checked against the vertices of the models, a shelf post goes
through the power box and through the trash bag. No overlap measured fell between 2 and 8 cm other
than the cables.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from scene3d.builder import plan
from scene3d.validate import registry as R
from scene3d.validate.front import front_props

from . import boxes, dolly
from .projection import NEAR_M, camera_at

# A box may go this far into a wall, the floor or the ceiling: models stand flush against them, and a
# soft one (the pilot's trash bag, 3 cm) leans on them.
WALL_TOLERANCE_M = 0.05
# A prop hung on a wall or on the ceiling (off the floor) may be set into it up to this share of its
# own depth: an electrical panel is (10 cm of 40 in the pilot, 15 in the F3 office).
RECESSED_SHARE = 0.5
# Two boxes may go this far into each other, on the axis where they part soonest.
OVERLAP_TOLERANCE_M = 0.02
# Something this low on the floor is stepped on or stood over, never bumped into (loose cables: 5 cm).
FLAT_M = 0.06
# Half the shoulder width of a standing adult, about: closer than this a prop touches the person.
PERSON_RADIUS_M = 0.20
# A box must enter the 1080x1920 frame by more than this to be in it: a sliver at the edge shows nothing.
OUT_MARGIN_PX = 20.0
# The head of the planning figure (geometry.py: 13% of the height, 0.095 of it wide).
HEAD_FROM = 0.87
HEAD_HALF_WIDTH = 0.0475

MESSAGES = {
    "prop.box_out_of_room": "a caixa do objeto atravessa a sala",
    "prop.overlap": "a caixa do objeto cruza a de outro",
    "prop.person_overlap": "o objeto ocupa o lugar da pessoa",
    "prop.out_of_frame": "o objeto não aparece em nenhum quadro do take",
    "prop.front_hides_head": "o móvel da frente (front) cobre a cabeça da pessoa",
    "prop.hides_person": ("o objeto fica entre a câmera e a cabeça da pessoa, e em camada ela sai na frente dele"),
}
_EDGES = [(i, j) for i in range(8) for j in range(i + 1, 8) if bin(i ^ j).count("1") == 1]


@dataclass
class BoxFinding:
    code: str
    room_index: int
    prop_index: int
    prop: str
    detail: str
    first: int                  # scene frames, inclusive
    last: int
    metres: float = 0.0         # how deep (0 for hides_person)
    in_frame: bool = True
    other: str = ""             # the second prop, or the person's slot


def _axes(pl: boxes.Placement):
    """The two horizontal axes of the box, as (x, z) unit vectors."""
    x, z = plan.rotate_y((1.0, 0.0, 0.0), pl.rotation), plan.rotate_y((0.0, 0.0, 1.0), pl.rotation)
    return (x[0], x[2]), (z[0], z[2])


def penetration(a: boxes.Placement, b: boxes.Placement) -> float:
    """How far two boxes are inside each other: the smallest move that parts them (separating axis
    test on the floor plane, plus the height). Zero or negative when they do not touch."""
    depth = min(a.top, b.top) - max(a.at[1], b.at[1])
    for ax in (*_axes(a), *_axes(b)):
        ca, cb = a.at[0] * ax[0] + a.at[2] * ax[1], b.at[0] * ax[0] + b.at[2] * ax[1]
        ra, rb = _radius(a, ax), _radius(b, ax)
        depth = min(depth, ra + rb - abs(ca - cb))
        if depth <= 0:
            break
    return depth


def _radius(pl: boxes.Placement, ax) -> float:
    (xx, xz), (zx, zz) = _axes(pl)
    w, d = pl.size[0] * pl.scale / 2, pl.size[1] * pl.scale / 2
    return w * abs(xx * ax[0] + xz * ax[1]) + d * abs(zx * ax[0] + zz * ax[1])


def _local(pl: boxes.Placement, p) -> tuple[float, float, float]:
    """`p` in the box's own axes, from its bottom centre."""
    return plan.rotate_y((p[0] - pl.at[0], p[1] - pl.at[1], p[2] - pl.at[2]), -pl.rotation)


def person_distance(pl: boxes.Placement, mark) -> float:
    """Horizontal distance from the floor mark to the box (0 inside it)."""
    x, _, z = _local(pl, mark)
    w, d = pl.size[0] * pl.scale / 2, pl.size[1] * pl.scale / 2
    return math.hypot(max(0.0, abs(x) - w), max(0.0, abs(z) - d))


def _blocks(pl: boxes.Placement, eye, target) -> bool:
    """True when the segment from the lens to `target` goes through the box (slab test)."""
    o, t = _local(pl, eye), _local(pl, target)
    w, d, h = (v * pl.scale for v in pl.size)
    enter, leave = 0.0, 1.0
    for a, b, lo, hi in ((o[0], t[0], -w / 2, w / 2), (o[1], t[1], 0.0, h), (o[2], t[2], -d / 2, d / 2)):
        if abs(b - a) < 1e-9:
            if not lo <= a <= hi:
                return False
            continue
        s0, s1 = sorted(((lo - a) / (b - a), (hi - a) / (b - a)))
        enter, leave = max(enter, s0), min(leave, s1)
    return leave > enter and enter < 1.0


def related(a: boxes.Placement, b: boxes.Placement, by_id: dict) -> bool:
    """Ancestor and descendant, or children of the same parent."""
    def line(pl):
        out = {pl.id}
        while pl.parent is not None:
            pl = by_id[pl.parent]
            out.add(pl.id)
        return out
    return a.id in line(b) or b.id in line(a) or (a.parent is not None and a.parent == b.parent)


def _flat(pl: boxes.Placement) -> bool:
    return pl.at[1] <= WALL_TOLERANCE_M and pl.top <= FLAT_M


def _walls(size):
    """(name, axis, limit, side): outside is side * p[axis] > side * limit."""
    w, d, h = size
    return (("parede esquerda", 0, -w / 2, -1), ("parede direita", 0, w / 2, 1), ("parede do fundo", 2, -d, -1),
            ("chão", 1, 0.0, -1), ("teto", 1, float(h), 1))


def wall_crossings(pl: boxes.Placement, size) -> list[tuple[str, float, list]]:
    """[(wall, metres outside, points of the cut on the wall's plane)] beyond the tolerance."""
    pts = boxes.corners(pl)
    out = []
    for name, axis, limit, side in _walls(size):
        along = [side * (p[axis] - limit) for p in pts]
        depth = max(along)
        allowed = WALL_TOLERANCE_M
        if name != "chão" and pl.at[1] > WALL_TOLERANCE_M:
            allowed = max(allowed, RECESSED_SHARE * (depth - min(along)))
        if depth <= allowed:
            continue
        cut = []
        for i, j in _EDGES:
            a, b = pts[i], pts[j]
            if (a[axis] - limit) * (b[axis] - limit) < 0:
                s = (limit - a[axis]) / (b[axis] - a[axis])
                cut.append(tuple(a[k] + s * (b[k] - a[k]) for k in range(3)))
        out.append((name, depth, cut or pts))
    return out


def in_frame(cam, pts, margin: float = 0.0) -> bool:
    """True when the image of the points' bounds touches the frame (`margin` px smaller on each side)."""
    w, h = R.FRAME["width"], R.FRAME["height"]
    front = [(u, v) for u, v, dep in (cam.project(p, w, h) for p in pts) if dep > NEAR_M]
    if not front:
        return False
    us, vs = [u for u, _ in front], [v for _, v in front]
    return max(us) > margin and min(us) < w - margin and max(vs) > margin and min(vs) < h - margin


def frame_view(cam, pts, margin: float = 0.0) -> str:
    """How the box with these 8 corners (boxes.corners) shows in one frame: "in" (whole), "cut" (by an
    edge of the frame) or the side it is out by: "left", "right", "above", "below", "behind" (the lens).

    A box that crosses the lens plane is clipped there before it is projected: with its near corners
    just dropped, a wide box beside the camera would look smaller than it is and pass for out."""
    w, h = R.FRAME["width"], R.FRAME["height"]
    deps = [cam.project(p, w, h)[2] for p in pts]
    near = NEAR_M * 1.01                       # strictly in front, so project() gives a pixel
    front = [p for p, d in zip(pts, deps) if d >= near]
    if not front:
        return "behind"
    whole = len(front) == len(pts)
    for i, j in _EDGES:
        if (deps[i] >= near) != (deps[j] >= near):
            s = (near - deps[i]) / (deps[j] - deps[i])
            front.append(tuple(pts[i][k] + s * (pts[j][k] - pts[i][k]) for k in range(3)))
    uv = [cam.project(p, w, h) for p in front]
    us, vs = [u for u, _, _ in uv], [v for _, v, _ in uv]
    for side, out in (("left", max(us) <= margin), ("right", min(us) >= w - margin),
                      ("above", max(vs) <= margin), ("below", min(vs) >= h - margin)):
        if out:
            return side
    return "in" if whole and min(us) >= 0 and max(us) <= w and min(vs) >= 0 and max(vs) <= h else "cut"


_SIDES = {"left": "à esquerda", "right": "à direita", "above": "acima", "below": "abaixo", "behind": "atrás da câmera"}


def room_views(room_data: dict, library, cams) -> dict[str, tuple[str, set]]:
    """{prop id: (best view over the take, sides it was out by)}: "in" when it shows whole in some frame,
    "cut" when it only shows cut by an edge, "out" when no frame shows it."""
    out = {}
    for pl in boxes.placements(room_data, library):
        seen = {frame_view(cam, boxes.corners(pl), OUT_MARGIN_PX) for cam, _, _ in cams}
        out[pl.id] = ("in" if "in" in seen else "cut" if "cut" in seen else "out", seen - {"in", "cut"})
    return out


def room_cameras(scene, room, paths: dict) -> list:
    """One camera per distinct view of the room, with the static camera only once: [(camera, first
    frame in the room, last frame in the room)]."""
    camera = scene.data["camera"]
    if camera["rig"] == "static":
        return [(camera_at(camera, 0, room.frames), 0, room.frames - 1)]
    return [(camera_at(camera, k, room.frames, path=paths.get(room.id)), k, k) for k in range(room.frames)]


def _head_points(mark, height: float) -> list:
    x, y, z = mark
    half = HEAD_HALF_WIDTH * height
    low, top = y + HEAD_FROM * height, y + height
    return [(x, (low + top) / 2, z), *((x + dx, v, z) for dx in (-half, half) for v in (low, top))]


def room_findings(scene, room, paths: dict | None = None) -> list[BoxFinding]:
    """Every box warning of one room, in the order of the props."""
    paths = dolly.scene_paths(scene) if paths is None else paths
    size = room.data["size"]
    pls = boxes.placements(room.data, scene.library)
    by_id = {pl.id: pl for pl in pls}
    cams = room_cameras(scene, room, paths)
    front = front_props(room.data)
    start, end = room.start_frame, room.end_frame - 1
    views = room_views(room.data, scene.library, cams)
    out = []

    def add(code, pl, detail, first=start, last=end, **kw):
        out.append(BoxFinding(code, room.index, pl.index, pl.id, detail, first, last, **kw))

    for i, pl in enumerate(pls):
        view, sides = views[pl.id]
        if view == "out" and (pl.parent is None or views[pl.parent][0] != "out"):
            add("prop.out_of_frame", pl, "fica " + " e ".join(_SIDES[s] for s in _SIDES if s in sides), in_frame=False)
        for wall, depth, cut in wall_crossings(pl, size):
            seen = [(a, b) for cam, a, b in cams if in_frame(cam, cut)]
            first, last = (start + seen[0][0], start + seen[-1][1]) if seen else (start, end)
            add("prop.box_out_of_room", pl, f"{wall}: {depth * 100:.0f} cm para fora, "
                + ("e o corte aparece no quadro" if seen else "fora do quadro"), first, last, metres=depth, in_frame=bool(seen))
        for other in pls[i + 1:]:
            if _flat(pl) or _flat(other) or related(pl, other, by_id):
                continue
            depth = penetration(pl, other)
            if depth > OVERLAP_TOLERANCE_M:
                add("prop.overlap", other, f"entra {depth * 100:.0f} cm em {pl.id!r}", metres=depth, other=pl.id)
        for person in room.data.get("cast", []):
            height = float(person.get("height", R.TYPICAL_PERSON_HEIGHT_M))
            mark = person["mark"]
            if not _flat(pl) and pl.at[1] < mark[1] + height - OVERLAP_TOLERANCE_M and pl.top > mark[1] + OVERLAP_TOLERANCE_M:
                gap = person_distance(pl, mark)
                if gap < PERSON_RADIUS_M:
                    add("prop.person_overlap", pl, f"a {gap * 100:.0f} cm da marca de {person['slot']!r}",
                        metres=PERSON_RADIUS_M - gap, other=person["slot"])
            head = _head_points(mark, height)
            seen = [(a, b) for cam, a, b in cams if any(_blocks(pl, cam.position, p) for p in head)]
            if seen:
                add("prop.front_hides_head" if pl.id in front else "prop.hides_person", pl, f"cabeça de {person['slot']!r}",
                    start + seen[0][0], start + seen[-1][1], other=person["slot"])
    return out
