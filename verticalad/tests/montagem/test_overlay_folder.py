"""The overlay stage: per-video colours, per-video scene injection and the problem colour of the kits."""
import json

import pytest

import adlib
import module_home
import overlay_folder
from media import media_tools
from test_build_compose import pytestmark  # noqa: F401 (needs FFmpeg)

# ------------------------------------------------------------------ colours (item 8)

KIT = {"accent": "#E4007C", "problem": "#25D366", "bg": "#0A0A0A"}


def test_color_overrides_replace_kit_values_and_rgb_variables():
    c = overlay_folder.apply_color_overrides(KIT, {"problem": "#F2A93B"})
    assert c == {**KIT, "problem": "#F2A93B"} and KIT["problem"] == "#25D366"
    css = overlay_folder.brand_css(c, "Font.ttf")
    assert "--problem:#F2A93B;--problemRgb:242,169,59;" in css
    assert "--accent:#E4007C;--accentRgb:228,0,124;" in css
    assert overlay_folder.brand_css(overlay_folder.apply_color_overrides(KIT, None), "Font.ttf") == overlay_folder.brand_css(KIT, "Font.ttf")


def test_a_colour_the_kit_lacks_is_accepted_and_named(monkeypatch):
    said = []
    monkeypatch.setattr(media_tools, "log", said.append)
    assert overlay_folder.apply_color_overrides(KIT, {"mint": "#9FE8C7"}) == {**KIT, "mint": "#9FE8C7"}
    assert len(said) == 1 and "mint" in said[0]
    overlay_folder.apply_color_overrides(KIT, {"problem": "#F2A93B"})
    assert len(said) == 1
    for key in ("font", "accentRgb", "a b", "1a", ""):
        with pytest.raises(ValueError, match="cannot name a colour"):
            adlib.validate_optional_fields({"colors": {key: "#F2A93B"}})


def _edit(tmp_path, **extra):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 1, "brand": "pixel", "fps": 30, "intro": {"seconds": 1},
         "takes": [{"id": "R1", "start": 0, "end": 1}], "endCard": {"seconds": 1},
         "overlay": {"timeline": "timeline.js"}, **extra}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


@pytest.mark.parametrize("extra", [
    {"colors": ["#FFFFFF"]},
    {"colors": {"problem": "F2A93B"}},
    {"colors": {"problem": "#F2A93"}},
    {"colors": {"problem": 123}},
    {"overlay": {"timeline": "timeline.js", "html": ""}},
    {"overlay": {"timeline": "timeline.js", "css": 5}},
    {"overlay": "timeline.js"},
])
def test_load_edit_rejects_invalid_optional_fields(tmp_path, extra):
    with pytest.raises(ValueError):
        adlib.load_edit(_edit(tmp_path, **extra))


def test_load_edit_accepts_optional_fields_and_plain_v1(tmp_path):
    ed = adlib.load_edit(_edit(tmp_path, colors={"problem": "#f2a93b"},
                               overlay={"timeline": "timeline.js", "html": "scene.html", "css": "scene.css"}))
    assert ed.data["colors"] == {"problem": "#f2a93b"}
    example = module_home.MODULE_DIR.parent / "skills" / "clipforge-vertical-ad" / "examples" / "irisac-003" / "edit.json"
    if example.is_file():
        assert adlib.load_edit(example).total_frames > 0


# ------------------------------------------------------------------ template / scene (item 3)

def test_inject_scene():
    page = ("<html><head><!-- build.py replaces the <!--SCENE--> marker -->\n"
            "<link rel=\"stylesheet\" href=\"brand.css\"></head><body>\n  <!--SCENE-->\n</body></html>")
    out = overlay_folder.inject_scene(page, "<div id=x></div>", True)
    assert "<body>\n<div id=x></div>\n</body>" in out
    assert "replaces the <!--SCENE--> marker -->" in out          # the doc comment is not touched
    assert out.count("<div id=x>") == 1
    assert out.index("brand.css") < out.index('href="scene.css"') < out.index("</head>")
    assert overlay_folder.inject_scene(page, None, False) == page
    assert overlay_folder.inject_scene("<head></head>no marker", "<p>", False) == "<head></head>no marker"
    with pytest.raises(ValueError):
        overlay_folder.inject_scene("<body></body>", None, True)


def _overlay_workspace(tmp_path, overlay):
    work = tmp_path / "work"; work.mkdir()
    for f in ("timing.js", "captions.js"):
        (work / f).write_text("window.X = {};\n", encoding="utf-8")
    (tmp_path / "timeline.js").write_text("// timeline\n", encoding="utf-8")
    ed = adlib.load_edit(_edit(tmp_path, brand="irisac", overlay=overlay, colors={"problem": "#F2A93B"}))
    overlay_folder.stage_overlay(ed, work)
    return work / "overlay"


def test_stage_overlay_copies_whole_template_and_scene(tmp_path):
    (tmp_path / "scene.html").write_text("<div id=sceneRoot></div>", encoding="utf-8")
    (tmp_path / "scene.css").write_text("#sceneRoot{color:red}", encoding="utf-8")
    ov = _overlay_workspace(tmp_path, {"timeline": "timeline.js", "html": "scene.html", "css": "scene.css"})
    tpl = module_home.MODULE_DIR / "template"
    for f in tpl.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            assert (ov / f.relative_to(tpl)).is_file(), f"template file {f.relative_to(tpl)} not copied"
    assert (ov / "scene.html").read_text(encoding="utf-8") == "<div id=sceneRoot></div>"
    assert (ov / "scene.css").is_file()
    page = (ov / "overlay.html").read_text(encoding="utf-8")
    assert '<link rel="stylesheet" href="scene.css">' in page
    if overlay_folder.SCENE_MARKER_LINE.search((tpl / "overlay.html").read_text(encoding="utf-8")):
        assert page.count("<div id=sceneRoot></div>") == 1 and not overlay_folder.SCENE_MARKER_LINE.search(page)
    assert "--problem:#F2A93B;--problemRgb:242,169,59;" in (ov / "brand.css").read_text(encoding="utf-8")


def test_stage_overlay_without_scene_keeps_template_page(tmp_path):
    ov = _overlay_workspace(tmp_path, {"timeline": "timeline.js"})
    assert (ov / "overlay.html").read_bytes() == (module_home.MODULE_DIR / "template" / "overlay.html").read_bytes()
    assert not (ov / "scene.html").exists()


def test_stage_overlay_missing_scene_file_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        _overlay_workspace(tmp_path, {"timeline": "timeline.js", "html": "missing.html"})


# ------------------------------------------------------------------ problem colour (2026-12-02)

def _kit(name):
    return json.loads((module_home.BRANDS_DIR / name / "brand.json").read_text(encoding="utf-8"))


def _rgb_lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _contrast(a, b):
    la, lb = sorted((_rgb_lum(a), _rgb_lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.mark.parametrize("name", ["shiva-labs", "atomx", "pixel", "cygana"])
def test_problem_colour_is_the_manual_pink_with_readable_ink(name):
    # the user rejected the orange problem colour (an orange pill with dark text recalls another brand)
    c = _kit(name)["colors"]
    assert c["problem"].upper() == "#EB7B88" == c["accentHi"].upper()            # Rosa Destaque (manual)
    r, g, b = (int(c["problem"][i:i + 2], 16) for i in (1, 3, 5))
    assert not (r > 200 and 100 <= g <= 190 and b < 80)                         # not orange/amber
    assert _contrast(c["problem"], c["problemInk"]) >= 4.5 > _contrast(c["problem"], "#FFFFFF")
    css = overlay_folder.brand_css(c, "Exo 2")
    assert "--problemInk:#0A0A0A;" in css


def test_problem_ink_is_optional_and_the_template_falls_back_to_white():
    tpl = module_home.MODULE_DIR / "template"
    assert ".pill.g{background:var(--problem);color:var(--problemInk,#fff)}" in (tpl / "overlay.html").read_text(encoding="utf-8")
    assert "var(--problemInk,#fff)" in (tpl / "scenes" / "checklist.js").read_text(encoding="utf-8")
    css = overlay_folder.brand_css({k: v for k, v in _kit("atomx")["colors"].items() if k != "problemInk"}, "Exo 2")
    assert "--problemInk" not in css                                            # a kit without ink keeps white text


def test_kits_use_only_manual_swatches():
    # 2026-12-21: every kit colour comes from the brand manuals 2027 (no derived reds or pinks, no blue or green)
    eco = {"#BE1622", "#AC151F", "#EB7B88", "#0A0A0A"}
    for name in ("atomx", "cygana", "pixel", "shiva-labs"):
        c = _kit(name)["colors"]
        assert {v.upper() for v in c.values()} <= eco and c["accentDeep"].upper() == "#AC151F"
    c = _kit("irisac")["colors"]
    assert {v.upper() for v in c.values()} <= {"#DA4A61", "#C63651", "#F07A8D", "#FF8FA3", "#0A0A0A"}
    assert c["problem"].upper() == "#F07A8D" and _contrast(c["problem"], c["problemInk"]) >= 4.5
