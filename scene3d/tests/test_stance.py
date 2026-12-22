"""The shadow of the room follows the soles (scene3d/person/stance.py, docs/index.html#cenario-3d-sombra-contato):
only with contactShadow, one smooth value per frame, nothing invented when the feet are not reliable."""
import numpy as np
import pytest

from scene3d.builder import person as builder_person
from scene3d.checks import feet
from scene3d.person import footage, placement, stance
from scene3d.person.footage import CastFootage, Footage
from scene3d.validate.render_input import validate_render_input

from .conftest import FIXTURES, load_json

CAMERA = {"rig": "static", "height": 1.35, "focal": 26, "distance": 1.1}
MARK = [-0.2, 0.0, -1.45]
FIG = placement.figure(CAMERA, MARK, 1.75)
N = 200


def _footage(tmp_path=None, **kw) -> Footage:
    return Footage(**{**dict(take="R1", layer=0, fgr=None, pha=None, base=0, pad=0, lead=0, frames=N, size=(1080, 1920),
                             shown=(544, 966), x=149, y=706, alpha=None, origin="folder"), **kw})


def _follow(rise, lost=(), camera=CAMERA):
    """`rise` px of the soles above the mark at each frame (the head goes along, as when she steps back)."""
    rise = np.broadcast_to(np.asarray(rise, float), (N,))
    rows, height = FIG["feetV"] - rise, np.full(N, FIG["pixelHeight"])
    rows[list(lost)] = height[list(lost)] = np.nan
    return stance.follow(_footage(), camera, MARK, soles=(rows, height))


def _starts(followed):
    return stance.start_rows(followed, CAMERA, MARK)


def test_the_shadow_starts_at_the_soles_when_she_steps_back():
    rise = 35 * (1 - np.cos(np.linspace(0, 2 * np.pi, N))) / 2        # 35 px back and forth, as in the real recording
    followed, note = _follow(rise)
    assert note is None and np.abs(_starts(followed) - (FIG["feetV"] - rise)).max() < 2.5
    still, _ = _follow(0)
    assert np.allclose(still["scale"], 1, atol=1e-3) and len(still["scale"]) == N


@pytest.mark.parametrize("case", ["ruido", "pe-levantado", "troca-de-apoio", "sapato-perdido", "sem-pes", "salto"])
def test_the_value_never_trembles_nor_jumps(case):
    rise, lost = np.zeros(N), ()
    if case == "ruido":
        rise = np.random.default_rng(1).normal(0, 2, N)
    elif case == "pe-levantado":
        rise[90:96] = 25                                               # shorter than the time a new level needs
    elif case == "troca-de-apoio":
        rise[100:] = 37
    elif case == "sapato-perdido":
        rise[100:112] = 60
    elif case == "sem-pes":
        lost = range(100, 140)
    elif case == "salto":
        rise[100:120] = 150 * np.sin(np.linspace(0, np.pi, 20))
    followed, note = _follow(rise, lost)
    at = _starts(followed)
    assert np.abs(np.diff(at)).max() < 3 and np.abs(np.diff(at, 2)).max() < 0.5       # px per frame, px per frame²
    if case == "troca-de-apoio":
        assert abs(at[-1] - (FIG["feetV"] - 37)) < 1 and abs(at[80] - FIG["feetV"]) < 1
    else:
        assert np.abs(at - FIG["feetV"]).max() < (2 if case == "ruido" else 1)         # the last good value holds
    assert (note is None) == (case == "ruido")
    if note:
        assert "segura o último valor bom" in note


def test_a_shoe_lost_for_long_is_reported_when_the_shadow_follows_the_wrong_sole():
    """The matte loses the shoe for 60 frames: after the hold, the shadow goes up to the ankle, and says so."""
    lost = np.zeros(N)
    lost[80:140] = 60
    followed, note = _follow(lost)
    assert _starts(followed)[125] < FIG["feetV"] - 50 and "confira se o recorte perdeu o sapato" in note
    step = np.zeros(N)
    step[100:] = 37                                                    # a real change of the standing foot
    short = np.zeros(N)
    short[100:112] = 60
    forward = np.zeros(N)
    forward[80:] = -60                                                 # the sole comes down on the image
    for rise in (step, short, forward):
        assert "sapato" not in (_follow(rise)[1] or "")


def test_without_reliable_feet_the_shadow_stays_on_the_mark():
    for followed, note in (_follow(0, lost=range(90, N)), _follow(150)):
        assert followed is None and note.startswith("a sombra da sala fica na marca")
    assert "da marca" in _follow(150)[1] and "do take" in _follow(0, lost=range(90, N))[1]


def test_the_sheet_covers_the_same_layer_from_the_camera():
    """Every row, at the scale of any frame, projects where the flat plane put it."""
    f = _footage()
    plane = placement.layer_plane(CAMERA, MARK, f.shown, f.x, f.y)
    followed, _ = _follow(np.linspace(0, 30, N))
    x0, y0, x1, y1 = placement.layer_rect(f.shown, f.x, f.y)
    rows = builder_person.sheet_rows(plane, followed)
    assert [r[0] for r in rows] == [r[0] for r in followed["rows"]] and rows[0][0] == 0 and rows[-1][0] == 1
    for scale in (followed["scale"][0], followed["scale"][-1]):
        for t, left, right in rows:
            for corner, u in ((left, x0), (right, x1)):
                got = placement.project(CAMERA, [followed["eye"][i] + corner[i] * scale for i in range(3)])
                assert got[0] == pytest.approx(u, abs=0.1) and got[1] == pytest.approx(y0 + (y1 - y0) * t, abs=0.1)


def test_only_contact_shadow_changes_the_material(monkeypatch, tmp_path):
    f = tmp_path / "x.mp4"
    f.write_bytes(b"x")
    calls = []
    monkeypatch.setattr(stance, "_soles", lambda foot: calls.append(1) or (np.full(N, FIG["feetV"]), np.full(N, FIG["pixelHeight"])))
    base = dict(room="a", slot="leon", mode="layer", take="R1", mark=MARK, height=None, footage=_footage(fgr=f, pha=f))
    off = footage.material(CastFootage(**base), CAMERA)
    on = footage.material(CastFootage(**base, contact=True), CAMERA)
    assert "follow" not in off and calls == [1] and set(on) - set(off) == {"follow"}
    assert {k: on[k] for k in off} == off


def _input(people):
    data = load_json(FIXTURES / "render-input" / "valid" / "proof-N4.json")
    room = data["rooms"][0]
    sha = "0" * 64
    data["people"] = [{"room": room["id"], "slot": "leon", "mode": "layer", "sequence": {"path": "C:/x/person.json", "sha256": sha},
                       "material": {"slot": "leon", "mode": "layer", "fgr": sha, "pha": sha, "base": 0, "pad": 0, "lead": 0,
                                    "frames": room["frames"], "size": [1080, 1920], "shown": [544, 966], "x": 149, "y": 706,
                                    "alpha": None, "plane": [[0, 1, -1]] * 4, **people}}]
    return data, room["frames"]


@pytest.mark.parametrize("change, ok", [
    (None, True), ({}, True), ({"scale": [1.0]}, False), ({"scale": "1"}, False), ({"eye": [0, 1]}, False),
    ({"rows": [[0, 1.0]]}, False), ({"rows": [[0, 1.0], [0.9, 1.0]]}, False), ({"rows": [[0, 1.0], [1, 9.0]]}, False),
    ({"extra": 1}, False),
])
def test_the_render_input_validates_follow(change, ok):
    data, frames = _input({})
    if change is not None:
        follow = {"eye": [0, 1.35, 1.1], "rows": [[0, 1.0], [0.8, 1.04], [1, 1.04]], "scale": [1.0] * frames}
        data["people"][0]["material"]["follow"] = {**follow, **change}
    found = [i for i in validate_render_input(data) if "/follow" in i.path]
    assert (not found) == ok


def test_the_boards_measure_from_where_the_shadow_starts():
    alphas = {}
    for k in range(6):
        a = np.zeros((640, 360), np.float32)
        a[round(FIG["topV"] / 3):round((FIG["feetV"] - 36) / 3), 120:170] = 1
        alphas[k] = a
    late = feet.feet_shadow(alphas, FIG, 1.75, None)
    assert late["gapRuns"] == [[0, 5]] and "person fit" in late["flags"][0]
    followed = feet.feet_shadow(alphas, FIG, 1.75, {"strength": 0.6, "direction": (0, 0.35)}, starts=[FIG["feetV"] - 36] * 6)
    assert followed["gapRuns"] == [] and followed["flags"] == []
