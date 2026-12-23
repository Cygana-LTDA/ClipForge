"""Contact shadow of a filmed person, computed from her matte: the short dark patch where the soles meet
the floor. A cut-out person laid over a room floats without it, because the room only has the shadow of
the plane she was projected on (docs/index.html#cenario-3d-pessoa).

Pure functions over numpy, no file and no FFmpeg, so the ad's plate (build.py) and the boards of the
Cenário 3D (scene3d/person/composite.py) draw the same shadow. An alpha is a float array (h, w) in 0..1,
in OUTPUT coordinates; the result is the opacity (h, w) in 0..1 of a black layer that goes over the room
and UNDER the person. Lengths follow the feet and the person's height, so any scale of the same frame
gives the same drawing.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

VERSION = 2                       # part of the plate's cache key: bump when the drawing changes
SOLID = 0.5                       # alpha from which a pixel is body, not the soft edge of the matte
SPECK = 0.002                     # share of the silhouette ignored at its top and bottom (matte noise)
FEET_BAND = 0.065                 # of the height: how far above the sole line the other foot can still stand
MIN_FOOT = 0.012                  # of the height: a narrower run at the floor is noise, not a foot
STRIP_BAND = 0.09                 # of the height: shoes and ankles, the part flattened into the strip
FLATTEN = 0.22                    # height of the flattened strip
SLANT = 0.03                      # of the height: how far up its own sole line a shoe still touches the floor
CONTACT = 0.011                   # of the height: how far below the sole the contact line fades
DEFAULTS = {"strength": 0.6, "direction": (0.0, 0.35)}


@dataclass(frozen=True)
class Foot:
    left: float                   # px, first column
    right: float                  # px, one past the last column
    sole: float                   # px, one past the lowest row


@dataclass(frozen=True)
class Feet:
    feet: tuple[Foot, ...]
    sole: float                   # px, the sole line of the person
    height: float                 # px, from the top of the silhouette to the sole line


def settings(value, where: str = "contactShadow") -> dict | None:
    """The `contactShadow` of a cast entry: absent or false = None (no shadow); true = the defaults; an
    object may set `strength` (0 to 1) and `direction` ([x, y] from -1 to 1: where the shadow stretches
    on the image, right and towards the camera; the opposite side of the light). Validated, never repaired."""
    if value is None or value is False:
        return None
    if value is True:
        return dict(DEFAULTS)

    def number(x, low, high) -> bool:
        return isinstance(x, (int, float)) and not isinstance(x, bool) and low <= x <= high

    if not isinstance(value, dict) or set(value) - set(DEFAULTS):
        raise ValueError(f"{where} deve ser true, false ou {{strength, direction}}")
    if "strength" in value and not number(value["strength"], 0, 1):
        raise ValueError(f"{where}.strength deve ser um número de 0 a 1")
    way = value.get("direction", DEFAULTS["direction"])
    if not isinstance(way, (list, tuple)) or len(way) != 2 or not all(number(x, -1, 1) for x in way):
        raise ValueError(f"{where}.direction deve ser [x, y], de -1 a 1")
    return {"strength": float(value.get("strength", DEFAULTS["strength"])), "direction": (float(way[0]), float(way[1]))}


def find_feet(alpha: np.ndarray, floor: int | None = None) -> Feet | None:
    """The feet on the floor, or None when there is nobody or the feet are out of the picture. `floor` is
    the first row below the visible part of the recording (default: the frame's bottom): a person
    who reaches it is cut there by the framing, and a cut leg casts no contact shadow."""
    solid = alpha > SOLID
    rows = solid.sum(axis=1)
    total = int(rows.sum())
    if total == 0:
        return None
    below = np.cumsum(rows[::-1])[::-1]                      # solid pixels from this row down
    kept = np.nonzero((below > total * SPECK) & (total - below + rows > total * SPECK))[0]
    top, sole = int(kept[0]), int(kept[-1]) + 1
    height = sole - top
    limit = min(alpha.shape[0], floor if floor is not None else alpha.shape[0])
    if height < 8 or sole >= limit - max(1, round(height * 0.004)):
        return None
    band = max(2, round(height * FEET_BAND))
    near = solid[max(0, sole - band):sole]
    columns = np.nonzero(near.any(axis=0))[0]
    if not len(columns):
        return None
    runs = np.split(columns, np.nonzero(np.diff(columns) > max(1, height * 0.006))[0] + 1)
    feet = []
    for run in runs:
        if len(run) < max(2, height * MIN_FOOT):
            continue
        lowest = np.nonzero(near[:, run[0]:run[-1] + 1].any(axis=1))[0][-1] + 1
        feet.append(Foot(float(run[0]), float(run[-1] + 1), float(sole - near.shape[0] + lowest)))
    return Feet(tuple(feet), float(sole), float(height)) if feet else None


def _blur(a: np.ndarray, radius: float, axis: int) -> np.ndarray:
    """Three box passes (close to a gaussian) along one axis; what is outside the frame is empty."""
    r = int(round(radius))
    if r < 1:
        return a
    n = a.shape[axis]
    for _ in range(3):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad), axis=axis, dtype=np.float64)
        a = ((np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis=axis) - np.take(c, range(n), axis=axis)) / (2 * r + 1)).astype(np.float32)
    return a


def _sole_line(alpha: np.ndarray, foot: Foot, height: float) -> tuple[int, np.ndarray, np.ndarray]:
    """(first column, lowest body row of each column of the foot, weight of each column). A shoe seen at an
    angle touches the floor along a slanted line, so the shadow follows this line and not one row; a
    column whose lowest row is far above the sole is the ankle or a raised heel, and weighs less."""
    x0, x1 = int(foot.left), int(foot.right)
    y0 = max(0, int(foot.sole) - max(2, round(height * FEET_BAND)))
    part = alpha[y0:int(foot.sole), x0:x1] > SOLID
    rows = part.shape[0]
    lowest = np.where(part.any(axis=0), rows - np.argmax(part[::-1], axis=0), 0)
    weight = np.exp(-(((rows - lowest) / max(1.0, height * SLANT)) ** 2)) * part.any(axis=0)
    soft = max(1.0, height * 0.004)
    line = _blur(lowest[None].astype(np.float32), soft, 1)[0] / np.maximum(_blur(np.ones((1, x1 - x0), np.float32), soft, 1)[0], 1e-6)
    return x0, y0 + line, weight.astype(np.float32)


def _under(alpha: np.ndarray, feet: Feet) -> np.ndarray:
    """The dark line where each sole meets the floor, strongest at the sole and gone a few centimetres below."""
    h, w = alpha.shape
    out = np.zeros((h, w), np.float32)
    reach = max(1.0, feet.height * CONTACT)
    yy = np.arange(h, dtype=np.float32)[:, None] + 0.5
    for foot in feet.feet:
        x0, line, weight = _sole_line(alpha, foot, feet.height)
        below = np.maximum(yy - line, 0) / reach
        above = np.maximum(line - yy, 0) / (2 * reach)            # under the shoe: hidden by the person
        patch = np.exp(-below ** 2 - above ** 2) * weight
        np.maximum(out[:, x0:x0 + patch.shape[1]], patch, out=out[:, x0:x0 + patch.shape[1]])
    return _blur(_blur(out, feet.height * 0.0025, 0), feet.height * 0.005, 1)


def _strip(alpha: np.ndarray, feet: Feet, direction: tuple[float, float]) -> np.ndarray:
    """Each shoe and its ankle flattened onto the floor at that foot's own sole and smeared away from the light."""
    h, w = alpha.shape
    out = np.zeros((h, w), np.float32)
    band = max(2, round(feet.height * STRIP_BAND))
    reach = feet.height * STRIP_BAND
    steps = max(1, int(np.ceil(reach * max(abs(direction[0]), abs(direction[1])))))
    for foot in feet.feet:
        sole, left, right = int(foot.sole), int(foot.left), int(foot.right)
        source = alpha[max(0, sole - band):sole, left:right]
        thin = max(1, round(len(source) * FLATTEN))
        flat = np.stack([part.mean(axis=0) for part in np.array_split(source, thin)])
        for s in range(steps + 1):
            fade = 1.0 - s / (steps + 1)
            dx, dy = round(direction[0] * reach * s / steps), round(direction[1] * reach * s / steps)
            y0, x0 = sole - thin // 2 + dy, left + dx
            ya, yb, xa, xb = max(0, y0), min(h, y0 + thin), max(0, x0), min(w, x0 + right - left)
            if ya < yb and xa < xb:
                piece = flat[ya - y0:yb - y0, xa - x0:xb - x0] * fade
                np.maximum(out[ya:yb, xa:xb], piece, out=out[ya:yb, xa:xb])
    soft = feet.height * 0.006
    return _blur(_blur(out, soft, 0), soft * 1.6, 1)


def shadow(alpha: np.ndarray, strength: float = DEFAULTS["strength"], direction: tuple[float, float] = DEFAULTS["direction"],
           floor: int | None = None) -> np.ndarray:
    """Opacity (h, w) in 0..1 of the contact shadow of `alpha`; zeros without feet on the floor."""
    alpha = np.asarray(alpha, np.float32)
    feet = find_feet(alpha, floor)
    if feet is None or strength <= 0:
        return np.zeros(alpha.shape, np.float32)
    return np.clip((1 - (1 - _under(alpha, feet)) * (1 - 0.6 * _strip(alpha, feet, direction))) * strength, 0, 1)
