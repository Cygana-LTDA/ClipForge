"""Caption over the head or the neck: strict mode of review.py, the sheet with the boxes and the
hook for a person matte.

Cygana parte1-v2 (08/12/2026): the caption sat on the presenter's forehead in the 001 and the
check was done by hand with a sheet of face, head, neck and caption boxes (~30 min). The review
only warned; --strict-caption-face makes it fail unless a person confirmed the take
(takes[].caption.faceChecked). Synthetic frames only."""
import json
import shutil
import subprocess
import sys

import numpy as np
import pytest

import capface
import review
from test_caption_style import DESTS, caption_boxes, fake_edit, load, skin_frame
from media import face

FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
CHECK = {"by": "Leon", "at": "2026-12-10"}


@pytest.fixture(autouse=True)
def _skin_only(monkeypatch):
    """The cascade (if OpenCV is installed) finds no face in a synthetic frame anyway; forcing the
    heuristic keeps these tests about the strict mode and the sheet."""
    monkeypatch.setenv(face.DETECTOR_ENV, "skin")
    face.reset_detector()
    yield
    face.reset_detector()


def _workspace(tmp_path, monkeypatch, caption: dict, measured_y: int = 1110):
    ed = fake_edit(tmp_path)
    doc = json.loads(ed.path.read_text(encoding="utf-8"))
    doc["takes"][0]["caption"] = caption
    ed = load(tmp_path, doc)
    work = tmp_path / "work"
    (work / "review").mkdir(parents=True, exist_ok=True)
    (work / "base.mp4").write_bytes(b"")
    img = skin_frame()
    monkeypatch.setattr(capface, "decode_frames", lambda video, groups, fps, step=capface.STEP:
                        {f: img for g in groups for f in g})
    rects = {"rects": {str(f): [["cap", "caption", *b, "texto", "h"]] for f, b in caption_boxes(measured_y).items()}}
    return ed, work, rects


# ---------------------------------------------------------------- strict failures

def test_strict_fails_on_the_neck_unless_the_take_was_checked(tmp_path, monkeypatch):
    ed, work, rects = _workspace(tmp_path, monkeypatch, {"y": 1110})
    r = capface.check(ed, work, rects, DESTS)
    (fail,) = capface.strict_failures(r)
    assert fail.startswith("caveira: legenda sobre pescoço") and "faceChecked" in fail
    ed, work, rects = _workspace(tmp_path, monkeypatch, {"y": 1110, "faceChecked": CHECK})
    assert capface.strict_failures(capface.check(ed, work, rects, DESTS)) == []
    # a caption clear of the person passes
    ed, work, rects = _workspace(tmp_path, monkeypatch, {"y": 1200}, measured_y=1200)
    assert capface.strict_failures(capface.check(ed, work, rects, DESTS)) == []


def test_strict_fails_when_the_check_could_not_run(tmp_path):
    ed = fake_edit(tmp_path)
    (fail,) = capface.strict_failures(capface.check(ed, tmp_path, {"rects": {}}, DESTS))
    assert "não conferida" in fail and "base.mp4" in fail


def test_review_adds_the_strict_problem_and_keeps_the_default_a_warning(tmp_path, monkeypatch):
    ed, work, rects = _workspace(tmp_path, monkeypatch, {"y": 1110})
    monkeypatch.setattr(capface, "write_sheet", lambda tiles, out, **kw: out)
    report, problems = {"warnings": []}, []
    review.check_caption_face(ed, work, rects, DESTS, report, problems)
    assert problems == [] and report["warnings"] and "strict" not in report["captionFace"]
    report, problems = {"warnings": []}, []
    review.check_caption_face(ed, work, rects, DESTS, report, problems, strict=True)
    assert len(problems) == 1 and problems[0].startswith("legenda × rosto (--strict-caption-face): caveira")
    assert report["captionFace"]["strict"]["failures"]
    with pytest.raises(SystemExit, match="reprovada"):
        review.strict_exit(report)
    review.strict_exit({"captionFace": {"lines": ["x"]}})              # default: warnings never exit


def test_review_main_exits_with_an_error_in_strict_mode(tmp_path, monkeypatch):
    ed = fake_edit(tmp_path)
    seen = {}

    def fake_run(ed_, work, rv, args):
        seen["strict"] = args.strict_caption_face
        return {"captionFace": {"strict": {"failures": ["caveira: legenda sobre pescoço"]}}} if args.strict_caption_face else {}

    monkeypatch.setattr(review, "run_review", fake_run)
    monkeypatch.setattr(sys, "argv", ["review.py", str(ed.path), "--work", str(tmp_path / "w")])
    review.main()
    assert seen["strict"] is False
    monkeypatch.setattr(sys, "argv", ["review.py", str(ed.path), "--work", str(tmp_path / "w"), "--strict-caption-face"])
    with pytest.raises(SystemExit) as e:
        review.main()
    assert e.value.code != 0 and "pescoço" in str(e.value.code)


# ---------------------------------------------------------------- the sheet

def test_sheet_tiles_carry_the_caption_and_the_person(tmp_path, monkeypatch):
    ed, work, rects = _workspace(tmp_path, monkeypatch, {"y": 1110})
    tiles = []
    monkeypatch.setattr(capface, "write_sheet", lambda t, out, **kw: tiles.extend(t) or out)
    r = capface.check(ed, work, rects, DESTS, sheet=work / "review" / "caption-face.png")
    assert r["sheet"].endswith("caption-face.png") and len(tiles) == capface.SAMPLES
    label, img, marks = tiles[0]
    assert label.startswith("caveira #") and "AVISO pescoço" in label
    assert [k for k, _ in marks] == ["caption", "face", "head", "neck"] and img.shape == (640, 360, 3)
    drawn = capface.draw_tile(img, marks)
    x0, y0 = (v // capface.STEP for v in marks[0][1][:2])
    assert tuple(drawn[y0, x0 + 5]) == capface.SHEET_COLORS["caption"] and not np.shares_memory(drawn, img)
    # without `sheet` nothing is written
    tiles.clear()
    assert "sheet" not in capface.check(ed, work, rects, DESTS) and tiles == []


@pytest.mark.skipif(not FFMPEG, reason="needs FFmpeg")
def test_review_writes_the_sheet_png(tmp_path, monkeypatch):
    ed, work, rects = _workspace(tmp_path, monkeypatch, {"y": 1110})
    report = {"warnings": []}
    stale = work / "review" / "caption-face.png"
    stale.write_bytes(b"old")
    review.check_caption_face(ed, work, rects, DESTS, report)
    out = report["captionFace"]["sheet"]
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", out],
                           capture_output=True, text=True, check=True).stdout.strip()
    w, h = (int(v) for v in probe.split(","))
    assert w == 3 * (360 + 6) + 6 and h > 640


# ---------------------------------------------------------------- matte hook

def test_matte_provider_limits_the_skin_and_gives_the_head_top(tmp_path, monkeypatch):
    """A skin-coloured wall touching the face merges with it; the person's matte (theme
    «composição») keeps it out and its top is the real top of the head."""
    s = capface.STEP
    img = skin_frame()
    img[:, :405 // s] = (220, 170, 140)                    # skin-coloured wall up to the face's left edge
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    matte = ((xx - 540 / s) / (140 / s)) ** 2 + ((yy - 800 / s) / (260 / s)) ** 2 <= 1
    matte |= (np.abs(xx - 540 / s) <= 200 / s) & (yy >= 1000 / s)
    calls = []

    def provider(ed, k, work, frames, size):
        calls.append((k.id, frames, size))
        return {f: matte.astype(np.float32) for f in frames}

    ed, work, rects = _workspace(tmp_path, monkeypatch, {"y": 1110})
    monkeypatch.setattr(capface, "decode_frames", lambda video, groups, fps, step=capface.STEP:
                        {f: img for g in groups for f in g})
    plain = capface.take_people(ed, ed.takes[0], work, {5: img}, [5])[5]
    monkeypatch.setattr(capface, "MATTE_PROVIDER", provider)
    with_matte = capface.take_people(ed, ed.takes[0], work, {5: img}, [5])[5]
    assert calls == [("caveira", [5], (360, 640))]
    assert with_matte["face"][0] >= 395 and (plain is None or plain["face"][0] < 380)
    assert abs(with_matte["head"][1] - (800 - 260)) <= 2 * s           # the matte's top, not HAIR_UP


def test_a_broken_matte_is_ignored(tmp_path, monkeypatch, capsys):
    ed, work, rects = _workspace(tmp_path, monkeypatch, {"y": 1110})

    def provider(*a):
        raise OSError("matte.png ausente")

    monkeypatch.setattr(capface, "MATTE_PROVIDER", provider)
    assert capface.take_matte(ed, ed.takes[0], work, [5], (360, 640)) == {}
    assert "matte de caveira não lido" in capsys.readouterr().out
    # and a matte of the wrong size is not used
    p = capface.person_boxes(skin_frame(), seed=(540, 800), matte=np.ones((10, 10), bool))
    assert p == capface.person_boxes(skin_frame(), seed=(540, 800))
