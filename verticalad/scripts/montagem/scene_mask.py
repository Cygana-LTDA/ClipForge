"""The furniture of a 3D room that covers the filmed person (`props[].front` of the scene document,
docs/index.html#cenario-3d-frente).

The room's render leaves one occlusion mask per take (`masks[]` in its manifest: white where the counter
is). The plate composes the person over the room as always and then merges the room's own pixels back where
the mask is white. The edit.json does not change: the switch lives in the scene document, so a piece made
before the field keeps its plates and their cache keys.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

VERSION = 1
TOKEN = "<scene.mask>"
# The sketch and the animatic have no mask (scene3d/render/masks.py): they show no finished person.
NO_MASK_PROFILES = ("N1", "N2")


class MaskMissing(RuntimeError):
    pass


def _room_with_front(document: Path, take_id: str) -> str | None:
    """Id of the take's room when some furniture of it covers the person. An unreadable document is None:
    scene3d_source.ensure_scene3d refuses it with the reason."""
    try:
        rooms = json.loads(document.read_text(encoding="utf-8")).get("rooms") or []
        room = next((r for r in rooms if r.get("take") == take_id), None)
        if room and any(p.get("front") is True and "parent" not in p for p in room.get("props") or []):
            return room["id"]
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        pass
    return None


class SceneMask:
    """The mask of one take: `sha256` is None while the room was not rendered (build.py --plan)."""

    def __init__(self, take_id: str, room: str, video: Path):
        self.take, self.room, self.path, self.sha256 = take_id, room, None, None
        try:
            found = json.loads(video.with_suffix(".render.json").read_text(encoding="utf-8")).get("masks") or []
            entry = next((m for m in found if m.get("room") == room), None)
            if entry:
                self.path, self.sha256 = Path(entry["file"]), str(entry["sha256"])
        except (OSError, ValueError, AttributeError, TypeError, KeyError):
            pass

    def identity(self) -> list:
        return ["front", VERSION, self.sha256]

    def file(self) -> Path:
        """The mask on disk, still the one of the room's manifest."""
        if self.path is None or not self.path.is_file():
            raise MaskMissing(f"take {self.take}: a sala {self.room!r} tem um móvel na frente da pessoa (front) e o render "
                              "não deixou a máscara dele; rode o build sem --only para refazer a sala")
        if hashlib.sha256(self.path.read_bytes()).hexdigest() != self.sha256:
            raise MaskMissing(f"take {self.take}: {self.path} não é a máscara que o render da sala gravou")
        return self.path

    def inputs(self, fps: int) -> list[str]:
        return ["-loop", "1", "-framerate", str(fps), "-i", TOKEN]


def take_mask(ed, k) -> SceneMask | None:
    """The mask of a take that shows a person over a room with furniture in front of her, else None."""
    src = ed.sources.get(k.video_source)
    if src is None or src.kind != "scene3d" or src.scene3d["profile"] in NO_MASK_PROFILES:
        return None
    if not any(layer["matte"] for layer in k.layers or []):
        return None
    room = _room_with_front(src.scene3d["document"], k.id)
    return SceneMask(k.id, room, src.path) if room else None


def merge_chain(composed: str, room: str, mask_input: int, out: str) -> str:
    """[composed] with [room] back on top where the mask (FFmpeg input `mask_input`) is white. In 4:4:4: the
    edge of the counter is one pixel wide, and at half the chroma it would leave a coloured line."""
    return (f"[{composed}]format=yuv444p[{out}c];[{room}]format=yuv444p[{out}r];"
            f"[{mask_input}:v]format=gray,split=3[{out}1][{out}2][{out}3];"
            f"[{out}1][{out}2][{out}3]mergeplanes=0x001020:yuv444p[{out}m];"
            f"[{out}c][{out}r][{out}m]maskedmerge[{out}]")


def read(path: Path):
    """The mask as float (1920, 1080) in 0-1."""
    import subprocess

    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1920, 1080).astype(np.float32) / 255.0
