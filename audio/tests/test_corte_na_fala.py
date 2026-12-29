"""O ponto de corte entre duas palavras (audio/analisar/corte_na_fala.py). Os casos com fala emendada estão em verticalad/tests/material/test_bounds.py."""
import numpy as np
import pytest

from audio.analisar.corte_na_fala import analyse, cut_point
from test_mistura import R, tom


def fala(*trechos):
    """Um segundo de sala, os trechos (segundos, força) e mais meio segundo de sala."""
    x = np.concatenate([np.zeros(R), *(tom(s, 150, f) if f else np.zeros(int(s * R)) for s, f in trechos), np.zeros(R // 2)])
    return analyse(x + np.random.default_rng(0).normal(scale=.001, size=len(x)), R)


def test_a_short_silence_is_the_cut_and_a_flat_join_uses_the_valley():
    c = cut_point(fala((1, .2), (.1, 0), (.9, .2)), 1.85, 2.3)
    assert c["valley"]["aboveThr"] < 0 and 2.0 <= c["t"] <= 2.1 and "pausa" in c["why"]
    c = cut_point(fala((1, .2), (.08, .02), (.92, .2)), 1.85, 2.3)
    assert c["fricative"] is None and c["t"] == pytest.approx(2.04, abs=0.04) and "vale" in c["why"]
