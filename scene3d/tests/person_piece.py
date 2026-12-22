"""A small piece with a recorded person for the E2E tests: the E2E room, the test ad and a synthetic
recording with its matte (scene3d/person/synthetic.py), all written under a temporary folder. The
versioned fixtures cannot carry it: their edit names a fictitious camera file, so the rooms they
render never have the person's shadow, and videos stay outside Git."""
import json
from pathlib import Path

from scene3d.person.synthetic import make_recording

from .conftest import FIXTURES, load_json


def make_piece(folder: Path, change=None) -> tuple[Path, Path]:
    """(scene document, words.json) ready for scene3d.render; `change(scene)` edits the scene first."""
    folder.mkdir(parents=True, exist_ok=True)
    scene = load_json(FIXTURES / "e2e" / "sala-servidor.json")
    edit = load_json(FIXTURES / "edit" / "edit.json")
    scene["timing"]["edit"] = "edit.json"
    if change is not None:
        change(scene)
    take = edit["takes"][0]
    person = scene["rooms"][0]["cast"][0]
    make_recording(folder / "gravacao", scene["camera"], person["mark"], 1.75, take["end"] - take["start"], take["text"])
    edit["sources"]["CAM"]["file"] = "gravacao/raw.mp4"
    take["layers"][0]["matte"] = "gravacao/matte"
    take["frame"] = {"scale": 1.0, "cropX": 0, "cropY": 0}      # the identity the shadow needs
    (folder / "edit.json").write_text(json.dumps(edit, ensure_ascii=False, indent=1), encoding="utf-8")
    doc = folder / "scene.json"
    doc.write_text(json.dumps(scene, ensure_ascii=False, indent=1), encoding="utf-8")
    # word times come from the versioned fixture: same take, same text
    return doc, FIXTURES / "edit" / "words.json"
