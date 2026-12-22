"""The recording sheet: what it says for the pilot and that its light table follows the
builder's presets."""
from pathlib import Path

from scene3d import sheet
from scene3d.sheet import __main__ as cli
from scene3d.validate.document import validate_file

from .conftest import FIXTURES, ROOT

PILOT = ROOT / "scene3d" / "pilots" / "pixel-escritorio" / "scene.json"


def test_pilot_sheet(tmp_path):
    res = validate_file(PILOT)
    assert res.valid, [i.line() for i in res.issues]
    s = sheet.build_sheet(res.resolved, provisional=True)
    assert [t["take"] for t in s["takes"]] == ["R1"]
    t = s["takes"][0]
    assert t["camera"]["height"] == 1.35 and t["camera"]["focal"] == 26
    assert "1x do iPhone" in t["camera"]["lens"]
    assert t["keyLight"]["preset"] == "teto-fluorescente" and t["keyLight"]["kelvin"] > 5000
    assert t["seconds"] == 11.0 and t["line"].startswith("Segunda-feira")
    assert 0 < t["framing"]["topV"] < t["framing"]["feetV"] <= 1920
    md, html = sheet.to_markdown(s), sheet.to_html(s)
    for text in (md, html):
        assert "tripé" in text and "Parede lisa" in text and "provisório" in text
    assert "http" not in html               # no external resources, no web fonts
    assert cli.main([str(PILOT), "--out", str(tmp_path), "--provisorio"]) == 0
    assert {p.name for p in tmp_path.iterdir()} == {"scene-ficha.html", "scene-ficha.md", "scene-ficha.json"}


def test_default_light_spots_follow_the_builder():
    """lights.py needs bpy, so the sheet mirrors the presets' default spots: pin them to its source."""
    src = (ROOT / "scene3d" / "builder" / "lights.py").read_text(encoding="utf-8")
    for needle in ("h - 0.06", "h - 0.65", "1.1", "-w / 2 + 0.05", "min(1.6, h - 0.7)"):
        assert needle in src, needle
    assert sheet.default_light_at("teto-fluorescente", (3.6, 3.4, 2.8)) == (0.0, 2.8 - 0.06, -1.7)


def test_direction_words():
    assert sheet.direction_words((0, 2.7, -1.5), (0.1, 0, -1.5))["text"].startswith("logo acima")
    d = sheet.direction_words((2.0, 2.0, 0.0), (0, 0, -1.5))
    assert "à frente" in d["text"] and "à direita" in d["text"]
    assert sheet.kelvin_words(3000).startswith("quente") and sheet.lens_words(52).startswith("52 mm")


def test_moving_camera_has_no_phone_numbers(context):
    res = validate_file(FIXTURES / "documents" / "valid" / "pilot-layer.json", edit=context["edit"],
                        library=context["library"])
    s = sheet.build_sheet(res.resolved)
    assert s["takes"][0]["camera"]["height"] == 1.35


def test_a_front_counter_asks_for_a_covered_table(context):
    from .test_front import COUNTER, _doc
    from scene3d.validate.document import validate_document
    res = validate_document(_doc(COUNTER), edit=context["edit"], library=context["library"])
    s = sheet.build_sheet(res.resolved)
    assert s["takes"][0]["front"][0]["top"] == 0.97
    md = sheet.to_markdown(s)
    assert "0,98 m a 0,99 m do chão" in md and "Móvel na frente da pessoa (balcao)" in md
    plain = sheet.build_sheet(validate_document(_doc(), edit=context["edit"], library=context["library"]).resolved)
    assert "Móvel na frente" not in sheet.to_markdown(plain)
