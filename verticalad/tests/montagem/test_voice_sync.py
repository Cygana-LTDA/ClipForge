"""mix.voiceSync: the voice filters hold the sound back 30 ms, and the field gives them back (ad_sound.voice_chain)."""
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

import ad_sound
import adlib

CASES = json.loads((Path(__file__).parents[1] / "fixtures" / "overlay" / "mix-voice.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_the_two_readers_take_the_same_mix(case):
    if case["valid"]:
        adlib.validate_optional_fields({"mix": case["value"]})
    else:
        with pytest.raises(ValueError, match="mix.voiceSync"):
            adlib.validate_optional_fields({"mix": case["value"]})


@pytest.mark.parametrize("rate, held", [(48000, 1439), (44100, 1321)])
def test_the_voice_comes_out_when_it_came_in_at_any_rate(rate, held):
    # a new FFmpeg that holds another number of samples fails here
    t = np.arange(rate) / rate
    said = np.random.default_rng(1).normal(0, 0.2, rate) * (np.sin(2 * np.pi * 3.25 * t) > 0)       # it ends on sound

    def heard(sync):
        pcm = ["-f", "f32le", "-ar", str(rate), "-ac", "1"]
        out = subprocess.run(["ffmpeg", "-v", "error", *pcm, "-i", "-", "-af", ad_sound.voice_chain(sync, rate), *pcm, "-"],
                             input=said.astype("<f4").tobytes(), capture_output=True, check=True).stdout
        sound = np.frombuffer(out, "<f4")
        match = np.fft.irfft(np.fft.rfft(sound, 2 * rate) * np.conj(np.fft.rfft(said, 2 * rate)))
        return sound, int(match.argmax())
    before, late = heard(False)
    after, on_time = heard(True)
    assert (late, on_time) == (held, 0) and len(after) == len(before) == rate
    assert np.abs(after[:rate - held] - before[held:]).max() < 1e-3          # the same sound, earlier
    assert np.abs(after[-held:]).max() > 0.05                               # and its end is there
