"""A música embaixo da voz: a mistura do anúncio e a distância medida entre as duas (audio/editar/mistura_ffmpeg.py, audio/analisar/folga.py)."""
import shutil
import subprocess

import numpy as np
import pytest

from audio.analisar import folga
from audio.base.gravacao import wav_samples
from audio.editar.mistura_ffmpeg import bus_filter, mix_filter, voice_music_filter

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")
MIX = {"lufs": -14, "truePeak": -1.5, "musicDb": -11, "sfxDb": -3, "duckThreshold": 0.022, "duckRatio": 4.5}


def test_voice_music_gap_uses_only_active_voice_steps():
    t = np.arange(50) * 0.1
    voice = np.where((t > 1) & (t < 4), -20.0, -80.0)
    music = np.full(50, -38.0)
    g = folga.voice_music_gap(np.c_[t, voice], np.c_[t, music])
    assert g["music"] and g["activeSteps"] == 29 and g["medianDb"] == 18.0
    assert folga.voice_music_gap(np.c_[t, voice], np.c_[t, np.full(50, -120.0)]) == {"music": False}


@needs_ffmpeg
def test_buses_and_momentary_loudness_measure_the_gap_linearly(tmp_path):
    voice, music = tmp_path / "voice.wav", tmp_path / "music.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:r=48000:d=4", "-af", "volume=-12dB",
                    "-ac", "1", "-c:a", "pcm_s16le", str(voice)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anoisesrc=c=pink:r=48000:d=4:a=0.2",
                    "-ac", "2", "-c:a", "pcm_s16le", str(music)], check=True)
    gaps = []
    for db in (-5, -11):
        mix = {**MIX, "musicDb": db}
        vb, mb = folga.render_buses(voice, music, bus_filter(mix, 4 * 48000), tmp_path / "b")
        g = folga.voice_music_gap(folga.momentary(vb), folga.momentary(mb))
        gaps.append(g["medianDb"])
    assert abs((gaps[1] - gaps[0]) - 6.0) < 0.3          # 6 dB less music -> 6 dB more gap


@needs_ffmpeg
@pytest.mark.parametrize("music_seconds", [2.0, 3.0, 4.0])
def test_the_measured_buses_keep_the_end_of_the_voice(tmp_path, music_seconds):
    """The compressor dropped the last blocks of a bus when an input ended, so a voice that speaks to the
    last frame was measured without its end, and by a different amount in each review."""
    voice, music = tmp_path / "voice.wav", tmp_path / "music.wav"
    for out, seconds, channels in ((voice, 3.0, "1"), (music, music_seconds, "2")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=300:r=48000:d={seconds}", "-ac", channels,
                        "-c:a", "pcm_s16le", str(out)], check=True)
    samples = wav_samples(voice)
    runs = []
    for n in range(3):
        buses = folga.render_buses(voice, music, bus_filter(MIX, samples), tmp_path / str(n))
        assert [wav_samples(b) for b in buses] == [samples, samples]
        runs.append([b.read_bytes() for b in buses])
    assert runs[0] == runs[1] == runs[2]
    assert len(folga.momentary(tmp_path / "0" / "bus_music.wav")) == len(folga.momentary(voice))


def test_the_mix_is_the_buses_and_the_effects():
    f = mix_filter(MIX)
    assert f == voice_music_filter(MIX) + ";[2]volume=-3dB[fx];[v1][duck][fx]amix=inputs=3:normalize=0"
    assert "[1]volume=-11dB[mus]" in f
