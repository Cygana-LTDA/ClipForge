"""mix.voiceSync: the voice filters hold the sound back 30 ms, and the field gives them back (audio/tratar/voz.py, audio/tests/test_voz_limpa.py)."""
import json
from pathlib import Path

import pytest

import adlib

CASES = json.loads((Path(__file__).parents[1] / "fixtures" / "overlay" / "mix-voice.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_the_two_readers_take_the_same_mix(case):
    if case["valid"]:
        adlib.validate_optional_fields({"mix": case["value"]})
    else:
        with pytest.raises(ValueError, match="mix.voiceSync"):
            adlib.validate_optional_fields({"mix": case["value"]})
