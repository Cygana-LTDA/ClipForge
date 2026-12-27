"""A starting point of the video's own for `grade`, written in edit.json or in the brand kit (ad_grade.validate_grade_start)."""
import json
import subprocess
from pathlib import Path

import pytest

import ad_grade
import adlib
import module_home

CASES = json.loads((Path(__file__).parents[1] / "fixtures" / "overlay" / "grade.json").read_text(encoding="utf-8"))["cases"]
ESTUDIO = {"gamma": 0.9, "highlights": [0.03, 0, -0.02]}
# "lotus-dark" (ad_grade.GRADES) written as an own start, but for the vignette, whose angle has other decimals
LOTUS = {"contrast": 1.12, "saturation": 1.12, "gamma": 0.92, "brightness": -0.02, "shadows": [-0.04, 0, 0.05],
         "midtones": [0.03, -0.01, -0.03], "highlights": [0.04, 0, -0.03], "curve": [[0, 0], [0.25, 0.2], [0.6, 0.6], [1, 0.97]]}


@pytest.fixture(autouse=True)
def kit(tmp_path, monkeypatch):
    (tmp_path / "marca").mkdir()
    (tmp_path / "marca" / "brand.json").write_text(json.dumps({"grades": {"estudio": ESTUDIO, "torta": {"gamma": 0}}}), encoding="utf-8")
    monkeypatch.setattr(module_home, "BRANDS_DIR", tmp_path)


def filters(grade, brand="marca"):
    doc = adlib.apply_defaults({"brand": brand, "grade": grade})
    adlib.validate_optional_fields(doc)
    return ad_grade.grade_filter(doc["grade"])


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_the_two_readers_take_the_same_grades(case):
    if case["valid"]:
        assert filters(case["value"])
    else:
        with pytest.raises(ValueError, match="grade"):
            filters(case["value"])


def test_a_grade_of_the_kit_is_the_same_as_writing_it_in_the_video():
    asked = {"exposure": 0.2}
    assert filters({"preset": "kit:estudio", **asked}) == filters({"preset": ESTUDIO, **asked}) == \
        "eq=gamma=0.9,colorbalance=rh=0.03:bh=-0.02,exposure=exposure=0.2"
    assert filters({"preset": {}}) == "null"
    for grade, brand, why in (("kit:noite", "marca", "has no such grade; it has estudio"), ("kit:estudio", "outra", "not found"),
                              ("kit:estudio", "../marca", "no such grade"), ("kit:torta", "marca", r"grades\.torta\.gamma")):
        with pytest.raises(ValueError, match=why):
            filters(grade, brand)


def test_what_the_factory_preset_does_can_be_written_and_gives_the_same_pixels():
    def pixels(f):
        return subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180", "-frames:v", "1", "-vf",
                               f"format=yuv420p,{f}", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    factory = ad_grade.GRADES["lotus-dark"].removesuffix(",vignette=PI/4.2")
    assert pixels(filters({"preset": LOTUS})) == pixels(factory) != pixels("null")
