"""Triangles and authored size of a glTF 2.0 model, from its JSON only (no `.bin` read, no numpy).

The catalog stores, per model, the triangles (video-memory budget) and the size the model has in
the room after its `scale` (docs/index.html#cenario-3d-memoria; benchmarks.md, "Sala de teste"). Both
come from here so they can be checked against the local files instead of trusted:

- triangles: indexed primitives in TRIANGLES mode count indices / 3 (non-indexed: vertices / 3),
  once per node that instances the mesh;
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
from pathlib import Path

TRIANGLES = 4


class GltfError(ValueError):
    pass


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


def gltf_info(path: Path, keep=None) -> dict:
    """{"triangles": int, "extent": [x, y, z], "min": [...], "max": [...]} of the default scene.

    `keep` (the catalog's `nodes`): only these root nodes of the default scene and their children
    count, the part of the glTF the builder keeps; a name the scene lacks is an error."""
    try:
        g = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise GltfError(f"{path}: glTF ilegível ({e})") from None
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
        node = nodes[index]
        world = _matmul(parent, _trs(node))
        if "mesh" in node:
            for prim in meshes[node["mesh"]].get("primitives", []):
                if prim.get("mode", TRIANGLES) != TRIANGLES:
                    raise GltfError(f"{path}: primitiva fora do modo TRIANGLES")
                pos = accessors[prim["attributes"]["POSITION"]]
                if "min" not in pos or "max" not in pos:
                    raise GltfError(f"{path}: accessor POSITION sem min/max")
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


def catalog_size(extent_xyz: list[float], scale: float) -> list[float]:
    """Catalog `size` [width (x), depth (z), height (y)] in metres of a glTF extent after `scale`."""
    x, y, z = extent_xyz
    return [x * scale, z * scale, y * scale]
