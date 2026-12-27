"""Caption options drawn on the video's own frame (caption_options.py): the user chooses among real looks."""
import json

import pytest

import module_home
import caption_options as co
import overlay_folder
from test_caption_fit import group, overlay_workspace, real_page

KITS = {p.parent.name: json.loads(p.read_text(encoding="utf-8"))["colors"] for p in module_home.BRANDS_DIR.glob("*/brand.json")}


@pytest.mark.parametrize("brand", KITS)
def test_every_look_is_a_valid_field_with_the_colours_of_every_kit(brand):
    looks = co.load_looks(co.LOOKS, KITS[brand])
    assert "@" not in json.dumps([x["captions"] for x in looks])
    # different for real: no two looks ask for the same thing
    assert len({json.dumps(x["captions"], sort_keys=True) for x in looks}) == len(looks) >= 4


def test_the_kit_answers_the_colours_and_a_missing_key_is_named():
    assert co.with_kit({"a": ["x"], "b": {"c": "@accent"}, "d": "@none|#FFFFFF"}, {"accent": "#112233"}) == \
        {"a": ["x"], "b": {"c": "#112233"}, "d": "#FFFFFF"}
    with pytest.raises(ValueError, match="'none'"):
        co.with_kit("@none", {})


def test_the_words_are_grouped_again_for_each_look():
    words = [("um", 1.0, False), ("dois", 1.2, False), ("três", 1.4, True), ("quatro", 1.6, False), ("cinco", 1.8, False)]
    shown = lambda n, t: [w[0] for w in co.regroup(words, n, t, "p")["w"]]
    assert shown(1, 1.45) == ["três"] and shown(3, 1.45) == ["um", "dois", "três"]
    assert shown(2, 1.9) == ["quatro", "cinco"]                       # the last group is kept full
    assert shown(12, 1.0) == [w[0] for w in words]
    assert co.regroup(words, 3, 1.45, "g")["k"] == [2] and co.default_moment(words) == pytest.approx(1.6)


@real_page
def test_the_sheet_and_the_fields_are_written_without_touching_the_overlay(tmp_path, capsys):
    ed, work = overlay_workspace(tmp_path, [group(["Um", "dois", "três"], t0=0.5, k=[1])])
    overlay_folder.stage_overlay(ed, work)
    looks = tmp_path / "looks.json"
    looks.write_text(json.dumps({"looks": [{"id": "a", "name": "Esquerda", "captions": {"maxWords": 2, "style": {"align": "left", "color": "@accentLight"}}}]}), encoding="utf-8")
    before = (work / "overlay" / "captions.js").read_bytes()
    assert co.main([str(ed.path), "--work", str(work), "--looks", str(looks)]) == 0
    assert (work / "review" / "legendas.png").stat().st_size > 1000 and (work / "overlay" / "captions.js").read_bytes() == before
    fields = json.loads((work / "review" / "legendas.json").read_text(encoding="utf-8"))["looks"][0]["captions"]["style"]
    assert fields["color"].startswith("#") and '"align": "left"' in capsys.readouterr().out
    assert [p.name for p in (work / "review").iterdir() if p.is_dir()] == []
