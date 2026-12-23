"""Catalog assets inside Blender: glTF models, materials (a Poly Haven .blend or the maps of an
ambientCG material) and HDRIs (bpy).

Only files the render input hashed are read. run.py re-hashes them before the scene is built, and
here every file a model or material would pull in by itself (the glTF buffers and images, the
images of an appended material) must be one of those hashed files, or the build stops: a .blend
or .gltf could otherwise point Blender at any path on the machine.

Size check: the catalog records each model's `scale` and its `size` after it (catalog.py). After
the import the measured bounding box times the scale must match the recorded size within
SIZE_TOLERANCE, so a model authored in other units (steel_frame_shelves_01 comes ten times too
large, F0) fails loudly instead of filling the room. A model with catalog `nodes` keeps only those
root nodes (and their children): the others are deleted right after the import, before the size
check, so the size and the triangles are those of the part the catalog measured; a model with
`exclude` loses those nodes (anywhere in the hierarchy) and their children the same way. Both find
the objects by the glTF node's exact name: Blender appends `.001` when a name is taken, so any
earlier object with the name of one of the model's nodes is renamed first (_reserve_names), and the
objects that came in are counted against the glTF's own node list (check_imported).

GLB (Sketchfab): the buffer and the images live inside the hashed file itself, so they need no
other file; a GLB that still names an external or embedded `uri` is refused like a .gltf, and
the images the importer packs from the GLB are not looked up on disk.
"""
from __future__ import annotations

import os
from pathlib import Path

from scene3d.library.gltfinfo import GltfError, read_gltf, scene_nodes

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
    """Buffers and images a glTF names must be hashed files of the same asset (no data: URIs). A
    GLB's own buffer and its bufferView images carry no `uri`: they are bytes of the hashed GLB."""
    try:
        data, _ = read_gltf(Path(gltf_path))
    except GltfError as e:
        raise AssetError(str(e)) from None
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
        try:
            names = scene_nodes(Path(gltf))
        except GltfError as e:
            raise AssetError(str(e)) from None
        _reserve_names(names)
        before = set(bpy.data.objects)
        images_before = set(bpy.data.images)
        bpy.ops.import_scene.gltf(filepath=gltf)
        new = [o for o in bpy.data.objects if o not in before]
        check_imported(asset, [o.name for o in new], names)
        if asset.nodes:
            new = _keep_nodes(asset, new)
        if asset.exclude:
            new = _drop_nodes(asset, new)
        # packed images come from the GLB's own bytes (hashed): only images read from disk are checked
        _check_hashed([bpy.path.abspath(i.filepath) for i in bpy.data.images
                       if i not in images_before and i.source == "FILE" and i.filepath and not i.packed_file],
                      allowed, f"o modelo {asset.id}")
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


RESERVED_PREFIX = "~cf"


def _base(name: str) -> str:
    """`Cylinder` for `Cylinder.001`: the name Blender would try to give a repeated `Cylinder`."""
    head, dot, tail = name.rpartition(".")
    return head if dot and head and tail.isdigit() else name


def _reserve_names(names: list) -> None:
    """Moves every existing object out of the way of the names the import is about to use."""
    wanted = {_base(n) for n in names if n}
    taken = [o for o in bpy.data.objects if _base(o.name) in wanted]
    for o in taken:
        o.name = f"{RESERVED_PREFIX}{len(bpy.data.objects)}~{o.name}"


def check_imported(asset, imported: list[str], names: list) -> None:
    """One object per glTF node, and each catalog `nodes`/`exclude` name exactly on one of them. A name
    like `Cylinder.001` in a glTF that also repeats `Cylinder` is refused: Blender may give it to the
    second `Cylinder`, and the builder would keep or drop the wrong part."""
    if len(imported) != len(names):
        raise AssetError(f"{asset.id}: o glTF tem {len(names)} nós e o Blender criou {len(imported)} objetos; "
                         "o construtor não sabe qual objeto é qual nó")
    for n in (*(asset.nodes or ()), *(asset.exclude or ())):
        if _base(n) != n and names.count(_base(n)) > 1:
            raise AssetError(f"{asset.id}: o nó {n!r} se confunde com os {names.count(_base(n))} nós {_base(n)!r} do glTF")
        if names.count(n) != 1 or imported.count(n) != 1:
            raise AssetError(f"{asset.id}: o glTF importado não tem um único nó {n!r}")


def _keep_nodes(asset, new: list) -> list:
    """Deletes the imported objects outside the catalog's `nodes` (another variant, other kit
    pieces); a node that is not a root of the import stops the build."""
    roots = [o for o in new if o.parent is None]
    kept_roots = {o for o in roots if o.name in asset.nodes}
    missing = set(asset.nodes) - {o.name for o in kept_roots}
    if missing:
        raise AssetError(f"{asset.id}: o glTF importado não tem os nós {', '.join(sorted(missing))} do catálogo")

    def kept(o) -> bool:
        while o.parent is not None:
            o = o.parent
        return o in kept_roots
    keep = [o for o in new if kept(o)]
    for o in new:
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    return keep


def _drop_nodes(asset, new: list) -> list:
    """Deletes the catalog's `exclude` nodes and everything under them (gltfinfo drops the same);
    check_imported already found each name on exactly one object. The list is settled before the first
    removal: Blender clears `parent` when the parent goes, and a child asked afterwards would stay."""
    drop = {o for o in new if o.name in asset.exclude}

    def dropped(o) -> bool:
        while o is not None:
            if o in drop:
                return True
            o = o.parent
        return False
    gone = [o for o in new if dropped(o)]
    keep = [o for o in new if o not in gone]
    for o in gone:
        bpy.data.objects.remove(o, do_unlink=True)
    return keep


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


# How each map of a material without .blend enters the Principled BSDF (catalog.MATERIAL_MAPS).
# Only the color is sRGB; the normal map is OpenGL (+Y), the convention of ambientCG's NormalGL.
_PBR_MAPS = {"color": ("sRGB", "Base Color"), "roughness": ("Non-Color", "Roughness"),
             "metalness": ("Non-Color", "Metallic"), "normal": ("Non-Color", None)}


def pbr_material(asset, entry: dict):
    """The material of an asset without .blend (ambientCG), wired from its maps.

    The render input lists the files in catalog order, so the catalog's `map` of each file pairs
    with the hashed absolute path at the same position. The shell's UVs are in tiles of the
    catalog's `tile` metres along both axes; a non-square image (PaintedPlaster017 is 2:1) has
    its V multiplied by width/height so one repeat covers tile x tile*h/w metres instead of being
    stretched. That scale is a Vector Math node, not a Mapping node, because kits.shell resets
    every Mapping node to 1 (the Poly Haven .blend rule). No displacement and no ambient occlusion
    map: the room surfaces are single quads and Cycles computes its own occlusion."""
    files = entry["files"]
    if len(files) != len(asset.files):
        raise AssetError(f"{asset.id}: o input tem {len(files)} arquivos e o catálogo {len(asset.files)}")
    allowed = {_norm(f["path"]) for f in files}
    paths = {cf.map: f["path"] for cf, f in zip(asset.files, files) if cf.map}
    _check_hashed(paths.values(), allowed, f"o material {asset.id}")
    mat = bpy.data.materials.new(asset.id)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    uv = nt.nodes.new("ShaderNodeTexCoord").outputs["UV"]
    images = {}
    for m, path in paths.items():
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = _PBR_MAPS[m][0]
        images[m] = img
    w, h = images["color"].size
    if w and h and w != h:
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.operation = "MULTIPLY"
        vm.inputs[1].default_value = (1.0, w / h, 1.0)
        nt.links.new(uv, vm.inputs[0])
        uv = vm.outputs["Vector"]
    for m, img in images.items():
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.interpolation = "Linear"
        nt.links.new(uv, tex.inputs["Vector"])
        target = _PBR_MAPS[m][1]
        if target is not None:
            nt.links.new(tex.outputs["Color"], bsdf.inputs[target])
        else:
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def load_material(asset, entry: dict):
    """A catalog material in Blender: the Poly Haven .blend when it has one, else its maps."""
    if "blend" in files_by_role(entry):
        return append_material(asset, entry)
    return pbr_material(asset, entry)


def load_hdri(asset, entry: dict):
    path = files_by_role(entry)["environment"][0]
    return bpy.data.images.load(path, check_existing=True)
