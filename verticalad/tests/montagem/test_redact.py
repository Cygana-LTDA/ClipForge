"""takes[].redact (2026-12-09, Shiva Switch part 2, «O que melhoraria» item 1).

A third-party pack on a hand-held console screen had to disappear. A static card over the screen let
the icons slip out (17.7 s and 19.2 s of the preview) because the console moved in the hand. Redact
regions hide parts of the PLATE with a blur or a solid fill, with boxes keyframed in output time, so
the hidden area follows the screen as it moves and changes size, under the cards and captions."""
import json
import shutil
import subprocess
from types import SimpleNamespace

import numpy as np
import pytest

import adlib
import base_stage
import module_home
import plate_filters
import preview
import take_plates
from media import media_tools


def _doc(takes, version=2, brand="shiva-labs"):
    d = {"schema": "clipforge.vertical-ad-edit", "version": version, "title": "t", "brand": brand, "fps": 30,
         "intro": {"seconds": 0.2, "videoLead": 0.1}, "variant": "organic", "endCard": "none", "takes": takes,
         "overlay": {"timeline": "timeline.js"}, "output": "out/001 - T.mp4"}
    if version == 2:
        d["sources"] = {"S": {"file": "src.mp4", "tonemap": "off"}}
    else:
        d["source"] = "src.mp4"
    return d


def _load(tmp_path, takes, version=2, brand="shiva-labs"):
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(_doc(takes, version, brand), ensure_ascii=False), encoding="utf-8")
    return adlib.load_edit(p)


MOVING = {"mode": "blur", "keys": [{"at": 0.0, "box": [100, 300, 200, 150]}, {"at": 0.8, "box": [500, 900, 400, 300]}]}
R1 = {"id": "R1", "source": "S", "start": 0.2, "end": 1.2, "audio": "mute", "redact": [MOVING]}


# ------------------------------------------------------------------ contract (adlib.validate_redact)

def test_redact_is_normalized_and_optional(tmp_path):
    ed = _load(tmp_path, [R1, {"id": "R2", "source": "S", "start": 1.2, "end": 1.5, "audio": "mute"}])
    r1, r2 = ed.takes
    assert r1.redact == [{"mode": "blur", "keys": [{"at": 0.0, "box": [100.0, 300.0, 200.0, 150.0]},
                                                   {"at": 0.8, "box": [500.0, 900.0, 400.0, 300.0]}]}]
    assert r2.redact is None and plate_filters.redact_filter(r2, 0, 30) == ""


def test_redact_is_accepted_in_v1(tmp_path):
    # the v1 plate is built by the same build_plates: the field is additive in both versions
    take = {"id": "R1", "start": 0.2, "end": 1.2, "text": "oi",
            "redact": [{"mode": "fill", "color": "#112233", "keys": [{"at": 0, "box": [0, 0, 1080, 200]}]}]}
    ed = _load(tmp_path, [take], version=1)
    assert ed.takes[0].redact[0]["color"] == "#112233"


@pytest.mark.parametrize("redact,msg", [
    ([], "lista de 1 a 8"),
    ({"mode": "blur"}, "lista de 1 a 8"),
    ([{"mode": "pixelate", "keys": [{"at": 0, "box": [0, 0, 10, 10]}]}], "mode 'pixelate' desconhecido"),
    ([{"mode": "blur", "color": "#000000", "keys": [{"at": 0, "box": [0, 0, 10, 10]}]}], "só vale com mode"),
    ([{"mode": "fill", "color": "black", "keys": [{"at": 0, "box": [0, 0, 10, 10]}]}], "#RRGGBB"),
    ([{"mode": "blur", "keys": [{"at": 0, "box": [0, 0, 10, 10]}], "label": "x"}], "desconhecido"),
    ([{"mode": "blur", "keys": []}], "keys deve ser uma lista"),
    ([{"mode": "blur", "keys": [{"at": 0, "box": [1000, 0, 200, 100]}]}], "sai do quadro 1080x1920"),
    ([{"mode": "blur", "keys": [{"at": 0, "box": [0, 1900, 100, 40]}]}], "sai do quadro 1080x1920"),
    ([{"mode": "blur", "keys": [{"at": 0, "box": [-5, 0, 100, 40]}]}], "sai do quadro"),
    ([{"mode": "blur", "keys": [{"at": 0, "box": [0, 0, 0, 40]}]}], "largura e altura"),
    ([{"mode": "blur", "keys": [{"at": 0, "box": [0, 0, 40]}]}], r"\[x, y, w, h\]"),
    ([{"mode": "blur", "keys": [{"at": 0.5, "box": [0, 0, 9, 9]}, {"at": 0.2, "box": [0, 0, 9, 9]}]}], "ordem de tempo"),
    ([{"mode": "blur", "keys": [{"at": 0.5, "box": [0, 0, 9, 9]}, {"at": 0.5, "box": [0, 0, 9, 9]}]}], "ordem de tempo"),
    ([{"mode": "blur", "keys": [{"at": 1.2, "box": [0, 0, 9, 9]}]}], "passa da duração do trecho"),
    ([{"mode": "blur", "keys": [{"at": -0.1, "box": [0, 0, 9, 9]}]}], ">= 0"),
    ([{"mode": "blur", "keys": [{"box": [0, 0, 9, 9]}]}], "sem outros campos"),
])
def test_invalid_redact_is_an_error_in_portuguese(tmp_path, redact, msg):
    with pytest.raises(ValueError, match=msg):
        _load(tmp_path, [{**R1, "redact": redact}])


def test_at_may_reach_the_last_frame_of_the_take(tmp_path):
    # the take is 1.0 s: a key exactly on its end is allowed (the box holds it)
    keys = [{"at": 0.0, "box": [0, 0, 9, 9]}, {"at": 1.0, "box": [10, 10, 9, 9]}]
    assert _load(tmp_path, [{**R1, "redact": [{"mode": "blur", "keys": keys}]}]).takes[0].redact


def test_box_interpolation_holds_the_ends():
    r = adlib.validate_redact([MOVING], "R1")[0]
    assert adlib.redact_box_at(r, -0.1) == (100, 300, 200, 150)        # the intro lead holds the first key
    assert adlib.redact_box_at(r, 0.4) == pytest.approx((300, 600, 300, 225))
    assert adlib.redact_box_at(r, 5.0) == (500, 900, 400, 300)


def test_filter_expression_matches_the_interpolation():
    # the FFmpeg expression (plate time t = n / fps, lead frames first) evaluated in Python
    r = adlib.validate_redact([MOVING], "R1")[0]
    lead, fps = 3, 30
    expr = plate_filters._keyed_expr(r["keys"], lambda b: b[0], lead, fps)
    env = {"lt": lambda a, b: float(a < b), "gte": lambda a, b: float(a >= b), "round": round}
    for n in (0, 3, 10, 15, 27, 40):
        want = adlib.redact_box_at(r, (n - lead) / fps)[0]
        assert eval(expr, {}, {**env, "t": n / fps}) == round(want)
    assert plate_filters.redact_filter(SimpleNamespace(redact=[r]), lead, fps).startswith("setpts=N/(30*TB),split=3")


def test_redact_changes_the_base_key_only_when_present(tmp_path, monkeypatch):
    # stage_base's receipt key lists every take; an edit without redact keeps its old key
    class Stop(Exception):
        pass

    def receipt(*a, **kw):
        raise Stop

    keys = []
    monkeypatch.setattr(base_stage, "input_key", lambda *a: keys.append(json.dumps(a, default=str)) or "k")
    monkeypatch.setattr(base_stage, "StageReceipt", receipt)
    for redact in (None, [MOVING], [{**MOVING, "mode": "fill"}]):
        take = {**R1} if redact else {k: v for k, v in R1.items() if k != "redact"}
        if redact:
            take["redact"] = redact
        ed = _load(tmp_path, [take])
        with pytest.raises(Stop):
            base_stage.stage_base(ed, tmp_path / "work", tmp_path / "cache")
    assert len(set(keys)) == 3 and "redact" not in keys[0]


# ------------------------------------------------------------------ real FFmpeg plates

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")


def _source(path, seconds=3.0):
    # a 6 px checkerboard: any blur over it reads as flat grey, any untouched pixel keeps the pattern
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"color=black:s=180x320:r=30:d={seconds},format=gray,"
                    "geq=lum='if(mod(X+Y,2),220,30)',scale=1080:1920:flags=neighbor,format=yuv420p",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "4", str(path)], check=True)


def _frames(path, fmt="gray") -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", fmt, "-"],
                         capture_output=True, check=True).stdout
    ch = 3 if fmt == "rgb24" else 1
    return np.frombuffer(raw, np.uint8).reshape(-1, 1920, 1080, ch).astype(float).squeeze(-1 if ch == 1 else None)


def _cut(img, box, margin=0):
    x, y, w, h = (int(round(v)) for v in box)
    return img[y + margin:y + h - margin, x + margin:x + w - margin]


def _outside(box_a, box_b, pad=40):
    """The largest part of box_b at least `pad` px away from box_a (below, above, right or left of it)."""
    ax, ay, aw, ah = box_a
    bx, by, bw, bh = box_b
    parts = [(bx, max(by, ay + ah + pad), bx + bw, by + bh), (bx, by, bx + bw, min(by + bh, ay - pad)),
             (max(bx, ax + aw + pad), by, bx + bw, by + bh), (bx, by, min(bx + bw, ax - pad), by + bh)]
    x0, y0, x1, y1 = max(parts, key=lambda r: max(0, r[2] - r[0]) * max(0, r[3] - r[1]))
    assert x1 - x0 >= 20 and y1 - y0 >= 20, "boxes too close for an untouched probe"
    return (x0, y0, x1 - x0, y1 - y0)


def _plates(tmp_path, takes, brand="shiva-labs"):
    work = tmp_path / "work"
    work.mkdir(parents=True, exist_ok=True)
    _source(tmp_path / "src.mp4")
    ed = _load(tmp_path, takes, brand=brand)
    outs = {i: work / f"v_{k.id}.mp4" for i, k in enumerate(ed.takes)}
    take_plates.build_plates(ed, work, None, outs)
    return ed, outs


R2 = {"id": "R2", "source": "S", "start": 1.2, "end": 1.7, "audio": "mute",
      "picture": {"source": "S", "start": 0.5, "freeze": True},
      "redact": [{"mode": "fill", "keys": [{"at": 0.0, "box": [300, 1200, 300, 200]}, {"at": 0.4, "box": [420, 1350, 200, 100]}]}]}
R3 = {"id": "R3", "source": "S", "start": 1.7, "end": 2.3, "audio": "mute",
      "picture": {"source": "S", "start": 1.0, "end": 2.0, "speed": {"from": 2.0, "to": 1.0}},
      "redact": [{"mode": "fill", "color": "#00FF00", "keys": [{"at": 0.0, "box": [60, 60, 240, 240]}, {"at": 0.5, "box": [700, 1500, 300, 300]}]},
                 {"mode": "blur", "keys": [{"at": 0.0, "box": [600, 300, 300, 300]}]}]}


def _plain(take):
    return {k: v for k, v in take.items() if k != "redact"}


@pytest.mark.render
@needs_ffmpeg
def test_moving_blur_box_follows_its_keys_in_a_real_plate(tmp_path):
    ed, outs = _plates(tmp_path / "a", [R1])
    _, plain = _plates(tmp_path / "b", [_plain(R1)])
    got, ref = _frames(outs[0]), _frames(plain[0])
    lead = 3                                                  # intro.videoLead 0.1 s on the first take
    assert len(got) == len(ref) == ed.takes[0].frames + lead
    region = ed.takes[0].redact[0]
    for t_here, t_other in ((0.1, 0.7), (0.7, 0.1)):
        n = lead + round(t_here * 30)
        here, other = adlib.redact_box_at(region, t_here), adlib.redact_box_at(region, t_other)
        assert here != other and here[2:] != other[2:]          # it moves AND changes size
        assert _cut(ref[n], here, 12).std() > 40               # the checkerboard is there...
        assert _cut(got[n], here, 12).std() < 6                # ...and is blurred flat inside the box
        free = _outside(here, other)
        assert np.abs(_cut(got[n], free) - _cut(ref[n], free)).mean() < 5   # where it was / will be: untouched
        assert np.abs(got[n][:250] - ref[n][:250]).mean() < 5               # far from every box: untouched


@pytest.mark.render
@needs_ffmpeg
def test_fill_on_freeze_and_ramp_pictures(tmp_path):
    ed, outs = _plates(tmp_path / "a", [R1, R2, R3])
    _, plain = _plates(tmp_path / "b", [_plain(R1), _plain(R2), _plain(R3)])
    # freeze (R2): kit dark background (#0A0A0A of shiva-labs) moving with its keys
    got, ref = _frames(outs[1]), _frames(plain[1])
    region = ed.takes[1].redact[0]
    for n in (2, 13):
        box = adlib.redact_box_at(region, n / 30)
        inside = _cut(got[n], box, 6)
        assert inside.mean() < 30 and inside.std() < 3        # 10 in full range, ~25 if read as limited
        assert _cut(ref[n], box, 6).std() > 40
        # the edges land on the interpolated box of THIS frame (one frame off is ~10 px here)
        x0, y0, x1 = round(box[0]), round(box[1]), round(box[0] + box[2])
        rows = slice(y0 + 20, y0 + 60)
        assert got[n][rows, x0 + 2:x0 + 5].mean() < 30 and got[n][rows, x1 - 5:x1 - 2].mean() < 30
        assert np.abs(got[n][rows, x0 - 6:x0 - 3] - ref[n][rows, x0 - 6:x0 - 3]).mean() < 8
        assert np.abs(got[n][rows, x1 + 3:x1 + 6] - ref[n][rows, x1 + 3:x1 + 6]).mean() < 8
    a, b =adlib.redact_box_at(region, 2 / 30), adlib.redact_box_at(region, 13 / 30)
    free = _outside(b, a)                               # area of the early box left uncovered later
    assert np.abs(_cut(got[13], free) - _cut(ref[13], free)).mean() < 5
    # ramp (R3): applied to the assembled sequence, explicit colour plus a second (blur) region
    got, ref = _frames(outs[2], "rgb24"), _frames(plain[2], "rgb24")
    assert len(got) == ed.takes[2].frames
    fill, blur = ed.takes[2].redact
    for n in (1, 14):
        g = _cut(got[n], adlib.redact_box_at(fill, n / 30), 8).reshape(-1, 3).mean(0)
        assert g[1] > 200 and g[0] < 60 and g[2] < 60
        assert _cut(got[n], blur["keys"][0]["box"], 12).std() < 8
    early = adlib.redact_box_at(fill, 1 / 30)
    assert np.abs(_cut(got[14], early) - _cut(ref[14], early)).mean() < 5


@pytest.mark.render
@needs_ffmpeg
def test_changing_a_box_re_encodes_only_that_plate(tmp_path, monkeypatch):
    encodes = []
    real = media_tools.run
    monkeypatch.setattr(media_tools, "run", lambda cmd, *a, **kw: (encodes.append(cmd) if "libx264" in cmd else None) or real(cmd, *a, **kw))
    work, cache = tmp_path / "work", tmp_path / "cache"
    work.mkdir()
    _source(tmp_path / "src.mp4", 1.5)
    other = {"id": "R2", "source": "S", "start": 1.2, "end": 1.4, "audio": "mute"}

    def plates(redact):
        ed = _load(tmp_path, [{**R1, "redact": redact}, other])
        encodes.clear()
        take_plates.build_plates(ed, work, cache, {0: work / "v_R1.mp4", 1: work / "v_R2.mp4"})
        return len(encodes)

    assert plates([MOVING]) == 2
    assert plates([MOVING]) == 0
    moved = {**MOVING, "keys": [MOVING["keys"][0], {"at": 0.8, "box": [500, 900, 400, 310]}]}
    assert plates([moved]) == 1


# ------------------------------------------------------------------ preview

def test_preview_marks_the_boxes_of_each_key_frame(tmp_path):
    ed = _load(tmp_path, [R1, {"id": "R2", "source": "S", "start": 1.2, "end": 1.5, "audio": "mute"}])
    timing = {"fps": 30, "frames": ed.total_frames, "endCard": ed.end_card, "glitch": [],
              "takes": [{"id": k.id, "out": k.out, "end": k.out_end} for k in ed.takes]}
    entries = [{"frame": 3, "t": 0.1}, {"frame": 6 + 18, "t": 0.8}, {"frame": 37, "t": 1.233}]
    boxes = preview.redact_marks(ed, entries)
    # frame 3 is the lead of R1 (intro 6 frames, lead 3): the first key; frame 24 is t 0.6 of R1
    assert boxes[0] == [("blur", (100, 300, 300, 450))]
    x, y, w, h = adlib.redact_box_at(ed.takes[0].redact[0], 0.6)
    assert boxes[1] == [("blur", (round(x), round(y), round(x + w), round(y + h)))]
    assert boxes[2] == []
    f = preview.build_filter(entries, 30, timing, True, None, mask="null", redact=boxes)
    assert f.count("enable='eq(n,0)'") >= 1 and "lime" in f


# ------------------------------------------------------------------ same fixtures as ClipForge.Core

CORE_FIXTURES = module_home.MODULE_DIR.parent / "backend" / "tests" / "ClipForge.Core.Tests" / "Fixtures" / "vertical-ad"


@pytest.mark.parametrize("name,msg", [
    ("edit-v2-redact.json", None),
    ("edit-v2-invalid-redact-box-outside.json", "sai do quadro 1080x1920"),
    ("edit-v2-invalid-redact-keys-order.json", "ordem de tempo"),
    ("edit-v2-invalid-redact-after-end.json", "passa da duração do trecho"),
    ("edit-v2-invalid-redact-mode.json", "desconhecido"),
])
def test_core_fixtures_get_the_same_verdict(name, msg):
    # VerticalAdEditRedactTests / VerticalAdEditContractTests read these files: both sides must agree
    if msg is None:
        ed = adlib.load_edit(CORE_FIXTURES / name)
        assert [len(k.redact or []) for k in ed.takes] == [2, 1]
        assert ed.takes[0].redact[1] == {"mode": "fill", "color": "#101010", "keys": [{"at": 0.5, "box": [40.0, 1700.0, 260.0, 90.0]}]}
    else:
        with pytest.raises(ValueError, match=msg):
            adlib.load_edit(CORE_FIXTURES / name)
