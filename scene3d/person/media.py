"""Frames of a video or PNG as numpy arrays, decoded by FFmpeg (the venv has no image library).

FFmpeg's output is untrusted process output: every frame must have exactly width x height x
channels bytes, or the read fails (scene3d/render/images.py does the same for the PNGs).
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

from scene3d.render.tools import ffmpeg_path

CHANNELS = {"gray": 1, "rgb24": 3, "rgba": 4}


class MediaError(RuntimeError):
    pass


def probe_size(path: Path) -> tuple[int, int]:
    from scene3d.render.tools import ffprobe_path
    out = subprocess.run([ffprobe_path(), "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0:s=x", str(path)],
                         capture_output=True, text=True, timeout=60)
    try:
        w, h = (int(v) for v in out.stdout.strip().split("x")[:2])
    except ValueError:
        raise MediaError(f"{path}: ffprobe não leu o tamanho ({out.stderr.strip()[:200]})") from None
    return w, h


def _shape(frame: bytes, size, pix_fmt: str) -> np.ndarray:
    w, h = size
    c = CHANNELS[pix_fmt]
    a = np.frombuffer(frame, np.uint8)
    return a.reshape(h, w) if c == 1 else a.reshape(h, w, c)


def decode_range(path: Path, first: int, count: int, size: tuple[int, int] | None = None,
                 pix_fmt: str = "rgb24") -> list[np.ndarray]:
    """Frames [first, first + count) of a video (frame indices, not seconds), scaled to `size`."""
    if count <= 0:
        return []
    src = probe_size(path)
    size = tuple(size or src)
    vf = f"trim=start_frame={first}:end_frame={first + count},setpts=PTS-STARTPTS"
    if tuple(size) != tuple(src):
        vf += f",scale={size[0]}:{size[1]}:flags=bicubic"
    run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(path), "-an", "-vf", vf,
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", pix_fmt, "-"],
                         capture_output=True, timeout=600)
    n = size[0] * size[1] * CHANNELS[pix_fmt]
    if run.returncode != 0 or len(run.stdout) != n * count:
        raise MediaError(f"{path}: FFmpeg devolveu {len(run.stdout) // max(1, n)} de {count} quadros "
                         f"a partir de {first} (código {run.returncode}: {run.stderr.decode('utf-8', 'replace')[-300:]})")
    return [_shape(run.stdout[i * n:(i + 1) * n], size, pix_fmt) for i in range(count)]


def decode_indices(path: Path, indices: list[int], size: tuple[int, int] | None = None,
                   pix_fmt: str = "rgb24") -> dict[int, np.ndarray]:
    """{index: frame} for any set of frame indices (consecutive runs decoded together)."""
    want = sorted(set(int(i) for i in indices))
    out: dict[int, np.ndarray] = {}
    run: list[int] = []
    for i in want + [None]:
        if run and (i is None or i != run[-1] + 1):
            for j, fr in zip(run, decode_range(path, run[0], len(run), size, pix_fmt)):
                out[j] = fr
            run = []
        if i is not None:
            run.append(i)
    return out


def read_image(path: Path, pix_fmt: str = "rgb24", size: tuple[int, int] | None = None) -> np.ndarray:
    src = probe_size(path)
    size = tuple(size or src)
    vf = ["-vf", f"scale={size[0]}:{size[1]}:flags=bicubic"] if size != src else []
    run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(path), *vf,
                          "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", pix_fmt, "-"], capture_output=True, timeout=120)
    n = size[0] * size[1] * CHANNELS[pix_fmt]
    if run.returncode != 0 or len(run.stdout) != n:
        raise MediaError(f"{path}: FFmpeg devolveu {len(run.stdout)} bytes para {size[0]}x{size[1]}")
    return _shape(run.stdout, size, pix_fmt)


def write_png(path: Path, img: np.ndarray) -> Path:
    """uint8 (h, w), (h, w, 3) or (h, w, 4) -> PNG through FFmpeg."""
    img = np.ascontiguousarray(img, dtype=np.uint8)
    h, w = img.shape[:2]
    pix = "gray" if img.ndim == 2 else {3: "rgb24", 4: "rgba"}[img.shape[2]]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
                          "-pix_fmt", pix, "-s", f"{w}x{h}", "-i", "-", "-frames:v", "1", str(path)],
                         input=img.tobytes(), capture_output=True, timeout=120)
    if run.returncode != 0 or not path.is_file():
        raise MediaError(f"{path}: FFmpeg não gravou o PNG ({run.stderr.decode('utf-8', 'replace')[-300:]})")
    return path
