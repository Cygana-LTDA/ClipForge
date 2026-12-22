"""Occlusion masks of a render: one PNG per take with furniture in front of the person (`props[].front`,
docs/index.html#cenario-3d-frente).

The mask is the same for every level that needs it: 1080x1920, drawn by the Workbench (builder/mask.py) in a
session of its own, so it neither depends on the engine of the room nor on the frames asked. Its cache key
is the take hash plus the pinned versions. The sketch and the animatic (N1, N2) have none: they show no
finished person. A clean plate has none either.

It is an auxiliary file (`<stem>-mascara-<sala>.png`, `masks[]` in the manifest), never a piece: the
approval and the ad read the room from `mp4` and take the mask only to put the furniture back over her.
"""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

from scene3d.builder import plan
from scene3d.library.imagesize import image_info
from scene3d.validate import registry as R
from scene3d.validate.front import front_props
from scene3d.validate.issues import canonical_json

from .tools import ffmpeg_path

KEY_SCHEMA = "scene3d-mask-key/1"
PROFILES = ("N3", "N4", "N5", "N6", "N7")
# A mask that covers less than this of the frame shows no furniture: the counter is outside the frame.
MIN_SHARE = 0.002


class MaskError(RuntimeError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def key(take_hash: str) -> str:
    material = {"schema": KEY_SCHEMA, "take": take_hash, "blender": R.BLENDER_VERSION, "builder": R.BUILDER_VERSION,
                "size": [R.FRAME["width"], R.FRAME["height"]]}
    return hashlib.sha256(canonical_json(material)).hexdigest()


def rooms_with_front(doc: dict) -> list[str]:
    """Ids of the rooms of a valid document that need a mask, in order."""
    return [r["id"] for r in doc["rooms"] if front_props(r)]


def rendered_rooms(data: dict) -> set:
    """Ids of the rooms the profile's frames or range touch."""
    return {item["room"] for item in plan.work_frames(data)}


def session_input(data: dict, rooms: list[str]) -> dict:
    """The render input of the session that draws the masks of `rooms`: the first frame of each in the
    Workbench (a session has to render something) and `masks`."""
    from scene3d.validate.render_input import profile_block
    first = {r["id"]: r["startFrame"] for r in data["rooms"]}
    return {**data, "profile": profile_block("N1", frames=sorted(first[r] for r in rooms)), "masks": rooms}


def check(path: Path, room: str) -> float:
    """Share of the frame the mask covers; the builder's file is untrusted output."""
    if not path.is_file():
        raise MaskError("builder.mask_missing", f"sala {room!r}: o construtor não gravou a máscara do móvel da frente")
    w, h, _ = image_info(path)
    if (w, h) != (R.FRAME["width"], R.FRAME["height"]):
        raise MaskError("builder.mask_size", f"sala {room!r}: a máscara tem {w}x{h}; esperado 1080x1920")
    share = float(read(path).mean())
    if share < MIN_SHARE:
        raise MaskError("mask.empty", f"sala {room!r}: o móvel da frente não aparece no quadro ({share:.2%}): confira a "
                                      "posição dele e a câmera, ou tire front")
    return share


def read(path: Path, size: tuple[int, int] = (R.FRAME["width"], R.FRAME["height"])):
    """The mask as float (H, W) in 0-1, scaled to `size` (W, H)."""
    import numpy as np
    w, h = size
    run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(path), "-vf",
                          f"scale={w}:{h}:flags=area,format=gray", "-frames:v", "1", "-f", "rawvideo", "-"],
                         capture_output=True, timeout=120)
    if run.returncode != 0 or len(run.stdout) != w * h:
        raise MaskError("mask.unreadable", f"{path}: máscara ilegível (código {run.returncode})")
    return np.frombuffer(run.stdout, np.uint8).reshape(h, w).astype(np.float32) / 255.0


def of_manifest(manifest: dict) -> dict[str, Path]:
    """{room id: mask file} of a render manifest; {} when the piece has no furniture in front."""
    return {m["room"]: Path(m["file"]) for m in manifest.get("masks", [])}
