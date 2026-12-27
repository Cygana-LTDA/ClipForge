"""Logo per video (2026-12-09, Shiva Switch part 2, improvement 5).

stage_overlay used to copy only logos.vertical of the kit, which for Shiva Labs is the light version,
while the rule since 07/12 is the all-red logo on a dark background: the red SVG had to be pasted into
scene.html. Now every logo of the kit reaches the overlay (logos/<key>.svg), the edit may choose the
template's logo (`"logo": "red"`) and the kit may declare the default on the template's dark
backgrounds (logos.onDark, "red" for Shiva Labs). Kits and edits without either render as before."""
import json

import pytest

import adlib
import module_home
import overlay_folder

BRANDS = module_home.BRANDS_DIR


def _overlay(tmp_path, brand, **extra):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 1, "fps": 30, "intro": {"seconds": 1}, "brand": brand,
         "takes": [{"id": "R1", "start": 0, "end": 1}], "endCard": {"seconds": 1},
         "overlay": {"timeline": "timeline.js"}, **extra}
    (tmp_path / "edit.json").write_text(json.dumps(d), encoding="utf-8")
    (tmp_path / "timeline.js").write_text("// timeline\n", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    for f in ("timing.js", "captions.js"):
        (work / f).write_text("window.X = {};\n", encoding="utf-8")
    ed = adlib.load_edit(tmp_path / "edit.json")
    overlay_folder.stage_overlay(ed, work)
    return work / "overlay"


def _brand_css(brand):
    kit = json.loads((BRANDS / brand / "brand.json").read_text(encoding="utf-8"))
    return overlay_folder.brand_css(kit["colors"], (BRANDS / brand / kit["font"]["file"]).name)


@pytest.mark.parametrize("brand", ["atomx", "cygana", "irisac", "pixel"])
def test_kits_without_on_dark_keep_the_logo_and_css_of_every_approved_video(tmp_path, brand):
    ov = _overlay(tmp_path, brand)
    kit = json.loads((BRANDS / brand / "brand.json").read_text(encoding="utf-8"))
    assert (ov / "logo-vertical.svg").read_bytes() == (BRANDS / brand / kit["logos"]["vertical"]).read_bytes()
    assert (ov / "logo-symbol.svg").read_bytes() == (BRANDS / brand / kit["logos"]["symbol"]).read_bytes()
    assert (ov / "brand.css").read_text(encoding="utf-8") == _brand_css(brand)          # no glow rules
    # every logo of the kit is in logos/<key>.svg for scene.html
    assert sorted(p.name for p in (ov / "logos").iterdir()) == sorted(f"{k}.svg" for k in kit["logos"])


def test_shiva_labs_shows_the_all_red_logo_on_dark_by_default(tmp_path):
    ov = _overlay(tmp_path, "shiva-labs")
    red = (BRANDS / "shiva-labs" / "logo-vertical-red.svg").read_bytes()
    assert (ov / "logo-vertical.svg").read_bytes() == red
    assert (ov / "logos" / "red.svg").read_bytes() == red
    assert sorted(p.name for p in (ov / "logos").iterdir()) == ["color.svg", "red.svg", "symbol.svg", "vertical.svg"]
    css = (ov / "brand.css").read_text(encoding="utf-8")
    assert css == _brand_css("shiva-labs") + overlay_folder.LOGO_VARIANT_CSS
    # the red glows move away from the red logo: dark halo on the flash, end glow lower
    assert "#logoFlash>div{background:radial-gradient(circle,rgba(var(--bgRgb)" in css and "at 50% 62%" in css


def test_the_edit_pins_the_light_logo_of_the_approved_shiva_videos(tmp_path):
    ov = _overlay(tmp_path, "shiva-labs", logo="vertical")
    assert (ov / "logo-vertical.svg").read_bytes() == (BRANDS / "shiva-labs" / "logo-vertical.svg").read_bytes()
    assert (ov / "brand.css").read_text(encoding="utf-8") == _brand_css("shiva-labs")


def test_the_edit_chooses_any_logo_of_the_kit(tmp_path):
    ov = _overlay(tmp_path, "pixel", logo="horizontalVermelha")
    assert (ov / "logo-vertical.svg").read_bytes() == (BRANDS / "pixel" / "logo-horizontal-vermelha.svg").read_bytes()
    assert (ov / "brand.css").read_text(encoding="utf-8").endswith(overlay_folder.LOGO_VARIANT_CSS)


def test_a_logo_the_kit_does_not_have_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="the irisac kit has the logos vertical, symbol"):
        _overlay(tmp_path, "irisac", logo="red")


def test_stale_logos_of_another_kit_are_removed(tmp_path):
    ov = _overlay(tmp_path, "shiva-labs")
    _overlay(tmp_path, "irisac")
    assert sorted(p.name for p in (ov / "logos").iterdir()) == ["symbol.svg", "vertical.svg"]


def test_kit_on_dark_must_name_a_logo(tmp_path):
    ed = adlib.load_edit(_edit_file(tmp_path))
    with pytest.raises(ValueError, match="logos.onDark 'vermelho'"):
        overlay_folder.overlay_logo_key(ed, {"vertical": "a.svg", "symbol": "b.svg", "onDark": "vermelho"})
    assert overlay_folder.overlay_logo_key(ed, {"vertical": "a.svg", "symbol": "b.svg"}) == "vertical"


def _edit_file(tmp_path, **extra):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 1, "fps": 30, "intro": {"seconds": 1}, "brand": "irisac",
         "takes": [{"id": "R1", "start": 0, "end": 1}], "endCard": {"seconds": 1},
         "overlay": {"timeline": "timeline.js"}, **extra}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


@pytest.mark.parametrize("logo", ["", "logo red", "1red", "onDark", 3, None, ["red"]])
def test_invalid_logo_values_are_rejected_at_load(tmp_path, logo):
    with pytest.raises(ValueError, match="edit.json logo"):
        adlib.load_edit(_edit_file(tmp_path, logo=logo))


def test_logo_is_accepted_in_v1(tmp_path):
    assert adlib.load_edit(_edit_file(tmp_path, logo="red")).data["logo"] == "red"
