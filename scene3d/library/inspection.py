"""`python -m scene3d.library inspect ASSET...`: what a model looks like and how high its surfaces are,
before it enters a room (docs/index.html#cenario-3d-catalogo).

One short Blender session (Workbench, `blender-preview` in the machine queue) renders the front, the
back and the top of every model asked and measures the area of its horizontal faces by height
(scene3d/builder/inspect_main.py). Here the heights are grouped into surfaces, the root nodes of the
glTF are listed with their size and triangles (what a per-piece entry may name in `nodes`), and one
board per model is written: `<out>/inspecao-<id>.png` and `<out>/inspecao.json`.
"""
from __future__ import annotations

import json
import os
import shutil
import uuid
from pathlib import Path

from .catalog import Library, default_assets_root
from .fetch import check_file
from .gltfinfo import GltfError, catalog_size, gltf_info, root_nodes

PIXELS = 640
VIEW_LABELS = {"frente": "frente (+z, o lado da câmera)", "fundo": "fundo", "cima": "de cima (a frente embaixo)"}
# A surface worth naming covers at least this share of the model's footprint.
MIN_SHARE = 0.03
MERGE_M = 0.012             # heights closer than this are one surface (a bevelled or slightly bent top)
SECONDS_PER_ASSET = 20.0    # process limit: opening Blender plus this per model


class InspectionError(RuntimeError):
    pass


def surfaces(horizontal: dict, bin_m: float, footprint: float) -> list[dict]:
    """[{"height" (m), "area" (m2), "share" of the footprint}] from the lowest to the highest."""
    groups: list[list[tuple[float, float]]] = []
    for k, area in sorted((int(k), float(v)) for k, v in horizontal.items()):
        height = k * bin_m
        if groups and height - groups[-1][-1][0] <= MERGE_M:
            groups[-1].append((height, area))
        else:
            groups.append([(height, area)])
    out = []
    for g in groups:
        area = sum(a for _, a in g)
        if area >= MIN_SHARE * footprint:
            out.append({"height": round(sum(h * a for h, a in g) / area, 3), "area": round(area, 3),
                        "share": round(area / footprint, 2)})
    return out


def pieces(gltf: Path, scale: float) -> list[dict]:
    """The root nodes of the glTF, each with its size after `scale` and its triangles."""
    out = []
    for name in root_nodes(gltf):
        if not name:
            continue
        try:
            info = gltf_info(gltf, [name])
        except GltfError:          # an empty or a node without triangles
            continue
        out.append({"node": name, "size": [round(v, 3) for v in catalog_size(info["extent"], scale)],
                    "triangles": info["triangles"]})
    return out


def inspect(library: Library, ids: list[str], out: Path, *, root: Path | None = None, use_queue: bool = True,
            blender=None, log=print) -> dict:
    """Renders and measures the models `ids`; returns the report (also inspecao.json in `out`)."""
    from scene3d.boards import draw
    from scene3d.person import media
    from scene3d.render import queue
    from scene3d.render.blender import Blender

    root = root or default_assets_root()
    items, gltfs = [], {}
    for aid in ids:
        asset = library.get(aid)
        if asset is None or asset.kind != "model":
            raise InspectionError(f"{aid!r} não é um modelo do catálogo")
        checked = [check_file(asset, f, root) for f in asset.files]
        bad = [f"{c.file.path}: {c.detail}" for c in checked if c.status != "ok"]
        if bad:
            raise InspectionError(f"{aid}: {'; '.join(bad)} (python -m scene3d.library fetch)")
        gltfs[aid] = next(c.path for c in checked if c.file.role == "gltf")
        items.append({"id": aid, "files": [{"role": c.file.role, "path": str(c.path.resolve()),
                                            "sha256": c.file.sha256} for c in checked]})
    out = Path(out).resolve()
    work = out / ".partial" / uuid.uuid4().hex[:12]
    work.mkdir(parents=True, exist_ok=True)
    try:
        job = work / "job.json"
        job.write_text(json.dumps({"library": str(Path(library.path).resolve()), "assets": items, "out": str(work),
                                   "pixels": PIXELS}, ensure_ascii=False), encoding="utf-8")
        blender = blender or Blender()
        with queue.short_turn(f"scene3d inspect {' '.join(ids)[:60]}", queue.KINDS["workbench"], use_queue):
            code = blender.run(job, 8, 60.0 + SECONDS_PER_ASSET * len(ids), work / "blender.log",
                               script="inspect_main.py")
        try:
            result = json.loads((work / "result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise InspectionError(f"o Blender saiu com {code} sem resultado: "
                                  f"{(work / 'blender.log').read_text(encoding='utf-8')[-600:]}") from None
        if code != 0 or not result.get("ok"):
            raise InspectionError(str(result.get("error", f"o Blender saiu com {code}")))
        if [r.get("id") for r in result["assets"]] != ids:
            raise InspectionError("o resultado não traz os modelos pedidos")
        report = []
        for r in result["assets"]:
            aid = r["id"]
            if "error" in r:
                report.append({"asset": aid, "error": str(r["error"])})
                log(f"{aid}: ERRO {r['error']}")
                continue
            asset = library.get(aid)
            w, d, h = asset.size
            found = surfaces(r["horizontal"], float(r["bin"]), w * d)
            tiles = []
            heights = "superfícies: " + (", ".join(f"{s['height']:.2f} m" for s in found) or "nenhuma")
            for name, label in VIEW_LABELS.items():
                img = media.read_image(work / f"{aid}-{name}.png")
                tiles.append((draw.resize(img, draw.TILE_W, draw.TILE_W), label))
            board = draw.board([(_square(t), [label, f"{w:.2f} x {d:.2f} x {h:.2f} m (L x P x A)", heights])
                                for t, label in tiles], work / "board.png", f"{aid}", cols=3)
            final = out / f"inspecao-{aid}.png"
            os.replace(shutil.copyfile(board, work / "final.png"), final)
            entry = {"asset": aid, "board": str(final), "size": [w, d, h], "surfaces": found,
                     "pieces": pieces(gltfs[aid], asset.scale)}
            report.append(entry)
            log(f"{aid}: {w:.2f} x {d:.2f} x {h:.2f} m; {heights}; {final}")
        data = {"assets": report}
        tmp = work / "inspecao.json"
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, out / "inspecao.json")
        return data
    finally:
        shutil.rmtree(work, ignore_errors=True)
        try:
            (out / ".partial").rmdir()
        except OSError:
            pass


def _square(tile):
    """The square view in the board's portrait tile, against the bottom, over the same grey."""
    import numpy as np
    from scene3d.boards import draw
    canvas = np.empty((draw.TILE_H, draw.TILE_W, 3), np.uint8)
    canvas[:] = tile[0, 0]
    top = (draw.TILE_H - tile.shape[0]) // 2
    canvas[top:top + tile.shape[0]] = tile
    return canvas
