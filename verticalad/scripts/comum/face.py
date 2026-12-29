"""Where is the presenter's face in a raw take? Face-centred gaze strips and mouth motion.

Coordinates are always pixels of the DECODED raw frame, rotation applied (an iPhone take coded
1920x1080 with a -90 degree display matrix is a 1080x1920 frame here). Three ways to get the face:

- ``manual``: ``--face x,y`` given by whoever looked at the take (most reliable);
- ``edit``: ``frame.face`` of an ``edit.json`` (v1 or v2, read with adlib.load_edit; the effective
  frame of one take), converted from the output frame back to the raw frame (``face_from_edit``);
- ``auto``: the OpenCV Haar cascade when ``import cv2`` works (optional ``opencv-python-headless`` in
  the .venv; ``locate_face`` / ``haar_face``), else ``detect_face``, a numpy-only HEURISTIC, with one
  warning per process. ``CLIPFORGE_FACE_DETECTOR=skin`` forces the heuristic and ``=haar`` makes a
  missing OpenCV an error. The cascade only sees frontal faces: when it finds nothing in a burst
  (profile, a hand over the face) the heuristic runs on that burst. The result says which one
  answered (``detector``: ``haar``, ``skin`` or ``haar+skin``).
  The heuristic is not a face detector: in short bursts of frames (``burst_times``) it
  looks for a skin-coloured blob inside the part of the picture that moves, preferring the
  upper-centre of a seated vertical shot, and takes the median of the bursts. It fails (returns
  None or a wrong spot) when the camera moves and the background is skin-coloured (warm wood,
  orange light), when the presenter is not in the upper-centre, when a hand covers the face in
  most frames of a burst, or when there are several people. It returns ONE position per window: a
  presenter who shifts in the chair needs ``auto_face_track`` (one position per ~30 s), and with a
  moving camera (Pixel IMG_0016 dollies in) the position is a median and strips of the moments far
  from it can be off-centre. ``size`` is the height of the skin blob (forehead to chin, beard and
  hair excluded), not of the head. Validated on the four Lote 30-11 sets only (light skin, one
  person, seated); check the preview (``face.py SOURCE --preview face.png``) or pass
  ``--face``/``--edit`` when it matters. Its second pass keeps only the person's own skin: the
  median Cr at the centre found by the first pass minus REL_CR_OFFSET (``relative_cr_floor``), so a
  cream blouse or lit hair touching the face (Cygana parte1-v2, 08/12: skin Cr 142-174, blouse and
  hair 129-136, all inside the fixed box) no longer grows the blob. capface.py uses the same floor.

The strip/mouth helpers are pure functions (tested in tests/test_face.py); only ``grab_frames``,
``probe_frame``, ``write_strip`` and ``mouth_motion`` run FFmpeg.

usage: .venv/Scripts/python.exe verticalad/scripts/comum/face.py SOURCE
       [--start S --end E] [--face x,y | --edit edit.json [--take R1]] [--preview face.png]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

if __name__ == "__main__":      # a command starts with this folder alone on sys.path. The copy beside detect.py, in the API, has media/ at its side and no adpaths
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import adpaths  # noqa: F401  (the repository on sys.path)
from media import media_tools  # noqa: E402

# Skin box in BT.601 full-range YCbCr (Chai & Ngan 1999). It also accepts warm wood, orange LEDs
# and sun-lit beige walls (all four Lote 30-11 sets have one of them), which is why detect_face
# restricts it to the moving part of the picture when the camera is on a tripod.
SKIN_CB = (77.0, 127.0)
SKIN_CR = (133.0, 173.0)
SKIN_MIN_Y = 40.0
# Temporal luma std (0-255) over the sampled frames. Below STATIC_CAMERA_STD for the median pixel
# the camera is treated as fixed; a pixel moving more than MOVING_STD belongs to the person.
STATIC_CAMERA_STD = 4.0
MOVING_STD = 6.0
PERSISTENT_FRACTION = 0.67  # static camera: skin in at least this share of the sampled frames
DETECT_WIDTH = 180          # analysis width; 1080x1920 -> 180x320 (6x smaller)
STRIP_FRACTION = 0.2        # gaze strip crop side as a fraction of the frame height
STRIP_TILE = 192            # output tile size in px
STRIP_COLS = 10             # tiles per row (one row = 2.5 s at 4 fps)
DEFAULT_FACE_SIZE = 0.1     # face height / frame height when nothing measured it
FACE_BLOCK = 30.0           # seconds per automatic face position in a long window (auto_face_track)
BURST_FRAMES = 7            # frames per detection burst (burst_times)
BURST_STEP = 0.6            # seconds between the frames of a burst
SHORT_FRAMES = 9            # frames spread over a window too short for several bursts
# Per-person skin (relative_cr_floor): the face's own median Cr minus REL_CR_OFFSET, clamped to
# REL_CR_FLOOR, and Cb at most REL_CB_MAX. Cygana parte1-v2 (08/12): skin Cr 142-174, the cream
# blouse and the lit hair 129-136, all inside SKIN_CR.
REL_CR_OFFSET = 12.0
REL_CR_FLOOR = (138.0, 150.0)
REL_CB_MAX = 122.0
# Optional real detector: OpenCV's frontal-face Haar cascade, shipped inside the cv2 package
# (cv2.data.haarcascades), so nothing is downloaded. Not installed by default (see SKILL.md).
DETECTOR_ENV = "CLIPFORGE_FACE_DETECTOR"    # auto (default) | skin | haar
HAAR_CASCADE = "haarcascade_frontalface_default.xml"
HAAR_SCALE = 1.1
HAAR_NEIGHBOURS = 5
HAAR_MIN_FACE = 0.06        # smallest face side the cascade looks for, x frame width
HAAR_WIDTH = 360            # analysis width with the cascade: 1080x1920 -> 360x640 (faces of 60+ px)


# ---------------------------------------------------------------- probing and parsing

def probe_frame(source: str) -> tuple[int, int, bool]:
    """(width, height) of the decoded frame with rotation applied, plus whether it is HDR
    (media_tools.probe_source: the same geometry the render decodes)."""
    p = media_tools.probe_source(source)
    return p["width"], p["height"], p["hdr"]


def parse_face(spec: str) -> tuple[float, float]:
    """'640,700' -> (640.0, 700.0). Rejects anything else instead of guessing."""
    parts = [p.strip() for p in str(spec).split(",")]
    if len(parts) != 2:
        raise ValueError(f"--face must be 'x,y' (got {spec!r})")
    x, y = float(parts[0]), float(parts[1])
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValueError(f"--face must be finite numbers (got {spec!r})")
    return x, y


def check_inside(x: float, y: float, frame_w: int, frame_h: int, what: str) -> None:
    if not (0 <= x < frame_w and 0 <= y < frame_h):
        raise ValueError(f"{what} ({x:.0f},{y:.0f}) is outside the decoded frame {frame_w}x{frame_h}")


# ---------------------------------------------------------------- edit.json -> raw frame

# v2 plates are normalised to this width before frame.scale/crop (build.py NORMALIZE_WIDTH).
NORMALIZE_WIDTH = 1080


def edit_face_to_raw(face_out, frame: dict, norm=1.0) -> tuple[float, float]:
    """Map ``frame.face`` (output pixels, before the per-take zoom) back to the decoded raw frame.

    The base plate does ``scale=iw*S:ih*S`` then ``crop=1080:1920:cropX:cropY`` (build.py,
    contract clipforge.vertical-ad-edit), so ``plate = (out + crop) / S``. The per-take zoom is
    centred on the face, so the face does not move and the zoom is ignored here. In v1 the plate
    IS the decoded raw frame (``norm`` = 1). In v2 the raw frame was first normalised to 1080 px
    wide; ``norm`` = raw/normalised size (one number, or (x, y) factors) undoes that.
    Missing fields take adlib.FRAME_DEFAULTS, the same defaults the render uses."""
    import adlib      # only here and in face_from_edit: the API copies this file to find faces, and what reads no edit loads no rule of the ad
    if not isinstance(face_out, (list, tuple)) or len(face_out) != 2:
        raise ValueError("frame.face must be [x, y]")
    scale = float(frame.get("scale", adlib.FRAME_DEFAULTS["scale"]))
    if scale <= 0:
        raise ValueError("frame.scale must be > 0")
    cx = float(frame.get("cropX", adlib.FRAME_DEFAULTS["cropX"]))
    cy = float(frame.get("cropY", adlib.FRAME_DEFAULTS["cropY"]))
    kx, ky = (norm, norm) if isinstance(norm, (int, float)) else norm
    fx, fy = float(face_out[0]), float(face_out[1])
    return (fx + cx) / scale * kx, (fy + cy) / scale * ky


def normalisation(frame_w: int, frame_h: int) -> tuple[float, float]:
    """raw / normalised factors of a v2 source (normalised height rounded to even, like the
    ``scale=1080:-2`` filter of build.py)."""
    nh = int(round(frame_h * NORMALIZE_WIDTH / frame_w / 2.0)) * 2
    return frame_w / NORMALIZE_WIDTH, frame_h / nh


def pick_take(ed, source: str | None, take: str | None = None, window: tuple[float, float] | None = None):
    """The take whose effective frame describes ``source`` (in ``window``), or None.

    ``take`` (an id) wins and must use ``source`` when both are given. Otherwise: the takes cut
    from ``source`` (any take when ``source`` is None), the one overlapping ``window`` the most, or
    the first of them. None when no take uses ``source`` (e.g. a v1 edit made on a concatenation
    of several raws, like Pixel's ``fonte/pixel-takes.mov``)."""
    want = Path(source).resolve() if source is not None else None

    def uses(k) -> bool:
        return want is None or (k.source_path is not None and Path(k.source_path).resolve() == want)

    if take is not None:
        k = ed.take(take)                     # KeyError for an unknown id
        if not uses(k):
            raise ValueError(f"take {take} is cut from {k.source_path}, not from {source}")
        return k
    cands = [k for k in ed.takes if uses(k)]
    if not cands:
        return None
    if window is not None:
        t0, t1 = window
        best = max(cands, key=lambda k: min(k.end, t1) - max(k.start, t0))
        if min(best.end, t1) - max(best.start, t0) > 0:
            return best
    return cands[0]


def face_from_edit(edit_path: str | Path, source: str | None = None, take: str | None = None,
                   window: tuple[float, float] | None = None) -> dict:
    """``{x, y, method: 'edit', take}`` in raw pixels of ``source`` (default: the chosen take's).

    Reads the edit with adlib.load_edit (v1 and v2 validated the same way as the render). The
    face is the take's EFFECTIVE frame (defaults < global frame < takes[].frame in v2), so with
    per-take frames the take matters: pass ``take`` or a ``window`` of the raw file. In v2 the
    1080-wide normalisation of the source is undone. A face that only comes from the defaults
    is an error: build.py renders with [648, 690], but a default is not a measurement.
    """
    import adlib
    ed = adlib.load_edit(edit_path)
    k = pick_take(ed, source, take, window)
    if k is not None:
        frame = k.frame
        explicit = "face" in (ed.data.get("frame") or {}) or "face" in (k.frame_override or {})
    else:
        frame = {**adlib.FRAME_DEFAULTS, **(ed.data.get("frame") or {})}
        explicit = "face" in (ed.data.get("frame") or {})
    if not explicit:
        raise ValueError(f"{ed.path}: frame.face is missing" + (f" (take {k.id})" if k is not None else ""))
    src = source if source is not None else (str(k.source_path) if k is not None and k.source_path else None)
    if src is None:
        raise ValueError(f"{ed.path}: no source to map the face onto; pass SOURCE")
    w, h, _ = probe_frame(src)
    norm = normalisation(w, h) if ed.version >= 2 else 1.0
    x, y = edit_face_to_raw(frame["face"], frame, norm)
    check_inside(x, y, w, h, "frame.face converted to the raw frame")
    out = {"x": round(x, 1), "y": round(y, 1), "method": "edit", "take": None if k is None else k.id}
    if k is None:
        # the edit was made on another file (e.g. a concatenation): same camera set-up assumed
        out["sourceMatches"] = False
    return out


# ---------------------------------------------------------------- image helpers (pure numpy)

def ycbcr(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rgb = rgb.astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
    return y, cb, cr


def skin_mask(rgb: np.ndarray) -> np.ndarray:
    y, cb, cr = ycbcr(rgb)
    return (cb >= SKIN_CB[0]) & (cb <= SKIN_CB[1]) & (cr >= SKIN_CR[0]) & (cr <= SKIN_CR[1]) & (y > SKIN_MIN_Y)


def relative_cr_floor(face_cr: float) -> float:
    """Lowest Cr still counted as the skin of a person whose face has median ``face_cr``."""
    return min(max(float(face_cr) - REL_CR_OFFSET, REL_CR_FLOOR[0]), REL_CR_FLOOR[1])


def strict_skin(cb: np.ndarray, cr: np.ndarray, face_cr: float) -> np.ndarray:
    """Chroma test of the person's own skin (relative_cr_floor and REL_CB_MAX) on Cb/Cr arrays."""
    return (cr >= relative_cr_floor(face_cr)) & (cb <= REL_CB_MAX)


def relative_skin_mask(rgb: np.ndarray, face_cr: float) -> np.ndarray:
    """skin_mask restricted to the skin of one person (strict_skin): cream clothes and lit hair
    that pass the fixed box are dropped, while a darker or redder face keeps its own range."""
    _, cb, cr = ycbcr(rgb)
    return skin_mask(rgb) & strict_skin(cb, cr, face_cr)


def face_cr_at(rgb: np.ndarray, x: float, y: float, r: float, mask: np.ndarray | None = None) -> float | None:
    """Cr of the face around (x, y): the upper quartile of the skin pixels (``mask``, default
    skin_mask) within ``r`` px, in one frame (H, W, 3) or a stack (N, H, W, 3); None when fewer
    than 5 pixels qualify. The upper quartile, not the median: when a blouse or lit hair merged
    with the face, the centre of the first pass can sit on them, and skin is the redder part."""
    rgb = np.asarray(rgb)
    _, _, cr = ycbcr(rgb)
    m = skin_mask(rgb) if mask is None else mask
    h, w = rgb.shape[-3:-1]
    ys, xs = np.ogrid[:h, :w]
    disk = (xs - x) ** 2 + (ys - y) ** 2 <= max(1.0, r) ** 2
    sel = m & disk
    vals = cr[sel]
    return float(np.percentile(vals, 75)) if vals.size >= 5 else None


def box_mean(a: np.ndarray, r: int) -> np.ndarray:
    """Mean over a (2r+1)^2 box with edge padding (integral image; no scipy in the .venv)."""
    if r <= 0:
        return a.astype(np.float64)
    k = 2 * r + 1
    p = np.pad(a.astype(np.float64), r, mode="edge")
    c = np.cumsum(p, 0)
    c = np.vstack([np.zeros((1, c.shape[1])), c])
    rows = c[k:] - c[:-k]
    c = np.cumsum(rows, 1)
    c = np.hstack([np.zeros((c.shape[0], 1)), c])
    return (c[:, k:] - c[:, :-k]) / (k * k)


def dilate(m: np.ndarray, r: int) -> np.ndarray:
    return box_mean(m, r) > 1e-9 if r > 0 else m.copy()


def erode(m: np.ndarray, r: int) -> np.ndarray:
    return box_mean(m, r) > 1 - 1e-9 if r > 0 else m.copy()


def label(mask: np.ndarray) -> tuple[np.ndarray, int]:
    """4-connected labels of a boolean mask (0 = background), numbered by the first pixel of each
    region in reading order, and their count. Union-find over the horizontal runs of each row: a
    walk pixel by pixel in Python took ~2 s per frame on a wall the skin box accepts; runs are a few
    dozen per row."""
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

    starts = np.searchsorted(rows, np.arange(h + 1)).tolist()
    rows, x0s, x1s = rows.tolist(), x0s.tolist(), x1s.tolist()     # plain ints: the loops below read them one by one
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
    """Fill regions of False not connected to the border (the still cheeks inside a moving head)."""
    lab, _ = label(~mask)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    return mask | ((lab > 0) & ~np.isin(lab, border))


def blobs(mask: np.ndarray, min_area: int = 1) -> list[tuple[np.ndarray, np.ndarray]]:
    """(ys, xs) of every 4-connected component with at least min_area pixels, in the order of label;
    the pixels of each one in reading order."""
    lab, n = label(mask)
    if not n:
        return []
    ys, xs = np.nonzero(lab)
    ls = lab[ys, xs]
    order = np.argsort(ls, kind="stable")
    ys, xs, ls = ys[order], xs[order], ls[order]
    cuts = np.searchsorted(ls, np.arange(1, n + 2))
    return [(ys[a:b], xs[a:b]) for a, b in zip(cuts[:-1], cuts[1:]) if b - a >= min_area]


def components(mask: np.ndarray) -> list[np.ndarray]:
    """blobs as one array of (y, x) points each."""
    return [np.stack(points, axis=1) for points in blobs(mask)]


def _best_blob(mask: np.ndarray) -> tuple[float, float, float] | None:
    """Most face-like blob: plausible size and shape, compact, upper-centre of a vertical frame."""
    h, w = mask.shape
    best = None
    for c in components(mask):
        area = len(c)
        if not (0.001 * h * w <= area <= 0.08 * h * w):
            continue
        y0, x0 = c.min(0)
        y1, x1 = c.max(0)
        bh, bw = y1 - y0 + 1, x1 - x0 + 1
        aspect, fill = bh / bw, area / (bh * bw)
        if not (0.8 <= aspect <= 2.6) or fill < 0.4:
            continue
        cy, cx = c.mean(0)
        # prior: seated presenter, face in the upper-centre (Lote 30-11 faces at 0.42-0.48 H)
        prior = math.exp(-((cx / w - 0.5) / 0.25) ** 2 / 2) * math.exp(-((cy / h - 0.42) / 0.12) ** 2 / 2)
        score = area * fill * prior
        if best is None or score > best[0]:
            best = (score, float(cx), float(cy), float(bh))
    return None if best is None else best[1:]


def candidate_masks(frames: np.ndarray, face_cr: float | None = None) -> tuple[np.ndarray, bool]:
    """Per-frame masks of lit skin inside the moving person region, plus whether the camera is
    static. Split from ``detect_face`` so the masks can be inspected when the detection fails.
    ``face_cr``: keep only that person's skin (relative_skin_mask) instead of the fixed box."""
    frames = np.asarray(frames)
    if frames.ndim != 4 or frames.shape[-1] != 3 or len(frames) == 0:
        raise ValueError("frames must be (N, H, W, 3)")
    n, h, w, _ = frames.shape
    y, _, _ = ycbcr(frames)
    skin = skin_mask(frames) if face_cr is None else relative_skin_mask(frames, face_cr)
    std = y.std(0) if n >= 3 else np.zeros((h, w))
    static = n >= 3 and float(np.median(std)) < STATIC_CAMERA_STD
    if static:
        # On a tripod the background is still: the person is what moves. Closing + hole filling
        # turns the moving outline of the head into a solid region, so a skin-coloured wall
        # around the presenter is excluded while the still cheeks inside the outline are kept.
        r = max(1, w // 60)
        moving = std > max(MOVING_STD, 2 * float(np.median(std)))
        person = fill_holes(erode(dilate(moving, r), r))
    else:
        # Moving camera (Pixel IMG_0016 dollies in): motion says nothing, colour + prior only.
        person = np.ones((h, w), dtype=bool)
    person[int(0.72 * h):] = False
    # Adaptive luma floor: warm-lit dark hair and dark wood fall inside the chroma box, but they
    # are much darker than the lit face. Relative (not absolute) so darker skin is not rejected.
    sk = skin & person[None]
    ymin = max(SKIN_MIN_Y, 0.6 * float(np.median(y[sk]))) if sk.any() else SKIN_MIN_Y
    masks = np.zeros((n, h, w), dtype=bool)
    for i in range(n):
        m = skin[i] & person & (y[i] > ymin)
        m = box_mean(m, 1) > 0.5          # drop speckle before labelling
        masks[i] = dilate(erode(m, 1), 1)  # opening: cut thin bridges to a hand near the chin
    return masks, bool(static)


def detect_face(frames: np.ndarray, relative: bool = True) -> dict | None:
    """Heuristic face location on N RGB frames (N, H, W, 3) of one shot. Returns analysis-pixel
    ``{x, y, size, confidence, frames, staticCamera, skinCr?}`` or None. See the module docstring
    for the cases where it fails; the caller must label the result ``auto`` and keep it overridable.

    Two passes: the fixed skin box finds the face, then the median Cr at its centre (``skinCr``)
    gives that person's own floor (relative_cr_floor) and the face is found again with it. The
    second pass wins when it lands on the first face (within one face size); a blouse or lit hair
    that had merged with the face then no longer moves its centre nor grows its size."""
    frames = np.asarray(frames)
    first = _detect(*candidate_masks(frames))
    if first is None or not relative:
        return first
    cr = face_cr_at(frames, first["x"], first["y"], max(1.0, first["size"] / 4))
    if cr is None:
        return first
    second = _detect(*candidate_masks(frames, face_cr=cr))
    if second is None or math.hypot(second["x"] - first["x"], second["y"] - first["y"]) > first["size"]:
        return first
    return {**second, "skinCr": round(cr, 1)}


def _detect(masks: np.ndarray, static: bool) -> dict | None:
    n = len(masks)
    if static and n >= 3:
        # On a tripod the head barely moves while hands come and go (a hand at the chin merges
        # with the face in single frames: Cygana, AtomX). Keep what is skin in most frames.
        # 2/3 of the frames: a hand resting at the chin for half the take is dropped (Cygana).
        persistent = masks.mean(0) >= PERSISTENT_FRACTION
        r = max(1, round(masks.shape[2] / 80))
        b = _best_blob(dilate(erode(persistent, r), r))
        if b is not None:
            x, yy, size = b
            h, w = masks.shape[1:]
            r = max(1.0, size / 2)
            ys, xs = np.ogrid[:h, :w]
            disk = (xs - x) ** 2 + (ys - yy) ** 2 <= r * r
            conf = float(np.mean([m[disk].mean() for m in masks]))
            return {"x": x, "y": yy, "size": size, "confidence": round(conf, 2), "frames": n, "staticCamera": True}
    hits = []
    for m in masks:
        b = _best_blob(m)
        if b is not None:
            hits.append(b)
    if len(hits) < max(2, math.ceil(n / 3)) if n >= 3 else not hits:
        return None
    a = np.array(hits)
    x, yy, size = (float(v) for v in np.median(a, 0))
    spread = float(np.median(np.abs(a[:, 0] - x) + np.abs(a[:, 1] - yy))) / max(size, 1.0)
    conf = (len(hits) / n) * max(0.0, 1.0 - spread)
    return {"x": x, "y": yy, "size": size, "confidence": round(conf, 2), "frames": len(hits), "staticCamera": bool(static)}


# ---------------------------------------------------------------- optional real detector (OpenCV Haar)

_detector = None            # None: not tried yet; False: unavailable; (cv2 module, CascadeClassifier)


def reset_detector() -> None:
    """Forget the cached detector (tests, or after installing OpenCV in a running session)."""
    global _detector
    _detector = None


def detector_mode() -> str:
    mode = (os.environ.get(DETECTOR_ENV) or "auto").strip().lower()
    if mode not in ("auto", "skin", "haar"):
        raise ValueError(f"{DETECTOR_ENV} must be auto, skin or haar (got {mode!r})")
    return mode


def _load_detector():
    mode = detector_mode()
    if mode == "skin":
        return False
    why = None
    try:
        import cv2                                    # optional: opencv-python-headless
        path = Path(cv2.data.haarcascades) / HAAR_CASCADE
        clf = cv2.CascadeClassifier(str(path))
        if clf.empty():
            why = f"o OpenCV não carregou {path}"
    except Exception as e:                            # ImportError, a DLL that does not load, no cv2.data
        why = f"OpenCV indisponível ({type(e).__name__}: {e})"
    if why is None:
        return cv2, clf
    if mode == "haar":
        raise RuntimeError(f"{DETECTOR_ENV}=haar, mas {why}")
    media_tools.log(f"! detector de rosto: {why}; usando a heurística de pele (falha com braço, madeira e luz âmbar). "
                    "Para o detector: .venv\\Scripts\\python.exe -m pip install opencv-python-headless")
    return False


def face_detector():
    """(cv2, CascadeClassifier) of the frontal-face Haar cascade when OpenCV imports, else None.
    Tried once per process: the warning about the missing detector is printed once."""
    global _detector
    if _detector is None:
        _detector = _load_detector()
    return _detector or None


def detect_faces(rgb: np.ndarray) -> list[tuple[float, float, float, float]]:
    """Frontal faces (x0, y0, x1, y1) in pixels of one RGB frame (H, W, 3), largest first; [] when
    there is no detector. The cascade box spans about eyebrows to chin, cheek to cheek."""
    det = face_detector()
    if det is None:
        return []
    cv2, clf = det
    y, _, _ = ycbcr(np.asarray(rgb))
    gray = np.clip(y + 0.5, 0, 255).astype(np.uint8)
    if hasattr(cv2, "equalizeHist"):
        gray = cv2.equalizeHist(gray)
    side = max(20, int(round(HAAR_MIN_FACE * gray.shape[1])))
    found = clf.detectMultiScale(gray, scaleFactor=HAAR_SCALE, minNeighbors=HAAR_NEIGHBOURS, minSize=(side, side))
    boxes = [(float(x), float(yy), float(x + w), float(yy + h)) for x, yy, w, h in (np.asarray(found).reshape(-1, 4)
                                                                                    if len(found) else [])]
    return sorted(boxes, key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))


def haar_face(frames: np.ndarray) -> dict | None:
    """``detect_face`` with the cascade: the largest face of each frame, the median of those that
    agree (within one face size of the median), same keys as detect_face plus ``detector``."""
    frames = np.asarray(frames)
    if frames.ndim != 4 or frames.shape[-1] != 3 or len(frames) == 0:
        raise ValueError("frames must be (N, H, W, 3)")
    n = len(frames)
    hits = []
    for f in frames:
        b = detect_faces(f)
        if b:
            x0, y0, x1, y1 = b[0]
            hits.append(((x0 + x1) / 2, (y0 + y1) / 2, y1 - y0))
    if not hits:
        return None
    a = np.array(hits)
    mx, my, ms = np.median(a, 0)
    a = a[np.hypot(a[:, 0] - mx, a[:, 1] - my) <= ms]
    if len(a) < (max(2, math.ceil(n / 3)) if n >= 3 else 1):
        return None
    x, yy, size = (float(v) for v in np.median(a, 0))
    lum, _, _ = ycbcr(frames)
    static = n >= 3 and float(np.median(lum.std(0))) < STATIC_CAMERA_STD
    return {"x": x, "y": yy, "size": size, "confidence": round(len(a) / n, 2), "frames": int(len(a)),
            "staticCamera": bool(static), "detector": "haar"}


def _halve(frames: np.ndarray, k: int) -> np.ndarray:
    """Box-downscale (N, H, W, 3) by an integer factor (cropping the remainder)."""
    if k <= 1:
        return frames
    n, h, w, c = frames.shape
    f = frames[:, :h - h % k, :w - w % k].astype(np.float32)
    return f.reshape(n, h // k, k, w // k, k, c).mean((2, 4)).round().astype(np.uint8)


def locate_face(frames: np.ndarray) -> dict | None:
    """One burst: the cascade when available, else (or when it finds nothing) the skin heuristic,
    run at DETECT_WIDTH (frames wider than that are box-downscaled first). Analysis pixels of
    ``frames``; ``detector`` says which one answered."""
    frames = np.asarray(frames)
    if face_detector() is not None:
        d = haar_face(frames)
        if d is not None:
            return d
    k = max(1, frames.shape[2] // DETECT_WIDTH) if frames.ndim == 4 else 1
    d = detect_face(_halve(frames, k))
    if d is None:
        return None
    return {**d, "x": d["x"] * k, "y": d["y"] * k, "size": d["size"] * k, "detector": "skin"}


# ---------------------------------------------------------------- FFmpeg side

def last_frame_time(source: str) -> float | None:
    """Latest seek time that still decodes a frame (None when ffprobe does not report the video
    duration and rate). takes.py samples up to t1 + 2 s, past the end of a short raw (Cygana
    07/12: a 13.23 s file sampled at 13.28 s, «ffmpeg returned 0 bytes»).

    The last frame starts at duration - 1/fps, but a seek decodes the first frame at or after
    its time and grab_frame_samples rounds it to the millisecond: 0.96667 s became 0.967 s and
    decoded nothing on a 1 s file at 30 fps. Half a frame earlier still lands on the last frame."""
    info = media_tools.ffprobe_json(source)
    v = next((st for st in info.get("streams", []) if st.get("codec_type") == "video"), None)
    if v is None:
        return None
    try:
        # the video stream's own duration first: the container's can include a longer audio track
        dur = float(v.get("duration") or (info.get("format") or {}).get("duration") or 0.0)
    except (TypeError, ValueError):
        return None
    fps = media_tools._rate(v.get("avg_frame_rate")) or media_tools._rate(v.get("r_frame_rate"))
    if not (dur > 0 and fps and fps > 0 and math.isfinite(dur)):
        return None
    return max(0.0, dur - 1.5 / fps)


def grab_frame_samples(source: str, times: list[float], width: int = DETECT_WIDTH,
                       last: float | None = None) -> list[np.ndarray | None]:
    """RGB frames at ``times`` (decoded with rotation, tone-mapped when HDR so skin has skin
    colours), scaled to ``width``. One fast seek per frame: cheaper than decoding a long take.
    Times are clamped to ``last`` (default: last_frame_time); a seek where FFmpeg still decodes
    nothing (0 bytes, exit 0: a variable-rate file whose last frame is earlier than its duration
    says) is a missing sample, None, instead of an error."""
    fw, fh, hdr = probe_frame(source)
    h = int(round(width * fh / fw / 2) * 2)
    chain = media_tools.to_sdr(hdr) + [f"scale={width}:{h}:flags=area", "format=rgb24"]
    if last is None:
        last = last_frame_time(source)

    def one(t: float) -> np.ndarray | None:
        t = max(0.0, t if last is None else min(t, last))
        r = _run_bytes(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", source, "-frames:v", "1",
                        "-vf", ",".join(chain), "-f", "rawvideo", "-"])
        if not r:
            return None
        if len(r) != width * h * 3:   # untrusted process output: never reshape a short read
            raise RuntimeError(f"ffmpeg returned {len(r)} bytes for a {width}x{h} frame at {t:.2f} s")
        return np.frombuffer(r, np.uint8).reshape(h, width, 3)

    # each seek decodes from the previous key frame (~1 s of HEVC); a few in parallel
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(one, times))


def grab_frames(source: str, times: list[float], width: int = DETECT_WIDTH) -> np.ndarray:
    """grab_frame_samples stacked, without the missing samples; an error only when none decoded."""
    got = [f for f in grab_frame_samples(source, times, width) if f is not None]
    if not got:
        raise RuntimeError(f"ffmpeg decoded no frame of {source} at {', '.join(f'{t:.2f}' for t in times)} s")
    return np.stack(got)


def _run_bytes(cmd: list[str]) -> bytes:
    """media_tools.run decodes text; raw frames need the bytes."""
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"command failed ({r.returncode}): {' '.join(cmd[:6])} ...\n"
                           f"{r.stderr.decode('utf-8', 'replace')[-2000:]}")
    return r.stdout


def burst_times(t0: float, t1: float, bursts: int = 3, n: int = BURST_FRAMES, step: float = BURST_STEP) -> list[list[float]]:
    """Sampling plan for auto_face: lists of frame times, one list per burst.

    detect_face needs frames close in time: its "person" mask is what moves between them and its
    face is the skin present in 2/3 of them. Frames 6 s apart (9 over 55 s of AtomX) catch the
    presenter in different poses, the face no longer persists, and the skin-coloured wall enclosed
    by the moving arms wins (it found the knees). So a long window is sampled as ``bursts`` short
    bursts of ``n`` frames ``step`` s apart, and a short window as one burst spread over it."""
    if t1 <= t0:
        raise ValueError("auto face window must have end > start")
    span = (n - 1) * step
    if t1 - t0 <= 2 * span or bursts <= 1:
        return [[t0 + (t1 - t0) * (i + 0.5) / SHORT_FRAMES for i in range(SHORT_FRAMES)]]
    out = []
    for b in range(bursts):
        c = t0 + (t1 - t0) * (b + 0.5) / bursts
        c = min(max(c, t0 + span / 2), t1 - span / 2)
        out.append([c - span / 2 + i * step for i in range(n)])
    return out


def combine_bursts(hits: list[dict], bursts: int) -> dict | None:
    """Median position/size of the bursts that found a face; confidence also counts the misses."""
    if not hits:
        return None
    x, y, size = (float(np.median([h[k] for h in hits])) for k in ("x", "y", "size"))
    conf = float(np.mean([h["confidence"] for h in hits])) * len(hits) / bursts
    out = {"x": x, "y": y, "size": size, "confidence": round(conf, 2), "bursts": f"{len(hits)}/{bursts}",
           "staticCamera": all(h["staticCamera"] for h in hits)}
    used = sorted({h["detector"] for h in hits if h.get("detector")})
    if used:
        out["detector"] = "+".join(used)
    return out


def auto_face(source: str, t0: float, t1: float, bursts: int = 3) -> dict | None:
    """``locate_face`` (the Haar cascade when OpenCV is installed, else the skin heuristic
    ``detect_face``) on short bursts of frames in [t0, t1] (``burst_times``), mapped back to raw
    pixels; the median of the bursts that found a face."""
    fw, fh, _ = probe_frame(source)
    # the window can run past the end of a short raw (takes.py samples t1 + 2 s): sample up to
    # the last frame instead of holding it, so a burst is not padded with copies of one frame
    last = last_frame_time(source)
    if last is not None:
        t1 = min(t1, last)
        if t1 <= t0:
            return None
    plan = burst_times(t0, t1, bursts)
    width = HAAR_WIDTH if face_detector() is not None else DETECT_WIDTH
    samples = grab_frame_samples(source, [t for b in plan for t in b], width, last=last)
    hits, i, width = [], 0, None
    for b in plan:
        got = [f for f in samples[i:i + len(b)] if f is not None]
        i += len(b)
        if not got:
            continue
        width = got[0].shape[1]
        d = locate_face(np.stack(got))
        if d is not None:
            hits.append(d)
    d = combine_bursts(hits, len(plan))
    if d is None:
        return None
    k = fw / width
    return {"x": round(d["x"] * k, 1), "y": round(d["y"] * k, 1), "size": round(d["size"] * k, 1), "method": "auto",
            "confidence": d["confidence"], "bursts": d["bursts"], "staticCamera": d["staticCamera"],
            "detector": d.get("detector", "skin")}


def auto_face_track(source: str, t0: float, t1: float, block: float = FACE_BLOCK, bursts: int = 2) -> list[dict]:
    """``auto_face`` per block of ~``block`` seconds: ``[{start, end, x, y, size, ...}]``.

    One position for a whole raw take is not enough: in AtomX IMG_0013 the presenter sits further
    right at 212 s than at 14 s, and the median over 14-217 s cut his face in half in the late
    strip. A block where detection fails borrows the nearest block that worked (``filledFrom``);
    with no block found the track is empty."""
    if t1 <= t0:
        raise ValueError("face track window must have end > start")
    nb = max(1, int(round((t1 - t0) / block)))
    edges = [t0 + (t1 - t0) * i / nb for i in range(nb + 1)]
    track = []
    for a, b in zip(edges[:-1], edges[1:]):
        d = auto_face(source, a, b, bursts)
        track.append({"start": round(a, 2), "end": round(b, 2), **(d or {"x": None, "y": None, "method": "none"})})
    return fill_track(track)


def fill_track(track: list[dict]) -> list[dict]:
    found = [k for k in track if k.get("x") is not None]
    if not found:
        return []
    for k in track:
        if k.get("x") is None:
            mid = (k["start"] + k["end"]) / 2
            near = min(found, key=lambda f: abs((f["start"] + f["end"]) / 2 - mid))
            k.update({f: near[f] for f in ("x", "y", "size", "confidence", "bursts", "staticCamera", "detector") if f in near})
            k["method"] = near.get("method", "auto")
            k["filledFrom"] = near["start"]
    return track


def face_at(track: list[dict], start: float, end: float) -> dict | None:
    """The track entry overlapping [start, end] the most (nearest one when none overlaps)."""
    if not track:
        return None
    best = max(track, key=lambda k: min(k["end"], end) - max(k["start"], start))
    if min(best["end"], end) - max(best["start"], start) > 0:
        return best
    mid = (start + end) / 2
    return min(track, key=lambda k: abs((k["start"] + k["end"]) / 2 - mid))


def resolve_face(source: str, face: str | None = None, edit: str | None = None, window: tuple[float, float] | None = None,
                 auto: bool = True, measure_size: bool = False, take: str | None = None) -> dict:
    """Precedence: manual > edit > auto > none. Always returns a dict with ``method``.

    ``manual``/``edit`` give a centre but no size. With ``measure_size`` the heuristic also runs
    and lends its ``size`` only when its centre lands on the given face (within 0.6 face sizes);
    the position itself is never replaced by the heuristic."""
    fw, fh, _ = probe_frame(source)
    if face:
        x, y = parse_face(face)
        check_inside(x, y, fw, fh, "--face")
        out = {"x": x, "y": y, "method": "manual"}
    elif edit:
        out = face_from_edit(edit, source, take, window)
    else:
        if auto and window is not None:
            d = auto_face(source, *window)
            if d is not None:
                return d
        return {"x": None, "y": None, "method": "none"}
    if measure_size and window is not None:
        d = auto_face(source, *window)
        if d is not None and math.hypot(d["x"] - out["x"], d["y"] - out["y"]) <= 0.6 * d["size"]:
            out["size"] = d["size"]
            out["sizeDetector"] = d["detector"]      # who measured the size; the position is the user's
    return out


def detector_summary(takes: list[dict]) -> dict:
    """Who found the face of each take of a caption × face report (capface.check): ``available``
    (``haar`` or ``skin``: what this machine has) and the take ids per answer: ``haar``, ``edit``
    (frame.face plus the skin around it), ``skin`` (the colour heuristic alone) and ``none``. A review
    that says "no caption over the face" is worth as much as the detector behind it."""
    names = {"detector": "haar", "edit": "edit", "auto": "skin", None: "none"}
    out = {"available": "haar" if face_detector() is not None else "skin", "haar": [], "edit": [], "skin": [], "none": []}
    for t in takes:
        out[names.get(t.get("method"), "none")].append(t["take"])
    return out


def strip_box(fx: float, fy: float, frame_w: int, frame_h: int, fraction: float | None = None,
              face_size: float | None = None) -> tuple[int, int, int]:
    """Square crop (x, y, side) centred on the face and clamped inside the frame. Replaces the
    fixed ``crop=iw*0.5:ih*0.2:iw*0.25:ih*0.3`` that cut the face of a seated presenter (Cygana)
    and left it tiny in a wide shot (AtomX).

    Side: ``fraction`` x frame height when given; otherwise 2.2 face heights when the face size is
    known (wide shots get a tighter crop), clamped to 0.1-0.4 H; otherwise 0.2 H."""
    if fraction is None:
        if face_size:
            fraction = min(0.4, max(0.1, 2.2 * float(face_size) / frame_h))
        else:
            fraction = STRIP_FRACTION
    if not (0 < fraction <= 1):
        raise ValueError("strip fraction must be in (0, 1]")
    side = int(round(frame_h * fraction / 2) * 2)
    side = max(16, min(side, frame_w - frame_w % 2, frame_h - frame_h % 2))
    x = int(round(fx - side / 2))
    y = int(round(fy - side / 2))
    x = min(max(0, x), frame_w - side)
    y = min(max(0, y), frame_h - side)
    return x, y, side


def strip_filter(box: tuple[int, int, int], n: int, fps: float = 4.0, tile: int = STRIP_TILE, cols: int = STRIP_COLS,
                 hdr: bool = False) -> str:
    """FFmpeg filter for a gaze strip: ``n`` face crops at ``fps``, ``cols`` per row."""
    if n < 1:
        raise ValueError("a strip needs at least one frame")
    x, y, side = box
    c = max(1, min(cols, n))
    rows = math.ceil(n / c)
    # crop first: tone-mapping a 384 px square is far cheaper than a whole 1080x1920 frame
    chain = [f"fps={fps:g}", f"crop={side}:{side}:{x}:{y}"]
    chain += media_tools.to_sdr(hdr) + [f"scale={tile}:{tile}:flags=lanczos", f"tile={c}x{rows}"]
    return ",".join(chain)


def write_strip(source: str, t0: float, t1: float, box: tuple[int, int, int], out: Path, fps: float = 4.0,
                hdr: bool = False, tile: int = STRIP_TILE, cols: int = STRIP_COLS, max_frames: int = 40) -> Path:
    dur = max(1.0 / fps, t1 - t0)
    n = max(1, int(dur * fps))
    if n > max_frames:          # long phrases: keep the strip readable, sample sparser
        fps, n = max_frames / dur, max_frames
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, t0):.3f}", "-t", f"{dur:.3f}", "-i", source,
                     "-vf", strip_filter(box, n, fps, tile, cols, hdr), "-frames:v", "1", str(out)])
    return out


# ---------------------------------------------------------------- mouth motion

def mouth_box(size: float) -> tuple[float, float, float, float]:
    """Mouth box (dx0, dy0, dx1, dy1) relative to the face centre, in px.

    The centre of the skin blob sits near the nose; the mouth and jaw are 0.1-0.5 face heights
    below it. An "upper face" reference box (mouth minus forehead, to cancel nodding) was tried
    and dropped: bangs and eye blinks move more than the forehead skin, and on Cygana 8-42 s the
    difference separated presenter from dictation words worse (AUC 0.62) than the mouth alone
    (AUC 1.00 smoothed)."""
    s = float(size)
    return -0.3 * s, 0.1 * s, 0.3 * s, 0.5 * s


def motion_series(gray: np.ndarray, box) -> np.ndarray:
    """Mean absolute frame difference inside ``box`` (analysis pixels) for each frame of the
    (N, H, W) ``gray`` stack; the first frame repeats the second."""
    g = gray.astype(np.float32)
    if len(g) < 2:
        return np.zeros(len(g), np.float32)
    d = np.abs(np.diff(g, axis=0))
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    sub = d[:, max(0, y0):max(0, y1), max(0, x0):max(0, x1)]
    m = sub.mean(axis=(1, 2)) if sub.size else np.zeros(len(d), np.float32)
    return np.concatenate([m[:1], m])


def smooth(v: np.ndarray, k: int) -> np.ndarray:
    """Centred moving average over ``k`` frames (edges use the available frames)."""
    v = np.asarray(v, dtype=np.float64)
    if k <= 1 or len(v) == 0:
        return v
    num = np.convolve(v, np.ones(k), mode="same")
    den = np.convolve(np.ones(len(v)), np.ones(k), mode="same")
    return num / den


def relative_motion(raw: np.ndarray, fps: float) -> tuple[np.ndarray, float]:
    """Smooth the raw mouth motion over ~1/3 s (a word is 2-6 frames, and lips hold still
    between syllables) and divide by the window's quiet level (25th percentile), so 1.0 means
    "as still as usual" whatever the lighting or crop size. Needs listening/silent moments in the
    window: over a few seconds of continuous speech the baseline is speech itself and the ratio
    stays near 1 for everything."""
    sm = smooth(raw, max(1, int(round(fps / 3))))
    base = max(0.05, float(np.percentile(sm, 25))) if len(sm) else 1.0
    return sm / base, base


def mouth_motion(source: str, t0: float, t1: float, face: dict, frame_h: int, fps: float = 15.0, px: int = 96) -> dict:
    """Decode [t0, t1] as grey crops around the face and measure mouth motion per frame:
    ``{"t": [...], "raw": [...] (luma units), "signal": [...] (relative, see relative_motion),
    "baseline": float}``.

    Evidence only, never a label: a still mouth while a voice speaks suggests that voice is off
    camera, but a hand at the mouth, a moving camera or a wrong face position break it."""
    size = float(face.get("size") or DEFAULT_FACE_SIZE * frame_h)
    side = int(round(2.0 * size / 2) * 2)
    fw, fh, _ = probe_frame(source)
    side = min(side, fw - fw % 2, fh - fh % 2)
    x = int(min(max(0, round(face["x"] - side / 2)), fw - side))
    y = int(min(max(0, round(face["y"] - side / 2)), fh - side))
    dur = t1 - t0
    raw = _run_bytes(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t0):.3f}", "-t", f"{dur:.3f}", "-i", source, "-vf",
                      f"fps={fps:g},crop={side}:{side}:{x}:{y},scale={px}:{px}:flags=area,format=gray", "-f", "rawvideo", "-"])
    n = len(raw) // (px * px)
    gray = np.frombuffer(raw[:n * px * px], np.uint8).reshape(n, px, px)
    k = px / side                                     # raw px -> analysis px
    cx, cy = (face["x"] - x) * k, (face["y"] - y) * k
    b = mouth_box(size * k)
    m = motion_series(gray, (cx + b[0], cy + b[1], cx + b[2], cy + b[3]))
    rel, base = relative_motion(m, fps)
    t = t0 + np.arange(n) / fps
    return {"t": t.tolist(), "raw": m.tolist(), "signal": rel.tolist(), "baseline": base}


def span_mean(series: dict, start: float, end: float, key: str = "signal") -> float | None:
    t = np.asarray(series["t"])
    v = np.asarray(series[key])
    sel = (t >= start) & (t <= end)
    if not sel.any():
        if not len(t):
            return None
        sel = np.abs(t - (start + end) / 2) == np.abs(t - (start + end) / 2).min()
    return float(v[sel].mean())


# ---------------------------------------------------------------- preview / CLI

def write_preview(source: str, t: float, face: dict, out: Path, width: int = 540) -> Path:
    """One frame with the face box and the gaze-strip box drawn (green / yellow) for checking."""
    fw, fh, _ = probe_frame(source)
    img = grab_frames(source, [t], width)[0].copy()
    k = width / fw
    if face.get("x") is not None:
        bx, by, side = strip_box(face["x"], face["y"], fw, fh, face_size=face.get("size"))
        _rect(img, bx * k, by * k, (bx + side) * k, (by + side) * k, (255, 220, 0))
        s = float(face.get("size") or DEFAULT_FACE_SIZE * fh) * k
        _rect(img, face["x"] * k - s / 2, face["y"] * k - s / 2, face["x"] * k + s / 2, face["y"] * k + s / 2, (0, 255, 0))
    h = img.shape[0]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{h}", "-i", "-",
                    str(out)], input=img.tobytes(), check=True)
    return out


def _rect(img, x0, y0, x1, y1, color, t: int = 2):
    h, w = img.shape[:2]
    x0, x1 = int(max(0, min(w - 1, x0))), int(max(0, min(w - 1, x1)))
    y0, y1 = int(max(0, min(h - 1, y0))), int(max(0, min(h - 1, y1)))
    img[y0:y0 + t, x0:x1] = color
    img[max(0, y1 - t):y1, x0:x1] = color
    img[y0:y1, x0:x0 + t] = color
    img[y0:y1, max(0, x1 - t):x1] = color


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source", help="raw video")
    ap.add_argument("--start", type=float, default=None, help="first second analysed (default: start of the video)")
    ap.add_argument("--end", type=float, default=None, help="last second analysed (default: end of the video)")
    ap.add_argument("--face", default=None, help="x,y in the decoded (rotated) raw frame")
    ap.add_argument("--edit", default=None, help="edit.json whose frame.face is converted to the raw frame")
    ap.add_argument("--take", default=None, help="with --edit: use this take's frame (v2 frames can differ per take)")
    ap.add_argument("--preview", default=None, help="PNG with the face and strip boxes drawn")
    args = ap.parse_args()
    fw, fh, _ = probe_frame(args.source)
    dur = float(media_tools.ffprobe_json(args.source)["format"]["duration"])
    t0 = args.start if args.start is not None else 0.0
    t1 = args.end if args.end is not None else dur
    face = resolve_face(args.source, args.face, args.edit, (t0, t1), take=args.take)
    media_tools.log(json.dumps({"frame": [fw, fh], **face}, ensure_ascii=False))
    if args.preview:
        write_preview(args.source, (t0 + t1) / 2, face, Path(args.preview))
        media_tools.log(f"preview: {args.preview}")


if __name__ == "__main__":
    main()
