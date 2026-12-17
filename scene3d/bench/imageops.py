"""Image I/O through FFmpeg and the numeric checks of the F0 (noise, flicker, determinism, calibration).

FFmpeg decodes PNGs to raw RGB so the repository venv needs only numpy. Its output is treated as
untrusted process output: the byte count must match the size asked for, or the read fails.
"""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import numpy as np


def _probe_size(path: Path) -> tuple[int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0:s=x", str(path)], capture_output=True, text=True, check=True).stdout.strip()
    width, height = (int(v) for v in out.split("x")[:2])
    return width, height


def read_image(path: str | Path, alpha: bool = False) -> np.ndarray:
    """HxWx3 (or x4) uint8 array of an image file."""
    path = Path(path)
    width, height = _probe_size(path)
    channels = 4 if alpha else 3
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgba" if alpha else "rgb24", "-"],
                         capture_output=True, check=True).stdout
    if len(raw) != width * height * channels:
        raise ValueError(f"{path}: ffmpeg returned {len(raw)} bytes for {width}x{height}x{channels}")
    return np.frombuffer(raw, np.uint8).reshape(height, width, channels)


def write_png(path: str | Path, pixels: np.ndarray) -> None:
    height, width, channels = pixels.shape
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba" if channels == 4 else "rgb24",
                    "-s", f"{width}x{height}", "-i", "-", str(path)], input=np.ascontiguousarray(pixels).tobytes(), check=True)


def pixel_hash(pixels: np.ndarray) -> str:
    """SHA-256 of the decoded pixels and their shape: independent of PNG metadata and zlib settings."""
    digest = hashlib.sha256(repr(pixels.shape).encode())
    digest.update(np.ascontiguousarray(pixels).tobytes())
    return digest.hexdigest()


def file_hash(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def luma(pixels: np.ndarray) -> np.ndarray:
    """BT.709 luma of the (display-referred, AgX) 8-bit pixels, as float 0..1."""
    rgb = pixels[..., :3].astype(np.float64) / 255.0
    return rgb @ np.array([0.2126, 0.7152, 0.0722])


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    mse = np.mean((a[..., :3].astype(np.float64) - b[..., :3].astype(np.float64)) ** 2)
    return float("inf") if mse == 0 else float(10 * np.log10(255.0**2 / mse))


def _box(x: np.ndarray, radius: int) -> np.ndarray:
    """Mean over a (2r+1)^2 window with an integral image (valid region only)."""
    size = 2 * radius + 1
    padded = np.pad(np.cumsum(np.cumsum(x, 0), 1), ((1, 0), (1, 0)))
    return (padded[size:, size:] - padded[:-size, size:] - padded[size:, :-size] + padded[:-size, :-size]) / size**2


def ssim(a: np.ndarray, b: np.ndarray, radius: int = 3) -> float:
    """Mean SSIM of the luma with a 7x7 box window (Wang et al. constants). A box instead of the
    Gaussian window shifts absolute values slightly; it is only used to rank sample counts."""
    x, y = luma(a), luma(b)
    c1, c2 = 0.01**2, 0.03**2
    mx, my = _box(x, radius), _box(y, radius)
    vx = _box(x * x, radius) - mx * mx
    vy = _box(y * y, radius) - my * my
    cxy = _box(x * y, radius) - mx * my
    value = ((2 * mx * my + c1) * (2 * cxy + c2)) / ((mx * mx + my * my + c1) * (vx + vy + c2))
    return float(value.mean())


def high_frequency_noise(pixels: np.ndarray) -> float:
    """Std of the luma minus its 5x5 box blur, in 8-bit levels: residual grain the eye reads as noise.
    Textures also contribute, so it is compared between sample counts of the same frame, never
    between scenes."""
    y = luma(pixels) * 255.0
    blurred = _box(y, 2)
    return float(np.std(y[2:-2, 2:-2] - blurred))


def temporal_flicker(frames: list[np.ndarray], region: tuple[slice, slice]) -> dict:
    """Frame-to-frame change of the mean luma and of the fine detail in a flat region.

    The camera moves slowly, so a flat wall region should change smoothly; the second difference of
    the mean (acceleration) isolates jumps from the slow trend, and the per-pixel residual after
    removing the region mean measures crawling grain from the denoiser.
    """
    means = np.array([luma(f)[region].mean() * 255.0 for f in frames])
    second = np.abs(np.diff(means, 2)) if len(means) > 2 else np.zeros(1)
    crawl = [float(np.abs(luma(a)[region] - luma(b)[region] - (luma(a)[region].mean() - luma(b)[region].mean())).mean() * 255.0)
             for a, b in zip(frames, frames[1:])]
    return {"meanLuma": [round(float(m), 3) for m in means], "maxMeanJump": round(float(second.max()), 3),
            "meanAbsAccel": round(float(second.mean()), 4), "crawlMean": round(float(np.mean(crawl)), 3) if crawl else 0.0,
            "crawlMax": round(float(np.max(crawl)), 3) if crawl else 0.0}


def region_stats(pixels: np.ndarray, grid: tuple[int, int] = (4, 3)) -> list[list[float]]:
    """Mean luma (0..255) of a rows x cols grid of the frame, for EEVEE x Cycles calibration."""
    y = luma(pixels) * 255.0
    rows, cols = grid
    h, w = y.shape
    return [[round(float(y[r * h // rows:(r + 1) * h // rows, c * w // cols:(c + 1) * w // cols].mean()), 2)
             for c in range(cols)] for r in range(rows)]


def over(background: np.ndarray, layer_rgba: np.ndarray) -> np.ndarray:
    """Straight-alpha 'over' in display space, as the vertical-ad build stacks an RVM layer."""
    alpha = layer_rgba[..., 3:4].astype(np.float64) / 255.0
    out = layer_rgba[..., :3].astype(np.float64) * alpha + background[..., :3].astype(np.float64) * (1 - alpha)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)
