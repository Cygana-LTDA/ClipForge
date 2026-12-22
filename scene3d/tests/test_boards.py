"""Boards: labelled grid through FFmpeg (no fontconfig, `%` in labels), guides, before/after and
the card test's document copy."""
import json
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


# ---------------------------------------------------------------- text-chart (calibration of TEXT_MAX_GLYPH_PX)

def test_text_chart_is_a_valid_room_with_the_letters_at_the_stated_height(tmp_path):
    from scene3d.boards import textchart as T
    from scene3d.library.catalog import load_library
    from scene3d.lint import boxes, collision
    from scene3d.validate.document import validate_file
    chart = T.make_chart(tmp_path)
    key = json.loads(chart["key"].read_text(encoding="utf-8"))
    assert [r["row"] for r in key["rows"]] == [f"{c}{i + 1}" for c in "AB" for i in range(len(T.SIZES_PX))]
    # measured on the drawing: round letters overshoot the capital's height a little
    assert all(r["nominalPx"] <= r["px"] <= r["nominalPx"] * 1.08 + 0.25 for r in key["rows"]), key["rows"]
    assert json.loads(chart["reading"].read_text(encoding="utf-8")) == {r["row"]: "" for r in key["rows"]}
    res = validate_file(chart["document"], library=load_library(chart["library"]))
    assert res.valid and not res.issues, [i.line() for i in res.issues]
    # the front of the poster shows at one texture height per OVERSAMPLE: PX_PER_M holds on the frame
    room = res.resolved.rooms[0]
    (cam, _, _), = collision.room_cameras(res.resolved, room, {})
    front = sorted(boxes.corners(boxes.placements(room.data, res.resolved.library)[0]), key=lambda p: -p[2])[:4]
    vs = [cam.project(p, 1080, 1920)[1] for p in front]
    assert abs((max(vs) - min(vs)) - T.HEIGHT_PX) < 1.0
    assert {i for _, i in ((f, collision.frame_view(cam, [p] * 8)) for f, p in enumerate(front))} == {"in"}


def test_text_chart_score_ignores_a_lucky_small_row():
    from scene3d.boards import textchart as T
    rows = [{"row": f"A{i}", "contrast": "alto", "px": px, "letters": "CDHKN"} for i, px in enumerate((24, 12, 8, 6))]
    key = {"schema": T.CHART_SCHEMA, "version": 1, "rows": rows}
    res = T.score(key, {"A0": "c d h k n", "A1": "CDHKZ", "A2": "CZZZZ", "A3": "CDHKN"})
    assert [r["right"] for r in res["rows"]] == [5, 4, 1, 5] and res["readableFromPx"] == {"alto": 12}
    assert T.score(key, {})["readableFromPx"] == {"alto": None}
    with pytest.raises(ValueError):
        T.score(key, {"Z9": "C"})
