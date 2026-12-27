"""The rest of the caption's look (2026-12-23): colour, weight, capitals, alignment, entrance and keyword. Two videos
with very different requests came out with the same caption because the template had only one."""
import json
from pathlib import Path

import pytest

import module_home
import capcontrast as cc
import capstyle
import overlay_folder
from test_caption_contrast import _img, _two_takes
from test_caption_fit import group, overlay_workspace, real_page
from test_caption_style import irisac_doc, load, measured


def test_the_look_resolves_per_take(tmp_path):
    doc = irisac_doc()
    doc["captions"] = {**doc.get("captions", {}), "style": {"color": "#FFE100", "weight": 600, "case": "upper", "enter": "group",
                                                             "keyword": {"look": "text", "color": "#00E5FF"}}}
    doc["takes"][0]["caption"] = {"align": "left", "keyword": {"look": "pill", "color": "#FFE100", "ink": "#101010", "radius": 0}}
    doc["takes"][1]["caption"] = {"x": 600, "case": "none"}
    ed = load(tmp_path, doc)
    s = capstyle.take_styles(ed)
    a, b, c = (s[k.id] for k in ed.takes[:3])
    assert c == {"color": "#FFE100", "weight": 600, "case": "upper", "enter": "group", "kw": "color:#00E5FF", "kwText": True}
    assert a == {**{k: c[k] for k in ("color", "weight", "case", "enter")}, "align": "left", "x": 120,
                 "kw": "background:#FFE100;box-shadow:none;color:#101010;border-radius:0px"}
    assert (b["align"], b["x"], b["case"]) == ("center", 600, "none")
    assert capstyle.resolve({"align": "right"}, None) == {"align": "right", "x": 780}
    assert capstyle.resolve({"keyword": {"look": "pill"}}, None) == {}                  # the kit's pill


def test_what_only_hurts_the_reading_is_a_note_with_its_takes(tmp_path):
    doc = irisac_doc()
    ids = [t["id"] for t in doc["takes"][:2]]
    doc["captions"] = {**doc.get("captions", {}), "style": {"size": 64, "outline": {"width": 4}, "shadow": "strong", "box": {"padding": 8}}}
    assert capstyle.reading_notes(load(tmp_path, doc)) == []
    for t in doc["takes"][:2]:
        t["caption"] = {"size": 180, "outline": {"width": 20}}
    size, outline = capstyle.reading_notes(load(tmp_path, doc))
    assert "180px" in size and size.endswith(", ".join(ids)) and "20px" in outline


LOOKS = json.loads((Path(__file__).parents[1] / "fixtures" / "captions" / "edit-looks.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", LOOKS, ids=lambda c: c["name"])
def test_the_shared_cases_of_the_look(case):
    if "error" not in case:
        capstyle.validate_style(case["style"], "captions.style")
        return
    with pytest.raises(ValueError, match=case["error"]):
        capstyle.validate_style(case["style"], "captions.style")


@real_page
def test_left_and_right_captions_keep_their_edge_whatever_the_width(tmp_path):
    def edges(name, s):
        caps = [group(["Um"], t0=0.5), group(["Uma", "legenda", "maior"], t0=2.0)]
        root = tmp_path / name
        root.mkdir()
        ed, work = overlay_workspace(root, caps)
        overlay_folder.stage_overlay(ed, work)
        module_home.write_js(work / "overlay" / "captions.js", "CAPS", [{**g, "s": s} for g in caps])
        return measured(root, work)[1]
    short, long = edges("left", {"align": "left", "x": 120, "enter": "cut"})
    assert abs(short[0] - long[0]) <= 3 and 110 <= short[0] <= 150 and long[2] > short[2] + 100
    short, long = edges("right", {"align": "right", "x": 780, "enter": "group"})
    assert abs(short[2] - long[2]) <= 3 and 750 <= short[2] <= 790


# ------------------------------------------------------------------ contrast with a colour of its own

def _check(tmp_path, style, luma):
    ed, rects, *_ = _two_takes(tmp_path, style=style)
    return cc.check(ed, tmp_path, rects, ["reels"], decode=lambda v, groups, fps: {f: _img(luma) for g in groups for f in g})


@pytest.mark.parametrize("style, luma, expected", [
    ({"color": "#101010"}, 240, None),                                     # dark words on a white wall read well
    ({"color": "#101010"}, 20, "escuro"),
    ({"color": "#FFE100"}, 240, "claro"),
    ({"color": "#FFE100"}, 20, None),
    ({"keyword": {"look": "text", "color": "#202020"}}, 20, "escuro"),     # the keyword alone disappears
    ({"color": "#101010", "box": {"color": "#000000", "opacity": 0.9}}, 240, "caixa"),
    ({"color": "#101010", "box": {"color": "#FFFFFF", "opacity": 0.9}}, 20, None),
])
def test_the_background_is_measured_with_the_colour_of_the_words(tmp_path, style, luma, expected):
    r = _check(tmp_path, style, luma)
    assert {g["issue"] for g in r["groups"]} == {expected} and bool(r["lines"]) == (expected is not None)


def test_a_pill_that_hides_its_word_is_reported(tmp_path):
    bad = {"keyword": {"look": "pill", "color": "#FFE100"}}                # white ink on yellow
    lines = _check(tmp_path, bad, 20)["lines"]
    assert len(lines) == 2 and "keyword.ink" in lines[0]
    assert _check(tmp_path, {"keyword": {**bad["keyword"], "ink": "#101010"}}, 20)["lines"] == []
