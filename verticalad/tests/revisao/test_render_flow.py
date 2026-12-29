import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

import color_preview
import module_home
from media import media_tools

SCRIPTS = Path(color_preview.__file__).parent


def write_edit(folder, **overrides):
    edit = {
        "schema": "clipforge.vertical-ad-edit", "version": 2, "title": "Teste", "brand": "pixel",
        "sources": {"A": {"file": "source.mp4", "tonemap": "off"}},
        "fps": 30, "frame": {"scale": 1, "cropX": 0, "cropY": 0},
        "intro": {"seconds": 0}, "endCard": {"seconds": 1},
        "takes": [{"id": "R1", "source": "A", "start": 0.1, "end": 0.8}],
        "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4",
        **overrides,
    }
    path = folder / "edit.json"
    path.write_text(json.dumps(edit), encoding="utf-8")
    return path


def test_build_serializes_heavy_stages_and_releases_after_failure(tmp_path):
    edit = write_edit(tmp_path)
    gate = tmp_path / "continue"
    events = tmp_path / "events.txt"
    child = r"""
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import base_stage
import build
log, gate = map(Path, sys.argv[2:4])
mode = sys.argv[4]
if mode == "second":
    # An earlier timestamp must not let a late arrival take the occupied OS slot.
    real_time_ns = time.time_ns
    time.time_ns = lambda: real_time_ns() - 30_000_000_000
    real_sleep = time.sleep
    def report_wait(seconds):
        gate.with_name("waiting").touch()
        real_sleep(seconds)
    time.sleep = report_wait
def job(ed, work, cache):
    with log.open("a") as out:
        out.write(mode + " start\n")
    if mode == "first":
        end = time.monotonic() + 15
        while not gate.exists() and time.monotonic() < end:
            time.sleep(0.02)
        with log.open("a") as out:
            out.write("first fail\n")
        raise RuntimeError("simulated failed render")
base_stage.stage_base = job
sys.argv = ["build.py", *sys.argv[5:]]
build.main()
"""
    lock = tmp_path / "render-lock"
    env = {**os.environ, "CLIPFORGE_RENDER_LOCK_DIR": str(lock)}

    def spawn(mode):
        return subprocess.Popen(
            [sys.executable, "-c", child, str(module_home.MODULE_DIR / "scripts" / "montagem"), str(events), str(gate), mode, str(edit),
             "--work", str(tmp_path / mode), "--stages", "base"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

    def wait_for(predicate):
        deadline = time.monotonic() + 10
        while not predicate():
            assert time.monotonic() < deadline, "child did not reach the expected state"
            time.sleep(0.02)

    first = spawn("first")
    second = None
    try:
        wait_for(lambda: events.exists() and "first start" in events.read_text())
        second = spawn("second")
        wait_for(gate.with_name("waiting").exists)
        assert len(list((lock / "queue").glob("*.ticket"))) == 2
        assert events.read_text().splitlines() == ["first start"]
        gate.touch()
        _, error = first.communicate(timeout=10)
        assert first.returncode != 0 and b"simulated failed render" in error
        _, error = second.communicate(timeout=10)
        assert second.returncode == 0, error.decode(errors="replace")
        assert events.read_text().splitlines() == ["first start", "first fail", "second start"]
        assert not list((lock / "queue").glob("*.ticket"))
    finally:
        for proc in (first, second):
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.communicate(timeout=10)


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="requires FFmpeg")
def test_color_preview_compares_configured_grade_without_full_render(tmp_path):
    raw = tmp_path / "source.mp4"
    media_tools.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=gray:s=540x960:r=30:d=1",
                     "-c:v", "libx264", "-threads:v", "2", "-pix_fmt", "yuv420p", str(raw)])
    edit = write_edit(tmp_path, grade={"preset": "neutral", "exposure": 0.5})
    before_edit = edit.read_bytes()
    work = tmp_path / "build"
    lock = tmp_path / "render-lock"
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "color_preview.py"), str(edit), "--work", str(work), "--take", "R1"],
        env={**os.environ, "CLIPFORGE_RENDER_LOCK_DIR": str(lock)}, capture_output=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    image = work / "review" / "color-preview.png"
    stream = media_tools.ffprobe_json(str(image))["streams"][0]
    assert (stream["width"], stream["height"]) == (color_preview.WIDTH * 2, color_preview.HEIGHT)
    report = json.loads(image.with_suffix(".json").read_text(encoding="utf-8"))
    assert report["columns"] == ["neutral", "edited"]
    row, = report["rows"]
    assert (row["take"], row["source"], row["sourceSeconds"]) == ("R1", "A", 0.45)
    assert row["edited"]["luma"] > row["neutral"]["luma"] + 5
    assert edit.read_bytes() == before_edit
    assert not list(work.rglob("*.mp4"))
