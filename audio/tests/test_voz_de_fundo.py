"""A voz de fundo numa gravação: a palavra 25 dB ou mais abaixo do meio das outras."""
import numpy as np
import pytest

from audio.analisar import voz_de_fundo


def test_background_flags_against_the_median():
    med, flags = voz_de_fundo.background_flags([-20.0, -22.0, -21.0, -50.0, None, -45.0])
    assert med == -22.0 and flags == [False, False, False, True, False, False]   # -45 is 23 dB under: kept
    assert voz_de_fundo.background_flags([-20.0, -60.0]) == (None, [False, False])        # too few words


def test_word_level_is_the_voiced_part_of_the_span():
    env = np.full(300, -60.0)
    env[100:150] = -18.0                       # 1.0-1.5 s voiced
    assert voz_de_fundo.word_level(env, 0.01, 0.8, 1.6) == pytest.approx(-18.0)      # loose Whisper span
    assert voz_de_fundo.word_level(env, 0.01, 2.0, 2.5) == pytest.approx(-60.0)
    assert voz_de_fundo.word_level(env, 0.01, 5.0, 6.0) is None
