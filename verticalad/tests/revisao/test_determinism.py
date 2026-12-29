"""Two builds of the same edit give the same sound (plan "Fase D", docs/index.html#composicoes-verticais).

The comparison is made on the PCM before the AAC: the encoder adds its own priming and padding. The
picture is not here: Chrome is not a pure function of t, its tolerance is measured by
scripts/frame_determinism.py (only its arithmetic and its launch options are tested)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

import ad_delivery
import ad_files
import ad_sound
import ad_timing
import adlib
import audio
import frame_determinism
import module_home
from media import media_tools

FPS = 30


def ffmpeg_test(f):
    skip = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs FFmpeg")
    return pytest.mark.render(skip(f))


def ffmpeg(*args) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def pcm(path: Path) -> bytes:
    return subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-"], capture_output=True, check=True).stdout


def noisy_voice(path: Path, seconds: float) -> None:
    """Bursts of a buzzy tone over room noise: what the denoiser, the gate and the ducking react to."""
    ffmpeg("-f", "lavfi", "-i", f"aevalsrc='0.3*sin(2*PI*170*t)*gt(sin(2*PI*1.3*t),0)+0.004*random(0)':s=48000:d={seconds}",
           "-c:a", "pcm_s16le", path)


def edit(tmp_path: Path, **music) -> adlib.Edit:
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "t", "brand": "pixel", "source": "raw.wav", "fps": FPS,
           "intro": {"seconds": 0.5}, "endCard": {"seconds": 1.0},
           # 77 frames in all: 2.566666... s, a total that no 4-decimal number holds
           "takes": [{"id": "R1", "start": 0.0, "end": 0.5667, "text": "um"}, {"id": "R2", "start": 1.0, "end": 1.5, "text": "dois"}],
           "music": {"file": "t.wav", "license": "x", "dropAt": 1.0, "dropOn": "R1", **music},
           "sfx": [{"type": "impact", "at": "R2"}, {"type": "whoosh", "at": "end-0.2"}],
           "overlay": {"timeline": "timeline.js"}, "output": "x.mp4"}
    (tmp_path / "edit.json").write_text(json.dumps(doc), encoding="utf-8")
    return adlib.load_edit(tmp_path / "edit.json")


@ffmpeg_test
@pytest.mark.parametrize("music", [{}, {"ending": {"start": 2.5, "at": "end-0.3"}}, {"ending": "outro", "outroAt": 3.0}],
                         ids=["fade", "splice", "outro"])
def test_two_builds_have_identical_audio(tmp_path, monkeypatch, music):
    noisy_voice(tmp_path / "raw.wav", 2.0)
    # the track is shorter than the video plus its start: the mix meets an input that ends early
    ffmpeg("-f", "lavfi", "-i", "aevalsrc='0.2*sin(2*PI*220*t)|0.2*sin(2*PI*331*t)':s=44100:d=3.4", "-c:a", "pcm_s16le", tmp_path / "t.wav")
    monkeypatch.setattr(ad_timing, "load_timing", lambda ed, work: {})
    results = []
    for name in ("a", "b"):
        ed = edit(tmp_path, **music)
        work = tmp_path / name
        work.mkdir()
        monkeypatch.setattr("audio.compor.efeitos_simples._rng", np.random.default_rng(7))      # each real build is a new process
        ad_sound.stage_audio(ed, work)
        results.append({f: pcm(work / f) for f in ("voice.wav", "music.wav", "sfx.wav", "mix.wav")})
        assert len(results[-1]["mix.wav"]) // 4 == audio.wav_samples(work / "voice.wav") == round(round(ed.total, 4) * 48000)
    for f in results[0]:
        assert results[0][f] == results[1][f], f"{f} differs between two builds"


@ffmpeg_test
def test_the_mix_ends_with_the_voice_whatever_the_other_inputs_do(tmp_path):
    noisy_voice(tmp_path / "v.wav", 1.5)
    ffmpeg("-f", "lavfi", "-i", "sine=f=300:r=48000:d=4", "-ac", "2", tmp_path / "long.wav")
    ffmpeg("-f", "lavfi", "-i", "sine=f=300:r=48000:d=0.4", "-ac", "2", tmp_path / "short.wav")
    n = audio.wav_samples(tmp_path / "v.wav")
    assert n == 72000
    for music, sfx in (("long", "short"), ("short", "long")):
        out = audio.mix_tracks(tmp_path / "v.wav", tmp_path / f"{music}.wav", tmp_path / f"{sfx}.wav", ad_sound.MIX_DEFAULTS, tmp_path / "mix.wav")
        assert audio.wav_samples(out) == n


@ffmpeg_test
def test_the_end_of_the_mix_is_never_dropped(tmp_path):
    # The compressor used to lose the last blocks of the music in two builds of three: silence up to 0.26 s before the end.
    seconds = 6
    noisy_voice(tmp_path / "v.wav", 1.5)
    ffmpeg("-i", tmp_path / "v.wav", "-af", f"apad=whole_dur={seconds}", tmp_path / "voice.wav")
    ffmpeg("-f", "lavfi", "-i", f"sine=f=300:r=48000:d={seconds}", "-ac", "2", tmp_path / "music.wav")
    ffmpeg("-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", seconds, tmp_path / "sfx.wav")
    mixes = {pcm(audio.mix_tracks(tmp_path / "voice.wav", tmp_path / "music.wav", tmp_path / "sfx.wav", ad_sound.MIX_DEFAULTS, tmp_path / "mix.wav"))
             for _ in range(8)}
    assert len(mixes) == 1
    samples = np.abs(np.frombuffer(mixes.pop(), "<i2").reshape(-1, 2).astype(int)).max(axis=1)
    # Every 10 ms after the voice has music, up to the last one (and not only the first quarter: the rate is pinned).
    assert (samples[2 * 48000:].reshape(-1, 480).max(axis=1) > 100).all()


@ffmpeg_test
@pytest.mark.parametrize("seconds", [2.5666, 1.0, 4.0], ids=["4-decimals", "short", "long"])
def test_the_delivery_keeps_every_frame_and_its_audio_ends_with_the_picture(tmp_path, seconds):
    ffmpeg("-f", "lavfi", "-i", f"color=black:s=64x64:r={FPS}", "-frames:v", 77, "-c:v", "libx264", "-pix_fmt", "yuv420p", tmp_path / "v.mp4")
    ffmpeg("-f", "lavfi", "-i", f"sine=f=300:r=48000:d={seconds}", "-ac", "2", "-c:a", "pcm_s16le", tmp_path / "mix.wav")
    a = ad_delivery.mux_delivery(tmp_path / "v.mp4", tmp_path / "mix.wav", tmp_path / "a.mp4")
    b = ad_delivery.mux_delivery(tmp_path / "v.mp4", tmp_path / "mix.wav", tmp_path / "b.mp4")
    assert ad_files.count_frames(a) == 77
    streams = {s["codec_type"]: s for s in media_tools.ffprobe_json(str(a))["streams"]}
    assert float(streams["audio"]["duration"]) == pytest.approx(77 / FPS, abs=0.001)
    assert a.read_bytes() == b.read_bytes()


# ------------------------------------------------------------------ the measurement of the picture

def test_the_measured_configuration_is_the_one_frames_js_launches():
    renderer = module_home.MODULE_DIR / "renderer"
    frames = (renderer / "frames.js").read_text(encoding="utf-8")
    measured = (renderer / "determinism.cjs").read_text(encoding="utf-8")
    base = r"const BASE = \[([^\]]*)\]"
    assert re.search(base, frames).group(1) == re.search(base, measured).group(1)
    assert "args: BROWSERS[browserMode] }" in frames and "gpu: BASE," in frames and "current: { args: BASE }" in measured
    assert (re.search(r"software: \[([^\]]*)\]", frames).group(1)
            == re.search(r"software: \{ args: \[([^\]]*)\] \}", measured).group(1))


def test_difference_of_two_frames():
    a = np.full((4, 4, 3), 100.0)
    b = a.copy()
    assert frame_determinism.difference(a, b) == {"psnr": None, "max": 0.0, "pixels": 0}
    b[0, 0, 1] += 1
    d = frame_determinism.difference(a, b)
    assert d["max"] == 1 and d["pixels"] == 1 and d["psnr"] == pytest.approx(64.9, abs=0.1)
