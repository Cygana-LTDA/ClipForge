"""Contact shadow under a filmed person (contact_shadow.py) and its layer in the ad's plate, switched on
by `cast[].contactShadow` of the room's scene document (docs/index.html#cenario-3d-pessoa)."""
import json
import shutil
import subprocess

import numpy as np
import pytest

import ad_files
import adlib
import base_stage
import contact_shadow
import layer_plan
import take_plates
from media import media_cache
from test_layer_matte import FPS, _bar_matte
from test_layers import _doc, _solid

# Real FFmpeg over a rendered room: more than 10 s for the file (pytest.ini, the `render` rule).
_skip = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
needs_ffmpeg = lambda f: pytest.mark.render(_skip(f))


def person(h=640, w=360, sole=600, feet=((140, 170), (195, 225)), lift=(0, 0)):
    """A silhouette from y 200 to `sole`: a body and two legs."""
    a = np.zeros((h, w), np.float32)
    a[200:sole - 90, 145:220] = 1
    for (x0, x1), up in zip(feet, lift):
        a[sole - 100:sole - up, x0:x1] = 1
    return a


def test_the_shadow_is_darkest_where_the_soles_touch_the_floor():
    a = person()
    s = contact_shadow.shadow(a, strength=0.6)
    assert s.shape == a.shape and 0 <= s.min() and s.max() <= 0.6 + 1e-6
    assert s[600:604, 150:160].min() > 0.4 and s[600:604, 205:215].min() > 0.4
    assert s[:560].max() < 0.01                       # nothing up the legs
    assert s[600, 20:80].max() < 0.01 and s[635].max() < 0.02
    below = s[600:, 155]
    assert (np.diff(below) <= 1e-6).all()             # it only fades away from the sole


def test_the_feet_are_found_apart_and_a_lifted_foot_casts_nothing():
    got = contact_shadow.find_feet(person())
    assert [(f.left, f.right, f.sole) for f in got.feet] == [(140, 170, 600), (195, 225, 600)] and got.sole == 600
    walking = contact_shadow.find_feet(person(lift=(0, 60)))
    assert [(f.left, f.right) for f in walking.feet] == [(140, 170)]


def test_each_foot_has_its_shadow_at_its_own_sole():
    """The back foot stands higher on the image; a shoe at an angle touches along a slanted line."""
    s = contact_shadow.shadow(person(lift=(0, 22)), strength=0.6)
    assert s[600:603, 150:160].min() > 0.4 and s[578:581, 205:215].min() > 0.4
    assert s[600:, 205:215].max() < 0.1                    # nothing left where the front foot's line passes
    slanted = person()
    for i, x in enumerate(range(140, 170)):
        slanted[600 - i // 3:600, x] = 0                   # the sole rises 10 px from the toe to the heel
    s = contact_shadow.shadow(slanted, strength=0.6)
    assert s[600 - 6 + 1, 158] > 0.35 and s[600 - 8 + 1, 164] > 0.3


def test_noise_of_the_matte_does_not_move_the_sole_line():
    a = person()
    a[625:628, 300:303] = 1                           # a speck of the matte below the person
    assert contact_shadow.find_feet(a).sole == 600
    assert np.allclose(contact_shadow.shadow(a), contact_shadow.shadow(person()), atol=0.02)


@pytest.mark.parametrize("alpha,floor", [
    (np.zeros((640, 360), np.float32), None),         # nobody
    (person(sole=640), None),                         # cut by the frame
    (person(), 600),                                  # cut by the recording's own bottom edge
])
def test_without_feet_on_the_floor_there_is_no_shadow(alpha, floor):
    assert contact_shadow.find_feet(alpha, floor) is None
    assert contact_shadow.shadow(alpha, floor=floor).max() == 0


def test_the_direction_moves_the_length_and_not_the_contact():
    right, left = (contact_shadow.shadow(person(), direction=(x, 0.1)) for x in (1, -1))
    assert right[598:606, 232:250].sum() > 4 * left[598:606, 232:250].sum()
    assert left[598:606, 115:133].sum() > 4 * right[598:606, 115:133].sum()
    assert abs(right[600, 155] - left[600, 155]) < 0.1


def test_the_same_person_at_another_scale_gives_the_same_shadow():
    small = contact_shadow.shadow(person())
    big = contact_shadow.shadow(np.kron(person(), np.ones((2, 2), np.float32)))
    assert np.abs(big[::2, ::2] - small).mean() < 0.004


def test_settings_are_validated():
    assert contact_shadow.settings(None) is None and contact_shadow.settings(False) is None
    assert contact_shadow.settings(True) == {"strength": 0.6, "direction": (0.0, 0.35)}
    assert contact_shadow.settings({"direction": [-1, 0]}) == {"strength": 0.6, "direction": (-1.0, 0.0)}
    for bad in ("sim", 1, {"force": 1}, {"strength": 2}, {"strength": True}, {"direction": [0]}, {"direction": [0, 3]}):
        with pytest.raises(ValueError, match="contactShadow"):
            contact_shadow.settings(bad)


# ------------------------------------------------------------------ in the plate

def room_edit(tmp_path, contact, start=0.3, lead=0.0):
    """A white room (scene3d source already rendered) and a person cut out by a folder matte: a bar
    from y 0 to 1600 of the output, so the soles are inside the frame."""
    cam = tmp_path / "cam.mp4"
    if not cam.exists():                              # its stamp is part of the keys compared below
        _solid(cam, "0xF0F0F0")
    if not (tmp_path / "m").exists():
        _bar_matte(tmp_path / "m", cam)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={FPS}:d=2",
                        "-vf", "format=gray,drawbox=x=440:y=300:w=200:h=1300:color=white:t=fill", "-c:v", "libx264",
                        "-qp", "0", "-pix_fmt", "gray", str(tmp_path / "m" / "pha.mp4")], check=True)
    person_entry = {"slot": "ana", "take": "R1", "mode": "layer", "mark": [0, 0, 0]}
    if contact is not None:
        person_entry["contactShadow"] = contact
    (tmp_path / "scene.json").write_text(json.dumps({"rooms": [{"id": "sala", "take": "R1", "cast": [person_entry]}]}), encoding="utf-8")
    doc = _doc([{"id": "R1", "source": "cam", "start": start, "end": 1.2, "text": "a", "picture": {"source": "SALA", "start": 0.0},
                 "layers": [{"source": "cam", "matte": "m"}]}], lead=lead)
    doc["sources"]["SALA"] = {"kind": "scene3d", "document": "scene.json", "profile": "N6"}
    (tmp_path / "edit.json").write_text(json.dumps(doc), encoding="utf-8")
    ed = adlib.load_edit(tmp_path / "edit.json")
    room = ed.sources["SALA"].path
    if not room.exists():
        room.parent.mkdir(parents=True, exist_ok=True)
        _solid(room, "white")
    return ed


def plate(ed, tmp_path, name):
    out = tmp_path / f"{name}.mp4"
    (_, _, _, key, encode), = take_plates.plate_jobs(ed, tmp_path, {0})
    encode(out)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return key, np.frombuffer(raw, np.uint8).reshape(-1, 1920, 1080)


@needs_ffmpeg
def test_the_plate_gets_the_shadow_under_the_person_only_when_the_scene_asks(tmp_path):
    off_key, off = plate(room_edit(tmp_path, None), tmp_path, "off")
    assert plate(room_edit(tmp_path, False), tmp_path, "false")[0] == off_key
    ed = room_edit(tmp_path, True)
    on_key, on = plate(ed, tmp_path, "on")
    assert on_key != off_key and len(on) == len(off)
    diff = off.astype(int) - on.astype(int)
    for n in (0, len(on) - 1):                                      # from the first frame to the last
        assert diff[n, 1604:1612, 500:580].min() > 40               # dark on the floor, against the soles
        assert np.abs(diff[n, :1500]).max() <= 3                    # the person and the room are untouched
        assert np.abs(diff[n, 1780:]).max() <= 3
    assert len(list((media_cache.root() / "shadows").rglob("*.mkv"))) == 1
    assert not list((media_cache.root() / "shadows").rglob("*.partial*"))


@needs_ffmpeg
def test_only_the_shadow_field_changes_the_base_receipt(tmp_path):
    def key(contact):
        return base_stage.base_receipt(room_edit(tmp_path, contact), tmp_path).key
    off = key(None)
    assert key(False) == off
    assert len({off, key(True), key({"strength": 0.3})}) == 3


@needs_ffmpeg
def test_the_first_shadow_is_held_while_the_recording_has_not_started(tmp_path):
    ed = room_edit(tmp_path, True, start=0.0, lead=0.1)                 # the lead shows frames before the file
    k = ed.takes[0]
    plan, = layer_plan.layer_plans(ed, k, k.frames + 3, 3)
    assert plan.pad == 3
    assert ad_files.count_frames(plan.contact_video(plan.folder["pha"])) == k.frames + 3


@needs_ffmpeg
def test_a_wrong_switch_is_refused_with_the_take(tmp_path):
    ed = room_edit(tmp_path, {"strength": 9})
    with pytest.raises(ValueError, match="scene.json: contactShadow do take R1.strength"):
        layer_plan.layer_plans(ed, ed.takes[0], 30, 0)
