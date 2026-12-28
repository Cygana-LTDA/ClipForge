"""sources.<id>.kind (2026-12-10): screen takes (a site, a panel, a screen capture) stay out of the
colour median and of the clipping/saturation/white warnings of review.py; a dark site made ~9 false
warnings per video in the Cygana react (07/12). The ClipForge.Core mirror is
VerticalAdEditSourceKindTests."""
import json
import shutil
import subprocess

import pytest

import adlib
import qc
import review

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")


def _v2(sources=None, takes=None):
    return {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "pixel", "overlay": {"timeline": "t.js"},
            "sources": sources or {"CAM": {"file": "raw/cam.mov"}, "SITE": {"file": "raw/site.mov", "tonemap": "off"}},
            "fps": 30, "intro": {"seconds": 1.0}, "endCard": {"seconds": 1.0},
            "takes": takes or [{"id": "R1", "source": "CAM", "start": 0, "end": 2, "text": "a"},
                               {"id": "R2", "source": "SITE", "start": 0, "end": 2, "text": "b"},
                               {"id": "R3", "source": "CAM", "start": 3, "end": 5, "text": "c"}],
            "output": "x.mp4"}


def _load(tmp_path, doc):
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return adlib.load_edit(p)


# ------------------------------------------------------------------ contract

def test_kind_defaults_to_camera_and_tonemap_off_is_not_a_screen(tmp_path):
    ed = _load(tmp_path, _v2())
    assert {s.id: (s.kind, s.kind_declared) for s in ed.sources.values()} == {"CAM": ("camera", False), "SITE": ("camera", False)}
    assert review.take_kinds(ed) == {}


def test_declared_screen_source_and_cutaway_picture(tmp_path):
    doc = _v2(sources={"CAM": {"file": "raw/cam.mov"}, "SITE": {"file": "raw/site.mov", "kind": "screen"}})
    # R3 keeps its camera audio but SHOWS the site (takes[].picture): its colour is the site's
    doc["takes"][2]["picture"] = {"source": "SITE", "start": 4.0}
    ed = _load(tmp_path, doc)
    assert ed.sources["SITE"].kind == "screen" and ed.sources["SITE"].kind_declared
    assert review.take_kinds(ed) == {"R2": "screen", "R3": "screen"}


@pytest.mark.parametrize("value", ["panel", "Screen", None, 1, ""])
def test_unknown_or_null_kind_is_rejected(tmp_path, value):
    doc = _v2(sources={"CAM": {"file": "raw/cam.mov", "kind": value}})
    doc["takes"] = [{"id": "R1", "source": "CAM", "start": 0, "end": 2, "text": "a"}]
    with pytest.raises(ValueError, match="sources.CAM.kind"):
        _load(tmp_path, doc)


def test_screen_kinds_is_the_single_place_to_extend():
    assert set(adlib.SCREEN_KINDS) <= set(adlib.SOURCE_KINDS) and adlib.DEFAULT_SOURCE_KIND not in adlib.SCREEN_KINDS


# ------------------------------------------------------------------ flags

def _stats():
    # two camera takes and two dark site takes (Cygana frente A: blacks 15-63%)
    return [{"id": "R1", "luma": 110.0, "blacks": 0.5, "whites": 0.1, "saturation": 0.30, "whiteRG": 1.0, "whiteBG": -1.0},
            {"id": "S1", "luma": 30.0, "blacks": 63.0, "whites": 4.0, "saturation": 0.05, "whiteRG": 20.0, "whiteBG": -30.0, "kind": "screen"},
            {"id": "S2", "luma": 35.0, "blacks": 15.0, "whites": 0.0, "saturation": 0.10, "whiteRG": 18.0, "whiteBG": -25.0, "kind": "screen"},
            {"id": "R2", "luma": 114.0, "blacks": 0.4, "whites": 0.1, "saturation": 0.31, "whiteRG": 2.0, "whiteBG": -2.0}]


def test_screen_takes_are_not_flagged_and_stay_out_of_the_median():
    out = {s["id"]: s["flags"] for s in qc.flag_takes(_stats())}
    assert out == {"R1": [], "S1": [], "S2": [], "R2": []}
    # without the kind the same numbers raise the false warnings of the Cygana react
    plain = [{k: v for k, v in s.items() if k != "kind"} for s in _stats()]
    noisy = {s["id"]: s["flags"] for s in qc.flag_takes(plain)}
    assert noisy["S1"] and noisy["S2"] and noisy["R1"] and noisy["R2"]


def test_a_camera_take_is_still_matched_against_the_other_camera_takes():
    st = _stats() + [{"id": "R3", "luma": 160.0, "blacks": 0.0, "whites": 3.0, "saturation": 0.30}]
    out = {s["id"]: s["flags"] for s in qc.flag_takes(st)}
    assert out["R3"][0].startswith("luma +46") and any("brancos" in f for f in out["R3"])
    assert out["S1"] == []


def test_only_screen_takes_have_no_median():
    st = [s for s in _stats() if s.get("kind") == "screen"]
    assert all(s["flags"] == [] for s in qc.flag_takes(st))


@needs_ffmpeg
def test_color_report_marks_screen_takes_and_keeps_the_median_on_camera(tmp_path):
    v = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x707070:s=180x320:r=30:d=1",
                    "-f", "lavfi", "-i", "color=c=0x000000:s=180x320:r=30:d=1",
                    "-f", "lavfi", "-i", "color=c=0x747474:s=180x320:r=30:d=1",
                    "-filter_complex", "[0][1][2]concat=n=3:v=1", "-pix_fmt", "yuv420p", str(v)], check=True)
    takes = [{"id": "A", "out": 0.0, "end": 1.0}, {"id": "S", "out": 1.0, "end": 2.0}, {"id": "B", "out": 2.0, "end": 3.0}]
    rep = qc.color_report(v, takes, 30, "base.mp4", {"S": "screen"})
    a, s, b = rep["takes"]
    assert s["kind"] == "screen" and s["flags"] == [] and s["blacks"] > 90     # measured, never flagged
    assert "kind" not in a and a["flags"] == [] and b["flags"] == []
    assert rep["screenTakes"] == ["S"] and abs(rep["median"]["luma"] - (a["luma"] + b["luma"]) / 2) < 0.6
    # without kinds the report keeps its old shape (no screenTakes key) and the black take is flagged
    old = qc.color_report(v, takes, 30, "base.mp4")
    assert "screenTakes" not in old and any("pretos" in f for f in old["takes"][1]["flags"])
    line = next(l for l in qc.format_summary({"video": "x.mp4", "color": rep}).splitlines() if l.strip().startswith("S "))
    assert line.endswith("tela (fora da mediana)")


# ------------------------------------------------------------------ heuristic hint

def test_hint_only_for_undeclared_tonemap_off_sources_that_clip(tmp_path):
    ed = _load(tmp_path, _v2())
    r1, r2, _ = ed.takes
    clip = ["pretos estourados 40.0%"]
    assert "sources.SITE" in review.screen_hint(ed, r2, clip)
    assert review.screen_hint(ed, r2, ["luma -40 vs mediana"]) is None      # no clipping: no hint
    assert review.screen_hint(ed, r1, clip) is None                         # tonemap auto: a camera
    declared = _v2(sources={"CAM": {"file": "raw/cam.mov"}, "SITE": {"file": "raw/site.mov", "tonemap": "off", "kind": "camera"}})
    ed2 = _load(tmp_path, declared)
    assert review.screen_hint(ed2, ed2.takes[1], clip) is None              # declared camera: no hint
