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
    """The caption margin is capface.MARGIN and the zones are zones.py of the ad."""
    scripts = ROOT / "skills" / "clipforge-vertical-ad" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    capface = pytest.importorskip("capface")
    assert geometry.MARGIN == capface.MARGIN
    zones = geometry.zones_module()
    assert zones.W == 1080 and zones.H == 1920 and "tiktok" in zones.DESTINATIONS
