"""Cenário 3D: the asset catalogue, the furniture drawn by code and the ready rooms."""
from __future__ import annotations

import json
from pathlib import Path

from ..contract import FREE, OWN_WORK, item
from ..paths import written
from . import Export, channel, tags

MODULE = "scene3d"
KIND = {"model": "object", "material": "material", "hdri": "light"}
STYLE = "3D"
ROOM_LICENSE = f"{OWN_WORK}; cada asset da sala tem a licença dele"
REGISTRY = "scene3d/validate/registry.py"


def _catalog(root: Path) -> Path:
    return root / "scene3d/library/library.json"


def _rooms(root: Path) -> list[Path]:
    return sorted((root / "scene3d/rooms").glob("*.room.json"))


def _library(root: Path):
    from scene3d.library.catalog import load_library
    return load_library(_catalog(root))


def _color_map(asset) -> Path | None:
    """The one image an asset already has on disk: the colour map of a material. A model's texture is an unfolded skin
    and shows nothing."""
    from scene3d.library.catalog import default_assets_root
    if asset.kind != "material":
        return None
    found = asset.maps.get("color") or next(
        (f for f in asset.files if f.role == "texture" and any(k in Path(f.path).stem for k in ("_diff", "_col"))), None)
    return default_assets_root() / found.path if found else None


def inputs(root: Path) -> list[Path]:
    maps = [_color_map(a) for a in _library(root).assets.values()]
    return [_catalog(root), root / REGISTRY, *_rooms(root), *(m for m in maps if m)]


def _origins(root: Path) -> dict[str, dict]:
    """{asset: its `source`}: the loader checks the block and keeps only part of it."""
    return {a["id"]: a["source"] for a in json.loads(_catalog(root).read_text(encoding="utf-8"))["assets"]}


def _size(size) -> str:
    return " x ".join(f"{v:.2f}".replace(".", ",") for v in size) + " m (L x P x A)"


def _credit(asset) -> str:
    return f", com crédito a {asset.credit_author or ' e '.join(asset.authors)}" if asset.needs_credit else ""


def export(root: Path) -> Export:
    from scene3d.validate.registry import PROCEDURAL_PROPS
    out, origins = Export(), _origins(root)
    for asset in _library(root).assets.values():
        image = _color_map(asset)
        out.items.append(item(
            MODULE, KIND[asset.kind], asset.id, asset.title,
            summary=_size(asset.size) if asset.size else "", tags=tags(asset.kind, origins[asset.id]["name"]), style=STYLE,
            owner=FREE, license=asset.license_id + _credit(asset), source=origins[asset.id]["page"],
            preview=written(image, root) if image and image.is_file() else ""))
    for name, spec in PROCEDURAL_PROPS.items():
        size = "tamanho escolhido na cena, padrão " if "dims" in spec else ""
        out.items.append(item(MODULE, "object", name, spec["label"], summary=f"desenhado por código; {size}{_size(spec['size'])}",
                              tags=["procedural"], style=STYLE, owner=FREE, license=OWN_WORK, source=REGISTRY))
    for path in _rooms(root):
        room = json.loads(path.read_text(encoding="utf-8"))
        brand = room.get("brand", "")                       # a room without one serves any brand (#cenario-3d-salas-base)
        out.items.append(item(MODULE, "place", room["id"], room.get("title") or room["id"].replace("-", " "), summary=room.get("note", ""),
                              tags=tags("sala", brand), style=STYLE, owner=channel(brand) if brand else FREE, license=ROOM_LICENSE,
                              source=written(path, root)))
    return out
