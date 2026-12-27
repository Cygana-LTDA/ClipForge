"""The time of a scene: which takes of the edit.json it covers, how long each room lasts and where it starts.

The edit is the authority (docs/index.html#cenario-3d-regras): a room bound to a take lasts that take, and
only a room without speech carries `duration`. The rooms add up to the covered takes within one frame, and
a room bound to a take starts where that take starts.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath

from . import registry as R
from .edit import EditError, EditInfo, load_edit
from .fields import Checker
from .issues import Issues, pointer
from .scene import ResolvedRoom


@dataclass
class SceneTime:
    edit: EditInfo | None                          # None when it could not be read
    covered: list[str]                             # ids of the takes the scene covers, in the order of the edit
    room_of: dict = field(default_factory=dict)    # take -> id of the room that already has it


@dataclass
class RoomTime:
    take: str | None
    frames: int | None                             # None while the room's time is wrong
    edit: EditInfo | None

    @property
    def seconds(self) -> float | None:
        return self.frames / R.FRAME["fps"] if self.frames else None


def _edit_relative_path(v) -> bool:
    if not isinstance(v, str) or not v.endswith(".json"):
        return False
    return not (PureWindowsPath(v).is_absolute() or PurePosixPath(v).is_absolute() or PureWindowsPath(v).drive)


def check_timing(c: Checker, data: dict, edit: EditInfo | None, doc_path: Path | None) -> SceneTime:
    """`timing` and the edit it names; an `edit` the caller already read takes its place."""
    iss = c.iss
    timing = data.get("timing")
    if "timing" not in data or not c.fields(timing, {"edit", "takes"}, {"edit"}, "/timing"):
        return SceneTime(edit, [])
    if "edit" in timing and not _edit_relative_path(timing["edit"]):
        iss.error("value.invalid", "/timing/edit", "caminho relativo de um .json (o edit.json do anúncio)")
    elif edit is None and "edit" in timing:
        if doc_path is None:
            iss.error("edit.unreadable", "/timing/edit", "sem o caminho do documento, o edit.json não pode ser lido")
        else:
            try:
                edit = load_edit((Path(doc_path).parent / timing["edit"]).resolve())
            except EditError as e:
                iss.error("edit.invalid", "/timing/edit", f"edit.json inválido: {e}")
    if edit is None:
        return SceneTime(None, [])
    if edit.fps != R.FRAME["fps"]:
        iss.error("edit.invalid", "/timing/edit", f"o edit roda a {edit.fps} fps; o cenário é a {R.FRAME['fps']} fps")
    return SceneTime(edit, _covered_takes(iss, timing, edit))


def _covered_takes(iss: Issues, timing: dict, edit: EditInfo) -> list[str]:
    """`timing.takes`, or every take when it is absent or wrong (the wrong one is already an error)."""
    every = [k.id for k in edit.takes]
    if "takes" not in timing:
        return every
    tk = timing["takes"]
    if not (isinstance(tk, list) and tk and all(isinstance(x, str) for x in tk)):
        iss.error("type.invalid", "/timing/takes", "lista não vazia de ids de take")
        return every
    unknown = [x for x in tk if edit.take(x) is None]
    for j, x in enumerate(tk):
        if x in unknown:
            iss.error("ref.take_unknown", pointer("timing", "takes", j), f"o edit não tem o take {x!r}")
    if unknown:
        return every
    idx = [edit.take(x).index for x in tk]
    if idx != list(range(idx[0], idx[0] + len(idx))):
        iss.error("timing.takes_not_contiguous", "/timing/takes",
                  "os takes cobertos precisam ser seguidos e na ordem do edit")
        return every
    return list(tk)


def check_room_time(c: Checker, time: SceneTime, room: dict, path: str) -> RoomTime:
    """`take` or `duration` of one room, exactly one of them."""
    if "take" in room and "duration" in room:
        c.iss.error("room.take_and_duration", path,
                    "a sala com take dura o take (o edit é a autoridade de tempo); duration é só da sala sem fala")
        return RoomTime(room["take"], None, time.edit)
    if "take" in room:
        return _take_time(c.iss, time, room, path + "/take")
    if "duration" in room:
        d = c.number(room, "duration", path, *R.DURATION_RANGE_S)
        return RoomTime(None, None if d is None else int(round(d * R.FRAME["fps"])), time.edit)
    c.iss.error("room.timing_missing", path, "a sala precisa de take (sala com fala) ou duration (sala sem fala)")
    return RoomTime(None, None, time.edit)


def _take_time(iss: Issues, time: SceneTime, room: dict, path: str) -> RoomTime:
    take, edit = room["take"], time.edit
    if not isinstance(take, str):
        iss.error("type.invalid", path, "id de take do edit.json")
        return RoomTime(None, None, edit)
    if edit is None:                      # its own error is already there; the room is not blamed for it
        return RoomTime(take, None, None)
    k = edit.take(take)
    if k is None:
        iss.error("ref.take_unknown", path, f"o edit não tem o take {take!r}")
    elif take not in time.covered:
        iss.error("room.take_not_covered", path, f"o take {take!r} está fora de timing.takes")
    elif take in time.room_of:
        iss.error("room.take_duplicate", path, f"o take {take!r} já é da sala {time.room_of[take]!r}")
    else:
        time.room_of[take] = room.get("id")
        return RoomTime(take, k.frames, edit)
    return RoomTime(None, None, edit)


def lay_rooms(iss: Issues, rooms: list[ResolvedRoom], time: SceneTime) -> int:
    """Writes `start_frame` in each room, one after the other from the first covered take, checks them
    against the takes and returns the frames of the scene."""
    total = 0
    for r in rooms:
        r.start_frame = total
        total += r.frames
    offsets = {}
    spoken = 0
    for take in time.covered:
        offsets[take] = spoken
        spoken += time.edit.take(take).frames
    for r in rooms:
        if r.take is not None and abs(r.start_frame - offsets[r.take]) > 1:
            iss.error("timing.room_misaligned", pointer("rooms", r.index),
                      f"a sala {r.id!r} começa no quadro {r.start_frame} da cena, mas o take {r.take} "
                      f"começa no quadro {offsets[r.take]}: confira a ordem e as salas sem fala")
    if abs(total - spoken) > 1:
        fps = time.edit.fps
        iss.error("timing.total_mismatch", "/rooms",
                  f"as salas somam {total} quadros ({total / fps:.3f} s) e os takes cobertos "
                  f"({', '.join(time.covered)}) somam {spoken} ({spoken / fps:.3f} s); tolerância de 1 quadro")
    return total
