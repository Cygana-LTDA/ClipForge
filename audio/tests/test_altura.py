"""A altura da voz (audio/analisar/altura.py)."""
import numpy as np
import pytest

from audio.analisar.altura import median_f0


def _tone(f0, sr=16000, dur=0.4):
    t = np.arange(int(sr * dur)) / sr
    # a few harmonics, like a voice
    return (0.3 * np.sin(2 * np.pi * f0 * t) + 0.15 * np.sin(4 * np.pi * f0 * t) + 0.05 * np.sin(6 * np.pi * f0 * t)).astype(np.float32)


@pytest.mark.parametrize("f0", [110, 150, 230, 290])
def test_median_f0_finds_the_pitch_of_a_voiced_segment(f0):
    got = median_f0(_tone(f0), 16000)
    assert got == pytest.approx(f0, rel=0.04)


def test_median_f0_is_none_on_silence():
    assert median_f0(np.zeros(8000, np.float32), 16000) is None
