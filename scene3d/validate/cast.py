"""`rooms[].cast[]`: the filmed people of a room (docs/index.html#cenario-3d-documento)."""
from __future__ import annotations

import re

from . import registry as R
from .fields import Checker, is_integer, is_number
from .scene import inside_room

_CAST = {"slot", "take", "mode", "mark", "height", "contactShadow", "relight", "recordedWidth"}

SLOT_RE = re.compile(R.SLOT_PATTERN)


def check_cast(c: Checker, room: dict, path: str, take: str | None, size: list | None) -> None:
    """`take` and `size`: the room's, None when it has none or it is wrong."""
    slots: set = set()
    for j, person in enumerate(c.items(room, "cast", path, R.MAX_CAST, "pessoas")):
        p = f"{path}/cast/{j}"
        if not c.fields(person, _CAST, {"slot", "take", "mode", "mark"}, p):
            continue
        _check_slot(c, person, p, slots)
        c.enum(person, "mode", p, R.CAST_MODES)
        if "take" in person:
            if take is None and "duration" in room:
                c.iss.error("cast.room_without_take", p + "/take", "a imagem da pessoa vem de um take; a sala sem fala não tem take")
            elif person["take"] != take:
                c.iss.error("cast.take_mismatch", p + "/take", f"a pessoa vem do take da sala ({take!r})")
        mark = c.vec3(person, "mark", p)
        if mark and size and not inside_room(mark, size):
            c.iss.error("room.position_out_of_bounds", p + "/mark", f"{mark} fica fora da sala {size}")
        c.number(person, "height", p, *R.PERSON_HEIGHT_RANGE_M)
        _check_contact(c, person, p)
        _check_relight(c, person, p)
        _check_recorded_width(c, person, p)


def _check_slot(c: Checker, person: dict, path: str, slots: set) -> None:
    slot = person.get("slot")
    if not isinstance(slot, str) or not SLOT_RE.match(slot):
        c.iss.error("id.invalid", path + "/slot", "nome do lugar: minúsculas, dígitos, '_' e '-'")
    elif slot in slots:
        c.iss.error("id.duplicate", path + "/slot", f"lugar repetido {slot!r}")
    else:
        slots.add(slot)


def _check_contact(c: Checker, person: dict, path: str) -> None:
    """`contactShadow`: true, false or {strength, direction}. The same rule as the ad's
    contact_shadow.settings, which draws it (a test compares them): this package imports no numpy."""
    value = person.get("contactShadow")
    if "contactShadow" not in person or isinstance(value, bool):
        pass
    elif isinstance(value, dict):
        p = path + "/contactShadow"
        c.fields(value, {"strength", "direction"}, set(), p)
        c.number(value, "strength", p, 0, 1)
        way = value.get("direction", [0, 0])
        if not (isinstance(way, list) and len(way) == 2 and all(is_number(v) and -1 <= v <= 1 for v in way)):
            c.iss.error("value.invalid", p + "/direction", "precisa ser [x, y], de -1 a 1 (direita e para a câmera)")
    else:
        c.iss.error("type.invalid", path + "/contactShadow", "precisa ser true, false ou {strength, direction}")
    if value not in (None, False) and person.get("mode") == "card":
        c.iss.error("cast.contact_needs_layer", path + "/contactShadow",
                    "a sombra de contato é da pessoa em camada; no cartão a sombra já é da sala")


def _check_relight(c: Checker, person: dict, path: str) -> None:
    """`relight`: true or false. The room stays the same, so the field is not in the take hash; the approval
    covers it (scene3d/approval/hashes.py)."""
    if "relight" in person and not isinstance(person["relight"], bool):
        c.iss.error("type.invalid", path + "/relight", "precisa ser true ou false")
    elif person.get("relight") and person.get("mode") == "card":
        c.iss.error("cast.relight_needs_layer", path + "/relight",
                    "acompanhar a luz da sala é da pessoa em camada; tire relight ou use mode layer")


def _check_recorded_width(c: Checker, person: dict, path: str) -> None:
    """`recordedWidth`: px of the recording as filmed, written by `scene3d.person fit` for the N0's
    `person.enlarged`. It changes no pixel: neither the take hash nor the approval covers it."""
    if "recordedWidth" not in person:
        return
    low, high = R.RECORDED_WIDTH_RANGE_PX
    value = person["recordedWidth"]
    if not is_integer(value):
        c.iss.error("type.invalid", path + "/recordedWidth", "precisa ser um número inteiro de px")
    elif not low <= value <= high:
        c.iss.error("value.out_of_range", path + "/recordedWidth", f"precisa ficar entre {low} e {high} px")
    elif person.get("mode") == "card":
        c.iss.error("cast.recorded_width_needs_layer", path + "/recordedWidth",
                    "a largura da gravação serve ao aviso da pessoa em camada; tire recordedWidth ou use mode layer")
