"""speed_ramp.ramp_plate on a real FFmpeg run (2026-12-09, Cygana 08/12 notes, difficulties 1-2).

The source is a synthetic 60 fps strip where a bright block moves 8 px per source frame, so the
block position of every plate frame says which source time it shows. Before the fix the plate was
assembled with the concat demuxer (`duration 1/fps`, then fps=): one frame repeated and another
skipped every ~6 frames. Now output frame n must be exactly the frame picked for ramp_times[n]."""
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import adlib
import layer_plan
import speed_ramp
from media import media_tools

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")

W, H, STEP, SRC_FPS, FPS = 1280, 32, 8, 60, 30   # minterpolate needs 32 px
# the plate filter of a v2 take starts with the output-rate fps= step (layer_plan.normalize_filters)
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
    speed_ramp.ramp_plate(ed, k, str(src), VF, frames, ramp, tmp_path / "ramp_R1", dst)
    assert not (tmp_path / "ramp_R1").exists()
    return _positions(dst), adlib.ramp_times(frames, FPS, end - start, lo, hi)


def test_fast_ramp_picks_native_frames_without_repeats_or_skips(tmp_path, monkeypatch):
    # the skull hook of 08/12: ~2x easing down to 1x on the cut, from native 60 fps frames
    calls = []
    real = media_tools.run
    monkeypatch.setattr(media_tools, "run", lambda cmd, *a, **kw: calls.append(cmd) or real(cmd, *a, **kw))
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
    want = np.array([STEP * SRC_FPS * (start + round(t * speed_ramp.RAMP_FPS) / speed_ramp.RAMP_FPS) + STEP / 2 for t in times])
    assert np.abs(pos - want).max() < 1.5
    steps = np.diff(pos)
    assert steps.min() > 0.5 * STEP * SRC_FPS * 0.25 / FPS     # never a repeated frame
    # the old concat repeated a frame and then skipped one: a step of ~2x the expected one
    assert (np.abs(steps - np.diff(want)) < 1.5).all()


def _sparse_calls(monkeypatch):
    """Wrap media_tools.run and count the PNGs the select pass of speed_ramp._sparse_native_frames writes."""
    calls, written = [], []
    real = media_tools.run

    def run(cmd, *a, **kw):
        calls.append(cmd)
        r = real(cmd, *a, **kw)
        if "-/filter:v" in cmd:
            written.append(len(list(Path(cmd[-1]).parent.glob("f*.png"))))
        return r
    monkeypatch.setattr(media_tools, "run", run)
    return calls, written


def test_constant_8x_picks_every_16th_native_frame(tmp_path, monkeypatch):
    # Shiva 09/12 ("speed": 8): past 4x the plate decodes the span once to read the frame times and
    # writes only the picked frames (select), never one PNG per decoded frame
    calls, written = _sparse_calls(monkeypatch)
    start, frames, speed = 0.05, 9, 8.0
    end = start + speed * frames / FPS
    pos, times = _plate(tmp_path, start, end, frames, speed, speed)
    assert not any("minterpolate" in " ".join(c) for c in calls)
    assert any(c[-1] == "-" and "showinfo" in c for c in calls)          # the time-only pass
    assert written == [frames]                                           # 9 PNGs, not ~150
    assert len(pos) == frames
    want = [STEP * (round(start * SRC_FPS) + round(t * SRC_FPS)) + STEP / 2 for t in times]
    assert np.abs(pos - want).max() < 1.0                 # every frame is exactly its native pick
    assert (np.round(np.diff(pos) / STEP) == 16).all()    # 8x at 60 -> 30 fps: 16 source frames apart


def test_fast_native_ramp_past_4x_eases_down_without_repeats(tmp_path, monkeypatch):
    # 12x easing down to 1x on the cut: sparse picks while fast, consecutive frames at the end
    calls, written = _sparse_calls(monkeypatch)
    start, frames = 0.05, 8                             # the block must stay inside the 1280 px strip
    dur = frames / FPS
    end = start + 8.0 * dur                                # inside (6.5, 12) x the duration
    pos, times = _plate(tmp_path, start, end, frames, 12.0, 1.0)
    assert len(pos) == frames and written == [frames]
    want = [STEP * (round(start * SRC_FPS) + round(t * SRC_FPS)) + STEP / 2 for t in times]
    assert np.abs(pos - want).max() < 1.0
    steps = np.round(np.diff(pos) / STEP)
    assert steps.min() >= 1 and steps[0] == 24            # 12x: 24 source frames per output frame


def test_select_expression_merges_consecutive_frames():
    assert speed_ramp._select_expr([3, 5, 6, 7, 9]) == "eq(n,3)+between(n,5,7)+eq(n,9)"
