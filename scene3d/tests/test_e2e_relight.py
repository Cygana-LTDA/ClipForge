"""The light on the person, measured in a real render (Blender 5.2.6, the desktop's RX): CLIPFORGE_SCENE3D_E2E=1.

The E2E room with its ceiling lamp off for a while and a blackout (docs/index.html#cenario-3d-luz-pessoa): the
gain falls with the lamp to what the room itself keeps, comes back whole and is zero in the blackout; the same
room gives the same numbers again."""
import os

import numpy as np
import pytest

from scene3d.builder import looks, plan, probe
from scene3d.render import pipeline, relight

from .conftest import load_json
from .person_piece import make_piece

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1",
                                reason="render real com o Blender: CLIPFORGE_SCENE3D_E2E=1, no desktop")


def _change(scene):
    room = scene["rooms"][0]
    room["events"] = [{"at": 1.0, "do": "off", "target": "teto-fluorescente", "duration": 1.0},
                      {"at": 3.0, "do": "blackout", "duration": 0.2}]
    room["cast"][0]["relight"] = True


def test_the_person_gets_the_light_of_the_room(tmp_path):
    doc, words = make_piece(tmp_path / "peca", _change, still=True)

    def render(name):
        return pipeline.render(pipeline.Request(document=doc, profile="N3", frames=[0, 45], out_dir=tmp_path / name, words=words,
                                                cache=False, log=lambda m: print("   ", m)))
    made = render("a")
    entry, = made["relight"]
    gains = np.array(relight.unpack(entry["gains"]))
    assert entry["source"] == "probe"
    assert (gains[:30] == 255).all() and (gains[60:90] == 255).all() and (gains[90:96] == 0).all()
    dark = gains[45]
    print(f"   lâmpada apagada: ganho {dark.tolist()}")
    assert (gains[30:60] == dark).all() and probe.FLOOR <= dark.min() and dark.max() < 100, "escura, mas não some"
    again, = render("b")["relight"]
    assert np.abs(np.array(relight.unpack(again["gains"])) - gains).max() <= 2
    # next to the estimate of the sketch, which only knows the watts
    room, look = load_json(doc)["rooms"][0], load_json(doc)["look"]["preset"]
    weights = {lt["preset"]: plan.PRESET_WATTS[lt["preset"]] * looks.power(look, lt["preset"]) for lt in room["lights"]}
    guess = plan.light_factor({k: [0.0] for k in weights}, weights, 0) ** (1 / relight.DISPLAY_GAMMA) * 255
    print(f"   estimativa do N1/N2: {guess:.0f}")
