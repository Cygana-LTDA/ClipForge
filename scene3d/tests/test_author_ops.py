"""Edits by id (scene3d/author/ops.py): verbs, cascade, the batch that is one revision, the listing and
the person's layer in the edit. Pure Python; nothing renders."""
import copy
import json
import shutil

import pytest

from scene3d import author
from scene3d.author import __main__ as cli
from scene3d.author import ops, revisions

from .conftest import ROOT, load_json

PILOT = ROOT / "scene3d" / "pilots" / "pixel-escritorio"


@pytest.fixture
def ws(tmp_path):
    """The pilot's room (a rack with its units and cables, two ceiling lights, events on both)."""
    (tmp_path / "cena").mkdir()
    shutil.copyfile(PILOT / "edit.json", tmp_path / "edit.json")
    data = load_json(PILOT / "scene.json")
    data["timing"]["edit"] = "../edit.json"
    revisions.write_revision(tmp_path / "cena" / "scene.json", data)
    return tmp_path


def _run(ws, *args) -> int:
    return cli.main([*args, "--document", str(ws / "cena" / "scene.json")])


def _room(ws) -> dict:
    return load_json(ws / "cena" / "scene.json")["rooms"][0]


def _prop(room, name):
    return next(p for p in room["props"] if ops.item_id(p) == name)


def test_add_move_and_remove_a_prop_give_back_the_same_room(ws):
    before = _room(ws)
    assert _run(ws, "prop", "add", "--room", "rack", "--id", "caixa2", "--procedural", "caixa-aberta",
                "--at", "[1.2, 0, -0.6]", "--rotation", "15") == 0
    assert _prop(_room(ws), "caixa2") == {"id": "caixa2", "procedural": "caixa-aberta", "at": [1.2, 0, -0.6], "rotation": 15.0}
    assert _run(ws, "prop", "move", "--room", "rack", "--id", "caixa2", "--by", "[-0.2, 0, 0.1]", "--rotation", "0") == 0
    assert _prop(_room(ws), "caixa2")["at"] == [1.0, 0, -0.5]
    assert _run(ws, "prop", "remove", "--room", "rack", "--id", "caixa2") == 0
    assert _room(ws) == before
    assert len(revisions.revisions(ws / "cena" / "scene.json")) == 3


def test_add_needs_a_new_explicit_id(ws, capsys):
    before = (ws / "cena" / "scene.json").read_bytes()
    assert _run(ws, "prop", "add", "--room", "rack", "--id", "rack", "--procedural", "caixa-aberta", "--at", "[0,0,-1]") == 2
    assert "já tem um objeto 'rack'" in capsys.readouterr().err
    with pytest.raises(author.AuthorError, match="diga o id"):
        author.apply_ops(load_json(ws / "cena" / "scene.json"), ws, [{"op": "add", "light": {"preset": "luz-de-tela"}}], room="rack")
    assert (ws / "cena" / "scene.json").read_bytes() == before


def test_remove_lists_what_else_would_go_and_cascade_takes_it_and_says_so(ws, capsys):
    room = _room(ws)
    hung = [p["id"] for p in room["props"] if p.get("parent") == "rack"]
    aimed = [e for e in room["events"] if e.get("target") == "rack"]
    assert hung and aimed
    assert _run(ws, "prop", "remove", "--room", "rack", "--id", "rack") == 2
    err = capsys.readouterr().err
    assert "--cascade" in err and "nada foi gravado" in err and all(f"o objeto {h}" in err for h in hung)
    assert _room(ws) == room
    assert _run(ws, "prop", "remove", "--room", "rack", "--id", "rack", "--cascade") == 0
    out = capsys.readouterr().out
    after = _room(ws)
    assert not {"rack", *hung} & {p["id"] for p in after["props"]}
    assert after["events"] == [e for e in room["events"] if e.get("target") != "rack"]
    # nothing leaves in silence: every item is in the difference, by its name
    for h in ["rack", *hung]:
        assert f"- /rooms/rack/props/{h}:" in out
    assert out.count("- /rooms/rack/events/") == len(aimed) and "~ /rooms/rack/events" not in out


def test_cascade_reaches_grandchildren():
    room = {"props": [{"id": "a", "asset": "x"}, {"id": "b", "asset": "x", "parent": "a"},
                      {"id": "c", "asset": "x", "parent": "b"}, {"id": "d", "asset": "x"}],
            "events": [{"at": 0.5, "do": "off", "target": "c"}]}
    assert ops.dependents(room, "prop", "a") == (["b", "c"], [0])
    out, notes = ops.apply_room_ops(room, [{"op": "remove", "prop": "a", "cascade": True}])
    assert out == {"props": [{"id": "d", "asset": "x"}]} and len(notes) == 3


def test_remove_a_light_takes_its_events(ws):
    assert _run(ws, "light", "remove", "--room", "rack", "--id", "teto-fluorescente") == 2    # has events, no cascade
    assert _run(ws, "light", "remove", "--room", "rack", "--id", "teto-fluorescente", "--cascade") == 0
    room = _room(ws)
    assert [ops.item_id(x) for x in room["lights"]] == ["teto-rack"]
    assert all(e["target"] != "teto-fluorescente" for e in room["events"])


def test_rename_carries_the_references_and_warns_about_procedurals(ws, capsys):
    before = _room(ws)
    assert _run(ws, "prop", "rename", "--room", "rack", "--id", "rack", "--to", "armario") == 0
    assert "nota: armario: equipamento por código" in capsys.readouterr().out
    room = _room(ws)
    names = {p["id"] for p in room["props"]}
    assert "armario" in names and "rack" not in names
    assert sum(p.get("parent") == "armario" for p in room["props"]) == sum(p.get("parent") == "rack" for p in before["props"])
    assert not any(e.get("target") == "rack" for e in room["events"]) and any(e.get("target") == "armario" for e in room["events"])
    # a catalog model has no seed, so no warning; a light without id gains one
    assert _run(ws, "prop", "rename", "--room", "rack", "--id", "estante", "--to", "prateleira") == 0
    assert "nota:" not in capsys.readouterr().out
    assert _run(ws, "light", "rename", "--room", "rack", "--id", "teto-fluorescente", "--to", "teto") == 0
    assert _room(ws)["lights"][0]["id"] == "teto" and any(e.get("target") == "teto" for e in _room(ws)["events"])


def test_event_remove_matches_by_word_and_refuses_ambiguity(ws, capsys):
    n = len(_room(ws)["events"])
    assert _run(ws, "event", "remove", "--room", "rack", "--do", "flicker") == 2
    assert "2 eventos casam" in capsys.readouterr().err
    assert _run(ws, "event", "remove", "--room", "rack", "--word", "esbarra", "--target", "rack") == 0
    assert _run(ws, "event", "remove", "--room", "rack", "--index", "0") == 0
    assert len(_room(ws)["events"]) == n - 2 and not any(e["do"] == "flicker" for e in _room(ws)["events"])


def test_a_batch_is_one_revision_validated_once_at_the_end(ws, capsys):
    batch = [{"op": "test", "path": "props/estante/at", "value": _prop(_room(ws), "estante")["at"]},
             {"op": "test", "path": "props/mesa", "exists": False},
             # invalid in between (the parent leaves before its replacement exists), valid at the end
             {"op": "remove", "prop": "rack", "cascade": True},
             {"op": "add", "prop": {"id": "rack", "procedural": "rack-19", "at": [0.75, 0, -2.5]}},
             {"op": "add", "event": {"do": "off", "target": "rack", "word": "para"}},
             {"op": "set", "path": "surfaces/floor", "value": "concrete_floor_worn_001"},
             {"op": "set", "global": True, "path": "camera/focal", "value": 28}]
    p = ws / "lote.ops.json"
    p.write_text(json.dumps(batch), encoding="utf-8")
    assert _run(ws, "apply", "--ops", str(p), "--room", "rack") == 0
    doc = load_json(ws / "cena" / "scene.json")
    assert doc["camera"]["focal"] == 28 and doc["rooms"][0]["surfaces"]["floor"] == "concrete_floor_worn_001"
    assert doc["rooms"][0]["events"][-1]["target"] == "rack" and "word" in doc["rooms"][0]["events"][-1]["at"]
    assert len(revisions.revisions(ws / "cena" / "scene.json")) == 1
    # the same batch again: the test refuses it and nothing is written
    capsys.readouterr()
    batch[0]["value"] = [9, 9, 9]
    p.write_text(json.dumps(batch), encoding="utf-8")
    assert _run(ws, "apply", "--ops", str(p), "--room", "rack") == 2
    assert "operação 0 (test)" in capsys.readouterr().err
    assert load_json(ws / "cena" / "scene.json") == doc


def test_a_batch_with_an_invalid_result_writes_nothing(ws):
    before = (ws / "cena" / "scene.json").read_bytes()
    p = ws / "lote.ops.json"
    p.write_text(json.dumps([{"op": "move", "prop": "estante", "by": [0.1, 0, 0]},
                             {"op": "move", "prop": "carrinho", "to": [9, 0, 0]}]), encoding="utf-8")
    assert _run(ws, "apply", "--ops", str(p), "--room", "rack") == 2
    assert (ws / "cena" / "scene.json").read_bytes() == before


@pytest.mark.parametrize("op, message", [
    ({"op": "duplicate", "prop": "a"}, "'op' é um de"),
    ({"op": "add", "prop": {"id": "z"}, "cascade": True}, "campo desconhecido cascade"),
    ({"op": "add", "event": {"do": "off", "palavra": "para"}}, "campo desconhecido palavra"),
    ({"op": "remove", "prop": "a", "light": "b"}, "só um"),
    ({"op": "remove", "prop": "nada"}, "não tem o objeto 'nada'"),
    ({"op": "move", "prop": "a"}, "'to', 'by' ou 'rotation'"),
    ({"op": "move", "prop": "a", "to": [0, 0, 0], "by": [0, 0, 0]}, "um dos dois"),
    ({"op": "move", "prop": "a", "to": [0, 0]}, r"\[x, y, z\]"),
    ({"op": "move", "light": "b", "rotation": 3}, "não tem rotação"),
    ({"op": "rename", "prop": "a", "to": "c"}, "já tem"),
    ({"op": "set", "path": "props/a/id", "value": "x"}, "use rename"),
    ({"op": "set", "path": "size"}, "falta 'value'"),
    ({"op": "set", "path": "props/zz/at", "value": 1}, "nenhum item"),
    ({"op": "test", "path": "size"}, "um dos dois"),
    ({"op": "test", "path": "size", "value": 1}, "test: size não existe"),
])
def test_operations_are_closed_and_say_what_is_wrong(op, message):
    room = {"props": [{"id": "a", "asset": "x", "at": [0, 0, 0]}, {"id": "c", "asset": "x"}],
            "lights": [{"id": "b", "preset": "luz-de-tela"}]}
    kept = copy.deepcopy(room)
    with pytest.raises(author.AuthorError, match=message):
        ops.apply_room_ops(room, [op])
    assert room == kept


def test_paths_reach_items_without_an_explicit_id():
    room = {"lights": [{"preset": "teto-fluorescente", "at": [0, 2, 0]}], "props": [{"asset": "metal_office_desk"}]}
    out, _ = ops.apply_room_ops(room, [{"op": "set", "path": "lights/teto-fluorescente/at", "value": [1, 2, 0]},
                                       {"op": "set", "path": "props/metal_office_desk/rotation", "value": 5}])
    assert out["lights"][0]["at"] == [1, 2, 0] and out["props"][0]["rotation"] == 5


def test_ls_shows_ids_world_places_sizes_and_who_points(ws, capsys):
    assert _run(ws, "ls", "--room", "rack", "--json") == 0
    room = json.loads(capsys.readouterr().out)[0]
    rack = next(p for p in room["props"] if p["id"] == "rack")
    assert rack["size"] == [0.6, 0.8, 2.0] and any(x == "objeto sw1" for x in rack["pointedBy"])
    assert any("evento" in x for x in rack["pointedBy"])
    unit = next(p for p in room["props"] if p["id"] == "sw1")
    assert unit["parent"] == "rack" and unit["at"][1] > 1.0 and unit["rotation"] == rack["rotation"]
    assert room["events"][0]["word"].strip("*") == "esbarra"
    assert _run(ws, "ls") == 0
    text = capsys.readouterr().out
    assert "sala rack: kit sala-servidor" in text and "teto-rack" in text and "«*esbarra»" not in text


def test_layer_changes_the_person_layer_with_revision_and_the_ads_validator(ws, capsys):
    edit = ws / "edit.json"
    before = load_json(edit)
    assert cli.main(["layer", "--edit", str(edit), "--take", "R1", "--scale", "0.505", "--x", "113", "--y", "740",
                     "--feather", '{"bottom": 40}']) == 0
    layer = load_json(edit)["takes"][0]["layers"][0]
    assert layer == {**before["takes"][0]["layers"][0], "scale": 0.505, "x": 113, "y": 740, "feather": {"bottom": 40}}
    assert load_json(revisions.revisions(edit)[0]) == before
    assert load_json(edit)["overlay"] == before["overlay"] and "color" not in before["overlay"]
    assert "layers" in capsys.readouterr().out
    # refused by the ad's own validator, nothing written
    kept = edit.read_bytes()
    assert cli.main(["layer", "--edit", str(edit), "--take", "R1", "--scale", "9"]) == 2
    assert edit.read_bytes() == kept
    assert cli.main(["layer", "--edit", str(edit), "--take", "R1", "--unset", "feather"]) == 0
    assert "feather" not in load_json(edit)["takes"][0]["layers"][0]


def test_layer_never_guesses_which_layer():
    edit = {"version": 2, "takes": [{"id": "R1", "layers": [{"source": "A", "matte": "auto"}, {"source": "B", "matte": "auto"}]},
                                    {"id": "R2"}]}
    with pytest.raises(author.AuthorError, match="--index"):
        author.set_layer(edit, "R1", {"x": 3})
    assert author.set_layer(edit, "R1", {"x": 3}, index=1)["takes"][0]["layers"][1]["x"] == 3
    with pytest.raises(author.AuthorError, match="--add"):
        author.set_layer(edit, "R2", {"x": 3})
    assert author.set_layer(edit, "R2", {"source": "A", "x": 3}, add=True)["takes"][1]["layers"] == [{"source": "A", "x": 3}]
    with pytest.raises(author.AuthorError, match="edit v2"):
        author.set_layer({**edit, "version": 1}, "R1", {"x": 3})


def test_every_command_explains_its_options(capsys):
    """`--help` is the reference an agent reads first: no option without its text."""
    import argparse

    def walk(parser, path):
        for act in parser._actions:
            if isinstance(act, argparse._SubParsersAction):
                for name, child in act.choices.items():
                    walk(child, path + [name])
            else:
                assert act.help or act.dest in ("a", "b"), f"{' '.join(path)}: {act.dest} sem help"
    walk(cli._parser(), [])
