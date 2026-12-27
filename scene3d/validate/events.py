"""`rooms[].events[]`: what happens to the lights, and when: seconds from the start of the room, or a word of
its take (docs/index.html#cenario-3d-documento)."""
from __future__ import annotations

from typing import NamedTuple

from . import registry as R
from .fields import Checker, is_integer, is_number
from .scene import ResolvedEvent
from .timing import RoomTime

_EVENT = {"at", "do", "target", "duration"}


class Targets(NamedTuple):
    """What an event may name: a light of the room or a procedural prop with LEDs (its LEDs and those of the
    units mounted in it)."""
    lights: set
    leds: set


def check_events(c: Checker, room: dict, path: str, time: RoomTime, targets: Targets) -> list[ResolvedEvent]:
    events = []
    for j, ev in enumerate(c.items(room, "events", path, R.MAX_EVENTS, "eventos")):
        p = f"{path}/events/{j}"
        if not c.fields(ev, _EVENT, {"at", "do"}, p):
            continue
        do = c.enum(ev, "do", p, tuple(R.EVENT_ACTIONS), code="ref.action_unknown")
        if do:
            _check_target(c, ev, do, p, targets)
        dur = c.number(ev, "duration", p, 0.04, 60.0)
        if dur is None and do and "duration" not in ev:
            dur = R.EVENT_ACTIONS[do]["duration"]
        seconds, word = _check_moment(c, ev.get("at"), p + "/at", time)
        room_s = time.seconds
        if seconds is not None and dur is not None and room_s is not None and seconds + dur > room_s + 1e-9:
            c.iss.error("event.out_of_room", p + "/duration", f"o evento passa do fim da sala ({room_s} s)")
        if do and (seconds is not None or word is not None):
            target = ev.get("target") if R.EVENT_ACTIONS[do]["target"] else None
            events.append(ResolvedEvent(j, do, target, seconds, word, dur))
    return events


def _check_target(c: Checker, ev: dict, do: str, path: str, targets: Targets) -> None:
    p = path + "/target"
    if not R.EVENT_ACTIONS[do]["target"]:
        if "target" in ev:
            c.iss.error("field.unknown", p, f"{do!r} vale para o quadro inteiro e não tem target")
        return
    if "target" not in ev:
        c.iss.error("field.required", p, f"{do!r} precisa de target (id de uma luz da sala)")
        return
    target = ev["target"]
    light, led = (isinstance(target, str) and target in ids for ids in targets)
    if light and led:
        c.iss.error("ref.target_ambiguous", p, f"{target!r} é uma luz e um equipamento com LEDs; dê ids diferentes")
    elif not light and not led:
        names = sorted(targets.lights | targets.leds)
        c.iss.error("ref.target_unknown", p,
                    f"{target!r} não é uma luz nem um equipamento com LEDs desta sala ({', '.join(names) or 'nenhum'})")


def _check_moment(c: Checker, at, path: str, time: RoomTime) -> tuple[float | None, tuple[str, int] | None]:
    """(seconds, word) of an event's `at`: one of them, or neither when it is wrong."""
    if is_number(at):
        room_s = time.seconds
        if at < 0 or (room_s is not None and at >= room_s):
            c.iss.error("event.out_of_room", path, f"{at} s fica fora da sala (0 a {room_s} s)")
            return None, None
        return float(at), None
    if not isinstance(at, dict):
        c.iss.error("type.invalid", path, "segundos desde o início da sala ou {take, word}")
    elif c.fields(at, {"take", "word"}, {"take", "word"}, path):
        return None, _check_word(c, at, path, time)
    return None, None


def _check_word(c: Checker, at: dict, path: str, time: RoomTime) -> tuple[str, int] | None:
    take, word = at.get("take"), at.get("word")
    if take != time.take or time.take is None:
        c.iss.error("event.take_mismatch", path + "/take",
                    f"o evento ancora no take da própria sala ({time.take!r}); {take!r} não serve")
    elif not is_integer(word):
        c.iss.error("type.invalid", path + "/word", "índice da palavra, inteiro a partir de 0")
    elif time.edit is not None:
        k = time.edit.take(take)
        if not k.has_words:
            c.iss.error("ref.take_without_words", path + "/take", f"o take {take} não tem fala (audio {k.audio})")
        elif not (0 <= word < len(k.words)):
            c.iss.error("ref.word_out_of_range", path + "/word",
                        f"o take {take} tem {len(k.words)} palavras (índices 0 a {len(k.words) - 1})")
        else:
            return take, word
    return None
