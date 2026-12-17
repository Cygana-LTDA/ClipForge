"""Exposure, histogram and black frame of one rendered frame (RGB uint8).

Luma is BT.709 on the sRGB-encoded values, 0-255, as the ad's review measures it. The limits are
planning numbers for warnings (the user judges): a frame whose median luma is under DARK_P50 or
over BRIGHT_P50, or that crushes more than CLIP_SHARE of its pixels to pure black or pure white.
A black frame is a frame with p99 luma under BLACK_P99 (the blackout event makes it on purpose:
the caller passes those frames as expected).
"""
from __future__ import annotations

import numpy as np

DARK_P50 = 35.0
BRIGHT_P50 = 220.0
CLIP_LOW, CLIP_HIGH = 3, 252
CLIP_SHARE = 0.05
BLACK_P99 = 16.0
HIST_BINS = 16


def luma(rgb: np.ndarray) -> np.ndarray:
    f = rgb.astype(np.float32)
    return 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]


def exposure(rgb: np.ndarray) -> dict:
    y = luma(rgb)
    p1, p50, p99 = (float(v) for v in np.percentile(y, [1, 50, 99]))
    lows, highs = float(np.mean(y <= CLIP_LOW)), float(np.mean(y >= CLIP_HIGH))
    hist = np.histogram(y, bins=HIST_BINS, range=(0, 256))[0] / y.size
    flags = []
    if p99 < BLACK_P99:
        flags.append("quadro preto")
    else:
        if p50 < DARK_P50:
            flags.append(f"escuro (mediana {p50:.0f})")
        if p50 > BRIGHT_P50:
            flags.append(f"claro demais (mediana {p50:.0f})")
        if lows > CLIP_SHARE:
            flags.append(f"pretos esmagados ({lows:.0%})")
        if highs > CLIP_SHARE:
            flags.append(f"brancos estourados ({highs:.0%})")
    return {"p1": round(p1, 1), "p50": round(p50, 1), "p99": round(p99, 1), "mean": round(float(y.mean()), 1),
            "crushed": round(lows, 4), "blown": round(highs, 4), "histogram": [round(float(v), 4) for v in hist],
            "black": p99 < BLACK_P99, "flags": flags}
