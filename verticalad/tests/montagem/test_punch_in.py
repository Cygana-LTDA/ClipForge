"""Punch-in that respects the head: the preview warns when takes[].zoom pushes the estimated head
out of the frame and gives the largest zoom that keeps it.

IRISAC «O desconto das duas» (09/12/2026): the 1.12x punch-in on R7 cut the top of the head,
because the face sits high in the frame (y ~340), and it was only seen in the render. The check
only warns; the render is never changed. Synthetic frames only."""
import json

import pytest

import capface
from test_caption_style import load, skin_frame
from media import face


@pytest.fixture(autouse=True)
def _skin_only(monkeypatch):
    monkeypatch.setenv(face.DETECTOR_ENV, "skin")
    face.reset_detector()
    yield
    face.reset_detector()


def zoom_edit(tmp_path, zooms=(1.2,), face_xy=(540, 800)):
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "cygana",
           "sources": {"A": {"file": "raw.mp4"}}, "fps": 30, "intro": {"seconds": 0.0},
           "variant": "organic", "endCard": "none",
           "frame": {"scale": 1.0, "cropX": 0, "cropY": 0, "face": list(face_xy)},
           "takes": [{"id": f"R{i + 1}", "source": "A", "start": 2.0 * i, "end": 2.0 * i + 2.0, "zoom": z, "text": "x"}
                     for i, z in enumerate(zooms)],
           "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4"}
    return load(tmp_path, doc)


def fake_base(tmp_path, monkeypatch, img):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    (work / "base.mp4").write_bytes(b"")
    decoded = []
    monkeypatch.setattr(capface, "decode_frames", lambda video, groups, fps, step=capface.STEP:
                        decoded.extend(groups) or {f: img for g in groups for f in g})
    return work, decoded


def test_zoom_math():
    # head top at y -56 after a 1.2x zoom centred on y 800 was at y 86.7 before it
    pre = capface.unzoom([400, -56, 680, 900], 1.2, (540, 800))
    assert pre[1] == pytest.approx(800 - 856 / 1.2)
    z = capface.max_zoom(pre, (540, 800))
    assert z == pytest.approx(800 / (800 - pre[1]))
    assert capface.max_zoom([400, -10, 680, 900], (540, 800)) < 1.0             # already out without zoom
    assert capface.max_zoom([400, 100, 680, 900], (540, 800)) == pytest.approx(min(800 / 700, 540 / 140, 1120 / 100))
    # a face cut by the top edge gets its height from its width
    e = capface.head_extent({"face": [400, 0, 680, 200]})
    fh = capface.FACE_H_PER_W * 280
    assert e[1] == pytest.approx(200 - fh - capface.PUNCH_HAIR_UP * fh) and e[3] == 200


def test_zoom_that_cuts_the_head_is_reported_with_the_largest_safe_zoom(tmp_path, monkeypatch):
    ed = zoom_edit(tmp_path, zooms=(1.2, 1.0), face_xy=(540, 400))
    work, decoded = fake_base(tmp_path, monkeypatch, skin_frame(face_c=(540, 240)))   # face high: skin from y ~70
    r = capface.punch_in(ed, work)
    assert r["checked"] and [e["take"] for e in r["takes"]] == ["R1"]                # zoom 1.0 is not checked
    assert len(decoded) == 1 and all(0 <= f < 60 for f in decoded[0])
    e = r["takes"][0]
    assert e["cuts"] and e["head"][1] < 0 and 1.0 <= e["maxZoom"] < 1.2
    # the suggested zoom keeps the head: its top lands at y >= 0 once zoomed
    pre = capface.unzoom(e["head"], 1.2, (540, 400))
    assert 400 + (pre[1] - 400) * e["maxZoom"] >= -1
    (line,) = r["lines"]
    assert line.startswith("punch-in × cabeça: R1 (zoom 1.2) corta o topo da cabeça")
    assert f'"zoom": {e["maxZoom"]:.2f} no trecho R1' in line


def test_head_inside_the_frame_says_nothing(tmp_path, monkeypatch):
    ed = zoom_edit(tmp_path, zooms=(1.06,))
    work, _ = fake_base(tmp_path, monkeypatch, skin_frame())                          # face at y 800
    r = capface.punch_in(ed, work)
    e = r["takes"][0]
    assert not e["cuts"] and e["maxZoom"] > 1.06 and r["lines"] == []


def test_head_already_cut_without_zoom(tmp_path, monkeypatch):
    ed = zoom_edit(tmp_path, zooms=(1.12,), face_xy=(540, 200))
    work, _ = fake_base(tmp_path, monkeypatch, skin_frame(face_c=(540, 120)))        # the raw cuts the head
    (line,) = capface.punch_in(ed, work)["lines"]
    assert "nem sem zoom" in line and "takes[].frame" in line


def test_punch_in_without_inputs(tmp_path, monkeypatch):
    ed = zoom_edit(tmp_path, zooms=(1.0,))
    assert capface.punch_in(ed, tmp_path) == {"checked": True, "takes": [], "lines": []}
    ed = zoom_edit(tmp_path, zooms=(1.2,))
    r = capface.punch_in(ed, tmp_path)
    assert r["checked"] is False and "base.mp4" in r["reason"]
    # no person found: the take is listed without a verdict
    import numpy as np
    work, _ = fake_base(tmp_path, monkeypatch, np.zeros((640, 360, 3), np.uint8))
    e = capface.punch_in(ed, work)["takes"][0]
    assert e["head"] is None and not e["cuts"]


def test_preview_reports_the_punch_in(monkeypatch):
    """preview.py logs the lines and writes them to preview.json (`punchIn`)."""
    import inspect
    import preview
    src = inspect.getsource(preview.main)
    assert "capface.punch_in(ed, work)" in src and '"punchIn": punch' in src
