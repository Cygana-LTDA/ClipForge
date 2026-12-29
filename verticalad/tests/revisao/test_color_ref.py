"""color_preview.py --ref TAKE:x,y,w,h (2026-12-10; IRISAC «O desconto das duas», 09/12): the white
measured on an object chosen by hand, not on the brightest areas (the wall under an amber LED)."""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pytest

import color_preview
import frame_determinism
from media import media_tools

SCRIPTS = color_preview.Path(color_preview.__file__).parent


def test_few_frames_learn_their_memory_apart_from_the_frames_of_the_build(tmp_path, monkeypatch):
    class Asked(Exception):
        pass

    def turn(*args, **options):
        raise Asked(options.get("stage"), options.get("memory_label"))

    (tmp_path / "source.mp4").write_bytes(b"x")
    monkeypatch.setattr(color_preview, "render_turn", turn)
    monkeypatch.setattr("sys.argv", ["color_preview.py", str(write_edit(tmp_path)), "--work", str(tmp_path / "build")])
    with pytest.raises(Asked) as asked:
        color_preview.main()
    assert asked.value.args == ("frames", "color-preview")          # the CPU of the stage, and a memory of its own

    monkeypatch.setattr(frame_determinism, "BuildTurns", turn)
    monkeypatch.setattr(frame_determinism.module_home, "renderer_ready", lambda folder: True)
    (tmp_path / "timing.js").write_text('window.TIMING = {"frames": 90, "fps": 30};', encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["frame_determinism.py", str(tmp_path / "overlay.html"), "--out", str(tmp_path / "out")])
    with pytest.raises(Asked) as asked:
        frame_determinism.main()
    assert asked.value.args == (None, "determinism")


def test_parse_ref():
    assert color_preview.parse_ref("R5:420,880,240,160") == ("R5", (420, 880, 240, 160))
    assert color_preview.parse_ref(" B3 : 0, 0, 1080, 1920 ") == ("B3", (0, 0, 1080, 1920))
    for bad in ("R5", "R5:1,2,3", "R5:-1,0,10,10", "R5:1000,0,100,100", "R5:0,0,4,4", "R5:a,b,c,d"):
        with pytest.raises(ValueError):
            color_preview.parse_ref(bad)


def test_ref_cast_reads_the_box_and_skips_clipped_pixels():
    side = np.zeros((color_preview.HEIGHT, color_preview.WIDTH, 3), np.uint8)
    side[:] = (224, 160, 112)                          # warm wall
    side[100:150, 50:100] = (128, 128, 130)            # the sheet of paper: output box 200,400,200,200
    side[100:105, 50:100] = (255, 255, 255)            # a clipped strip on it
    c = color_preview.ref_cast(side, (200, 400, 200, 200))
    assert c == {"rg": 0.0, "bg": 2.0, "luma": pytest.approx(128.1, abs=0.2)}
    side[100:150, 50:100] = 255
    assert color_preview.ref_cast(side, (200, 400, 200, 200)) is None


def test_outline_marks_both_sides():
    row = np.zeros((color_preview.HEIGHT, color_preview.WIDTH * 2, 3), np.uint8)
    color_preview.outline(row, (200, 400, 200, 200))
    assert tuple(row[100, 50]) == color_preview.REF_COLOR and tuple(row[100, 50 + color_preview.WIDTH]) == color_preview.REF_COLOR
    assert tuple(row[120, 70]) == (0, 0, 0)            # the inside is left alone


def write_edit(folder, **overrides):
    edit = {
        "schema": "clipforge.vertical-ad-edit", "version": 2, "title": "Teste", "brand": "pixel",
        "sources": {"A": {"file": "source.mp4", "tonemap": "off"}},
        "fps": 30, "frame": {"scale": 1, "cropX": 0, "cropY": 0},
        "intro": {"seconds": 0}, "endCard": {"seconds": 1},
        "takes": [{"id": "R1", "source": "A", "start": 0.1, "end": 0.8}, {"id": "R2", "source": "A", "start": 0.2, "end": 0.9}],
        "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4",
        **overrides,
    }
    path = folder / "edit.json"
    path.write_text(json.dumps(edit), encoding="utf-8")
    return path


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="requires FFmpeg")
def test_cli_ref_measures_the_chosen_object_not_the_bright_wall(tmp_path):
    raw = tmp_path / "source.mp4"
    # 540x960 source (normalized to 1080x1920): a bright warm wall and a grey sheet at 100,200 150x100
    media_tools.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xE0A070:s=540x960:r=30:d=1",
                     "-vf", "drawbox=x=100:y=200:w=150:h=100:color=0x808080:t=fill",
                     "-c:v", "libx264", "-threads:v", "2", "-pix_fmt", "yuv420p", str(raw)])
    edit = write_edit(tmp_path, grade={"preset": "neutral"})
    work = tmp_path / "build"
    env = {**os.environ, "CLIPFORGE_RENDER_LOCK_DIR": str(tmp_path / "render-lock")}
    result = subprocess.run([sys.executable, str(SCRIPTS / "color_preview.py"), str(edit), "--work", str(work),
                             "--take", "R1", "--ref", "R2:240,440,220,120"], env=env, capture_output=True, timeout=60)
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    out = result.stdout.decode("utf-8", errors="replace")
    assert "R2 ref 240,440,220,120: neutro R-G" in out and "branco neutro" in out
    report = json.loads((work / "review" / "color-preview.json").read_text(encoding="utf-8"))
    assert [r["take"] for r in report["rows"]] == ["R1", "R2"]                  # the --ref take joins --take
    assert "ref" not in report["rows"][0]
    ref, = report["rows"][1]["ref"]
    assert ref["box"] == [240, 440, 220, 120] and ref["advice"] is None
    assert abs(ref["edited"]["rg"]) < 5 and abs(ref["edited"]["bg"]) < 5            # YUV round trip: a few units
    assert report["rows"][1]["edited"]["whiteRG"] > 30                          # the automatic white reads the wall
    bad = subprocess.run([sys.executable, str(SCRIPTS / "color_preview.py"), str(edit), "--work", str(work),
                          "--ref", "R9:0,0,100,100"], env=env, capture_output=True, timeout=60)
    assert bad.returncode == 2 and b"unknown take R9" in bad.stderr
