"""The first-gate checks: exposure and black frame, flashes and static stretches, caption × head
by the person's alpha (never by skin colour) and the matte edge at full resolution."""
import json
import shutil
import subprocess

import numpy as np
import pytest

from scene3d.boards.run import light_event_active, limit_per_take
from scene3d.checks import caption, image, matte, motion

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no PATH")


def test_exposure_and_black():
    assert image.exposure(np.zeros((64, 36, 3), np.uint8))["black"]
    mid = np.full((64, 36, 3), 120, np.uint8)
    e = image.exposure(mid)
    assert not e["black"] and e["flags"] == [] and abs(sum(e["histogram"]) - 1) < 1e-6
    dark = np.full((64, 36, 3), 20, np.uint8)
    dark[0, 0] = 255
    dark[1, 1] = 255
    assert any("escuro" in f for f in image.exposure(dark)["flags"])
    blown = np.full((64, 36, 3), 255, np.uint8)
    assert any("estourados" in f for f in image.exposure(blown)["flags"])


def _frames(values, h=96, w=54):
    return [motion.grid(np.full((h, w, 3), v, np.uint8)) for v in values]


def test_flash_rule():
    still = _frames([100] * 60)
    assert motion.flashes(still, 30)["worst"] == 0
    blink = _frames([20, 200] * 15)           # 15 dark/light cycles in one second
    f = motion.flashes(blink, 30)
    assert not f["ok"] and f["worst"] > motion.MAX_FLASHES_PER_SECOND
    slow = _frames(([20] * 10 + [200] * 10) * 3)
    assert motion.flashes(slow, 30)["ok"]


def test_static_runs():
    runs = motion.static_runs(_frames([100] * 100 + [180] * 20), 30, offset=10)
    assert runs == [{"first": 10, "last": 109, "seconds": 3.33}]
    assert motion.static_runs(_frames([100] * 80), 30) == []


def _person(h=640, w=360, top=100, head_w=40, shoulders_w=110, cx=180):
    a = np.zeros((h, w), np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    a[((xx - cx) / (head_w / 2)) ** 2 + ((yy - top - 26) / 26) ** 2 <= 1] = 1      # head
    a[top + 50:top + 62, cx - 8:cx + 8] = 1                                          # neck
    a[top + 62:h, cx - shoulders_w // 2:cx + shoulders_w // 2] = 1                   # body
    return a


def test_head_neck_box_from_alpha():
    box = caption.head_neck_box(_person(), scale=1.0)
    assert box[1] == 100 and 155 <= box[3] <= 166          # from the top of the head to the shoulders
    assert box[0] >= 155 and box[2] <= 205                 # head width, not the shoulders
    # at 1/3 of the output, the box comes back in output pixels
    small = caption.head_neck_box(_person()[::3, ::3], scale=1 / 3)
    assert abs(small[1] - 100) <= 3 and abs(small[3] - box[3]) <= 6
    assert caption.head_neck_box(np.zeros((64, 36), np.float32)) is None


def test_head_box_is_bounded_by_the_body_not_by_the_frame():
    """A beard that hides the neck and an arm raised beside the head used to stretch the box to a
    third of the frame: a false «caption over the head» (fase J)."""
    a = _person(h=640, top=100)[:, :]
    a[600:] = 0                                              # the feet are in the frame: 500 px tall
    a[100:172, 160:200] = 1                                  # hair to shoulders without a narrowing
    a[110:300, 260:290] = 1                                  # the forearm, up beside the head
    a[180:210, 200:290] = 1
    found = caption.head_neck(a, 1.0)
    assert found.estimated and found.box[3] <= 100 + 500 * caption.SHOULDER_SHARE + 1
    assert found.box[0] >= 155 and found.box[2] <= 205
    assert not caption.head_neck(_person(), 1.0).estimated
    # the measured body bounds the box also when the silhouette is cut by the frame
    cut = np.ones((640, 360), np.float32) * 0
    cut[100:, 150:210] = 1
    assert caption.head_neck(cut, 1.0, body=600).box[3] == pytest.approx(100 + 600 * caption.SHOULDER_SHARE, abs=1)
    hits = caption.caption_face({0: a}, (120, 150, 960, 170), 1.0)["hits"]
    assert hits[0]["estimated"]


def test_second_opinion_never_replaces_the_alpha():
    alpha = _person()
    skin = np.zeros((640, 360, 3), np.uint8)
    assert caption.face_opinion(skin, alpha, (0, 0, 1080, 1920)) is None           # no face: says nothing
    skin[100:152, 160:200] = (205, 150, 125)
    near = caption.face_opinion(skin, alpha, (0, 300, 1080, 450))
    far = caption.face_opinion(skin, alpha, (0, 1500, 1080, 1600))
    assert near["over"] and not far["over"]


def test_caption_face_by_alpha_every_frame():
    band = (120, 260, 960, 340)
    alphas = {k: _person(top=100 if k < 3 else 5) for k in range(5)}     # output scale 1
    r = caption.caption_face(alphas, band, 1.0)
    assert r["frames"] == 5 and r["runs"] == []
    alphas = {k: _person(top=100 if k < 3 else 250) for k in range(5)}
    r = caption.caption_face(alphas, band, 1.0)
    assert r["runs"] and r["runs"][0][:2] == (3, 4)


def test_skin_coloured_background_is_not_a_face():
    """The check reads only the alpha: a skin-toned wall with an empty alpha has no face."""
    alphas = {0: np.zeros((640, 360), np.float32)}
    assert caption.caption_face(alphas, (120, 0, 960, 1920), 1 / 3)["hits"] == []


def test_matte_frame_metrics():
    a = np.zeros((200, 100), np.uint8)
    a[50:150, 30:70] = 255
    a[50:150, 29] = 100
    m = matte.frame_metrics(a)
    assert m["area"] == 4000 and 0 < m["soft"] < 1 and m["inside"] == 0
    assert m["border"] == {"left": False, "right": False, "top": False, "bottom": False}
    a[:, 0] = 255
    assert matte.frame_metrics(a)["border"]["left"]


@needs_ffmpeg
def test_matte_edge_report(tmp_path):
    from scene3d.person.footage import Footage
    pha = tmp_path / "pha.mp4"
    frames = []
    for k in range(12):
        a = np.zeros((128, 72), np.uint8)
        a[30:120, 20 + (k % 2) * 8:50] = 255            # the cut pops by 8 px every other frame
        frames.append(a)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "72x128", "-r", "30",
                    "-i", "-", "-c:v", "libx264", "-crf", "0", "-pix_fmt", "gray", str(pha)],
                   input=b"".join(f.tobytes() for f in frames), check=True)
    f = Footage(take="R1", layer=0, fgr=pha, pha=pha, base=0, pad=0, lead=0, frames=12, size=(72, 128),
                shown=(72, 128), x=0, y=0, alpha=None, origin="teste")
    rep = matte.edge_report(f)
    assert rep["frames"] == 12 and rep["areaJumpP95"] > matte.LIMITS["areaJumpP95"]
    assert any("pulando" in x for x in rep["flags"])


def _matte_folder(folder, figure, frames=6, size=(72, 128)):
    """A matte.py --out folder with the same alpha in every frame."""
    w, h = size
    folder.mkdir(parents=True)
    a = np.zeros((h, w), np.uint8)
    y0, y1, x0, x1 = figure
    a[y0:y1, x0:x1] = 255
    for name in ("fgr.mp4", "pha.mp4"):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", "30",
                        "-i", "-", "-c:v", "libx264", "-crf", "0", "-pix_fmt", "gray", str(folder / name)],
                       input=a.tobytes() * frames, check=True)
    (folder / "matte.json").write_text(json.dumps({"start": 0.0, "frames": frames, "fps": 30, "model": "m.onnx"}),
                                       encoding="utf-8")
    return folder


@needs_ffmpeg
def test_matte_folder_command(tmp_path, capsys):
    # the figure touches the left and the bottom edge of the recording
    folder = _matte_folder(tmp_path / "r1", (30, 128, 0, 40))
    assert matte.main([str(folder), "--json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["frames"] == 6 and rep["model"] == "m.onnx"
    assert rep["borderFrames"] == {"left": 6, "right": 0, "top": 0, "bottom": 6}
    # a waist-up shot leaves by the bottom by design; full body it is the feet that are missing
    assert len(rep["flags"]) == 1 and "esquerda" in rep["flags"][0]
    assert matte.main([str(folder), "--full-body"]) == 0
    assert "os pés saíram do quadro" in capsys.readouterr().out
    assert matte.main([str(tmp_path / "nada")]) == 2


@needs_ffmpeg
def test_matte_folder_reads_the_feather_of_the_layer(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace

    from scene3d.person import adlink
    folder = _matte_folder(tmp_path / "r1", (30, 100, 0, 40))
    layer = {"matte": str(folder), "scale": 1.0, "x": 0, "y": 0, "feather": {"left": 20, "right": 0, "top": 0, "bottom": 0}}
    take = SimpleNamespace(layers=[{"matte": None}, layer])
    def find(name):
        if name != "R1":
            raise KeyError(name)
        return take
    door = SimpleNamespace(load_edit=lambda p: SimpleNamespace(take=find), feather_edges=adlink.ad().feather_edges)
    monkeypatch.setattr(adlink, "ad", lambda: door)
    ask = [str(folder), "--edit", str(tmp_path / "edit.json"), "--json", "--take"]
    assert matte.main([*ask, "R1"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["borderFrames"]["left"] == 6 and rep["featheredEdges"] == ["left"] and rep["flags"] == []
    assert matte.main([*ask, "R9"]) == 2
    assert matte.main([*ask, "R1", "--layer", "0"]) == 2


@needs_ffmpeg
def test_missing_auto_matte_names_the_ones_of_another_model(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from media import matte as lib
    from media import media_cache as cache
    from scene3d.person import footage
    monkeypatch.setenv("CLIPFORGE_VA_CACHE_DIR", str(tmp_path / "cache"))
    src = tmp_path / "bruto.mp4"
    src.write_bytes(b"bruto")
    plan = SimpleNamespace(src=src, seek=1.0, frames=30, fps=30)
    assert footage._with_hint("sem recorte", lib, plan) == "sem recorte"
    cid = cache.source_id(src)
    paths = lib._entry_paths(cid, "k")
    paths["fgr"].parent.mkdir(parents=True)
    for k in ("fgr", "pha"):
        paths[k].write_bytes(b"x")
    paths["json"].write_text(json.dumps({"sourceId": cid, "start": 0.5, "frames": 60, "fps": 30, "ratio": 0.25,
                                         "model": "rvm_resnet50_fp32.onnx"}), encoding="utf-8")
    assert "rvm_resnet50_fp32.onnx" in footage._with_hint("sem recorte", lib, plan)


def test_light_events_and_frame_limit():
    evs = [{"frame": 10, "frames": 18, "do": "flicker"}, {"frame": 40, "frames": None, "do": "off"},
           {"frame": 60, "frames": None, "do": "on"}]
    assert [light_event_active(evs, k) for k in (5, 12, 30, 45, 61)] == [False, True, False, True, False]
    frames = [{"board": "R1", "frame": f, "reason": r} for f, r in
              [(0, "início do take"), (10, "gancho: 1 s"), (20, "luz: durante"), (30, "meio"), (40, "fim do take")]]
    kept = limit_per_take(frames, 3)
    assert [f["frame"] for f in kept] == [0, 20, 40]
