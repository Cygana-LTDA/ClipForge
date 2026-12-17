"""The person layer over a rendered room frame, and her alpha in output coordinates (numpy).

Used by the boards, the card test and the checks. It reproduces the geometry of the ad's plate
(build.LayerPlan: the matte frame scaled to `shown`, placed at (x, y), the `alpha` levels, alpha
over in straight alpha) but NOT the ad's grade, vignette and punch-in: a board made here says
«composição aproximada»; the ad's own build (N6) is the reference.
"""
from __future__ import annotations

import numpy as np

from . import media
from .footage import Footage


def _levels(a: np.ndarray, alpha) -> np.ndarray:
    out = a.astype(np.float32)
    if alpha:
        lo, hi = alpha
        out = np.clip((out - lo) * 255.0 / (hi - lo), 0, 255)
    return out / 255.0


def scaled_rect(f: Footage, out_w: int) -> tuple[int, int, int, int]:
    """(x, y, w, h) of the layer in a frame `out_w` wide (the 1080 output scaled)."""
    s = out_w / 1080.0
    w = max(2, int(round(f.shown[0] * s)))
    h = max(2, int(round(f.shown[1] * s)))
    return int(round(f.x * s)), int(round(f.y * s)), w, h


def person_frames(f: Footage, ks: list[int], out_w: int) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    """{k: (rgb uint8 (h, w, 3), alpha float (h, w))} of room frames ks at the layer's scaled size."""
    _, _, w, h = scaled_rect(f, out_w)
    idx = {k: f.index(k) for k in ks}
    rgb = media.decode_indices(f.fgr, list(idx.values()), (w, h), "rgb24")
    pha = media.decode_indices(f.pha, list(idx.values()), (w, h), "gray")
    return {k: (rgb[i], _levels(pha[i], f.alpha)) for k, i in idx.items()}


def over(base: np.ndarray, rgb: np.ndarray, alpha: np.ndarray, x: int, y: int) -> np.ndarray:
    """`rgb` with `alpha` over `base` at (x, y), clipped to the frame."""
    out = base.astype(np.float32).copy()
    H, W = base.shape[:2]
    h, w = alpha.shape
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return base.copy()
    a = alpha[y0 - y:y1 - y, x0 - x:x1 - x, None]
    out[y0:y1, x0:x1] = rgb[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32) * a + out[y0:y1, x0:x1] * (1 - a)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def output_alpha(f: Footage, ks: list[int], out_size: tuple[int, int]) -> dict[int, np.ndarray]:
    """{k: alpha float (H, W)} of the person in an output frame of `out_size` (W, H)."""
    W, H = out_size
    x, y, w, h = scaled_rect(f, W)
    idx = {k: f.index(k) for k in ks}
    pha = media.decode_indices(f.pha, list(idx.values()), (w, h), "gray")
    out = {}
    for k, i in idx.items():
        a = _levels(pha[i], f.alpha)
        full = np.zeros((H, W), np.float32)
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x0 < x1 and y0 < y1:
            full[y0:y1, x0:x1] = a[y0 - y:y1 - y, x0 - x:x1 - x]
        out[k] = full
    return out


def composite(base: np.ndarray, f: Footage, k: int, frames: dict | None = None) -> np.ndarray:
    W = base.shape[1]
    frames = frames if frames is not None else person_frames(f, [k], W)
    rgb, a = frames[k]
    x, y, _, _ = scaled_rect(f, W)
    return over(base, rgb, a, x, y)
