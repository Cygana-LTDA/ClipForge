"""The recorded person on her mark (fase J): the fit from the measured cut-out, the N0 warning, the
synthetic words and the pilot over a real file. Videos are small ones made here; nothing renders."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from scene3d.lint.cutout import CODE, lint_cutouts
from scene3d.lint.geometry import LintReport
from scene3d.person import fit, pilot, placement, recording
from scene3d.person.__main__ import main as person_main
from scene3d.person.footage import CastFootage, Footage, cast_footage, materials_by_room
from scene3d.validate.document import validate_file
from scene3d.validate.edit import load_edit, load_words, synthetic_words, text_words

from .conftest import FIXTURES
from .person_piece import make_piece as moving_piece, still_recording

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no PATH")
CAM = {"rig": "static", "height": 1.35, "focal": 26, "distance": 1.1}
MARK = [0.1, 0.0, -1.5]


def _pha(path, frames):
    h, w = frames[0].shape
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", "30",
                    "-i", "-", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "gray", str(path)],
                   input=b"".join(f.tobytes() for f in frames), check=True)
    return path


def _footage(pha, n, **kw):
    base = dict(take="R1", layer=0, fgr=pha, pha=pha, base=0, pad=0, lead=0, frames=n, size=(1080, 1920),
                shown=(1080, 1920), x=0, y=0, alpha=None, origin="folder")
    return Footage(**{**base, **kw})


def make_piece(folder):
    return moving_piece(folder, still=True)                # nothing here needs her to move


def _body(top, feet, cx=180, arm=False):
    a = np.zeros((640, 360), np.uint8)
    a[top:feet, cx - 20:cx + 20] = 255
    if arm:
        a[top + 60:top + 80, cx:cx + 150] = 255
    return a


@needs_ffmpeg
def test_measure_is_the_median_and_ignores_an_arm_and_a_bad_frame(tmp_path):
    frames = [_body(100, 500, arm=k % 3 == 0) for k in range(9)]
    frames[4] = np.full((640, 360), 255, np.uint8)               # one broken frame of the matte
    m = fit.measure(_footage(_pha(tmp_path / "a.mp4", frames), 9))
    assert (m.top, m.feet) == (300, 1500) and abs(m.center - 540) <= 3 and not m.feet_out


@needs_ffmpeg
def test_the_recorded_width_is_the_one_of_the_file_not_of_the_matte(tmp_path):
    f = _footage(None, 1)
    f.source = _pha(tmp_path / "raw.mp4", [_body(100, 500)])
    assert f.size[0] == 1080 and fit.recorded_width(f) == 360


@needs_ffmpeg
def test_feet_out_of_the_frame_ask_for_a_scale(tmp_path):
    m = fit.measure(_footage(_pha(tmp_path / "a.mp4", [_body(100, 640)] * 4), 4))
    assert m.feet_out
    with pytest.raises(fit.FitError, match="--scale"):
        fit.fit(CAM, MARK, 1.75, m)
    got = fit.fit(CAM, MARK, 1.75, m, scale=0.8)
    fig = placement.figure(CAM, MARK, 1.75)
    assert got["scale"] == 0.8 and abs(got["y"] + m.top * 0.8 - fig["topV"]) <= 1


@needs_ffmpeg
def test_empty_matte_is_an_error(tmp_path):
    with pytest.raises(fit.FitError, match="vazio"):
        fit.measure(_footage(_pha(tmp_path / "a.mp4", [np.zeros((640, 360), np.uint8)] * 3), 3))


def test_fit_puts_feet_and_height_on_the_mark():
    m = fit.Measure(top=99, feet=1893, center=568, feet_out=False, top_out=False, frames=9)
    got = fit.fit(CAM, MARK, 1.75, m)
    fig = placement.figure(CAM, MARK, 1.75)
    s = got["scale"]
    assert abs(got["y"] + m.feet * s - fig["feetV"]) <= 1 and abs(got["x"] + m.center * s - fig["centerU"]) <= 1
    assert abs((m.feet - m.top) * s - fig["pixelHeight"]) <= 1
    # and N0 agrees with it
    f = _footage(None, 9, shown=(1080 * s, 1920 * s), x=got["x"], y=got["y"])
    cf = CastFootage(room="r", slot="leon", mode="layer", take="R1", mark=MARK, height=1.75, footage=f)
    assert fit.off_mark(CAM, cf, m) is None
    f.y += 60
    assert fit.off_mark(CAM, cf, m)["dv"] == pytest.approx(60, abs=1)


def test_the_bottom_edge_matters_only_when_the_framing_shows_the_feet():
    cf = CastFootage(room="r", slot="leon", mode="layer", take="R1", mark=MARK, height=1.75)
    assert fit.feet_expected(CAM, cf)
    close = CastFootage(room="r", slot="leon", mode="layer", take="R1", mark=[0.0, 0.0, -0.3], height=1.75)
    assert not fit.feet_expected({**CAM, "distance": 0.2}, close)
    assert not fit.feet_expected({**CAM, "rig": "dolly-lateral"}, cf)


@pytest.mark.render                 # 10 s of FFmpeg
@needs_ffmpeg
def test_n0_warns_and_fit_writes_the_layer(tmp_path, capsys):
    doc, _ = make_piece(tmp_path / "peca")
    edit_path = doc.parent / "edit.json"

    def report():
        scene = validate_file(doc).resolved
        r = LintReport(scene.fps, scene.total_frames, scene.scene_start_frame)
        lint_cutouts(scene, r)
        return r
    assert report().findings == []                       # the synthetic recording follows the sheet
    edit = json.loads(edit_path.read_text(encoding="utf-8"))
    edit["takes"][0]["layers"][0].update({"scale": 0.7, "x": 300, "y": 0})
    edit_path.write_text(json.dumps(edit), encoding="utf-8")
    assert [f.code for f in report().findings] == [CODE]
    before, scene_before = edit_path.read_bytes(), doc.read_bytes()
    assert person_main(["fit", "--document", str(doc), "--take", "R1", "--dry-run"]) == 0
    assert edit_path.read_bytes() == before and doc.read_bytes() == scene_before
    assert person_main(["fit", "--document", str(doc), "--take", "R1"]) == 0
    layer = json.loads(edit_path.read_text(encoding="utf-8"))["takes"][0]["layers"][0]
    assert abs(layer["scale"] - 1) < 0.03 and layer["matte"] == "gravacao/matte"
    assert (edit_path.parent / "revisoes" / "edit.r001.json").read_bytes() == before
    # the width of the file as filmed goes to the scene document, once, with its revision
    written = json.loads(doc.read_text(encoding="utf-8"))
    assert written["rooms"][0]["cast"][0].pop("recordedWidth") == 1080 and written == json.loads(scene_before)
    assert (doc.parent / "revisoes" / "scene.r001.json").read_bytes() == scene_before
    capsys.readouterr()
    assert person_main(["fit", "--document", str(doc), "--take", "R1"]) == 0
    assert "nada gravado" in capsys.readouterr().out
    assert report().findings == []
    assert person_main(["fit", "--document", str(doc), "--take", "R9"]) == 2
    assert "nada foi gravado" in capsys.readouterr().err


def test_synthetic_words_are_marked_and_load(tmp_path):
    edit = FIXTURES / "edit" / "edit.json"
    out = tmp_path / "words.json"
    assert person_main(["words", "--edit", str(edit), "--out", str(out)]) == 0
    assert synthetic_words(out) and not synthetic_words(FIXTURES / "edit" / "words.json")
    info = load_edit(edit)
    words = load_words(out, info)
    for k in info.takes:
        if k.has_words:
            assert len(words[k.id]) == len(k.words) and 0 <= words[k.id][0] < words[k.id][-1] < k.frames / info.fps
    heard = tmp_path / "heard.json"
    shutil.copyfile(FIXTURES / "edit" / "words.json", heard)
    assert person_main(["words", "--edit", str(edit), "--out", str(heard)]) == 2          # never over heard words
    assert heard.read_bytes() == (FIXTURES / "edit" / "words.json").read_bytes()
    out.write_text('{"synthetic": [["a", 0, 1]]}', encoding="utf-8")                       # a take with that id
    assert not synthetic_words(out)


@needs_ffmpeg
def test_pilot_with_a_recording(tmp_path, capsys):
    doc, _ = make_piece(tmp_path / "peca")
    raw, matte = doc.parent / "gravacao" / "raw.mp4", doc.parent / "gravacao" / "matte"
    raw_before = raw.read_bytes()
    out = tmp_path / "piloto"
    args = ["--out", str(out), "--recording", str(raw), "--matte", str(matte), "--start", "1", "--end", "3", "--prepare-only"]
    assert pilot.main(args) == 2                                     # the pilot's lights wait for words
    assert "--words synthetic" in capsys.readouterr().err and not (out / "edit.json").exists()
    assert pilot.main([*args, "--words", "synthetic"]) == 0
    edit = json.loads((out / "edit.json").read_text(encoding="utf-8"))
    take = edit["takes"][0]
    assert (take["source"], take["start"], take["end"]) == (recording.SOURCE, 1.0, 3.0)
    assert take["layers"][0]["source"] == recording.SOURCE and edit["sources"]["SALA"]["kind"] == "scene3d"
    info = json.loads((out / "pilot.json").read_text(encoding="utf-8"))
    assert info["synthetic"] and synthetic_words(out / "words.json") and raw.read_bytes() == raw_before
    assert not (out / "va-cache").exists() and not list(out.glob(".*.json"))
    assert "scene3d.person fit" in capsys.readouterr().out
    # a new ad asks for the colours as written and for the voice on the mouth; run again over one without the fields, it stays without them
    assert edit["overlay"]["color"] == "bt709" and edit["mix"].pop("voiceSync") is True
    del edit["overlay"]["color"]
    (out / "edit.json").write_text(json.dumps(edit), encoding="utf-8")
    assert pilot.main([*args, "--words", "synthetic"]) == 0
    again = json.loads((out / "edit.json").read_text(encoding="utf-8"))
    assert "color" not in again["overlay"] and "voiceSync" not in again.get("mix", {})


@needs_ffmpeg
def test_pilot_over_the_users_edit_keeps_a_revision(tmp_path):
    doc, words = make_piece(tmp_path / "peca")
    edit_path = doc.parent / "edit.json"
    before = edit_path.read_bytes()
    args = ["--out", str(tmp_path / "out"), "--recording", str(doc.parent / "gravacao" / "raw.mp4"), "--edit",
            str(edit_path), "--document", str(doc), "--words", str(words), "--prepare-only"]
    assert pilot.main([*args, "--start", "900"]) == 2
    assert edit_path.read_bytes() == before                         # refused: nothing written
    assert pilot.main(args) == 0
    take, old = (json.loads(b)["takes"][0] for b in (edit_path.read_bytes(), before))
    assert (take["source"], take["start"], take["end"]) == (old["source"], old["start"], old["end"])
    assert json.loads(edit_path.read_bytes()).get("overlay") == json.loads(before).get("overlay")
    assert take["layers"][0]["matte"] == old["layers"][0]["matte"]
    assert (edit_path.parent / "revisoes" / "edit.r001.json").read_bytes() == before


def test_pilot_refuses_mixed_options(tmp_path, capsys):
    assert pilot.main(["--out", str(tmp_path), "--matte", str(tmp_path)]) == 2
    assert pilot.main(["--out", str(tmp_path), "--recording", "x.mp4", "--audio", "a.wav", "--transcript", "t.json"]) == 2


@needs_ffmpeg
def test_the_n5_piece_has_the_matte_and_the_shadow_plane(tmp_path):
    """The versioned E2E room alone cannot show the person: its edit reframes the plate (frame.scale
    1.2) and names a camera that does not exist. person_piece gives it both."""
    bare = cast_footage(validate_file(FIXTURES / "e2e" / "sala-servidor.json").resolved)[0]
    assert bare.footage is None and any("scale 1.2" in n for n in bare.notes)
    doc, _ = make_piece(tmp_path / "peca")
    scene = validate_file(doc).resolved
    by_room, people = materials_by_room(scene)
    assert people[0].footage is not None and people[0].notes == []
    material = by_room["rack"][0]
    assert len(material["pha"]) == 64 and len(material["plane"]) == 4 and material["shown"] == [1080, 1920]


@needs_ffmpeg
@pytest.mark.parametrize("heard", [False, True])
def test_the_pilot_marks_the_words_nobody_spoke(tmp_path, monkeypatch, heard):
    """Evenly spaced times carry `synthetic: true` in words.json and in the ad's word cache, so an
    approval and a delivery refuse them; the words of a transcript carry nothing."""
    monkeypatch.setenv("CLIPFORGE_VA_CACHE_DIR", str(tmp_path / "va-cache"))
    transcript = None
    if heard:
        transcript = tmp_path / "transcript.json"
        transcript.write_text(json.dumps({"words": [{"text": w, "startSeconds": i * 0.3, "endSeconds": i * 0.3 + 0.2}
                                                    for i, w in enumerate(("um", "dois", "três"))]}), encoding="utf-8")

    def recorded(out, camera, mark, height, seconds, text, audio=None, words=None):
        still_recording(out, camera, mark, height)
        tokens = [w[0] for w in words] if words else text_words(text)
        (out / "whisper.json").write_text(json.dumps([{"text": w, "start": i * 0.2, "end": i * 0.2 + 0.1}
                                                      for i, w in enumerate(tokens)]), encoding="utf-8")
        return {"raw": str(out / "raw.mp4"), "takeStart": 0.0, "takeEnd": 4.0}
    monkeypatch.setattr(pilot.synthetic, "make_recording", recorded)
    info = pilot.prepare(tmp_path / "peca", transcript=transcript, log=lambda m: None)
    words = Path(info["words"])
    assert synthetic_words(words) is not heard
    assert load_words(words, load_edit(Path(info["edit"])))["R1"]
    [entry] = [p for p in Path(info["vaCache"]).rglob("*.json") if "words" in json.loads(p.read_text(encoding="utf-8"))]
    assert json.loads(entry.read_text(encoding="utf-8")).get("synthetic", False) is not heard
    edit = json.loads(Path(info["edit"]).read_text(encoding="utf-8"))
    assert edit["overlay"].pop("color") == "bt709"                       # new; made again without it, it stays without it
    Path(info["edit"]).write_text(json.dumps(edit), encoding="utf-8")
    pilot.prepare(tmp_path / "peca", transcript=transcript, log=lambda m: None)
    assert "color" not in json.loads(Path(info["edit"]).read_text(encoding="utf-8"))["overlay"]
