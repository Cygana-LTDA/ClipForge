"""The resolved scene: what a valid document becomes (document.py), with the rooms laid in frames.

Coordinates (metres, Y up): x to the right, y up from the floor, z towards
the camera. A room spans x in [-width/2, width/2], y in [0, height], z in [-depth, 0]; z = 0 is
its open fourth wall. Props, lights and cast marks are in the room's own frame.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from scene3d.library.catalog import Library
from .edit import EditInfo


@dataclass
class ResolvedEvent:
    index: int
    do: str
    target: str | None
    seconds: float | None          # relative to the room start, when given in seconds
    word: tuple[str, int] | None   # (take, word index), when anchored to a word
    duration: float | None


@dataclass
class ResolvedRoom:
    index: int
    id: str
    take: str | None
    start_frame: int               # relative to the scene start (first covered take)
    frames: int
    events: list[ResolvedEvent] = field(default_factory=list)
    assets: list[str] = field(default_factory=list)
    budget: dict = field(default_factory=dict)    # {"texture2k", "triangles"} (registry.ROOM_BUDGET)
    data: dict = field(default_factory=dict)

    @property
    def end_frame(self) -> int:
        return self.start_frame + self.frames


@dataclass
class ResolvedScene:
    data: dict
    fps: int
    total_frames: int
    covered_takes: list[str]
    scene_start_frame: int          # output frame of the ad where the scene starts
    rooms: list[ResolvedRoom]
    edit: EditInfo
    library: Library

    def room_of_take(self, take_id: str) -> ResolvedRoom | None:
        return next((r for r in self.rooms if r.take == take_id), None)


def inside_room(p: list[float], size: list[float], eps: float = 1e-6) -> bool:
    w, d, h = size
    return (-w / 2 - eps <= p[0] <= w / 2 + eps and -eps <= p[1] <= h + eps and -d - eps <= p[2] <= eps)
