"""Catalog assets inside Blender: glTF models, Poly Haven material .blend files and HDRIs (bpy).

Only files the render input hashed are read. run.py re-hashes them before the scene is built, and
here every file a model or material would pull in by itself (the glTF buffers and images, the
images of an appended material) must be one of those hashed files, or the build stops: a .blend
or .gltf could otherwise point Blender at any path on the machine.

Size check: the catalog records each model's `scale` and its `size` after it (catalog.py). After
the import the measured bounding box times the scale must match the recorded size within
SIZE_TOLERANCE, so a model authored in other units (steel_frame_shelves_01 comes ten times too
large, F0) fails loudly instead of filling the room.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

try:
    import bpy
    from mathutils import Vector
except ImportError:          # imported by the pure-Python tests (implementation tables) only
    bpy = None

SIZE_TOLERANCE = 0.02         # relative, per side
SIZE_TOLERANCE_M = 0.005      # absolute floor for thin sides (a 3.5 cm lamp)


class AssetError(RuntimeError):
    pass


def _norm(path) -> str:
    return os.path.normcase(os.path.normpath(os.path.abspath(str(path))))


def files_by_role(entry: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for f in entry["files"]:
        out.setdefault(f["role"], []).append(f["path"])
    return out


def _check_hashed(paths, allowed: set[str], what: str) -> None:
    for p in paths:
        if _norm(p) not in allowed:
            raise AssetError(f"{what} pede o arquivo {p}, que não está entre os arquivos com SHA-256 do "
                             f"catálogo: o construtor só lê o que o input conferiu")


def check_gltf_references(gltf_path: str, allowed: set[str]) -> None:
    """Buffers and images a glTF names must be hashed files of the same asset (no data: URIs)."""
    data = json.loads(Path(gltf_path).read_text(encoding="utf-8"))
    base = Path(gltf_path).parent
    refs = []
    for kind in ("buffers", "images"):
        for item in data.get(kind, []):
            uri = item.get("uri")
            if uri is None:
                continue
            if uri.startswith("data:") or "://" in uri:
                raise AssetError(f"{gltf_path}: URI embutida ou remota em {kind} não é aceita")
            refs.append(base / uri.replace("%20", " "))
    _check_hashed(refs, allowed, f"o glTF {Path(gltf_path).name}")


class Models:
    """Imports each model once and instances it (linked duplicates share meshes and images, so a
    second copy costs no texture memory, as in the F0 room)."""

    def __init__(self, collection):
        self.collection = collection
        self.loaded: dict[str, tuple] = {}

    def place(self, asset, entry: dict, name: str):
        """A new root empty of `asset` at the origin; its children are the model's objects. The
        root's origin is the bottom centre of the model's box (the document's `at`)."""
        if asset.id not in self.loaded:
            self.loaded[asset.id] = self._import(asset, entry)
            root = self.loaded[asset.id][0]
            root.name = name
            return root
        source = self.loaded[asset.id][0]
        copy = bpy.data.objects.new(name, None)
        self.collection.objects.link(copy)
        copy.scale = source.scale
        for child in source.children:
            dup = child.copy()            # linked duplicate: same mesh data
            self.collection.objects.link(dup)
            dup.parent = copy
        return copy

    def _import(self, asset, entry: dict):
        roles = files_by_role(entry)
        allowed = {_norm(p) for p in sum(roles.values(), [])}
        gltf = roles["gltf"][0]
        check_gltf_references(gltf, allowed)
        before = set(bpy.data.objects)
        images_before = set(bpy.data.images)
        bpy.ops.import_scene.gltf(filepath=gltf)
        new = [o for o in bpy.data.objects if o not in before]
        _check_hashed([bpy.path.abspath(i.filepath) for i in bpy.data.images
                       if i not in images_before and i.source == "FILE" and i.filepath], allowed,
                      f"o modelo {asset.id}")
        if not any(o.type == "MESH" for o in new):
            raise AssetError(f"{asset.id}: glTF sem malha")
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            self.collection.objects.link(o)
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        measured = [(hi.x - lo.x) * asset.scale, (hi.y - lo.y) * asset.scale, (hi.z - lo.z) * asset.scale]
        for got, want, label in zip(measured, asset.size, ("largura", "profundidade", "altura")):
            if abs(got - want) > max(SIZE_TOLERANCE * want, SIZE_TOLERANCE_M):
                raise AssetError(f"{asset.id}: {label} medida de {got:.3f} m com escala {asset.scale}, mas o "
                                 f"catálogo diz {want:.3f} m; confira a unidade do modelo e o 'scale' do catálogo")
        root = bpy.data.objects.new(asset.id, None)
        self.collection.objects.link(root)
        offset = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        for o in new:
            if o.parent is None:
                o.parent = root
                o.location = o.location - offset
        root.scale = (asset.scale,) * 3
        return root, measured


def append_material(asset, entry: dict):
    """The single material of a Poly Haven texture .blend, its images rebased to the hashed files.

    Poly Haven stores image paths relative to the source .blend (`//textures/...`); after an
    append they would resolve against the unsaved session and render pink, so they are rebased on
    the .blend's folder and then checked against the asset's hashed files. True displacement is
    turned into bump: the room surfaces are single quads (nothing to displace) and EEVEE and
    Cycles must read the same material the same way."""
    roles = files_by_role(entry)
    allowed = {_norm(p) for p in sum(roles.values(), [])}
    blend = roles["blend"][0]
    images_before = set(bpy.data.images)
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        if len(src.materials) != 1:
            raise AssetError(f"{asset.id}: o .blend tem {len(src.materials)} materiais; esperado 1")
        dst.materials = list(src.materials)
    mat = dst.materials[0]
    folder = os.path.dirname(blend)
    for image in bpy.data.images:
        if image in images_before or image.source != "FILE":
            continue
        if image.filepath.startswith("//"):
            image.filepath = os.path.normpath(os.path.join(folder, image.filepath[2:]))
    used = [n.image for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeTexImage" and n.image]
    _check_hashed([bpy.path.abspath(i.filepath) for i in used], allowed, f"o material {asset.id}")
    for image in used:
        image.reload()
    mat.displacement_method = "BUMP"
    mat.name = asset.id
    return mat


def load_hdri(asset, entry: dict):
    path = files_by_role(entry)["environment"][0]
    return bpy.data.images.load(path, check_existing=True)
