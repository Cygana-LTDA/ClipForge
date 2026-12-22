"""Where the recorded person stands, frame by frame, so the shadow of the room starts at her soles
(docs/index.html#cenario-3d-sombra-contato). Used only with `cast[].contactShadow` on.

placement.layer_plane puts her shadow plane on the floor mark. In a real recording she sways and steps
back: the soles leave the row of the mark (36 px in the first one measured, N4, 21/12/2026), the shadow
stays on it, with a straight edge, and she floats. Moving the PERSON would make her tremble and still
leave half of the difference, so she never moves: the plane does. The row of the soles gives the depth of
the floor there, and a plane parallel to the image at that depth still projects on the same layer
rectangle, because it is the plane of the mark scaled from the camera (`eye`).

- One value per frame, smoothed over about a second: the shadow follows a step, not the noise of the
  matte. While the sole is not reliable (missing, a jump, a shoe the matte lost) the last good value
  holds, and the caller is told which frames.
- The sheet is not flat (PROFILE): the lowest row of a shoe is its toe, and the leg stands behind it. A flat
  plane under a ceiling light draws its own floor line; the body a little in front of the legs hides it.
- No guess: with the soles missing in most of the take, or too far from the mark, follow() returns the
  reason and the shadow stays on the mark, as without contactShadow.
"""
from __future__ import annotations

import numpy as np

from . import adlink, composite, media, placement
from .footage import Footage

MEASURE_W = 540                 # width the alpha is decoded at: one row is about 1 px of the output
BATCH = 48                      # frames decoded at a time (memory)
MEDIAN, SIGMA = 9, 5.0          # frames: rolling median, then a gaussian; no kink, no tremor
# Shares of the body height. Her soles moved at most 5 px a frame in that recording (0.6%); a shoe the matte
# loses moves them tens of px at once. A sole farther than SLACK from the last good one is followed only when
# it rests (STILL frames within SLACK) inside SLACK + RATE * (frames since then): a short loss and a jump
# never are, and a real change of the standing foot is, a few frames later.
SLACK, RATE, STILL = 0.008, 0.003, 4
MIN_SHARE = 0.6                 # of the take with a reliable sole
MAX_FROM_MARK_M = 0.40          # farther than this the layer was not fitted, or she left the mark
AIRBORNE = 0.90                 # (sole - horizon) / height under this share of the take's median: feet in the air
MIN_HELD = 3                    # frames held in a row worth a warning
# A sole that came up on the image and was only accepted after this many held frames rose by a shoe or more (SLACK +
# RATE * 15 = 5% of the body): a wide step, or a shoe the matte lost for good. Rows alone cannot tell which: warn.
LOST_SHOE = 15
# [height above the floor, distance behind the toes] in metres, measured by eye on the N4 of 21/12/2026
PROFILE = ((0.0, 0.12), (0.45, 0.12), (0.85, 0.03))

STAYS = "a sombra da sala fica na marca, sem seguir os pés: "
_MEMO: dict = {}


def _soles(f: Footage) -> tuple[np.ndarray, np.ndarray]:
    """(sole row, height) of every frame of the take in output pixels; nan without feet. The height is nan
    where the recording cuts the head, which says nothing about a jump."""
    key = (str(f.pha), f.pha.stat().st_mtime_ns, f.base, f.pad, f.lead, f.frames, f.size, f.shown, f.y, f.alpha)
    if key in _MEMO:                                    # the hash, the render input and the boards ask for it
        return _MEMO[key]
    w = min(MEASURE_W, f.size[0])
    h = max(2, int(round(f.size[1] * w / f.size[0])))
    find = adlink.contact_shadow().find_feet
    index = [f.index(k) for k in range(f.frames)]
    unique = sorted(set(index))
    got = {}
    for i in range(0, len(unique), BATCH):
        for n, a in media.decode_indices(f.pha, unique[i:i + BATCH], (w, h), "gray").items():
            a = composite.levels(a, f.alpha)
            feet = find(a, h)
            cut = bool((a[0] > 0.5).sum() >= 3)
            got[n] = (np.nan, np.nan) if feet is None else (feet.sole, np.nan if cut else feet.height)
    rows = np.array([got[n] for n in index], float) * f.shown[1] / h
    _MEMO[key] = f.y + rows[:, 0], rows[:, 1]
    return _MEMO[key]


def _hold(rows: np.ndarray, good: np.ndarray, body: float) -> tuple[np.ndarray, np.ndarray, list[int]]:
    """(rows with the last good value where the sole is not reliable, which frames were held, frames where a sole a
    shoe higher was accepted: LOST_SHOE)."""
    out, held, risen = rows.copy(), np.ones(len(rows), bool), []
    last, since = float(np.median(rows[good][:MEDIAN])), 1
    for k in range(len(rows)):
        off, recent = abs(rows[k] - last), rows[max(0, k - STILL + 1):k + 1]
        rests = len(recent) == STILL and good[k - STILL + 1:k + 1].all() and np.ptp(recent) <= body * SLACK
        if good[k] and (off <= body * SLACK or rests and off <= body * (SLACK + RATE * since)):
            if since > LOST_SHOE and last - rows[k] > body * (SLACK + RATE * LOST_SHOE):
                risen.append(k)
            last, since, held[k] = float(rows[k]), 1, False
        else:
            out[k], since = last, since + 1
    return out, held, risen


def _smooth(v: np.ndarray) -> np.ndarray:
    half = MEDIAN // 2
    p = np.pad(v, half, mode="edge")
    v = np.array([np.median(p[i:i + MEDIAN]) for i in range(len(v))])
    reach = int(3 * SIGMA)
    g = np.exp(-np.arange(-reach, reach + 1) ** 2 / (2 * SIGMA ** 2))
    return np.convolve(np.pad(v, reach, mode="edge"), g / g.sum(), "valid")


def _runs(mask: np.ndarray) -> str:
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return ", ".join(f"{a}-{b - 1}" for a, b in zip(edges[::2], edges[1::2]) if b - a >= MIN_HELD)


def _floor_depth(cam, rows: np.ndarray, floor_y: float) -> np.ndarray:
    """Depth along the view axis of the floor seen at output rows; inf at or above the horizon."""
    fwd, up, _ = placement._basis(cam.tilt_deg)
    f = placement.focal_px(cam.focal_mm, placement.OUT_W, placement.OUT_H)
    down = -(fwd[1] - (rows - placement.OUT_H / 2) / f * up[1])
    with np.errstate(divide="ignore"):
        return np.where(down > 1e-6, (cam.position[1] - floor_y) / np.maximum(down, 1e-6), np.inf)


def start_rows(followed: dict, camera: dict, mark) -> np.ndarray:
    """Output row of the soles the shadow follows at each frame (checks/feet.py compares it with the matte)."""
    cam = placement.static_camera(camera)
    fwd, up, _ = placement._basis(cam.tilt_deg)
    focal = placement.focal_px(cam.focal_mm, placement.OUT_W, placement.OUT_H)
    depth = np.array(followed["scale"]) * placement.depth_of(cam, mark)
    return placement.OUT_H / 2 + focal * ((cam.position[1] - float(mark[1])) / depth + fwd[1]) / up[1]


def follow(f: Footage, camera: dict, mark, soles=None) -> tuple[dict | None, str | None]:
    """({"eye", "rows": [[t, scale], ...], "scale": [per frame]}, warning or None), or (None, why the shadow
    stays on the mark). The builder's vertex at the fraction t of the layer's height is eye + (corner - eye) *
    scale of the row * scale of the frame (scene3d/builder/person.py)."""
    rows, height = soles if soles is not None else _soles(f)
    cam = placement.static_camera(camera)
    good = ~np.isnan(rows)
    if good.mean() < MIN_SHARE:
        return None, STAYS + f"os pés só aparecem em {good.mean():.0%} do take"
    d0 = placement.depth_of(cam, mark)
    fwd, up, _ = placement._basis(cam.tilt_deg)
    focal = placement.focal_px(cam.focal_mm, placement.OUT_W, placement.OUT_H)
    horizon = placement.OUT_H / 2 + focal * fwd[1] / up[1]
    ratio = (rows - horizon) / height
    if (~np.isnan(ratio)).any():
        # stepping back shrinks the body and lifts the sole together; in a jump only the sole rises
        with np.errstate(invalid="ignore"):
            good &= ~(ratio < AIRBORNE * np.nanmedian(ratio))
    if good.mean() < MIN_SHARE:
        return None, STAYS + "os pés ficam fora do chão em boa parte do take"
    body = np.nanmedian(height) if (~np.isnan(height)).any() else placement.figure(camera, mark, 1.75)["pixelHeight"]
    kept, held, risen = _hold(rows, good, float(body))
    depth = _floor_depth(cam, _smooth(kept), float(mark[1]))
    far = float(np.max(np.abs(depth - d0)))
    if not far <= MAX_FROM_MARK_M:
        return None, STAYS + (f"a sola chega a {far:.2f} m da marca".replace(".", ",") if np.isfinite(far)
                              else "a sola fica acima do horizonte")
    notes = []
    if _runs(held):
        notes.append(f"sem sola confiável nos quadros {_runs(held)} do take: a sombra da sala segura o último valor bom")
    if risen:
        notes.append(f"a partir do quadro {', '.join(map(str, risen))} do take a sola aparece mais alta que um sapato e a "
                     "sombra da sala passa a seguir essa altura: confira se o recorte perdeu o sapato")
    d = float(np.median(depth))
    sole = float(np.median(rows[good]))
    sheet = {}
    for up_m, behind in PROFILE:
        t = (sole - up_m * focal / d - f.y) / f.shown[1]
        sheet[round(min(1.0, max(0.0, t)), 4)] = round((d + behind) / d, 5)
    points = sorted(sheet.items())
    if points[0][0] > 0:
        points.insert(0, (0.0, points[0][1]))
    if points[-1][0] < 1:
        points.append((1.0, points[-1][1]))
    return {"eye": [round(float(c), 6) for c in cam.position], "rows": [list(p) for p in points],
            "scale": [round(float(x) / d0, 5) for x in depth]}, "; ".join(notes) or None
