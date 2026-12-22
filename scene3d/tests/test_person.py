"""The person in the room (F2): the plane that projects onto the ad's layer rectangle, the framing
of the sheet, the card's refusals, the composition over the room and the render input's `people`."""
import copy

import numpy as np
import pytest

from scene3d.builder.impl import CAST_MODES, DEFERRED, cast_refusal
from scene3d.person import composite, placement
from scene3d.person.footage import Footage, env_overrides
from scene3d.validate.render_input import validate_render_input

from .conftest import FIXTURES, load_json

CAM = {"rig": "static", "height": 1.35, "focal": 26, "distance": 1.1}
MARK = [0.1, 0.0, -1.5]


def test_identity_layer_plane_projects_on_the_frame():
    corners = placement.layer_plane(CAM, MARK, (1080, 1920), 0, 0)
    expected = [(0, 0), (1080, 0), (1080, 1920), (0, 1920)]
    for c, (u, v) in zip(corners, expected):
        pu, pv, depth = placement.project(CAM, c)
        assert abs(pu - u) < 0.05 and abs(pv - v) < 0.05 and depth > 0
    # the plane passes through the mark's depth: the person "stands" where the document says
    d = placement.depth_of(placement.static_camera(CAM), MARK)
    assert all(abs(placement.depth_of(placement.static_camera(CAM), c) - d) < 1e-4 for c in corners)


def test_figure_on_the_mark():
    fig = placement.figure(CAM, MARK, 1.75)
    feet = placement.project(CAM, MARK)
    assert fig["feetV"] == round(feet[1], 1) and fig["topV"] < fig["feetV"]
    assert fig["visibleShare"] == 1.0 and fig["cutAtMetres"] is None
    close = placement.figure({**CAM, "distance": 0.2}, [0.0, 0.0, -0.3], 1.75)
    assert close["cutAtMetres"] is not None and close["visibleShare"] < 1
    with pytest.raises(ValueError):
        placement.layer_plane({**CAM, "rig": "dolly-lateral"}, MARK, (1080, 1920), 0, 0)


def test_card_rules():
    assert set(CAST_MODES) == {"layer", "card"} and ("cast", "card") not in DEFERRED
    assert cast_refusal("layer", "dolly-lateral", False) is None          # the layer never refuses
    assert cast_refusal("card", "static", True) is None
    assert cast_refusal("card", "static", False)[0] == "cast.card_without_footage"
    assert cast_refusal("card", "dolly-lateral", True)[0] == "cast.card_needs_static_camera"


def test_env_overrides(tmp_path):
    assert env_overrides(None) == {}
    with pytest.raises(ValueError):
        env_overrides(["R1"])
    with pytest.raises(ValueError):
        env_overrides([f"R1={tmp_path}"])                 # no matte.json
    (tmp_path / "matte.json").write_text("{}", encoding="utf-8")
    assert env_overrides([f"R1={tmp_path}"]) == {"R1": tmp_path.resolve()}


def _footage(**kw):
    base = dict(take="R1", layer=0, fgr=None, pha=None, base=30, pad=0, lead=0, frames=10, size=(1080, 1920),
                shown=(1080, 1920), x=0, y=0, alpha=None, origin="folder")
    base.update(kw)
    return Footage(**base)


def test_footage_index_holds_the_first_frame():
    f = _footage(pad=5, lead=2)
    assert [f.index(k) for k in (0, 3, 4)] == [30, 30, 31]


def test_over_is_straight_alpha():
    base = np.zeros((4, 4, 3), np.uint8)
    rgb = np.full((2, 2, 3), 200, np.uint8)
    a = np.array([[1.0, 0.5], [0.0, 1.0]], np.float32)
    out = composite.over(base, rgb, a, 1, 1)
    assert out[1, 1, 0] == 200 and out[1, 2, 0] == 100 and out[2, 1, 0] == 0 and out[0, 0, 0] == 0
    # partly outside the frame
    out = composite.over(base, rgb, a, 3, 3)
    assert out[3, 3, 0] == 200
    assert composite.scaled_rect(_footage(shown=(540, 960), x=100, y=200), 540) == (50, 100, 270, 480)


def _input_with_people():
    data = load_json(FIXTURES / "render-input" / "valid" / "look-N3.json")
    room = data["rooms"][0]
    frames = room["frames"]
    data["people"] = [{"room": room["id"], "slot": "leon", "mode": "layer", "sequence": {
        "path": "C:/cache/people/abc/person.json", "sha256": "1" * 64}, "material": {
        "slot": "leon", "mode": "layer", "fgr": "2" * 64, "pha": "3" * 64, "base": 30, "pad": 0, "lead": 0,
        "frames": frames, "size": [1080, 1920], "shown": [1080, 1920], "x": 0, "y": 0, "alpha": None,
        "plane": [[-0.9, 2.6, -1.5], [1.1, 2.6, -1.5], [1.1, -0.9, -1.5], [-0.9, -0.9, -1.5]]}}]
    return data


def test_render_input_people_block():
    base = load_json(FIXTURES / "render-input" / "valid" / "look-N3.json")
    assert not [i for i in validate_render_input(base, check_files=False) if i.severity == "error"]
    data = _input_with_people()
    issues = [i for i in validate_render_input(data, check_files=False) if i.severity == "error"]
    assert not issues, [i.line() for i in issues]
    bad = copy.deepcopy(data)
    bad["people"][0]["material"]["frames"] += 1
    assert any(i.path.startswith("/people/0") for i in validate_render_input(bad, check_files=False)
               if i.severity == "error")
    bad = copy.deepcopy(data)
    bad["people"] = []
    assert any(i.path == "/people" for i in validate_render_input(bad, check_files=False) if i.severity == "error")
    bad = copy.deepcopy(data)
    bad["people"].append(copy.deepcopy(bad["people"][0]))
    assert any(i.severity == "error" for i in validate_render_input(bad, check_files=False))


def test_workbench_leaves_the_shadow_plane_out():
    """Workbench has no ray visibility: the shadow-only plane would draw as a grey panel (N1, N2). The
    layer builds nothing there (no bpy is touched, so this runs outside Blender) and says why."""
    from types import SimpleNamespace

    from scene3d.builder import person
    ctx = SimpleNamespace(engine="workbench", people={"leon": {"mode": "layer"}}, facts={})
    person.layer(ctx, {"slot": "leon", "mode": "layer"})
    assert ctx.facts["cast"] == [{"slot": "leon", "mode": "layer", "shadow": False,
                                  "reason": "o Workbench não desenha a sombra da camada"}]
