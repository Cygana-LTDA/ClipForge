"""Caption checks of a take: background contrast and caption × head/neck by the person's alpha.

Caption band: the take's caption centre y and size from the edit (scene3d/validate/edit.py), with
the N0 lint's widest caption (scene3d/lint/geometry.py: x 120-960, line box 1.3 x size). The real
caption is narrower; the band is the conservative choice, like the lint.

Contrast: capcontrast.py of the ad (region_stats, combine, issue) on the frame at 1/3 of the
output size, its calibrated scale: «claro» when white text over the median background has a WCAG
ratio under 1.6:1, «carregado» when the background is busy. The frame is the room with the person
composed over it (the background the caption really sits on).

Caption × face (the caption never sits over the head, the face or the neck): the head and
neck are found in the person's ALPHA, never in skin colour (in 3D, wood and amber light pass for
skin). Per frame: the silhouette's top row, the widest row of the head, the narrowing under it (the
neck) and the first row after that wider than SHOULDER_RATIO x the head (the shoulders). The box from the top to the shoulders, across the rows' extent, must keep
geometry.MARGIN px from the caption band. Every frame of the take is checked (Pixel 07/12: key
frames saw +9 px, the full render +86 px; docs/index.html#cenario-3d-lint).
"""
from __future__ import annotations

import numpy as np

from scene3d.lint.geometry import CAPTION_LINE, CAPTION_X, MARGIN
from scene3d.person import adlink

ALPHA_ON = 0.5
SHOULDER_RATIO = 1.6
NECK_RATIO = 0.85
HEAD_MAX_SHARE = 0.35       # without a neck within this share of the frame height, the head box is an estimate


def caption_band(take) -> tuple[float, float, float, float] | None:
    """(x0, y0, x1, y1) in output pixels, None when the take shows no caption."""
    if take is None or take.caption_hidden or not take.has_words:
        return None
    half = take.caption_size * CAPTION_LINE / 2
    return (CAPTION_X[0], take.caption_y - half, CAPTION_X[1], take.caption_y + half)


def head_neck_box(alpha: np.ndarray, scale: float = 1.0) -> tuple[float, float, float, float] | None:
    """Head + neck box (x0, y0, x1, y1) in OUTPUT pixels from an alpha (H, W) at `scale` of the
    output (alpha pixel * 1/scale = output pixel). None without a person."""
    on = alpha >= ALPHA_ON
    rows = np.nonzero(on.any(axis=1))[0]
    if rows.size == 0:
        return None
    top = int(rows[0])
    h = on.shape[0]
    limit = min(h, top + int(HEAD_MAX_SHARE * h))
    widths, lefts, rights = [], [], []
    for y in range(top, limit):
        xs = np.nonzero(on[y])[0]
        if xs.size == 0:
            widths.append(0)
            lefts.append(None)
            rights.append(None)
            continue
        widths.append(int(xs[-1] - xs[0] + 1))
        lefts.append(int(xs[0]))
        rights.append(int(xs[-1]))
    w = np.array(widths, np.float32)
    if w.size < 4:
        return None
    # Head, then neck, then shoulders: the head is the widest part until the rows narrow under it
    # (the neck, below NECK_RATIO x the head); the shoulders are the first row after the neck at
    # least SHOULDER_RATIO x the head. Without a narrowing (hair or a hood down to the shoulders),
    # the fallback below estimates the head's height from its width.
    end = None
    widest = 0.0
    neck = False
    for i in range(w.size):
        if neck and w[i] >= SHOULDER_RATIO * widest:
            end = i
            break
        if not neck:
            if widest > 0 and w[i] < NECK_RATIO * widest:
                neck = True
            else:
                widest = max(widest, float(w[i]))
    if end is None:          # no shoulders found: a head about 1.6 x its width tall, plus the neck
        end = min(w.size, int(1.6 * max(widest, 1.0)))
    ls = [v for v in lefts[:end] if v is not None]
    rs = [v for v in rights[:end] if v is not None]
    if not ls:
        return None
    s = 1.0 / scale
    return (min(ls) * s, top * s, (max(rs) + 1) * s, (top + end) * s)


def gap(band, box) -> float:
    """Distance between two boxes; negative = overlap depth."""
    dx = max(box[0] - band[2], band[0] - box[2])
    dy = max(box[1] - band[3], band[1] - box[3])
    return max(dx, dy)


def caption_face(alphas: dict[int, np.ndarray], band, scale: float) -> dict:
    """{"frames": n, "hits": [{"frame", "px", "box"}], "runs": [(first, last, worst px)]}."""
    hits = []
    for k in sorted(alphas):
        box = head_neck_box(alphas[k], scale)
        if box is None:
            continue
        g = gap(band, box)
        if g < MARGIN:
            hits.append({"frame": k, "px": int(np.ceil(MARGIN - g)), "box": [round(v, 1) for v in box]})
    runs = []
    for hit in hits:
        if runs and hit["frame"] == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], hit["frame"], max(runs[-1][2], hit["px"]))
        else:
            runs.append((hit["frame"], hit["frame"], hit["px"]))
    return {"frames": len(alphas), "hits": hits, "runs": runs}


def _third(rgb: np.ndarray) -> np.ndarray:
    """The frame at 360 x 640 (1/3 of the output, capcontrast's scale), nearest sampling."""
    h, w = rgb.shape[:2]
    ys = (np.arange(640) * h / 640).astype(int)
    xs = (np.arange(360) * w / 360).astype(int)
    return rgb[ys][:, xs]


def contrast(frames: list[np.ndarray], band) -> dict:
    cc = adlink_capcontrast()
    samples = [s for s in (cc.region_stats(_third(f), band, step=3) for f in frames) if s]
    if not samples:
        return {"issue": None, "stats": None}
    st = cc.combine(samples)
    return {"issue": cc.issue(st), "stats": st}


def adlink_capcontrast():
    adlink.scripts_on_path()
    import capcontrast
    return capcontrast
