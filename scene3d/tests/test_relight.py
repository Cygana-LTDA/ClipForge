"""`cast[].relight`: the person follows the light of the room (scene3d/render/relight.py;
docs/index.html#cenario-3d-luz-pessoa). What the grey column measures is judged in test_e2e_relight.py."""
import copy
import json
import shutil
import subprocess

import numpy as np
import pytest

from scene3d.approval import hashes
from scene3d.builder import probe
from scene3d.person import composite
from scene3d.render import pipeline, relight
from scene3d.validate.document import validate_document
from scene3d.validate.render_input import validate_render_input
from scene3d.validate.resolve import take_hash

from .conftest import FIXTURES, load_json
from .test_render import _fake, _req, _sessions, assets  # noqa: F401  (fixture)

PILOT = FIXTURES / "documents" / "valid" / "pilot-layer.json"
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no PATH")
LIGHT = "teto-fluorescente"
OFF = [{"at": 1.0, "do": "off", "target": LIGHT, "duration": 1.0}, {"at": 3.0, "do": "blackout", "duration": 0.2}]


def _doc(events=OFF, **person):
    doc = load_json(PILOT)
    room = doc["rooms"][0]
    room["lights"], room["events"] = [{"preset": LIGHT}], copy.deepcopy(events)
    room["cast"][0].update({"relight": True, **person})
    return doc


def _validate(doc, context):
    return validate_document(doc, edit=context["edit"], library=context["library"])


def test_the_field_is_optional_and_leaves_the_room_alone(context):
    on = _validate(_doc(), context)
    assert on.valid, [i.line() for i in on.issues]
    plain = _doc()
    del plain["rooms"][0]["cast"][0]["relight"]
    off = _validate(plain, context).resolved
    a, b = (take_hash(s, s.rooms[0], context["words"]) for s in (on.resolved, off))
    assert a == b, "a sala é a mesma: só a pessoa muda"


@pytest.mark.parametrize("change, code", [({"relight": 0.5}, "type.invalid"), ({"mode": "card"}, "cast.relight_needs_layer")])
def test_refused_values(context, change, code):
    assert code in [i.code for i in _validate(_doc(**change), context).issues if i.severity == "error"]


def test_the_approval_falls_when_the_person_starts_to_follow_the_light():
    edit = FIXTURES / "edit" / "edit.json"
    room = _doc()["rooms"][0]
    on = hashes.edit_take_hash(edit, "R1", room)
    del room["cast"][0]["relight"]
    assert on != hashes.edit_take_hash(edit, "R1", room) == hashes.edit_take_hash(edit, "R1")


def _room_in(events, frames=60):
    return {"id": "s", "frames": frames, "events": events}


def test_what_needs_no_measure():
    room = {"lights": [{"preset": LIGHT}], "cast": []}
    black = _room_in([{"do": "blackout", "frame": 10, "frames": 5}])
    source, gains = relight.without_blender(room, black, 7, "sala-servidor-fria", estimate=False)
    assert source == "still" and gains[9] == [255] * 3 and gains[10] == gains[14] == [0] * 3 and gains[15] == [255] * 3
    off = _room_in([{"do": "off", "target": LIGHT, "frame": 10, "frames": 5}])
    assert relight.without_blender(room, off, 7, "sala-servidor-fria", estimate=False) is None
    source, gains = relight.without_blender(room, off, 7, "sala-servidor-fria", estimate=True)
    assert source == "estimate" and gains[9] == [255] * 3 and 0 < gains[12][0] < 128


def test_with_little_light_she_is_still_seen_and_without_any_she_is_gone():
    assert probe.visible([3, 2, 0], 0.008) == [probe.FLOOR] * 3, "a sala ainda mostra as telas: escura, mas visível"
    assert probe.visible([0, 0, 0], 0.0) == [0, 0, 0], "sem luz nenhuma, some"
    assert 0 < probe.visible([0, 0, 0], probe.FLOOR_SHARE / 2)[0] < probe.FLOOR, "sem degrau entre os dois"
    assert probe.visible([150, 140, 130], 0.3) == [150, 140, 130], "acima do piso vale a medida"


def test_pack_and_check():
    gains = [[255] * 3] * 4 + [[10, 11, 12]] + [[255] * 3] * 2
    assert relight.pack(gains) == [[4, 255, 255, 255], [1, 10, 11, 12], [2, 255, 255, 255]]
    assert relight.unpack(relight.pack(gains)) == gains
    for bad in (None, gains[:-1], [[256, 0, 0]] * 7, [[1.0, 0, 0]] * 7, [[1, 2]] * 7):
        with pytest.raises(relight.RelightError):
            relight.check(bad, 7)


def _render(assets, tmp_path, doc, profile, blender, **kw):  # noqa: F811
    doc["timing"]["edit"] = "edit.json"                 # the contract takes no absolute path
    shutil.copyfile(FIXTURES / "edit" / "edit.json", tmp_path / "edit.json")
    path = tmp_path / "cena.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return pipeline.render(_req(assets, tmp_path, profile, document=path, edit=FIXTURES / "edit" / "edit.json", **kw), blender)


@needs_ffmpeg
def test_the_render_measures_once(tmp_path, assets, monkeypatch):  # noqa: F811
    count = tmp_path / "count.txt"
    blender = _fake(monkeypatch, count=count)
    entry, = _render(assets, tmp_path, _doc(), "N3", blender, frames=[0])["relight"]
    gains = relight.unpack(entry["gains"])
    assert entry["source"] == "probe" and entry["slot"] == "leon" and gains[0] == [255] * 3 and gains[31] == [40, 50, 60]
    assert _sessions(count) == 2, "uma sessão da medida, outra da sala"
    again, = _render(assets, tmp_path, _doc(), "N3", blender, frames=[1])["relight"]
    assert again["gains"] == entry["gains"] and _sessions(count) == 3
    draft, = _render(assets, tmp_path, _doc(), "N1", blender, frames=[0])["relight"]
    assert draft["source"] == "estimate" and _sessions(count) == 4
    still, = _render(assets, tmp_path, _doc(OFF[1:]), "N3", blender, frames=[0])["relight"]
    assert still["source"] == "still" and _sessions(count) == 5
    plain = _doc()
    del plain["rooms"][0]["cast"][0]["relight"]
    assert "relight" not in _render(assets, tmp_path, plain, "N3", blender, frames=[0])
    assert "relight" not in _render(assets, tmp_path, _doc(), "N3", blender, frames=[0], clean_plate=True)


@needs_ffmpeg
def test_a_bad_measure_stops_the_render(tmp_path, assets, monkeypatch):  # noqa: F811
    with pytest.raises(pipeline.RenderError) as e:
        _render(assets, tmp_path, _doc(), "N3", _fake(monkeypatch, "bad-probe"), frames=[0])
    assert e.value.code == "builder.probe_invalid"


def test_the_layer_is_multiplied_channel_by_channel():
    rgb = np.full((2, 2, 3), 200, np.uint8)
    assert composite.lit(rgb, [255, 255, 255]) is rgb
    assert composite.lit(rgb, [0, 0, 0]).max() == 0
    assert composite.lit(rgb, [255, 128, 51])[0, 0].tolist() == [200, 100, 40]


def test_the_input_measures_only_a_room_without_the_person():
    data = load_json(FIXTURES / "render-input" / "valid" / "look-N3.json")
    room = data["rooms"][0]["id"]

    def errors(d):
        return [(i.code, i.path) for i in validate_render_input(d) if i.severity == "error"]
    assert "people" not in data and errors({**data, "probes": [room]}) == []
    assert errors({**data, "probes": [room, room]}) == [("type.invalid", "/probes")]
    assert errors({**data, "probes": ["outra"]}) == [("ref.room_unknown", "/probes/0")]
    assert ("value.invalid", "/probes") in errors({**data, "probes": [room], "people": []})


@needs_ffmpeg
@pytest.mark.parametrize("name", ["person_video", "guides_video"])
def test_the_videos_of_the_boards_follow_the_light(tmp_path, name):
    from types import SimpleNamespace

    from scene3d.boards import run
    from scene3d.person import media
    from scene3d.person.footage import Footage

    def encode(file, grey, pix="rgb24", n=8):
        shape = (192, 108, 3) if pix == "rgb24" else (192, 108)
        subprocess.run([media.ffmpeg_path(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pix, "-s", "108x192", "-r", "30",
                        "-i", "-", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "gray" if pix == "gray" else "yuv444p",
                        str(tmp_path / file)], input=np.full(shape, grey, np.uint8).tobytes() * n, check=True)
        return tmp_path / file
    f = Footage(take="R1", layer=0, fgr=encode("fgr.mp4", 200), pha=encode("pha.mp4", 255, "gray"), base=0, pad=0, lead=0,
                frames=8, size=(1080, 1920), shown=(1080, 1920), x=0, y=0, alpha=None, origin="folder")
    scene = SimpleNamespace(fps=30, rooms=[SimpleNamespace(id="a", start_frame=0, end_frame=8, data={"cast": [{"slot": "leon"}]})])
    # the level starts at frame 2 of the room
    manifest = {"mp4": str(encode("sala.mp4", 60, n=6)), "frames": 6, "profile": {"width": 108, "height": 192, "range": [2, 6]},
                "relight": [{"room": "a", "slot": "leon", "gains": [[4, 255, 255, 255], [2, 128, 128, 128], [2, 0, 0, 0]]}]}
    people = {"a": SimpleNamespace(footage=f, room="a", slot="leon", mode="layer")}
    rest = ([],) if name == "guides_video" else ()
    out = getattr(run, name)(scene, manifest, people, *rest, tmp_path / "x.mp4")
    got = [float(g.mean()) for g in media.decode_range(out, 0, 6, (108, 192))]
    assert all(abs(a - b) <= 4 for a, b in zip(got, [200, 200, 100, 100, 0, 0])), got
    assert not list(tmp_path.glob("*.rgb"))
