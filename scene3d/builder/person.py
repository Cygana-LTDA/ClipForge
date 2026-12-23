"""The filmed person inside the room (bpy): the two composition modes of registry.CAST_MODES
(docs/index.html#cenario-3d-pessoa; F0 benchmarks-recorte.md, section 7; F2).

Both modes put ONE plane in the room, built from the render input's `people[]` entry of the cast
slot: its four corners (`material.plane`, document coordinates) were computed outside Blender by
scene3d/person/placement.py so that the plane projects exactly onto the ad's layer rectangle, and
its texture is the take's RGBA PNG sequence (`clipforge.scene3d-person`, scene3d/person/sequence.py).

- layer: the plane is invisible to the camera and to every ray except shadow rays (F0: works in
  EEVEE 5.2 and Cycles). The room render carries the person's shadow on the floor and the walls,
  and the ad composes the person herself on top, as before. The plane's colour is irrelevant; its
  alpha decides the shadow (Transparent BSDF where the person is not). Workbench has neither ray
  visibility nor cast shadows of a transparent plane, so it would draw a grey panel across the
  room (N1, N2): there the plane is left out of the render, and the facts say so.
- card (static camera only, the disposable F2 test): the same plane is visible and
  shows the footage as emission (the recording already carries its own light), mixed with
  Transparent by the alpha. It casts the same shadow. It is invisible to diffuse rays, or the
  emission would light the room like a lamp; glossy rays still see it (a reflection on the floor).
  EEVEE needs the DITHERED render method and transparent shadows, or the shadow is the whole
  rectangle of the plane (F0).

Per frame: a frame_change_pre handler swaps the image of the texture node for the PNG of room
frame k, after checking its SHA-256 against the manifest (the manifest itself was re-hashed with
the input). A new image datablock per frame, assigned to the node, makes both engines re-sync the
texture; the previous image is removed. The handler is dropped with the scene: run.py resets
Blender to factory settings before each room, which clears non-persistent handlers.

With `material.follow` (contactShadow on, scene3d/person/stance.py) the layer's plane is a sheet that moves to
the depth of the soles of each frame; without it, the still quad of always.

Without a `people[]` entry (no recording yet, or no matte ready), the layer mode builds nothing,
as in F1, and says so in the facts; the card mode never gets here without footage (run.py and the
render command refuse it first).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import plan

try:
    import bpy
    import bmesh
except ImportError:          # imported by the pure-Python tests (implementation tables) only
    bpy = None

PERSON_SCHEMA = "clipforge.scene3d-person"
MATTE_KEYS = ("fgr", "pha", "base", "pad", "lead", "frames", "alpha")
# The card shows the person only with the static camera in F2. With a moving camera the plane
# turns «2.5D» (docs/index.html#cenario-3d-pessoa) and the angle limit is measured in F4; until then it is refused.
CARD_RIGS = ("static",)
SHADOW_GREY = 0.18


class PersonError(RuntimeError):
    pass


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class Sequence:
    """The take's PNGs, checked one by one as they are loaded."""

    def __init__(self, entry: dict):
        path = Path(entry["sequence"]["path"])
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema") != PERSON_SCHEMA or data.get("version") != 1:
            raise PersonError(f"{path}: não é um {PERSON_SCHEMA} v1")
        want = {k: entry["material"][k] for k in MATTE_KEYS}
        if data.get("matte") != want:
            raise PersonError(f"{path}: a sequência veio de outro recorte que o do input")
        if data.get("mode") != entry["mode"]:
            raise PersonError(f"{path}: sequência do modo {data.get('mode')!r}, a pessoa é {entry['mode']!r}")
        self.dir = path.parent
        self.frames = data["frames"]
        self.size = (int(data["width"]), int(data["height"]))
        self.loaded: int | None = None

    def path(self, k: int) -> Path:
        if not 0 <= k < len(self.frames):
            raise PersonError(f"quadro {k} fora da sequência da pessoa (0 a {len(self.frames) - 1})")
        item = self.frames[k]
        p = self.dir / item["file"]
        if not p.is_file() or _sha(p) != item["sha256"]:
            raise PersonError(f"{p}: ausente ou diferente do manifesto da pessoa")
        return p


def _material(name: str, mode: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    for node in list(nodes):
        nodes.remove(node)
    out = nodes.new("ShaderNodeOutputMaterial")
    tex = nodes.new("ShaderNodeTexImage")
    tex.interpolation = "Linear"
    tex.extension = "CLIP"
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    if mode == "card":
        shader = nodes.new("ShaderNodeEmission")
        shader.inputs["Strength"].default_value = 1.0
        links.new(tex.outputs["Color"], shader.inputs["Color"])
        socket = shader.outputs["Emission"]
    else:
        shader = nodes.new("ShaderNodeBsdfDiffuse")
        shader.inputs["Color"].default_value = (SHADOW_GREY, SHADOW_GREY, SHADOW_GREY, 1.0)
        socket = shader.outputs["BSDF"]
    links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    links.new(transparent.outputs["BSDF"], mix.inputs[1])
    links.new(socket, mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    if hasattr(mat, "use_transparent_shadow"):
        mat.use_transparent_shadow = True
    return mat, tex


def sheet_rows(corners_doc, follow: dict) -> list[tuple[float, list, list]]:
    """[(t, left, right), ...] from the top row to the bottom one, relative to `eye` in document
    coordinates: each row of the plane slid along the camera's rays (scene3d/person/stance.py), so it
    still projects on the same row of the layer."""
    tl, tr, br, bl = corners_doc
    eye = follow["eye"]
    out = []
    for t, scale in follow["rows"]:
        left, right = ([(a[i] + (b[i] - a[i]) * t - eye[i]) * scale for i in range(3)] for a, b in ((tl, bl), (tr, br)))
        out.append((t, left, right))
    return out


def _sheet(ctx, name: str, corners_doc, material, follow: dict):
    """The shadow plane that follows the soles: its origin is the camera, so scaling the object by
    `follow["scale"][k]` moves it to the depth of frame k without changing what it covers."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rows = [(t, bm.verts.new(plan.to_blender(a)), bm.verts.new(plan.to_blender(b)))
            for t, a, b in sheet_rows(corners_doc, follow)]
    for (t0, a0, b0), (t1, a1, b1) in zip(rows, rows[1:]):
        face = bm.faces.new((a0, b0, b1, a1))
        for loop, coords in zip(face.loops, ((0.0, 1 - t0), (1.0, 1 - t0), (1.0, 1 - t1), (0.0, 1 - t1))):
            loop[uv].uv = coords
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = plan.to_blender(follow["eye"])
    ctx.collection.objects.link(obj)
    return obj


def _plane(ctx, name: str, corners_doc, material):
    """Quad from the document corners [TL, TR, BR, BL] with the whole image mapped on it."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    verts = [bm.verts.new(plan.to_blender(c)) for c in corners_doc]
    face = bm.faces.new(verts)
    uv = bm.loops.layers.uv.new("UVMap")
    for loop, coords in zip(face.loops, ((0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0))):
        loop[uv].uv = coords
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    ctx.collection.objects.link(obj)
    return obj


class _Loader:
    def __init__(self, seq: Sequence, tex, colorspace: str, name: str, obj=None, scale: list | None = None):
        self.seq, self.tex, self.colorspace, self.name = seq, tex, colorspace, name
        self.obj, self.scale = obj, scale

    def load(self, k: int) -> None:
        if self.seq.loaded == k:
            return
        path = self.seq.path(k)
        if self.scale:
            self.obj.scale = (self.scale[k],) * 3
        img = bpy.data.images.load(str(path), check_existing=False)
        img.name = f"{self.name}-{k:06d}"
        img.alpha_mode = "STRAIGHT"
        img.colorspace_settings.name = self.colorspace
        old = self.tex.image
        self.tex.image = img
        if old is not None:
            bpy.data.images.remove(old)
        self.seq.loaded = k

    def handler(self, scene, *_):
        self.load(int(scene.frame_current))


def _build(ctx, person: dict, mode: str) -> None:
    people = getattr(ctx, "people", None) or {}
    entry = people.get(person["slot"])
    facts = ctx.facts.setdefault("cast", [])
    if mode == "layer" and ctx.engine == "workbench":
        facts.append({"slot": person["slot"], "mode": mode, "shadow": False,
                      "reason": "o Workbench não desenha a sombra da camada"})
        return
    if entry is None:
        if mode == "card":
            raise PersonError(f"o cartão de {person['slot']!r} precisa do recorte da gravação (people[] do input)")
        facts.append({"slot": person["slot"], "mode": mode, "shadow": False,
                      "reason": "sem recorte da gravação: a sala sai sem a sombra da pessoa"})
        return
    seq = Sequence(entry)
    name = f"person-{person['slot']}"
    mat, tex = _material(name, mode)
    follow = entry["material"].get("follow") if mode == "layer" else None
    corners = entry["material"]["plane"]
    obj = _sheet(ctx, name, corners, mat, follow) if follow else _plane(ctx, name, corners, mat)
    if mode == "layer":
        obj.visible_camera = False
        obj.visible_diffuse = False
        obj.visible_glossy = False
        obj.visible_transmission = False
        obj.visible_volume_scatter = False
        obj.visible_shadow = True
    else:
        obj.visible_camera = True
        obj.visible_diffuse = False
        obj.visible_glossy = True
        obj.visible_transmission = False
        obj.visible_volume_scatter = False
        obj.visible_shadow = True
    loader = _Loader(seq, tex, "sRGB" if mode == "card" else "Non-Color", name, obj, follow and follow["scale"])
    loader.load(0)
    bpy.app.handlers.frame_change_pre.append(loader.handler)
    facts.append({"slot": person["slot"], "mode": mode, "shadow": True, "sequence": str(seq.dir),
                  "texture": list(seq.size), "frames": len(seq.frames), **({"follow": True} if follow else {})})


def layer(ctx, person: dict) -> None:
    """Layer mode: the shadow-only plane (or nothing, without the recording)."""
    _build(ctx, person, "layer")


def card(ctx, person: dict) -> None:
    """Card mode with the static camera: the visible plane with the footage and its shadow."""
    _build(ctx, person, "card")
