"""Voice x music after `music.py apply`: the remix lives in its own folder and stems/stems.json
names its track (`music`, relative to the work folder) and its `mix`. review.py measures the gap on
that track; without the field it keeps <work>/music.wav and the edit's mix, as before."""
import json
import shutil
import subprocess
import types

import pytest

import ad_sound
import review

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")


def _ed(mix=None):
    return types.SimpleNamespace(data={"mix": mix} if mix else {})


def _stems(work, **extra):
    (work / "stems").mkdir(exist_ok=True)
    doc = {"schema": "clipforge.vertical-ad-stems", "version": 1, "output": str(work / "x.mp4"), **extra}
    (work / "stems" / "stems.json").write_text(json.dumps(doc), encoding="utf-8")


def test_without_stems_or_field_the_build_music_is_used(tmp_path):
    p, mix, src = review.music_of_delivery(_ed({"musicDb": -5}), tmp_path)
    assert (p, mix["musicDb"], src) == (tmp_path / "music.wav", -5, "music.wav")
    _stems(tmp_path)                                    # a plain build writes no `music`
    p, mix, src = review.music_of_delivery(_ed({"musicDb": -5}), tmp_path)
    assert (p, mix["musicDb"], src) == (tmp_path / "music.wav", -5, "music.wav")


def test_stems_music_and_mix_of_the_remix_win(tmp_path):
    (tmp_path / "music" / "t2").mkdir(parents=True)
    (tmp_path / "music" / "t2" / "music.wav").write_bytes(b"x")
    _stems(tmp_path, music="music/t2/music.wav", mixAudio="music/t2/mix.wav", trackId="t2", mix={"musicDb": -14})
    p, mix, src = review.music_of_delivery(_ed({"musicDb": -5}), tmp_path)
    assert p == tmp_path / "music" / "t2" / "music.wav" and src == "stems/stems.json"
    assert mix["musicDb"] == -14 and set(ad_sound.MIX_DEFAULTS) <= set(mix)     # defaults still filled


def test_missing_remix_track_falls_back_with_a_warning(tmp_path):
    _stems(tmp_path, music="music/gone/music.wav")
    warnings = []
    p, _, src = review.music_of_delivery(_ed(), tmp_path, warnings)
    assert p == tmp_path / "music.wav" and src == "music.wav"
    assert len(warnings) == 1 and "music/gone/music.wav" in warnings[0]
    # a manifest of another schema is ignored
    (tmp_path / "stems" / "stems.json").write_text(json.dumps({"schema": "x", "version": 1, "music": "a.wav"}), encoding="utf-8")
    assert review.music_of_delivery(_ed(), tmp_path)[2] == "music.wav"


def _sine(path, db, d=4):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=300:r=48000:d={d}", "-af", f"volume={db}dB",
                    "-ac", "1", "-c:a", "pcm_s16le", str(path)], check=True)


def _noise(path, amp, d=4):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"anoisesrc=c=pink:r=48000:d={d}:a={amp}",
                    "-ac", "2", "-c:a", "pcm_s16le", str(path)], check=True)


@needs_ffmpeg
def test_check_audio_gap_measures_the_remix_track(tmp_path):
    _sine(tmp_path / "voice.wav", -12)
    _noise(tmp_path / "music.wav", 0.2)                 # the build's track
    (tmp_path / "music" / "t2").mkdir(parents=True)
    _noise(tmp_path / "music" / "t2" / "music.wav", 0.02)   # the remix: 20 dB quieter
    rv = tmp_path / "review"; rv.mkdir()
    before = {"warnings": []}
    review.check_audio_gap(_ed(), tmp_path, rv, before)
    _stems(tmp_path, music="music/t2/music.wav", mix={"musicDb": -11})
    after = {"warnings": []}
    review.check_audio_gap(_ed(), tmp_path, rv, after)
    g0, g1 = before["audio"]["voiceMusic"], after["audio"]["voiceMusic"]
    assert "musicFile" not in g0 and g1["musicFile"].endswith("music.wav") and "t2" in g1["musicFile"]
    assert abs((g1["medianDb"] - g0["medianDb"]) - 20.0) < 1.0
