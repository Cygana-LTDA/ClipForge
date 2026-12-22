"""The contact shadow in the Cenário 3D (docs/index.html#cenario-3d-sombra-contato): the document's switch
means the same here and in the ad, it drops an approval, the boards draw it
under the person, and «pés × sombra» sees the frames where the soles leave the row the shadow starts at."""
import json
import shutil
from types import SimpleNamespace

import numpy as np
import pytest

from scene3d.approval import hashes
from scene3d.checks import feet
from scene3d.person import adlink, composite, placement
from scene3d.person.footage import Footage
from scene3d.validate.document import validate_document

from .conftest import FIXTURES, load_json

CAMERA = {"rig": "static", "height": 1.35, "focal": 26, "distance": 1.6}
FIG = placement.figure(CAMERA, [0.0, 0.0, -1.6], 1.75)
CONTACT = {"strength": 0.6, "direction": (0.0, 0.35)}


def figure(rise: float = 0.0, size=(360, 640)) -> np.ndarray:
    """A standing person as the camera sees them on the mark, `rise` output pixels above it."""
    w, h = size
    s = h / 1920
    a = np.zeros((h, w), np.float32)
    top, sole, c = (FIG["topV"] - rise) * s, (FIG["feetV"] - rise) * s, FIG["centerU"] * s
    half = (sole - top) * 0.13
    leg = round(top + (sole - top) * 0.55)
    a[round(top):leg, round(c - half):round(c + half)] = 1
    for side in (-1, 1):
        a[leg:round(sole), round(c + side * half * 0.6 - half * 0.3):round(c + side * half * 0.6 + half * 0.3)] = 1
    return a


def _document(folder, contact=None):
    shutil.copyfile(FIXTURES / "edit" / "edit.json", folder / "edit.json")
    data = load_json(FIXTURES / "documents" / "valid" / "pilot-layer.json")
    data["timing"]["edit"] = "edit.json"
    if contact is not None:
        data["rooms"][0]["cast"][0]["contactShadow"] = contact
    path = folder / "scene.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path, data


@pytest.mark.parametrize("value", [
    True, False, {}, {"strength": 0}, {"strength": 1, "direction": [-1, 1]}, {"direction": [0, 0.5]},
    None, 1, "sim", [], {"strength": 1.1}, {"strength": True}, {"strength": "1"}, {"direction": [0]},
    {"direction": [0, 2]}, {"direction": "0,1"}, {"color": 1},
])
def test_the_document_and_the_ad_accept_the_same_values(tmp_path, context, value):
    path, data = _document(tmp_path)
    data["rooms"][0]["cast"][0]["contactShadow"] = value
    valid = validate_document(data, doc_path=path, library=context["library"]).valid
    try:
        adlink.contact_shadow().settings(value)
        drawn = value is not None                       # null is «absent» to the ad; the document has no null
    except ValueError:
        drawn = False
    assert valid == drawn


def test_the_switch_keeps_the_room_and_drops_the_approval(tmp_path, context):
    """Without a recording there is no shadow to move: Blender's frames do not change (same take hash, same
    cache); what the user approved does. With one, test_stance.py: the shadow follows the soles."""
    seen = []
    for contact in (None, False, True, {"strength": 0.3}):
        path, _ = _document(tmp_path, contact)
        [room, *_] = hashes.current(path, words=context["words_path"], library=context["library"]).values()
        seen.append((room["takeHash"], room["editTake"]))
    assert len({t for t, _ in seen}) == 1
    assert seen[0] == seen[1] and seen[0][1] == hashes.edit_take_hash(tmp_path / "edit.json", "R1")
    assert len({e for _, e in seen}) == 3


def _footage(**kw) -> Footage:
    return Footage(**{**dict(take="R1", layer=0, fgr=None, pha=None, base=0, pad=0, lead=0, frames=1, size=(1080, 1920),
                             shown=(1080, 1920), x=0, y=0, alpha=None, origin="folder"), **kw})


@pytest.mark.parametrize("width", [540, 1080])
def test_the_boards_darken_the_floor_at_the_soles(width):
    size = (width, width * 16 // 9)
    alpha = figure(size=size)
    room = np.full((size[1], size[0], 3), 160, np.uint8)
    person = {0: (np.full((*alpha.shape, 3), 230, np.uint8), alpha)}
    plain = composite.composite(room, _footage(), 0, person)
    dark = composite.composite(room, _footage(), 0, person, CONTACT)
    sole, c = round(FIG["feetV"] * width / 1080), round(FIG["centerU"] * width / 1080)
    drop = plain.astype(int)[..., 0] - dark.astype(int)[..., 0]
    assert drop[sole:sole + width // 100, c - width // 8:c + width // 8].max() > 40
    assert (drop[alpha == 1] == 0).all()                                  # under the person, never over
    assert drop[: int(FIG["topV"] * width / 1080)].max() == 0 and drop.min() >= 0
    # the ad computes it at 1/3 of 1080 x 1920: at the delivery size the two are the same drawing
    if width == 1080:
        small = alpha.reshape(640, 3, 360, 3).mean(axis=(1, 3))
        want = adlink.contact_shadow().shadow(small, **CONTACT, floor=640) * 160
        got = drop.reshape(640, 3, 360, 3).mean(axis=(1, 3))
        outside = small == 0
        assert np.abs(want - got)[outside].max() < 6 and np.abs(want - got)[outside].mean() < 0.1


def test_a_cut_person_and_a_card_have_no_contact_shadow():
    room = np.full((960, 540, 3), 160, np.uint8)
    alpha = np.zeros((960, 540), np.float32)
    alpha[300:, 200:340] = 1                                               # reaches the end of the recording
    assert (composite.with_contact(room, alpha, 0, 0, CONTACT) == room).all()
    scene = SimpleNamespace(rooms=[SimpleNamespace(id="a", data={"cast": [{"slot": "leon", "contactShadow": True}]})])
    layer, card = (SimpleNamespace(room="a", slot="leon", mode=m) for m in ("layer", "card"))
    assert composite.contact_of(scene, layer) == CONTACT and composite.contact_of(scene, card) is None
    del scene.rooms[0].data["cast"][0]["contactShadow"]
    assert composite.contact_of(scene, layer) is None


def test_feet_on_the_mark_have_no_gap():
    r = feet.feet_shadow({k: figure() for k in range(5)}, FIG, 1.75, None)
    assert abs(r["gapPx"]) <= 3 and r["gapRuns"] == [] and r["flags"] == [] and r["contact"] is False


def test_a_floating_stretch_is_found_with_or_without_the_contact_shadow():
    metre = FIG["pixelHeight"] / 1.75
    alphas = {k: figure(rise=0.15 * metre if 10 <= k < 20 or k == 25 else 0) for k in range(30)}
    r = feet.feet_shadow(alphas, FIG, 1.75, None)
    assert r["gapRuns"] == [[10, 19]] and abs(r["gapPx"]) <= 3             # the median of the take hides it
    assert r["worst"][2] == pytest.approx(-0.15, abs=0.02)
    [flag] = r["flags"]
    assert "acima de onde a sombra da sala começa, nos quadros 10-19" in flag and "person fit" in flag
    with_it = feet.feet_shadow(alphas, FIG, 1.75, CONTACT)
    assert with_it["gapRuns"] == [[10, 19]] and with_it["flags"] == [flag]


def test_a_stretch_without_feet_is_reported_only_when_they_were_expected():
    gone = figure()
    gone[round(FIG["feetV"] / 3) - 40:] = 0
    gone[round(FIG["feetV"] / 3) - 60:, 100:260] = 1                       # legs that leave by the bottom edge
    alphas = {k: gone if 5 <= k < 12 else figure() for k in range(20)}
    r = feet.feet_shadow(alphas, FIG, 1.75, CONTACT)
    assert r["noFeetRuns"] == [[5, 11]] and "não sai neles" in r["flags"][0]
    waist = {**FIG, "cutAtMetres": 0.8}
    for fig in (waist, None):                                              # framed at the waist; moving camera
        r = feet.feet_shadow(alphas, fig, 1.75, CONTACT)
        assert r["noFeetRuns"] == [] and r["gapPx"] is None and r["flags"] == []
