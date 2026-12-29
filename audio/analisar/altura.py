"""A altura da voz (Hz), pela semelhança do som com ele mesmo um ciclo depois."""
from __future__ import annotations

import numpy as np

F0_MIN, F0_MAX = 70.0, 400.0
F0_FRAME = 0.04           # 40 ms analysis frames, 20 ms hop


def f0_frame(x: np.ndarray, sr: int) -> float | None:
    """Autocorrelation pitch of one frame, None when unvoiced or too quiet."""
    x = x - x.mean()
    if len(x) < sr * 0.02 or np.sqrt((x ** 2).mean()) < 1e-3:
        return None
    ac = np.correlate(x, x, "full")[len(x) - 1:]
    lo, hi = int(sr / F0_MAX), min(int(sr / F0_MIN), len(ac) - 1)
    if hi <= lo or ac[0] <= 0:
        return None
    k = lo + int(np.argmax(ac[lo:hi]))
    return sr / k if ac[k] > 0.3 * ac[0] else None


def median_f0(seg: np.ndarray, sr: int) -> float | None:
    n, hop = int(sr * F0_FRAME), int(sr * F0_FRAME / 2)
    vals = [f0_frame(seg[i:i + n], sr) for i in range(0, max(0, len(seg) - n) + 1, hop)]
    vals = [v for v in vals if v]
    return float(np.median(vals)) if vals else None
