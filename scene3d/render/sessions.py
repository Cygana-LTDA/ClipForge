"""Long renders in pieces (F3, docs/index.html#cenario-3d-render and #fila-recursos).

Two different units, on purpose:

- the CHUNK is one take (the part of the range inside one room): one MP4 in the cache under its
  key (take hash + profile + versions + frames inside the take + encoder). Changing a room changes
  only its take hash, and with the lateral dolly the hashes of the rooms it shifts, so only those
  chunks render again ("salvar só o take alterado");
- the SESSION is one Blender process: it renders one or more chunks that are next to each other
  and missing from the cache. group_sessions() decides with F0's cost of opening Blender
  (registry.SESSION_OPEN_SECONDS, REGIME_SECONDS_PER_FRAME, SESSION_MIN_WORK_FACTOR): a session
  takes the next chunk while its estimated render time is below the factor x the fixed cost. The
  long queue turn and the hand-over to a shorter job (F3.5) happen between sessions; a session is
  never interrupted, and its Blender process has ended (VRAM free) before anyone else starts.

The factor, reviewed in F3.5 with F0's numbers (registry.SESSION_MIN_WORK_FACTOR): a join saves one
fixed cost and can make a preview that arrives meanwhile wait for one more take. Cycles never joins
(one second of take is 30 x 6.12 s = 184 s, far above 10 x 3.5 s), so N7 hands over after every
take; in EEVEE (N6) a session takes the next take only while its work is under 25 s (83 frames, 2.8 s
of take), so it lasts at most that plus one take, and the fixed cost stays under ~10% of it. A
lower factor would save a preview a few seconds and raise the fixed cost of short takes past 10%.
"""
from __future__ import annotations

from scene3d.validate import registry as R


def estimate_seconds(engine: str, frames: int) -> float:
    return frames * R.REGIME_SECONDS_PER_FRAME[engine]


def room_frames(group: list[dict]) -> dict[str, int]:
    """{room: frames} of one session, what render/timings.py forecasts. The forecast is the queue's
    estimate before the first session ends (F3.5); after it, the time measured in this run replaces it."""
    return {c["room"]: c["range"][1] - c["range"][0] for c in group}


def group_sessions(chunks: list[dict], engine: str, frame_seconds=None) -> list[list[dict]]:
    """Chunks to render (scene order, each with "range": [first, end)) -> sessions. Only chunks
    whose ranges touch join (a cached take between two others splits them: a session renders one
    contiguous range of the scene). `frame_seconds(room)` gives the measured time of the room
    (render/timings.py), F0's table without it. The limit stays on F0's fixed cost: a room slow to
    open must not lengthen the sessions a waiting preview has to sit through."""
    limit = R.SESSION_MIN_WORK_FACTOR * R.SESSION_OPEN_SECONDS[engine]
    groups: list[list[dict]] = []
    work = 0.0
    for c in chunks:
        n = c["range"][1] - c["range"][0]
        cost = n * frame_seconds(c["room"]) if frame_seconds else estimate_seconds(engine, n)
        if groups and groups[-1][-1]["range"][1] == c["range"][0] and work < limit:
            groups[-1].append(c)
            work += cost
            continue
        groups.append([c])
        work = cost
    return groups


def session_name(group: list[dict]) -> str:
    names = [c["take"] or c["room"] for c in group]
    return f"take {names[0]}" if len(names) == 1 else "takes " + ", ".join(names)


def range_of_takes(rooms: list[dict], takes: list[str]) -> list[int]:
    """[first, end) of the scene covering the listed takes (or rooms without a take, by id). The
    rooms must follow each other: a range is contiguous. `rooms`: [{"id", "take", "startFrame",
    "frames"}] (render input rooms)."""
    wanted = set(takes)
    picked = [i for i, r in enumerate(rooms) if r["id"] in wanted or (r["take"] is not None and r["take"] in wanted)]
    names = {r["id"] for r in rooms} | {r["take"] for r in rooms if r["take"]}
    unknown = sorted(wanted - names)
    if unknown:
        raise ValueError(f"take(s) fora da cena: {', '.join(unknown)}")
    if picked != list(range(picked[0], picked[-1] + 1)):
        raise ValueError("os takes pedidos precisam ser seguidos na cena (um intervalo só)")
    first, last = rooms[picked[0]], rooms[picked[-1]]
    return [first["startFrame"], last["startFrame"] + last["frames"]]
