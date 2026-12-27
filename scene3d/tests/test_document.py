"""clipforge.scene3d-document v1 against the fixtures (one invalid document per rule).

Harness, like animation/fixtures: read *.expected.json, read the document as UTF-8 TEXT (some
fixtures depend on the raw bytes: duplicate key, non-finite number), validate with the fixture
context (edit.json, test catalog) and compare the issues as a SET of (severity, code, path).
An extra or missing issue fails. Never edit a fixture to make a test pass.
"""
import copy
import json

import pytest

from scene3d.validate.document import validate_document, validate_file
from scene3d.validate.resolve import event_frames

from .conftest import FIXTURES, load_json

VALID = sorted((FIXTURES / "documents" / "valid").glob("*.expected.json"))
INVALID = sorted((FIXTURES / "documents" / "invalid").glob("*.expected.json"))


def _run(exp_path, context):
    exp = load_json(exp_path)
    doc_path = exp_path.parent / exp["document"]
    text = doc_path.read_text(encoding="utf-8")
    res = validate_document(text, doc_path=doc_path, edit=context["edit"], library=context["library"])
    return exp, res


@pytest.mark.parametrize("exp_path", VALID, ids=lambda p: p.name.replace(".expected.json", ""))
def test_valid_documents(exp_path, context):
    exp, res = _run(exp_path, context)
    assert {i.trio() for i in res.issues} == {tuple(x) for x in exp["issues"]}
    assert res.valid is exp["valid"] is True
    s = res.resolved
    want = exp["resolved"]
    assert s.total_frames == want["totalFrames"]
    assert s.covered_takes == want["coveredTakes"]
    assert s.scene_start_frame == want["sceneStartFrame"]
    assert len(s.rooms) == len(want["rooms"])
    for got, w in zip(s.rooms, want["rooms"]):
        assert (got.id, got.take, got.start_frame, got.frames) == (w["id"], w["take"], w["startFrame"], w["frames"])
        if "assets" in w:
            assert got.assets == w["assets"]
            assert got.budget == w["budget"]
        if "events" in w:
            evs = [{k: e[k] for k in ("do", "target", "frame", "frames")}
                   for e in event_frames(s, got, context["words"])]
            assert evs == w["events"]


@pytest.mark.parametrize("exp_path", INVALID, ids=lambda p: p.name.replace(".expected.json", ""))
def test_invalid_documents(exp_path, context):
    exp, res = _run(exp_path, context)
    assert {i.trio() for i in res.issues} == {tuple(x) for x in exp["issues"]}, [i.line() for i in res.issues]
    assert res.valid is exp["valid"] is False
    assert res.resolved is None
    assert all(i.message for i in res.issues)


def test_every_invalid_fixture_has_one_rule():
    codes = {}
    for p in INVALID:
        exp = load_json(p)
        assert exp["issues"], p.name
        assert len({c for _, c, _ in exp["issues"]}) == 1, f"{p.name}: uma regra por fixture"
        codes.setdefault(exp["issues"][0][1], []).append(p.name)
    # the rules the task lists, each covered by at least one fixture
    for code in ("field.unknown", "ref.kit_unknown", "ref.asset_unknown", "ref.take_unknown",
                 "ref.word_out_of_range", "asset.license_not_accepted", "timing.total_mismatch",
                 "budget.vram_exceeded", "room.take_and_duration", "value.invalid"):
        assert code in codes, code


def test_file_entry_reads_edit_from_timing(context):
    """validate_file finds the edit.json through timing.edit, relative to the document."""
    res = validate_file(FIXTURES / "documents" / "valid" / "three-rooms.json", library=context["library"])
    assert res.valid, [i.line() for i in res.issues]
    assert res.resolved.total_frames == 261


def test_missing_edit_is_an_error(tmp_path, context):
    doc = load_json(FIXTURES / "documents" / "valid" / "pilot-layer.json")
    doc["timing"]["edit"] = "nao-existe/edit.json"
    p = tmp_path / "scene.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    res = validate_file(p, library=context["library"])
    assert ("error", "edit.invalid", "/timing/edit") in {i.trio() for i in res.issues}


def test_absolute_edit_path_refused(context):
    doc = load_json(FIXTURES / "documents" / "valid" / "pilot-layer.json")
    doc["timing"]["edit"] = "C:/anuncio/edit.json"
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    assert {i.trio() for i in res.issues} == {("error", "value.invalid", "/timing/edit")}


def test_duration_room_lasts_its_seconds_and_never_a_take(context):
    """Only a room without speech carries `duration`; it does not inherit a take's length."""
    doc = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    corredor = res.resolved.rooms[1]
    assert corredor.take is None and corredor.frames == 45


def test_validator_never_mutates_the_document(context):
    doc = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    before = copy.deepcopy(doc)
    validate_document(doc, edit=context["edit"], library=context["library"])
    bad = copy.deepcopy(doc)
    bad["rooms"][0]["size"] = [3.2, 2.6, 9.0]
    validate_document(bad, edit=context["edit"], library=context["library"])
    assert doc == before and bad["rooms"][0]["size"] == [3.2, 2.6, 9.0]


def test_bool_is_not_a_number(context):
    doc = load_json(FIXTURES / "documents" / "valid" / "pilot-layer.json")
    doc["camera"]["focal"] = True
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    assert {i.trio() for i in res.issues} == {("error", "type.invalid", "/camera/focal")}


def test_word_event_needs_words_to_resolve(context):
    from scene3d.validate.resolve import ResolveError
    doc = load_json(FIXTURES / "documents" / "valid" / "pilot-layer.json")
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    with pytest.raises(ResolveError):
        event_frames(res.resolved, res.resolved.rooms[0], None)


def test_a_planned_rig_without_builder_is_refused(context, monkeypatch):
    """camera.rig_not_available (F3 pending item): every registered rig is available since F3, so no
    fixture can name an unavailable one. The rule stays (the next rigs, docs/pendencias.md, enter the registry
    before their builder, and the builder refuses them with the same code), proven here with a rig
    registered as a future rig would be."""
    from scene3d.validate import registry as R
    monkeypatch.setitem(R.RIGS, "push-in-lento", {"available": False, "phase": "F6",
                                                  "required": ("height", "focal", "distance"),
                                                  "optional": ("x", "tilt")})
    doc = load_json(FIXTURES / "documents" / "valid" / "pilot-layer.json")
    assert doc["camera"]["rig"] == "static"
    doc["camera"]["rig"] = "push-in-lento"
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    assert {i.trio() for i in res.issues} == {("error", "camera.rig_not_available", "/camera/rig")}
    msg = next(i.message for i in res.issues)
    assert "F6" in msg and "static, dolly-lateral" in msg and res.resolved is None
    # an unregistered name is another error: the registry, not this rule, decides what exists
    doc["camera"]["rig"] = "orbita"
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    assert ("error", "ref.rig_unknown", "/camera/rig") in {i.trio() for i in res.issues}


def test_one_run_names_every_problem_in_the_order_of_the_document(context):
    """Whoever fixes a scene reads the list from top to bottom: the parts of a room come in one order, and
    a wrong part never hides the ones after it."""
    doc = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    doc.update(title=7, extra=1)
    doc["timing"]["takes"] = ["R1", "R2"]
    doc["look"]["seed"] = -1
    doc["camera"]["tilt"] = 90
    rack, corridor, office = doc["rooms"]
    rack.update(id="X Y", take="B9")
    rack["surfaces"]["walls"] = "test_desk"
    rack["props"][1]["slot"] = 99
    rack["lights"][0]["at"] = [9, 0, 0]
    rack["events"][0]["target"] = "nada"
    rack["cast"][0]["mode"] = "voz"
    corridor["take"] = "B1"
    corridor["size"] = [1, 1, 1]
    corridor["cast"] = {}
    office["props"][0].update(parent="mesa", slot=1)
    office["events"][0]["at"]["word"] = 70
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    assert [(i.code, i.path) for i in res.issues] == [
        ("field.unknown", "/extra"),
        ("type.invalid", "/title"),
        ("timing.takes_not_contiguous", "/timing/takes"),
        ("value.out_of_range", "/look/seed"),
        ("value.out_of_range", "/camera/tilt"),
        ("id.invalid", "/rooms/0/id"),
        ("ref.take_unknown", "/rooms/0/take"),
        ("asset.kind_mismatch", "/rooms/0/surfaces/walls"),
        ("value.out_of_range", "/rooms/0/props/1/slot"),
        ("room.position_out_of_bounds", "/rooms/0/lights/0/at"),
        ("ref.target_unknown", "/rooms/0/events/0/target"),
        ("value.invalid", "/rooms/0/cast/0/mode"),
        ("cast.take_mismatch", "/rooms/0/cast/0/take"),
        ("value.out_of_range", "/rooms/1/size"),
        ("room.take_and_duration", "/rooms/1"),
        ("type.invalid", "/rooms/1/cast"),
        ("ref.parent_unknown", "/rooms/2/props/0/parent"),
        ("ref.word_out_of_range", "/rooms/2/events/0/at/word")]
