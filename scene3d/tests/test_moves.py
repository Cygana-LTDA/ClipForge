"""Push-in and orbit (scene3d/validate/moves.py, docs/index.html#cenario-3d-movimentos)."""
import copy
import math

import pytest

from scene3d.builder import impl
from scene3d.lint.projection import Camera
from scene3d.validate import moves
from scene3d.validate import registry as R
from scene3d.validate.document import _Checker, validate_document
from scene3d.validate.issues import Issues
from scene3d.validate.resolve import take_hash

from .conftest import FIXTURES, load_json

W, H = 1080, 1920
PUSH = {"rig": "push-in", "height": 1.35, "focal": 26, "distance": 1.1, "tilt": -4, "travel": 0.6}
ORBIT = {"rig": "orbit", "height": 1.35, "focal": 26, "distance": 1.1, "pivot": -1.6, "angle": 14}
# the rigs open in the registry together with their projection in the N0 (scene3d.lint.projection)
opened = pytest.mark.skipif(not all(R.RIGS[r]["available"] for r in moves.RIGS),
                            reason="os rigs móveis ainda não foram ligados ao N0")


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
    c = _Checker()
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


@opened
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
