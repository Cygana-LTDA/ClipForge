"""`props[].front` and the occlusion mask (scene3d/validate/front.py, scene3d/render/masks.py;
docs/index.html#cenario-3d-frente). The mask Blender draws is judged in test_e2e_front.py."""
import copy
import shutil

import numpy as np
import pytest

from scene3d.lint.geometry import lint_scene
from scene3d.render import masks, pipeline
from scene3d.validate import front
from scene3d.validate.document import validate_document
from scene3d.validate.resolve import take_hash

from .conftest import FIXTURES, load_json
from .test_render import _fake, _req, _sessions, assets  # noqa: F401  (fixture)

PILOT = FIXTURES / "documents" / "valid" / "pilot-layer.json"
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no PATH")


def _doc(*props, **room):
    doc = load_json(PILOT)
    r = doc["rooms"][0]
    r["cast"][0]["mark"] = [0.0, 0.0, -1.9]
    r["props"] = [p for p in r.get("props", []) if "parent" not in p][:1] + list(props)
    r.update(room)
    return doc


COUNTER = {"id": "balcao", "procedural": "balcao", "at": [0, 0, -1.2], "dims": [1.6, 0.5, 0.97], "front": True}


def _validate(doc, context):
    return validate_document(doc, edit=context["edit"], library=context["library"])


def _errors(doc, context):
    return [(i.code, i.path.rsplit("/", 1)[-1]) for i in _validate(doc, context).issues if i.severity == "error"]


def test_a_counter_in_front_is_valid_and_enters_the_hash(context):
    res = _validate(_doc(COUNTER), context)
    assert res.valid, [i.line() for i in res.issues]
    assert front.front_props(res.resolved.rooms[0].data) == {"balcao": True}
    plain = _validate(_doc({k: v for k, v in COUNTER.items() if k != "front"}), context).resolved
    assert take_hash(res.resolved, res.resolved.rooms[0], context["words"]) != take_hash(plain, plain.rooms[0], context["words"])


def test_what_hangs_on_the_counter_covers_her_too(context):
    box = {"id": "caixa", "procedural": "caixa", "parent": "balcao", "at": [0.4, 0.97, 0]}
    paper = {"id": "papel", "procedural": "caixa", "parent": "balcao", "at": [-0.4, 0.97, 0], "front": False}
    lone = {"id": "outra", "procedural": "caixa", "at": [0.9, 0, -2.6]}
    res = _validate(_doc(COUNTER, box, paper, lone), context)
    assert res.valid, [i.line() for i in res.issues]
    assert front.front_props(res.resolved.rooms[0].data) == {"balcao": True, "caixa": False}


@pytest.mark.parametrize("change, code", [
    ({"procedural": "bancada"}, "prop.front_not_solid"),
    ({"front": "sim"}, "type.invalid"),
    ({"at": [0, 0, -1.7]}, "prop.front_behind_person"),
])
def test_refused_props(context, change, code):
    assert _errors(_doc({**COUNTER, **change}), context) == [(code, "front")]


def test_refused_catalog_model_child_and_room(context):
    model = next(a.id for a in context["library"].assets.values() if a.kind == "model" and a.license_accepted)
    assert _errors(_doc({"id": "m", "asset": model, "at": [0, 0, -1.0], "front": True}), context) == [
        ("prop.front_not_solid", "front")]
    base = {k: v for k, v in COUNTER.items() if k != "front"}
    child = {"id": "caixa", "procedural": "caixa", "parent": "balcao", "at": [0, 0.97, 0], "front": True}
    assert _errors(_doc(base, child), context) == [("prop.front_parent", "front")]
    assert _errors(_doc(COUNTER, cast=[]), context) == [("prop.front_without_person", "front")]
    orbit = _doc(COUNTER)
    orbit["camera"].update(rig="orbit", pivot=-1.9)
    assert _errors(orbit, context) == [("prop.front_needs_static", "front")]
    push = {**{k: v for k, v in orbit["camera"].items() if k not in ("pivot", "angle")}, "rig": "push-in", "travel": 0.3}
    assert _errors({**orbit, "camera": push}, context) == [("prop.front_needs_static", "front")]


def test_the_strip_of_the_top_is_a_warning(context):
    def strip(height, depth=0.5):
        doc = _doc({**COUNTER, "dims": [1.6, depth, 0.97]})
        doc["camera"]["height"] = height
        scene = _validate(doc, context).resolved
        px = front.top_strip(scene, scene.rooms[0])[0][2]
        return px, "person.top_strip" in {f.code for f in lint_scene(scene, context["words"]).findings}
    deep, warned = strip(height=1.6, depth=0.9)
    low, quiet = strip(height=1.05)
    assert deep > 40 and warned and 0 < low < 40 and not quiet
    assert strip(height=0.9)[0] == 0.0, "abaixo do tampo não há faixa"


def _write(tmp_path, doc):
    import json
    folder = tmp_path / "docs"
    folder.mkdir(exist_ok=True)
    doc = copy.deepcopy(doc)
    doc["timing"]["edit"] = "edit.json"                 # the contract takes no absolute path
    shutil.copyfile(FIXTURES / "edit" / "edit.json", folder / "edit.json")
    path = folder / "cena.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _render(assets, tmp_path, doc, profile, blender, **kw):  # noqa: F811
    return pipeline.render(_req(assets, tmp_path, profile, document=_write(tmp_path, doc),
                                edit=FIXTURES / "edit" / "edit.json", **kw), blender)


@needs_ffmpeg
def test_the_render_writes_the_mask_once_per_take(tmp_path, assets, monkeypatch):  # noqa: F811
    count = tmp_path / "count.txt"
    blender = _fake(monkeypatch, count=count)
    doc = _doc(COUNTER)
    first = _render(assets, tmp_path, doc, "N3", blender, frames=[0])
    mask = first["masks"][0]
    assert len(first["masks"]) == 1 and not mask["cached"] and mask["share"] == pytest.approx(1 / 3, abs=0.01)
    assert mask["file"].endswith(f"cena-N3-mascara-{mask['room']}.png")
    a = masks.read(mask["file"])
    assert a.shape == (1920, 1080) and a[1279].max() == 0.0 and a[1280].min() == 1.0
    assert masks.read(mask["file"], (360, 640)).shape == (640, 360)
    assert _sessions(count) == 2, "uma sessão da máscara, outra da sala"
    again = _render(assets, tmp_path, doc, "N3", blender, frames=[0, 1])
    assert again["masks"][0]["cached"] and again["masks"][0]["sha256"] == mask["sha256"] and _sessions(count) == 3
    assert "masks" not in _render(assets, tmp_path, doc, "N1", blender, frames=[0]), "o rascunho não tem máscara"
    assert "masks" not in _render(assets, tmp_path, doc, "N3", blender, frames=[0], clean_plate=True)
    assert "masks" not in _render(assets, tmp_path, _doc(), "N3", blender, frames=[0]), "sem front nada muda"


@needs_ffmpeg
def test_an_empty_mask_stops_the_render(tmp_path, assets, monkeypatch):  # noqa: F811
    with pytest.raises(pipeline.RenderError) as e:
        _render(assets, tmp_path, _doc(COUNTER), "N3", _fake(monkeypatch, "empty-mask"), frames=[0])
    assert e.value.code == "mask.empty"
    assert not list((tmp_path / "out").glob("*mascara*"))


def test_the_key_follows_the_take_hash():
    assert masks.key("a" * 64) != masks.key("b" * 64)


def test_the_room_comes_back_over_the_person():
    from scene3d.person import composite
    room = np.full((4, 4, 3), 100, np.uint8)
    person = np.full((4, 4, 3), 200, np.uint8)
    mask = np.zeros((4, 4), np.float32)
    mask[2], mask[3] = 0.5, 1.0
    out = composite.behind(room, person, mask)
    assert out[0, 0, 0] == 200 and out[2, 0, 0] == 150 and out[3, 0, 0] == 100


def test_the_input_takes_masks_only_in_a_workbench_session():
    from scene3d.validate.render_input import validate_render_input
    data = load_json(FIXTURES / "render-input" / "valid" / "look-N3.json")
    room = data["rooms"][0]["id"]

    def errors(d):
        return [(i.code, i.path) for i in validate_render_input(d) if i.severity == "error"]
    unit = masks.session_input(data, [room])
    assert unit["masks"] == [room] and unit["profile"]["id"] == "N1" and errors(unit) == []
    assert errors({**data, "masks": [room]}) == [("value.invalid", "/masks")]
    assert errors({**unit, "masks": []}) == [("type.invalid", "/masks")]
    assert errors({**unit, "masks": ["outra"]}) == [("ref.room_unknown", "/masks/0")]
