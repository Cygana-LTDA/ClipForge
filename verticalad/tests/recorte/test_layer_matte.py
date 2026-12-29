"""capface's person matte from the take's cut-out layers (layer_matte.provider, 2026-12-10).

The «rosto» theme left capface.MATTE_PROVIDER as a hook; on a react take the person is a layer cut
out by matte.py over the site, so the matte the plate used is the person's silhouette. It has to land
on the output frame (layer scale, x/y, the take's punch-in) and must never start RVM from a review."""
import json
import shutil
import subprocess

import numpy as np
import pytest

import adlib
import capface
import layer_matte
import layer_plan
from media import matte
from test_layers import _doc, _solid

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
FPS = 30


def _bar_matte(folder, cam, frames=60):
    """A matte.py --out folder whose alpha is opaque left of x = 100 + 20 n on frame n: the width
    tells which frame of the matte was read."""
    folder.mkdir(parents=True)
    _solid(folder / "fgr.mp4", "red", frames / FPS)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={FPS}:d={frames / FPS}",
                    "-vf", "format=gray,geq=lum='if(lt(X,100+20*N),255,0)'", "-c:v", "libx264", "-preset", "ultrafast",
                    "-qp", "0", "-pix_fmt", "gray", str(folder / "pha.mp4")], check=True)
    (folder / "matte.json").write_text(json.dumps({"source": str(cam.resolve()), "start": 0.0, "end": frames / FPS,
                                                   "fps": FPS, "frames": frames}), encoding="utf-8")


def _edit(tmp_path, takes, lead=0.1):
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(_doc(takes, lead=lead), ensure_ascii=False), encoding="utf-8")
    return adlib.load_edit(p)


def _setup(tmp_path, layer, zoom=None):
    _solid(tmp_path / "site.mp4", "0x3060C0")
    cam = _solid(tmp_path / "cam.mp4", "0xF0F0F0")
    _bar_matte(tmp_path / "m", cam)
    take = {"id": "R1", "source": "cam", "start": 0.3, "end": 1.2, "text": "olha isso",
            "picture": {"source": "site", "start": 0.0}, "layers": [layer]}
    if zoom:
        take["zoom"] = zoom
    return _edit(tmp_path, [take])


def _width(row) -> int:
    on = np.nonzero(row > 0.5)[0]
    return int(on[-1] + 1) if len(on) else 0


def test_without_a_cut_out_layer_nothing_changes(tmp_path):
    ed = _edit(tmp_path, [{"id": "R1", "source": "cam", "start": 0.3, "end": 1.2, "text": "a",
                           "layers": [{"source": "site", "start": 0.0, "scale": 0.3}]}])
    assert capface.MATTE_PROVIDER is capface.layer_matte_provider
    assert capface.layer_matte_provider(ed, ed.takes[0], tmp_path, [9], (360, 640)) is None
    assert capface.take_matte(ed, ed.takes[0], tmp_path, [9], (360, 640)) == {}


@needs_ffmpeg
def test_folder_matte_lands_on_the_output_frame_in_time(tmp_path):
    layer = {"source": "cam", "matte": "m", "scale": 0.5, "x": 30, "y": 960}
    ed = _setup(tmp_path, layer)
    k = ed.takes[0]
    f0 = int(round(k.out * FPS))
    got = capface.take_matte(ed, k, tmp_path, [f0 - 1, f0, f0 + 10], (360, 640))
    assert sorted(got) == [f0, f0 + 10]                       # the intro lead is not the take
    for f, a in got.items():
        assert a.shape == (640, 360) and a.dtype == np.float32
        # layer source time 0.3 + r/30 -> matte frame 9 + r (the folder starts at 0 s)
        n = 9 + (f - f0)
        width_out = 30 + (100 + 20 * n) * 0.5                 # output px, after scale and x
        assert abs(_width(a[400]) - width_out / 3) <= 1       # analysis px (step 3), y 1200 inside the layer
        assert a[100].max() == 0                              # above the layer (y 300 < 960)
        assert a[400, :10].max() == 0                         # left of x 30


@needs_ffmpeg
def test_alpha_levels_and_feather_are_applied(tmp_path):
    layer = {"source": "cam", "matte": "m", "scale": 0.5, "x": 0, "y": 960, "alpha": [100, 200], "feather": {"bottom": 400}}
    ed = _setup(tmp_path, layer)
    k = ed.takes[0]
    f = int(round(k.out * FPS))
    a = capface.take_matte(ed, k, tmp_path, [f], (360, 640))[f]
    assert a[400, 5] > 0.99 and a[635, 5] < 0.1               # the bottom edge fades out (feather)


@needs_ffmpeg
def test_the_take_punch_in_moves_the_matte(tmp_path):
    ed = _setup(tmp_path, {"source": "cam", "matte": "m", "scale": 0.5, "x": 400, "y": 960}, zoom=1.5)
    k = ed.takes[0]
    f = int(round(k.out * FPS))
    a = capface.take_matte(ed, k, tmp_path, [f], (360, 640))[f]
    # pre-zoom the bar of matte frame 9 covers x 400-540; the punch-in 1.5 around frame.face (540, 960)
    # maps x to 1.5 x - 270: 330-540 output px, 110-180 analysis px; y 960 stays the layer top
    on = np.nonzero(a[400] > 0.5)[0]
    assert abs(on[0] - 110) <= 1 and abs(on[-1] + 1 - 180) <= 1
    assert a[315].max() == 0 and a[325].max() > 0.5


@needs_ffmpeg
def test_auto_matte_is_read_only_from_the_cache(tmp_path, monkeypatch):
    model = tmp_path / "rvm.onnx"
    model.write_bytes(b"not a model")
    monkeypatch.setenv(matte.MODEL_ENV, str(model))
    monkeypatch.setattr(matte, "matte_frames", lambda *a, **kw: pytest.fail("capface ran RVM"))
    monkeypatch.setattr(matte, "_session", lambda *a, **kw: pytest.fail("capface ran RVM"))
    layer = {"source": "cam", "matte": "auto", "scale": 0.5, "x": 30, "y": 960}
    ed = _setup(tmp_path, layer)
    k = ed.takes[0]
    f0 = int(round(k.out * FPS))
    assert capface.take_matte(ed, k, tmp_path, [f0], (360, 640)) == {}            # no finished matte: as before
    # the plate's request: the cache entry the build would have published
    lf = int(round(ed.lead * FPS))
    plan = layer_plan.layer_plans(ed, k, k.frames + lf, lf)[0]
    want = plan.identity(k)[1]
    seen = []

    def cached(cid, key):
        seen.append(key)
        return {"pha": tmp_path / "m" / "pha.mp4", "info": {}} if key == want else None
    monkeypatch.setattr(matte, "cached_matte", cached)
    got = capface.take_matte(ed, k, tmp_path, [f0], (360, 640))
    assert set(seen) == {want}                 # the plate's own request, never another matte
    # the auto matte starts at the plate's first frame (seek 0.2 s with the 0.1 s lead): frame 0 + lf
    assert abs(_width(got[f0][400]) - (30 + (100 + 20 * lf) * 0.5) / 3) <= 1


@needs_ffmpeg
def test_capface_passes_the_layer_matte_to_the_face_search(tmp_path, monkeypatch):
    ed = _setup(tmp_path, {"source": "cam", "matte": "m", "scale": 0.5, "x": 30, "y": 960})
    k = ed.takes[0]
    f0 = int(round(k.out * FPS))
    seen = {}
    monkeypatch.setattr(capface, "person_boxes", lambda img, seed, step, faces=None, matte=None: seen.setdefault("m", matte))
    capface.take_people(ed, k, tmp_path, {f0: np.zeros((640, 360, 3), np.uint8)}, [f0])
    m = seen["m"]
    assert m is not None and m.shape == (640, 360) and m[400].max() > 0.5 and m[100].max() == 0
