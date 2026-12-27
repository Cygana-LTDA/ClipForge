"""The person of a 3D room grows with its push-in (scene_move.py): the plate enlarges her layer, and the
contact shadow, about the centre of the frame (docs/index.html#cenario-3d-aproximacao)."""
import dataclasses
import json
import subprocess

import numpy as np
import pytest

import ad_grade
import base_stage
import layer_matte
import scene_move
import take_plates
from test_contact_shadow import needs_ffmpeg, plate, room_edit

pytestmark = pytest.mark.render       # FFmpeg de verdade: fora da validação rápida

PUSH = {"rig": "push-in", "height": 1.35, "focal": 26, "distance": 1.1, "travel": 0.5}
MARK = [0.1, 0.0, -1.5]
LEFT, RIGHT, TOP, SOLE = 440, 640, 300, 1600          # the bar of test_contact_shadow.room_edit


def moving_edit(tmp_path, camera, contact=None, **kw):
    ed = room_edit(tmp_path, contact, **kw)
    path = tmp_path / "scene.json"
    scene = json.loads(path.read_text(encoding="utf-8"))
    if camera:
        scene["camera"] = camera
    scene["rooms"][0]["cast"][0]["mark"] = MARK
    path.write_text(json.dumps(scene), encoding="utf-8")
    return ed


def expected(n, frames):
    """Similar triangles: her plane is 2.6 m from the document's camera, level, and the eased walk covers 0.5."""
    u = (n + 0.5) / frames
    return 2.6 / (2.6 - 0.5 * u * u * (3 - 2 * u))


@needs_ffmpeg
def test_the_person_grows_about_the_centre_without_shaking(tmp_path, monkeypatch):
    monkeypatch.setattr(ad_grade, "grade_filter", lambda g: "null")
    ed = moving_edit(tmp_path, PUSH)
    frames = ed.takes[0].frames
    _, got = plate(ed, tmp_path, "anda")
    dark = float(255 - got[0][900, 540])
    cover = (255.0 - got[:, 900, :]) / dark               # share of each pixel of one row she covers
    rows = (255.0 - got[:, :, 540]) / dark
    for n in range(frames):
        z = expected(n, frames)
        left = 540 - cover[n, :540].sum()
        right = 540 + cover[n, 540:].sum()
        assert abs(left - (540 + (LEFT - 540) * z)) < 0.4 and abs(right - (540 + (RIGHT - 540) * z)) < 0.4
        assert abs(960 + rows[n, 960:].sum() - (960 + (SOLE - 960) * z)) < 0.8
        assert abs(960 - rows[n, :960].sum() - (960 + (TOP - 960) * z)) < 0.8
    # whole pixels would make her width go up in steps
    steps = np.diff(cover.sum(axis=1))
    want = np.diff([(RIGHT - LEFT) * expected(n, frames) for n in range(frames)])
    assert np.abs(steps - want).max() < 0.4


@needs_ffmpeg
def test_the_contact_shadow_grows_with_her(tmp_path, monkeypatch):
    monkeypatch.setattr(ad_grade, "grade_filter", lambda g: "null")
    ed = moving_edit(tmp_path, PUSH, contact=True)
    _, got = plate(ed, tmp_path, "sombra")
    sole = int(960 + (SOLE - 960) * expected(len(got) - 1, len(got)))
    assert got[0][1604:1612, 500:580].max() < 200, "colada na sola no começo"
    assert got[-1][sole + 5:sole + 13, 500:580].max() < 200, "e no fim"


@needs_ffmpeg
def test_only_the_push_in_enters_the_keys(tmp_path):
    def keys(camera):
        ed = moving_edit(tmp_path, camera)
        (_, _, _, key, _), = take_plates.plate_jobs(ed, tmp_path, {0})
        return base_stage.base_receipt(ed, tmp_path).key, json.dumps(key)
    off = keys(None)
    assert keys({**PUSH, "rig": "static"}) == off and keys({**PUSH, "rig": "orbit", "pivot": -1.5}) == off
    assert len({off, keys(PUSH), keys({**PUSH, "travel": 0.3})}) == 3


@needs_ffmpeg
def test_captions_see_her_where_the_plate_shows_her(tmp_path):
    ed = moving_edit(tmp_path, PUSH, start=0.3, lead=0.1)
    k = ed.takes[0]
    first = int(round(k.out * ed.fps))
    got = layer_matte.provider(ed, k, tmp_path, [first, first + k.frames - 1], (1080, 1920))
    for f, a in got.items():
        z = expected(f - first, k.frames)
        on = np.nonzero(a[900] > 0.5)[0]
        assert abs(on[0] - (540 + (LEFT - 540) * z)) <= 1 and abs(on[-1] + 1 - (540 + (RIGHT - 540) * z)) <= 1


@needs_ffmpeg
def test_the_frames_of_the_move(tmp_path):
    ed = moving_edit(tmp_path, PUSH, start=0.3, lead=0.1)
    k = ed.takes[0]
    move, = scene_move.take_moves(ed, k, 3)
    assert move.zoom(0) == move.zoom(3) == move.zooms[0], "o pré-roll segura o primeiro quadro"
    assert move.zoom(10) == move.zooms[7] and move.zoom(500) == move.zooms[-1]
    # layout_test.py asks for one frame in the middle of the take with a moved copy of it
    later = dataclasses.replace(k, picture={**k.picture, "start": k.picture["start"] + 0.5}, frames=1)
    move, = scene_move.take_moves(ed, later, 0)
    assert move.zoom(0) == move.zooms[15] and move.frames == k.frames


@needs_ffmpeg
def test_a_layer_that_leaves_the_frame_is_cut_and_one_inside_is_padded(tmp_path):
    for shown, x, y in (((1300, 2300), -100, -50), ((500, 900), 300, 990), ((1200, 600), -60, 40)):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=white:s={shown[0]}x{shown[1]},format=yuva444p",
                              "-vf", f"{scene_move.full_frame(shown, x, y)},alphaextract", "-frames:v", "1", "-f", "rawvideo",
                              "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        a = np.frombuffer(raw, np.uint8).reshape(1920, 1080)
        want = np.zeros_like(a)
        want[max(0, y):y + shown[1], max(0, x):x + shown[0]] = 255
        assert (a == want).all()


@needs_ffmpeg
def test_the_boards_draw_what_the_plate_draws(tmp_path, monkeypatch):
    """scene3d/person/composite.py shows the ad's picture on the boards: same place, same size."""
    from scene3d.person import composite
    from scene3d.person.footage import Footage
    from scene3d.validate import moves
    monkeypatch.setattr(ad_grade, "grade_filter", lambda g: "null")
    ed = moving_edit(tmp_path, PUSH, start=0.0)
    n = ed.takes[0].frames
    _, got = plate(ed, tmp_path, "placa")
    alpha = np.zeros((1920, 1080), np.float32)
    alpha[TOP:SOLE, LEFT:RIGHT] = 1
    f = Footage(take="R1", layer=0, fgr=None, pha=None, base=0, pad=0, lead=0, frames=n, size=(1080, 1920),
                shown=(1080, 1920), x=0, y=0, alpha=None, origin="folder", zoom=moves.layer_zoom(PUSH, MARK, n))
    for k in (0, n - 1):
        body = int(got[k][900, 540])
        out = composite.composite(np.full((1920, 1080, 3), got[k][20, 20], np.uint8), f, k,
                                  {f.index(k): (np.full((1920, 1080, 3), body, np.uint8), alpha)})
        off = np.abs(out[..., 0].astype(int) - got[k]) > 40
        assert off[900].sum() <= 2 and off[:, 540].sum() <= 2, "só o pixel da borda pode diferir"
