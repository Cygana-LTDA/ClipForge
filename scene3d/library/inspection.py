"""`python -m scene3d.library inspect ASSET...`: what a model or a material looks like, and how high a
model's surfaces are, before it enters a room (docs/index.html#cenario-3d-catalogo).

One short Blender session (`blender-preview` in the machine queue) renders the front, the back, the side
and the top of every model asked and measures the area of its horizontal faces by height
(scene3d/builder/inspect_main.py). Here the heights are grouped into surfaces, the root nodes of the
glTF are listed with their size and triangles (what a per-piece entry may name in `nodes`), and one
board per model is written: `<out>/inspecao-<id>.png` and `<out>/inspecao.json`. A material gets a wall
with a person of a known height on it, half a metre of it up close and a floor, at the catalog's `tile`.

scale_sheet() is `python -m scene3d.library sheet`: the same session, many assets per page, each one next
to the same person at the same scale. A size or a tile that is wrong shows there at a glance.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import uuid
from pathlib import Path

import numpy as np

from .catalog import Library, default_assets_root
from .fetch import check_file
from .gltfinfo import GltfError, catalog_size, gltf_info, root_nodes

PIXELS = 640
VIEW_LABELS = {"frente": "frente (+z, o lado da câmera)", "fundo": "fundo", "lado": "de lado (+x)",
               "cima": "de cima (a frente embaixo)"}
# A surface worth naming covers at least this share of the model's footprint.
MIN_SHARE = 0.03
MERGE_M = 0.012             # heights closer than this are one surface (a bevelled or slightly bent top)
SECONDS_PER_ASSET = 20.0    # process limit: opening Blender plus this per asset
WALL_M, NEAR_M = 2.2, 0.5   # sides of the two samples of a material
SAMPLE_LABELS = {"parede": f"parede de {WALL_M:.1f} m".replace(".", ","), "perto": "50 cm, de perto",
                 "chao": "chão visto por quem está em pé"}
PERSON_M = 1.75
SHEET_COLS, SHEET_ROWS = 4, 2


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


def view_span(size, view: str) -> float:
    """Metres an orthographic view of a model covers (inspect_main.SPAN with its 10% of air)."""
    w, d, h = size
    return 1.1 * {"cima": max(w, d), "lado": max(d, h)}.get(view, max(w, h))


def _session(library: Library, views: dict, work: Path, root: Path, use_queue: bool, blender, what: str,
             pixels: int = PIXELS) -> tuple[list[dict], dict]:
    """One Blender session over the assets {id: views (models only)}: (its entries, {model id: glTF}). The PNGs
    are in `work`."""
    from scene3d.render import queue
    from scene3d.render.blender import Blender

    items, gltfs = [], {}
    for aid in views:
        asset = library.get(aid)
        if asset is None or asset.kind not in ("model", "material"):
            raise InspectionError(f"{aid!r} não é um modelo nem um material do catálogo")
        checked = [check_file(asset, f, root) for f in asset.files]
        bad = [f"{c.file.path}: {c.detail}" for c in checked if c.status != "ok"]
        if bad:
            raise InspectionError(f"{aid}: {'; '.join(bad)} (python -m scene3d.library fetch)")
        if asset.kind == "model":
            gltfs[aid] = next(c.path for c in checked if c.file.role == "gltf")
        items.append({"id": aid, "views": list(views[aid]) if asset.kind == "model" else [],
                      "files": [{"role": c.file.role, "path": str(c.path.resolve()), "sha256": c.file.sha256}
                                for c in checked]})
    work.mkdir(parents=True, exist_ok=True)
    job = work / "job.json"
    job.write_text(json.dumps({"library": str(Path(library.path).resolve()), "assets": items, "out": str(work),
                               "pixels": pixels, "wall": WALL_M, "near": NEAR_M}, ensure_ascii=False), encoding="utf-8")
    blender = blender or Blender()
    with queue.short_turn(f"scene3d {what} {' '.join(views)[:60]}", queue.KINDS["workbench"], use_queue,
                          memory_label="inspection"):
        code = blender.run(job, 8, 60.0 + SECONDS_PER_ASSET * len(items), work / "blender.log",
                           script="inspect_main.py")
    try:
        result = json.loads((work / "result.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise InspectionError(f"o Blender saiu com {code} sem resultado: "
                              f"{(work / 'blender.log').read_text(encoding='utf-8')[-600:]}") from None
    if code != 0 or not result.get("ok"):
        raise InspectionError(str(result.get("error", f"o Blender saiu com {code}")))
    if [r.get("id") for r in result["assets"]] != list(views):
        raise InspectionError("o resultado não traz os assets pedidos")
    return result["assets"], gltfs


def _tidy(out: Path, work: Path) -> None:
    shutil.rmtree(work, ignore_errors=True)
    try:
        (out / ".partial").rmdir()
    except OSError:
        pass


def inspect(library: Library, ids: list[str], out: Path, *, root: Path | None = None, use_queue: bool = True,
            blender=None, log=print, pixels: int = PIXELS) -> dict:
    """Renders and measures the models and materials `ids`; returns the report (also inspecao.json in `out`)."""
    from scene3d.boards import draw
    from scene3d.person import media

    out = Path(out).resolve()
    work = out / ".partial" / uuid.uuid4().hex[:12]
    try:
        made, gltfs = _session(library, {aid: list(VIEW_LABELS) for aid in ids}, work, root or default_assets_root(),
                               use_queue, blender, "inspect", pixels)
        report = []
        for r in made:
            aid = r["id"]
            if "error" in r:
                report.append({"asset": aid, "error": str(r["error"])})
                log(f"{aid}: ERRO {r['error']}")
                continue
            asset = library.get(aid)
            if pixels > PIXELS:           # a close look: the views themselves, larger than the board shows them
                for p in sorted(work.glob(f"{aid}-*.png")):
                    os.replace(p, out / p.name) if asset.kind == "material" else shutil.copyfile(p, out / p.name)
            if asset.kind == "material":
                report.append(_material_entry(asset, out if pixels > PIXELS else work, work, out, log))
                continue
            w, d, h = asset.size
            found = surfaces(r["horizontal"], float(r["bin"]), w * d)
            tiles = []
            heights = "superfícies: " + (", ".join(f"{s['height']:.2f} m" for s in found) or "nenhuma")
            for name, label in VIEW_LABELS.items():
                img = media.read_image(work / f"{aid}-{name}.png")
                tiles.append((draw.resize(img, draw.TILE_W, draw.TILE_W), label))
            board = draw.board([(_square(t), [label, f"{w:.2f} x {d:.2f} x {h:.2f} m (L x P x A)", heights if k == 0 else ""])
                                for k, (t, label) in enumerate(tiles)], work / "board.png", f"{aid}", cols=4)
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
        _tidy(out, work)


def _material_entry(asset, images: Path, work: Path, out: Path, log) -> dict:
    from scene3d.boards import draw
    from scene3d.person import media
    tiles = []
    for name, label in SAMPLE_LABELS.items():
        img = draw.resize(media.read_image(images / f"{asset.id}-{name}.png"), draw.TILE_W, draw.TILE_W)
        if name == "parede":
            img = _with_person(img, draw.TILE_W / WALL_M, draw.TILE_W * 0.2, draw.TILE_W)
        tile = np.empty((draw.TILE_H, draw.TILE_W, 3), np.uint8)
        tile[:] = draw.BG
        tile[:draw.TILE_W] = img
        tiles.append((tile, [label, _tile_text(asset), "pessoa de 1,75 m" if name == "parede" else ""]))
    board = draw.board(tiles, work / "board.png", asset.id, cols=3)
    final = out / f"inspecao-{asset.id}.png"
    os.replace(board, final)
    log(f"{asset.id}: {_tile_text(asset)}; {final}")
    return {"asset": asset.id, "board": str(final), "tile": asset.tile}


def _title(aid: str) -> str:
    """The id as a tile of the sheet can show it: a longer one would run over its neighbour's."""
    return aid if len(aid) <= 36 else aid[:35] + "…"


def _tile_text(asset) -> str:
    return f"uma repetição = {asset.tile:g} m".replace(".", ",")


_PERSON: list = []


def _person(height_px: float):
    """(rgb, alpha) of the synthetic figure (person/synthetic.py) cut at its own box, `height_px` tall."""
    from scene3d.boards import draw
    from scene3d.person import synthetic
    if not _PERSON:
        rgb, a = synthetic.figure_frame(0.0, {"pixelHeight": 1500.0, "centerU": 540.0, "topV": 200.0})
        rows, cols = np.nonzero(a)
        box = np.s_[rows.min():rows.max() + 1, cols.min():cols.max() + 1]
        _PERSON.append((rgb[box], a[box]))
    rgb, a = _PERSON[0]
    h = max(1, int(round(height_px)))
    w = max(1, int(round(h * a.shape[1] / a.shape[0])))
    return draw.resize(rgb, w, h), draw.resize(a, w, h) / 255.0


def _with_person(img: np.ndarray, px_per_m: float, centre: float, floor: float) -> np.ndarray:
    from scene3d.person import composite
    rgb, a = _person(PERSON_M * px_per_m)
    return composite.over(img, rgb, a, int(round(centre - a.shape[1] / 2)), int(round(floor - a.shape[0])))


def _next_to_person(img: np.ndarray, size, view: str) -> tuple[np.ndarray, str]:
    """The model's view beside the person, on one floor and at one scale, over lines at every half metre: (tile,
    note). A model that would be too small to recognise is also shown enlarged above."""
    from scene3d.boards import draw
    w, d, h = size
    across = d if view == "lado" else w
    W, H, floor, side = draw.TILE_W, draw.TILE_H, draw.TILE_H - 24, 0.62           # side: metres the person takes
    s = min((W - 16) / (side + across + 0.08), (floor - 12) / max(h, PERSON_M + 0.1))
    back = img[2, 2].astype(np.int16)
    canvas = np.empty((H, W, 3), np.uint8)
    canvas[:] = back
    for k in range(int(floor / (0.5 * s)) + 1):
        y = int(round(floor - k * 0.5 * s))
        canvas[y:y + (2 if k == 0 else 1)] = np.clip(back + (60 if k == 0 else 14 if k % 2 else 28), 0, 255)

    def paste(scale: float, centre: float, bottom: float) -> None:
        n = max(2, int(round(view_span(size, view) * scale)))
        small = draw.resize(img, n, n)
        x, y = int(round(centre - n / 2)), int(round(bottom - (h * scale + n) / 2))
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + n), min(H, y + n)
        part = small[y0 - y:y1 - y, x0 - x:x1 - x]
        drawn = np.abs(part.astype(np.int16) - back).max(axis=2) > 4
        canvas[y0:y1, x0:x1][drawn] = part[drawn]
    paste(s, 8 + (side + across / 2) * s, floor)
    note = ""
    tall = PERSON_M * s
    if max(across, h) * s < 0.3 * W:
        room = floor - tall - 24
        free = W - 28 - side * s                          # to the right of the person
        grown = min(free / across, max(room, 0.4 * H) / h)
        if grown > 2 * s:
            paste(grown, W - 12 - across * grown / 2, max(h * grown + 12, 0.45 * H))
            note = f"em cima, ampliado {grown / s:.0f}×"
    return _with_person(canvas, s, 8 + side * s / 2, floor), note


def scale_sheet(library: Library, ids: list[str], out: Path, *, root: Path | None = None, use_queue: bool = True,
                blender=None, log=print) -> dict:
    """Pages `catalogo-NN.png` with every model and material of `ids` next to a person of PERSON_M, and
    catalogo.json. One session (one short turn of the machine) per page."""
    from scene3d.boards import draw
    from scene3d.person import media

    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    per_page = SHEET_COLS * SHEET_ROWS
    pages, errors = [], {}
    total = math.ceil(len(ids) / per_page)
    for n in range(total):
        work = out / ".partial" / uuid.uuid4().hex[:12]
        views = {}
        for aid in ids[n * per_page:(n + 1) * per_page]:
            asset = library.get(aid)
            # the longer side, or a counter 8 m deep would look like a box
            views[aid] = ["lado" if asset and asset.size and asset.size[1] > asset.size[0] else "frente"]
        try:
            made, _ = _session(library, views, work, root or default_assets_root(), use_queue, blender, "sheet")
            tiles = []
            for r in made:
                aid = r["id"]
                asset = library.get(aid)
                if "error" in r:
                    errors[aid] = str(r["error"])
                    log(f"{aid}: ERRO {r['error']}")
                    tiles.append((np.full((draw.TILE_H, draw.TILE_W, 3), 40, np.uint8), [_title(aid), "! não abriu"]))
                elif asset.kind == "material":
                    wall, near = (media.read_image(work / f"{aid}-{v}.png") for v in ("parede", "perto"))
                    side = draw.TILE_W
                    tile = np.empty((draw.TILE_H, side, 3), np.uint8)
                    tile[:] = draw.BG
                    tile[-side:] = _with_person(draw.resize(wall, side, side), side / WALL_M, side * 0.2, side)
                    rest = draw.TILE_H - side - 6
                    tile[:rest] = draw.resize(near, side, side)[:rest]
                    tiles.append((tile, [_title(aid), _tile_text(asset), "em cima, 50 cm de perto"]))
                else:
                    view = views[aid][0]
                    tile, note = _next_to_person(media.read_image(work / f"{aid}-{view}.png"), asset.size, view)
                    w, d, h = asset.size
                    tiles.append((tile, [_title(aid), f"{w:.2f} x {d:.2f} x {h:.2f} m (L x P x A)".replace(".", ","),
                                         "; ".join(x for x in ("visto de lado" if view == "lado" else "", note) if x)]))
            board = draw.board(tiles, work / "board.png", f"catálogo {n + 1}/{total} · pessoa de 1,75 m · linhas a cada 50 cm",
                               cols=SHEET_COLS)
            final = out / f"catalogo-{n + 1:02d}.png"
            os.replace(board, final)
            pages.append({"file": str(final), "assets": list(views)})
            log(f"{final}: {', '.join(views)}")
        finally:
            _tidy(out, work)
    report = {"personM": PERSON_M, "pages": pages, "errors": errors}
    (out / "catalogo.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return report


def _square(tile):
    """The square view in the board's portrait tile, against the bottom, over the same grey."""
    from scene3d.boards import draw
    canvas = np.empty((draw.TILE_H, draw.TILE_W, 3), np.uint8)
    canvas[:] = tile[0, 0]
    top = (draw.TILE_H - tile.shape[0]) // 2
    canvas[top:top + tile.shape[0]] = tile
    return canvas
