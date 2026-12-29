"""takes[].picture (2026-12-07, Pixel «O chamado que todo T.I. recebe»): cutaways in a dialogue skit.

The client is only a voice (Elen) and the T.I. is Leon on the phone. Leon asked that, every time the
client speaks, the screen shows the T.I. reacting: the client's line (audio, words, captions of its
own take) over the picture of the T.I. take that follows. Before, a take's image and sound always
came from the same file and time."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import ad_files
import adlib
import base_stage
import speed_ramp
import take_plates
from media import media_tools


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
    assert ad_files.take_source(k).endswith("cliente.mov")          # audio, words and captions
    assert ad_files.take_picture(k).endswith("ti.mov")              # plate
    assert k.video_start == pytest.approx(0.6167) and k.start == pytest.approx(0.40)
    # without picture nothing changes
    assert nxt.picture is None and ad_files.take_picture(nxt) == ad_files.take_source(nxt) and nxt.video_start == nxt.start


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
    monkeypatch.setattr(media_tools, "probe_source", lambda f: {"width": sizes[f.split("\\")[-1].split("/")[-1]][0],
                                                                "height": sizes[f.split("\\")[-1].split("/")[-1]][1], "fps": 30.0,
                                                                "hdr": False, "videoStart": 0.0, "audioStart": 0.0})
    probes = take_plates.check_v2_sources(ed)
    assert set(probes) == {"CLI", "TI"}
    ed.takes[0].frame = {**ed.takes[0].frame, "scale": 1.0, "cropX": 50}
    with pytest.raises(ValueError, match="source TI"):
        take_plates.check_v2_sources(ed)


def test_base_cuts_the_plate_from_the_picture(tmp_path, monkeypatch):
    ed = _load(tmp_path, [LINE, ANSWER])
    monkeypatch.setattr(take_plates, "check_v2_sources", lambda e: {"CLI": {"hdr": False}, "TI": {"hdr": True}})
    calls = []

    def run(cmd, *a, **kw):
        calls.append(cmd)
        return SimpleNamespace(stdout=str(ed.total_frames), returncode=0)

    monkeypatch.setattr(media_tools, "run", run)
    base_stage.stage_base(ed, tmp_path)
    plates = [c for c in calls if "-an" in c]
    assert len(plates) == 2
    first = plates[0]
    assert first[first.index("-i") + 1].endswith("ti.mov")
    assert float(first[first.index("-ss") + 1]) == pytest.approx(0.6167 - 0.0, abs=1e-3)
    assert media_tools.TONEMAP_HDR in first[first.index("-vf") + 1]        # HDR of the picture source, not of the audio one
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
    monkeypatch.setattr(take_plates, "check_v2_sources", lambda e: {"CLI": {"hdr": False}, "TI": {"hdr": False}})
    calls = []
    monkeypatch.setattr(media_tools, "run", lambda cmd, *a, **kw: calls.append(cmd) or SimpleNamespace(stdout=str(ed.total_frames)))
    base_stage.stage_base(ed, tmp_path)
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


def test_ramp_times_fast_easing_out_to_real_speed():
    # the skull hook of 08/12 (Cygana): 2.5 s of source in 41 frames, ~2x arriving at 1x on the
    # first word, with the cosine arrival Leon chose over a constant 2x
    times = adlib.ramp_times(41, 30, 2.5, 2.0, 1.0)
    assert times[0] == 0.0
    steps = [(b - a) * 30 for a, b in zip(times, times[1:])]             # speed in x per frame
    assert all(b <= a + 1e-12 for a, b in zip(steps, steps[1:]))         # never accelerates
    assert steps[0] == pytest.approx(2.0)
    ease = adlib.ramp_ease_out(41, 30, 2.5, 2.0, 1.0)
    assert ease == pytest.approx(2 * (2.0 * 41 / 30 - 2.5))                # 0.47 s of cosine
    assert sum(s == pytest.approx(2.0) for s in steps) == round((41 / 30 - ease) * 30)   # 0.9 s at 2x
    # 1x on the cut with zero slope: the last steps flatten out, and the gap to `end` (the first
    # frame of the 1x take that follows) is a real-speed frame
    assert steps[-1] == pytest.approx(1.0, abs=0.04) and steps[-2] - steps[-1] < steps[-6] - steps[-5]
    assert 2.5 - times[-1] == pytest.approx(1 / 30, rel=0.01)
    # the area is exactly the span at both ends of the admissible range
    dur = 41 / 30
    for span in (1.5 * dur, 1.999 * dur):
        t = adlib.ramp_times(41, 30, span, 2.0, 1.0)
        assert t[-1] < span < t[-1] + 2.0 / 30
    assert adlib.ramp_ease_out(41, 30, 1.5 * dur, 2.0, 1.0) == pytest.approx(dur)   # raised cosine


def test_ease_in_ramp_times_are_unchanged():
    # the fast-ramp branch must not move the approved slow-motion frames (Pixel R3/R5/R7)
    p = adlib.ramp_exponent(97, 30, 0.50, 0.08, 1.0)
    dur = 97 / 30
    old = [0.08 * t + 0.92 * dur / (p + 1) * (t / dur) ** (p + 1) for t in (n / 30 for n in range(97))]
    assert adlib.ramp_times(97, 30, 0.50, 0.08, 1.0) == old


def test_fast_ramp_loads(tmp_path):
    ed = _load(tmp_path, [{**LINE, "picture": {"source": "TI", "start": 0.3, "end": 1.9, "speed": {"from": 2}}}, ANSWER])
    assert ed.takes[0].video_ramp == {"end": 1.9, "from": 2.0, "to": 1.0}
    assert speed_ramp.ramp_is_native(ed.takes[0].video_ramp)
    assert not speed_ramp.ramp_is_native({"end": 1, "from": 0.08, "to": 1.0})
    assert not speed_ramp.ramp_is_native({"end": 1, "from": 2.0, "to": 0.5})      # slows below 1x


@pytest.mark.parametrize("picture,msg", [
    ({"source": "TI", "start": 0, "speed": {"from": 0.1}}, "go together"),
    ({"source": "TI", "start": 0.5, "end": 0.4, "speed": {"from": 0.1}}, "after picture.start"),
    ({"source": "TI", "start": 0, "end": 0.5, "speed": {"from": 1}}, "from != to"),
    # past 4x only when the ramp never goes below 1x (2026-12-09): 4.5 -> 1 is valid now, 4.5 -> 0.5 is not
    ({"source": "TI", "start": 0, "end": 0.5, "speed": {"from": 4.5, "to": 0.5}}, "<= 4"),
    ({"source": "TI", "start": 0, "end": 0.5, "speed": {"from": 2, "to": 0}}, "0 < from, to"),
    ({"source": "TI", "start": 0, "end": 0.5, "speed": {"from": True}}, "0 < from, to"),
    ({"source": "TI", "start": 0, "end": 0.5, "speed": {"to": 1}}, "picture.speed must be"),
    ({"source": "TI", "start": 0, "end": 0.5, "freeze": True, "speed": {"from": 0.1}}, "exclusive"),
    # 0.92 s at 10%..100% covers 0.09..0.51 s of source: 2 s does not fit
    ({"source": "TI", "start": 0, "end": 2.0, "speed": {"from": 0.1}}, "covers between"),
    # 0.93 s from 2x down to 1x covers 1.40..1.87 s of source: 1 s is too little, 1.87 s too much
    ({"source": "TI", "start": 0, "end": 1.0, "speed": {"from": 2}}, "covers between 1.40 and 1.87"),
    ({"source": "TI", "start": 0, "end": 1.87, "speed": {"from": 2}}, "covers between"),
])
def test_invalid_ramps_are_errors(tmp_path, picture, msg):
    with pytest.raises(ValueError, match=msg):
        _load(tmp_path, [{**LINE, "picture": picture}, ANSWER])


def test_base_builds_a_ramp_plate(tmp_path, monkeypatch):
    ed = _load(tmp_path, [{**LINE, "picture": {"source": "TI", "start": 0.0, "end": 0.3, "speed": {"from": 0.1}}}, ANSWER])
    k = ed.takes[0]
    assert k.video_ramp == {"end": 0.3, "from": 0.1, "to": 1.0} and not k.video_freeze
    monkeypatch.setattr(take_plates, "check_v2_sources", lambda e: {"CLI": {"hdr": False}, "TI": {"hdr": False}})
    calls = []

    def run(cmd, *a, **kw):
        calls.append(cmd)
        if cmd[-1].endswith("f%05d.png"):                   # the interpolated frames
            for i in range(1, 80):
                (Path(cmd[-1]).parent / f"f{i:05d}.png").write_text(str(i))
        if "-framerate" in cmd:                             # the numbered sequence of picked frames
            seq = Path(cmd[cmd.index("-i") + 1]).parent
            calls.append([p.read_text() for p in sorted(seq.glob("s*.png"))])
        return SimpleNamespace(stdout=str(ed.total_frames), stderr="")

    monkeypatch.setattr(media_tools, "run", run)
    base_stage.stage_base(ed, tmp_path)
    interp = next(c for c in calls if c[-1].endswith("f%05d.png"))
    assert interp[interp.index("-i") + 1].endswith("ti.mov") and "minterpolate=fps=240" in interp[interp.index("-vf") + 1]
    enc = next(c for c in calls if "-framerate" in c)
    # read at the output rate, no concat demuxer and no fps= patching (it repeated 1 frame in 6)
    assert enc[enc.index("-framerate") + 1] == "30" and "concat" not in enc and "-vf" not in enc
    picked = calls[calls.index(enc) + 1]
    times = adlib.ramp_times(k.frames, 30, 0.3, 0.1, 1.0)
    assert picked == [str(min(79, round(t * 240) + 1)) for t in times]
    assert not (tmp_path / "ramp_R3").exists()                # interpolated frames are removed


def test_fast_ramp_plate_picks_native_frames_by_time(tmp_path, monkeypatch):
    # 2x easing to 1x: no minterpolate; the plate filter loses its fps= step so the 60 fps frames
    # reach the picker, and each output frame takes the native frame nearest to its ramp time
    ed = _load(tmp_path, [{**LINE, "picture": {"source": "TI", "start": 0.0, "end": 1.5, "speed": {"from": 2}}}, ANSWER])
    k = ed.takes[0]
    monkeypatch.setattr(take_plates, "check_v2_sources", lambda e: {"CLI": {"hdr": False}, "TI": {"hdr": False}})
    calls = []
    pts = [i / 60 + 0.004 for i in range(100)]

    def run(cmd, *a, **kw):
        calls.append(cmd)
        err = ""
        if cmd[-1].endswith("f%05d.png"):
            for i in range(1, 101):
                (Path(cmd[-1]).parent / f"f{i:05d}.png").write_text(str(i - 1))
            err = "\n".join(f"[Parsed_showinfo_9 @ 0] n:{i:4d} pts:{i * 256:7d} pts_time:{t:.6g} duration:256"
                            for i, t in enumerate(pts))
        if "-framerate" in cmd:
            seq = Path(cmd[cmd.index("-i") + 1]).parent
            calls.append([int(p.read_text()) for p in sorted(seq.glob("s*.png"))])
        return SimpleNamespace(stdout=str(ed.total_frames), stderr=err)

    monkeypatch.setattr(media_tools, "run", run)
    base_stage.stage_base(ed, tmp_path)
    dec = next(c for c in calls if c[-1].endswith("f%05d.png"))
    vf = dec[dec.index("-vf") + 1]
    assert "minterpolate" not in vf and "fps=30" not in vf.split(",")
    assert vf.endswith(",showinfo") and dec[dec.index("-fps_mode") + 1] == "passthrough"
    picked = next(c for c in calls if c and isinstance(c[0], int))
    times = adlib.ramp_times(k.frames, 30, 1.5, 2.0, 1.0)
    assert picked == [min(range(100), key=lambda i: abs(pts[i] - t)) for t in times]
    assert picked[:4] == [0, 4, 8, 12]                                      # 2x: every 4th 60 fps frame


def test_ramp_plates_do_not_reuse_v1_cache(tmp_path, monkeypatch):
    # plates cached before the duplicate-frame fix must be rebuilt, not linked
    ed = _load(tmp_path, [{**LINE, "picture": {"source": "TI", "start": 0.0, "end": 0.3, "speed": {"from": 0.1}}}, ANSWER])
    monkeypatch.setattr(take_plates, "check_v2_sources", lambda e: {"CLI": {"hdr": False}, "TI": {"hdr": False}})
    keys = []
    real = take_plates.input_key
    monkeypatch.setattr(take_plates, "input_key", lambda *a: keys.append(a) or real(*a))
    monkeypatch.setattr(speed_ramp, "ramp_plate", lambda *a, **kw: Path(a[-1]).write_bytes(b"p"))
    # the shared plate cache (media_cache) keys plates by the source CONTENT, so the raws must exist
    for s in ed.sources.values():
        s.path.write_bytes(b"raw " + s.path.name.encode())
    (tmp_path / "cache").mkdir()
    take_plates.build_plates(ed, tmp_path, tmp_path / "cache", {0: tmp_path / "v_R3.mp4"})
    plate = next(a for a in keys if a[0] == "plate-v2")
    assert any(isinstance(x, str) and x.startswith("ramp-v2:") for x in plate[-1])


# ------------------------------------------------------------------ free speed (2026-12-09, Shiva Switch part 2)
# A ~60 s boot on a black screen had to be split in two pieces with a time jump and ramp 4 -> 3.5 just
# to pass validation. A speed that never goes below 1x picks native frames, so it may reach 30x, and
# a number is a constant speed.

def test_constant_speed_loads_as_a_flat_ramp(tmp_path):
    # LINE lasts 28 frames (0.9333 s): 8x covers 7.4667 s of source
    ed = _load(tmp_path, [{**LINE, "picture": {"source": "TI", "start": 2.0, "end": 2.0 + 8 * 28 / 30, "speed": 8}}, ANSWER])
    k = ed.takes[0]
    assert k.picture["speed"] == {"from": 8.0, "to": 8.0}
    assert k.video_ramp == {"end": pytest.approx(2.0 + 8 * 28 / 30), "from": 8.0, "to": 8.0}
    assert speed_ramp.ramp_is_native(k.video_ramp)
    times = adlib.ramp_times(28, 30, 8 * 28 / 30, 8.0, 8.0)
    assert times == pytest.approx([8 * n / 30 for n in range(28)])
    # the end computed from the take's own (unrounded) length is within one output frame: accepted
    _load(tmp_path, [{**LINE, "picture": {"source": "TI", "start": 2.0, "end": 2.0 + 8 * (1.32 - 0.40), "speed": 8}}, ANSWER])
    # constant slow motion is allowed too (interpolated like a slow ramp)
    assert not speed_ramp.ramp_is_native(_load(tmp_path, [{**LINE, "picture": {"source": "TI", "start": 0, "end": 0.5 * 28 / 30,
                                                                               "speed": 0.5}}, ANSWER]).takes[0].video_ramp)


def test_constant_speed_times_land_on_end_with_the_lead():
    # the first plate spans the intro lead too: same span over more frames, the take still ends on `end`
    times = adlib.ramp_times(28 + 7, 30, 8 * 28 / 30, 8.0, 8.0)
    rate = (8 * 28 / 30) / (35 / 30)
    assert times[-1] + rate / 30 == pytest.approx(8 * 28 / 30)


def test_fast_native_ramps_go_past_4x(tmp_path):
    dur = 28 / 30
    # 12x easing down to 1x: covers between 6.5 x and 12 x the duration
    ed = _load(tmp_path, [{**LINE, "picture": {"source": "TI", "start": 0, "end": 10 * dur, "speed": {"from": 12}}}, ANSWER])
    assert ed.takes[0].video_ramp["from"] == 12.0 and speed_ramp.ramp_is_native(ed.takes[0].video_ramp)
    times = adlib.ramp_times(28, 30, 10 * dur, 12.0, 1.0)
    steps = [(b - a) * 30 for a, b in zip(times, times[1:])]
    assert steps[0] == pytest.approx(12.0) and steps[-1] < 2.0
    # 1x accelerating to 30x (ease-in, never below 1x)
    _load(tmp_path, [{**LINE, "picture": {"source": "TI", "start": 0, "end": 5 * dur, "speed": {"from": 1, "to": 30}}}, ANSWER])


@pytest.mark.parametrize("picture,msg", [
    ({"source": "TI", "start": 0, "end": 30.0, "speed": 31}, "0 < speed <= 30"),
    ({"source": "TI", "start": 0, "end": 1.0, "speed": 0}, "0 < speed <= 30"),
    ({"source": "TI", "start": 0, "end": 1.0, "speed": -2}, "0 < speed <= 30"),
    ({"source": "TI", "start": 0, "end": 1.0, "speed": True}, "picture.speed must be"),
    ({"source": "TI", "start": 0, "end": 1.0, "speed": "8"}, "picture.speed must be"),
    ({"source": "TI", "start": 0, "end": 30.0, "speed": {"from": 31}}, "up to 30"),
    ({"source": "TI", "start": 0, "end": 1.0, "speed": {"from": 0.5, "to": 6}}, "<= 4"),      # slow part: 4x ceiling
    ({"source": "TI", "start": 0, "end": 1.0, "speed": {"from": 8, "to": 8}}, "from != to"),  # constant = number form
    # 8x over 28 frames covers 7.467 s; 7.0 s is half a second (15 frames) off
    ({"source": "TI", "start": 0, "end": 7.0, "speed": 8}, r"set picture.end to picture.start \+ 7.467"),
])
def test_invalid_free_speeds_are_errors(tmp_path, picture, msg):
    with pytest.raises(ValueError, match=msg):
        _load(tmp_path, [{**LINE, "picture": picture}, ANSWER])


def test_backend_fixture_with_free_speed_and_logo_loads_in_the_skill():
    # the same document the C# contract tests read (VerticalAdContractTests): both sides accept it
    fixture = Path(__file__).resolve().parents[3] / "backend" / "tests" / "ClipForge.Core.Tests" / "Fixtures" / "vertical-ad" / "edit-v2-picture-speed.json"
    ed = adlib.load_edit(fixture)
    a1, a2 = ed.takes[1], ed.takes[3]
    assert a1.video_ramp == {"end": 70.55, "from": 8.0, "to": 8.0}
    assert a2.video_ramp["from"] == 12.0 and a2.video_ramp["to"] == 1.0
    assert ed.data["logo"] == "red"
