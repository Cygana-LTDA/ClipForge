"""face.py: edit -> raw conversion, skin heuristic on synthetic images, strip crop and filter."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest


import face  # noqa: E402

SKIN = (219, 153, 123)     # Cygana face (tone-mapped)
WALL = (90, 110, 140)      # blue-grey, not skin
WOOD = (130, 93, 66)       # AtomX wall: inside the skin chroma box, but static


# ---------------------------------------------------------------- edit.json -> raw

def test_edit_face_to_raw_v1_cygana():
    frame = {"scale": 1.3, "cropX": 0, "cropY": 540, "face": [630, 640]}
    x, y = face.edit_face_to_raw(frame["face"], frame)
    assert (round(x, 1), round(y, 1)) == (484.6, 907.7)


def test_edit_face_to_raw_defaults_match_build():
    # the defaults of the base (adlib.FRAME_DEFAULTS): scale 1.2, cropX 0, cropY 220
    x, y = face.edit_face_to_raw([648, 690], {})
    assert (x, y) == pytest.approx((540.0, 758.333), abs=1e-3)


def test_edit_face_to_raw_v2_normalisation():
    frame = {"scale": 1.1, "cropX": 54, "cropY": 120}
    x1, y1 = face.edit_face_to_raw([560, 700], frame)
    x2, y2 = face.edit_face_to_raw([560, 700], frame, norm=2.0)   # 2160-wide raw
    assert (x2, y2) == pytest.approx((2 * x1, 2 * y1))
    x3, y3 = face.edit_face_to_raw([560, 700], frame, norm=(2.0, 3.0))
    assert (x3, y3) == pytest.approx((2 * x1, 3 * y1))


@pytest.mark.parametrize("face_out,frame", [([1], {}), ("640,700", {}), ([1, 2], {"scale": 0})])
def test_edit_face_to_raw_rejects_bad_input(face_out, frame):
    with pytest.raises(ValueError):
        face.edit_face_to_raw(face_out, frame)


def _edit(tmp_path, doc, name="edit.json"):
    """A minimal edit adlib.load_edit accepts (intro, endCard, takes) plus ``doc``."""
    base = {"schema": "clipforge.vertical-ad-edit", "brand": "pixel", "overlay": {"timeline": "t.js"}, "fps": 30, "intro": {"seconds": 1.0}, "endCard": {"seconds": 1.0}}
    p = tmp_path / name
    p.write_text(json.dumps({**base, **doc}), encoding="utf-8")
    return p


def _probe(sizes):
    """probe_frame stub: decoded (w, h) per file name, HDR irrelevant here."""
    return lambda src: (*sizes[Path(src).name], True)


def test_face_from_edit_v1(tmp_path, monkeypatch):
    monkeypatch.setattr(face, "probe_frame", _probe({"raw.MOV": (1080, 1920)}))
    v1 = _edit(tmp_path, {"version": 1, "source": "raw.MOV",
                          "frame": {"scale": 1.2, "cropX": 0, "cropY": 360, "face": [650, 700]},
                          "takes": [{"id": "R1", "start": 4.0, "end": 6.85}]})
    assert face.face_from_edit(v1, str(tmp_path / "raw.MOV")) == {"x": 541.7, "y": 883.3, "method": "edit", "take": "R1"}
    # the edit's own source when SOURCE is not given
    assert face.face_from_edit(v1)["x"] == 541.7
    # a v1 edit cut from another file (Pixel's concatenation): same set-up assumed, flagged
    monkeypatch.setattr(face, "probe_frame", _probe({"raw.MOV": (1080, 1920), "other.MOV": (1080, 1920)}))
    other = face.face_from_edit(v1, str(tmp_path / "other.MOV"))
    assert other["take"] is None and other["sourceMatches"] is False and other["x"] == 541.7


def _v2(tmp_path):
    return _edit(tmp_path, {
        "version": 2,
        "sources": {"A": {"file": "a.MOV"}, "B": {"file": "b4k.MOV"}},
        "frame": {"scale": 1.0, "cropX": 0, "cropY": 0, "face": [540, 700]},
        "takes": [{"id": "R1", "source": "A", "start": 1.0, "end": 3.0},
                  {"id": "R2", "source": "B", "start": 10.0, "end": 12.0, "frame": {"cropX": 100}},
                  {"id": "R3", "source": "B", "start": 20.0, "end": 22.0, "frame": {"scale": 1.25, "face": [500, 900]}}]})


def test_face_from_edit_v2_per_take_and_normalisation(tmp_path, monkeypatch):
    monkeypatch.setattr(face, "probe_frame", _probe({"a.MOV": (1080, 1920), "b4k.MOV": (2160, 3840)}))
    ed = _v2(tmp_path)
    a, b = str(tmp_path / "a.MOV"), str(tmp_path / "b4k.MOV")
    # source A, 1080 wide: the normalisation is the identity
    assert face.face_from_edit(ed, a) == {"x": 540.0, "y": 700.0, "method": "edit", "take": "R1"}
    # source B is 4K: plate (540+100, 700) in the 1080-wide frame -> x2 in the raw frame
    assert face.face_from_edit(ed, b, window=(9.5, 12.5)) == {"x": 1280.0, "y": 1400.0, "method": "edit", "take": "R2"}
    # same source, another take with its own scale and face: the window picks it...
    r3 = face.face_from_edit(ed, b, window=(19.0, 23.0))
    assert r3["take"] == "R3" and (r3["x"], r3["y"]) == (800.0, 1440.0)
    # ...and so does --take
    assert face.face_from_edit(ed, b, take="R3") == r3
    # no window: first take of the source
    assert face.face_from_edit(ed, b)["take"] == "R2"
    with pytest.raises(ValueError, match="not from"):
        face.face_from_edit(ed, a, take="R3")
    with pytest.raises(KeyError):
        face.face_from_edit(ed, a, take="R9")


def test_normalisation_rounds_like_the_scale_filter():
    assert face.normalisation(1080, 1920) == (1.0, 1.0)
    kx, ky = face.normalisation(2160, 3840)
    assert (kx, ky) == (2.0, 2.0)
    kx, ky = face.normalisation(1440, 2561)       # 1080 x 1920.75 -> 1920 (even)
    assert kx == pytest.approx(1440 / 1080) and ky == pytest.approx(2561 / 1920)


def test_face_from_edit_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(face, "probe_frame", _probe({"r.MOV": (1080, 1920)}))
    no_face = _edit(tmp_path, {"version": 1, "source": "r.MOV", "frame": {"scale": 1.2},
                               "takes": [{"id": "R1", "start": 0, "end": 1}]})
    with pytest.raises(ValueError, match="frame.face"):     # FRAME_DEFAULTS' face is not a measurement
        face.face_from_edit(no_face, str(tmp_path / "r.MOV"))
    bad_version = _edit(tmp_path, {"version": 9, "frame": {"face": [1, 2]}, "takes": [{"id": "R1", "start": 0, "end": 1}]})
    with pytest.raises(ValueError, match="version"):
        face.face_from_edit(bad_version, str(tmp_path / "r.MOV"))
    outside = _edit(tmp_path, {"version": 1, "source": "r.MOV", "frame": {"scale": 0.5, "cropX": 0, "cropY": 0, "face": [900, 100]},
                               "takes": [{"id": "R1", "start": 0, "end": 1}]})
    with pytest.raises(ValueError, match="outside"):
        face.face_from_edit(outside, str(tmp_path / "r.MOV"))
    v2_bad_frame = _edit(tmp_path, {"version": 2, "sources": {"A": {"file": "r.MOV"}},
                                    "frame": {"scale": 1.0, "cropx": 5, "face": [1, 2]},
                                    "takes": [{"id": "R1", "source": "A", "start": 0, "end": 1}]})
    with pytest.raises(ValueError):                          # adlib.load_edit validation, not repaired
        face.face_from_edit(v2_bad_frame, str(tmp_path / "r.MOV"))


def test_parse_face():
    assert face.parse_face("640, 700.5") == (640.0, 700.5)
    for bad in ("640", "a,b", "1,2,3", "nan,1"):
        with pytest.raises(ValueError):
            face.parse_face(bad)


# ---------------------------------------------------------------- skin heuristic

def test_skin_mask_colours():
    img = np.array([[SKIN, WALL, (255, 255, 255), (10, 10, 10), WOOD]], dtype=np.uint8)
    assert face.skin_mask(img).tolist() == [[True, False, False, False, True]]


def test_components_and_fill_holes():
    m = np.zeros((10, 10), bool)
    m[1:4, 1:4] = True
    m[6:9, 6:9] = True
    assert sorted(len(c) for c in face.components(m)) == [9, 9]
    ring = np.zeros((7, 7), bool)
    ring[1:6, 1:6] = True
    ring[3, 3] = False
    assert face.fill_holes(ring)[3, 3]
    assert not face.fill_holes(ring)[0, 0]


def _walk(m):
    """The regions of a mask the slow and obvious way, pixel by pixel: in the order of their first pixel."""
    left, out = {tuple(p) for p in np.argwhere(m).tolist()}, []
    while left:
        todo, region = [min(left)], []
        left.remove(todo[0])
        while todo:
            y, x = todo.pop()
            region.append([y, x])
            for p in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if p in left:
                    left.remove(p)
                    todo.append(p)
        out.append(sorted(region))
    return out


def _masks():
    yy, xx = np.mgrid[:16, :23]
    rings = np.maximum(abs(yy - 8), abs(xx - 11)) % 2 == 0
    comb = (xx % 3 == 0) | (yy == 15)                      # many regions that turn out to be one in the last row
    yield from (yy < 0, yy >= 0, yy % 2 == 0, xx % 3 == 0, (yy + xx) % 2 == 0, (yy % 4 < 2) & (xx % 4 < 2), rings, ~rings, comb, ~comb)
    rng = np.random.default_rng(27)
    for fill in np.linspace(0.05, 0.95, 40):
        yield rng.random(rng.integers(1, 24, 2)) < fill


def test_regions_are_those_of_a_walk_pixel_by_pixel():
    """Same regions, in the same order (the first of two equal ones wins in _best_blob), touching by a side and never by a corner."""
    for m in _masks():
        regions = _walk(m)
        assert [c.tolist() for c in face.components(m)] == regions
        assert [len(ys) for ys, _ in face.blobs(m, 4)] == [len(r) for r in regions if len(r) >= 4]
        lab, n = face.label(m)
        assert n == len(regions) and [int(lab[r[0][0], r[0][1]]) for r in regions] == list(range(1, n + 1))
        h, w = m.shape
        filled = m.copy()
        for r in _walk(~m):
            if not any(y in (0, h - 1) or x in (0, w - 1) for y, x in r):
                filled[tuple(np.array(r).T)] = True
        assert (face.fill_holes(m) == filled).all()


def _scene(n=9, w=180, h=320, face_xy=(90, 130), wood=True, seed=0):
    """Static camera: wall (+ skin-coloured wood panel), dark body, a skin face that moves a few px."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:h, :w]
    frames = []
    for i in range(n):
        img = np.empty((h, w, 3), np.float32)
        img[:] = WALL
        if wood:
            img[:, :35] = WOOD                       # skin-coloured but never moves
        dx, dy = (i % 3) - 1, ((i // 3) % 3) - 1
        fx, fy = face_xy[0] + 2 * dx, face_xy[1] + 2 * dy
        body = ((xx - fx) / 45) ** 2 + ((yy - (fy + 110)) / 70) ** 2 <= 1
        img[body] = (30, 30, 35)
        head = ((xx - fx) / 16) ** 2 + ((yy - fy) / 22) ** 2 <= 1
        img[head] = SKIN
        img += rng.normal(0, 1.0, img.shape)
        frames.append(np.clip(img, 0, 255).astype(np.uint8))
    return np.stack(frames)


def test_detect_face_on_synthetic_static_shot():
    d = face.detect_face(_scene())
    assert d is not None and d["staticCamera"] is True
    assert abs(d["x"] - 90) <= 4 and abs(d["y"] - 130) <= 4
    assert 35 <= d["size"] <= 55                    # head ellipse is 45 px tall
    assert d["confidence"] > 0.5


def test_detect_face_single_frame_without_motion():
    d = face.detect_face(_scene(n=1, wood=False))
    assert d is not None and d["staticCamera"] is False
    assert abs(d["x"] - 90) <= 4 and abs(d["y"] - 130) <= 4


def test_detect_face_none_without_skin():
    frames = np.full((5, 320, 180, 3), WALL, np.uint8)
    assert face.detect_face(frames) is None


def test_detect_face_rejects_bad_shape():
    with pytest.raises(ValueError):
        face.detect_face(np.zeros((320, 180, 3), np.uint8))


# ---------------------------------------------------------------- strip crop and filter

def test_strip_box_centred_and_proportional():
    assert face.strip_box(540, 900, 1080, 1920) == (348, 708, 384)          # 0.2 H
    assert face.strip_box(540, 900, 1080, 1920, fraction=0.25) == (300, 660, 480)


def test_strip_box_uses_face_size_with_clamps():
    x, y, side = face.strip_box(500, 900, 1080, 1920, face_size=114)        # AtomX wide shot
    assert side == 250 and (x, y) == (375, 775)
    assert face.strip_box(500, 900, 1080, 1920, face_size=10)[2] == 192     # >= 0.1 H
    assert face.strip_box(500, 900, 1080, 1920, face_size=900)[2] == 768    # <= 0.4 H


def test_strip_box_clamped_inside_frame():
    x, y, side = face.strip_box(10, 1910, 1080, 1920)
    assert (x, y) == (0, 1920 - side)
    with pytest.raises(ValueError):
        face.strip_box(10, 10, 1080, 1920, fraction=0)


def test_strip_filter():
    assert face.strip_filter((348, 708, 384), 10) == \
        "fps=4,crop=384:384:348:708,scale=192:192:flags=lanczos,tile=10x1"
    f = face.strip_filter((0, 0, 200), 23, fps=4, tile=128, cols=10, hdr=True)
    assert f.startswith("fps=4,crop=200:200:0:0,zscale=t=linear")        # tone-map after the crop
    assert f.endswith("scale=128:128:flags=lanczos,tile=10x3")
    assert face.strip_filter((0, 0, 200), 3).endswith("tile=3x1")
    with pytest.raises(ValueError):
        face.strip_filter((0, 0, 200), 0)


# ---------------------------------------------------------------- mouth motion

def test_mouth_box_below_the_face_centre():
    dx0, dy0, dx1, dy1 = face.mouth_box(100)
    assert dx0 == -dx1 and 0 < dy0 < dy1 <= 50


def test_motion_series_only_counts_the_mouth_box():
    n, px = 6, 96
    g = np.full((n, px, px), 100, np.uint8)
    b = face.mouth_box(48)
    box = (48 + b[0], 48 + b[1], 48 + b[2], 48 + b[3])
    for i in range(n):          # mouth flickers, eyes area flickers too but is outside the box
        g[i, 56:70, 40:56] = 100 + 40 * (i % 2)
        g[i, 10:20, 10:20] = 100 + 90 * (i % 2)
    m = face.motion_series(g, box)
    assert len(m) == n and m.min() > 0
    still = face.motion_series(np.full((n, px, px), 100, np.uint8), box)
    assert still.max() == 0
    assert len(face.motion_series(g[:1], box)) == 1


def test_relative_motion_talking_vs_listening():
    fps = 15
    raw = np.r_[np.full(45, 1.0), np.full(30, 6.0), np.full(45, 1.0)]   # 2 s talking inside 8 s
    rel, base = face.relative_motion(raw, fps)
    assert base == pytest.approx(1.0)
    assert rel[60] == pytest.approx(6.0) and rel[10] == pytest.approx(1.0)
    rel0, base0 = face.relative_motion(np.zeros(20), fps)
    assert base0 == 0.05 and rel0.max() == 0      # a frozen picture never divides by zero


def test_smooth_keeps_length_and_edges():
    v = np.array([0, 0, 3, 0, 0], float)
    s = face.smooth(v, 3)
    assert len(s) == 5 and s[2] == pytest.approx(1.0) and s[0] == 0


def test_burst_times_short_and_long_windows():
    short = face.burst_times(14.0, 18.0)
    assert len(short) == 1 and len(short[0]) == face.SHORT_FRAMES
    assert 14.0 < short[0][0] < short[0][-1] < 18.0
    long = face.burst_times(0.0, 55.0, bursts=3)
    assert len(long) == 3 and all(len(b) == face.BURST_FRAMES for b in long)
    for b in long:                      # frames of a burst are close: one pose per burst
        assert b[-1] - b[0] == pytest.approx((face.BURST_FRAMES - 1) * face.BURST_STEP)
        assert 0.0 <= b[0] and b[-1] <= 55.0
    assert long[0][0] < long[1][0] < long[2][0]
    edge = face.burst_times(0.0, 9.0, bursts=3)        # bursts clamped inside the window
    assert all(0.0 <= t <= 9.0 for b in edge for t in b)
    with pytest.raises(ValueError):
        face.burst_times(5.0, 5.0)


def test_combine_bursts():
    hits = [{"x": 100.0, "y": 200.0, "size": 50.0, "confidence": 0.9, "staticCamera": True},
            {"x": 110.0, "y": 205.0, "size": 54.0, "confidence": 0.7, "staticCamera": True}]
    d = face.combine_bursts(hits, 3)
    assert (d["x"], d["y"], d["size"]) == (105.0, 202.5, 52.0)
    assert d["confidence"] == pytest.approx(0.8 * 2 / 3, abs=0.01) and d["bursts"] == "2/3"
    assert face.combine_bursts([], 3) is None


def test_fill_track_and_face_at():
    track = [{"start": 0.0, "end": 30.0, "x": None, "y": None, "method": "none"},
             {"start": 30.0, "end": 60.0, "x": 500.0, "y": 900.0, "size": 120.0, "method": "auto"},
             {"start": 60.0, "end": 90.0, "x": 590.0, "y": 920.0, "size": 118.0, "method": "auto"}]
    filled = face.fill_track(track)
    assert filled[0]["x"] == 500.0 and filled[0]["filledFrom"] == 30.0 and filled[0]["method"] == "auto"
    assert face.face_at(filled, 62.0, 66.0)["x"] == 590.0
    assert face.face_at(filled, 57.5, 61.0)["x"] == 500.0      # 2.5 s in block 2, 1 s in block 3
    assert face.face_at(filled, 59.0, 63.0)["x"] == 590.0      # 1 s in block 2, 3 s in block 3
    assert face.face_at(filled, 95.0, 96.0)["x"] == 590.0      # past the end: nearest block
    assert face.face_at([], 0, 1) is None
    assert face.fill_track([{"start": 0, "end": 1, "x": None, "y": None, "method": "none"}]) == []


def test_span_mean():
    s = {"t": [0.0, 0.1, 0.2, 0.3], "signal": [0.0, 1.0, 3.0, 0.0]}
    assert face.span_mean(s, 0.1, 0.2) == 2.0
    assert face.span_mean(s, 0.12, 0.13) == 1.0          # no frame inside: nearest one
    assert face.span_mean({"t": [], "signal": []}, 0, 1) is None


# ---------------------------------------------------------------- short raw (Cygana 07/12)

FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _short_raw(tmp_path, seconds=1.0):
    p = tmp_path / "short.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=320x568:r=30:d={seconds}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(p)], check=True)
    return str(p)


@pytest.mark.skipif(not FFMPEG, reason="needs FFmpeg")
def test_grab_frames_past_the_end_of_a_short_raw(tmp_path, monkeypatch):
    # takes.py samples t1 + 2 s: a 13.23 s file was read at 13.28 s and the whole run failed
    src = _short_raw(tmp_path)
    last = face.last_frame_time(src)
    assert last == pytest.approx(1.0 - 1.5 / 30, abs=0.005)                # half a frame before the last
    frames = face.grab_frames(src, [0.5, 0.99, 1.3, 3.0], width=90)
    assert frames.shape == (4, 160, 90, 3)                      # clamped to the last frame
    assert np.array_equal(frames[2], frames[3])
    # without the clamp a seek past the end decodes nothing: a missing sample, not an error
    got = face.grab_frame_samples(src, [0.5, 3.0], width=90, last=99.0)
    assert got[0] is not None and got[1] is None
    monkeypatch.setattr(face, "last_frame_time", lambda s: None)     # ffprobe without a duration
    assert len(face.grab_frames(src, [0.5, 3.0], width=90)) == 1
    with pytest.raises(RuntimeError, match="decoded no frame"):
        face.grab_frames(src, [3.0], width=90)


@pytest.mark.skipif(not FFMPEG, reason="needs FFmpeg")
def test_auto_face_window_past_the_end(tmp_path, monkeypatch):
    src = _short_raw(tmp_path)
    seen = []
    real = face.grab_frame_samples
    monkeypatch.setattr(face, "grab_frame_samples", lambda s, ts, *a, **kw: seen.extend(ts) or real(s, ts, *a, **kw))
    face.auto_face(src, 0.0, 3.0)                              # the window ends 2 s after the file
    assert seen and max(seen) <= 1.0 - 1 / 30                  # sampled inside the file, not held
    assert face.auto_face(src, 2.0, 3.0) is None               # nothing left to sample


# ---------------------------------------------------------------- the command

@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
def test_the_command_says_the_frame_and_the_face_and_draws_them(tmp_path, monkeypatch, capsys):
    video, picture = tmp_path / "a.mp4", tmp_path / "previa.png"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x5a6e8c:s=360x640:r=30:d=0.3", str(video)], check=True)
    monkeypatch.setattr(sys, "argv", ["face.py", str(video), "--face", "180,200", "--preview", str(picture)])
    face.main()
    said = capsys.readouterr()
    answer = json.loads(next(line for line in (said.out + said.err).splitlines() if line.startswith("{")))
    assert answer["frame"] == [360, 640] and (answer["x"], answer["y"]) == (180, 200)
    assert picture.read_bytes().startswith(b"\x89PNG")
