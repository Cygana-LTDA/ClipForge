"""The person layer over a rendered room frame, and her alpha in output coordinates (numpy).

Used by the boards, the card test and the checks. It reproduces the geometry of the ad's plate
(layer_plan.LayerPlan: the matte frame scaled to `shown`, placed at (x, y), the `alpha` levels, alpha
over in straight alpha, and the contact shadow of `cast[].contactShadow` under her, from the same
contact_shadow.py) but NOT the ad's punch-in nor its sharpening; the grade and its vignette are a step
apart, over the finished frame (colour.py). So a board made here says «composição aproximada»; the ad's
own build (N6) is the reference.
"""
from __future__ import annotations

import numpy as np

from . import adlink, media
from .footage import Footage


def levels(a: np.ndarray, alpha) -> np.ndarray:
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
    return {k: (rgb[i], levels(pha[i], f.alpha)) for k, i in idx.items()}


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


def enlarged(img: np.ndarray, zoom: float) -> np.ndarray:
    """A frame-size (H, W[, C]) picture grown about its centre by `zoom` (>= 1), bilinear: the push-in's
    person (footage.Footage.zoom; the ad's plate does it with scene_move.py)."""
    out = img.astype(np.float32)
    for axis in (0, 1):
        n = out.shape[axis]
        at = np.clip((np.arange(n) + 0.5 - n / 2) / zoom + n / 2 - 0.5, 0, n - 1)
        lo = np.floor(at).astype(int)
        t = (at - lo).astype(np.float32).reshape([-1 if a == axis else 1 for a in range(out.ndim)])
        out = np.take(out, lo, axis) * (1 - t) + np.take(out, np.minimum(lo + 1, n - 1), axis) * t
    return out


def output_alpha(f: Footage, ks: list[int], out_size: tuple[int, int], still: bool = False) -> dict[int, np.ndarray]:
    """{k: alpha float (H, W)} of the person in an output frame of `out_size` (W, H). `still`: as the
    document's camera sees her, without the growth of a push-in."""
    W, H = out_size
    x, y, w, h = scaled_rect(f, W)
    idx = {k: f.index(k) for k in ks}
    pha = media.decode_indices(f.pha, list(idx.values()), (w, h), "gray")
    out = {}
    for k, i in idx.items():
        a = levels(pha[i], f.alpha)
        full = np.zeros((H, W), np.float32)
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x0 < x1 and y0 < y1:
            full[y0:y1, x0:x1] = a[y0 - y:y1 - y, x0 - x:x1 - x]
        out[k] = full if still or not f.zoom else enlarged(full, f.zoom[k])
    return out


def contact_of(scene, cf) -> dict | None:
    """The contact shadow settings of one cast entry (footage.CastFootage): None when the document does
    not ask for it, or in card mode, where the person is an object of the room and casts the real one."""
    if cf.mode != "layer":
        return None
    room = next(r for r in scene.rooms if r.id == cf.room)
    entry = next(p for p in room.data["cast"] if p["slot"] == cf.slot)
    return adlink.contact_shadow().settings(entry.get("contactShadow"))


def visible_floor(f: Footage, out_h: int) -> int:
    """First row below the visible part of the recording, on a frame `out_h` tall."""
    return min(out_h, int(round((f.y + f.shown[1]) * out_h / 1920.0)))


def _grow(a: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """Bilinear enlargement of a soft (h, w) mask to `size` (H, W)."""
    for axis, n in enumerate(size):
        m = a.shape[axis]
        at = np.clip((np.arange(n) + 0.5) * m / n - 0.5, 0, m - 1)
        lo = np.floor(at).astype(int)
        t = (at - lo).astype(np.float32)
        t = t[:, None] if axis == 0 else t[None, :]
        a = np.take(a, lo, axis) * (1 - t) + np.take(a, np.minimum(lo + 1, m - 1), axis) * t
    return a


def with_contact(base: np.ndarray, alpha: np.ndarray, x: int, y: int, contact: dict) -> np.ndarray:
    """The room frame darkened under the feet of the layer whose `alpha` goes at (x, y). Computed on a
    frame about 360 px wide, like the ad's plate (layer_plan.CONTACT_SHADOW_SCALE): the drawing is soft and
    follows the person's height, not the pixels."""
    H, W = base.shape[:2]
    full = np.zeros((H, W), np.float32)
    h, w = alpha.shape
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return base
    full[y0:y1, x0:x1] = alpha[y0 - y:y1 - y, x0 - x:x1 - x]
    s = max(1, W // 360)
    small = full[:H // s * s, :W // s * s].reshape(H // s, s, W // s, s).mean(axis=(1, 3))
    dark = adlink.contact_shadow().shadow(small, **contact, floor=round(y1 / s))
    if not dark.any():
        return base
    return np.clip(base.astype(np.float32) * (1 - _grow(dark, (H, W)))[..., None] + 0.5, 0, 255).astype(np.uint8)


def behind(room: np.ndarray, composed: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """The room's own pixels back over the composition where the occlusion mask (render/masks.py, float
    (H, W) of this size) is white: the ad's `maskedmerge`. The room without the contact shadow, which is on
    the floor behind the furniture."""
    m = mask[..., None]
    return np.clip(composed * (1 - m) + room * m + 0.5, 0, 255).astype(np.uint8)


def lit(rgb: np.ndarray, gain) -> np.ndarray:
    """The layer under the light of its frame: `gain` is the RGB of render/relight.py, 0-255 (255: untouched)."""
    if gain is None or min(gain) == 255:
        return rgb
    return (rgb * (np.asarray(gain, np.float32) / 255.0) + 0.5).astype(np.uint8)


def _moved(base: np.ndarray, rgb: np.ndarray, a: np.ndarray, x: int, y: int, contact: dict | None, zoom: float) -> np.ndarray:
    """The layer and its contact shadow, both enlarged about the centre, over a frame of a push-in. No
    furniture covers her there (validate/front.py asks for the static camera)."""
    white = np.full_like(base, 255)
    if contact:
        base = (base * (enlarged(with_contact(white, a, x, y, contact), zoom) / 255.0) + 0.5).astype(np.uint8)
    H, W = base.shape[:2]
    alpha = enlarged(over(np.zeros_like(base), np.full((*a.shape, 3), 255, np.uint8), a, x, y), zoom)
    # premultiplied, so what is outside the layer does not darken its edge
    colour = enlarged(over(np.zeros_like(base), rgb, a, x, y), zoom)
    return np.clip(base * (1 - alpha / 255.0) + colour + 0.5, 0, 255).astype(np.uint8)


def composite(base: np.ndarray, f: Footage, k: int, frames: dict | None = None, contact: dict | None = None,
              mask: np.ndarray | None = None, gain=None) -> np.ndarray:
    """`contact`: contact_of() of the person, None = no contact shadow; `mask`: the furniture in front of her;
    `gain`: how lit she is in this frame, which is also how much of the contact shadow is left."""
    W = base.shape[1]
    frames = frames if frames is not None else person_frames(f, [k], W)
    rgb, a = frames[k]
    x, y, _, _ = scaled_rect(f, W)
    if contact and gain is not None:
        contact = {**contact, "strength": contact["strength"] * adlink.scene_light().luma(gain)}
    if f.zoom:
        return _moved(base, lit(rgb, gain), a, x, y, contact, f.zoom[k])
    out = over(with_contact(base, a, x, y, contact) if contact else base, lit(rgb, gain), a, x, y)
    return out if mask is None else behind(base, out, mask)
