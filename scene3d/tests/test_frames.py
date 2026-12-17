"""Deterministic choice of the board frames, against fixtures/boards/cases.json."""
import pytest

from scene3d.preview.frames import (board_rooms, hook_take_of, select_board_frames, select_piece_frames)
from scene3d.validate.document import validate_document

from .conftest import FIXTURES, load_json

CASES = load_json(FIXTURES / "boards" / "cases.json")["cases"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_board_cases(case):
    inp = case["input"]
    board = select_board_frames(inp["rooms"], inp["fps"], inp["hookTake"], inp["outputOffset"])
    assert [[b["board"], b["number"], b["frame"], b["reasons"]] for b in board] == case["board"]
    for b in board:
        assert b["reason"] == "; ".join(b["reasons"]) and b["reasons"]
        assert b["time"] == round((inp["outputOffset"] + b["frame"]) / inp["fps"], 3)
    piece = select_piece_frames(inp["rooms"], inp["fps"], inp["outputOffset"])
    assert [[p["room"], p["frame"], p["reasons"]] for p in piece] == case["piece"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_no_two_frames_of_a_take_closer_than_half_a_second(case):
    inp = case["input"]
    board = select_board_frames(inp["rooms"], inp["fps"], inp["hookTake"])
    by_take = {}
    for b in board:
        by_take.setdefault(b["room"], []).append(b["frame"])
    for frames in by_take.values():
        assert all(b - a >= 0.5 * inp["fps"] - 1 for a, b in zip(frames, frames[1:])), frames


def test_hook_gets_more_frames():
    room = {"id": "r", "take": "R1", "startFrame": 0, "frames": 240, "events": []}
    plain = select_board_frames([room], 30, None)
    hook = select_board_frames([room], 30, "R1")
    assert len(hook) > len(plain)
    assert any("gancho" in b["reason"] for b in hook)


def test_deterministic_and_input_untouched():
    case = CASES[1]["input"]
    import copy
    before = copy.deepcopy(case)
    a = select_board_frames(case["rooms"], 30, None)
    b = select_board_frames(case["rooms"], 30, None)
    assert a == b and case == before


def test_from_a_resolved_scene(context):
    doc = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    rooms = board_rooms(res.resolved, context["words"])
    assert rooms == CASES[1]["input"]["rooms"]
    assert hook_take_of(res.resolved) == "R1"
    pilot = validate_document(load_json(FIXTURES / "documents" / "valid" / "pilot-layer.json"),
                              edit=context["edit"], library=context["library"])
    assert hook_take_of(pilot.resolved) == "R1"
    assert board_rooms(pilot.resolved, context["words"]) == CASES[0]["input"]["rooms"]
