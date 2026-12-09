"""build.ramp_plate on a real FFmpeg run (2026-12-09, Cygana 08/12 notes, difficulties 1-2).

The source is a synthetic 60 fps strip where a bright block moves 8 px per source frame, so the
block position of every plate frame says which source time it shows. Before the fix the plate was
assembled with the concat demuxer (`duration 1/fps`, then fps=): one frame repeated and another
skipped every ~6 frames. Now output frame n must be exactly the frame picked for ramp_times[n]."""
import shutil
import subprocess
from types import SimpleNamespace

import numpy as np
import pytest

import adlib
import build

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")

W, H, STEP, SRC_FPS, FPS = 1280, 32, 8, 60, 30   # minterpolate needs 32 px
# the plate filter of a v2 take starts with the output-rate fps= step (build.normalize_filters)
VF = f"fps={FPS},setsar=1"


def _source(path, seconds):
    # geq: the block covers x in [STEP*N, STEP*N + STEP); near-lossless so its centre is exact
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"color=black:s={W}x{H}:r={SRC_FPS}:d={seconds},"
                    f"geq=lum='if(between(X,{STEP}*N,{STEP}*N+{STEP - 1}),235,16)':cb=128:cr=128",
                    "-c:v", "libx264", "-crf", "1", "-pix_fmt", "yuv420p", str(path)], check=True)


def _positions(path) -> np.ndarray:
    """Centre x of the block in every frame of `path`, in source pixels."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(float)
    col = np.clip(frames.mean(1) - 40, 0, None)
    x = np.arange(W) + 0.5
    return (col * x).sum(1) / col.sum(1)


def _plate(tmp_path, start, end, frames, lo, hi):
    src = tmp_path / "src.mp4"
    _source(src, end + 0.5)
    ed = SimpleNamespace(fps=FPS)
    k = SimpleNamespace(id="R1", video_start=start)
    dst = tmp_path / "plate.mp4"
    ramp = {"end": end, "from": lo, "to": hi}
    build.ramp_plate(ed, k, str(src), VF, frames, ramp, tmp_path / "ramp_R1", dst)
    assert not (tmp_path / "ramp_R1").exists()
    return _positions(dst), adlib.ramp_times(frames, FPS, end - start, lo, hi)


def test_fast_ramp_picks_native_frames_without_repeats_or_skips(tmp_path, monkeypatch):
    # the skull hook of 08/12: ~2x easing down to 1x on the cut, from native 60 fps frames
    calls = []
    real = adlib.run
    monkeypatch.setattr(adlib, "run", lambda cmd, *a, **kw: calls.append(cmd) or real(cmd, *a, **kw))
    start, end, frames = 0.1, 1.8, 30
    pos, times = _plate(tmp_path, start, end, frames, 2.0, 1.0)
    assert not any("minterpolate" in " ".join(c) for c in calls)
    assert len(pos) == frames
    want = [STEP * (round(start * SRC_FPS) + round(t * SRC_FPS)) + STEP / 2 for t in times]
    assert np.abs(pos - want).max() < 1.0                 # every frame is exactly its pick
    steps = np.round(np.diff(pos) / STEP)                 # source frames advanced per output frame
    assert steps.min() >= 1                               # never a held (repeated) frame
    assert (steps[:10] == 4).all() and (steps[-3:] <= 3).all()      # 2x, then ~1x on the cut


def test_slow_ramp_interpolates_without_repeats_or_skips(tmp_path):
    # the Pixel ease-in: 0.25x accelerating to 1x, motion interpolated at RAMP_FPS
    start, end, frames = 0.1, 0.6, 30
    pos, times = _plate(tmp_path, start, end, frames, 0.25, 1.0)
    assert len(pos) == frames
    # the processed span is resampled to 30 fps before minterpolate, so the picked time is
    # quantized to 1/RAMP_FPS from the first 30 fps frame
    want = np.array([STEP * SRC_FPS * (start + round(t * build.RAMP_FPS) / build.RAMP_FPS) + STEP / 2 for t in times])
    assert np.abs(pos - want).max() < 1.5
    steps = np.diff(pos)
    assert steps.min() > 0.5 * STEP * SRC_FPS * 0.25 / FPS     # never a repeated frame
    # the old concat repeated a frame and then skipped one: a step of ~2x the expected one
    assert (np.abs(steps - np.diff(want)) < 1.5).all()
