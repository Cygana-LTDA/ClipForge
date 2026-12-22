"""The occlusion mask in a real render (Blender 5.2.6, the desktop's RX): CLIPFORGE_SCENE3D_E2E=1.

The E2E room with a turned counter between the person and the camera (docs/index.html#cenario-3d-frente):

- the white starts at the front edge of the top, where the N0 projection puts it, at any rotation;
- the inside is a full 255 (nothing of the person shows through the counter) and it repeats bit for bit;
- the room itself is the one a document without `front` renders: the field changes nothing in it.
"""
import os
from pathlib import Path

import numpy as np
import pytest

from scene3d.lint import boxes
from scene3d.lint.projection import camera_at
from scene3d.person import media
from scene3d.render import masks, pipeline
from scene3d.validate.document import validate_file

from .person_piece import make_piece

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1",
                                reason="render real com o Blender: CLIPFORGE_SCENE3D_E2E=1, no desktop")

COUNTER = {"id": "balcao", "procedural": "balcao", "at": [0.1, 0, -0.85], "dims": [1.5, 0.45, 0.97], "rotation": 6}
# The edge of the top has a chamfer of a few millimetres, which belongs to the front and stays white.
EDGE_PX = 4


def _render(folder, out, **change):
    def edit(scene):
        scene["rooms"][0]["props"].append({**COUNTER, **change})
    doc, words = make_piece(folder, edit, still=True)
    return doc, pipeline.render(pipeline.Request(document=doc, profile="N3", frames=[0], out_dir=out, words=words,
                                                 cache=False, log=lambda m: print("   ", m)))


def test_the_mask_starts_at_the_front_edge(tmp_path):
    doc, made = _render(tmp_path / "a", tmp_path / "out-a", front=True)
    mask = masks.read(made["masks"][0]["file"])
    scene = validate_file(doc).resolved
    top = next(pl for pl in boxes.placements(scene.rooms[0].data, scene.library) if pl.id == "balcao")
    cam = camera_at(scene.data["camera"], 0, 1)
    # the two front corners of the top, by the N0 projection: the two nearest the camera
    near = sorted((c for c in boxes.corners(top) if abs(c[1] - top.top) < 1e-6), key=lambda c: -c[2])[:2]
    (u0, v0, _), (u1, v1, _) = sorted(cam.project(c, 1080, 1920) for c in near)
    assert abs(v1 - v0) > 10, "o giro inclina a borda no quadro"
    worst = 0.0
    for u in np.linspace(max(u0, 0) + 40, min(u1, 1080) - 40, 9):
        column = mask[:, int(u)]
        edge = float(np.argmax(column >= 0.5))
        worst = max(worst, abs(edge - (v0 + (v1 - v0) * (u - u0) / (u1 - u0))))
        inside = column[int(edge) + 3:int(edge) + 300]
        assert inside.min() == 1.0, "o móvel fica inteiro branco"
        assert column[:int(edge) - 3].max() == 0.0, "nada acima da borda da frente"
    print(f"   borda da frente: pior distância até a projeção {worst:.1f} px")
    assert worst <= EDGE_PX

    _, again = _render(tmp_path / "b", tmp_path / "out-b", front=True)
    assert again["masks"][0]["sha256"] == made["masks"][0]["sha256"]
    _, plain = _render(tmp_path / "c", tmp_path / "out-c")
    assert "masks" not in plain
    # EEVEE repeats within a level or so, not bit for bit
    a, b = (media.read_image(Path(m["frames"][0]["file"])).astype(int) for m in (plain, made))
    assert np.abs(a - b).max() <= 3, "a sala não muda com o campo"
