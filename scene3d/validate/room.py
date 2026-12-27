"""`rooms[]` of the scene document, one room at a time: its id, kit and size, surfaces and lights, and the
order in which its parts are checked. Each part reads what the ones before it found: the events name the
lights and the props, and everything with a place needs the size."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from scene3d.library.catalog import Library
from . import registry as R
from . import screen
from .assets import asset_ref, check_budget, room_budget
from .cast import check_cast
from .events import Targets, check_events
from .fields import Checker
from .issues import Issues, pointer
from .props import check_props
from .scene import ResolvedRoom, inside_room
from .timing import SceneTime, check_room_time

_ROOM = {"id", "kit", "seed", "size", "take", "duration", "surfaces", "props", "lights", "events", "cast"}
_ROOM_REQUIRED = {"id", "kit", "size"}
_LIGHT = {"id", "preset", "at"}

ID_RE = re.compile(R.ID_PATTERN)


@dataclass
class RoomContext:
    """What a room needs from the rest of the scene."""
    library: Library
    time: SceneTime
    environment: str | None              # the hdri of the look, counted in every room
    ids: set = field(default_factory=set)      # of the rooms before it


def check_room(c: Checker, scene: RoomContext, room, i: int) -> ResolvedRoom | None:
    """The room with its events and budget; None when anything in it is wrong. `start_frame` stays 0 until
    every room is known (timing.lay_rooms)."""
    p = pointer("rooms", i)
    n_before = len(c.iss.errors)
    if not c.fields(room, _ROOM, _ROOM_REQUIRED, p):
        return None
    _check_id(c.iss, room, p, scene.ids)
    kit, size = _check_kit(c, room, p)
    time = check_room_time(c, scene.time, room, p)
    surfaces = _check_surfaces(c, scene.library, room, p)
    props = check_props(c, scene.library, room, p, size)
    lights = _check_lights(c, room, p, size)
    events = check_events(c, room, p, time, Targets(lights, props.leds))
    check_cast(c, room, p, time.take, size)
    if len(c.iss.errors) > n_before or time.frames is None:
        return None
    assets = list(dict.fromkeys([*([scene.environment] if scene.environment else []), *surfaces, *props.assets]))
    budget = room_budget(scene.library, kit, assets, props.models, props.procedural,
                         [q["procedural"] for _, _, q, _ in screen.screens_of(room)])
    if not check_budget(c.iss, p, room["id"], budget):
        return None
    return ResolvedRoom(index=i, id=room["id"], take=time.take, start_frame=0, frames=time.frames, events=events,
                        assets=assets, budget=budget, data=room)


def _check_id(iss: Issues, room: dict, path: str, ids: set) -> None:
    rid = room.get("id")
    if not isinstance(rid, str) or not ID_RE.match(rid):
        iss.error("id.invalid", path + "/id", "id de sala: minúsculas, dígitos e '-', até 32")
    elif rid in ids:
        iss.error("id.duplicate", path + "/id", f"sala repetida {rid!r}")
    else:
        ids.add(rid)


def _check_kit(c: Checker, room: dict, path: str) -> tuple[str | None, list | None]:
    """(kit, size), each None when wrong: a size outside the kit judges no position."""
    kit = c.enum(room, "kit", path, tuple(R.KITS), code="ref.kit_unknown")
    c.number(room, "seed", path, 0, R.SEED_MAX, integer=True)      # of what is drawn at random (builder/plan.draw_key)
    size = c.vec3(room, "size", path)
    if size and kit:
        lo, hi = R.KITS[kit]["size"]["min"], R.KITS[kit]["size"]["max"]
        if any(not (lo[j] <= size[j] <= hi[j]) for j in range(3)):
            c.iss.error("value.out_of_range", path + "/size",
                        f"o kit {kit!r} aceita de {lo} a {hi} (largura, profundidade, altura)")
            size = None
    return kit, size


def _check_surfaces(c: Checker, library: Library, room: dict, path: str) -> list[str]:
    """The materials of the surfaces, in the registry's order."""
    p = path + "/surfaces"
    if "surfaces" not in room or not c.fields(room["surfaces"], set(R.SURFACES), set(), p):
        return []
    found = [asset_ref(c, library, room["surfaces"][s], f"{p}/{s}", "material") for s in R.SURFACES if s in room["surfaces"]]
    return [a for a in found if a]


def _check_lights(c: Checker, room: dict, path: str, size: list | None) -> set[str]:
    """The ids an event may target."""
    ids: set = set()
    for j, light in enumerate(c.items(room, "lights", path, R.MAX_LIGHTS, "luzes")):
        p = f"{path}/lights/{j}"
        if not c.fields(light, _LIGHT, {"preset"}, p):
            continue
        preset = c.enum(light, "preset", p, R.LIGHT_PRESETS, code="ref.light_unknown")
        lid = light.get("id", preset)
        if "id" in light and (not isinstance(lid, str) or not ID_RE.match(lid)):
            c.iss.error("id.invalid", p + "/id", "id de luz inválido")
        elif lid is not None and lid in ids:
            c.iss.error("id.duplicate", p + ("/id" if "id" in light else "/preset"),
                        f"luz repetida {lid!r}; dê um id a cada luz do mesmo preset")
        elif lid is not None:
            ids.add(lid)
        at = c.vec3(light, "at", p)
        if at and size and not inside_room(at, size):
            c.iss.error("room.position_out_of_bounds", p + "/at", f"{at} fica fora da sala {size}")
    return ids
