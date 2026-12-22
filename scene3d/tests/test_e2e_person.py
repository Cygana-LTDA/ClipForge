"""The recorded person in a real render (Blender 5.2.6, the desktop's RX): CLIPFORGE_SCENE3D_E2E=1.

A synthetic recording with its matte (tests/person_piece.py) goes through scene3d.render:

- N1 (Workbench): the shadow-only plane leaves no trace, so the pixels are those of the clean plate.
- N5 (Cycles, delivery quality): the room darkens under the person and nowhere brightens; this is the
  level that judges the shadow, and the versioned room alone has no person to cast it.
"""
import os

import numpy as np
import pytest

from scene3d.person import media, placement
from scene3d.render import pipeline

from .conftest import load_json
from .person_piece import make_piece

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1",
                                reason="render real com o Blender: CLIPFORGE_SCENE3D_E2E=1, no desktop")


@pytest.fixture(scope="module")
def piece(tmp_path_factory):
    return make_piece(tmp_path_factory.mktemp("peca"), still=True)


def _render(piece, out, profile, **kw):
    doc, words = piece
    return pipeline.render(pipeline.Request(document=doc, profile=profile, out_dir=out, words=words, cache=False,
                                            log=lambda m: print("   ", m), **kw))


def test_n1_has_no_grey_panel(piece, tmp_path):
    person = _render(piece, tmp_path, "N1", frames=[0, 40])
    clean = _render(piece, tmp_path, "N1", frames=[0, 40], clean_plate=True)
    assert person["rooms"][0]["takeHash"] != clean["rooms"][0]["takeHash"], "a gravação entra no hash"
    assert [f["pixelSha256"] for f in person["frames"]] == [f["pixelSha256"] for f in clean["frames"]]


def test_n5_has_the_shadow_of_the_person(piece, tmp_path):
    span = [10, 12]
    person = _render(piece, tmp_path, "N5", range_=span)
    clean = _render(piece, tmp_path, "N5", range_=span, clean_plate=True)
    a, b = (media.decode_range(m["mp4"], 0, 1)[0].astype(np.float32).mean(axis=2) for m in (person, clean))
    scene = load_json(piece[0])
    mark = scene["rooms"][0]["cast"][0]["mark"]
    fig = placement.figure(scene["camera"], mark, 1.75)
    u, v = int(fig["centerU"]), int(fig["feetV"])
    feet = np.s_[max(0, v - 60):v + 60, max(0, u - 200):u + 200]
    diff = b - a
    print(f"   sombra: {float((diff > 4).mean()):.2%} do quadro, pés {float(diff[feet].mean()):.2f} níveis, "
          f"clareou {float((diff < -8).mean()):.3%}")
    assert (diff > 4).mean() > 0.002 and diff[feet].mean() > 1.0
    assert (diff < -8).mean() < 0.001                     # a shadow never lights the room
