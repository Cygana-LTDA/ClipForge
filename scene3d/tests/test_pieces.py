"""Long renders in pieces (render/sessions.py) and the N2 animatic sound (render/audio.py), with a
fictitious FFmpeg tone as the takes' source. No Blender."""
import json
import shutil
import subprocess

import pytest

from scene3d.render import audio, encode, sessions
from scene3d.validate import registry as R

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="FFmpeg e ffprobe no PATH")


def _chunk(name, a, b):
    return {"room": name, "take": name, "range": [a, b]}


def test_sessions_join_cheap_consecutive_takes_only():
    chunks = [_chunk("A", 0, 96), _chunk("B", 96, 141), _chunk("C", 141, 261)]
    # Workbench: 261 frames are ~11 s of work, under 10 x the 2.1 s of opening Blender: one session
    assert [[c["take"] for c in g] for g in sessions.group_sessions(chunks, "workbench")] == [["A", "B", "C"]]
    # Cycles: every take is far above the fixed cost: one session per take
    assert [[c["take"] for c in g] for g in sessions.group_sessions(chunks, "cycles")] == [["A"], ["B"], ["C"]]
    # a cached take in the middle splits the range: a session is one contiguous range
    assert [[c["take"] for c in g] for g in sessions.group_sessions([chunks[0], chunks[2]], "workbench")] \
        == [["A"], ["C"]]
    limit = R.SESSION_MIN_WORK_FACTOR * R.SESSION_OPEN_SECONDS["eevee"]
    assert sessions.estimate_seconds("eevee", 96) > limit > sessions.estimate_seconds("eevee", 45)


def test_range_of_takes():
    rooms = [{"id": "rack", "take": "R1", "startFrame": 0, "frames": 96},
             {"id": "corredor", "take": None, "startFrame": 96, "frames": 45},
             {"id": "escritorio", "take": "R2", "startFrame": 141, "frames": 120}]
    assert sessions.range_of_takes(rooms, ["R2"]) == [141, 261]
    assert sessions.range_of_takes(rooms, ["corredor", "R2"]) == [96, 261]
    with pytest.raises(ValueError):
        sessions.range_of_takes(rooms, ["R1", "R2"])        # not consecutive
    with pytest.raises(ValueError):
        sessions.range_of_takes(rooms, ["R9"])


def _tone(path, seconds, freq):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}",
                    "-ac", "2", "-c:a", "pcm_s16le", str(path)], check=True)


def _edit(tmp_path, with_files=True):
    raw = tmp_path / "brutos"
    raw.mkdir()
    if with_files:
        _tone(raw / "cam-a.wav", 8, 440)
        _tone(raw / "cam-b.wav", 8, 660)
    edit = {"version": 2,
            "sources": {"a": {"file": "brutos/cam-a.wav"}, "b": {"file": "brutos/cam-b.wav"}},
            "takes": [{"id": "R1", "source": "a", "start": 1.0, "end": 4.2},
                      {"id": "B1", "source": "b", "start": 0.0, "end": 1.5, "audio": "mute"},
                      {"id": "R2", "source": "b", "start": 2.0, "end": 6.0, "audio": "ambient"}]}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(edit), encoding="utf-8")
    return p


ROOMS = [{"id": "rack", "take": "R1", "startFrame": 0, "frames": 96},
         {"id": "corredor", "take": None, "startFrame": 96, "frames": 45},
         {"id": "escritorio", "take": "R2", "startFrame": 141, "frames": 120}]


def test_segments_follow_the_takes(tmp_path):
    takes = audio.take_sources(_edit(tmp_path, with_files=False).resolve())
    assert takes["R1"]["file"].name == "cam-a.wav" and takes["B1"]["audio"] == "mute"
    with pytest.raises(audio.AudioError) as e:
        audio.segments(ROOMS, takes, 0, 261, 30)
    assert e.value.code == "audio.source_missing"
    # a range inside one take starts the source at the matching second
    _tone(tmp_path / "brutos" / "cam-b.wav", 8, 660)
    segs = audio.segments(ROOMS, takes, 150, 200, 30)
    assert [(s["take"], round(s["start"], 3), round(s["seconds"], 3)) for s in segs] == [("R2", 2.3, 1.667)]


@needs_ffmpeg
def test_n2_mixes_the_takes_audio(tmp_path):
    edit = _edit(tmp_path)
    takes = audio.take_sources(edit)
    segs = audio.segments(ROOMS, takes, 0, 261, 30)
    assert [s["file"] is None for s in segs] == [False, True, False]       # the corridor is silent
    video = tmp_path / "n2.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=540x960:r=30", "-frames:v", "261",
                    "-vf", encode.COLOR_FILTER, "-c:v", "libx264", *encode.COLOR_TAGS, str(video)], check=True)
    audio.mux(video, segs, 540, 960, 261)
    info = encode.probe(video)
    assert encode.probe_mismatches(info, 540, 960, 261, audio=True) == []
    assert not list(tmp_path.glob("*.partial*"))
    # the sound lasts exactly as long as the picture, and the corridor (3.2 to 4.7 s) is silence
    def level(start, dur):
        r = subprocess.run(["ffmpeg", "-v", "info", "-ss", str(start), "-t", str(dur), "-i", str(video), "-vn",
                            "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
        import re
        return float(re.search(r"mean_volume: (-?[0-9.]+|-inf) dB", r.stderr).group(1).replace("-inf", "-200"))
    assert level(3.4, 1.0) < -80
    assert level(1.0, 1.0) > -40 and level(6.0, 1.0) > -40
