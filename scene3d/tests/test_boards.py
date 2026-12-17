"""Boards: labelled grid through FFmpeg (no fontconfig, `%` in labels), guides, before/after and
the card test's document copy."""
import shutil

import numpy as np
import pytest

from scene3d.boards import draw
from scene3d.boards.cardtest import card_document
from scene3d.person import media
from scene3d.validate.document import validate_file

from .conftest import ROOT, load_json

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no PATH")
PILOT = ROOT / "scene3d" / "pilots" / "pixel-escritorio" / "scene.json"


def test_guides_tint_the_unsafe_union_once():
    img = np.full((640, 360, 3), 100, np.uint8)
    out = draw.guides(img, unsafe=[(0, 0, 1080, 300), (0, 0, 1080, 300), (900, 0, 1080, 1920)],
                      band=(120, 1100, 960, 1260), head=(400, 500, 600, 700))
    inside = out[50, 50].astype(int)
    assert inside[0] > 100 and inside[1] < 100                 # tinted red, once despite the duplicate
    assert tuple(out[50, 150]) == tuple(out[60, 150])          # same tint over the overlap
    assert tuple(out[400, 100]) != (100, 100, 100)             # inside the caption band
    assert tuple(out[320, 100]) == (100, 100, 100)             # untouched


@needs_ffmpeg
def test_board_png(tmp_path):
    tile = np.full((draw.TILE_H, draw.TILE_W, 3), 90, np.uint8)
    path = draw.board([(tile, ["R1 #1 · quadro 0 · 0,50 s", "início do take", "! pretos esmagados (13%)"]),
                       (tile, ["R1 #2", "meio"])], tmp_path / "b.png", "R1 · N1 · teste")
    img = media.read_image(path)
    assert img.shape[1] == draw.PAD + 2 * (draw.TILE_W + draw.PAD)
    assert img[60:80, 10:200].max() > 150                      # the label was drawn
    ba = draw.side_by_side(tile, tile, ("antes", "depois"), tmp_path / "ab.png")
    assert ba.is_file()


def test_card_document_copy(tmp_path):
    dest = card_document(PILOT, tmp_path / "cartao")
    data = load_json(dest)
    assert all(p["mode"] == "card" for r in data["rooms"] for p in r.get("cast", []))
    res = validate_file(dest)
    assert res.valid, [i.line() for i in res.issues]
    assert load_json(PILOT)["rooms"][0]["cast"][0]["mode"] == "layer"     # the pilot is untouched
