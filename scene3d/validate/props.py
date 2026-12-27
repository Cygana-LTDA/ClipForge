"""`rooms[].props[]`: what each object is, its id, and where it goes (docs/index.html#cenario-3d-documento).

A prop is a catalog model (`asset`) or equipment modelled by code (`procedural`, registry
PROCEDURAL_PROPS), exactly one of them. `parent` hangs it on an earlier prop of the room: `at` is then an
offset from the parent's origin (default [0, 0, 0]) and `slot` picks one of the parent's slots (shelves of
a catalog asset, rack units of a procedural rack). Without parent, `at` is required and the prop must
stand inside the room. The fields of some props only: screen.py, parametric.py, front.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from scene3d.library.catalog import Library
from . import front, parametric, screen
from . import registry as R
from .assets import ASSET_RE, asset_ref
from .fields import Checker
from .scene import inside_room

_PROP = {"id", "asset", "procedural", "at", "rotation", "scale", "parent", "slot", "screen", "dims", "surface",
         "front"}


@dataclass
class _Placed:
    """A prop as the ones that hang on it see it."""
    id: str
    slots: int | None                    # how many it has; None when it takes nothing by slot
    rack: bool                           # its slots are the rack units of a procedural rack
    taken: dict = field(default_factory=dict)      # {U: id of the equipment in it}


@dataclass
class RoomProps:
    """The props of one room, as far as they were read."""
    library: Library
    assets: list[str] = field(default_factory=list)        # models and surfaces, as they come (repeated or not)
    models: list[str] = field(default_factory=list)        # one entry per instance: triangles count per instance
    procedural: list[str] = field(default_factory=list)    # one entry per procedural instance, likewise
    leds: set = field(default_factory=set)                 # procedural props an event may target (registry `leds`)
    placed: dict = field(default_factory=dict)             # id -> _Placed

    def place(self, prop: dict, pid, kind: str | None) -> None:
        """From here on the prop can be a parent. A repeated id (already an error) keeps the first one."""
        if not isinstance(pid, str):
            return
        if isinstance(prop.get("asset"), str):
            asset = self.library.get(prop["asset"])
            self.placed.setdefault(pid, _Placed(pid, asset.slots if asset else None, False))
        elif kind:
            slots = R.PROCEDURAL_PROPS[kind].get("slots")
            self.placed.setdefault(pid, _Placed(pid, slots, bool(slots)))
            if R.PROCEDURAL_PROPS[kind]["leds"]:
                self.leds.add(pid)


def check_props(c: Checker, library: Library, room: dict, path: str, size: list | None) -> RoomProps:
    found = RoomProps(library)
    for j, prop in enumerate(c.items(room, "props", path, R.MAX_PROPS, "objetos")):
        p = f"{path}/props/{j}"
        if not c.fields(prop, _PROP, set(), p):
            continue
        kind = _check_what(c, prop, p, found)
        pid = _check_id(c, prop, p, found)
        at = c.vec3(prop, "at", p)
        c.number(prop, "rotation", p, -360.0, 360.0)
        c.number(prop, "scale", p, 0.1, 10.0)
        _check_mount(c, prop, kind, p, found)
        if "parent" not in prop and "at" not in prop:
            c.iss.error("field.required", p + "/at", "objeto sem parent precisa de 'at'")
        if at and "parent" not in prop and size and not inside_room(at, size):
            c.iss.error("room.position_out_of_bounds", p + "/at", f"{at} fica fora da sala {size}")
        found.place(prop, pid, kind)
    return found


def _check_what(c: Checker, prop: dict, path: str, found: RoomProps) -> str | None:
    """What the prop is and the fields that depend on it. Returns its procedural kind, None for a model."""
    if ("asset" in prop) == ("procedural" in prop):
        c.iss.error("prop.asset_or_procedural", path, "o objeto precisa de 'asset' (catálogo) ou 'procedural' "
                                                      "(equipamento por código), um dos dois")
    model = asset_ref(c, found.library, prop["asset"], path + "/asset", "model") if "asset" in prop else None
    kind = c.enum(prop, "procedural", path, tuple(R.PROCEDURAL_PROPS), code="ref.procedural_unknown")
    screen.check(c, prop, kind, path)
    surface = parametric.check(c, prop, kind, path, lambda v, p: asset_ref(c, found.library, v, p, "material"))
    front.check(c, prop, kind, model, path)
    found.assets += [a for a in (model, surface) if a]
    if model:
        found.models.append(model)
    if kind:
        found.procedural.append(kind)
    return kind


def _prop_id(prop: dict):
    return prop.get("id", prop.get("asset", prop.get("procedural")))


def _check_id(c: Checker, prop: dict, path: str, found: RoomProps):
    pid = _prop_id(prop)
    if "id" in prop and (not isinstance(pid, str) or not ASSET_RE.match(pid)):
        c.iss.error("id.invalid", path + "/id", "id de objeto inválido")
    elif isinstance(pid, str) and pid in found.placed:
        c.iss.error("id.duplicate", *repeated(prop, path))
    return pid


def repeated(prop: dict, path: str) -> tuple[str, str]:
    """(path, message) of a prop whose name another prop of the room has: also what a base room says
    (scene3d/rooms/positions.py)."""
    return (path + ("/id" if "id" in prop else "/asset" if "asset" in prop else "/procedural"),
            f"objeto repetido {_prop_id(prop)!r} na sala; dê um id a cada cópia")


def _check_mount(c: Checker, prop: dict, kind: str | None, path: str, found: RoomProps) -> None:
    """What the prop hangs on, and whether the two go together."""
    pid = prop.get("parent")
    parent = found.placed.get(pid) if isinstance(pid, str) else None
    if "parent" in prop and parent is None:
        c.iss.error("ref.parent_unknown", path + "/parent", f"{pid!r} não é um objeto declarado antes nesta sala")
    mount = R.PROCEDURAL_PROPS[kind]["mount"] if kind else None
    in_rack = parent is not None and parent.rack
    if mount == "rack-cabling" and not in_rack:
        c.iss.error("prop.mount_mismatch", path + "/parent", f"{kind!r} vai dentro de um rack: parent precisa ser um rack")
    if in_rack and mount not in ("rack", "rack-cabling"):
        c.iss.error("prop.mount_mismatch", path + "/parent",
                    f"só equipamento de rack entra no rack {parent.id!r} "
                    f"({'um modelo do catálogo' if 'asset' in prop else repr(kind)} não é)")
    if "slot" in prop:
        if "parent" not in prop:
            c.iss.error("prop.slot_without_parent", path + "/slot", "slot só existe dentro de um parent")
        elif parent is not None:
            _check_slot(c, prop, kind, path, parent)
    elif in_rack and mount == "rack":
        c.iss.error("field.required", path + "/slot", f"equipamento no rack {parent.id!r} precisa de slot (a U de baixo)")


def _check_slot(c: Checker, prop: dict, kind: str | None, path: str, parent: _Placed) -> None:
    p = path + "/slot"
    spec = R.PROCEDURAL_PROPS[kind] if kind else None
    if spec and spec["mount"] == "rack-cabling":
        c.iss.error("prop.mount_mismatch", p, f"{kind!r} acompanha o rack inteiro e não tem slot")
        return
    if not parent.slots:
        c.iss.error("prop.parent_has_no_slots", p, f"o asset de {parent.id!r} não declara encaixes no catálogo")
        return
    slot = c.number(prop, "slot", path, 1, parent.slots, integer=True)
    if slot is None or not (parent.rack and spec and spec["mount"] == "rack"):
        return
    units = range(slot, slot + spec["units"])
    if units[-1] > parent.slots:
        c.iss.error("prop.slot_overflow", p,
                    f"{kind!r} ocupa {spec['units']}U a partir da U{slot}; o rack vai até a U{parent.slots}")
    elif any(u in parent.taken for u in units):
        other = next(parent.taken[u] for u in units if u in parent.taken)
        c.iss.error("prop.slot_overlap", p, f"a U{slot} do rack {parent.id!r} já é de {other!r}")
    else:
        parent.taken.update({u: _prop_id(prop) for u in units})
