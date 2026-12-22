"""Triangles and authored size of a glTF 2.0 model, from its JSON only (no `.bin` read, no numpy).

Both glTF containers are read: the `.gltf` text file and the binary `.glb` (Sketchfab serves its
models only as GLB). A GLB carries the same JSON in its first chunk and the buffer, textures
included, in the second (`read_gltf`, `embedded_images`); its images live in `bufferView`s, never
in a file next to it, so a GLB pulls nothing else from the disk.

The catalog stores, per model, the triangles (video-memory budget) and the size the model has in
the room after its `scale` (docs/index.html#cenario-3d-memoria; benchmarks.md, "Sala de teste"). Both
come from here so they can be checked against the local files instead of trusted:

- triangles: indexed primitives in TRIANGLES mode count indices / 3 (non-indexed: vertices / 3),
  once per node that instances the mesh. POINTS and LINES primitives (SketchUp exports carry the
  model's edges as LINES) draw nothing in a render and count no triangle, but their box counts:
  Blender imports them as loose vertices and edges of the same mesh, inside its bounding box;
- authored extent: the POSITION accessors' `min`/`max` (required by the glTF spec) transformed by
  each node's world matrix. The 8 corners of every primitive box are transformed, which gives the
  exact box for translation and scale and a slightly larger one under rotation, as Blender's own
  bounding box does after the import.

Axes are glTF's: +Y up, +Z towards the viewer. They are the scene document's axes too, so the
extent maps to the catalog `size` [width (x), depth (z), height (y)] without a rotation.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

TRIANGLES = 4
# POINTS, LINES, LINE_LOOP, LINE_STRIP: no surface, only the box (module docstring)
NO_SURFACE_MODES = (0, 1, 2, 3)
GLB_MAGIC = b"glTF"
GLB_JSON = 0x4E4F534A
GLB_BIN = 0x004E4942


class GltfError(ValueError):
    pass


def _glb_chunks(data: bytes, path) -> tuple[bytes, bytes | None]:
    """(JSON chunk, BIN chunk or None) of a GLB 2.0 (glTF 2.0 spec, section 4.4); every length is
    checked against the file, so a truncated or hostile file is an error, not a wrong slice."""
    if len(data) < 20:
        raise GltfError(f"{path}: GLB curto demais")
    _, version, length = struct.unpack_from("<4sII", data, 0)
    if version != 2 or length != len(data):
        raise GltfError(f"{path}: GLB fora da versão 2 ou com tamanho {length} != {len(data)} do arquivo")
    chunks = []
    i = 12
    while i < len(data):
        if i + 8 > len(data):
            raise GltfError(f"{path}: GLB com bloco truncado")
        size, kind = struct.unpack_from("<II", data, i)
        if i + 8 + size > len(data):
            raise GltfError(f"{path}: GLB com bloco maior que o arquivo")
        chunks.append((kind, data[i + 8:i + 8 + size]))
        i += 8 + size
    if not chunks or chunks[0][0] != GLB_JSON:
        raise GltfError(f"{path}: GLB sem o bloco JSON no início")
    binary = chunks[1][1] if len(chunks) > 1 and chunks[1][0] == GLB_BIN else None
    return chunks[0][1], binary


def read_gltf(path: Path) -> tuple[dict, bytes | None]:
    """(glTF JSON, GLB binary chunk or None) of a `.gltf` or `.glb` file."""
    try:
        data = Path(path).read_bytes()
    except OSError as e:
        raise GltfError(f"{path}: glTF ilegível ({e})") from None
    binary = None
    if data[:4] == GLB_MAGIC:
        data, binary = _glb_chunks(data, path)
    try:
        g = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise GltfError(f"{path}: glTF ilegível ({e})") from None
    if not isinstance(g, dict):
        raise GltfError(f"{path}: glTF ilegível (JSON não é objeto)")
    return g, binary


def embedded_images(path: Path) -> list[tuple[str, bytes]]:
    """[(mimeType, bytes)] of the images a GLB stores in its binary chunk (empty for a `.gltf`,
    whose images are files of their own in the catalog)."""
    g, binary = read_gltf(path)
    out = []
    views = g.get("bufferViews", [])
    for image in g.get("images", []):
        if "bufferView" not in image:
            continue
        if binary is None:
            raise GltfError(f"{path}: imagem em bufferView sem o bloco binário do GLB")
        try:
            view = views[image["bufferView"]]
            start = view.get("byteOffset", 0)
            end = start + view["byteLength"]
        except (IndexError, KeyError, TypeError):
            raise GltfError(f"{path}: bufferView de imagem inválido") from None
        if view.get("buffer", 0) != 0 or end > len(binary):
            raise GltfError(f"{path}: imagem fora do bloco binário do GLB")
        out.append((image.get("mimeType", ""), binary[start:end]))
    return out


def _matmul(a: list[float], b: list[float]) -> list[float]:
    # column-major 4x4, as glTF stores `matrix`
    return [sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4)]


def _trs(node: dict) -> list[float]:
    if "matrix" in node:
        m = node["matrix"]
        if not (isinstance(m, list) and len(m) == 16):
            raise GltfError("matrix de nó inválida")
        return [float(v) for v in m]
    tx, ty, tz = node.get("translation", [0.0, 0.0, 0.0])
    qx, qy, qz, qw = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
    sx, sy, sz = node.get("scale", [1.0, 1.0, 1.0])
    # rotation matrix of a unit quaternion, columns scaled
    r = [1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy + qz * qw), 2 * (qx * qz - qy * qw),
         2 * (qx * qy - qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz + qx * qw),
         2 * (qx * qz + qy * qw), 2 * (qy * qz - qx * qw), 1 - 2 * (qx * qx + qy * qy)]
    return [r[0] * sx, r[1] * sx, r[2] * sx, 0.0,
            r[3] * sy, r[4] * sy, r[5] * sy, 0.0,
            r[6] * sz, r[7] * sz, r[8] * sz, 0.0,
            float(tx), float(ty), float(tz), 1.0]


def _apply(m: list[float], p) -> tuple[float, float, float]:
    x, y, z = p
    return (m[0] * x + m[4] * y + m[8] * z + m[12],
            m[1] * x + m[5] * y + m[9] * z + m[13],
            m[2] * x + m[6] * y + m[10] * z + m[14])


def gltf_info(path: Path, keep=None, exclude=None) -> dict:
    """{"triangles": int, "extent": [x, y, z], "min": [...], "max": [...]} of the default scene.

    `keep` (the catalog's `nodes`): only these root nodes of the default scene and their children
    count, the part of the glTF the builder keeps; a name the scene lacks is an error.
    `exclude` (the catalog's `exclude`): these nodes, anywhere in the scene, and their children do
    not count; each name must name exactly one node, or the builder could drop another part."""
    g, _ = read_gltf(path)
    nodes = g.get("nodes", [])
    meshes = g.get("meshes", [])
    accessors = g.get("accessors", [])
    scenes = g.get("scenes", [])
    roots = scenes[g.get("scene", 0)]["nodes"] if scenes else [i for i in range(len(nodes))]
    if keep is not None:
        names = {nodes[i].get("name"): i for i in roots}
        missing = [n for n in keep if n not in names]
        if missing:
            raise GltfError(f"{path}: nós raiz ausentes na cena: {', '.join(missing)}")
        roots = [names[n] for n in keep]
    dropped = set()
    if exclude:
        found = [n.get("name") for n in nodes]
        bad = [n for n in exclude if found.count(n) != 1]
        if bad:
            raise GltfError(f"{path}: nós a tirar ausentes ou com nome repetido: {', '.join(bad)}")
        dropped = {found.index(n) for n in exclude}
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    triangles = 0
    identity = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]
    stack = [(i, identity) for i in roots]
    seen = 0
    while stack:
        index, parent = stack.pop()
        seen += 1
        if seen > 100_000:
            raise GltfError(f"{path}: hierarquia de nós cíclica ou grande demais")
        if index in dropped:
            continue
        node = nodes[index]
        world = _matmul(parent, _trs(node))
        if "mesh" in node:
            for prim in meshes[node["mesh"]].get("primitives", []):
                mode = prim.get("mode", TRIANGLES)
                if mode != TRIANGLES and mode not in NO_SURFACE_MODES:
                    raise GltfError(f"{path}: primitiva no modo {mode} (só TRIANGLES, pontos e linhas)")
                pos = accessors[prim["attributes"]["POSITION"]]
                if "min" not in pos or "max" not in pos:
                    raise GltfError(f"{path}: accessor POSITION sem min/max")
                if mode == TRIANGLES:
                    count = accessors[prim["indices"]]["count"] if "indices" in prim else pos["count"]
                    triangles += count // 3
                a, b = pos["min"], pos["max"]
                for cx in (a[0], b[0]):
                    for cy in (a[1], b[1]):
                        for cz in (a[2], b[2]):
                            q = _apply(world, (cx, cy, cz))
                            for k in range(3):
                                lo[k] = min(lo[k], q[k])
                                hi[k] = max(hi[k], q[k])
        for child in node.get("children", []):
            stack.append((child, world))
    if triangles == 0:
        raise GltfError(f"{path}: modelo sem triângulos")
    extent = [hi[k] - lo[k] for k in range(3)]
    return {"triangles": triangles, "extent": extent, "min": lo, "max": hi}


def scene_nodes(path: Path) -> list[str | None]:
    """The names of the nodes the importer turns into objects (every node reachable in the default
    scene, one object each), for the builder to check what came in. A model with a skeleton or with
    more than one scene is refused: the importer would add objects of its own (bones, armature)."""
    g, _ = read_gltf(path)
    if g.get("skins"):
        raise GltfError(f"{path}: modelo com esqueleto (skins) não é aceito")
    nodes, scenes = g.get("nodes", []), g.get("scenes", [])
    if len(scenes) > 1:
        raise GltfError(f"{path}: glTF com {len(scenes)} cenas; esperada 1")
    stack = list(scenes[0].get("nodes", [])) if scenes else list(range(len(nodes)))
    names = []
    while stack:
        if len(names) > 100_000:
            raise GltfError(f"{path}: hierarquia de nós cíclica ou grande demais")
        node = nodes[stack.pop()]
        names.append(node.get("name"))
        stack.extend(node.get("children", []))
    return names


def root_nodes(path: Path) -> list[str | None]:
    """The names of the default scene's root nodes: what a catalog entry's `nodes` may pick."""
    g, _ = read_gltf(path)
    nodes, scenes = g.get("nodes", []), g.get("scenes", [])
    roots = scenes[g.get("scene", 0)].get("nodes", []) if scenes else range(len(nodes))
    return [nodes[i].get("name") for i in roots]


def ruler_scales(extent_xyz: list[float], rulers: list[tuple[str, float | None, float]]) -> dict[str, float]:
    """{ruler name: the scale it implies}. A ruler is (name, length in the model's own units, metres);
    without the model length the name must be a side of the box: largura, profundidade or altura."""
    x, y, z = extent_xyz
    sides = {"largura": x, "profundidade": z, "altura": y}
    out: dict[str, float] = {}
    for name, model, metres in rulers:
        length = sides.get(name) if model is None else model
        if length is None:
            raise ValueError(f"régua {name!r}: sem a medida no modelo, use {', '.join(sides)}")
        if length <= 0 or metres <= 0:
            raise ValueError(f"régua {name!r}: as medidas são positivas")
        out[name] = metres / length
    return out


def catalog_size(extent_xyz: list[float], scale: float) -> list[float]:
    """Catalog `size` [width (x), depth (z), height (y)] in metres of a glTF extent after `scale`."""
    x, y, z = extent_xyz
    return [x * scale, z * scale, y * scale]
