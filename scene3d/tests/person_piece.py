"""A small piece with a recorded person for the E2E tests: the E2E room, the test ad and a synthetic
recording with its matte (scene3d/person/synthetic.py), all written under a temporary folder. The
versioned fixtures cannot carry it: their edit names a fictitious camera file, so the rooms they
render never have the person's shadow, and videos stay outside Git."""
import json
import subprocess
from pathlib import Path

from media import media_cache
from scene3d.person import placement
from scene3d.person.synthetic import figure_frame, make_recording

from .conftest import FIXTURES, load_json


STILL_FRAMES = 150


def still_recording(out: Path, camera: dict, mark, height: float) -> None:
    """make_recording() without the motion: one frame of the figure held for 5 s. Enough to measure,
    validate and see the shadow; the moving one takes a minute or more of numpy."""
    (out / "matte").mkdir(parents=True, exist_ok=True)
    rgb, alpha = figure_frame(1.0, placement.figure(camera, mark, height))
    for path, img, pix in ((out / "raw.mp4", rgb, "rgb24"), (out / "matte" / "fgr.mp4", rgb, "rgb24"),
                           (out / "matte" / "pha.mp4", alpha, "gray")):
        sound = ["-f", "lavfi", "-i", "sine=r=48000", "-c:a", "aac"] if path.name == "raw.mp4" else []
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pix, "-s", "1080x1920", "-r", "30",
                        "-i", "-", *sound, "-t", str(STILL_FRAMES / 30), "-c:v", "libx264", "-preset", "ultrafast", "-crf",
                        "12", "-pix_fmt", "gray" if pix == "gray" else "yuv420p", str(path)],
                       input=img.tobytes() * STILL_FRAMES, check=True)
    (out / "matte" / "matte.json").write_text(json.dumps({
        "schema": "clipforge.vertical-ad-matte", "version": 1, "source": str((out / "raw.mp4").resolve()),
        "sourceId": media_cache.source_id(out / "raw.mp4"), "start": 0.0, "end": STILL_FRAMES / 30, "fps": 30,
        "frames": STILL_FRAMES, "width": 1080, "height": 1920}), encoding="utf-8")


def make_piece(folder: Path, change=None, still: bool = False) -> tuple[Path, Path]:
    """(scene document, words.json) ready for scene3d.render; `change(scene)` edits the scene first and
    `still` holds the person on one frame."""
    folder.mkdir(parents=True, exist_ok=True)
    scene = load_json(FIXTURES / "e2e" / "sala-servidor.json")
    edit = load_json(FIXTURES / "edit" / "edit.json")
    scene["timing"]["edit"] = "edit.json"
    if change is not None:
        change(scene)
    take = edit["takes"][0]
    person = scene["rooms"][0]["cast"][0]
    if still:
        still_recording(folder / "gravacao", scene["camera"], person["mark"], 1.75)
    else:
        make_recording(folder / "gravacao", scene["camera"], person["mark"], 1.75, take["end"] - take["start"], take["text"])
    edit["sources"]["CAM"]["file"] = "gravacao/raw.mp4"
    take["layers"][0]["matte"] = "gravacao/matte"
    take["frame"] = {"scale": 1.0, "cropX": 0, "cropY": 0}      # the identity the shadow needs
    (folder / "edit.json").write_text(json.dumps(edit, ensure_ascii=False, indent=1), encoding="utf-8")
    doc = folder / "scene.json"
    doc.write_text(json.dumps(scene, ensure_ascii=False, indent=1), encoding="utf-8")
    # word times come from the versioned fixture: same take, same text
    return doc, FIXTURES / "edit" / "words.json"
