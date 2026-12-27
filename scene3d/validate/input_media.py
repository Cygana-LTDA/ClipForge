"""The recorded pictures of a render input: `people[]` (the filmed person of a cast entry) and `screens[]`
(the video on the screen of a prop), docs/index.html#cenario-3d-render-input.

Both are optional and additive: an input without them reads as in F1. In each entry `material` is what of
the recording decides pixels and enters the take hash (scene3d/person/footage.material,
scene3d/render/screens.materials), and `sequence` is the manifest of the PNGs the builder loads.
"""
from __future__ import annotations

from . import registry as R
from .fields import is_integer, is_number, is_vec3
from .issues import pointer

_PERSON = {"room", "slot", "mode", "material", "sequence"}
_PERSON_MATERIAL = {"slot", "mode", "fgr", "pha", "base", "pad", "lead", "frames", "size", "shown", "x", "y",
                    "alpha", "plane"}
# `follow` (optional): the depth of the soles at each frame, for the shadow plane of a layer with
# contactShadow (scene3d/person/stance.py). Absent, the plane stands still on the mark, as always.
_FOLLOW = {"eye", "rows", "scale"}
_SCREEN = {"room", "prop", "material", "sequence"}
_SCREEN_MATERIAL = {"prop", "video", "start", "end", "frames", "size"}


def check_people(c, data: dict, rooms: dict) -> None:
    """One entry per cast slot of a room (F2), with the room's take hash covering it. `c` is
    render_input.InputChecker and `rooms` {room id: (first scene frame, frames)}."""
    if "people" not in data:
        return
    people = data["people"]
    if not isinstance(people, list) or not people:
        c.iss.error("type.invalid", "/people", "lista não vazia (sem pessoa gravada, omita o campo)")
        return
    seen = set()
    for i, person in enumerate(people):
        p = pointer("people", i)
        if not c.fields(person, _PERSON, _PERSON, p):
            continue
        room, slot = person.get("room"), person.get("slot")
        if room not in rooms:
            c.iss.error("ref.room_unknown", p + "/room", f"{room!r} não é uma sala de rooms[]")
        if (room, slot) in seen:
            c.iss.error("id.duplicate", p + "/slot", "a mesma pessoa duas vezes na sala")
        seen.add((room, slot))
        if person.get("mode") not in R.CAST_MODES:
            c.iss.error("value.invalid", p + "/mode", f"modo: {', '.join(R.CAST_MODES)}")
        _check_person_material(c, person, p + "/material", rooms[room][1] if room in rooms else None)
        c.file_ref(person.get("sequence"), p + "/sequence")


def _check_person_material(c, person: dict, path: str, room_frames: int | None) -> None:
    m = person.get("material")
    if not c.fields(m, _PERSON_MATERIAL | {"follow"}, _PERSON_MATERIAL, path):
        return
    if m.get("slot") != person.get("slot") or m.get("mode") != person.get("mode"):
        c.iss.error("value.invalid", path, "slot e mode do material diferem da pessoa")
    for k in ("fgr", "pha"):
        c.sha256(m, k, path)
    plane = m.get("plane")
    if not (isinstance(plane, list) and len(plane) == 4 and all(is_vec3(corner) for corner in plane)):
        c.iss.error("type.invalid", path + "/plane", "quatro cantos [x, y, z]")
    if not is_integer(m.get("frames")) or (room_frames is not None and m["frames"] != room_frames):
        c.iss.error("value.invalid", path + "/frames", "os quadros do take da sala")
    if "follow" in m and c.fields(m["follow"], _FOLLOW, _FOLLOW, path + "/follow"):
        wrong = _follow_problem(m["follow"], m.get("frames")) or ("só no modo layer" if m.get("mode") != "layer" else None)
        if wrong:
            c.iss.error("value.invalid", path + "/follow", wrong)


def _follow_problem(follow: dict, frames) -> str | None:
    number = lambda v, low, high: is_number(v) and low <= v <= high      # noqa: E731
    eye, rows, scale = follow["eye"], follow["rows"], follow["scale"]
    if not (isinstance(eye, list) and len(eye) == 3 and all(number(v, -1000, 1000) for v in eye)):
        return "eye: a câmera, [x, y, z]"
    if not (isinstance(rows, list) and len(rows) >= 2 and all(
            isinstance(r, list) and len(r) == 2 and number(r[0], 0, 1) and number(r[1], 0.5, 2) for r in rows)):
        return "rows: [[fração da altura, escala], ...], escala de 0,5 a 2"
    if rows[0][0] != 0 or rows[-1][0] != 1 or any(a[0] >= b[0] for a, b in zip(rows, rows[1:])):
        return "rows: frações crescentes, de 0 a 1"
    if not (isinstance(scale, list) and len(scale) == frames and all(number(v, 0.5, 2) for v in scale)):
        return "scale: um número de 0,5 a 2 por quadro do take"
    return None


def check_screens(c, data: dict, rooms: dict) -> None:
    """One entry per prop of a room with a live screen (arguments as in check_people)."""
    if "screens" not in data:
        return
    screens = data["screens"]
    if not isinstance(screens, list) or not screens:
        c.iss.error("type.invalid", "/screens", "lista não vazia (sem tela viva, omita o campo)")
        return
    seen = set()
    for i, s in enumerate(screens):
        p = pointer("screens", i)
        if not c.fields(s, _SCREEN, _SCREEN, p):
            continue
        room, prop = s.get("room"), s.get("prop")
        if not isinstance(room, str) or room not in rooms:
            c.iss.error("ref.room_unknown", p + "/room", f"{room!r} não é uma sala de rooms[]")
            continue
        if not isinstance(prop, str) or (room, prop) in seen:
            c.iss.error("id.duplicate", p + "/prop", "id de objeto, uma vez por sala")
            continue
        seen.add((room, prop))
        _check_screen_material(c, s, p + "/material", rooms[room][1])
        c.file_ref(s.get("sequence"), p + "/sequence")


def _check_screen_material(c, entry: dict, path: str, room_frames: int) -> None:
    m = entry.get("material")
    if not c.fields(m, _SCREEN_MATERIAL, _SCREEN_MATERIAL, path):
        return
    if m.get("prop") != entry["prop"]:
        c.iss.error("value.invalid", path + "/prop", "o material é de outro objeto")
    c.sha256(m, "video", path)
    if not is_integer(m.get("frames")) or m["frames"] != room_frames:
        c.iss.error("value.invalid", path + "/frames", "os quadros da sala")
    for k in ("start", "end"):
        v = m.get(k)
        if not (k == "end" and v is None) and (not is_number(v) or v < 0):
            c.iss.error("value.invalid", path + f"/{k}", "segundos do vídeo, a partir de 0")
    if not (isinstance(m.get("size"), list) and len(m["size"]) == 2 and all(is_integer(v) and v > 0 for v in m["size"])):
        c.iss.error("type.invalid", path + "/size", "[largura, altura] em px")
