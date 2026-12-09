"""Caption over the face: a human confirmation that silences the warning of one take
(takes[].caption.faceChecked) and no face found in the hands below frame.face.

Shiva Switch parte 2 (09/12/2026): capface.py warned «sobre o rosto (207 px)» on the whole R1 while
the caption sat on the presenter's chest. The presenter had walked off frame.face [540, 450] and
the hands holding the console (y 1245-1749) were the most face-like blob. There was no way to mark
the warning as checked, so it came back on every review."""
import json
from pathlib import Path

import numpy as np
import pytest

import adlib
import capface
import capstyle
import qc
from test_caption_style import DESTS, caption_boxes, fake_edit, load, skin_frame

FIXTURES = Path(__file__).resolve().parents[3] / "backend" / "tests" / "ClipForge.Core.Tests" / "Fixtures" / "vertical-ad"
CHECK = {"by": "Leon", "at": "2026-12-09", "note": "mãos no peito"}


# ---------------------------------------------------------------- contract (same fixtures as the C# tests)

def test_face_check_is_read_per_take_and_is_not_a_style():
    ed = adlib.load_edit(FIXTURES / "edit-v2-caption-face-checked.json")
    r1, r2 = ed.takes
    assert r1.face_checked == {"by": "Leon", "at": "2026-12-09", "note": "mãos no peito, legenda no peito"}
    assert r2.face_checked == {"by": "Leon", "at": "2026-12-09"}
    # the style is the one of the fixture without the check: the overlay renders as before
    plain = adlib.load_edit(FIXTURES / "edit-v2-caption-style.json")
    assert r1.caption == plain.takes[0].caption and "faceChecked" not in r1.caption
    assert capstyle.take_styles(ed) == capstyle.take_styles(plain)
    assert plain.takes[0].face_checked is None and plain.takes[1].face_checked is None


@pytest.mark.parametrize("fixture, match", [
    ("edit-v2-invalid-face-checked-date.json", r"faceChecked\.at must be the date"),
    ("edit-v2-invalid-face-checked-true.json", r"faceChecked must be"),
    ("edit-v2-invalid-face-checked-global.json", r"captions\.style: unknown field\(s\) faceChecked.*only exists in takes"),
    ("edit-v2-invalid-face-checked-missing-by.json", r"faceChecked\.by must be"),
])
def test_invalid_face_checks_are_rejected_like_the_app_does(fixture, match):
    with pytest.raises(ValueError, match=match):
        adlib.load_edit(FIXTURES / fixture)


@pytest.mark.parametrize("fc", [
    {"by": "Leon"},                                         # no date
    {"by": " ", "at": "2026-12-09"},                        # blank name
    {"by": "Leon", "at": "09/12/2026"},
    {"by": "Leon", "at": "2026-02-30"},                     # not a calendar date
    {"by": "Leon", "at": "２０２６-12-09"},                  # non-ASCII digits (the C# regex is [0-9])
    {"by": "Leon", "at": "2026-12-09", "note": ""},
    {"by": "Leon", "at": "2026-12-09", "who": "x"},
])
def test_face_check_fields(tmp_path, fc):
    doc = json.loads((FIXTURES / "edit-v2-caption-style.json").read_text(encoding="utf-8"))
    doc["takes"][0]["caption"]["faceChecked"] = fc
    with pytest.raises(ValueError, match="faceChecked"):
        load(tmp_path, doc)


def test_a_take_with_only_the_check_has_no_style(tmp_path):
    ed = fake_edit(tmp_path)
    doc = json.loads(ed.path.read_text(encoding="utf-8"))
    doc["takes"][0]["caption"] = {"faceChecked": CHECK}
    ed = load(tmp_path, doc)
    assert ed.takes[0].face_checked == CHECK and not capstyle.has_styles(ed)


# ---------------------------------------------------------------- capface: checked takes do not warn

def _check(tmp_path, monkeypatch, caption: dict, measured_y: int = 1110):
    ed = fake_edit(tmp_path)
    doc = json.loads(ed.path.read_text(encoding="utf-8"))
    doc["takes"][0]["caption"] = caption
    ed = load(tmp_path, doc)
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    (work / "base.mp4").write_bytes(b"")            # only its presence is checked; frames are faked
    img = skin_frame()
    monkeypatch.setattr(capface, "decode_frames", lambda video, groups, fps, step=capface.STEP:
                        {f: img for g in groups for f in g})
    rects = {"rects": {str(f): [["cap", "caption", *b, "texto", "h"]] for f, b in caption_boxes(measured_y).items()}}
    return capface.check(ed, work, rects, DESTS)


def test_checked_take_is_reported_as_confirmed_not_warned(tmp_path, monkeypatch):
    warned = _check(tmp_path, monkeypatch, {"y": 1110})
    assert warned["lines"] and "sobre o pescoço" in warned["lines"][0] and warned["confirmed"] == []

    r = _check(tmp_path, monkeypatch, {"y": 1110, "faceChecked": CHECK})
    assert r["lines"] == []
    e = r["takes"][0]
    # the estimate is kept, with who checked and when
    assert [c["part"] for c in e["collisions"]] == ["pescoço"] and e["faceChecked"] == CHECK
    (line,) = r["confirmed"]
    assert line.startswith("legenda × rosto: caveira conferido por Leon em 2026-12-09 (mãos no peito)")
    assert "aviso calado" in line and "pescoço" in line and "y 1110" in line
    # the summary of review.py lists it apart from the warnings
    summary = qc.format_summary({"video": "002.mp4", "warnings": r["lines"], "captionFace": r})
    assert "conferido: legenda × rosto: caveira conferido por Leon" in summary and "aviso:" not in summary


def test_checked_take_without_a_collision_says_so(tmp_path, monkeypatch):
    r = _check(tmp_path, monkeypatch, {"y": 1200, "faceChecked": {"by": "Leon", "at": "2026-12-09"}}, measured_y=1200)
    assert r["lines"] == [] and r["confirmed"] == ["legenda × rosto: caveira conferido por Leon em 2026-12-09; "
                                                   "a estimativa não acusa nada"]


# ---------------------------------------------------------------- capface: hands below frame.face

def hands_frame(hands_c=(700, 1450)):
    """The Shiva R1 case: the face left frame.face [540, 450] (no skin near it) and a face-sized
    skin blob (two hands holding a console) sits low in the frame."""
    s = capface.STEP
    img = np.zeros((capface.H // s, capface.W // s, 3), np.uint8)
    img[:] = (40, 50, 70)
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    cx, cy, rx, ry = hands_c[0] / s, hands_c[1] / s, 270 / 2 / s, 340 / 2 / s
    img[((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1] = (220, 170, 140)
    return img


def test_skin_clearly_below_frame_face_is_not_a_face():
    img = hands_frame()
    assert capface.person_boxes(img)["method"] == "auto"           # without frame.face: still found
    assert capface.person_boxes(img, seed=(540, 450)) is None       # hands 1280 px below the face point
    # a person who only sits lower than the point is still found (face top within a quarter frame)
    lower = capface.person_boxes(hands_frame((540, 800)), seed=(540, 450))
    assert lower is not None and abs((lower["face"][1] + lower["face"][3]) / 2 - 800) < 60
    # the seeded path is untouched: a face at the point is found by its own skin
    assert capface.person_boxes(skin_frame(), seed=(540, 800))["method"] == "edit"
