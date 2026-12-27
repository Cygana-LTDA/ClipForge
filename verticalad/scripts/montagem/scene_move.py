"""The filmed person during the push-in of a 3D room (rig "push-in" of the scene document,
docs/index.html#cenario-3d-aproximacao).

The camera advances along its own axis and the person stands on a plane parallel to the picture, at the
depth of her floor mark. So the exact picture of her is the layer enlarged about the centre of the frame by
depth(document camera) / depth(this frame): the feet stay on the mark and she grows with the room. The plate
applies it after the layer is scaled and placed, and to the contact shadow too.

The edit.json does not change: the camera lives in the scene document, so every piece without this rig keeps
its filter graphs and cache keys.

FFmpeg's `perspective` does it and not a per-frame `scale` + `overlay`: those work in whole pixels, and a slow
growth would shake. `perspective` samples at 1/256 px.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

W, H = 1080, 1920


def _moves():
    root = str(Path(__file__).resolve().parents[3])
    if root not in sys.path:
        sys.path.insert(0, root)
    from scene3d.validate import moves
    return moves


class LayerMove:
    """The enlargement of one person in one plate. `at`: room frame of the plate's first frame (negative in
    the intro lead, where the first frame holds)."""

    def __init__(self, camera: dict, mark, frames: int, at: int):
        self.frames, self.at = frames, at
        self.gain, self.zooms = _moves().layer_gain(camera, mark), _moves().layer_zoom(camera, mark, frames)

    def zoom(self, n: int) -> float:
        """Enlargement about the centre of the frame in plate frame n."""
        return self.zooms[min(max(n + self.at, 0), self.frames - 1)]

    def filter(self) -> str:
        """The enlargement of a 1080x1920 picture (with alpha). `perspective` counts its frames from 1 and
        maps pixel indexes, hence the halves; the corners say which part of the picture fills the frame."""
        q = f"(1-{self.gain:.9f}*st(1,pow(st(0,(clip(on-1+{self.at},0,{self.frames - 1})+0.5)/{self.frames}),2)*(3-2*ld(0))))"
        a = [f"{c}+(0.5-{c})*{q}-0.5" for c in (W // 2, H // 2)]
        b = [f"{first}+{size}*(1-{self.gain:.9f}*ld(1))" for first, size in zip(a, (W, H))]
        return (f"perspective=x0='{a[0]}':y0='{a[1]}':x1='{b[0]}':y1='{a[1]}':x2='{a[0]}':y2='{b[1]}':x3='{b[0]}':y3='{b[1]}'"
                ":interpolation=cubic:sense=source:eval=frame")


def full_frame(shown: tuple[int, int], x: int, y: int) -> str:
    """The placed layer alone on a transparent 1080x1920 picture."""
    x0, y0, x1, y1 = max(0, -x), max(0, -y), min(shown[0], W - x), min(shown[1], H - y)
    return f"crop={x1 - x0}:{y1 - y0}:{x0}:{y0}:exact=1,pad={W}:{H}:{max(0, x)}:{max(0, y)}:color=black@0"


def take_moves(ed, k, lead: int) -> list[LayerMove | None]:
    """One entry per takes[].layers: the move of the person in it, None for a plain layer and for a take whose
    room has another camera. `lead`: intro frames before the take in its plate."""
    out: list[LayerMove | None] = [None] * len(k.layers or [])
    src = ed.sources.get(k.video_source)
    cut_out = [i for i, layer in enumerate(k.layers or []) if layer["matte"]]
    if src is None or src.kind != "scene3d" or not cut_out:
        return out
    try:
        doc = json.loads(src.scene3d["document"].read_text(encoding="utf-8"))
        camera = doc["camera"]
        if camera["rig"] != "push-in":
            return out
        room = next((r for r in doc["rooms"] if r.get("take") == k.id), None)
        people = [(p.get("mode", "layer"), p["mark"]) for p in (room or {}).get("cast") or []]
        # the take shows its room from the first frame (scene3d_source.scene3d_frames); layout_test.py asks for a later
        # frame of it with a moved copy of the take
        take = next((t for t in ed.takes if t.id == k.id), k)
        at = int(round((k.video_start - take.video_start) * ed.fps)) - lead
        for i, (mode, mark) in zip(cut_out, people):
            if mode == "layer":
                out[i] = LayerMove(camera, mark, take.frames, at)
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return [None] * len(out)                     # not a scene document: ensure_scene3d refuses it with the reason
    return out
