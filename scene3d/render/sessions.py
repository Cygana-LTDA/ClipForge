"""Long renders in pieces (F3, docs/modulo-cenario-3d.md 7.6, 7.10 and 7.11).

Two different units, on purpose:

- the CHUNK is one take (the part of the range inside one room): one MP4 in the cache under its
  key (take hash + profile + versions + frames inside the take + encoder). Changing a room changes
  only its take hash, and with the lateral dolly the hashes of the rooms it shifts, so only those
  chunks render again ("salvar só o take alterado");
- the SESSION is one Blender process: it renders one or more chunks that are next to each other
  and missing from the cache. group_sessions() decides with F0's cost of opening Blender
  (registry.SESSION_OPEN_SECONDS, REGIME_SECONDS_PER_FRAME, SESSION_MIN_WORK_FACTOR): a session
  takes the next chunk while its estimated render time is below the factor x the fixed cost. The
  long queue turn (and, from F3.5, the hand-over to a shorter job) happens between sessions; a
  session is never interrupted.
"""
from __future__ import annotations

from scene3d.validate import registry as R


def estimate_seconds(engine: str, frames: int) -> float:
    return frames * R.REGIME_SECONDS_PER_FRAME[engine]


def group_sessions(chunks: list[dict], engine: str) -> list[list[dict]]:
    """Chunks to render (scene order, each with "range": [first, end)) -> sessions. Only chunks
    whose ranges touch join (a cached take between two others splits them: a session renders one
    contiguous range of the scene)."""
    limit = R.SESSION_MIN_WORK_FACTOR * R.SESSION_OPEN_SECONDS[engine]
    groups: list[list[dict]] = []
    work = 0.0
    for c in chunks:
        n = c["range"][1] - c["range"][0]
        if groups and groups[-1][-1]["range"][1] == c["range"][0] and work < limit:
            groups[-1].append(c)
            work += estimate_seconds(engine, n)
            continue
        groups.append([c])
        work = estimate_seconds(engine, n)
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
