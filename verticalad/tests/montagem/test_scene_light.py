"""The person of a 3D room follows its light (scene_light.py): the plate multiplies her by the gains the
room's render left (docs/index.html#cenario-3d-luz-pessoa)."""
import json

import numpy as np
import pytest

import ad_grade
import base_stage
import layer_plan
import scene_light
import take_plates
from test_contact_shadow import _solid, needs_ffmpeg, plate, room_edit

pytestmark = pytest.mark.render       # FFmpeg de verdade: fora da validação rápida

DARK = [[10, 255, 255, 255], [5, 128, 128, 128], [40, 0, 0, 0]]


def edit_with(tmp_path, relight, gains=None, contact=None, start=0, **kw):
    """room_edit() with `cast[].relight` and, with `gains`, what the room's render leaves."""
    ed = room_edit(tmp_path, contact, **kw)
    if not (tmp_path / "skin").exists():
        # FFmpeg's pure red is BT.601: read as BT.709, as the plate does, it is no RGB colour and would clip
        _solid(tmp_path / "m" / "fgr.mp4", "0xB08060")
        (tmp_path / "skin").touch()
    path = tmp_path / "scene.json"
    scene = json.loads(path.read_text(encoding="utf-8"))
    if relight is not None:
        scene["rooms"][0]["cast"][0]["relight"] = relight
    path.write_text(json.dumps(scene), encoding="utf-8")
    manifest = ed.sources["SALA"].path.with_suffix(".render.json")
    manifest.unlink(missing_ok=True)
    if gains is not None:
        manifest.write_text(json.dumps({"relight": [{"room": "sala", "slot": "ana", "startFrame": start, "gains": gains}]}),
                            encoding="utf-8")
    return ed


@needs_ffmpeg
def test_the_person_darkens_with_the_room(tmp_path, monkeypatch):
    monkeypatch.setattr(ad_grade, "grade_filter", lambda g: "null")      # the grade is no straight line
    _, plain = plate(edit_with(tmp_path, None), tmp_path, "sem")
    _, lit = plate(edit_with(tmp_path, True, DARK), tmp_path, "com")
    body = np.s_[800:1200, 500:580]

    def level(frames, n):
        return float(frames[n][body].mean())
    assert abs(level(lit, 5) - level(plain, 5)) <= 2, "luz cheia: a mesma pessoa"
    assert abs(level(lit, 12) - level(plain, 12) * 128 / 255) <= 3
    assert level(lit, 20) <= 1, "sem luz a pessoa some no preto"
    assert np.abs(lit[20][:, :300].astype(int) - plain[20][:, :300]).max() <= 2, "a sala não muda"


@needs_ffmpeg
def test_the_contact_shadow_goes_with_the_light(tmp_path):
    ed = edit_with(tmp_path, True, DARK, contact=True)
    plan, = layer_plan.layer_plans(ed, ed.takes[0], ed.takes[0].frames, 0)
    video = plan.contact_video(plan.folder["pha"])
    import subprocess
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    peak = np.frombuffer(raw, np.uint8).reshape(ed.takes[0].frames, -1).max(axis=1).astype(int)
    assert peak[5] > 60 and abs(peak[12] - peak[5] * 128 / 255) <= 2 and peak[20] == 0
    _, frames = plate(ed, tmp_path, "sombra")             # the inputs of the two stay in order
    assert frames[20][800:1200, 500:580].mean() <= 1


@needs_ffmpeg
def test_only_a_light_that_changes_enters_the_keys(tmp_path):
    def keys(*args, **kw):
        ed = edit_with(tmp_path, *args, **kw)
        (_, _, _, key, _), = take_plates.plate_jobs(ed, tmp_path, {0})
        return base_stage.base_receipt(ed, tmp_path).key, json.dumps(key)
    off = keys(None)
    assert keys(False, DARK) == off and keys(True, [[55, 255, 255, 255]]) == off
    assert len({off, keys(True, DARK), keys(True, DARK[::-1]), keys(True)}) == 4


@needs_ffmpeg
def test_without_the_measure_the_plate_stops(tmp_path):
    (_, _, _, _, encode), = take_plates.plate_jobs(edit_with(tmp_path, True), tmp_path, {0})
    with pytest.raises(scene_light.LightMissing, match="não deixou a medida"):
        encode(tmp_path / "x.mp4")


def test_the_gains_follow_the_scene_frame(tmp_path):
    video = tmp_path / "sala.mp4"
    (tmp_path / "sala.render.json").write_text(json.dumps({"relight": [
        {"room": "b", "slot": "ana", "startFrame": 100, "gains": [[2, 1, 1, 1], [3, 2, 2, 2]]}]}), encoding="utf-8")

    def gains(at, n):
        return [g[0] for g in scene_light.PersonLight("R1", "b", "ana", video, at, n).gains]
    assert gains(100, 5) == [1, 1, 2, 2, 2]
    assert gains(98, 5) == [1, 1, 1, 1, 2], "o pré-roll segura o primeiro"
    assert gains(103, 4) == [2, 2, 2, 2], "depois da sala, o último"
    assert scene_light.PersonLight("R1", "b", "outra", video, 100, 5).gains is None
