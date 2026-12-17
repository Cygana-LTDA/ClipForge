"""Lateral dolly (F3): layout of the rooms, path, pillar cover, validator rules, take hash shift,
N0 lint and the board candidates. No Blender."""
import copy

import pytest

from scene3d.lint import dolly
from scene3d.lint.geometry import lint_scene
from scene3d.preview.frames import board_rooms, select_board_frames
from scene3d.validate import registry as R
from scene3d.validate.document import validate_document
from scene3d.validate.resolve import layout_offset, take_hash

from .conftest import FIXTURES, load_json

DOLLY = FIXTURES / "documents" / "valid" / "dolly-three-rooms.json"
THREE = FIXTURES / "documents" / "valid" / "three-rooms.json"
CAM = {"rig": "dolly-lateral", "height": 1.35, "focal": 26, "distance": 2.4, "speed": "constant",
       "hiddenCut": "pillar"}


def _scene(context, doc):
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    assert res.valid, [i.line() for i in res.issues]
    return res.resolved


def test_rooms_side_by_side_and_the_path_is_continuous():
    rooms = [("a", (3.2, 2.6, 2.8), 96), ("b", (2.6, 4.0, 2.6), 45), ("c", (4.0, 3.5, 2.7), 120)]
    paths = dolly.layout(CAM, rooms)
    g = R.DOLLY["pillarWidth"]
    assert [p.offset for p in paths] == pytest.approx([0.0, 1.6 + g + 1.3, 1.6 + g + 1.3 + 1.3 + g + 2.0])
    # each cut happens with the camera in the middle of the pillar, the same scene x on both sides
    for a, b in zip(paths, paths[1:]):
        assert a.offset + a.x1 == pytest.approx(b.offset + b.x0)
        assert a.offset + a.x1 == pytest.approx(a.offset + a.size[0] / 2 + g / 2)
    # the move starts and ends inside the first and last rooms (inset), with no pillar outside
    assert paths[0].x0 == pytest.approx(-1.6 + R.DOLLY["inset"]) and not paths[0].pillar_left
    assert paths[-1].x1 == pytest.approx(2.0 - R.DOLLY["inset"]) and not paths[-1].pillar_right
    # constant: the same speed on every frame of a room
    assert {round(paths[1].speed(k), 9) for k in range(45)} == {round(paths[1].speed(0), 9)}
    assert all(paths[0].x(k) < paths[0].x(k + 1) for k in range(95))


def test_smooth_eases_in_and_out():
    rooms = [("a", (3.2, 2.6, 2.8), 96), ("b", (2.6, 4.0, 2.6), 45), ("c", (4.0, 3.5, 2.7), 120)]
    a, b, c = dolly.layout({**CAM, "speed": "smooth"}, rooms)
    assert (a.ease, b.ease, c.ease) == ("in", "linear", "out")
    assert a.speed(0) < a.speed(95) and c.speed(0) > c.speed(119)
    alone = dolly.layout({**CAM, "speed": "smooth"}, rooms[:1])[0]
    assert alone.ease == "inout" and alone.speed(48) > alone.speed(0) and alone.speed(48) > alone.speed(95)


def test_pillar_covers_the_frame_at_the_cut_and_not_in_the_middle_of_the_room():
    a, b = dolly.layout(CAM, [("a", (3.2, 2.6, 2.8), 96), ("b", (2.6, 4.0, 2.6), 45)])
    assert dolly.covered(CAM, a, 95, "right") and dolly.covered(CAM, b, 0, "left")
    assert not dolly.covered(CAM, a, 48, "right") and not dolly.visible(CAM, a, 48, "right")
    assert dolly.visible(CAM, a, 95, "right")
    # the frame corners expanded by the margin: a frame that only just fits is not "covered"
    assert not dolly.covered(CAM, a, 95, "right", margin_px=1000)


def test_validator_cut_rules(context):
    base = load_json(THREE)
    for code, cam in (("camera.hidden_cut_required", {**CAM, "hiddenCut": "none"}),
                      ("camera.pillar_short", {**CAM, "pillarWidth": 0.4})):
        doc = copy.deepcopy(base)
        doc["camera"] = cam
        res = validate_document(doc, edit=context["edit"], library=context["library"])
        assert not res.valid and code in {i.code for i in res.issues}
    # one room needs no hidden cut
    one = copy.deepcopy(base)
    one["rooms"] = one["rooms"][:1]
    one["timing"]["takes"] = ["R1"]
    one["camera"] = {**CAM, "hiddenCut": "none"}
    res = validate_document(one, edit=context["edit"], library=context["library"])
    assert res.valid, [i.line() for i in res.issues]


def test_the_fixture_cuts_meet_the_measured_minimum(context):
    scene = _scene(context, load_json(DOLLY))
    paths = dolly.scene_paths(scene)
    cuts = dolly.cuts(scene.data["camera"], [paths[r.id] for r in scene.rooms])
    assert len(cuts) == 2
    for c in cuts:
        assert c.cover >= R.PILLAR_MIN_COVER_FRAMES
        assert min(c.cover_before, c.cover_after) >= R.PILLAR_MIN_SIDE_FRAMES


def test_take_hash_shifts_only_the_changed_room_and_the_ones_after(context):
    doc = load_json(DOLLY)
    scene = _scene(context, doc)
    before = {r.id: take_hash(scene, r, context["words"]) for r in scene.rooms}
    assert [layout_offset(scene, r) for r in scene.rooms] == [p.offset for p in dolly.layout(
        scene.data["camera"], [(r.id, r.data["size"], r.frames) for r in scene.rooms])]
    wider = copy.deepcopy(doc)
    wider["rooms"][1]["size"][0] = 3.0          # the corridor
    s2 = _scene(context, wider)
    after = {r.id: take_hash(s2, r, context["words"]) for r in s2.rooms}
    assert after["rack"] == before["rack"]
    assert after["corredor"] != before["corredor"] and after["escritorio"] != before["escritorio"]
    last = copy.deepcopy(doc)
    last["rooms"][2]["size"][0] = 4.2           # the last room shifts nobody
    s3 = _scene(context, last)
    after = {r.id: take_hash(s3, r, context["words"]) for r in s3.rooms}
    assert (after["rack"], after["corredor"]) == (before["rack"], before["corredor"])
    assert after["escritorio"] != before["escritorio"]


def test_static_hash_material_has_no_dolly(context):
    from scene3d.validate.resolve import take_hash_material
    scene = _scene(context, load_json(THREE))
    assert all("dolly" not in take_hash_material(scene, r, context["words"]) for r in scene.rooms)


def test_lint_warns_layer_person_and_speed(context):
    doc = copy.deepcopy(load_json(THREE))
    doc["camera"] = {**CAM, "speed": "smooth", "pillarWidth": 0.6}
    for room in doc["rooms"]:
        for person in room.get("cast", []):
            person["mode"] = "layer"
    rep = lint_scene(_scene(context, doc), context["words"])
    codes = {(f.code, f.room) for f in rep.findings}
    assert ("cast.layer_on_dolly", "rack") in codes and ("cast.layer_on_dolly", "escritorio") in codes
    assert ("camera.speed_high", "corredor") in codes
    assert any(name.startswith("pilastra rack") for name, _, _ in rep.checks)


def test_board_shows_pillar_and_speed(context):
    scene = _scene(context, load_json(DOLLY))
    rooms = board_rooms(scene, context["words"])
    reasons = [r for b in select_board_frames(rooms, 30, "R1") for r in b["reasons"]]
    text = " | ".join(reasons)
    for want in ("pilastra cobrindo o corte", "pilastra entrando", "pilastra saindo", "início do deslize",
                 "fim do deslize", "pico de velocidade do deslize", "deslize mais lento"):
        assert want in text, want
    # the static scene keeps the F1 board input (no "dolly")
    static = board_rooms(_scene(context, load_json(THREE)), context["words"])
    assert all("dolly" not in r for r in static)
