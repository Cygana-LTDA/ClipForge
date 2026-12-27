"""Caption over the face or the neck, per take, for preview.py and review.py.

Cygana «site feito por IA» (07-08/12/2026): the 001 went out with the caption on the presenter's
forehead (102 frames), and the v002 spent three rounds on «caption below the neck», the last one
impossible inside the safe areas in that framing. The Skill only checked safe zones; this module
adds, for every take that shows a caption:

- the face and neck box, estimated on a few frames of <work>/base.mp4 (person_boxes);
- the caption boxes of EVERY frame of the take, from the same rects.json as the safe-zone check
  (renderer/probe.js), so a caption moved by captions.style / takes[].caption or by the video's
  scene.css is measured where it really is;
- a warning when the caption covers (or comes within MARGIN px of) the head or the neck for
  0.2 s or more, the caption centres inside the vertical safe band that clear them, and, when there
  is none, that the requested position is infeasible in that framing plus the frame.scale/cropY
  that creates room (reframe_options).

With OpenCV installed (optional opencv-python-headless, face.face_detector), the frontal-face Haar
cascade finds the face on each sample first (method "detector"): the face box is the cascade's, the
neck is the person's own skin under it (seed_skin at the detected centre) or, without skin there, a
fixed estimate (half the face width, half its height: ``neckEstimated``). Wood and amber light
(IRISAC 09/12: a face «found» at y 0-81 with the real one at ~440) no longer pass for a face. A
sample where the cascade finds nothing, or nothing near frame.face, falls back to the heuristic.
A person matte of the take (``MATTE_PROVIDER``: the hook for takes[].layers / matte.py) limits
the skin to the person and gives the real top of the head; without it the takes keep their
background and the skin tests below are the strict ones. The default provider
(layer_matte.provider) reads the alpha of the take's cut-out layers, already placed on the output
frame, from the matte.py folder or the finished cache entry of the plate; it never runs RVM.

Otherwise face and neck are a numpy HEURISTIC, grown from the one validated by hand in the Cygana
v002 check (check_cap_face.py of that video):
- with an explicit frame.face (global or per take), the person's own skin colour is the median
  Cb/Cr of the nearest skin patch around it (seed_skin); the face is the blob of that chroma
  ellipse that holds the patch. Pixel «O chamado» had warm walls, a beige painting and orange
  shelves that pass the Skill's fixed skin box and merged with the face. Without a usable seed
  (no frame.face, or a screen take where it describes another take), the most face-like blob of
  the fixed skin box is used ("auto"), then cut again to the person's own skin (face.strict_skin:
  the blob's median Cr minus face.REL_CR_OFFSET), so lit hair or a cream blouse touching the face
  do not stretch the face box;
- the blob is limited to a column of +-BAND px so a raised arm touching the shoulder does not
  widen it; the chin is where it narrows below 60% of the widest row of its upper half; the head
  box adds 70% of the face height above (hair) and 30% of its width on each side;
- the neck is the rows below the chin that are skin of the same person (the seeded ellipse, or
  in auto mode the face's median Cr minus STRICT_CR_OFFSET: the fixed box also takes cream
  clothes and lit hair, Cygana skin Cr 142-174 against blouse and hair 129-136) and stay under
  the middle of the face (a hand on the chin and its forearm are not a neck); it stops where
  the rows get wider than the face (shoulders, collar) or one face height below the chin;
- only samples that agree with each other count (consistent): a take whose samples all
  disagree reports nothing.
It fails with several people, a hand over the face, or skin-coloured backgrounds next to the
face. The preview draws the boxes on review/preview.png and review.py on review/caption-face.png
(write_sheet: every sample with caption, face, head and neck) so they can be checked by eye.
Warnings never block (same policy as the safe zones), except with ``review.py
--strict-caption-face`` (strict_failures).

punch_in: a takes[].zoom above 1 that pushes the estimated head out of the frame gets a preview
warning with the largest zoom that keeps it (IRISAC 09/12: 1.12 on R7 cut the top of the head).

Not implemented: caption over the TEXT of a website in screen takes. A cheap edge-density test
cannot tell site text from hair, fabric or a busy background reliably enough to warn on it.
"""
from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import face
import media_tools
import zones

W, H = zones.W, zones.H
STEP = 3                    # analysis at 360x640 (3 output px per analysis px)
SAMPLES = 3                 # frames of base.mp4 per take
MARGIN = 12                 # px kept between caption and head/neck (Cygana check_cap_face MIN_GAP)
BAND = 200                  # px on each side of the face column (the raised arm of Cygana's caveira)
SEED_PATCH = 40             # px around frame.face sampled for the person's skin colour
SEED_MIN_CR = 142.0          # median Cr a skin patch needs (skin 142-174; blouse, hair, painting 129-141)
SEED_SEARCH = 200           # px around frame.face searched for that patch
SEED_CB, SEED_CR = 10.0, 7.0  # half axes of the chroma ellipse around that colour (seed_skin)
HAIR_UP, HAIR_SIDE, CHIN_DOWN = 0.7, 0.3, 0.04
NECK_MAX_WIDTH = 1.2        # neck rows wider than this x the face width are shoulders or collar
NECK_MAX_LEN = 1.0          # the neck ends at most one face height below the chin
# the person's own skin (neck, auto blob) is face.strict_skin: one rule for face.py and capface
STRICT_CR_OFFSET = face.REL_CR_OFFSET
STRICT_CR = face.REL_CR_FLOOR
STRICT_CB_MAX = face.REL_CB_MAX
HAAR_CHIN = 0.08            # the cascade box ends at the mouth or the chin: the chin is a bit lower
NECK_EST_WIDTH, NECK_EST_LEN = 0.5, 0.5   # neck under a detected face when no skin is found there
PUNCH_HAIR_UP = 0.4         # skull top above the skin's hairline, x face height (punch-in only)
FACE_H_PER_W = 1.3          # face height from its width when the top edge cuts the face
EDGE = 2 * STEP             # a face box this close to the top edge is cut by it
# Hook for a person matte (theme «composição»: takes[].layers and matte.py). A callable
# (ed, take, work, frames, (w, h)) -> {frame: alpha (h, w) in 0-1} or None. None: no matte, the
# take keeps its background and only the skin tests are used. Default: layer_matte_provider, the
# alpha of the take's cut-out layers (matte.py folder or finished cache entry; never runs RVM).
def layer_matte_provider(ed, k, work, frames, size):
    if not any(l.get("matte") for l in (getattr(k, "layers", None) or [])):
        return None                       # no cut-out layer: nothing imported, nothing read
    import layer_matte
    return layer_matte.provider(ed, k, work, frames, size)


MATTE_PROVIDER = layer_matte_provider
FACE_ASPECT = (0.7, 2.4)    # height / width of the face part of the blob
FACE_FILL = 0.4
# Auto-mode blobs whose face top lies more than this below an explicit frame.face are not a face.
# Shiva Switch parte 2 R1 (09/12): the presenter walked off frame.face [540, 450] (face at the top
# corner, cut by the edge, no seed patch), and the hands holding the console at y 1245-1749 were
# the most face-like blob: «sobre o rosto» on the whole take while the caption sat on the chest.
# A quarter of the frame keeps a person who only sits lower than the point.
HANDS_BELOW_SEED = H // 4
REFRAME_STEPS = [round(1.0 + 0.05 * i, 2) for i in range(21)]   # frame.scale x 1.00 .. 2.00


# ---------------------------------------------------------------- face and neck (pure numpy)

def label(mask: np.ndarray) -> tuple[np.ndarray, int]:
    """4-connected labels of a boolean mask (0 = background) and their count. Union-find over the
    horizontal runs of each row: face.components walks pixels in Python and took ~2 s per frame on
    a wall the skin box accepts; runs are a few dozen per row."""
    h, w = mask.shape
    d = np.diff(np.pad(mask.astype(np.int8), ((0, 0), (1, 1))), axis=1)
    rows, x0s = np.nonzero(d == 1)            # row-major order: runs sorted by row, then x
    _, x1s = np.nonzero(d == -1)              # run i covers [x0s[i], x1s[i]) of row rows[i]
    n = len(rows)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    starts = np.searchsorted(rows, np.arange(h + 1))
    for y in range(1, h):
        i, a1, j, b1 = starts[y - 1], starts[y], starts[y], starts[y + 1]
        while i < a1 and j < b1:
            if x0s[i] < x1s[j] and x0s[j] < x1s[i]:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[max(ri, rj)] = min(ri, rj)
            if x1s[i] < x1s[j]:
                i += 1
            else:
                j += 1
    lab = np.zeros((h, w), np.int32)
    ids: dict[int, int] = {}
    for i in range(n):
        r = find(i)
        lab[rows[i], x0s[i]:x1s[i]] = ids.setdefault(r, len(ids) + 1)
    return lab, len(ids)


def fill_holes(mask: np.ndarray) -> np.ndarray:
    """face.fill_holes (background regions not touching the border become mask) with run labels."""
    lab, _ = label(~mask)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    return mask | ((lab > 0) & ~np.isin(lab, border))


def blobs(mask: np.ndarray, min_area: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """(ys, xs) of every component with at least min_area pixels."""
    lab, n = label(mask)
    if not n:
        return []
    ys, xs = np.nonzero(lab)
    ls = lab[ys, xs]
    order = np.argsort(ls, kind="stable")
    ys, xs, ls = ys[order], xs[order], ls[order]
    cuts = np.searchsorted(ls, np.arange(1, n + 2))
    return [(ys[a:b], xs[a:b]) for a, b in zip(cuts[:-1], cuts[1:]) if b - a >= min_area]


def _rows(ys: np.ndarray, xs: np.ndarray) -> dict:
    """{row: (x min, x max)} of a point set."""
    out = {}
    if not len(ys):
        return out
    order = np.argsort(ys, kind="stable")
    ys, xs = ys[order], xs[order]
    cuts = np.flatnonzero(np.diff(ys)) + 1
    for a, b in zip(np.r_[0, cuts], np.r_[cuts, len(ys)]):
        out[int(ys[a])] = (int(xs[a:b].min()), int(xs[a:b].max()))
    return out


def chin_row(rows: dict) -> int:
    """The face skin goes on into the neck and the chest (open collar, raised arm): walking down
    from the top of the head, the chin is the first row narrower than 60% of the widest row so far,
    once the face is at least half as tall as wide. A blob that never narrows (no neck visible)
    ends the face at 1.3x its width."""
    top, bot = min(rows), max(rows)
    width = np.array([rows[y][1] - rows[y][0] + 1 if y in rows else 0 for y in range(top, bot + 1)], float)
    if len(width) >= 5:                       # a 5-row median: one ragged row is not a chin
        pad = np.pad(width, 2, mode="edge")
        width = np.median(np.stack([pad[i:i + len(width)] for i in range(5)]), axis=0)
    wmax = 0.0
    for i, wd in enumerate(width):
        wmax = max(wmax, wd)
        if i >= 0.5 * wmax and wd < 0.6 * wmax:
            return top + i
        if i > 1.3 * wmax and i > 4:
            return top + i
    return bot


def _candidate(ys, xs, cr, cb, skin=None):
    """Face and neck of one blob (analysis pixels), or None when it is not face-like. `skin`: the
    person's own skin mask (seeded chroma model) for the neck; without it, the face's median Cr
    minus STRICT_CR_OFFSET is the strict threshold."""
    rows = _rows(ys, xs)
    chin = chin_row(rows)
    up = ys < chin
    if up.sum() < 20:
        return None
    fx0, fx1, fy0 = int(xs[up].min()), int(xs[up].max()), int(ys.min())
    fw, fh = fx1 - fx0 + 1, chin - fy0
    if fw < 4 or not (FACE_ASPECT[0] <= fh / fw <= FACE_ASPECT[1]) or up.sum() / (fw * fh) < FACE_FILL:
        return None
    face_cr = float(np.median(cr[ys[up], xs[up]]))
    strict = skin[ys, xs] if skin is not None else face.strict_skin(cb[ys, xs], cr[ys, xs], face_cr)
    srows = _rows(ys[strict & ~up], xs[strict & ~up])
    last, nx0, nx1 = chin, None, None
    # the neck runs under the middle of the face: a hand on the chin and its forearm (Pixel R1, the
    # phone call) go down to one side and are not a neck
    mid0, mid1 = fx0 + 0.35 * fw, fx1 - 0.35 * fw
    for y in range(chin, chin + int(NECK_MAX_LEN * fh) + 1):
        r = srows.get(y)
        if r is None or r[1] - r[0] + 1 > NECK_MAX_WIDTH * fw or r[0] > mid1 or r[1] < mid0:
            break
        last = y
        nx0 = r[0] if nx0 is None else min(nx0, r[0])
        nx1 = r[1] if nx1 is None else max(nx1, r[1])
    return {"face": (fx0, fy0, fx1 + 1, chin), "neck": None if nx0 is None else (nx0, chin, nx1 + 1, last + 1),
            "area": int(up.sum()), "fill": float(up.sum() / (fw * fh)), "strict": float(np.mean(strict[up])),
            "faceCr": face_cr}


def _own_skin(c: dict, ys, xs, cr, cb, shape, min_area: int) -> dict:
    """An auto blob cut to the person's own skin (face.strict_skin at its median Cr): lit hair over
    the forehead or a cream blouse under the chin leave the face. The original candidate stays
    when the cut is not face-like or lands elsewhere."""
    keep = face.strict_skin(cb[ys, xs], cr[ys, xs], c["faceCr"])
    if keep.all() or keep.sum() < min_area:
        return c
    m = np.zeros(shape, bool)
    m[ys[keep], xs[keep]] = True
    parts = blobs(m, min_area)
    if not parts:
        return c
    ys2, xs2 = max(parts, key=lambda b: len(b[0]))
    c2 = _candidate(ys2, xs2, cr, cb)
    if c2 is None or gap(c2["face"], c["face"]) >= 0:
        return c
    return {**c2, "relative": True}


def seed_skin(img: np.ndarray, seed, step: int = STEP, matte: np.ndarray | None = None):
    """The person's own skin model from the pixels around frame.face: (mask, (Cb, Cr), point
    used) or None when no skin lies near the seed (a screen take whose frame.face describes another take).

    Pixel «O chamado» (07/12): warm walls, a beige painting and orange shelves all pass the
    Skill's fixed skin box, so the face blob merged with the wall. Measured there: face Cb 106-111
    / Cr 151-156, painting 105 / 141, wall 87 / 158; the Cygana blouse and lit hair Cr 129-136
    against her skin 142-174. A chroma ellipse around the face's own median (SEED_CB x SEED_CR)
    separates all of them. `matte`: the person's silhouette (bool), when the take has one."""
    h, w = img.shape[:2]
    y, cb, cr = face.ycbcr(img)
    loose = face.skin_mask(img)
    if matte is not None:
        loose = loose & matte
    r = max(3, int(SEED_PATCH / step))
    # frame.face is where the edit centres the zoom, not always on the skin (glasses, hair, a face
    # that moved): the nearest patch of skin within SEED_SEARCH px stands for it
    grid = [(dx, dy) for dy in range(-SEED_SEARCH, SEED_SEARCH + 1, 30) for dx in range(-SEED_SEARCH, SEED_SEARCH + 1, 30)
            if dx * dx + dy * dy <= SEED_SEARCH ** 2]
    for dx, dy in sorted(grid, key=lambda d: d[0] ** 2 + d[1] ** 2):
        sx, sy = int((seed[0] + dx) / step), int((seed[1] + dy) / step)
        if not (r <= sx < w - r and r <= sy < h - r):
            continue
        sl = (slice(sy - r, sy + r + 1), slice(sx - r, sx + r + 1))
        base = loose[sl]
        if base.mean() >= 0.6:
            cb0, cr0 = float(np.median(cb[sl][base])), float(np.median(cr[sl][base]))
            if cr0 < SEED_MIN_CR:
                continue                  # cream clothes, lit hair, a beige painting
            mask = (((cb - cb0) / SEED_CB) ** 2 + ((cr - cr0) / SEED_CR) ** 2 <= 1) & (y > face.SKIN_MIN_Y)
            if matte is not None:
                mask &= matte
            return mask, (round(cb0, 1), round(cr0, 1)), (sx * step, sy * step)
    return None


def _head_box(face_box, matte: np.ndarray | None = None, step: int = STEP) -> list[int]:
    """Head box (output px) around a face box: HAIR_UP of the face height above it and HAIR_SIDE of
    its width on each side; with a matte, its top is the silhouette's top in the face column."""
    x0, y0, x1, y1 = face_box
    fw, fh = x1 - x0, y1 - y0
    top = y0 - HAIR_UP * fh
    if matte is not None:
        c0, c1 = int(max(0, (x0 + 0.2 * fw) / step)), int(min(matte.shape[1], (x1 - 0.2 * fw) / step + 1))
        rows = np.flatnonzero(matte[:, c0:c1].any(axis=1)) if c1 > c0 else np.array([], int)
        rows = rows[rows * step <= y0]
        if len(rows):
            top = float(rows.min() * step)
    return [max(0, int(x0 - HAIR_SIDE * fw)), max(0, int(top)), min(W, int(x1 + HAIR_SIDE * fw)),
            min(H, int(y1 + CHIN_DOWN * fh))]


def _boxes(c: dict, method: str, step: int, extra: dict, matte: np.ndarray | None = None) -> dict:
    x0, y0, x1, y1 = (v * step for v in c["face"])
    neck = None if c["neck"] is None else [int(v * step) for v in c["neck"]]
    return {"face": [int(x0), int(y0), int(x1), int(y1)], "head": _head_box((x0, y0, x1, y1), matte, step),
            "neck": neck, "method": method, **extra}


def _seeded(img: np.ndarray, model, step: int, min_area: int) -> dict | None:
    """Face and neck candidate (analysis px) of the blob of the person's own skin model that holds
    the seed point, or None."""
    mask, _, seed = model
    band = BAND / step
    clean = fill_holes(face.erode(face.dilate(mask, 1), 1))
    sx, sy = seed[0] / step, seed[1] / step
    best = None
    for ys, xs in blobs(clean, min_area):
        near = float(np.min(np.hypot(ys - sy, xs - sx)))
        if best is None or near < best[0]:
            best = (near, ys, xs)
    if best is None or best[0] * step > 2 * step:
        return None
    _, ys, xs = best
    # the face column: the top quarter of the blob near the seed (a raised arm or the
    # shoulders widen the lower part)
    near_x = np.abs(xs - sx) <= 2 * band
    top = near_x & (ys <= ys[near_x].min() + 0.25 * (ys[near_x].max() - ys[near_x].min()))
    cx = float(np.median(xs[top]))
    keep = np.abs(xs - cx) <= band
    _, cb, cr = face.ycbcr(img)
    return _candidate(ys[keep], xs[keep], cr, cb, skin=mask) if keep.sum() >= min_area else None


def _from_detection(img: np.ndarray, box, step: int, min_area: int, matte) -> dict:
    """Face, head and neck (output px) around a face found by the Haar cascade (output px box)."""
    x0, y0, x1, y1 = box
    fw, fh = x1 - x0, y1 - y0
    fb = [int(x0), int(y0), int(x1), int(min(H, y1 + HAAR_CHIN * fh))]
    cx = (x0 + x1) / 2
    neck, extra = None, {"detector": "haar"}
    model = seed_skin(img, (cx, (y0 + y1) / 2), step, matte)
    if model is not None:
        extra["skinRef"] = list(model[1])
        c = _seeded(img, model, step, min_area)
        if c is not None and c["neck"] is not None and gap([v * step for v in c["face"]], fb) < 0:
            neck = [int(v * step) for v in c["neck"]]
            neck[1] = max(neck[1], fb[3])
    if neck is None:
        neck = [int(cx - NECK_EST_WIDTH * fw / 2), fb[3], int(cx + NECK_EST_WIDTH * fw / 2),
                int(min(H, fb[3] + NECK_EST_LEN * fh))]
        extra["neckEstimated"] = True
    return {"face": fb, "head": _head_box(fb, matte, step), "neck": neck, "method": "detector", **extra}


def person_boxes(img: np.ndarray, seed=None, step: int = STEP, faces=None, matte: np.ndarray | None = None) -> dict | None:
    """Face, head and neck boxes [x0, y0, x1, y1] in OUTPUT pixels of one frame decoded at
    1/step of the output size (RGB uint8, H x W x 3), or None.

    `faces`: boxes (output px) the Haar cascade found on this frame (face.detect_faces); the one
    nearest the seed (the largest without one) is the face (method "detector"), unless all of them
    lie more than HANDS_BELOW_SEED from the seed. `matte`: the person's silhouette at the analysis
    size (alpha 0-1 or bool), when the take has one: skin outside it is ignored and it gives the
    head top.
    `seed`: the take's frame.face (output pixels) or None. When the seed sits on skin, the
    person's own chroma model (seed_skin) gives the blob that holds the seed (method "edit"; None
    when it is not face-like, e.g. a hand over the face). Otherwise the most face-like blob of the
    Skill's skin box, cut to that blob's own skin (_own_skin), is used (method "auto": screen takes
    with a cut-out presenter, where the global frame.face describes another take), except, with a
    seed, blobs whose face starts more than HANDS_BELOW_SEED below it (the hands of a presenter
    who left the point)."""
    h, w = img.shape[:2]
    min_area = max(30, int(0.0012 * h * w))
    if matte is not None:
        matte = np.asarray(matte)
        matte = matte > 0.5 if matte.dtype != bool else matte
        if matte.shape != (h, w):
            matte = None                       # a matte of another size says nothing about this frame
    if faces:
        cands = list(faces)
        if seed is not None:
            cands = [b for b in cands if math.hypot((b[0] + b[2]) / 2 - seed[0], (b[1] + b[3]) / 2 - seed[1])
                     <= HANDS_BELOW_SEED]
            cands.sort(key=lambda b: math.hypot((b[0] + b[2]) / 2 - seed[0], (b[1] + b[3]) / 2 - seed[1]))
        if cands:
            return _from_detection(img, cands[0], step, min_area, matte)
    band = BAND / step
    model = seed_skin(img, seed, step, matte) if seed is not None else None
    if model is not None:
        c = _seeded(img, model, step, min_area)
        return None if c is None else _boxes(c, "edit", step, {"skinRef": list(model[1])}, matte)
    _, cb, cr = face.ycbcr(img)
    skin = face.skin_mask(img) if matte is None else face.skin_mask(img) & matte
    loose = fill_holes(face.erode(face.dilate(skin, 1), 1))
    auto = []
    for ys, xs in blobs(loose, min_area):
        top = ys <= ys.min() + 0.25 * (ys.max() - ys.min())
        keep = np.abs(xs - float(np.median(xs[top]))) <= band
        c = _candidate(ys[keep], xs[keep], cr, cb) if keep.sum() >= min_area else None
        if c is not None:
            c = _own_skin(c, ys[keep], xs[keep], cr, cb, (h, w), min_area)
            auto.append((c["area"] * c["fill"] * c["strict"], c))
    if seed is not None:
        # frame.face says where the face is; skin clearly below it is hands (or a forearm, a lap)
        auto = [t for t in auto if t[1]["face"][1] * step <= seed[1] + HANDS_BELOW_SEED]
    if not auto:
        return None
    return _boxes(max(auto, key=lambda t: t[0])[1], "auto", step, {}, matte)


def consistent(people: list[dict]) -> list[dict]:
    """The detections of one take that agree: the largest group whose face centres lie within one
    face width of each other (a bread roll found in one sample must not widen the union of the
    other samples). Ties go to the group with more "edit" detections; when no two samples agree,
    nothing is reported for the take."""
    if len(people) <= 1:
        return people

    def centre(p):
        f = p["face"]
        return (f[0] + f[2]) / 2, (f[1] + f[3]) / 2

    best = None
    for p in people:
        cx, cy = centre(p)
        group = [q for q in people if math.hypot(centre(q)[0] - cx, centre(q)[1] - cy)
                 <= max(p["face"][2] - p["face"][0], q["face"][2] - q["face"][0])]
        key = (len(group), sum(q["method"] == "edit" for q in group))
        if best is None or key > best[0]:
            best = (key, group)
    # samples that all disagree (Pixel's wide fight shot: a wall, a fist, a face) say nothing
    return best[1] if len(best[1]) > 1 else []


def union(a, b):
    if a is None:
        return list(b) if b is not None else None
    if b is None:
        return list(a)
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def gap(cap, box) -> int:
    """Distance (px) between two boxes; negative = they overlap by that much."""
    dx = max(box[0] - cap[2], cap[0] - box[2])
    dy = max(box[1] - cap[3], cap[1] - box[3])
    return int(round(max(dx, dy)))


# ---------------------------------------------------------------- where the caption can go (pure)

def safe_band(dests) -> tuple[int, int]:
    """(top, bottom) of the vertical band clear of every selected destination's full-width zones
    (y 288-1248 for the four defaults). Side zones and action columns depend on the caption width
    and are the safe-zone check's business (safearea.caption_advice suggests the break)."""
    top, bottom = 0, H
    for _, _, (x0, y0, x1, y1) in zones.unsafe_rects(dests):
        if x0 == 0 and x1 == W:
            if y0 == 0:
                top = max(top, y1)
            elif y1 == H:
                bottom = min(bottom, y0)
    return top, bottom


def free_centres(cap_w: float, cap_h: float, cap_cx: float, blocks: list, dests) -> list[list[int]]:
    """Caption centres y (as [y0, y1] intervals) inside the safe band whose box keeps MARGIN px from
    every block (head/neck box) that it overlaps horizontally."""
    top, bottom = safe_band(dests)
    tol = zones.TOLERANCE
    lo, hi = math.ceil(top + cap_h / 2 - tol), math.floor(bottom - cap_h / 2 + tol)
    if lo > hi:
        return []
    free = [[lo, hi]]
    for b in blocks:
        if b is None or b[0] >= cap_cx + cap_w / 2 or b[2] <= cap_cx - cap_w / 2:
            continue
        a0, a1 = b[1] - MARGIN - cap_h / 2, b[3] + MARGIN + cap_h / 2       # centres strictly inside collide
        nxt = []
        for s0, s1 in free:
            if s0 <= math.floor(a0):
                nxt.append([s0, min(s1, math.floor(a0))])
            if s1 >= math.ceil(a1):
                nxt.append([max(s0, math.ceil(a1)), s1])
        free = [iv for iv in nxt if iv[0] <= iv[1]]
    return free


def nearest(free: list[list[int]], y: float) -> int | None:
    best = None
    for a, b in free:
        c = min(max(int(round(y)), a), b)
        if best is None or abs(c - y) < abs(best - y):
            best = c
    return best


def reframe_options(top_y: float, bottom_y: float, ref: tuple[float, float], frame: dict, plate: tuple[int, int],
                    cap_h: float, dests) -> list[dict]:
    """frame changes that make room for the caption below the neck or above the head.

    The base plate is scale=iw*S then crop=1080:1920:cropX:cropY (plate_filters.take_video_filter), with
    the per-take zoom centred on frame.face. Scaling by r and moving the crop maps an output point
    p to ref' + (p - ref) * r, where ref is frame.face (ref' its new place), so head and neck grow
    around the face and the crop chooses where it lands. For each side, the smallest r in
    REFRAME_STEPS whose crop fits the plate (0 <= crop <= plate * S * r - frame size) wins.
    `top_y`/`bottom_y`: head top and neck bottom measured in the output; `plate`: the source size
    the scale applies to (v2: normalized to 1080 wide; v1: the decoded raw)."""
    band_top, band_bottom = safe_band(dests)
    s, cx, cy = float(frame["scale"]), int(frame["cropX"]), int(frame["cropY"])
    fx, fy = float(ref[0]), float(ref[1])
    pw, ph = plate
    out = []
    for side in ("below", "above"):
        for r in REFRAME_STEPS:
            max_cy, max_cx = math.floor(ph * s * r) - H, math.floor(pw * s * r) - W
            if max_cy < 0 or max_cx < 0:
                continue
            if side == "below":
                # neck bottom at band_bottom - caption - margin: the face goes up, crop grows
                fy_max = band_bottom - cap_h - MARGIN - (bottom_y - fy) * r
                ncy = math.ceil((fy + cy) * r - fy_max)
            else:
                fy_min = band_top + cap_h + MARGIN - (top_y - fy) * r
                ncy = math.floor((fy + cy) * r - fy_min)
            if not 0 <= ncy <= max_cy:
                continue
            nfy = (fy + cy) * r - ncy
            ncx = min(max(int(round((fx + cx) * r - fx)), 0), max_cx)
            nfx = (fx + cx) * r - ncx
            new_top, new_bottom = nfy + (top_y - fy) * r, nfy + (bottom_y - fy) * r
            if side == "below" and new_top < 0:
                continue                                   # the head would leave the frame
            cap_y = new_bottom + MARGIN + cap_h / 2 if side == "below" else new_top - MARGIN - cap_h / 2
            out.append({"side": side, "frame": {"scale": round(s * r, 3), "cropX": ncx, "cropY": ncy,
                                                "face": [round(nfx), round(nfy)]},
                        "captionY": int(round(cap_y)), "head": [int(round(new_top)), int(round(new_bottom))]})
            break
    return out


# ---------------------------------------------------------------- media

def _decode_span(video: Path, frames: list[int], fps: int, step: int) -> dict[int, np.ndarray]:
    w, h = W // step, H // step
    f0 = frames[0]
    sel = "+".join(f"eq(n\\,{f - f0})" for f in frames)
    # input seek half a frame before f0: the accurate seek drops the frames before f0, so n counts
    # from f0, and decoding starts at the keyframe before it (x264 puts one at most cuts)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, (f0 - 0.5) / fps):.4f}", "-i", str(video),
                          "-vf", f"select='{sel}',scale={w}:{h}:flags=area", "-frames:v", str(len(frames)),
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    got = np.frombuffer(raw, np.uint8)
    n = got.size // (w * h * 3)
    return dict(zip(frames, got[: n * w * h * 3].reshape(n, h, w, 3)))


def decode_frames(video: Path, groups: list[list[int]], fps: int, step: int = STEP) -> dict[int, np.ndarray]:
    """{frame: RGB image at 1/step size} of a 1080x1920 video: one seeking FFmpeg per group (the
    samples of one take), four at a time. Selecting a few frames out of the whole base.mp4 took
    ~25 s on a busy machine; a take decodes from the keyframe at its cut."""
    from concurrent.futures import ThreadPoolExecutor
    groups = [sorted(set(g)) for g in groups if g]
    out: dict[int, np.ndarray] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for got in pool.map(lambda g: _decode_span(video, g, fps, step), groups):
            out.update(got)
    return out


def plate_size(ed, k) -> tuple[int, int] | None:
    """Size frame.scale applies to: the decoded source (v1) or its 1080-wide normalisation (v2)."""
    path = k.video_path
    if path is None or not Path(path).exists():
        return None
    try:
        p = media_tools.probe_source(str(path))
    except Exception:            # a probe failure only drops the reframe suggestion
        return None
    w, h = int(p["width"]), int(p["height"])
    if ed.version >= 2:
        return 1080, int(round(h * 1080 / w / 2.0)) * 2
    return w, h


# ---------------------------------------------------------------- per-take check

def caption_frames(rects: dict, f0: int, f1: int) -> dict[int, list]:
    out = {}
    frames = rects.get("rects") or {}
    for f in range(f0, f1):
        box = next((u[2:6] for u in frames.get(str(f), []) if u[1] == "caption"), None)
        if box is not None:
            out[f] = box
    return out


def sample(frames: list[int], n: int = SAMPLES) -> list[int]:
    if len(frames) <= n:
        return list(frames)
    return sorted({frames[int((i + 0.5) * len(frames) / n)] for i in range(n)})


def explicit_face(ed, k):
    """frame.face of the take when the edit sets it (global or per take), else None: the default
    [648, 690] is not a measurement."""
    if "face" in (ed.data.get("frame") or {}) or "face" in (k.frame_override or {}):
        return k.frame["face"]
    return None


def side_free(free: list[list[int]], side: str, head, neck, cap_h: float) -> list[list[int]]:
    """The free centres on one side of the person: "below" the neck (or the chin when no neck was
    found) or "above" the head."""
    if side == "below":
        lo = (neck or head)[3] + MARGIN + cap_h / 2
        return [[max(a, math.ceil(lo)), b] for a, b in free if b >= lo]
    hi = head[1] - MARGIN - cap_h / 2
    return [[a, min(b, math.floor(hi))] for a, b in free if a <= hi]


def take_entry(ed, k, caps: dict[int, list], people: dict[int, dict | None], dests, plate) -> dict:
    """Report of one take: measured caption, head/neck boxes, collisions, free centres, advice.

    The side the edit asked for is where the measured caption is: below the face centre means
    «below the neck» (Cygana v002), above it «above the head». When that side has no free centre
    inside the safe band, the requested position is infeasible in this framing: the entry gives
    the other side's nearest centre (if any) and the reframes that create room, the requested side
    first."""
    fps = ed.fps
    boxes = list(caps.values())
    cy = float(np.median([(b[1] + b[3]) / 2 for b in boxes]))
    ch = float(np.median([b[3] - b[1] for b in boxes]))
    cw = float(np.median([b[2] - b[0] for b in boxes]))
    cx = float(np.median([(b[0] + b[2]) / 2 for b in boxes]))
    entry = {"take": k.id, "caption": {"y": round(cy), "height": round(ch), "width": round(cw), "frames": len(boxes)},
             "samples": sorted(people), "method": None, "face": None, "head": None, "neck": None,
             "collisions": [], "free": [], "side": None, "suggestY": None, "infeasible": False, "reframe": []}
    found = consistent([p for p in people.values() if p])
    if not found:
        return entry
    head = neck = fc = None
    for p in found:
        head, neck, fc = union(head, p["head"]), union(neck, p["neck"]), union(fc, p["face"])
    entry.update({"method": found[0]["method"], "face": fc, "head": head, "neck": neck})
    for part, box in (("rosto", head), ("pescoço", neck)):
        if box is None:
            continue
        hit = sorted(f for f, b in caps.items() if gap(b, box) < MARGIN)
        if len(hit) >= zones.MIN_FRAMES:
            entry["collisions"].append({"part": part, "frames": len(hit), "start": round(hit[0] / fps, 2),
                                        "end": round((hit[-1] + 1) / fps, 2), "minGap": min(gap(caps[f], box) for f in hit)})
    free = free_centres(cw, ch, cx, [head, neck], dests)
    side = "below" if cy >= (fc[1] + fc[3]) / 2 else "above"
    entry.update({"free": free, "side": side})
    top, bottom = safe_band(dests)
    inside = top + ch / 2 - zones.TOLERANCE <= cy <= bottom - ch / 2 + zones.TOLERANCE
    entry["insideSafeBand"] = inside
    if entry["collisions"] or not inside:
        wanted = side_free(free, side, head, neck, ch)
        if wanted:
            entry["suggestY"] = nearest(wanted, cy)
        else:
            entry["infeasible"] = True
            entry["suggestY"] = nearest(free, cy)
            if plate is not None:
                opts = reframe_options(head[1], (neck or head)[3], k.frame["face"], k.frame, plate, ch, dests)
                entry["reframe"] = sorted(opts, key=lambda o: o["side"] != side)
    return entry


SIDE_PT = {"below": "abaixo do pescoço", "above": "acima da cabeça"}


def describe(ed, entry: dict, dests) -> list[str]:
    """Warning lines (Portuguese, like the other preview/review warnings) for one take entry."""
    k, c = entry["take"], entry["caption"]
    if entry["head"] is None or (not entry["collisions"] and entry.get("insideSafeBand", True)):
        return []
    parts = []
    for col in entry["collisions"]:
        rel = f"sobrepõe {-col['minGap']} px" if col["minGap"] < 0 else f"a {col['minGap']} px"
        parts.append(f"sobre o {col['part']} ({rel}, {col['start']:.2f}-{col['end']:.2f} s)")
    msg = f"legenda × rosto: {k} (legenda em y {c['y']}): " + (", ".join(parts) if parts else "fora da área segura")
    free = ", ".join(f"y {a}-{b}" for a, b in entry["free"]) or "nenhum"
    if not entry["infeasible"]:
        return [f"{msg}; centros livres na área segura: {free}; sugestão: \"caption\": {{\"y\": {entry['suggestY']}}} no trecho {k}"]
    top, bottom = safe_band(dests)
    side = SIDE_PT[entry["side"]]
    lines = [f"{msg}; {side} não há posição na área segura (y {top}-{bottom}) neste enquadramento (cabeça a partir de "
             f"y {entry['head'][1]}, pescoço até y {(entry['neck'] or entry['head'])[3]}): a posição pedida é inviável"
             + (f"; {SIDE_PT['above' if entry['side'] == 'below' else 'below']} cabe em y {entry['suggestY']}"
                if entry["suggestY"] is not None else "")]
    field = "takes[].frame" if ed.version >= 2 else "frame (v1: vale para o vídeo todo)"
    for o in entry["reframe"]:
        fr = o["frame"]
        lines.append(f"legenda × rosto: {k}: reenquadre com {field} {{\"scale\": {fr['scale']}, \"cropX\": {fr['cropX']}, "
                     f"\"cropY\": {fr['cropY']}, \"face\": [{fr['face'][0]}, {fr['face'][1]}]}} e a legenda cabe "
                     f"{SIDE_PT[o['side']]} em y {o['captionY']}")
    if not entry["reframe"]:
        lines.append(f"legenda × rosto: {k}: nenhum reenquadramento até {REFRAME_STEPS[-1]:.0f}x de frame.scale cria espaço "
                     f"(ou a fonte não foi lida); troque o plano ou aceite a legenda onde está")
    return lines


def take_matte(ed, k, work: Path, frames: list[int], size: tuple[int, int]) -> dict:
    """{frame: alpha} of the take's person matte at the analysis size (w, h), from MATTE_PROVIDER;
    {} when there is no provider, no matte for the take or the provider fails (the skin tests
    then work alone, as on a take with its background)."""
    if MATTE_PROVIDER is None:
        return {}
    try:
        got = MATTE_PROVIDER(ed, k, work, list(frames), size)
    except Exception as e:                 # a broken matte must not stop the preview or the review
        media_tools.log(f"! legenda × rosto: matte de {k.id} não lido ({type(e).__name__}: {e}); sigo sem ele")
        return {}
    return dict(got or {})


def take_people(ed, k, work: Path, imgs: dict[int, np.ndarray], frames: list[int], step: int = STEP) -> dict[int, dict | None]:
    """person_boxes of each frame of one take: the Haar cascade's faces when OpenCV is installed
    (face.detect_faces), the take's matte when it has one (take_matte) and frame.face as seed."""
    seed = explicit_face(ed, k)
    have = [f for f in frames if f in imgs]
    size = (imgs[have[0]].shape[1], imgs[have[0]].shape[0]) if have else (W // step, H // step)
    mattes = take_matte(ed, k, work, have, size) if have else {}
    out = {}
    for f in frames:
        if f not in imgs:
            out[f] = None
            continue
        faces = [tuple(v * step for v in b) for b in face.detect_faces(imgs[f])]
        out[f] = person_boxes(imgs[f], seed, step, faces=faces, matte=mattes.get(f))
    return out


def check(ed, work: Path, rects: dict | None, dests, takes: list[str] | None = None, sheet: Path | None = None) -> dict:
    """{"checked", "reason"?, "takes": [entry], "lines": [warning]} for the takes with captions.
    Needs rects (all frames) and <work>/base.mp4; never raises for a missing input. `sheet`: also
    write the samples with their boxes there (write_sheet; key "sheet" of the result)."""
    base = work / "base.mp4"
    if rects is None:
        return {"checked": False, "reason": "sem rects.json", "takes": [], "lines": []}
    if not base.exists():
        return {"checked": False, "reason": "sem base.mp4 (rode --stages base)", "takes": [], "lines": []}
    plan = []
    for k in ed.takes:
        if takes is not None and k.id not in takes:
            continue
        if getattr(k, "caption_hidden", False):
            continue                 # takes[].caption.hide: no caption drawn, nothing to check
        caps = caption_frames(rects, int(round(k.out * ed.fps)), int(round(k.out_end * ed.fps)))
        if caps:
            plan.append((k, caps, sample(sorted(caps))))
    try:
        imgs = decode_frames(base, [s for _, _, s in plan], ed.fps)
    except subprocess.CalledProcessError as e:
        return {"checked": False, "reason": f"base.mp4 não decodificado: {e.stderr.decode(errors='replace')[-200:]}",
                "takes": [], "lines": []}
    entries, lines, confirmed, tiles = [], [], [], []
    for k, caps, frames in plan:
        people = take_people(ed, k, work, imgs, frames)
        plate = None
        e = take_entry(ed, k, caps, people, dests, None)
        if e["infeasible"]:
            plate = plate_size(ed, k)
            if plate is not None:
                e = take_entry(ed, k, caps, people, dests, plate)
        entries.append(e)
        found = describe(ed, e, dests)
        checked = getattr(k, "face_checked", None)
        if checked:
            # takes[].caption.faceChecked: a person looked at the frames; the estimate stays in the
            # entry and in `confirmed`, but no longer comes back as a warning on every review
            e["faceChecked"] = dict(checked)
            confirmed.append(confirmed_line(e, checked, bool(found)))
        else:
            lines += found
        tiles += sheet_tiles(ed, e, caps, people, imgs)
    out = {"checked": True, "margin": MARGIN, "safeBand": list(safe_band(dests)), "takes": entries, "lines": lines,
           "confirmed": confirmed}
    if sheet is not None and tiles:
        try:
            out["sheet"] = str(write_sheet(tiles, Path(sheet)))
        except (OSError, subprocess.CalledProcessError) as e:     # the sheet is a convenience
            media_tools.log(f"! legenda × rosto: prancha não gravada ({e})")
    return out


# ---------------------------------------------------------------- sheet with the boxes (review.py)

SHEET_COLORS = {"caption": (0, 255, 255), "face": (0, 255, 0), "head": (255, 0, 255), "neck": (255, 165, 0)}
SHEET_COLS = 6


def sheet_tiles(ed, entry: dict, caps: dict[int, list], people: dict[int, dict | None], imgs: dict) -> list[tuple]:
    """[(label, image, [(kind, box)])] of the samples of one take: the caption box of the frame and
    the face, head and neck found on it (output px)."""
    out = []
    hit = {c["part"] for c in entry["collisions"]}
    for f in sorted(people):
        if f not in imgs:
            continue
        marks = [("caption", caps[f])] if f in caps else []
        p = people[f] or {}
        marks += [(kind, p[kind]) for kind in ("face", "head", "neck") if p.get(kind)]
        tag = "conferido" if entry.get("faceChecked") else ("AVISO " + " e ".join(sorted(hit)) if hit else "ok")
        how = p.get("method", "sem rosto") + (" neck est" if p.get("neckEstimated") else "")
        out.append((f"{entry['take']} #{f} {f / ed.fps:.2f}s {how} {tag}", imgs[f], marks))
    return out


def draw_tile(img: np.ndarray, marks: list[tuple], step: int = STEP) -> np.ndarray:
    out = np.array(img, dtype=np.uint8, copy=True)
    for kind, b in marks:
        face._rect(out, b[0] / step, b[1] / step, b[2] / step, b[3] / step, SHEET_COLORS[kind], t=2)
    return out


def write_sheet(tiles: list[tuple], out: Path, cols: int = SHEET_COLS, pad: int = 6) -> Path:
    """PNG with every tile (draw_tile) in a grid, its label above it and a colour legend: the boxes
    the warnings come from, to be checked by eye (Cygana parte1-v2: drawn by hand in ~30 min)."""
    import re
    import preview                               # fonts and drawtext escaping; imported late (it imports capface)
    th, tw = tiles[0][1].shape[:2]
    label_h = 24
    cols = max(1, min(cols, len(tiles)))
    rows = math.ceil(len(tiles) / cols)
    legend_h = 34
    sw, sh = cols * (tw + pad) + pad, legend_h + rows * (th + label_h + pad) + pad
    canvas = np.full((sh, sw, 3), 16, np.uint8)
    pos = []
    for i, (_, img, marks) in enumerate(tiles):
        r, c = divmod(i, cols)
        x, y = pad + c * (tw + pad), legend_h + r * (th + label_h + pad) + label_h
        tile = draw_tile(img, marks)[:th, :tw]
        canvas[y:y + tile.shape[0], x:x + tile.shape[1]] = tile
        pos.append((x, y - label_h + 4))
    fo = preview.ff_font(preview.find_font())

    def clean(t):
        return re.sub(r"[:%\\'\",;\[\]]", " ", t)

    legend = "ciano = legenda   verde = rosto   magenta = cabeca   laranja = pescoco"
    draws = [f"drawtext={fo}text='{legend}':x=8:y=8:fontsize=16:fontcolor=white"]
    draws += [f"drawtext={fo}text='{clean(lbl)}':x={x}:y={y}:fontsize=13:fontcolor=white"
              for (lbl, _, _), (x, y) in zip(tiles, pos)]
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{sw}x{sh}", "-i", "-",
                    "-vf", ",".join(draws), "-frames:v", "1", "-update", "1", str(out)],
                   input=canvas.tobytes(), capture_output=True, check=True)
    return out


# ---------------------------------------------------------------- strict mode (review.py --strict-caption-face)

def strict_failures(report: dict) -> list[str]:
    """Why ``review.py --strict-caption-face`` fails: the check did not run, or a take has the
    caption over the head or the neck without takes[].caption.faceChecked. Being outside the safe
    band is the safe-zone check's business; a take where no face was found passes (screen takes)."""
    if not report.get("checked"):
        return [f"legenda × rosto não conferida ({report.get('reason', 'sem motivo')})"]
    out = []
    for e in report.get("takes") or []:
        if e.get("collisions") and not e.get("faceChecked"):
            parts = ", ".join(f"{c['part']} {c['start']:.2f}-{c['end']:.2f} s" for c in e["collisions"])
            out.append(f"{e['take']}: legenda sobre {parts} sem takes[].caption.faceChecked")
    return out


# ---------------------------------------------------------------- punch-in x head (preview.py)

def head_extent(p: dict) -> list[float]:
    """Head box (output px, NOT clamped to the frame) for the punch-in check: PUNCH_HAIR_UP of the
    face height above the face (the skin's top is the hairline; HAIR_UP is the caption's safety
    margin and would warn on every zoom). A face cut by the top edge gets its height from its width."""
    x0, y0, x1, y1 = (float(v) for v in p["face"])
    fw, fh = x1 - x0, y1 - y0
    if y0 <= EDGE:
        fh = max(fh, FACE_H_PER_W * fw)
        y0 = y1 - fh
    return [x0 - HAIR_SIDE * fw, y0 - PUNCH_HAIR_UP * fh, x1 + HAIR_SIDE * fw, y1]


def unzoom(box, zoom: float, ref) -> list[float]:
    """Output box of a take with takes[].zoom back to the plate before the zoom (build.py centres
    the zoom on frame.face: out = face + (plate - face) * zoom)."""
    fx, fy = ref
    return [fx + (box[0] - fx) / zoom, fy + (box[1] - fy) / zoom, fx + (box[2] - fx) / zoom, fy + (box[3] - fy) / zoom]


def max_zoom(head, ref) -> float:
    """Largest zoom centred on `ref` that keeps the (unzoomed) head box inside the 1080x1920 frame;
    below 1 when the head is already out of it without any zoom."""
    fx, fy = float(ref[0]), float(ref[1])
    x0, y0, x1, y1 = head
    lim = [math.inf]
    if y0 < fy:
        lim.append(fy / (fy - y0))
    if y1 > fy:
        lim.append((H - fy) / (y1 - fy))
    if x0 < fx:
        lim.append(fx / (fx - x0))
    if x1 > fx:
        lim.append((W - fx) / (x1 - fx))
    return min(lim)


def punch_entry(k, people: dict[int, dict | None]) -> dict:
    """Punch-in report of one take with zoom > 1: the head estimated on the zoomed plate (base.mp4),
    whether the zoom cuts it and the largest zoom that keeps it (rounded down to 0.01)."""
    zoom, ref = float(k.zoom), k.frame["face"]
    entry = {"take": k.id, "zoom": zoom, "head": None, "cuts": False, "maxZoom": None, "method": None}
    found = consistent([p for p in people.values() if p])
    if not found:
        return entry
    head = None
    for p in found:
        e = head_extent(p)
        head = e if head is None else [min(head[0], e[0]), min(head[1], e[1]), max(head[2], e[2]), max(head[3], e[3])]
    zmax = max_zoom(unzoom(head, zoom, ref), ref)
    entry.update({"head": [round(v) for v in head], "method": found[0]["method"],
                  "maxZoom": math.floor(zmax * 100) / 100 if math.isfinite(zmax) else None,
                  "cuts": head[1] < 0 or head[0] < 0 or head[2] > W or head[3] > H})
    return entry


def punch_lines(entry: dict) -> list[str]:
    if not entry["cuts"]:
        return []
    k, z, hd = entry["take"], entry["zoom"], entry["head"]
    where = "o topo" if hd[1] < 0 else "um lado"
    msg = f"punch-in × cabeça: {k} (zoom {z:g}) corta {where} da cabeça (estimada em x {hd[0]}-{hd[2]}, y {hd[1]}-{hd[3]})"
    m = entry["maxZoom"]
    if m is not None and m >= 1.0:
        return [f"{msg}; a escala máxima que a mantém é {m:.2f}: \"zoom\": {m:.2f} no trecho {k} (ou tire o zoom)"]
    return [f"{msg}; nem sem zoom ela cabe (o bruto ou o frame já cortam): tire o zoom ou reenquadre com takes[].frame"]


def punch_in(ed, work: Path) -> dict:
    """{"checked", "reason"?, "takes": [punch_entry], "lines": [warning]} for the takes whose
    takes[].zoom is above 1, on SAMPLES frames of <work>/base.mp4 each. Only warns: the render is
    never changed. Never raises for a missing input."""
    zoomed = [k for k in ed.takes if float(k.zoom) > 1.0 + 1e-3]
    if not zoomed:
        return {"checked": True, "takes": [], "lines": []}
    base = work / "base.mp4"
    if not base.exists():
        return {"checked": False, "reason": "sem base.mp4 (rode --stages base)", "takes": [], "lines": []}
    plan = [(k, sample(list(range(int(round(k.out * ed.fps)), int(round(k.out_end * ed.fps)))))) for k in zoomed]
    plan = [(k, fs) for k, fs in plan if fs]
    try:
        imgs = decode_frames(base, [fs for _, fs in plan], ed.fps)
    except subprocess.CalledProcessError as e:
        return {"checked": False, "reason": f"base.mp4 não decodificado: {e.stderr.decode(errors='replace')[-200:]}",
                "takes": [], "lines": []}
    entries, lines = [], []
    for k, fs in plan:
        e = punch_entry(k, take_people(ed, k, work, imgs, fs))
        entries.append(e)
        lines += punch_lines(e)
    return {"checked": True, "takes": entries, "lines": lines}


def confirmed_line(entry: dict, checked: dict, warned: bool) -> str:
    """One line for a take with takes[].caption.faceChecked: who checked, when, and what the
    estimate would have said (so a caption moved after the check is still visible in the summary)."""
    note = f" ({checked['note']})" if checked.get("note") else ""
    head = f"legenda × rosto: {entry['take']} conferido por {checked['by']} em {checked['at']}{note}"
    if not warned:
        return head + "; a estimativa não acusa nada"
    said = ", ".join(f"{c['part']} {c['start']:.2f}-{c['end']:.2f} s" for c in entry["collisions"]) or "fora da área segura"
    return f"{head}; aviso calado (a estimativa acusa {said}, legenda em y {entry['caption']['y']})"


def caption_bands(ed, rects: dict | None) -> dict[str, tuple[int, int]]:
    """{take id: (centre y, height)} of the caption as probed in every frame of the take (median),
    for the cyan band of preview.png: the band follows captions.style / takes[].caption and the
    video's scene.css instead of the template's y 1180."""
    out = {}
    if rects is None:
        return out
    for k in ed.takes:
        if getattr(k, "caption_hidden", False):
            continue
        caps = caption_frames(rects, int(round(k.out * ed.fps)), int(round(k.out_end * ed.fps)))
        if caps:
            out[k.id] = (int(round(float(np.median([(b[1] + b[3]) / 2 for b in caps.values()])))),
                         int(round(float(np.median([b[3] - b[1] for b in caps.values()])))))
    return out


def frame_boxes(ed, work: Path, frames: dict[str, list[int]]) -> dict[int, dict]:
    """{frame: person_boxes} of chosen frames ({take id: [frames]}), for drawing on the preview
    sheet: the boxes of the frame itself (a take's union would mark the skull of a take whose
    presenter only enters later). Empty without base.mp4."""
    base = work / "base.mp4"
    if not base.exists() or not frames:
        return {}
    try:
        imgs = decode_frames(base, list(frames.values()), ed.fps)
    except subprocess.CalledProcessError:
        return {}
    out = {}
    for tid, fs in frames.items():
        for f, p in take_people(ed, ed.take(tid), work, imgs, fs).items():
            if p:
                out[f] = p
    return out
