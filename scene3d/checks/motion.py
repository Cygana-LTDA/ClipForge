"""Frame-to-frame rules on a frame sequence, ported from animation/src/lint/motion.ts:

- basic flash rule (WCAG 2.3.1 general flash): a transition is a change of the mean relative
  luminance of 40 px blocks (of the 1080 px frame) of at least FLASH_DELTA, with the darker state
  under FLASH_DARK_LIMIT, in the same direction over at least FLASH_AREA_FRACTION of ALL the blocks
  (the animation lint looks for 25% of any 10° window; this whole-frame version is the basic rule
  of F2, F3 brings the window). Opposite transitions pair into flashes; more than
  MAX_FLASHES_PER_SECOND in any one second is a finding;
- static stretch: the blocks stay within STATIC_DELTA of the stretch's first frame for more than
  STATIC_MAX_SECONDS. A room with a static camera is static by design: the check matters on the
  piece assembled in the ad (N6), where the person and the captions move.
"""
from __future__ import annotations

import numpy as np

BLOCK_PX = 40                 # of the 1080-wide frame
FLASH_DELTA = 0.1
FLASH_DARK_LIMIT = 0.8
FLASH_AREA_FRACTION = 0.25
MAX_FLASHES_PER_SECOND = 3
STATIC_DELTA = 0.02
STATIC_MAX_SECONDS = 3

_LIN = np.array([(v / 255 / 12.92) if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4
                 for v in range(256)], np.float32)


def grid(rgb: np.ndarray) -> np.ndarray:
    """Mean relative luminance per block (block = 40 px of a 1080-wide frame, scaled)."""
    h, w = rgb.shape[:2]
    b = max(1, int(round(BLOCK_PX * w / 1080)))
    lum = 0.2126 * _LIN[rgb[..., 0]] + 0.7152 * _LIN[rgb[..., 1]] + 0.0722 * _LIN[rgb[..., 2]]
    hh, ww = (h // b) * b, (w // b) * b
    return lum[:hh, :ww].reshape(hh // b, b, ww // b, b).mean(axis=(1, 3))


def flashes(grids: list[np.ndarray], fps: int) -> dict:
    """{"worst": max flashes in a 1 s window, "frames": frames of the counted transitions, "ok"}."""
    transitions = []                   # (frame, +1 / -1)
    last_dir = 0
    for i in range(1, len(grids)):
        a, b = grids[i - 1], grids[i]
        up = (b - a >= FLASH_DELTA) & (np.minimum(a, b) < FLASH_DARK_LIMIT)
        down = (a - b >= FLASH_DELTA) & (np.minimum(a, b) < FLASH_DARK_LIMIT)
        d = 1 if up.mean() >= FLASH_AREA_FRACTION else -1 if down.mean() >= FLASH_AREA_FRACTION else 0
        if d and d != last_dir:
            transitions.append(i)
            last_dir = d
    worst = 0
    for j, f in enumerate(transitions):
        n = sum(1 for g in transitions[j:] if g - f < fps)
        worst = max(worst, n // 2)
    return {"worst": worst, "frames": transitions, "ok": worst <= MAX_FLASHES_PER_SECOND}


def static_runs(grids: list[np.ndarray], fps: int, offset: int = 0) -> list[dict]:
    """Stretches longer than STATIC_MAX_SECONDS without visual change: [{"first", "last", "seconds"}]."""
    out = []
    anchor, start = None, 0
    for i, g in enumerate(grids + [None]):
        if g is not None and anchor is not None and float(np.abs(g - anchor).max()) < STATIC_DELTA:
            continue
        if anchor is not None and (i - start) > STATIC_MAX_SECONDS * fps:
            out.append({"first": offset + start, "last": offset + i - 1, "seconds": round((i - start) / fps, 2)})
        anchor, start = g, i
    return out
