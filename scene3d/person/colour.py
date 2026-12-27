"""The colour step of the ad over composed frames: the `grade` of the edit.json, vignette included.

The filter string comes from adcolor.py, the same choice plate_filters.take_filter_parts puts over the whole composite
(room and person), so a board shows the light the video will have: a dark room that reads well as rendered
can lose its detail under the ad's contrast. Not reproduced: the plate's light sharpening and the take's
punch-in, which change neither exposure nor colour.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

from scene3d.render.tools import ffmpeg_path
from scene3d.validate.issues import loads_strict, read_text

from . import adlink, media

# The plate works in limited-range BT.709 yuv420p; the frames here are RGB.
TO_PLATE = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
FROM_PLATE = "scale=in_color_matrix=bt709:in_range=tv,format=rgb24"


def grade_of(edit_path: Path) -> str:
    """The FFmpeg filters of the edit's `grade`. Absent, it is what the edit's `defaults` says (adlib.apply_defaults),
    the same rule the ad's build follows. ValueError when invalid."""
    adlib = adlink.adlib()
    grade = adlib.apply_defaults(loads_strict(read_text(Path(edit_path)))).get("grade")
    if grade is not None:
        adlib.validate_grade(grade)
    return adlink.adcolor().finished(grade, Path(edit_path))


def graded(frames: list[np.ndarray], grade: str) -> list[np.ndarray]:
    """The RGB frames (all of one size) under `grade` (grade_of)."""
    if not frames:
        return []
    h, w = frames[0].shape[:2]
    run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{w}x{h}", "-i", "-", "-vf", f"{TO_PLATE},{grade},{FROM_PLATE}", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         input=b"".join(np.ascontiguousarray(f, np.uint8).tobytes() for f in frames),
                         capture_output=True, timeout=600)
    size = w * h * 3
    if run.returncode != 0 or len(run.stdout) != size * len(frames):
        raise media.MediaError(f"cor do anúncio: FFmpeg devolveu {len(run.stdout) // size} de {len(frames)} quadros "
                               f"({run.stderr.decode('utf-8', 'replace')[-300:]})")
    return [np.frombuffer(run.stdout, np.uint8, size, i * size).reshape(h, w, 3) for i in range(len(frames))]
