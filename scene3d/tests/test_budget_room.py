"""A room close to the budget limit, with the real assets of the catalog (fixtures/e2e/sala-orcamento.json).

It is the heavy end of the scale: `sala-servidor.json` uses about a third of the texture budget. The first
test needs no Blender and keeps the fixture inside the warning band when the catalog changes. The other
(CLIPFORGE_SCENE3D_E2E=1) renders one frame per GPU engine: the room the validator accepts at the limit
really fits the card, and what Blender measures stays under what the validator counted.
"""
import os

import pytest

from scene3d.library.catalog import load_library
from scene3d.render import pipeline
from scene3d.validate import registry as R
from scene3d.validate.document import validate_file

from .conftest import FIXTURES

SCENE = FIXTURES / "e2e" / "sala-orcamento.json"
WORDS = FIXTURES / "edit" / "words.json"


def test_the_room_sits_between_the_warning_and_the_limit():
    res = validate_file(SCENE, library=load_library())
    assert res.resolved is not None, [i.line() for i in res.issues]
    assert [i.code for i in res.issues] == ["budget.vram_near_limit"]
    budget = res.resolved.rooms[0].budget
    for unit, limits in R.ROOM_BUDGET.items():
        assert limits["warning"] < budget[unit] < limits["error"], (unit, budget[unit])
    # near means near: 90% of the texture limit, where VRAM decides if the render fits
    assert budget["texture2k"] >= 0.9 * R.ROOM_BUDGET["texture2k"]["error"]


@pytest.mark.render
@pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1",
                    reason="render real com o Blender: CLIPFORGE_SCENE3D_E2E=1, no desktop")
@pytest.mark.parametrize("profile", ["N3", "N4"])
def test_the_heavy_room_renders(profile, tmp_path):
    budget = validate_file(SCENE, library=load_library()).resolved.rooms[0].budget
    m = pipeline.render(pipeline.Request(document=SCENE, profile=profile, out_dir=tmp_path, words=WORDS, frames=[0],
                                         cache=False, log=lambda msg: print("   ", msg)))
    facts = m["session"]["rooms"][0]
    print(f"   {profile}: {m['seconds']:.1f} s, quadro {m['frames'][0]['seconds']} s, {facts['triangles']} triângulos, "
          f"{facts['texture2k']} equivalentes 2k ({m['frames'][0]['file']})")
    assert facts["triangles"] <= budget["triangles"] and facts["texture2k"] <= budget["texture2k"] + 1e-6
    # most of what was counted is really there: a fixture that loads little would prove nothing
    assert facts["triangles"] >= 0.8 * budget["triangles"] and facts["texture2k"] >= 0.8 * budget["texture2k"]
