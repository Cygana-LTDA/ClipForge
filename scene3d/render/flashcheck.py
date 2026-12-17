"""Flash rule on the rendered frames (F3; scene3d.lint.flash has the rule and its origin).

Every frame of an MP4 of the render is decoded by ONE FFmpeg process at the animation engine's
motion size (270 x 480, area scaling), averaged in 10 x 10 blocks of WCAG relative luminance and fed
to the flash detector. The result goes to the render manifest as a check for the user and the
agent (section 7.9, "checagens que o agente roda sozinho"); it never blocks the render nor changes
it. FFmpeg's output is untrusted: a short read is an error.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from scene3d.lint import flash

from .tools import ffmpeg_path


def _linear_table():
    import numpy as np
    return np.array([flash.channel_to_linear(v) for v in range(256)], dtype=np.float64)


def block_grids(mp4: Path, frames: int):
    """Yields the block luminance (cols, rows, values) of every frame of `mp4`."""
    import numpy as np
    w, h, b = flash.GRID_WIDTH, flash.GRID_HEIGHT, flash.BLOCK
    lut = _linear_table()
    size = w * h * 3
    proc = subprocess.Popen([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(mp4),
                             "-frames:v", str(frames), "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo",
                             "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    got = 0
    try:
        while got < frames:
            raw = proc.stdout.read(size)
            if len(raw) != size:
                break
            rgb = lut[np.frombuffer(raw, np.uint8).reshape(h, w, 3)]
            lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
            grid = lum.reshape(h // b, b, w // b, b).mean(axis=(1, 3))
            got += 1
            yield w // b, h // b, grid.ravel().tolist()
    finally:
        proc.stdout.close()
        proc.wait(timeout=120)
    if got != frames:
        raise RuntimeError(f"{mp4}: FFmpeg decodificou {got} de {frames} quadros para a regra de flash")


def check_mp4(mp4: Path, frames: int, first_frame: int = 0, fps: int = 30) -> dict:
    """{"ok", "maxPerSecond", "worst": {"frame", "flashes"} or None} over the scene frames of `mp4`
    (its frame 0 is scene frame `first_frame`)."""
    det = flash.FlashDetector(fps)
    for i, (cols, rows, values) in enumerate(block_grids(mp4, frames)):
        det.add(first_frame + i, values, cols, rows)
    worst = det.worst_window()
    return {"ok": worst is None or worst.flashes <= flash.MAX_FLASHES_PER_SECOND,
            "maxPerSecond": flash.MAX_FLASHES_PER_SECOND,
            "worst": None if worst is None else {"frame": worst.frame, "flashes": worst.flashes},
            "transitions": list(det.transitions)}
