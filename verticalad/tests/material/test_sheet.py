"""sheet.py: contact sheets of a long raw with the raw time on every frame (Shiva Switch parte 2,
09/12/2026: made by hand with a copied tonemap chain; drawtext without fontfile fails with
«Fontconfig error» on Windows and the sheet came out empty)."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

import sheet
from media import media_tools

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")


def _ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def _video(path: Path, src: str = "color=c=black", seconds: float = 10.0, size: str = "360x640", hlg: bool = False):
    # HLG-tagged like an iPhone raw: the frame properties (setparams) are what this FFmpeg writes
    extra = ["-vf", "setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc",
             "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc"] if hlg else []
    sep = ":" if "=" in src else "="
    _ff("-f", "lavfi", "-i", f"{src}{sep}s={size}:r=10:d={seconds}", "-c:v", "libx264", "-preset", "ultrafast",
        "-pix_fmt", "yuv420p", *extra, str(path))
    return path


def _rgb(path: Path) -> np.ndarray:
    info = media_tools.probe_source(str(path))
    w, h = info["width"], info["height"]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8)[: w * h * 3].reshape(h, w, 3)


def test_pages_cells_and_names(tmp_path):
    raw = _video(tmp_path / "IMG_0326.MOV".replace(".MOV", ".mp4"))
    doc = sheet.make_sheets(raw, tmp_path / "work", every=2, cols=2, rows=2)
    out = tmp_path / "work" / "sheets"
    assert [s["file"] for s in doc["sheets"]] == ["IMG_0326_01.jpg", "IMG_0326_02.jpg"]
    assert [c["t"] for s in doc["sheets"] for c in s["cells"]] == [0, 2, 4, 6, 8]
    assert doc["plate"] == [1080, 1920] and doc["tonemap"] is False
    # 2x2 thumbnails 270x480, padding 4, margin 4
    first = _rgb(out / "IMG_0326_01.jpg")
    assert first.shape[:2] == (2 * 480 + 4 + 8, 2 * 270 + 4 + 8)
    assert json.loads((out / "IMG_0326.json").read_text(encoding="utf-8"))["frames"] == 5
    # a range: its own names, the time of the raw (not of the range) in the cells
    doc = sheet.make_sheets(raw, tmp_path / "work", every=2, rng="4:8", cols=6, rows=5)
    assert [s["file"] for s in doc["sheets"]] == ["IMG_0326_4-8_01.jpg"]
    assert [c["t"] for c in doc["sheets"][0]["cells"]] == [4, 6]
    # a single page shrinks to its frames instead of a mostly empty 6x5 grid
    assert (doc["cols"], doc["rows"]) == (2, 1)
    assert _rgb(out / "IMG_0326_4-8_01.jpg").shape[:2] == (480 + 8, 2 * 270 + 4 + 8)
    # a new run with fewer pages removes this raw's old pages, not the range's
    sheet.make_sheets(raw, tmp_path / "work", every=2, cols=3, rows=2)
    assert sorted(p.name for p in out.glob("*.jpg")) == ["IMG_0326_01.jpg", "IMG_0326_4-8_01.jpg"]


def test_the_label_is_the_raw_time_in_seconds(tmp_path):
    """The drawtext expression prints exactly what a literal label would (pixel-identical)."""
    font = sheet.find_font()
    for offset, text in ((83.4, "83.40 s"), (7.05, "7.05 s"), (120.0, "120.00 s"), (0.0, "0.00 s")):
        imgs = []
        for i, label in enumerate((sheet.time_label(offset), f"text='{text}'")):
            out = tmp_path / f"l{i}.png"
            _ff("-f", "lavfi", "-i", "color=c=black:s=500x120:d=0.1:r=10", "-frames:v", "1", "-vf",
                f"drawtext=fontfile={media_tools.ff_value(str(font))}:{label}:fontsize=64:fontcolor=white:x=10:y=10", str(out))
            imgs.append(_rgb(out))
        assert imgs[0].max() > 200, "nothing drawn"
        assert np.array_equal(imgs[0], imgs[1]), f"label for {offset} is not {text!r}"


def test_label_and_grid_are_drawn_with_a_font_file(tmp_path):
    raw = _video(tmp_path / "black.mp4", seconds=3)
    # a font path with a space and an apostrophe: escaped for the filter, no fontconfig
    odd = tmp_path / "it's a font"
    odd.mkdir()
    font = shutil.copy(sheet.find_font(), odd / "kit.ttf")
    doc = sheet.make_sheets(raw, tmp_path / "work", every=1, cols=3, rows=1, grid=100, font=str(font))
    img = _rgb(tmp_path / "work" / "sheets" / doc["sheets"][0]["file"]).astype(int)
    cell = img[4:4 + 480, 4:4 + 270]                       # first thumbnail (margin 4)
    assert cell[0:20, 0:60].max() > 150                    # the time label, top left
    # grid lines every 100 plate px = every 25 thumbnail px; the middle of a square stays black
    col = cell[150:300, 25].mean(axis=0).sum()
    mid = cell[150:300, 37].mean(axis=0).sum()
    assert col > mid + 40
    assert doc["grid"] == 100


def test_hdr_source_is_tonemapped_like_the_build(tmp_path):
    raw = _video(tmp_path / "hlg.mp4", src="testsrc2", seconds=2, hlg=True)
    assert media_tools.probe_source(str(raw))["hdr"]
    on = sheet.make_sheets(raw, tmp_path / "on", every=1, cols=2, rows=1)
    off = sheet.make_sheets(raw, tmp_path / "off", every=1, cols=2, rows=1, tonemap="off")
    assert on["tonemap"] is True and off["tonemap"] is False
    a = _rgb(tmp_path / "on" / "sheets" / on["sheets"][0]["file"]).astype(int)
    b = _rgb(tmp_path / "off" / "sheets" / off["sheets"][0]["file"]).astype(int)
    assert np.abs(a - b).mean() > 3                        # the build's tonemap chain ran
    vf = ",".join(sheet.frame_filters((1080, 1920), True, 0.0, 1.0, sheet.find_font(), None, 270))
    assert media_tools.TONEMAP_HDR in vf                          # the same chain, not a copy


def test_bad_arguments_are_errors(tmp_path):
    raw = _video(tmp_path / "v.mp4", seconds=2)
    for kw in ({"rng": "5:9"}, {"rng": "1-2"}, {"every": 0}, {"width": 50}, {"grid": 5}):
        with pytest.raises(SystemExit):
            sheet.make_sheets(raw, tmp_path / "w", **kw)
    assert sheet.parse_range("1.5:", 10.0) == (1.5, 10.0)
    assert media_tools.ff_value("C:\\a b\\it's,[x].ttf") == "C\\\\:/a b/it\\\\\\'s\\,\\[x\\].ttf"
