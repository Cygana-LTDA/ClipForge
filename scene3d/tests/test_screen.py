"""Live screen (`props[].screen`; scene3d/validate/screen.py, scene3d/render/screens.py,
scene3d/builder/screen.py; docs/index.html#cenario-3d-tela). The videos are FFmpeg test patterns."""
import copy
import json
import os
import subprocess
from pathlib import Path

import pytest

from scene3d.builder import equipment, screen as builder_screen
from scene3d.lint import flash
from scene3d.lint.projection import camera_at
from scene3d.render import screens
from scene3d.render.tools import ffmpeg_path
from scene3d.validate import registry as R
from scene3d.validate.build_input import build_render_input
from scene3d.validate.document import validate_file
from scene3d.validate.edit import load_edit
from scene3d.validate.fields import Checker
from scene3d.validate.render_input import validate_render_input
from scene3d.validate.resolve import ResolveError, take_hash
from scene3d.validate.screen import check, frame_size

from .conftest import FIXTURES, load_json

CART = "carrinho-monitor"


def _video(path, source="testsrc2=size=640x360:rate=25:duration=1"):
    subprocess.run([ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i", source, "-c:v", "libx264", "-pix_fmt",
                    "yuv420p", str(path)], check=True)
    return path


def _issues(screen, kind=CART):
    c = Checker()
    check(c, {"screen": screen}, kind, "/p")
    return [(i.code, i.path) for i in c.iss.items]


def test_fields():
    assert _issues({"video": "telas/painel.mp4", "start": 1, "end": 2.5, "brightness": 1.2}) == []
    assert _issues({}) == [("field.required", "/p/screen/video")]
    for bad in ("C:/x/a.mp4", "/a.mp4", "../a.mp4", "a.mov", 3, "\\a.mp4"):
        assert _issues({"video": bad}) == [("value.invalid", "/p/screen/video")], bad
    assert _issues({"video": "a.mp4", "start": 2, "end": 2}) == [("value.invalid", "/p/screen/end")]
    assert _issues({"video": "a.mp4", "loop": True}) == [("field.unknown", "/p/screen/loop")]
    assert _issues({"video": "a.mp4"}, "rack-19") == [("prop.no_screen", "/p/screen")]
    assert _issues({"video": "a.mp4"}, None) == [("prop.no_screen", "/p/screen")]


def test_registry_screen_is_the_face_the_mesh_draws():
    m = equipment.generate(CART, (1, "sala", "m"))
    faces = [f for f, mat in zip(m.faces, m.mats) if mat == "screen"]
    assert len(faces) == 1
    lo, hi = ([f(m.verts[i][k] for i in faces[0]) for k in range(3)] for f in (min, max))
    spec = R.PROCEDURAL_PROPS[CART]["screen"]
    assert [hi[0] - lo[0], hi[2] - lo[2]] == pytest.approx(spec["size"])
    # equipment axes (x, y, z) are the document's (x, -z, y)
    assert [(lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2, -lo[1]] == pytest.approx(spec["center"])


def test_sequence_holds_the_last_frame_and_is_reused(tmp_path):
    video = _video(tmp_path / "a.mp4")
    size = list(frame_size(CART))
    m = {"prop": "m", "video": "0" * 64, "start": 0.5, "end": None, "frames": 40, "size": size}
    lines = []
    path = screens.prepare(m, video, tmp_path / "cache", lines.append)
    data = json.loads(path.read_text(encoding="utf-8"))
    names = [f["file"] for f in data["frames"]]
    n = len(set(names))                    # half a second of a 25 fps video, at 30 fps
    assert len(names) == 40 and n in (14, 15) and names[n - 1:] == [names[n - 1]] * (41 - n)
    assert screens.prepare({**m, "prop": "outra"}, video, tmp_path / "cache", lines.append) == path and len(lines) == 1
    entry = {"material": m, "sequence": {"path": str(path)}}
    frames = builder_screen.Frames(entry)
    assert frames.path(39) == frames.path(n - 1)
    (path.parent / names[3]).write_bytes(b"x")
    with pytest.raises(builder_screen.ScreenError, match="diferente do manifesto"):
        frames.path(3)
    with pytest.raises(builder_screen.ScreenError, match="outro vídeo"):
        builder_screen.Frames({**entry, "material": {**m, "start": 0.6}})
    with pytest.raises(screens.ScreenError, match="nenhum quadro"):
        screens.prepare({**m, "start": 9.0}, video, tmp_path / "cache", lines.append)
    assert [p.name for p in (tmp_path / "cache").iterdir()] == [path.parent.name], "sem pasta parcial"


@pytest.fixture()
def piece(tmp_path):
    """The three-room fixture with a playing monitor in the first room, 0.6 m from the lens."""
    doc = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    doc["timing"]["edit"] = "edit.json"
    (tmp_path / "edit.json").write_text((FIXTURES / "edit" / "edit.json").read_text(encoding="utf-8"), encoding="utf-8")
    _video(tmp_path / "a.mp4")
    doc["rooms"][0]["props"].append({"id": "monitor", "procedural": CART, "at": [0, 0, -1.2], "screen": {"video": "a.mp4"}})

    def write(change=None):
        d = copy.deepcopy(doc)
        if change:
            change(d["rooms"][0]["props"][-1], d)
        path = tmp_path / "scene.json"
        path.write_text(json.dumps(d), encoding="utf-8")
        return path
    return write


def _resolved(path, context):
    res = validate_file(path, edit=load_edit(path.parent / "edit.json"), library=context["library"])
    assert res.valid, [i.line() for i in res.issues]
    return res.resolved


def test_hash_reads_the_video_and_not_its_name(piece, context, tmp_path):
    def h(change=None):
        path = piece(change)
        scene = _resolved(path, context)
        room = scene.rooms[0]
        return take_hash(scene, room, context["words"], None, [m for m, _ in screens.materials(scene, path)[room.id]])
    base = h()
    (tmp_path / "b.mp4").write_bytes((tmp_path / "a.mp4").read_bytes())
    assert h(lambda p, d: p["screen"].update(video="b.mp4")) == base
    assert h(lambda p, d: p["screen"].update(brightness=1.5)) != base
    assert h(lambda p, d: p["screen"].update(start=0.2)) != base
    _video(tmp_path / "a.mp4", "testsrc=size=640x360:rate=25:duration=1")
    assert h() != base
    scene = _resolved(piece(), context)
    with pytest.raises(ResolveError, match="monitor"):
        take_hash(scene, scene.rooms[0], context["words"])
    with pytest.raises(screens.ScreenError, match="não existe"):
        h(lambda p, d: p["screen"].update(video="c.mp4"))


def test_render_input_carries_the_sequence(piece, context, tmp_path):
    path = piece()
    kw = dict(output_dir=tmp_path / "out", frames=[0], words_path=context["words_path"], library=context["library"],
              check_files=False)
    data = build_render_input(path, "N1", screens=lambda s: screens.input_entries(s, path, lambda m: None, tmp_path / "c"), **kw)
    assert [(s["room"], s["prop"]) for s in data["screens"]] == [(data["rooms"][0]["id"], "monitor")]
    assert not validate_render_input(data)
    for change, where in ((lambda s: s.update(room="x"), "/screens/0/room"),
                          (lambda s: s["material"].update(frames=1), "/screens/0/material/frames"),
                          (lambda s: s["material"].update(video="x"), "/screens/0/material/video"),
                          (lambda s: s["sequence"].update(sha256="x"), "/screens/0/sequence/sha256")):
        bad = copy.deepcopy(data)
        change(bad["screens"][0])
        assert [i.path for i in validate_render_input(bad)] == [where]


def test_flash_forecast(piece, context, tmp_path):
    """A blinking video breaks the rule only when the screen is big enough in the frame."""
    _video(tmp_path / "a.mp4", "color=white:size=320x180:rate=30:duration=4,geq=lum='if(lt(mod(N,6),3),235,16)':cb=128:cr=128")

    def rows(change=None):
        path = piece(change)
        scene = _resolved(path, context)
        cam = scene.data["camera"]
        return screens.flash_forecast(scene, path, lambda r, k: camera_at(cam, k, r.frames))
    far = rows()[0]
    assert far["worst"] is None and far["areaPx"] < flash.FLASH_AREA_FRACTION * flash.FLASH_FIELD_PX ** 2
    near = rows(lambda p, d: p.update(at=[0, 0, d["camera"]["distance"] - 0.6]) if d["camera"]["distance"] < 0.6
                else p.update(at=[0, 0, 0], scale=2.5))[0]
    assert near["areaPx"] > far["areaPx"] and near["worst"].flashes > 3


@pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1", reason="render real: CLIPFORGE_SCENE3D_E2E=1")
def test_e2e_the_video_advances(piece, tmp_path):
    """EEVEE: two frames of the room differ by the video alone, and stop differing when it ends (within the
    tolerance of the engine, which does not repeat bit for bit: registry.FRAME_TOLERANCE)."""
    from scene3d.render import images, pipeline
    doc = load_json(FIXTURES / "e2e" / "sala-servidor.json")
    doc["timing"]["edit"] = "edit.json"
    doc["rooms"][0]["events"] = []
    doc["rooms"][0]["props"] = [{"id": "monitor", "procedural": CART, "at": [0, 0, -0.6], "screen": {"video": "a.mp4"}}]
    path = tmp_path / "e2e.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    r = pipeline.render(pipeline.Request(document=path, profile="N3", out_dir=tmp_path / "out", frames=[0, 15, 60, 70],
                                         words=FIXTURES / "edit" / "words.json", cache=False, log=None))
    a, b, c, d = [Path(f["file"]) for f in r["frames"]]
    moving, held = images.compare(a, b, "tolerance"), images.compare(c, d, "tolerance")
    assert not moving["ok"] and moving["maxLevel"] > 50, "o vídeo anda"
    assert held["ok"], "o vídeo de 1 s acabou: o último quadro fica"

def test_the_screen_counts_in_the_room_budget():
    """One 960 x 538 frame of the video on the card, about 0.12 of a 2k texture, per screen."""
    from scene3d.library.catalog import load_library
    from scene3d.validate.assets import room_budget
    lib = load_library(FIXTURES / "library" / "library.json")
    plain, one, two = (room_budget(lib, "sala-servidor", [], [], [CART], [CART] * n) for n in range(3))
    w, h = frame_size(CART)
    assert plain["texture2k"] == 0 and one["texture2k"] == pytest.approx(w * h / 2048 ** 2, abs=1e-4)
    assert two["texture2k"] == pytest.approx(2 * one["texture2k"], abs=1e-3) and one["triangles"] == plain["triangles"]
