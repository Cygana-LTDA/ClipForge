"""Parametric props: `props[].dims` and `props[].surface` (docs/index.html#cenario-3d-procedurais).

    {"id": "balcao", "procedural": "balcao", "at": [-0.4, 0, -1.0], "dims": [2.0, 0.6, 0.97], "surface": "laminate_floor_02"}

`dims` is [width, depth, height] in metres, inside the range the registry gives the kind (default: its
`size`); `surface` is a catalog material, which enters the room's assets like any other (licence, file
hashes, texture budget). Only the kinds with a `dims` range take them: a catalog model keeps its uniform
`scale`, because stretching it by axis deforms its details and its texture, while these are redrawn at
the size asked, with the texture in metres.
"""
from __future__ import annotations

from . import registry as R


def prop_size(prop: dict) -> tuple[float, float, float]:
    """[w, d, h] of a procedural prop before `scale`: its `dims`, or the registry's size."""
    return tuple(float(v) for v in prop.get("dims", R.PROCEDURAL_PROPS[prop["procedural"]]["size"]))


def check(c, prop: dict, kind: str | None, path: str, material_ref) -> str | None:
    """Checks `dims` and `surface` of one prop. `c` is document._Checker, `kind` the prop's procedural
    kind and `material_ref(value, path)` the validator's reference to a catalog material. Returns the
    `surface` asset when it is good, for the room's assets."""
    given = [k for k in ("dims", "surface") if k in prop]
    if not given:
        return None
    iss = c.iss
    spec = R.PROCEDURAL_PROPS.get(kind) if kind else None
    if spec is None or "dims" not in spec:
        kinds = ", ".join(k for k, s in R.PROCEDURAL_PROPS.items() if "dims" in s)
        for k in given:
            iss.error("prop.not_parametric", f"{path}/{k}", f"{k} só vale para: {kinds}")
        return None
    if "dims" in prop:
        dims = c.vec3(prop, "dims", path)
        lo, hi = spec["dims"]["min"], spec["dims"]["max"]
        if dims and any(not lo[i] <= dims[i] <= hi[i] for i in range(3)):
            iss.error("value.out_of_range", path + "/dims",
                      f"{kind!r} vai de {lo} a {hi} (largura, profundidade, altura)")
        if "scale" in prop:
            iss.error("prop.dims_and_scale", path + "/scale", "com dims, o tamanho já é o pedido: tire scale")
    return material_ref(prop["surface"], path + "/surface") if "surface" in prop else None
