"""takes[].layers (2026-12-10, Cygana react «site feito por IA», nota geral item 1).

The presenter, cut out with RVM, sat in a corner over the mobile site in full screen. takes[].picture
only swaps the whole image, so each take needed a hand-made "placa" (site + fgr/pha alphamerge + iPhone
audio in a MOV) used as a source, with the edge fade and the alpha levels baked in. Layers compose
another source, optionally cut out, over the take's image inside the plate, before the take's grade
and zoom (the plates were graded as a whole)."""
import json
import shutil
import subprocess

import numpy as np
import pytest

import adlib
import base_stage
import layer_plan
import module_home
import plate_filters
import take_plates
from media import matte

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
CORE_FIXTURES = module_home.MODULE_DIR.parent / "backend" / "tests" / "ClipForge.Core.Tests" / "Fixtures" / "vertical-ad"


def _doc(takes, version=2, grade="neutral", lead=0.1):
    d = {"schema": "clipforge.vertical-ad-edit", "version": version, "title": "t", "brand": "cygana", "fps": 30,
         "intro": {"seconds": 0.2, "videoLead": lead}, "variant": "organic", "endCard": "none", "takes": takes,
         "grade": grade, "frame": {"scale": 1.0, "cropX": 0, "cropY": 0, "face": [540, 960]},
         "overlay": {"timeline": "timeline.js"}, "output": "out/001 - T.mp4"}
    if version == 2:
        d["sources"] = {"site": {"file": "site.mp4", "tonemap": "off"}, "cam": {"file": "cam.mp4", "tonemap": "off"}}
    else:
        d["source"] = "cam.mp4"
    return d


def _load(tmp_path, takes, **kw):
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(_doc(takes, **kw), ensure_ascii=False), encoding="utf-8")
    return adlib.load_edit(p)


FACE = {"source": "cam", "matte": "auto", "scale": 0.52, "x": -30, "y": 922, "feather": {"right": 220}, "alpha": [120, 235]}
R1 = {"id": "R1", "source": "cam", "start": 0.2, "end": 1.0, "text": "olha isso",
      "picture": {"source": "site", "start": 0.0}, "layers": [FACE]}


# ------------------------------------------------------------------ contract (adlib.validate_layers)

def test_layers_are_normalized_with_their_defaults(tmp_path):
    ed = _load(tmp_path, [R1, {"id": "R2", "source": "site", "start": 1.0, "end": 1.4, "audio": "mute",
                               "layers": [{"source": "cam", "start": 3.5}]}])
    r1, r2 = ed.takes
    # the take's own source: the layer starts with the take (same file as the audio, in sync)
    assert r1.layers == [{"source": "cam", "start": 0.2, "matte": "auto", "warmup": 1.0, "scale": 0.52, "x": -30,
                          "y": 922, "feather": {"left": 0, "right": 220, "top": 0, "bottom": 0}, "alpha": [120, 235]}]
    assert r2.layers == [{"source": "cam", "start": 3.5, "matte": None, "warmup": None, "scale": 1.0, "x": 0, "y": 0,
                          "feather": 0, "alpha": None}]


@pytest.mark.parametrize("layers,msg", [
    ([], "lista de 1 a 4"),
    ([FACE] * 5, "lista de 1 a 4"),
    ({"source": "cam"}, "lista de 1 a 4"),
    ([{"source": "nada"}], "não está declarada"),
    ([{**FACE, "opacity": 0.5}], "desconhecido"),
    ([{**FACE, "matte": None}], "matte deve ser"),
    ([{**FACE, "matte": ""}], "matte deve ser"),
    ([{**FACE, "scale": 0}], "scale deve ser"),
    ([{**FACE, "scale": 5}], "scale deve ser"),
    ([{**FACE, "x": 10.5}], "inteiro"),
    ([{**FACE, "x": 1080}], "fora do quadro"),
    ([{**FACE, "y": 2000}], "fora do quadro"),
    ([{**FACE, "feather": -1}], "feather deve ir"),
    ([{**FACE, "feather": {"middle": 10}}], "borda"),
    ([{**FACE, "feather": {}}], "feather deve ser"),
    ([{**FACE, "feather": None}], "feather deve ser"),
    ([{**FACE, "alpha": [200, 100]}], "lo < hi"),
    ([{**FACE, "alpha": [0, 256]}], "lo < hi"),
    ([{"source": "cam", "alpha": [0, 255]}], "só vale com matte"),
    ([{"source": "cam", "warmup": 0.5}], "só vale com"),
    ([{**FACE, "warmup": 9}], "warmup deve ser"),
    ([{"source": "site"}], "start é obrigatório"),
    ([{"source": "cam", "start": -1}], ">= 0"),
])
def test_invalid_layers_are_errors_in_portuguese(tmp_path, layers, msg):
    with pytest.raises(ValueError, match=msg):
        _load(tmp_path, [{**R1, "layers": layers}])


def test_layers_need_v2_and_no_ramp(tmp_path):
    with pytest.raises(ValueError, match="requires version 2"):
        _load(tmp_path, [{"id": "R1", "start": 0.2, "end": 1.0, "text": "oi", "layers": [{"source": "main"}]}], version=1)
    ramp = {**R1, "picture": {"source": "site", "start": 0.0, "end": 1.6, "speed": 2}}
    with pytest.raises(ValueError, match="rampa"):
        _load(tmp_path, [ramp])
    _load(tmp_path, [{**R1, "picture": {"source": "site", "start": 0.4, "freeze": True}}])    # freeze is fine


def test_filter_parts_join_back_into_the_plate_filter(tmp_path):
    takes = [R1, {**R1, "id": "R2", "zoom": 1.1, "frame": {"scale": 1.2, "cropX": 40, "cropY": 100}}]
    for grade in ("lotus-dark", {"preset": "neutral", "exposure": 0.2, "vignette": 0.5}):
        ed = _load(tmp_path, takes, grade=grade)
        for k in ed.takes:
            for hdr in (False, True):
                pre, post = plate_filters.take_filter_parts(ed, k, hdr)
                assert ",".join(pre + post) == plate_filters.take_video_filter(ed, k, hdr)
                assert pre[-1].startswith("crop=1080:1920") and post[-1] == "setsar=1"


def test_feather_number_fades_only_the_edges_inside_the_frame():
    layer = {"feather": 220, "x": -30, "y": 922}
    # 1080x1920 at 0.52 = 562x998: left edge off the frame, bottom on the frame border
    assert layer_plan.feather_edges(layer, (1080, 1920), (562, 998)) == {"left": 0, "right": 220, "top": 220, "bottom": 0}
    assert layer_plan.feather_edges({**layer, "feather": 0}, (1080, 1920), (562, 998)) == dict.fromkeys(adlib.LAYER_FEATHER_EDGES, 0)
    explicit = {"left": 0, "right": 220, "top": 0, "bottom": 0}
    assert layer_plan.feather_edges({**layer, "feather": explicit}, (1080, 1920), (562, 998)) == explicit
    assert layer_plan.feather_mask(dict.fromkeys(adlib.LAYER_FEATHER_EDGES, 0), (1080, 1920), 30, "m") is None


def test_layers_change_the_base_key_only_when_present(tmp_path, monkeypatch):
    class Stop(Exception):
        pass

    def receipt(*a, **kw):
        raise Stop

    keys = []
    monkeypatch.setattr(base_stage, "input_key", lambda *a: keys.append(json.dumps(a, default=str)) or "k")
    monkeypatch.setattr(base_stage, "StageReceipt", receipt)
    plain = {k: v for k, v in R1.items() if k != "layers"}
    for take in (plain, R1, {**R1, "layers": [{**FACE, "x": 0}]}):
        ed = _load(tmp_path, [take])
        with pytest.raises(Stop):
            base_stage.stage_base(ed, tmp_path / "work", tmp_path / "cache")
    assert len(set(keys)) == 3 and "layers" not in keys[0]


# ------------------------------------------------------------------ real FFmpeg plates

def _solid(path, color, seconds=2.0, vf="format=yuv420p"):
    lav = f"color=c={color}:s=1080x1920:r=30:d={seconds}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", lav, "-vf", vf,
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "4", str(path)], check=True)
    return path


def _frames(path, fmt="rgb24", ch=3):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", fmt, "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 1920, 1080, ch).astype(float)


def _matte_folder(folder, cam, frames=60, left=90, right=210):
    """A matte.py --out folder by hand: red foreground, alpha `left` on the left half and `right` on the right."""
    folder.mkdir(parents=True)
    _solid(folder / "fgr.mp4", "red", frames / 30)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r=30:d={frames / 30}",
                    "-vf", f"format=gray,geq=lum='if(lt(X,540),{left},{right})'", "-c:v", "libx264", "-preset", "ultrafast",
                    "-qp", "0", "-pix_fmt", "gray", str(folder / "pha.mp4")], check=True)
    (folder / "matte.json").write_text(json.dumps({"source": str(cam.resolve()), "start": 0.0, "end": frames / 30,
                                                   "fps": 30, "frames": frames}), encoding="utf-8")


def _plates(tmp_path, takes, cache=None, **kw):
    work = tmp_path / "work"
    work.mkdir(parents=True, exist_ok=True)
    if not (tmp_path / "site.mp4").exists():
        _solid(tmp_path / "site.mp4", "0x3060C0")
    if not (tmp_path / "cam.mp4").exists():
        _solid(tmp_path / "cam.mp4", "0xF0F0F0")
    ed = _load(tmp_path, takes, **kw)
    outs = {i: work / f"v_{k.id}.mp4" for i, k in enumerate(ed.takes)}
    take_plates.build_plates(ed, work, cache, outs)
    return ed, outs


def _mean(img, box):
    x, y, w, h = box
    return img[y:y + h, x:x + w].reshape(-1, 3).mean(0)


@needs_ffmpeg
def test_picture_in_picture_layer_with_feather(tmp_path):
    take = {"id": "R1", "source": "cam", "start": 0.2, "end": 0.6, "audio": "mute",
            "picture": {"source": "site", "start": 0.0},
            "layers": [{"source": "cam", "scale": 0.25, "x": 100, "y": 200, "feather": {"right": 80}}]}
    ed, outs = _plates(tmp_path, [take])
    got = _frames(outs[0])
    assert len(got) == ed.takes[0].frames + 3                     # the intro lead (0.1 s) included
    f = got[5]
    site, cam = _mean(f, (700, 1200, 100, 100)), _mean(f, (120, 300, 100, 100))
    assert site[2] > 150 and site[0] < 90                         # blue site around the layer
    assert cam.min() > 200                                        # the light layer, opaque inside
    # 270x480 at (100, 200): the right edge fades to the site over the last 80*0.25 = 20 px
    row = f[400, :, 0]
    assert row[300] > 200 and row[367] < row[358] < row[300] - 10 and row[372] < 90


@needs_ffmpeg
def test_matte_folder_with_alpha_levels(tmp_path):
    layer = {"source": "cam", "matte": "m", "scale": 0.5, "x": 0, "y": 960}
    take = {"id": "R1", "source": "cam", "start": 0.3, "end": 0.7, "audio": "mute", "picture": {"source": "site", "start": 0.0}}
    got = {}
    for name, extra in (("plain", {}), ("levels", {"alpha": [100, 200]})):
        d = tmp_path / name
        d.mkdir()
        _matte_folder(d / "m", _solid(d / "cam.mp4", "0xF0F0F0"))
        _, outs = _plates(d, [{**take, "layers": [{**layer, **extra}]}])
        got[name] = _frames(outs[0])[4]
    plain, lv = got["plain"], got["levels"]
    p_left, p_right = _mean(plain, (60, 1200, 100, 100)), _mean(plain, (330, 1200, 100, 100))
    assert 80 < p_left[0] < 160 and 200 < p_right[0] and p_right[2] < 100    # raw alpha 90 and 210: partial mixes
    left, right = _mean(lv, (60, 1200, 100, 100)), _mean(lv, (330, 1200, 100, 100))
    assert left[2] > 150 and left[0] < 90                         # alpha 90 <= lo: the site shows
    assert right[0] > 200 and right[1] < 60 and right[2] < 60      # alpha 210 >= hi: opaque red
    # outside the layer both plates are the site
    assert np.abs(_mean(lv, (700, 300, 200, 200)) - _mean(plain, (700, 300, 200, 200))).max() < 3


@needs_ffmpeg
def test_matte_folder_must_cover_the_layer_and_come_from_its_source(tmp_path):
    cam = _solid(tmp_path / "cam.mp4", "0xF0F0F0")
    _matte_folder(tmp_path / "m", cam, frames=12)
    take = {"id": "R1", "source": "cam", "start": 0.3, "end": 0.7, "audio": "mute", "picture": {"source": "site", "start": 0.0},
            "layers": [{"source": "cam", "matte": "m"}]}
    with pytest.raises(ValueError, match="cobre 0.00-0.40 s"):
        _plates(tmp_path, [take])
    other = _solid(tmp_path / "outra.mp4", "white", 0.5)
    doc = json.loads((tmp_path / "m" / "matte.json").read_text(encoding="utf-8"))
    (tmp_path / "m" / "matte.json").write_text(json.dumps({**doc, "frames": 60, "source": str(other)}), encoding="utf-8")
    with pytest.raises(ValueError, match="foi recortado de"):
        _plates(tmp_path, [take])


@needs_ffmpeg
def test_layer_keeps_moving_over_a_frozen_picture_and_redact_covers_it(tmp_path):
    _solid(tmp_path / "cam.mp4", "white", vf="fade=t=in:st=0:d=2,format=yuv420p")     # brightens every frame
    take = {"id": "R1", "source": "cam", "start": 0.5, "end": 1.0, "audio": "mute",
            "picture": {"source": "site", "start": 0.3, "freeze": True},
            "layers": [{"source": "cam", "scale": 0.5, "x": 0, "y": 0}],
            "redact": [{"mode": "fill", "color": "#00FF00", "keys": [{"at": 0, "box": [0, 0, 200, 200]}]}]}
    _, outs = _plates(tmp_path, [take])
    got = _frames(outs[0])
    assert np.abs(got[2][300:900, 300:500] - got[12][300:900, 300:500]).mean() > 5     # the layer moves
    assert np.abs(got[2][1200:, 700:] - got[12][1200:, 700:]).mean() < 1                # the site is frozen
    g = _mean(got[6], (20, 20, 150, 150))
    assert g[1] > 200 and g[0] < 60                                                    # redact over the layer


@needs_ffmpeg
def test_automatic_matte_is_cached_with_the_plate(tmp_path, monkeypatch):
    from test_matte import FakeRvm
    model = tmp_path / "rvm.onnx"
    model.write_bytes(b"fake")
    monkeypatch.setenv(matte.MODEL_ENV, str(model))
    sessions = []
    monkeypatch.setattr(matte, "_session", lambda m: sessions.append(FakeRvm()) or sessions[-1])
    take = {"id": "R1", "source": "cam", "start": 0.3, "end": 0.5, "audio": "mute", "picture": {"source": "site", "start": 0.0},
            "layers": [{"source": "cam", "matte": "auto", "warmup": 0.2, "scale": 0.5, "x": 540, "y": 960}]}
    cache = tmp_path / "cache"
    ed, outs = _plates(tmp_path, [take], cache=cache)
    assert len(sessions) == 1 and len(_frames(outs[0])) == ed.takes[0].frames + 3
    _plates(tmp_path, [take], cache=cache)                    # plate from the cache: no matte, no network
    assert len(sessions) == 1
    _plates(tmp_path, [{**take, "layers": [{**take["layers"][0], "x": 500}]}], cache=cache)
    assert len(sessions) == 1                                 # moved layer: new plate, same matte
    _plates(tmp_path, [{**take, "layers": [{**take["layers"][0], "warmup": 0.1}]}], cache=cache)
    assert len(sessions) == 2                                 # another warm-up: another matte


# ------------------------------------------------------------------ same fixtures as ClipForge.Core

@pytest.mark.parametrize("name,msg", [
    ("edit-v2-layers.json", None),
    ("edit-v2-invalid-layers-alpha.json", "lo < hi"),
    ("edit-v2-invalid-layers-start.json", "start é obrigatório"),
    ("edit-v2-invalid-layers-unknown-key.json", "desconhecido"),
    ("edit-v2-invalid-layers-ramp.json", "rampa"),
])
def test_core_fixtures_get_the_same_verdict(name, msg):
    # VerticalAdEditLayersTests reads these files: both sides must agree
    if msg is None:
        ed = adlib.load_edit(CORE_FIXTURES / name)
        assert [len(k.layers or []) for k in ed.takes] == [1, 2]
        assert ed.takes[0].layers[0]["feather"] == {"left": 0, "right": 220, "top": 0, "bottom": 0}
        assert ed.takes[1].layers[1] == {"source": "site", "start": 12.5, "matte": None, "warmup": None, "scale": 0.3,
                                         "x": 700, "y": 200, "feather": 40, "alpha": None}
    else:
        with pytest.raises(ValueError, match=msg):
            adlib.load_edit(CORE_FIXTURES / name)
