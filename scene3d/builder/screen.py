"""The live screen of a procedural prop (bpy): the video of `props[].screen`, one PNG per room frame
(docs/index.html#cenario-3d-tela; extraction in scene3d/render/screens.py).

The screen face of the prop takes this material instead of the shader terminal of procedural.py: a
dark glass whose emission is the video. run.frame_setup calls load(k) before frame k renders, which
checks the PNG's SHA-256 against the manifest and puts a new image on the node, as builder/person.py
does; the engines re-sync a texture when its datablock changes, and Blender's own movie textures do not
land on the same frame in EEVEE and in Cycles.

The Workbench draws the room in one grey, without textures, so there the video is not even loaded.
"""
from __future__ import annotations

import json
from pathlib import Path

from .person import _sha

try:
    import bpy
except ImportError:          # imported by the pure-Python tests only
    bpy = None

SCHEMA = "clipforge.scene3d-screen"
# Emission of a white pixel of the video, before the document's `brightness`. A real monitor is about
# as bright as a lit white sheet; above this AgX washes the picture out.
STRENGTH = 1.4


class ScreenError(RuntimeError):
    pass


class Frames:
    """The PNGs of one screen, checked against the manifest and the input as they are read."""

    def __init__(self, entry: dict):
        path = Path(entry["sequence"]["path"])
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema") != SCHEMA or data.get("version") != 1:
            raise ScreenError(f"{path}: não é um {SCHEMA} v1")
        if data.get("material") != {k: v for k, v in entry["material"].items() if k != "prop"}:
            raise ScreenError(f"{path}: a sequência veio de outro vídeo ou intervalo que o do input")
        if len(data["frames"]) != entry["material"]["frames"]:
            raise ScreenError(f"{path}: a sequência não tem um quadro por quadro da sala")
        self.dir, self.frames = path.parent, data["frames"]

    def path(self, k: int) -> Path:
        item = self.frames[k]
        p = self.dir / item["file"]
        if not p.is_file() or _sha(p) != item["sha256"]:
            raise ScreenError(f"{p}: ausente ou diferente do manifesto da tela")
        return p


class LiveScreen:
    def __init__(self, name: str, entry: dict, brightness: float):
        self.name, self.frames, self.shown = name, Frames(entry), None
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.01, 0.012, 0.014, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.18
        self.tex = nt.nodes.new("ShaderNodeTexImage")
        self.tex.interpolation = "Linear"
        self.tex.extension = "EXTEND"
        nt.links.new(self.tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = STRENGTH * brightness
        self.material = mat
        self.load(0)

    def load(self, k: int) -> None:
        path = self.frames.path(k)
        if self.shown == path:              # the held last frame of a short video
            return
        img = bpy.data.images.load(str(path), check_existing=False)
        img.name = f"{self.name}-{k:06d}"
        old, self.tex.image = self.tex.image, img
        if old is not None:
            bpy.data.images.remove(old)
        self.shown = path
