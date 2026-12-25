"""The shared video formats (docs/index.html#contratos, `clipforge.frame-format`): the file itself, and the way the
pixel-art studio can read it. The C# and TypeScript copies have their own parity tests."""
import dataclasses
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import formats  # noqa: E402


def test_nothing_said_is_vertical_and_an_unknown_name_is_refused():
    assert formats.get() is formats.get("vertical") and formats.get("horizontal") is formats.ALL[1]
    for name in ("quadrado", "", "Horizontal"):
        with pytest.raises(ValueError, match="Formato de vídeo desconhecido: «.*». Use vertical ou horizontal."):
            formats.get(name)
    assert formats.for_size(1920, 1080).name == "horizontal" and formats.for_size(1080, 1080) is None
    with pytest.raises(dataclasses.FrozenInstanceError):
        formats.get().width = 1


def test_the_numbers_of_each_format_agree_with_one_another():
    assert [f.name for f in formats.ALL] == ["vertical", "horizontal"]
    for f in formats.ALL:
        grid = f.pixel_grid
        assert (grid.width * grid.scale, grid.height * grid.scale) == (f.width, f.height), f.name
        for area in filter(None, (f.text_area, f.caption_area)):
            assert 0 < area.left < area.right < f.width and 0 < area.top < area.bottom < f.height, f.name
            # an edge between two pixels of the art could not be drawn where the format says
            assert not any(edge % grid.scale for edge in dataclasses.astuple(area)), f.name
    wide = formats.get("horizontal")
    text, caption = wide.text_area, wide.caption_area
    assert text.left < caption.left and caption.right < text.right and text.top < caption.top and caption.bottom < text.bottom
    assert text.left + text.right == caption.left + caption.right == wide.width      # centred


@pytest.mark.parametrize("change", [{"version": 2}, {"contract": "outro"}, {"formats": [{"name": "vertical"}]}])
def test_a_file_it_does_not_know_is_refused(tmp_path, change):
    other = tmp_path / "formats.json"
    other.write_text(json.dumps({**json.loads(formats.FILE.read_text(encoding="utf-8")), **change}), encoding="utf-8")
    with pytest.raises(ValueError):
        formats.load(other)


def test_the_pixel_art_studio_can_read_it_from_a_story_folder_and_from_its_child_processes(tmp_path):
    """What motor.py may do at import, before anything copies W and H: only the studio is on the path, the story is in
    another folder and the format reaches the child by an environment variable. The vertical is what the studio has today."""
    reads = """
import os, sys
sys.path.append(os.path.dirname(sys.argv[1]))      # the repository, last: a file of the studio or of the story wins
import formats
f = formats.get(os.environ.get('FORMATO_DE_TESTE')); g = f.pixel_grid
W, H, ZOOM = g.width, g.height, g.scale
"""
    parent = reads + """
import subprocess
sys.path[1:1] = [sys.argv[1], os.path.join(sys.argv[1], 'motor')]
import motor
assert (motor.W, motor.H, motor.ZOOM) == (W, H, ZOOM), 'o vertical não é mais o do estúdio'
print(W, H, ZOOM, flush=True)
subprocess.run([sys.executable, '-c', sys.argv[2], sys.argv[1]], env={**os.environ, 'FORMATO_DE_TESTE': 'horizontal'}, check=True)
"""
    done = subprocess.run([sys.executable, "-c", parent, str(ROOT / "pixelstudio"), reads + "print(W, H, ZOOM)"], cwd=tmp_path,
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split("\n")[:2] == ["180 320 6", "480 270 4"]
