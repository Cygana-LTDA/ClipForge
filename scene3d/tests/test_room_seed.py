"""`rooms[].seed` (docs/index.html#cenario-3d-documento): the key of what is drawn at random in a room is
its own seed, and the room id only by default, so a document written before the field keeps its pixels."""
import copy
from pathlib import Path

import pytest

from scene3d.builder import equipment, plan
from scene3d.validate.document import validate_document
from scene3d.validate.resolve import take_hash, take_hash_material

from .conftest import FIXTURES, load_json

# Take hashes measured on 22/12/2026, before the field existed. A deliberate change to the hash (a new
# field of every room, a catalog entry of the fixtures) changes these numbers, never this field.
BEFORE_THE_FIELD = {
    "three-rooms": {"rack": "50112cead8d03a8daa7bad67b8028a455cc4536d334b9458cfe620d32e36262a",
                    "corredor": "ba9f42c148f97983c749906f67b5966eed60812dde62ccfa9e3cc19c914ad71f",
                    "escritorio": "c614fa2e9e7b4a348620b96e5c6cbde5ad7c5ad24ff3d3099873b265c3b60d99"},
    "procedural-rack": {"rack": "d28895f257dea1ad7d2055613d3171ab979bc94bf89196bab7642da5b4f2c6e9"},
}


def _document(name: str = "three-rooms") -> dict:
    return load_json(FIXTURES / "documents" / "valid" / f"{name}.json")


def _hashes(doc, context) -> dict:
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    assert res.valid, [i.line() for i in res.issues]
    return {r.id: take_hash(res.resolved, r, context["words"]) for r in res.resolved.rooms}


@pytest.mark.parametrize("name", BEFORE_THE_FIELD)
def test_a_room_without_seed_keeps_its_hash(name, context):
    assert _hashes(_document(name), context) == BEFORE_THE_FIELD[name]


def test_a_room_without_seed_keeps_its_draws():
    assert plan.draw_key({}, "rack") == "rack"
    layout = ("sala-servidor", (3.6, 3.4, 2.8), [], 7)
    assert plan.wear_layout(*layout, plan.draw_key({"id": "rack"}, "rack")) == plan.wear_layout(*layout, "rack")
    assert equipment.prop_key(7, plan.draw_key({}, "rack"), "cabos") == equipment.prop_key(7, "rack", "cabos")


def test_the_seed_replaces_the_room_id():
    a, b = plan.draw_key({"seed": 12}, "rack"), plan.draw_key({"seed": 12}, "bancada")
    assert a == b != plan.draw_key({"seed": 13}, "rack")
    layout = ("escritorio-pequeno", (3.6, 3.4, 2.8), [], 7)
    assert plan.wear_layout(*layout, a) == plan.wear_layout(*layout, b) != plan.wear_layout(*layout, "rack")


def test_the_builder_takes_every_draw_from_that_key():
    """build_room() runs only in Blender: what this checks is that no draw went back to the room id."""
    text = (Path(plan.__file__).parent / "run.py").read_text(encoding="utf-8")
    assert "draw = plan.draw_key(rd, room.id)" in text
    assert "prop_key(seed, room.id" not in text and "collection, seed, room.id" not in text


def test_the_seed_enters_the_take_hash_of_its_room_only(context):
    doc = _document()
    plain = _hashes(doc, context)
    doc["rooms"][0]["seed"] = 12
    seeded = _hashes(doc, context)
    assert seeded["rack"] != plain["rack"]
    assert {k: v for k, v in seeded.items() if k != "rack"} == {k: v for k, v in plain.items() if k != "rack"}
    res = validate_document(doc, edit=context["edit"], library=context["library"]).resolved
    assert take_hash_material(res, res.rooms[0], context["words"])["room"]["seed"] == 12


@pytest.mark.parametrize("value, code", [(None, "type.invalid"), (1.5, "type.invalid"), (True, "type.invalid"),
                                         ("7", "type.invalid"), (-1, "value.out_of_range")])
def test_an_invalid_seed_is_refused(value, code, context):
    """null is not "absent": the builder would draw with the text None."""
    doc = copy.deepcopy(_document())
    doc["rooms"][0]["seed"] = value
    issues = validate_document(doc, edit=context["edit"], library=context["library"]).issues
    assert [(i.code, i.path) for i in issues if i.severity == "error"] == [(code, "/rooms/0/seed")]
