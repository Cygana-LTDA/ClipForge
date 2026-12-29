"""Caption checks of a take: background contrast and caption × head/neck by the person's alpha.

Caption band: the take's caption centre y and size from the edit (scene3d/validate/edit.py), with
the N0 lint's widest caption (scene3d/lint/geometry.py: x 120-960, line box 1.3 x size). The real
caption is narrower; the band is the conservative choice, like the lint.

Contrast: capcontrast.py of the ad (region_stats, combine, issue) on the frame at 1/3 of the
output size, its calibrated scale: «claro» when white text over the median background has a WCAG
ratio under 1.6:1, «carregado» when the background is busy. The frame is the room with the person
composed over it (the background the caption really sits on).

Caption × face (the caption never sits over the head, the face or the neck): the head and neck are
found in the person's ALPHA, never in skin colour (in 3D, wood and amber light pass for skin). The
yardstick is the height of the PERSON, not of the frame: a head is about 1/7.5 of a standing adult, so
the search for it stops at the shoulders whatever the hair, the beard or the arms do to the
silhouette. The box runs from the top of the head to the shoulders and must keep geometry.MARGIN px
from the caption band. Every frame of the take is checked (Pixel 07/12: key frames saw +9 px, the
full render +86 px; docs/index.html#cenario-3d-lint). When the silhouette shows no neck the end of the
box is a proportion, not a measurement: `estimated`, drawn dashed on the board. face_opinion()
asks the ad's face detector about the frames with a hit, as a second opinion that never hides one.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from scene3d.lint.geometry import CAPTION_LINE, CAPTION_X, MARGIN
from scene3d.person import adlink

ALPHA_ON = 0.5
SHOULDER_RATIO = 1.6
NECK_RATIO = 0.85
HEAD_SHARE = 1 / 7.5        # head (crown to chin) over the standing height; planning figures use 0.13
SHOULDER_SHARE = 0.17       # the shoulders over the standing height (0.154-0.166 measured): the box ends there at most
HEAD_HALF_SHARE = 0.09      # half width of the column the head is looked for in (its half width is ~0.05)
LEAN_SHARE = 0.06           # how far from the body's centre column the head may be
# Without a standing height (feet out of the frame and no figure to compare) the head is at most this
# share of the visible silhouette: a bust from the waist up shows the head in about a quarter of it.
VISIBLE_SHARE = 0.27


@dataclass(frozen=True)
class HeadBox:
    box: tuple[float, float, float, float]       # x0, y0, x1, y1 in OUTPUT pixels
    estimated: bool                              # no neck in the silhouette: the lower edge is a proportion


def caption_band(take) -> tuple[float, float, float, float] | None:
    """(x0, y0, x1, y1) in output pixels, None when the take shows no caption."""
    if take is None or take.caption_hidden or not take.has_words:
        return None
    half = take.caption_size * CAPTION_LINE / 2
    return (CAPTION_X[0], take.caption_y - half, CAPTION_X[1], take.caption_y + half)


def head_neck(alpha: np.ndarray, scale: float = 1.0, body: float | None = None) -> HeadBox | None:
    """Head + neck of the person in an alpha (H, W) at `scale` of the output (alpha pixel * 1/scale =
    output pixel). None without a person. `body` is her standing height in output pixels when known
    (person/fit.py body_height); without it the silhouette's own height is used when the
    feet are in the frame, and a share of what shows when they are not."""
    on = alpha >= ALPHA_ON
    rows = np.nonzero(on.any(axis=1))[0]
    if rows.size < 4:
        return None
    top_row, last = int(rows[0]), int(rows[-1])
    H, W = on.shape
    seen = last - top_row + 1
    if body is not None:
        height = body * scale
    elif last < H - 2:
        height = float(seen)
    else:
        height = seen * VISIBLE_SHARE / SHOULDER_SHARE
    # The head is over the middle of the body: a hand raised beside it is out of this column. The
    # centre is the median of the row centres, which one arm moves little.
    ys = rows[: max(4, int(0.6 * height))]
    centre = float(np.median([np.median(np.nonzero(on[y])[0]) for y in ys]))
    half = HEAD_HALF_SHARE * height
    x0, x1 = max(0, int(centre - half - LEAN_SHARE * height)), min(W, int(centre + half + LEAN_SHARE * height) + 1)
    column = on[:, x0:x1]
    inside = np.nonzero(column.any(axis=1))[0]
    if inside.size == 0:
        return None
    top = int(inside[0])
    limit = min(H, top + max(4, int(round(SHOULDER_SHARE * height))))
    widths = column[top:limit].sum(axis=1).astype(np.float32)
    # Head, then neck (the rows narrow below NECK_RATIO x the head), then shoulders (the first row
    # after the neck at least SHOULDER_RATIO x the head). The widest row counts only down to the chin.
    chin = max(2, int(round(HEAD_SHARE * height)))
    widest, neck, end = 0.0, None, None
    for i, v in enumerate(widths):
        if neck is not None and v >= SHOULDER_RATIO * widest:
            end = i
            break
        if neck is None:
            if widest > 0 and v < NECK_RATIO * widest and i > chin / 3:           # a tuft of hair is not a head
                neck = i
            elif i <= chin:
                widest = max(widest, float(v))
    estimated = neck is None
    if end is None:
        end = len(widths)
    # Sides: of the head rows, near the head's own centre, so a raised arm does not widen the box
    head = column[top:top + (max(2, neck) if neck is not None else max(2, min(chin, len(widths)) * 2 // 3))]
    cols = np.nonzero(head.any(axis=0))[0]
    middle = float(np.median(np.nonzero(head)[1]))
    cols = cols[np.abs(cols - middle) <= half]
    if cols.size == 0:
        return None
    s = 1.0 / scale
    return HeadBox(((x0 + int(cols[0])) * s, top * s, (x0 + int(cols[-1]) + 1) * s, (top + end) * s), estimated)


def head_neck_box(alpha: np.ndarray, scale: float = 1.0, body: float | None = None) -> tuple[float, float, float, float] | None:
    """The box alone of head_neck()."""
    found = head_neck(alpha, scale, body)
    return found.box if found else None


def gap(band, box) -> float:
    """Distance between two boxes; negative = overlap depth."""
    dx = max(box[0] - band[2], band[0] - box[2])
    dy = max(box[1] - band[3], band[1] - box[3])
    return max(dx, dy)


def face_opinion(img: np.ndarray, alpha: np.ndarray, band) -> dict | None:
    """What the ad's face detector (capface.person_boxes: the Haar cascade when OpenCV is installed, else
    skin inside the matte) says of one composed frame: {"over": bool, "method"}, or None when it finds
    no face. A second opinion for whoever reads the board; the alpha box stays the check."""
    from media import face
    capface = adlink.capface()
    h, w = alpha.shape
    step = round(1080 / w)
    faces = face.detect_faces(img)
    found = capface.person_boxes(img, None, step, [tuple(v * step for v in b) for b in faces], alpha)
    if found is None:
        return None
    boxes = [b for b in (found["head"], found["neck"]) if b is not None]
    return {"over": min(gap(band, b) for b in boxes) < MARGIN, "method": found["method"]}


def caption_face(alphas: dict[int, np.ndarray], band, scale: float, body: float | None = None) -> dict:
    """{"frames": n, "hits": [{"frame", "px", "box", "estimated"}], "runs": [(first, last, worst px)]}."""
    hits = []
    for k in sorted(alphas):
        found = head_neck(alphas[k], scale, body)
        if found is None:
            continue
        g = gap(band, found.box)
        if g < MARGIN:
            hits.append({"frame": k, "px": int(np.ceil(MARGIN - g)), "box": [round(v, 1) for v in found.box],
                         "estimated": found.estimated})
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
