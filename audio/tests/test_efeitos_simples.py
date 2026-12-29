"""Volume of the synthesized effects (audio/compor/efeitos_simples.py): `gain: 0` used to be read as absent."""
import numpy as np
import pytest

import audio.compor.efeitos_simples as sfx

EVENTS = [{"type": t} for t in ("pop", "click", "tick", "ding", "whoosh", "glitch", "impact", "ticks", "typing")]


@pytest.mark.parametrize("event", EVENTS, ids=lambda e: e["type"])
def test_gain_zero_is_mute_and_keeps_the_sounds_after_it(event):
    def play(**gain):
        sfx._rng = np.random.default_rng(7)
        signals = [x for _, x in sfx.expand({**event, **gain}, 1.0, 1.5)]
        return max(float(np.abs(x).max()) for x in signals), sfx._rng.random()
    (loud, after), (mute, after_mute) = play(), play(gain=0)
    assert loud > 0.1 and mute == 0
    assert after == after_mute                      # the noise of the next effect does not change
