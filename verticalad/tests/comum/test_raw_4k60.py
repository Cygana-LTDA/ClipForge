"""A phone 4K60 HEVC 10-bit HLG raw through ingest.py, face.py and the `base` stage (raw4k60.py makes it).

Slow (minutes, all cores), so it only runs when asked, and through the machine's queue:
  $env:CLIPFORGE_VA_RAW4K60 = 1
  .venv/Scripts/python.exe scheduler/scheduler.py --measure --
      .venv/Scripts/python.exe -m pytest -s verticalad/tests/comum/test_raw_4k60.py
CLIPFORGE_VA_RAW4K60 may also be the path of an existing raw made by raw4k60.py (kept between runs)."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

import adlib
import face
import raw4k60
from media import media_tools

SCRIPTS = Path(adlib.__file__).resolve().parents[1]
WANTED = os.environ.get("CLIPFORGE_VA_RAW4K60", "")
pytestmark = [
    pytest.mark.render,
    pytest.mark.skipif(WANTED in ("", "0"), reason="teste lento: defina CLIPFORGE_VA_RAW4K60=1"),
    pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs FFmpeg"),
]


def timed(label, fn, *args, **kwargs):
    t = time.monotonic()
    out = fn(*args, **kwargs)
    print(f"\n[4k60] {label}: {time.monotonic() - t:.1f} s", flush=True)
    return out


def cli(name, *args):
    r = subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "PYTHONUTF8": "1"})
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    return r.stdout + r.stderr


@pytest.fixture(scope="module")
def raw(tmp_path_factory):
    if WANTED != "1" and Path(WANTED).is_file():
        return Path(WANTED)
    dest = Path(WANTED) if WANTED != "1" else tmp_path_factory.mktemp("raw4k60") / "IMG_4K60.MOV"
    return timed("bruto sintético de 20 s", raw4k60.make, dest)


def patch(img, name, scale):
    x, y = (int(v * scale) for v in raw4k60.shown(name))
    return img[y - 20:y + 20, x - 20:x + 20].reshape(-1, 3).mean(0)


def check_colours(img, scale):
    """The tone map (hable, npl 100) moves the levels, but white stays the brightest, the greys stay
    neutral, nothing clips and each patch is where the upright phone saw it."""
    white, grey, skin, red = (patch(img, n, scale) for n in ("white", "grey", "skin", "red"))
    print("\n[4k60] tonemap " + " ".join(f"{n} {np.round(v).astype(int).tolist()}" for n, v in
                                        (("white", white), ("grey", grey), ("skin", skin), ("red", red))))
    assert np.ptp(white) <= 6 and np.ptp(grey) <= 6
    assert 150 < white.mean() < 254 and 40 < grey.mean() < white.mean() - 40
    assert skin[0] > skin[1] > skin[2] and white.mean() > skin.mean() > grey.mean() * 0.8
    assert red[0] > 2 * max(red[1], red[2])


def test_the_raw_is_what_a_phone_writes(raw):
    s = next(x for x in media_tools.ffprobe_json(str(raw))["streams"] if x["codec_type"] == "video")
    assert (s["codec_name"], s["profile"], s["pix_fmt"], s["codec_tag_string"]) == ("hevc", "Main 10", "yuv420p10le", "hvc1")
    assert (s["width"], s["height"]) == (3840, 2160)
    assert (s["color_primaries"], s["color_transfer"], s["color_space"]) == ("bt2020", "arib-std-b67", "bt2020nc")
    assert s["r_frame_rate"] != s["avg_frame_rate"]                         # variable frame times
    info = media_tools.probe_source(str(raw))
    assert (info["width"], info["height"], info["rotation"], info["hdr"]) == (2160, 3840, -90, True)
    assert 58 < info["fps"] < 60


def test_ingest_and_frame_samples(raw, tmp_path):
    timed("ingest sem transcrição", cli, "material/ingest.py", raw.parent, "--work", tmp_path, "--no-transcribe")
    take = next(t for t in json.loads((tmp_path / "ingest.json").read_text(encoding="utf-8"))["takes"]
                if Path(t["file"]).name == raw.name)
    assert (take["width"], take["height"], take["hdr"], take["audio"]) == (2160, 3840, True, True)
    assert take["duration"] == pytest.approx(20.0, abs=0.1) and (tmp_path / take["sheet"]).stat().st_size > 1000
    img = timed("um quadro com tonemap", face.grab_frames, str(raw), [5.0], 540)[0]
    assert img.shape == (960, 540, 3)
    check_colours(img, 540 / 2160)


def test_base_stage(raw, tmp_path):
    takes = [{"id": f"R{i}", "source": "A", "start": s, "end": s + 2.0, "audio": "mute"} for i, s in enumerate((1.0, 9.0, 17.0), 1)]
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "4K60", "brand": "pixel", "fps": 30,
           "sources": {"A": {"file": str(raw)}}, "frame": {"scale": 1, "cropX": 0, "cropY": 0}, "grade": "neutral",
           "intro": {"seconds": 0.1}, "endCard": {"seconds": 0.1}, "takes": takes, "sfx": [],
           "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4"}
    edit = tmp_path / "edit.json"
    edit.write_text(json.dumps(doc), encoding="utf-8")
    (tmp_path / "timeline.js").write_text("", encoding="utf-8")
    work = tmp_path / "build"
    log = timed("base: 6 s de vídeo a 30 qps", cli, "montagem/build.py", edit, "--work", work, "--stages", "base")
    assert "HDR" in log and "2160x3840" in log
    base = work / "base.mp4"
    s = next(x for x in media_tools.ffprobe_json(str(base))["streams"] if x["codec_type"] == "video")
    assert (s["width"], s["height"], s["pix_fmt"], s["r_frame_rate"]) == (1080, 1920, "yuv420p", "30/1")
    assert s.get("color_transfer") in (None, "bt709", "unknown")              # no HLG tag left on SDR pixels
    img = face.grab_frames(str(base), [3.0], 1080)[0]
    check_colours(img, 1080 / 2160)
