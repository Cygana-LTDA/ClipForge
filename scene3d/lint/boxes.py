"""World boxes of every prop of a room, catalog models and procedural equipment alike (pure Python).

Positions follow the builder (scene3d/builder/run.build_room): a prop with `parent` hangs on its
parent's slot through plan.child_transform, never through Blender parenting. The box of a prop is
its size (the catalog `size`, or the registry's for a procedural kind) times its uniform `scale`,
standing on its bottom centre and turned about +y, which is the only rotation of the contract.

Read by the text lint (text.py), the box warnings of the N0 (collision.py) and `author ls`.
"""
from __future__ import annotations

from dataclasses import dataclass

from scene3d.builder import equipment, plan
from scene3d.validate import registry as R


@dataclass
class Placement:
    index: int                  # position in the room's props[]
    id: str
    asset: object               # catalog.Asset, None for a procedural prop
    at: tuple                   # bottom centre, document axes
    rotation: float
    scale: float
    size: tuple = ()            # [w, d, h] in metres, before `scale`
    kind: str | None = None     # procedural kind, None for a catalog model
    parent: str | None = None

    @property
    def top(self) -> float:
        return self.at[1] + self.size[2] * self.scale


def prop_id(p: dict) -> str:
    """The id of a prop: explicit, or the name of what it shows (the validator refuses repeats)."""
    return p.get("id", p.get("asset", p.get("procedural")))


def prop_size(p: dict, library) -> tuple:
    if "procedural" in p:
        return tuple(float(v) for v in R.PROCEDURAL_PROPS[p["procedural"]]["size"])
    return tuple(library.get(p["asset"]).size)


def placements(room_data: dict, library) -> list[Placement]:
    """World placement of every prop of a room, in document order."""
    by_id: dict = {}
    placed: dict = {}
    out = []
    for j, p in enumerate(room_data.get("props", [])):
        pid = prop_id(p)
        rot = float(p.get("rotation", 0.0))
        scale = float(p.get("scale", 1.0))
        size = prop_size(p, library)
        if "parent" in p:
            par_at, par_rot, par_scale = placed[p["parent"]]
            parent = by_id[p["parent"]]
            if "slot" not in p:
                slot = (0.0, 0.0, 0.0)
            elif "procedural" in parent:
                slot = equipment.rack_slot_offset(size, int(p["slot"]))
            else:
                pa = library.get(parent["asset"])
                slot = plan.slot_offset(pa.slot_first, pa.slot_step, int(p["slot"]))
            at, rot = plan.child_transform(par_at, par_rot, par_scale, p.get("at", (0.0, 0.0, 0.0)), slot, rot)
        else:
            at = tuple(float(v) for v in p["at"])
        by_id[pid], placed[pid] = p, (at, rot, scale)
        out.append(Placement(j, pid, library.get(p["asset"]) if "asset" in p else None, at, rot, scale, size,
                             p.get("procedural"), p.get("parent")))
    return out


def corners(pl: Placement) -> list[tuple[float, float, float]]:
    """The 8 corners of the box, document axes."""
    w, d, h = (v * pl.scale for v in pl.size)
    out = []
    for x in (-w / 2, w / 2):
        for z in (-d / 2, d / 2):
            for y in (0.0, h):
                r = plan.rotate_y((x, y, z), pl.rotation)
                out.append((pl.at[0] + r[0], pl.at[1] + r[1], pl.at[2] + r[2]))
    return out
