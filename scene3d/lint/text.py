"""Visible text of catalog models, projected on every frame (docs/index.html#cenario-3d-catalogo).

The module forbids a legible third-party brand in the piece. A catalog model whose texture carries
text records it in `text` (catalog.py): `brand` (a third-party mark or not) and `glyph`, the height
in metres of its largest letter. Here that glyph is projected on every frame of the room, as the
N0 lint does for the person: its height in pixels of the 1080x1920 frame is

    focal_px * glyph * prop scale / depth

with `depth` the distance along the view axis of the NEAREST corner of the prop's catalog box,
so the number is an upper bound (the text may sit on a farther face). A frame counts only when
the box reaches the frame. Above registry.TEXT_MAX_GLYPH_PX the text may be read:

- brand: error of the validator (`prop.brand_legible`), the render never sees it;
- other text (a printed warning, a fictional mark): warning of the N0 lint (`prop.text_legible`)
  for the user to judge.

The boxes come from boxes.py, which places every prop where the builder does.
"""
from __future__ import annotations

from dataclasses import dataclass

from scene3d.validate import registry as R

from . import boxes
from .boxes import Placement, corners
from .projection import NEAR_M, camera_at, focal_px


@dataclass
class TextRun:
    room: str
    take: str | None
    room_index: int
    prop_index: int
    prop: str
    asset: str
    brand: bool
    first: int                  # scene frames, inclusive
    last: int
    px: float                   # largest glyph height in the run, px of the 1080x1920 frame


def placements(room_data: dict, library) -> list[Placement]:
    """World placement of every catalog prop of a room (the procedural ones carry no third-party text
    by construction, scene3d/builder/equipment.py)."""
    return [pl for pl in boxes.placements(room_data, library) if pl.asset is not None]


def glyph_px(cam, pts, glyph_m: float, width: int, height: int) -> float | None:
    """Projected height of the glyph at the nearest corner; None when the box misses the frame."""
    proj = [cam.project(p, width, height) for p in pts]
    front = [(u, v, dep) for u, v, dep in proj if dep > NEAR_M]
    if not front:
        return None
    us = [u for u, _, _ in front]
    vs = [v for _, v, _ in front]
    if max(us) < 0 or min(us) > width or max(vs) < 0 or min(vs) > height:
        return None
    if len(front) < len(proj):
        depth = NEAR_M                   # the box crosses the lens plane: as close as it gets
    else:
        depth = min(dep for _, _, dep in front)
    return focal_px(cam.focal_mm, width, height) * glyph_m / depth


def text_runs(scene, paths: dict | None = None) -> list[TextRun]:
    """Runs of frames where the text of a catalog prop passes registry.TEXT_MAX_GLYPH_PX.
    `paths`: scene3d.lint.dolly.scene_paths(scene) on the lateral dolly."""
    from . import dolly
    if paths is None:
        paths = dolly.scene_paths(scene)
    camera = scene.data["camera"]
    w, h = R.FRAME["width"], R.FRAME["height"]
    out = []
    for room in scene.rooms:
        texted = [pl for pl in placements(room.data, scene.library) if pl.asset.has_text]
        if not texted:
            continue
        static = camera["rig"] == "static"
        cams = [camera_at(camera, 0, room.frames)] if static else \
            [camera_at(camera, i, room.frames, path=paths.get(room.id)) for i in range(room.frames)]
        for pl in texted:
            pts = corners(pl)
            glyph = pl.asset.text_glyph * pl.scale
            per_cam = [glyph_px(c, pts, glyph, w, h) for c in cams]
            series = per_cam * room.frames if static else per_cam
            run = None
            for k, px in enumerate(series):
                f = room.start_frame + k
                if px is not None and px > R.TEXT_MAX_GLYPH_PX:
                    if run is None:
                        run = TextRun(room.id, room.take, room.index, pl.index, pl.id, pl.asset.id,
                                      bool(pl.asset.text_brand), f, f, px)
                    else:
                        run.last, run.px = f, max(run.px, px)
                elif run is not None:
                    out.append(run)
                    run = None
            if run is not None:
                out.append(run)
    return out
