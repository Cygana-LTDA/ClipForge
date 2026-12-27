"""Push-in and orbit (scene3d/validate/moves.py, docs/index.html#cenario-3d-movimentos)."""
import copy
import math

import pytest

from scene3d.builder import impl
from scene3d.lint.projection import Camera
from scene3d.person import placement
from scene3d.validate import moves
from scene3d.validate import registry as R
from scene3d.validate.document import validate_document
from scene3d.validate.fields import Checker
from scene3d.validate.issues import Issues
from scene3d.validate.resolve import take_hash

from .conftest import FIXTURES, load_json

W, H = 1080, 1920
PUSH = {"rig": "push-in", "height": 1.35, "focal": 26, "distance": 1.1, "tilt": -4, "travel": 0.6}
ORBIT = {"rig": "orbit", "height": 1.35, "focal": 26, "distance": 1.1, "pivot": -1.6, "angle": 14}


def test_without_pan_the_projection_is_the_static_camera_s():
    a, b = moves.PannedCamera((0.3, 1.4, 1.0), -6.0, 26.0, 0.0), Camera((0.3, 1.4, 1.0), -6.0, 26.0)
    for p in ((0, 0, -2), (-1.2, 2.1, -3), (1, 1, -0.5)):
        assert a.project(p, W, H) == pytest.approx(b.project(p, W, H))


def test_push_in_keeps_the_centre_and_never_goes_back():
    cams = [moves.camera_of(PUSH, k, 90) for k in range(90)]
    first, last = cams[0].position, cams[-1].position
    assert math.dist(first, last) == pytest.approx(0.6, abs=0.001)
    assert all(b.position[2] < a.position[2] for a, b in zip(cams, cams[1:]))
    # a point on the view axis stays in the centre of the frame
    d = cams[0].axes()[0]
    p = tuple(first[i] + 3 * d[i] for i in range(3))
    for cam in (cams[0], cams[45], cams[-1]):
        assert cam.project(p, W, H)[:2] == pytest.approx((W / 2, H / 2))


def test_orbit_faces_the_pivot_at_a_constant_distance():
    cams = [moves.camera_of(ORBIT, k, 91) for k in range(91)]
    for cam in cams:
        assert math.dist((cam.position[0], cam.position[2]), (0.0, -1.6)) == pytest.approx(2.7)
        assert cam.project((0.0, 1.35, -1.6), W, H)[0] == pytest.approx(W / 2)
    assert cams[0].position[0] < 0 < cams[-1].position[0]
    assert cams[45].position == pytest.approx((0.0, 1.35, 1.1)) and cams[45].pan_deg == pytest.approx(0.0)
    mirrored = moves.camera_of({**ORBIT, "angle": -14}, 0, 91)
    assert mirrored.position[0] == pytest.approx(-cams[0].position[0])


def test_the_move_eases_in_and_out():
    speed = [moves.image_speed_px(ORBIT, k, 90, 3.4) for k in range(89)]
    assert speed[0] < speed[44] / 5 and speed[-1] < speed[44] / 5
    assert moves.image_speed_px(ORBIT, 0, 1, 3.4) == 0.0
    # the same move in a third of the time is three times faster
    assert moves.image_speed_px(ORBIT, 14, 30, 3.4) == pytest.approx(3 * speed[44], rel=0.05)


@pytest.mark.parametrize("change, path", [
    ({"angle": 0.2}, "/camera/angle"), ({"angle": 40}, "/camera/angle"), ({"pivot": "x"}, "/camera/pivot")])
def test_field_ranges(change, path):
    c = Checker()
    moves.check_fields(c, {**ORBIT, **change})
    assert [i.path for i in c.iss.items] == [path]


def test_the_move_stays_inside_the_room():
    room = [(0, "sala", [3.6, 3.4, 2.8])]
    for camera in (PUSH, ORBIT):
        assert moves.check_rooms(Issues(), camera, room)
    for camera in ({**PUSH, "distance": -2.0, "travel": 1.4}, {**ORBIT, "distance": 9.0, "angle": 20},
                   {**ORBIT, "pivot": 0.8}):
        iss = Issues()
        assert not moves.check_rooms(iss, camera, room)
        assert [i.code for i in iss.items] == ["camera.path_invalid"]


def test_a_closed_rig_is_deferred_in_the_builder_too():
    for rig in moves.RIGS:
        assert (rig in impl.RIGS) == R.RIGS[rig]["available"] == (("rig", rig) not in impl.DEFERRED)


def test_both_moves_are_open_and_a_closed_rig_is_refused(context, monkeypatch):
    base = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    for camera in (ORBIT, PUSH):
        assert validate_document({**base, "camera": camera}, edit=context["edit"], library=context["library"]).valid
    monkeypatch.setitem(R.RIGS, "push-in", {**R.RIGS["push-in"], "available": False, "phase": "F9"})
    res = validate_document({**base, "camera": PUSH}, edit=context["edit"], library=context["library"])
    assert [i.code for i in res.issues if i.severity == "error"] == ["camera.rig_not_available"]


def test_the_feet_stay_only_on_the_axis_of_the_orbit():
    orbit = {**ORBIT, "pivot": -1.5, "angle": 12}
    assert moves.feet_slide_px(orbit, (0.0, 0.0, -1.5), 96) < 0.1
    assert moves.feet_slide_px(orbit, (0.1, 0.0, -1.5), 96) < 6
    assert moves.feet_slide_px(orbit, (0.0, 0.0, -1.3), 96) > 20
    # why the push-in enlarges her layer: the floor would run under a person who does not grow
    assert moves.feet_slide_px({**PUSH, "tilt": 0, "travel": R.MOVES["travel"]}, (0.1, 0.0, -1.5), 96) > 100


@pytest.mark.parametrize("tilt", [0, -4, 6])
def test_the_enlarged_layer_stays_on_the_mark(tilt):
    """The layer grown about the centre of the frame is the picture the moving camera has of her plane: the
    mark, the head and the hands, on every frame."""
    camera, mark = {**PUSH, "tilt": tilt, "x": 0.2}, (-0.3, 0.0, -1.5)
    zoom = moves.layer_zoom(camera, mark, 90)
    assert zoom[0] == pytest.approx(1, abs=1e-3) and all(b > a for a, b in zip(zoom, zoom[1:]))
    start = moves.PannedCamera((0.2, 1.35, 1.1), float(tilt), 26.0)
    _, right, up = start.axes()
    for h, side in ((0.0, 0.0), (1.7, 0.0), (1.2, 0.5)):
        p = tuple(mark[i] + h * up[i] + side * right[i] for i in range(3))
        u0, v0, _ = start.project(p, W, H)
        for k in (0, 30, 60, 89):
            u, v, _ = moves.camera_of(camera, k, 90).project(p, W, H)
            assert (W / 2 + (u0 - W / 2) * zoom[k], H / 2 + (v0 - H / 2) * zoom[k]) == pytest.approx((u, v), abs=0.01)


def test_the_layer_holds_only_where_her_plane_stands_still():
    held = {rig for rig in R.RIGS if moves.holds_layer({"rig": rig})}
    assert held == {"static", "push-in"}
    static = {k: v for k, v in PUSH.items() if k != "travel"}
    assert placement.static_camera(PUSH) == placement.static_camera({**static, "rig": "static"})
    with pytest.raises(ValueError, match="push-in"):
        placement.static_camera(ORBIT)


def test_document_hash_and_lint(context, monkeypatch):
    from scene3d.lint.geometry import lint_scene
    base = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    hashes = set()
    for camera in (PUSH, {**PUSH, "travel": 0.3}, ORBIT, {k: v for k, v in ORBIT.items() if k != "angle"}):
        doc = {**copy.deepcopy(base), "camera": camera}
        res = validate_document(doc, edit=context["edit"], library=context["library"])
        assert res.valid, [i.line() for i in res.issues]
        hashes.add(take_hash(res.resolved, res.resolved.rooms[0], context["words"]))
        lint_scene(res.resolved, context["words"])
    assert len(hashes) == 4
    # a new default in the registry re-renders the takes that relied on the old one
    monkeypatch.setitem(R.MOVES, "angle", 9.0)
    assert take_hash(res.resolved, res.resolved.rooms[0], context["words"]) not in hashes

def test_the_n0_warns_when_the_person_grows_past_her_recording(context):
    """The layer's scale times the growth of the push-in, against the 1080 px the recording has."""
    from dataclasses import replace

    from scene3d.lint.geometry import lint_scene
    base = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    slot = base["rooms"][0]["cast"][0]["slot"]

    def found(camera, scale, width=None):
        base["rooms"][0]["cast"][0].pop("recordedWidth", None)
        if width is not None:
            base["rooms"][0]["cast"][0]["recordedWidth"] = width
        edit = replace(context["edit"], takes=[replace(k, person_scales=(scale,) if k.id == "R1" else ()) for k in context["edit"].takes])
        res = validate_document({**copy.deepcopy(base), "camera": camera}, edit=edit, library=context["library"])
        assert res.valid
        return [f for f in lint_scene(res.resolved).findings if f.code == "person.enlarged"]
    static = {k: v for k, v in PUSH.items() if k != "travel"} | {"rig": "static"}
    (hit,) = found(PUSH, 1.0)
    zoom = moves.layer_zoom(PUSH, base["rooms"][0]["cast"][0]["mark"], context["edit"].take("R1").frames)
    assert hit.slot == slot and hit.px == round((zoom[-1] - 1) * 100) and hit.first > 0 and hit.last == len(zoom) - 1
    assert found(PUSH, 0.7) == [] and found(static, 1.0) == []           # smaller in the frame, or nothing grows
    assert found(static, 1.3)[0].first == 0
    # the recording as filmed: 720 px were already widened 1.5 times by the ad; more than 1080 gives nothing back
    (narrow,) = found(static, 1.0, 720)
    assert narrow.first == 0 and narrow.px == 50 and "gravação de 720 px" in narrow.detail
    assert found(static, 0.7, 720) == [] and found(static, 1.0, 1080) == []
    assert found(static, 1.3, 2160)[0].px == found(static, 1.3)[0].px == 30


@pytest.mark.parametrize("value, mode, code", [
    (720, "layer", None), (720.0, "layer", "type.invalid"), (True, "layer", "type.invalid"),
    (8, "layer", "value.out_of_range"), (720, "card", "cast.recorded_width_needs_layer")])
def test_the_recorded_width_is_checked_and_leaves_the_room_as_it_was(context, value, mode, code):
    doc = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    doc["rooms"][0]["cast"][0]["mode"] = mode

    def seen():
        return validate_document(copy.deepcopy(doc), edit=context["edit"], library=context["library"])
    plain = seen()
    doc["rooms"][0]["cast"][0]["recordedWidth"] = value
    res = seen()
    assert [i.code for i in res.issues if i.severity == "error"] == ([code] if code else [])
    if code is None:
        a, b = (take_hash(r.resolved, r.resolved.rooms[0], context["words"]) for r in (plain, res))
        assert a == b


def test_the_scale_of_the_person_comes_from_the_layers_with_a_matte():
    from scene3d.validate.edit import EditError, _person_scales
    assert _person_scales(None, "x") == () and _person_scales([{"source": "LOGO", "scale": 3}], "x") == ()
    assert _person_scales([{"source": "LOGO"}, {"matte": "auto", "scale": 0.8}, {"matte": "p"}], "x") == (0.8, 1.0)
    for bad in ({}, [3], [{"matte": "auto", "scale": "1"}]):
        with pytest.raises(EditError):
            _person_scales(bad, "x")
