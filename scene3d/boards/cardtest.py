"""The disposable card test of F2 (docs/index.html#cenario-3d-pessoa, decided by the user): the
same room, the same cut-out and the same frames rendered in the two composition modes, side by side.

- layer: the room with the shadow-only plane, the person composed over it in 2D (the ad's layer
  geometry, scene3d/person/composite.py);
- card: a copy of the document with every cast entry in `mode: "card"` (static camera only), the
  person rendered by Blender on the plane, with her shadow.

The copy lives in the output folder (never in Git, never next to the real document); the board
`cartao-x-camada-<level>.png` shows, per frame, the layer, the card and a crop around the person at
twice the scale. If the card does not look better than the layer, F4 can be postponed or cut;
the user decides on the board (docs/pendencias.md).
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

import numpy as np

from scene3d.person import composite, media
from scene3d.person.footage import cast_footage
from scene3d.preview.frames import board_rooms, hook_take_of, select_board_frames
from scene3d.render import pipeline
from scene3d.validate import registry as R
from scene3d.validate.issues import loads_strict, read_text

from . import draw
from .run import _scene, limit_per_take


def card_document(document: Path, folder: Path) -> Path:
    """A copy of the scene with every person as a card; timing.edit re-pointed from the new folder."""
    document = Path(document).resolve()
    data = loads_strict(read_text(document))
    card = copy.deepcopy(data)
    edit = (document.parent / data["timing"]["edit"]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    card["timing"]["edit"] = os.path.relpath(edit, folder).replace("\\", "/")
    card["title"] = (data.get("title") or "") + " [teste descartável: cartão parado]"
    for room in card["rooms"]:
        for person in room.get("cast", []):
            person["mode"] = "card"
    dest = folder / f"{document.stem}-cartao.json"
    dest.write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return dest


def crop_person(img: np.ndarray, f, k: int) -> np.ndarray:
    """The lower 60% of the person's silhouette at room frame k (feet, shadow, hands), from her
    alpha (the layer rectangle is the whole frame with the identity layer), as a tile."""
    H, W = img.shape[:2]
    a = composite.output_alpha(f, [k], (W, H))[k]
    ys, xs = np.nonzero(a >= 0.5)
    if ys.size == 0:
        return draw.resize(img, draw.TILE_W, draw.TILE_H)
    top, bottom = int(ys.min()), int(ys.max())
    y1 = min(H, bottom + int(0.12 * (bottom - top)))
    ch = max(16, int((y1 - top) * 0.6))
    cw = min(W, int(ch * draw.TILE_W / draw.TILE_H))
    cx = int((xs.min() + xs.max()) / 2)
    x0 = max(0, min(W - cw, cx - cw // 2))
    y0 = max(0, y1 - ch)
    return draw.resize(img[y0:y1, x0:x0 + cw], draw.TILE_W, draw.TILE_H)


def card_test(document: Path, profile: str, out: Path, *, words: Path | None = None, matte: dict | None = None,
              frames: list[int] | None = None, cache: bool = True, queue: bool = True, blender=None, log=print) -> dict:
    out = Path(out).resolve()
    scene = _scene(document, None)
    if scene.data["camera"]["rig"] != "static":
        raise ValueError("o teste de cartão é com a câmera parada (o cartão ainda não existe com câmera em movimento)")
    pid = R.canonical_profile(profile)
    if R.PROFILES[pid]["select"] != "frames":
        raise ValueError("o teste de cartão compara quadros: use N1, N3 ou N4")
    if frames is None:
        from scene3d.validate.edit import load_words
        w = load_words(Path(words), scene.edit) if words else None
        rooms = [r for r in board_rooms(scene, w) if any(x.id == r["id"] and x.data.get("cast") for x in scene.rooms)]
        picked = limit_per_take(select_board_frames(rooms, scene.fps, hook_take_of(scene), scene.scene_start_frame), 3)
        frames = sorted({p["frame"] for p in picked})
    people = {cf.room: cf for cf in cast_footage(scene, matte)}
    if not any(cf.footage for cf in people.values()):
        raise ValueError("o teste de cartão precisa do recorte da pessoa (camada com matte pronto ou --matte TAKE=pasta)")
    card_doc = card_document(document, out / "cartao")
    renders = {}
    for mode, doc in (("camada", Path(document)), ("cartão", card_doc)):
        req = pipeline.Request(document=doc, profile=pid, out_dir=out / ("camada" if mode == "camada" else "cartao"),
                               words=words, frames=frames, cache=cache, queue=queue, log=log, matte=matte)
        renders[mode] = pipeline.render(req, blender)
    tiles = []
    W = R.PROFILES[pid]["width"]
    rows = []
    for fl, fc in zip(renders["camada"]["frames"], renders["cartão"]["frames"]):
        fr = fl["frame"]
        room = next(r for r in scene.rooms if r.start_frame <= fr < r.end_frame)
        cf = people.get(room.id)
        layer = media.read_image(Path(fl["file"]))
        card = media.read_image(Path(fc["file"]))
        if cf is not None and cf.footage is not None:
            layer = composite.composite(layer, cf.footage, fr - room.start_frame,
                                        contact=composite.contact_of(scene, cf))
        t = (scene.scene_start_frame + fr) / scene.fps
        when = f"{t:.2f}".replace(".", ",")
        tiles.append((draw.resize(layer, draw.TILE_W, draw.TILE_H), [f"camada · quadro {fr} · {when} s", "pessoa em 2D por cima"]))
        tiles.append((draw.resize(card, draw.TILE_W, draw.TILE_H), [f"cartão · quadro {fr}", "pessoa no Blender"]))
        if cf is not None and cf.footage is not None:
            k = fr - room.start_frame
            tiles.append((crop_person(layer, cf.footage, k), ["camada · detalhe", "pés, sombra, mãos"]))
            tiles.append((crop_person(card, cf.footage, k), ["cartão · detalhe", "pés, sombra, mãos"]))
        rows.append({"frame": fr, "layer": fl["file"], "card": fc["file"]})
    board = draw.board(tiles, out / f"cartao-x-camada-{pid}.png",
                       f"teste descartável: camada × cartão parado · {pid} · mesma sala, mesmo recorte", cols=4)
    report = {"profile": pid, "frames": rows, "board": str(board), "cardDocument": str(card_doc),
              "seconds": {m: r["seconds"] for m, r in renders.items()}}
    (out / f"cartao-x-camada-{pid}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n",
                                                     encoding="utf-8")
    return report
