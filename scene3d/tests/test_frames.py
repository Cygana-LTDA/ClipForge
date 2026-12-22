"""Deterministic choice of the board frames, against fixtures/boards/cases.json."""
import json

import numpy as np
import pytest

from scene3d.preview import frames, moments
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


def test_captions_never_flood_a_board():
    groups = [{"frame": 30 * i, "text": f"grupo {i}", "keywords": [{"frame": 30 * i + 5, "text": "x"}] if i % 4 == 0 else []}
              for i in range(20)]
    room = {"id": "r", "take": "R1", "startFrame": 0, "frames": 600, "events": []}
    plain = select_board_frames([room], 30)
    full = select_board_frames([{**room, "captions": groups}], 30)
    assert len(full) - len(plain) <= frames.CAPTION_MAX
    assert sum("palavra em destaque" in b["reason"] for b in full) == 5             # the highlighted ones come first


def test_n4_ranks_by_the_moment_and_not_by_what_the_caption_says():
    from scene3d.boards.run import _rank
    assert _rank("legenda troca para «durante o início»") > _rank("gesto mais aberto (1.30x a largura mediana)")


def _alpha(arm=0, top=80, w=180, h=320):
    a = np.zeros((h, w), np.float32)
    a[top:top + 24, 82:98] = 1                       # head
    a[top + 24:top + 30, 86:94] = 1                  # neck
    a[top + 30:260, 70:110] = 1                      # body
    if arm:
        a[top + 50:top + 58, 110:110 + arm] = 1
    return a


def test_gesture_and_highest_head_only_when_they_stand_out():
    body = (260 - 80) * 6
    still = {k: _alpha() for k in range(20)}
    assert moments.person_moments(still, body) == {}
    moved = {**still, 7: _alpha(arm=30), 8: _alpha(arm=30), 15: _alpha(top=70)}
    found = moments.person_moments(moved, body)
    assert found["gesture"][0] == 7 and found["gesture"][1] == pytest.approx(70 / 40, abs=0.01)    # first of a tie
    assert found["head"] == [15, 60]
    raised = {**still, 4: np.maximum(_alpha(), 0)}
    raised[4][40:130, 150:158] = 1                    # an arm above the head is a gesture, not a higher head
    assert "head" not in moments.person_moments(raised, body)
    assert moments.person_moments({0: np.zeros((320, 180), np.float32)}, None) == {}


def _scene(context, name="three-rooms"):
    doc = load_json(FIXTURES / "documents" / "valid" / f"{name}.json")
    return validate_document(doc, edit=context["edit"], library=context["library"]).resolved


def test_captions_json_of_the_build(context, tmp_path):
    scene = _scene(context)
    path = FIXTURES / "edit" / "captions.json"
    rooms = board_rooms(scene, context["words"])
    moments.add_captions(rooms, scene, path)
    r1 = next(r for r in rooms if r["take"] == "R1")
    # output seconds minus the take start (0.5 s = 15 frames)
    assert r1["captions"] == [{"frame": 4, "text": "O servidor caiu", "keywords": [{"frame": 21, "text": "caiu"}]},
                              {"frame": 39, "text": "de novo hoje cedo", "keywords": []}]
    doc = load_json(path)
    for change in (lambda d: d.update(fps=25), lambda d: d["groups"][0].update(take="R9"),
                   lambda d: d["groups"][0]["words"][2].update(index=40), lambda d: d["groups"][0].update(start=0.1),
                   lambda d: d.update(version=2)):
        bad = json.loads(json.dumps(doc))
        change(bad)
        (tmp_path / "captions.json").write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(ValueError):
            moments.add_captions(board_rooms(scene, context["words"]), scene, tmp_path / "captions.json")
    hidden = json.loads(json.dumps(doc))
    for g in hidden["groups"]:
        g["hidden"] = True
    (tmp_path / "captions.json").write_text(json.dumps(hidden), encoding="utf-8")
    rooms = board_rooms(scene, context["words"])
    moments.add_captions(rooms, scene, tmp_path / "captions.json")
    assert all("captions" not in r for r in rooms)


def test_a_stale_captions_json_beside_words_is_said_and_left_out(context, tmp_path):
    scene = _scene(context)
    words = tmp_path / "words.json"
    words.write_bytes((FIXTURES / "edit" / "words.json").read_bytes())
    rooms, said = board_rooms(scene, context["words"]), []
    moments.enrich(rooms, scene, words=words, people=[], log=said.append)
    assert not said and all("captions" not in r for r in rooms)              # no file: nothing to say
    (tmp_path / "captions.json").write_bytes((FIXTURES / "edit" / "captions.json").read_bytes())
    moments.enrich(rooms, scene, words=words, people=[], log=said.append)
    assert not said and any("captions" in r for r in rooms)
    (tmp_path / "captions.json").write_text("{", encoding="utf-8")
    rooms = board_rooms(scene, context["words"])
    moments.enrich(rooms, scene, words=words, people=[], log=said.append)
    assert len(said) == 1 and all("captions" not in r for r in rooms)
    with pytest.raises(ValueError):                                          # asked for by name: an error
        moments.enrich(rooms, scene, words=words, captions=tmp_path / "captions.json", people=[])
