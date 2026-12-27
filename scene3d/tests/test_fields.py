"""The shape checks every contract shares (scene3d/validate/fields.py): the same field, the same text, in the
same order, whoever asks."""
import copy

import pytest

from scene3d import rooms
from scene3d.approval.contract import validate_approval
from scene3d.library.catalog import LibraryError, parse_library
from scene3d.rooms import positions
from scene3d.validate.document import validate_document
from scene3d.validate.fields import Checker, check_fields, is_integer, is_number, is_vec3
from scene3d.validate.issues import Issues
from scene3d.validate.render_input import validate_render_input

from .conftest import FIXTURES, load_json


def _said(items):
    return [(i.code, i.path, i.message) for i in items]


def test_unknown_fields_come_as_written_and_the_missing_ones_sorted():
    iss = Issues()
    assert check_fields(iss, {"z": 1, "ok": 1, "a/b~c": 1}, {"ok", "m", "d"}, {"m", "d", "ok"}, "/p")
    assert _said(iss.items) == [("field.unknown", "/p/z", "campo desconhecido 'z'"),
                                ("field.unknown", "/p/a~1b~0c", "campo desconhecido 'a/b~c'"),
                                ("field.required", "/p/d", "campo obrigatório 'd'"),
                                ("field.required", "/p/m", "campo obrigatório 'm'")]
    iss = Issues()
    assert not check_fields(iss, [], {"ok"}, {"ok"}, "/p")
    assert _said(iss.items) == [("type.invalid", "/p", "precisa ser objeto")]


def test_true_is_never_a_number():
    assert [is_number(v) for v in (1, 1.5, True, "1", None)] == [True, True, False, False, False]
    assert [is_integer(v) for v in (1, 1.0, True)] == [True, False, False]
    assert is_vec3([0, 1.5, -2]) and not any(map(is_vec3, ([0, 1], [0, 1, True], (0, 1, 2), None)))


@pytest.mark.parametrize("value, integer, want", [
    (True, False, ("type.invalid", "/p/k", "precisa ser número")), (1.5, True, ("type.invalid", "/p/k", "precisa ser inteiro")),
    (9, False, ("value.out_of_range", "/p/k", "fora da faixa [0, 5]: 9")), (0, False, None), (5, True, None)])
def test_a_number_and_its_range(value, integer, want):
    c = Checker()
    got = c.number({"k": value}, "k", "/p", 0, 5, integer=integer)
    assert _said(c.iss.items) == ([want] if want else [])
    assert got == (None if want else value)


def _library_issues(data):
    with pytest.raises(LibraryError) as e:
        parse_library(data)
    return e.value.issues


@pytest.mark.parametrize("folder, check, place", [
    ("approval/valid/take-and-piece.json", validate_approval, ("approvals", 0)),
    ("documents/valid/pilot-layer.json", lambda data: validate_document(data).issues, ("look",)),
    ("render-input/valid/look-N3.json", validate_render_input, ("takes", 0)),
    ("library/library.json", _library_issues, ("assets", 0, "budget")),
    ("rooms/bancada-exemplo.room.json", rooms.validate, ("places", "destaque"))])
def test_every_contract_refuses_an_unknown_field_with_the_same_words(folder, check, place):
    for where in ((), place):
        data = copy.deepcopy(load_json(FIXTURES / folder))
        at = data
        for k in where:
            at = at[k]
        at["x~y"] = 1
        path = "".join(f"/{k}" for k in where) + "/x~0y"
        assert ("field.unknown", path, "campo desconhecido 'x~y'") in _said(check(data))


def test_a_position_rule_stops_at_the_first_unknown_field():
    item = {"id": "z", "procedural": "caixa", "position": {"on_surface": "a", "b/c": 1, "d": 1}}
    with pytest.raises(positions.PositionError) as e:
        positions._check(item, "/props/0", positions.FIELDS)
    assert (e.value.code, e.value.where, str(e.value)) == ("field.unknown", "/props/0/position/b/c", "z: campo desconhecido 'b/c'")
