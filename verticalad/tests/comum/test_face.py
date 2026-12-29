"""face.py: the face that an edit.json says, converted to the raw frame, and the command. Finding the face is in media/tests/test_face.py."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import face


def test_edit_face_to_raw_v1_cygana():
    frame = {"scale": 1.3, "cropX": 0, "cropY": 540, "face": [630, 640]}
    x, y = face.edit_face_to_raw(frame["face"], frame)
    assert (round(x, 1), round(y, 1)) == (484.6, 907.7)


def test_edit_face_to_raw_defaults_match_build():
    # the defaults of the base (adlib.FRAME_DEFAULTS): scale 1.2, cropX 0, cropY 220
    x, y = face.edit_face_to_raw([648, 690], {})
    assert (x, y) == pytest.approx((540.0, 758.333), abs=1e-3)


def test_edit_face_to_raw_v2_normalisation():
    frame = {"scale": 1.1, "cropX": 54, "cropY": 120}
    x1, y1 = face.edit_face_to_raw([560, 700], frame)
    x2, y2 = face.edit_face_to_raw([560, 700], frame, norm=2.0)   # 2160-wide raw
    assert (x2, y2) == pytest.approx((2 * x1, 2 * y1))
    x3, y3 = face.edit_face_to_raw([560, 700], frame, norm=(2.0, 3.0))
    assert (x3, y3) == pytest.approx((2 * x1, 3 * y1))


@pytest.mark.parametrize("face_out,frame", [([1], {}), ("640,700", {}), ([1, 2], {"scale": 0})])
def test_edit_face_to_raw_rejects_bad_input(face_out, frame):
    with pytest.raises(ValueError):
        face.edit_face_to_raw(face_out, frame)


def _edit(tmp_path, doc, name="edit.json"):
    """A minimal edit adlib.load_edit accepts (intro, endCard, takes) plus ``doc``."""
    base = {"schema": "clipforge.vertical-ad-edit", "brand": "pixel", "overlay": {"timeline": "t.js"}, "fps": 30, "intro": {"seconds": 1.0}, "endCard": {"seconds": 1.0}}
    p = tmp_path / name
    p.write_text(json.dumps({**base, **doc}), encoding="utf-8")
    return p


def _probe(sizes):
    """probe_frame stub: decoded (w, h) per file name, HDR irrelevant here."""
    return lambda src: (*sizes[Path(src).name], True)


def test_face_from_edit_v1(tmp_path, monkeypatch):
    monkeypatch.setattr(face.raw_face, "probe_frame", _probe({"raw.MOV": (1080, 1920)}))
    v1 = _edit(tmp_path, {"version": 1, "source": "raw.MOV",
                          "frame": {"scale": 1.2, "cropX": 0, "cropY": 360, "face": [650, 700]},
                          "takes": [{"id": "R1", "start": 4.0, "end": 6.85}]})
    assert face.face_from_edit(v1, str(tmp_path / "raw.MOV")) == {"x": 541.7, "y": 883.3, "method": "edit", "take": "R1"}
    # the edit's own source when SOURCE is not given
    assert face.face_from_edit(v1)["x"] == 541.7
    # a v1 edit cut from another file (Pixel's concatenation): same set-up assumed, flagged
    monkeypatch.setattr(face.raw_face, "probe_frame", _probe({"raw.MOV": (1080, 1920), "other.MOV": (1080, 1920)}))
    other = face.face_from_edit(v1, str(tmp_path / "other.MOV"))
    assert other["take"] is None and other["sourceMatches"] is False and other["x"] == 541.7


def _v2(tmp_path):
    return _edit(tmp_path, {
        "version": 2,
        "sources": {"A": {"file": "a.MOV"}, "B": {"file": "b4k.MOV"}},
        "frame": {"scale": 1.0, "cropX": 0, "cropY": 0, "face": [540, 700]},
        "takes": [{"id": "R1", "source": "A", "start": 1.0, "end": 3.0},
                  {"id": "R2", "source": "B", "start": 10.0, "end": 12.0, "frame": {"cropX": 100}},
                  {"id": "R3", "source": "B", "start": 20.0, "end": 22.0, "frame": {"scale": 1.25, "face": [500, 900]}}]})


def test_face_from_edit_v2_per_take_and_normalisation(tmp_path, monkeypatch):
    monkeypatch.setattr(face.raw_face, "probe_frame", _probe({"a.MOV": (1080, 1920), "b4k.MOV": (2160, 3840)}))
    ed = _v2(tmp_path)
    a, b = str(tmp_path / "a.MOV"), str(tmp_path / "b4k.MOV")
    # source A, 1080 wide: the normalisation is the identity
    assert face.face_from_edit(ed, a) == {"x": 540.0, "y": 700.0, "method": "edit", "take": "R1"}
    # source B is 4K: plate (540+100, 700) in the 1080-wide frame -> x2 in the raw frame
    assert face.face_from_edit(ed, b, window=(9.5, 12.5)) == {"x": 1280.0, "y": 1400.0, "method": "edit", "take": "R2"}
    # same source, another take with its own scale and face: the window picks it...
    r3 = face.face_from_edit(ed, b, window=(19.0, 23.0))
    assert r3["take"] == "R3" and (r3["x"], r3["y"]) == (800.0, 1440.0)
    # ...and so does --take
    assert face.face_from_edit(ed, b, take="R3") == r3
    # no window: first take of the source
    assert face.face_from_edit(ed, b)["take"] == "R2"
    with pytest.raises(ValueError, match="not from"):
        face.face_from_edit(ed, a, take="R3")
    with pytest.raises(KeyError):
        face.face_from_edit(ed, a, take="R9")


def test_normalisation_rounds_like_the_scale_filter():
    assert face.normalisation(1080, 1920) == (1.0, 1.0)
    kx, ky = face.normalisation(2160, 3840)
    assert (kx, ky) == (2.0, 2.0)
    kx, ky = face.normalisation(1440, 2561)       # 1080 x 1920.75 -> 1920 (even)
    assert kx == pytest.approx(1440 / 1080) and ky == pytest.approx(2561 / 1920)


def test_face_from_edit_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(face.raw_face, "probe_frame", _probe({"r.MOV": (1080, 1920)}))
    no_face = _edit(tmp_path, {"version": 1, "source": "r.MOV", "frame": {"scale": 1.2},
                               "takes": [{"id": "R1", "start": 0, "end": 1}]})
    with pytest.raises(ValueError, match="frame.face"):     # FRAME_DEFAULTS' face is not a measurement
        face.face_from_edit(no_face, str(tmp_path / "r.MOV"))
    bad_version = _edit(tmp_path, {"version": 9, "frame": {"face": [1, 2]}, "takes": [{"id": "R1", "start": 0, "end": 1}]})
    with pytest.raises(ValueError, match="version"):
        face.face_from_edit(bad_version, str(tmp_path / "r.MOV"))
    outside = _edit(tmp_path, {"version": 1, "source": "r.MOV", "frame": {"scale": 0.5, "cropX": 0, "cropY": 0, "face": [900, 100]},
                               "takes": [{"id": "R1", "start": 0, "end": 1}]})
    with pytest.raises(ValueError, match="outside"):
        face.face_from_edit(outside, str(tmp_path / "r.MOV"))
    v2_bad_frame = _edit(tmp_path, {"version": 2, "sources": {"A": {"file": "r.MOV"}},
                                    "frame": {"scale": 1.0, "cropx": 5, "face": [1, 2]},
                                    "takes": [{"id": "R1", "source": "A", "start": 0, "end": 1}]})
    with pytest.raises(ValueError):                          # adlib.load_edit validation, not repaired
        face.face_from_edit(v2_bad_frame, str(tmp_path / "r.MOV"))


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
def test_the_command_says_the_frame_and_the_face_and_draws_them(tmp_path, monkeypatch, capsys):
    video, picture = tmp_path / "a.mp4", tmp_path / "previa.png"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x5a6e8c:s=360x640:r=30:d=0.3", str(video)], check=True)
    monkeypatch.setattr(sys, "argv", ["face.py", str(video), "--face", "180,200", "--preview", str(picture)])
    face.main()
    said = capsys.readouterr()
    answer = json.loads(next(line for line in (said.out + said.err).splitlines() if line.startswith("{")))
    assert answer["frame"] == [360, 640] and (answer["x"], answer["y"]) == (180, 200)
    assert picture.read_bytes().startswith(b"\x89PNG")


def test_the_commands_of_the_face_and_of_the_cut_out_open_from_any_folder(tmp_path):
    scripts = Path(face.__file__).resolve().parents[1]
    for name in ("comum/face.py", "recorte/matte.py"):
        done = subprocess.run([sys.executable, str(scripts / name), "--help"], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert done.returncode == 0 and "--preview" in done.stdout, done.stderr
