"""The person of a 3D room follows its light (`cast[].relight` of the scene document,
docs/index.html#cenario-3d-luz-pessoa).

The room's render leaves, in its manifest, one RGB gain per frame and person (`relight[]`,
scene3d/render/relight.py): 255 with every light on, 0 in a blackout. The plate multiplies the cut-out by it
before composing, and the contact shadow weakens with it. The edit.json does not change: the switch lives in
the scene document, so a piece made before the field keeps its plates and their cache keys, and so does a take
whose light never changes.
"""
from __future__ import annotations

import json
from pathlib import Path

VERSION = 1


class LightMissing(RuntimeError):
    pass


def luma(gain) -> float:
    """How much light a gain leaves, 0-1: also how much of the contact shadow is left."""
    r, g, b = gain
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def follows(document: Path, take_id: str) -> tuple[str, list[tuple[str, bool]]]:
    """(room id, [(slot, follows the light)]) of the people of a take, in cast order. An unreadable document
    has none: scene3d_source.ensure_scene3d refuses it with the reason."""
    try:
        rooms = json.loads(document.read_text(encoding="utf-8")).get("rooms") or []
        room = next((r for r in rooms if r.get("take") == take_id), None)
        if room:
            return room["id"], [(p["slot"], p.get("relight") is True and p.get("mode", "layer") == "layer")
                                for p in room.get("cast") or []]
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        pass
    return "", []


class PersonLight:
    """The gains of one person in one take. `gains` is None while the room was not rendered (--plan)."""

    def __init__(self, take_id: str, room: str, slot: str, video: Path, at: int, count: int):
        """`at`: scene frame of the plate's first frame (before the room in the intro lead: its first gain
        holds); `count`: frames of the plate."""
        self.take, self.room, self.slot, self.gains = take_id, room, slot, None
        try:
            found = json.loads(video.with_suffix(".render.json").read_text(encoding="utf-8")).get("relight") or []
            entry = next((e for e in found if e["room"] == room and e["slot"] == slot), None)
            if entry:
                full = [(r, g, b) for n, r, g, b in entry["gains"] for _ in range(n)]
                first = at - int(entry["startFrame"])
                self.gains = [full[min(max(first + i, 0), len(full) - 1)] for i in range(count)]
        except (OSError, ValueError, AttributeError, TypeError, KeyError, IndexError):
            pass

    @property
    def neutral(self) -> bool:
        return self.gains is not None and all(g == (255, 255, 255) for g in self.gains)

    def identity(self) -> list:
        return ["light", VERSION, self.gains]

    def check(self) -> None:
        if self.gains is None:
            raise LightMissing(f"take {self.take}: a pessoa {self.slot!r} acompanha a luz da sala {self.room!r} (relight) e "
                               "o render não deixou a medida; rode o build sem --only para refazer a sala")

    def write(self, path: Path) -> Path:
        """The gains as raw RGB, one 2x2 frame each: the FFmpeg input of `chain`."""
        self.check()
        path.write_bytes(b"".join(bytes(g) * 4 for g in self.gains))
        return path

    @staticmethod
    def inputs(token: str, fps: int) -> list[str]:
        return ["-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size", "2x2", "-framerate", str(fps), "-i", token]


def take_lights(ed, k, frames: int, lead: int) -> list[PersonLight | None]:
    """One entry per takes[].layers: the light of the person in it, None for a plain layer, a person who does
    not follow the light and a take that never changes it. `frames` and `lead`: of the plate."""
    out: list[PersonLight | None] = [None] * len(k.layers or [])
    src = ed.sources.get(k.video_source)
    cut_out = [i for i, layer in enumerate(k.layers or []) if layer["matte"]]
    if src is None or src.kind != "scene3d" or not cut_out:
        return out
    room, people = follows(src.scene3d["document"], k.id)
    if not any(on for _, on in people):
        return out
    at = int(round(k.video_start * ed.fps)) - lead
    for i, (slot, on) in zip(cut_out, people):
        if on:
            light = PersonLight(k.id, room, slot, src.path, at, frames)
            out[i] = None if light.neutral else light
    return out


def chain(person: str, light_input: int, size: tuple[int, int], out: str) -> str:
    """[person] (opaque, `size`) times the gains of input `light_input`, as [out] in yuv444p. In RGB, 8 bits:
    the matrix is named both ways, or FFmpeg would guess one for each."""
    w, h = size
    return (f"[{person}]scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=gbrp[{out}p];"
            f"[{light_input}:v]scale={w}:{h}:flags=neighbor,format=gbrp[{out}g];"
            f"[{out}p][{out}g]blend=all_mode=multiply:shortest=1,"
            f"scale=out_color_matrix=bt709:out_range=tv,format=yuv444p[{out}]")
