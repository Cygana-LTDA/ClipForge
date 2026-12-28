"""Boards: labelled grid through FFmpeg (no fontconfig, `%` in labels), guides, before/after and
the card test's document copy."""
import json
import shutil
import subprocess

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


def test_an_estimated_head_box_is_dashed():
    img = np.full((640, 360, 3), 100, np.uint8)
    kw = {"unsafe": [], "band": None, "head": (400, 500, 600, 800)}
    solid, dashed = draw.guides(img, **kw), draw.guides(img, **kw, estimated=True)
    count = [int((g == draw.HEAD).all(axis=2).sum()) for g in (solid, dashed)]
    assert 0 < count[1] < count[0]


@needs_ffmpeg
def test_clean_video_has_the_person_over_every_frame(tmp_path):
    """The clean MP4 of --video: same frames as the level, the person on top, no guides; the file name
    says it is an approximation."""
    from types import SimpleNamespace

    from scene3d.boards.run import person_video
    from scene3d.person.footage import Footage

    def encode(path, frames, pix):
        h, w = frames[0].shape[:2]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pix, "-s", f"{w}x{h}", "-r", "30",
                        "-i", "-", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "gray" if pix == "gray" else "yuv444p",
                        str(path)], input=b"".join(f.tobytes() for f in frames), check=True)
        return path
    n = 10
    room = encode(tmp_path / "sala.mp4", [np.full((192, 108, 3), 60, np.uint8)] * n, "rgb24")
    fgr = encode(tmp_path / "fgr.mp4", [np.full((192, 108, 3), 220, np.uint8)] * n, "rgb24")
    alpha = np.zeros((192, 108), np.uint8)
    alpha[60:160, 40:70] = 255
    pha = encode(tmp_path / "pha.mp4", [alpha] * n, "gray")
    f = Footage(take="R1", layer=0, fgr=fgr, pha=pha, base=0, pad=0, lead=0, frames=n, size=(1080, 1920),
                shown=(1080, 1920), x=0, y=0, alpha=None, origin="folder")
    scene = SimpleNamespace(fps=30, rooms=[SimpleNamespace(id="a", start_frame=0, end_frame=6, data={"cast": [{"slot": "leon"}]}),
                                           SimpleNamespace(id="b", start_frame=6, end_frame=n)])
    manifest = {"mp4": str(room), "frames": n, "profile": {"width": 108, "height": 192, "range": [0, n]}}
    out = person_video(scene, manifest, {"a": SimpleNamespace(footage=f, room="a", slot="leon", mode="layer")}, tmp_path / "pessoa-N6.mp4", chunk=4)
    assert out.name == "pessoa-N6-composicao-aproximada.mp4" and not list(tmp_path.glob(".*"))
    got = media.decode_range(out, 0, n, (108, 192))
    assert all(g[100, 55].mean() > 190 for g in got[:6]) and all(g[100, 55].mean() < 80 for g in got[6:])
    assert got[0][20, 20].mean() < 80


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

# ---------------------------------------------------------------- the ad's colour on the boards

@needs_ffmpeg
def test_the_board_has_the_colour_of_the_ad_s_plate(tmp_path):
    """colour.graded over a frame against the ad's own filters (plate_filters.take_filter_parts) over the same frame as
    a plate: the same colour, sharpening aside."""
    from types import SimpleNamespace

    from scene3d.person import adlink, colour
    y, x = np.mgrid[0:1920, 0:1080].astype(np.float32)
    img = np.stack([x / 1080 * 200 + 20, y / 1920 * 180 + 30, (x + y) / 3000 * 160 + 40], -1).astype(np.uint8)
    edit = tmp_path / "edit.json"
    edit.write_text(json.dumps({"grade": {"preset": "lotus-dark", "exposure": -0.3}}), encoding="utf-8")
    take = SimpleNamespace(id="R1", frame={"scale": 1.0, "cropX": 0, "cropY": 0, "face": [540, 700]}, zoom=1.0, grade=None)
    ed = SimpleNamespace(version=2, fps=30, data={"grade": {"preset": "lotus-dark", "exposure": -0.3}})
    _, post = adlink.plate_filters().take_filter_parts(ed, take, False)
    plate = ",".join(f for f in post if not f.startswith("unsharp"))
    run = subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-i", "-", "-vf",
                          f"{colour.TO_PLATE},{plate},{colour.FROM_PLATE}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         input=img.tobytes(), capture_output=True, check=True)
    want = np.frombuffer(run.stdout, np.uint8).reshape(img.shape).astype(int)
    grade = colour.grade_of(edit)
    got, again = colour.graded([img, img], grade)
    assert np.abs(got.astype(int) - want).mean() < 1.5 and np.abs(got.astype(int) - again).mean() < 1.5
    assert got[20:60, 20:60].mean() < img[20:60, 20:60].mean() - 15          # the vignette and the contrast are there
    (tmp_path / "padrao.json").write_text("{}", encoding="utf-8")
    assert colour.grade_of(tmp_path / "padrao.json") == adlink.ad_grade().GRADES["lotus-dark"]
    (tmp_path / "neutro.json").write_text('{"defaults": "neutral"}', encoding="utf-8")   # another channel: no Lotus colour
    assert colour.grade_of(tmp_path / "neutro.json") == adlink.ad_grade().GRADES["neutral"]
    (tmp_path / "ruim.json").write_text('{"grade": "sepia"}', encoding="utf-8")
    with pytest.raises(ValueError):
        colour.grade_of(tmp_path / "ruim.json")


def test_a_flag_that_only_the_colour_causes_says_so():
    from scene3d.boards.run import graded_flags
    assert graded_flags([], ["escuro (mediana 31)"]) == ["escuro (mediana 31), só com a cor do anúncio"]
    assert graded_flags(["escuro (mediana 34)"], ["escuro (mediana 22)"]) == ["escuro (mediana 22)"]
    assert graded_flags(["claro demais (mediana 221)"], []) == []


@needs_ffmpeg
def test_before_and_after_never_compare_two_colours(tmp_path, monkeypatch):
    """A round made before the boards had the ad's colour is compared with the frames as rendered."""
    from scene3d.boards import run as R
    files = {}
    for name, value in (("antes", 50), ("cor", 200), ("sem-cor", 60)):
        files[name] = str(media.write_png(tmp_path / f"{name}.png", np.full((64, 36, 3), value, np.uint8)))
    pairs = []
    monkeypatch.setattr(R.draw, "side_by_side", lambda a, b, labels, out: pairs.append((int(a.mean()), int(b.mean()), labels)) or out)
    frame = {"frame": 3, "board": "R1", "tile": files["cor"], "plainTile": files["sem-cor"]}
    report = {"profile": "N3", "grade": "eq=contrast=1.1", "frames": [frame]}
    old = tmp_path / "boards-N3.json"
    old.write_text(json.dumps({"profile": "N3", "frames": [{"frame": 3, "tile": files["antes"]}]}), encoding="utf-8")
    R.before_after(old, report, tmp_path)
    old.write_text(json.dumps({**report, "frames": [{**frame, "tile": files["antes"]}]}), encoding="utf-8")
    R.before_after(old, report, tmp_path)
    assert [p[:2] for p in pairs] == [(50, 60), (50, 200)]
    assert all("sem a cor do anúncio" in x for x in pairs[0][2]) and not any("sem a cor" in x for x in pairs[1][2])
