"""Translucent box behind each caption word (`box` in captions.style / takes[].caption, capstyle.py,
2026-12-10): the outline did not fix white words over a light wall or a website (Cygana site,
Shiva Switch parte 2), and capcontrast.py suggested «a dark pill behind the line» that no field
could draw. The box is opt-in: without it the overlay and every frame stay as they were."""
import json
import subprocess

import pytest

import module_home
import capcontrast as cc
import capstyle
import overlay_folder
from test_caption_contrast import _img, _two_takes
from test_caption_fit import group, overlay_workspace, real_page
from test_caption_style import irisac_doc, load, measured


def test_box_resolves_to_inline_css_with_defaults(tmp_path):
    doc = irisac_doc()
    doc["captions"] = {**doc.get("captions", {}), "style": {"box": {}}}
    doc["takes"][0]["caption"] = {"box": {"color": "#102030", "opacity": 0.7, "padding": 12, "radius": 0}}
    doc["takes"][1]["caption"] = {"box": "none"}
    ed = load(tmp_path, doc)
    styles = capstyle.take_styles(ed)
    assert styles[ed.takes[0].id] == {"box": "background:rgba(16,32,48,0.7);padding:12px;border-radius:0px"}
    assert ed.takes[1].id not in styles                       # "none" turns the default off for the take
    assert styles[ed.takes[2].id] == {"box": "background:rgba(0,0,0,0.55);padding:8px;border-radius:12px"}


@pytest.mark.parametrize("box, match", [
    ("pill", r"\.box must"),
    ({"colour": "#000000"}, "unknown field"),
    ({"color": "#00000080"}, r"box\.color"),
    ({"color": "black"}, r"box\.color"),
    ({"opacity": 0}, r"box\.opacity"),
    ({"opacity": 1.2}, r"box\.opacity"),
    ({"opacity": True}, r"box\.opacity"),
    ({"padding": 1081}, r"box\.padding"),
    ({"radius": -1}, r"box\.radius"),
])
def test_invalid_boxes_are_rejected(tmp_path, box, match):
    doc = irisac_doc()
    doc["takes"][0]["caption"] = {"box": box}
    with pytest.raises(ValueError, match=match):
        load(tmp_path, doc)


def test_hide_does_not_take_a_box(tmp_path):
    doc = irisac_doc()
    doc["takes"][0]["caption"] = {"hide": True, "box": {}}
    with pytest.raises(ValueError, match="box"):
        load(tmp_path, doc)


def _sigs(root, caps):
    out = root / "sigs.json"
    subprocess.run(["node", str(module_home.MODULE_DIR / "renderer" / "frames.js"), str(root / "work" / "overlay" / "overlay.html"),
                    str(root / "ov"), "--fps", "30", "--frames", "90", "--probe-only", "--sigs", str(out)],
                   check=True, capture_output=True)
    return json.loads(out.read_text(encoding="utf-8"))["sigs"]


@real_page
def test_the_box_is_drawn_per_word_and_only_in_its_group(tmp_path):
    sigs, widths = {}, {}
    for name, s in (("box", {"box": capstyle.box_css({"padding": 20})}), ("plain", None)):
        caps = [group(["Um", "dois"], t0=0.5, k=[1]), group(["Três"], t0=2.0)]
        root = tmp_path / name
        root.mkdir()
        ed, work = overlay_workspace(root, caps)
        overlay_folder.stage_overlay(ed, work)
        if s:
            caps[0]["s"] = s
        module_home.write_js(work / "overlay" / "captions.js", "CAPS", caps)
        sigs[name] = _sigs(root, caps)
        _, (b0, _b1) = measured(root, work)
        widths[name] = b0[2] - b0[0]
    assert sigs["box"]["20"] != sigs["plain"]["20"]          # the boxed group
    assert [f for f in range(50, 90) if sigs["box"][str(f)] != sigs["plain"][str(f)]] == []
    assert widths["box"] >= widths["plain"] + 2 * 20 - 2      # padding of the plain word (the pill keeps its own)


def test_box_page_markup_only_with_the_field():
    eng = (module_home.MODULE_DIR / "template" / "engine.js").read_text(encoding="utf-8")
    assert "g.s && g.s.box !== undefined ? '\" style=\"' + g.s.box : ''" in eng


# ------------------------------------------------------------------ capcontrast

def test_the_last_suggestion_is_the_box(tmp_path):
    s = cc.suggestion({"outline": "1.5px #000000D9"}, None)
    assert "\"box\"" in s and "takes[].caption" in s
    assert "\"box\"" in cc.suggestion({"outline": "1.5px #000000D9"}, 640)
    assert "\"outline\"" in cc.suggestion({}, None)            # without an outline, the outline comes first


def test_a_take_with_a_box_is_measured_but_not_flagged(tmp_path):
    ed, rects, a1, a2 = _two_takes(tmp_path, style={"box": {}})
    r = cc.check(ed, tmp_path, rects, ["reels"], decode=lambda v, groups, fps: {f: _img(240) for g in groups for f in g})
    assert [(g["issue"], g.get("box")) for g in r["groups"]] == [(None, True), (None, True)]
    assert r["lines"] == []
