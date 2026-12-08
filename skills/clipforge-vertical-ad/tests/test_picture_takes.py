"""takes[].picture (2026-12-07, Pixel «O chamado que todo T.I. recebe»): cutaways in a dialogue skit.

The client is only a voice (Elen) and the T.I. is Leon on the phone. Leon asked that, every time the
client speaks, the screen shows the T.I. reacting: the client's line (audio, words, captions of its
own take) over the picture of the T.I. take that follows. Before, a take's image and sound always
came from the same file and time."""
import json
import shutil
import subprocess
from types import SimpleNamespace

import pytest

import adlib
import build


def _doc(takes, version=2):
    d = {"schema": "clipforge.vertical-ad-edit", "version": version, "title": "t", "brand": "pixel", "fps": 30,
         "intro": {"seconds": 0.1}, "variant": "organic", "endCard": "none", "takes": takes,
         "overlay": {"timeline": "timeline.js"}, "cover": {"at": 0.0, "output": "out/capa.png"}, "output": "out/001 - T.mp4"}
    if version == 2:
        d["sources"] = {"CLI": {"file": "cliente.mov"}, "TI": {"file": "ti.mov"}}
    else:
        d["source"] = "raw.mp4"
    return d


def _load(tmp_path, takes, version=2):
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(_doc(takes, version), ensure_ascii=False), encoding="utf-8")
    return adlib.load_edit(p)


LINE = {"id": "R3", "source": "CLI", "start": 0.40, "end": 1.32, "text": "O *meu, né?",
        "picture": {"source": "TI", "start": 0.6167}}
ANSWER = {"id": "R4", "source": "TI", "start": 1.55, "end": 3.78, "text": "Tá, mas o que aparece?"}


def test_picture_moves_only_the_image(tmp_path):
    ed = _load(tmp_path, [LINE, ANSWER])
    k, nxt = ed.takes
    assert k.picture == {"source": "TI", "start": 0.6167}
    assert (k.source, k.video_source) == ("CLI", "TI")
    assert build.take_source(k).endswith("cliente.mov")          # audio, words and captions
    assert build.take_picture(k).endswith("ti.mov")              # plate
    assert k.video_start == pytest.approx(0.6167) and k.start == pytest.approx(0.40)
    # without picture nothing changes
    assert nxt.picture is None and build.take_picture(nxt) == build.take_source(nxt) and nxt.video_start == nxt.start


@pytest.mark.parametrize("picture,msg", [
    ({"source": "XX", "start": 0}, "not declared"),
    ({"source": "TI", "start": -0.1}, ">= 0"),
    ({"source": "TI", "start": True}, ">= 0"),
    ({"source": "TI", "start": 0, "frame": {}}, "unknown field"),
    ("TI", "must be an object"),
    ({"source": "TI", "start": 0, "freeze": "yes"}, "true or false"),
])
def test_invalid_pictures_are_errors(tmp_path, picture, msg):
    with pytest.raises(ValueError, match=msg):
        _load(tmp_path, [{**LINE, "picture": picture}, ANSWER])


def test_picture_requires_v2(tmp_path):
    with pytest.raises(ValueError, match="requires version 2"):
        _load(tmp_path, [{"id": "R1", "start": 0.0, "end": 1.0, "text": "oi", "picture": {"source": "main", "start": 0}}], version=1)


def test_sources_used_only_as_picture_are_probed_and_cropped_against(tmp_path, monkeypatch):
    # the client's source is not an image of any take; the T.I. source is only a picture here
    ed = _load(tmp_path, [LINE, {**ANSWER, "source": "CLI", "start": 2.0, "end": 3.0}])
    for s in ed.sources.values():
        s.path.write_bytes(b"x")
    sizes = {"cliente.mov": (1080, 1920), "ti.mov": (720, 1280)}
    monkeypatch.setattr(adlib, "probe_source", lambda f: {"width": sizes[f.split("\\")[-1].split("/")[-1]][0],
                                                          "height": sizes[f.split("\\")[-1].split("/")[-1]][1], "fps": 30.0,
                                                          "hdr": False, "videoStart": 0.0, "audioStart": 0.0})
    probes = build.check_v2_sources(ed)
    assert set(probes) == {"CLI", "TI"}
    ed.takes[0].frame = {**ed.takes[0].frame, "scale": 1.0, "cropX": 50}
    with pytest.raises(ValueError, match="source TI"):
        build.check_v2_sources(ed)


def test_base_cuts_the_plate_from_the_picture(tmp_path, monkeypatch):
    ed = _load(tmp_path, [LINE, ANSWER])
    monkeypatch.setattr(build, "check_v2_sources", lambda e: {"CLI": {"hdr": False}, "TI": {"hdr": True}})
    calls = []

    def run(cmd, *a, **kw):
        calls.append(cmd)
        return SimpleNamespace(stdout=str(ed.total_frames), returncode=0)

    monkeypatch.setattr(adlib, "run", run)
    build.stage_base(ed, tmp_path)
    plates = [c for c in calls if "-an" in c]
    assert len(plates) == 2
    first = plates[0]
    assert first[first.index("-i") + 1].endswith("ti.mov")
    assert float(first[first.index("-ss") + 1]) == pytest.approx(0.6167 - 0.0, abs=1e-3)
    assert adlib.TONEMAP_HDR in first[first.index("-vf") + 1]        # HDR of the picture source, not of the audio one
    assert first[first.index("-frames:v") + 1] == str(ed.takes[0].frames)


def test_freeze_holds_the_picture_frame(tmp_path, monkeypatch):
    # the client's voice over a still of the T.I. on the phone; he moves again when he answers
    doc = _doc([{**LINE, "picture": {"source": "TI", "start": 0.45, "freeze": True}}, ANSWER])
    doc["intro"]["videoLead"] = 0.1
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    ed = adlib.load_edit(p)
    k = ed.takes[0]
    assert k.video_freeze and k.picture == {"source": "TI", "start": 0.45, "freeze": True}
    assert not ed.takes[1].video_freeze
    monkeypatch.setattr(build, "check_v2_sources", lambda e: {"CLI": {"hdr": False}, "TI": {"hdr": False}})
    calls = []
    monkeypatch.setattr(adlib, "run", lambda cmd, *a, **kw: calls.append(cmd) or SimpleNamespace(stdout=str(ed.total_frames)))
    build.stage_base(ed, tmp_path)
    first = [c for c in calls if "-an" in c][0]
    assert float(first[first.index("-ss") + 1]) == pytest.approx(0.45)          # no lead before the still
    assert first[first.index("-vf") + 1].endswith(",loop=loop=-1:size=1:start=0")
    assert first[first.index("-frames:v") + 1] == str(k.frames + 3)             # take + intro lead


def test_ramp_times_ease_in_to_real_speed():
    # the approved opening of 07/12: 0.5 s of source over 97 frames, 8% -> 100%
    times = adlib.ramp_times(97, 30, 0.50, 0.08, 1.0)
    assert times[0] == 0.0
    steps = [b - a for a, b in zip(times, times[1:])]
    assert all(b >= a - 1e-12 for a, b in zip(steps, steps[1:]))           # never decelerates
    assert steps[0] == pytest.approx(0.08 / 30, rel=0.01)                  # starts at 8%
    # the gap from the last frame to `end` (the first frame of the next take) is almost a real-speed
    # frame: no jump and no hold on the cut
    assert 0.8 / 30 < 0.50 - times[-1] < 1 / 30
    assert adlib.ramp_exponent(97, 30, 0.50, 0.08, 1.0) == pytest.approx(11.33, abs=0.01)


@pytest.mark.parametrize("picture,msg", [
    ({"source": "TI", "start": 0, "speed": {"from": 0.1}}, "go together"),
    ({"source": "TI", "start": 0.5, "end": 0.4, "speed": {"from": 0.1}}, "after picture.start"),
    ({"source": "TI", "start": 0, "end": 0.5, "speed": {"from": 1.2}}, "0 < from < to"),
    ({"source": "TI", "start": 0, "end": 0.5, "speed": {"to": 1}}, "picture.speed must be"),
    ({"source": "TI", "start": 0, "end": 0.5, "freeze": True, "speed": {"from": 0.1}}, "exclusive"),
    # 0.92 s at 10%..100% covers 0.09..0.51 s of source: 2 s does not fit
    ({"source": "TI", "start": 0, "end": 2.0, "speed": {"from": 0.1}}, "covers between"),
])
def test_invalid_ramps_are_errors(tmp_path, picture, msg):
    with pytest.raises(ValueError, match=msg):
        _load(tmp_path, [{**LINE, "picture": picture}, ANSWER])


def test_base_builds_a_ramp_plate(tmp_path, monkeypatch):
    ed = _load(tmp_path, [{**LINE, "picture": {"source": "TI", "start": 0.0, "end": 0.3, "speed": {"from": 0.1}}}, ANSWER])
    k = ed.takes[0]
    assert k.video_ramp == {"end": 0.3, "from": 0.1, "to": 1.0} and not k.video_freeze
    monkeypatch.setattr(build, "check_v2_sources", lambda e: {"CLI": {"hdr": False}, "TI": {"hdr": False}})
    calls = []

    def run(cmd, *a, **kw):
        calls.append(cmd)
        if cmd[-1].endswith("f%05d.png"):                   # the interpolated frames
            from pathlib import Path
            for i in range(1, 80):
                (Path(cmd[-1]).parent / f"f{i:05d}.png").write_bytes(b"")
        if "-framerate" in cmd:                             # the plate encode reads the numbered picks
            from pathlib import Path
            calls.append(sorted(p.name for p in Path(cmd[cmd.index("-i") + 1]).parent.glob("s*.png")))
        return SimpleNamespace(stdout=str(ed.total_frames))

    monkeypatch.setattr(adlib, "run", run)
    build.stage_base(ed, tmp_path)
    interp = next(c for c in calls if isinstance(c, list) and c[-1].endswith("f%05d.png"))
    assert interp[interp.index("-i") + 1].endswith("ti.mov") and "minterpolate=fps=240" in interp[interp.index("-vf") + 1]
    enc = next(c for c in calls if "-framerate" in c)
    assert enc[enc.index("-framerate") + 1] == "30" and "concat" not in enc and "-vf" not in enc
    picked = next(c for c in calls if c and c[0] == "s00000.png")
    assert picked == [f"s{j:05d}.png" for j in range(k.frames)]
    assert not (tmp_path / "ramp_R3").exists()                # interpolated frames are removed


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")
def test_ramp_plate_never_repeats_a_frame(tmp_path):
    # Regression of 08/12: the concat demuxer with `duration 1/30` + fps=30 repeated one frame
    # and dropped one every 6. 0.25x at 30 fps is 2 interpolated frames per step at 240 fps, so
    # every pick is distinct and any frame equal to the one before comes from the encode.
    w, h, fps, frames = 160, 96, 30, 30
    src = tmp_path / "src.mp4"
    adlib.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={w}x{h}:rate={fps}:duration=1.5",
               "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(src)])
    dst = tmp_path / "plate.mp4"
    build.ramp_plate(SimpleNamespace(fps=fps), SimpleNamespace(id="R1", video_start=0.0), str(src), "null",
                     frames, {"end": 0.6, "from": 0.25, "to": 1.0}, tmp_path / "ramp_R1", dst)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(dst), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    n = w * h
    shots = [raw[i:i + n] for i in range(0, len(raw), n)]
    assert len(shots) == frames
    # mean absolute luma difference to the previous frame: ~0 for a repeat, >= 0.4 for a real step
    diffs = [sum(abs(a - b) for a, b in zip(x, y)) / n for x, y in zip(shots, shots[1:])]
    assert min(diffs) > 0.15, [round(d, 2) for d in diffs]
    assert not (tmp_path / "ramp_R1").exists()
