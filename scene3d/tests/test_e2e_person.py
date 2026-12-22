"""The recorded person in a real render (Blender 5.2.6, the desktop's RX): CLIPFORGE_SCENE3D_E2E=1.

A synthetic recording with its matte (tests/person_piece.py) goes through scene3d.render:

- N1 (Workbench): the shadow-only plane leaves no trace, so the pixels are those of the clean plate.
"""
import os

import pytest

from scene3d.render import pipeline

from .person_piece import make_piece

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1",
                                reason="render real com o Blender: CLIPFORGE_SCENE3D_E2E=1, no desktop")


@pytest.fixture(scope="module")
def piece(tmp_path_factory):
    return make_piece(tmp_path_factory.mktemp("peca"))


def _render(piece, out, profile, **kw):
    doc, words = piece
    return pipeline.render(pipeline.Request(document=doc, profile=profile, out_dir=out, words=words, cache=False,
                                            log=lambda m: print("   ", m), **kw))


def test_n1_has_no_grey_panel(piece, tmp_path):
    person = _render(piece, tmp_path, "N1", frames=[0, 40])
    clean = _render(piece, tmp_path, "N1", frames=[0, 40], clean_plate=True)
    assert person["rooms"][0]["takeHash"] != clean["rooms"][0]["takeHash"], "a gravação entra no hash"
    assert [f["pixelSha256"] for f in person["frames"]] == [f["pixelSha256"] for f in clean["frames"]]
