"""`props[].front`: the furniture the filmed person stands behind (docs/index.html#cenario-3d-frente).

    {"id": "balcao", "procedural": "balcao", "at": [0, 0, -1.0], "dims": [2.0, 0.5, 0.97], "front": true}

In layer mode the ad composes the person over the finished room, so she shows in front of everything in it.
A prop with `front: true` is put back over her: the render command draws an occlusion mask (one per take,
render/masks.py and builder/mask.py) and whoever composes merges the room's own pixels back where the mask is
white. What hangs on that prop (`parent`) covers her too, unless it says `front: false` (a sheet of paper
her hands rest on).

The mask ends at the FRONT edge of the top: over the top itself the same pixel may be a hand, which must
show, or a hip, which should not, and nothing in the recording tells them apart (lint: person.top_strip).

Refused instead of silently wrong: a camera that moves (the mask is one still per take), furniture one sees
through (the recording has no legs to show between the feet of a workbench, and the mask of glass would
hide her), a room without a person in layer mode, and a prop that is not wholly between her and the camera.
"""
from __future__ import annotations

from . import registry as R
from .issues import Issues, pointer

# Closed and opaque from the floor to the top. A catalog model enters SOLID_MODELS only after its mask was
# looked at: the catalog does not say whether a model is hollow or has glass.
SOLID_KINDS = ("balcao", "caixa")
SOLID_MODELS: tuple = ()


def _pid(p: dict) -> str:
    return p.get("id", p.get("asset", p.get("procedural")))


def front_props(room_data: dict) -> dict[str, bool]:
    """{prop id: stands on the floor} of what covers the person in a valid room; {} when nothing does."""
    out: dict[str, bool] = {}
    for p in room_data.get("props", []):
        if "parent" in p:
            if p["parent"] in out and p.get("front", True):
                out[_pid(p)] = False
        elif p.get("front") is True:
            out[_pid(p)] = True
    return out


def check(c, prop: dict, kind: str | None, asset: str | None, path: str) -> None:
    """The `front` of one prop by itself. `c` is document._Checker."""
    if "front" not in prop:
        return
    p, v = path + "/front", prop["front"]
    if not isinstance(v, bool):
        c.iss.error("type.invalid", p, "precisa ser true ou false")
        return
    if "parent" in prop or not v:
        return
    if (kind is not None and kind not in SOLID_KINDS) or (asset is not None and asset not in SOLID_MODELS):
        c.iss.error("prop.front_not_solid", p,
                    f"{kind or asset!r} não pode cobrir a pessoa: móvel vazado, de vidro ou não conferido deixaria ver "
                    f"as pernas que a gravação não tem. Use: {', '.join((*SOLID_KINDS, *SOLID_MODELS))}")


def check_scene(iss: Issues, scene) -> bool:
    """The rules that need the whole room, on a resolved scene."""
    from scene3d.lint import boxes          # lazy: scene3d.lint imports this package
    n = len(iss.errors)
    for room in scene.rooms:
        props = room.data.get("props", [])
        at = lambda j: pointer("rooms", room.index, "props", j) + "/front"      # noqa: E731
        front = front_props(room.data)
        for j, p in enumerate(props):
            if p.get("front") is True and "parent" in p and _pid(p) not in front:
                iss.error("prop.front_parent", at(j), f"{_pid(p)!r} acompanha {p['parent']!r}, que não está na frente "
                                                      "da pessoa: ponha front no móvel do chão")
        floor = [pl for pl in boxes.placements(room.data, scene.library) if front.get(pl.id)]
        if not floor:
            continue
        rig = scene.data["camera"]["rig"]
        if rig != "static":
            iss.error("prop.front_needs_static", at(floor[0].index),
                      f"a máscara do móvel da frente é um quadro parado por take: com a câmera {rig!r} o corte andaria "
                      "sobre a pessoa. Use a câmera static nesta cena ou tire front")
            continue
        people = [q for q in room.data.get("cast", []) if q["mode"] == "layer"]
        if not people:
            iss.error("prop.front_without_person", at(floor[0].index),
                      "front só vale na sala com pessoa em camada (o cartão já é um objeto da sala)")
            continue
        for pl in floor:
            back = min(z for _, _, z in boxes.corners(pl))
            for q in people:
                if back <= q["mark"][2]:
                    iss.error("prop.front_behind_person", at(pl.index),
                              f"{pl.id!r} vai até z {back:.2f} m e a marca de {q['slot']!r} é z {q['mark'][2]:g} m: o móvel "
                              "da frente fica inteiro entre a pessoa e a câmera")
    return len(iss.errors) == n


def top_strip(scene, room) -> list[tuple[str, str, float, float]]:
    """[(prop id, cast slot, strip in output pixels, depth of the top in metres)]: how much of the top shows
    between its back and its front edge in the person's column, where the body behind it stays visible."""
    from scene3d.lint import boxes
    from scene3d.lint.projection import camera_at
    front = front_props(room.data)
    if not front:                                    # and the camera may be one that needs the room's path
        return []
    cam = camera_at(scene.data["camera"], 0, 1)
    out = []
    for pl in boxes.placements(room.data, scene.library):
        if not front.get(pl.id):
            continue
        zs = [z for _, _, z in boxes.corners(pl)]
        for q in room.data["cast"]:
            if q["mode"] != "layer":
                continue
            rows = [cam.project((q["mark"][0], pl.top, z), R.FRAME["width"], R.FRAME["height"]) for z in (min(zs), max(zs))]
            if rows[1][2] <= 0.1:                    # the front edge is under or behind the lens
                continue
            back, edge = (min(R.FRAME["height"], r[1]) for r in rows)
            out.append((pl.id, q["slot"], max(0.0, edge - back), max(zs) - min(zs)))
    return out
