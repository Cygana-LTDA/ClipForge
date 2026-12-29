"""Camera projection and the N0 geometric lint."""
import math
import sys

import pytest

from scene3d.lint import geometry
from scene3d.lint.geometry import lint_scene
from scene3d.lint.projection import Camera, blender_camera, camera_at, focal_px
from scene3d.validate.document import validate_document

from .conftest import FIXTURES, ROOT, load_json

VALID = sorted((FIXTURES / "documents" / "valid").glob("*.expected.json"))


def test_focal_is_35mm_equivalent_on_the_diagonal():
    # a 43.27 mm lens on full frame shows the diagonal at 2 x atan(0.5) = 53.13 degrees
    f = focal_px(math.hypot(36, 24), 1080, 1920)
    assert f == pytest.approx(math.hypot(1080, 1920))
    assert 2 * math.degrees(math.atan(math.hypot(540, 960) / focal_px(26, 1080, 1920))) == pytest.approx(79.5, abs=0.1)


def test_blender_settings_give_the_same_field_of_view():
    for w, h in ((1080, 1920), (540, 960)):
        cam = blender_camera(26, w, h)
        assert cam["sensor_fit"] == "VERTICAL"
        assert cam["lens"] * h / cam["sensor_height"] == pytest.approx(focal_px(26, w, h))


def test_projection_basics():
    cam = Camera((0.0, 1.35, 2.4), 0.0, 26)
    u, v, d = cam.project((0.0, 1.35, -0.6), 1080, 1920)
    assert (u, v, d) == pytest.approx((540, 960, 3.0))
    u, v, _ = cam.project((0.0, 1.75, -0.6), 1080, 1920)
    assert v == pytest.approx(960 - focal_px(26, 1080, 1920) * 0.4 / 3.0)
    assert cam.project((0.0, 1.35, 3.0), 1080, 1920)[2] < 0          # behind the lens
    up = Camera((0.0, 1.35, 2.4), 10.0, 26)
    assert up.project((0.0, 1.35, -0.6), 1080, 1920)[1] > 960         # tilting up lowers the subject


def test_static_and_dolly_rigs_project():
    assert camera_at({"rig": "static", "height": 1.2, "focal": 26, "distance": 2.0}, 5, 10).position == (0.0, 1.2, 2.0)
    dolly_cam = {"rig": "dolly-lateral", "height": 1.2, "focal": 26, "distance": 2.0}
    # the dolly needs the room's path (scene3d.lint.dolly): never a silent static camera
    with pytest.raises(ValueError):
        camera_at(dolly_cam, 0, 10)
    from scene3d.lint import dolly
    path = dolly.layout(dolly_cam, [("a", (4.0, 3.0, 2.7), 10)])[0]
    assert camera_at(dolly_cam, 3, 10, path=path).position == (path.x(3), 1.2, 2.0)
    with pytest.raises(NotImplementedError):
        camera_at({**dolly_cam, "rig": "crane"}, 0, 10)


@pytest.mark.parametrize("exp_path", VALID, ids=lambda p: p.name.replace(".expected.json", ""))
def test_lint_fixtures(exp_path, context):
    exp = load_json(exp_path)
    doc = load_json(exp_path.parent / exp["document"])
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    rep = lint_scene(res.resolved, context["words"])
    got = sorted([f.code, f.room, f.slot, f.first, f.last, f.where] for f in rep.findings)
    assert got == sorted(exp["lint"])
    statuses = {s for _, s, _ in rep.checks}
    assert statuses <= {"ok", "aviso"}
    assert ("aviso" in statuses) == bool(exp["lint"])


def test_lint_runs_every_frame(context, monkeypatch):
    doc = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    seen = []
    real = geometry.camera_at

    def spy(cam, i, n, path=None):
        seen.append(i)
        return real(cam, i, n, path=path)
    monkeypatch.setattr(geometry, "camera_at", spy)
    lint_scene(res.resolved)
    # two rooms have one person each: 96 + 120 frames, all of them
    assert len(seen) == 96 + 120


def test_same_rules_as_the_vertical_ad():
    """The caption margin is capface.MARGIN and the zones are the same file (formats/zones.py)."""
    scripts = ROOT / "verticalad" / "scripts" / "legenda"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    capface = pytest.importorskip("capface")
    assert geometry.MARGIN == capface.MARGIN
    assert geometry.zones is capface.zones
    zones = geometry.zones
    assert zones.W == 1080 and zones.H == 1920 and "tiktok" in zones.DESTINATIONS


# ---------------------------------------------------------------- boxes (scene3d.lint.collision)

def _box(at, size, rotation=0.0, scale=1.0, pid="a", parent=None, index=0):
    from scene3d.lint.boxes import Placement
    return Placement(index, pid, None, tuple(at), rotation, scale, tuple(size), "x", parent)


def test_penetration_is_the_shortest_way_out():
    from scene3d.lint import collision as C
    a = _box((0, 0, 0), (1.0, 1.0, 1.0))
    assert C.penetration(a, _box((0.9, 0, 0), (1.0, 1.0, 1.0))) == pytest.approx(0.1)
    assert C.penetration(a, _box((0, 0.95, 0), (1.0, 1.0, 1.0))) == pytest.approx(0.05)      # standing on top
    assert C.penetration(a, _box((1.5, 0, 0), (1.0, 1.0, 1.0))) <= 0
    # the corners of the axis-aligned bounds overlap, the turned boxes do not (separating axis)
    turned = _box((0.95, 0, 0.95), (1.0, 1.0, 1.0), rotation=45)
    assert C.penetration(a, turned) <= 0 < C.penetration(a, _box((0.95, 0, 0.95), (1.0, 1.0, 1.0)))


def test_parents_children_and_siblings_are_never_an_overlap():
    from scene3d.lint import collision as C
    rack, unit, other = _box((0, 0, 0), (1, 1, 1), pid="rack"), _box((0, 0, 0), (1, 1, 1), pid="u", parent="rack"), \
        _box((0, 0, 0), (1, 1, 1), pid="v", parent="rack")
    grandchild = _box((0, 0, 0), (1, 1, 1), pid="g", parent="u")
    by_id = {p.id: p for p in (rack, unit, other, grandchild)}
    assert all(C.related(a, b, by_id) for a, b in ((rack, unit), (unit, other), (grandchild, rack)))
    assert not C.related(rack, _box((0, 0, 0), (1, 1, 1), pid="solto"), by_id)


def test_a_panel_may_be_set_into_the_wall_a_standing_box_may_not():
    from scene3d.lint import collision as C
    size = [4.0, 3.0, 2.7]
    assert C.wall_crossings(_box((0, 1.3, -2.95), (0.5, 0.4, 0.5)), size) == []             # 15 of 40 cm, hung
    (wall, depth, _), = C.wall_crossings(_box((0, 0.0, -2.95), (0.5, 0.4, 0.5)), size)      # the same, on the floor
    assert wall == "parede do fundo" and depth == pytest.approx(0.15)
    assert C.wall_crossings(_box((0, 0.0, -0.1), (0.5, 0.4, 0.5)), size) == []              # z = 0 is the open wall
    assert [w for w, _, _ in C.wall_crossings(_box((0, 2.0, -1), (0.2, 0.2, 1.6)), size)] == ["teto"]


def test_the_crossing_says_whether_the_cut_is_in_the_frame(context):
    doc = load_json(FIXTURES / "documents" / "valid" / "box-warnings.json")
    desk = doc["rooms"][0]["props"][0]

    def detail():
        res = validate_document(doc, edit=context["edit"], library=context["library"])
        return next(i.message for i in res.issues if i.code == "prop.box_out_of_room")
    assert "aparece no quadro" in detail()
    desk["at"] = [-1.3, 0.0, -0.4]              # the side wall near the camera is outside a 26 mm frame
    assert "fora do quadro" in detail()


def test_out_of_frame_is_not_the_same_as_cut_by_the_edge():
    from scene3d.lint import collision as C
    from scene3d.lint.boxes import corners
    from scene3d.lint.projection import Camera
    cam = Camera((0.0, 1.35, 1.0), 0.0, 26.0)          # 2 m to z = -1: the frame shows x within 0.82 m
    def view(at, size=(0.4, 0.02, 0.4), margin=0.0):
        return C.frame_view(cam, corners(_box(at, size)), margin)
    assert view((0.0, 1.0, -1.0)) == "in"
    assert view((0.8, 1.0, -1.0)) == view((-0.8, 1.0, -1.0)) == "cut"
    assert view((1.2, 1.0, -1.0)) == "right" and view((-1.2, 1.0, -1.0)) == "left"
    assert view((0.0, 3.2, -1.0)) == "above" and view((0.0, -1.0, -1.0)) == "below"
    assert view((0.0, 1.0, 2.0)) == "behind"
    # 1 cm of the box is in the frame (about 7 px): out for the margin of the warning
    assert view((1.01, 1.0, -1.0)) == "cut" and view((1.01, 1.0, -1.0), margin=C.OUT_MARGIN_PX) == "right"
    # a long box beside the lens enters the frame far away; its near corners are behind the camera
    assert view((1.0, 1.0, -1.0), (0.4, 6.0, 0.4)) == "cut"
    # a wall-sized box covers the whole frame with every corner outside it
    assert view((0.0, -3.0, -1.0), (9.0, 0.02, 9.0)) == "cut"


def test_what_hangs_on_a_prop_out_of_frame_is_not_repeated(context):
    doc = load_json(FIXTURES / "documents" / "valid" / "box-warnings.json")
    props = doc["rooms"][0]["props"]
    rack = next(p for p in props if p.get("id") == "rack")
    rack["at"] = [1.0, 0.0, 0.0]
    doc["camera"]["distance"] = -1.0                   # the camera inside the room, past the rack
    res = validate_document(doc, edit=context["edit"], library=context["library"])
    out = [i.path for i in res.issues if i.code == "prop.out_of_frame"]
    assert f"/rooms/0/props/{props.index(rack)}" in out
    child = next(j for j, p in enumerate(props) if p.get("parent") == "rack")
    assert f"/rooms/0/props/{child}" not in out
