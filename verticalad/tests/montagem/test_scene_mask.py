"""The furniture of a 3D room in front of the filmed person (scene_mask.py): the room's own pixels go back
over her where the mask of `props[].front` is white (docs/index.html#cenario-3d-frente)."""
import hashlib
import json
import subprocess

import numpy as np
import pytest

import base_stage
import layer_matte
import scene_mask
import take_plates
from test_contact_shadow import needs_ffmpeg, plate, room_edit

pytestmark = pytest.mark.render       # FFmpeg de verdade: fora da validação rápida

COUNTER = [{"id": "balcao", "procedural": "balcao", "front": True}]


def edit_with(tmp_path, props, contact=None, edge=1000, mask=True):
    """room_edit() with furniture in the scene document and, with `mask`, the file its render leaves: white
    from output row `edge` down, and half white on the row above."""
    ed = room_edit(tmp_path, contact)
    path = tmp_path / "scene.json"
    scene = json.loads(path.read_text(encoding="utf-8"))
    scene["rooms"][0]["props"] = props
    path.write_text(json.dumps(scene), encoding="utf-8")
    manifest = ed.sources["SALA"].path.with_suffix(".render.json")
    manifest.unlink(missing_ok=True)
    if mask:
        png = tmp_path / f"mascara-{edge}.png"
        a = np.zeros((1920, 1080), np.uint8)
        a[edge:], a[edge - 1] = 255, 128
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "1080x1920", "-i", "-",
                        "-frames:v", "1", str(png)], input=a.tobytes(), check=True)
        manifest.write_text(json.dumps({"masks": [{"room": "sala", "file": str(png), "sha256": hashlib.sha256(
            png.read_bytes()).hexdigest()}]}), encoding="utf-8")
    return ed


@needs_ffmpeg
@pytest.mark.parametrize("contact", [None, True])
def test_the_counter_covers_the_person(tmp_path, contact):
    key, bare = plate(edit_with(tmp_path, [], contact), tmp_path, "sem")
    front_key, front = plate(edit_with(tmp_path, COUNTER, contact), tmp_path, "com")
    assert front_key != key and len(front) == len(bare)
    room = int(bare[0, 1000, 50])                                        # the white room, away from the person
    assert room > 250
    for n in (0, len(front) - 1):
        assert np.abs(front[n, :996].astype(int) - bare[n, :996]).max() <= 3, "acima do tampo nada muda"
        assert front[n, 1004:].min() >= room - 3, "abaixo da borda só a sala, sem a sombra de contato"
        assert bare[n, 1100:1500, 500:580].max() < room - 5, "sem a máscara a pessoa aparece ali"
        middle = np.mean([bare[n, 990, 540], room])
        assert abs(front[n, 999, 540] - middle) < 8, "a borda guarda a cobertura parcial"


@needs_ffmpeg
def test_only_furniture_in_front_changes_the_keys(tmp_path):
    def keys(props, **kw):
        ed = edit_with(tmp_path, props, **kw)
        (_, _, _, key, _), = take_plates.plate_jobs(ed, tmp_path, {0})
        return base_stage.base_receipt(ed, tmp_path).key, json.dumps(key)
    off = keys([])
    assert keys([{**COUNTER[0], "front": False}]) == off
    assert keys([{"id": "caixa", "procedural": "caixa", "parent": "balcao", "front": True}]) == off
    assert len({off, keys(COUNTER), keys(COUNTER, edge=1200), keys(COUNTER, mask=False)}) == 4


@needs_ffmpeg
def test_a_missing_or_changed_mask_stops_the_plate(tmp_path):
    ed = edit_with(tmp_path, COUNTER, mask=False)
    (_, _, _, _, encode), = take_plates.plate_jobs(ed, tmp_path, {0})
    with pytest.raises(scene_mask.MaskMissing, match="não deixou a máscara"):
        encode(tmp_path / "x.mp4")
    ed = edit_with(tmp_path, COUNTER)
    (tmp_path / "mascara-1000.png").write_bytes(b"outra coisa")
    with pytest.raises(scene_mask.MaskMissing, match="não é a máscara"):
        scene_mask.take_mask(ed, ed.takes[0]).file()


@needs_ffmpeg
def test_the_caption_check_does_not_see_the_covered_body(tmp_path):
    ed = edit_with(tmp_path, COUNTER)
    k = ed.takes[0]
    f = int(round(k.out * ed.fps)) + 2
    alpha = layer_matte.provider(ed, k, tmp_path, [f], (360, 640))[f]
    assert alpha[200, 180] > 0.9 and alpha[340:].max() == 0.0


def test_no_mask_for_the_sketch_or_without_a_person(tmp_path):
    class Source:
        kind, scene3d = "scene3d", {"profile": "N2", "document": tmp_path / "scene.json"}

    class Take:
        id, video_source, layers = "R1", "SALA", [{"matte": "m"}]

    class Edit:
        sources = {"SALA": Source}
    assert scene_mask.take_mask(Edit, Take) is None
