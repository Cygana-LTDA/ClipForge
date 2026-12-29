"""layout_test.py: 3 frames of a take with layers and a test caption, before cutting the whole video out.

Cygana react «site feito por IA» (07/12): the layout test ran on a calm stretch, and only the previews
showed the hand cut in a straight line and the half-transparent chair; each fix cost a full RVM pass
(tools/layout_test*.ps1 of the lot, by hand). Frames must equal the plate's, so what is approved here
is what the build makes."""
import json
import shutil
import subprocess

import numpy as np
import pytest

import adlib
import layout_test
import take_plates
from media import media_tools
from test_layers import _doc, _frames, _matte_folder, _solid

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")


def _edit(tmp_path, takes, captions=None):
    d = _doc(takes)
    if captions:
        d["captions"] = captions
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return p


def _png(path, fmt="rgb24", ch=3):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", fmt, "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1920, 1080, ch).astype(float)


def _two_colours(path, first="red", second="0x00C000", seconds=1.0):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={first}:s=1080x1920:r=30:d={seconds}",
                    "-f", "lavfi", "-i", f"color=c={second}:s=1080x1920:r=30:d={seconds}",
                    "-filter_complex", "[0:v][1:v]concat=n=2:v=1,format=yuv420p[v]", "-map", "[v]",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "4", str(path)], check=True)
    return path


def test_default_times_and_the_shifted_take():
    k = adlib.Take(id="R1", start=2.0, end=4.0, zoom=1.0, text="a", frames=60,
                   picture={"source": "site", "start": 10.0}, layers=[{"source": "cam", "start": 2.0}])
    assert layout_test.default_times(k, 30) == [0.4, 1.0, 1.567]
    s = layout_test.shifted(k, 1.0, 30)
    assert (s.frames, s.start, s.picture["start"], s.layers[0]["start"]) == (1, 2.0, 11.0, 3.0)
    frozen = layout_test.shifted(adlib.Take(**{**k.__dict__, "picture": {"source": "site", "start": 10.0, "freeze": True}}), 1.0, 30)
    assert frozen.picture["start"] == 10.0 and frozen.layers[0]["start"] == 3.0     # the layer keeps moving


@needs_ffmpeg
def test_frames_equal_the_plate_and_follow_the_layer_in_time(tmp_path):
    _solid(tmp_path / "site.mp4", "0x3060C0")
    _two_colours(tmp_path / "cam.mp4")
    take = {"id": "R1", "source": "cam", "start": 0.5, "end": 1.5, "text": "olha isso aqui",
            "picture": {"source": "site", "start": 0.0},
            "layers": [{"source": "cam", "scale": 0.25, "x": 100, "y": 200, "feather": 40}]}
    edit = _edit(tmp_path, [take])
    doc = layout_test.layout_test(edit, "R1", [0.2, 0.8], out=tmp_path / "lt")
    assert [f["file"] for f in doc["frames"]] == ["R1-0.20s.png", "R1-0.80s.png"]
    early, late = _png(tmp_path / "lt" / "R1-0.20s.png"), _png(tmp_path / "lt" / "R1-0.80s.png")
    cam_early, cam_late = early[300:400, 150:300].reshape(-1, 3).mean(0), late[300:400, 150:300].reshape(-1, 3).mean(0)
    assert cam_early[0] > 120 and cam_early[1] < 60            # cam at 0.7 s: red
    assert cam_late[1] > 100 and cam_late[0] < 60              # cam at 1.3 s: green
    # the same frames as the plate of the build (grade and vignette included)
    ed = adlib.load_edit(edit)
    work = tmp_path / "work"
    work.mkdir()
    take_plates.build_plates(ed, work, None, {0: work / "v_R1.mp4"})
    plate = _frames(work / "v_R1.mp4")
    lead = int(round(ed.lead * ed.fps))
    for t, img in ((0.2, early), (0.8, late)):
        assert np.abs(plate[lead + int(round(t * 30))] - img).mean() < 2.5
    sheet = media_tools.probe_source(str(tmp_path / "lt" / "layout-R1.png"))
    assert (sheet["width"], sheet["height"]) == (1080, 960)    # 2 frames of 540x960
    assert doc["warnings"] == [] and doc["caption"]["text"] == "olha isso aqui"


@needs_ffmpeg
def test_caption_over_the_cut_out_person_is_reported(tmp_path):
    _solid(tmp_path / "site.mp4", "0x3060C0")
    cam = _solid(tmp_path / "cam.mp4", "0xF0F0F0")
    _matte_folder(tmp_path / "m", cam, left=0, right=255)      # opaque on the right half of the source only
    take = {"id": "R1", "source": "cam", "start": 0.3, "end": 1.2, "text": "olha isso",
            "picture": {"source": "site", "start": 0.0},
            "layers": [{"source": "cam", "matte": "m", "scale": 0.5, "x": 0, "y": 960}]}
    # default caption y 1180: the band 1135-1225 crosses the person (output x 270-540) for 30% of its width
    doc = layout_test.layout_test(_edit(tmp_path, [take]), "R1", out=tmp_path / "low")
    assert len(doc["frames"]) == 3 and len(doc["warnings"]) == 3
    assert all(abs(f["captionOverLayers"] - 270 / 900) < 0.02 for f in doc["frames"])
    # captions.style y 700 is over the site only
    doc = layout_test.layout_test(_edit(tmp_path, [take], {"style": {"y": 700, "size": 50}}), "R1", out=tmp_path / "high")
    assert doc["warnings"] == [] and all(f["captionOverLayers"] == 0 for f in doc["frames"])
    assert (doc["caption"]["top"], doc["caption"]["bottom"]) == (665, 735)
    # never overwrites, and a time outside the take is an error
    assert layout_test.main([str(tmp_path / "edit.json"), "--take", "R1", "--out", str(tmp_path / "high")]) == 2
    assert layout_test.main([str(tmp_path / "edit.json"), "--take", "R1", "--at", "5", "--out", str(tmp_path / "x")]) == 1


@needs_ffmpeg
def test_a_take_without_layers_still_gets_its_frames(tmp_path):
    _solid(tmp_path / "site.mp4", "0x3060C0")
    _solid(tmp_path / "cam.mp4", "0xF0F0F0")
    take = {"id": "R1", "source": "cam", "start": 0.3, "end": 1.2, "text": "só o site",
            "picture": {"source": "site", "start": 0.0}}
    doc = layout_test.layout_test(_edit(tmp_path, [take]), "R1", [0.5], out=tmp_path / "lt")
    assert doc["layers"] == 0 and doc["frames"][0]["captionOverLayers"] == 0
    img = _png(tmp_path / "lt" / "R1-0.50s.png")
    assert img[200:300, 200:300, 2].mean() > 150
