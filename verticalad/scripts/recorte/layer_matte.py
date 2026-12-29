"""The person matte of a take with cut-out layers, in the geometry of the output frame, for capface.

capface.MATTE_PROVIDER (theme «rosto») takes a callable (ed, take, work, frames, (w, h)) ->
{output frame: alpha (h, w) in 0-1}: with it the skin is limited to the person and the top of the
head comes from the matte. This module is the default provider. For each takes[].layers entry with
`matte` it reads the alpha the plate used:
- a matte.py --out folder: the folder itself;
- "auto": the shared-cache entry of the plate's exact request (layer_plan.LayerPlan.identity), only if
  it already exists. The caption check never runs RVM: without a finished matte the take is
  analysed as before, by the skin alone.
The alpha gets the layer's `alpha` levels and `feather`, its `scale` and `x`/`y`, then the take's
punch-in (takes[].zoom), and is sampled on the analysis grid; several layers are joined (max).
Layers without `matte` are rectangles over the picture, not a person, and are left out. A person in
the take's own picture (under the layers) is outside this matte: on a react take that picture is the
site, so restricting the skin to the matte is what the check wants.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import scene_mask
from media import media_cache, media_tools


def _lead_frames(ed, k) -> int:
    first = ed.takes[0] if ed.takes else None
    return int(round(ed.lead * ed.fps)) if first is k or (first is not None and first.id == k.id) else 0


def _pha_source(plan, k) -> tuple[Path, int] | None:
    """(pha file, frame of that file at plate frame `plan.pad`) of a layer, or None when the matte
    is not ready. Never runs the network."""
    from media import matte as mattelib
    if plan.folder:
        return Path(plan.folder["pha"]), int(plan.offset)
    try:
        _, key = plan.identity(k)                       # ["auto", key]: the plate's request
    except mattelib.ModelMissing:
        return None
    hit = mattelib.cached_matte(media_cache.source_id(plan.src), key)
    return (Path(hit["pha"]), 0) if hit else None


def decode_gray(path: Path, indices: list[int], size: tuple[int, int]) -> dict[int, np.ndarray]:
    """{index: uint8 (h, w)} of the given frame indices of a video, scaled to `size`."""
    want = sorted(set(indices))
    if not want:
        return {}
    w, h = size
    sel = "+".join(f"eq(n\\,{i})" for i in want)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"select='{sel}',scale={w}:{h}:flags=bilinear",
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, h, w)
    return {i: frames[n] for n, i in enumerate(want[:len(frames)])}


def _smooth(d: np.ndarray, f: int) -> np.ndarray:
    u = np.minimum(1.0, d / f)
    return u * u * (3 - 2 * u)


def shaped_alpha(a: np.ndarray, layer: dict, edges: dict) -> np.ndarray:
    """Alpha 0-1 of the layer's source frame after the `alpha` levels and the `feather` mask, as in
    layer_plan.LayerPlan.chain (lut, then blend multiply)."""
    out = a.astype(np.float32)
    if layer.get("alpha"):
        lo, hi = layer["alpha"]
        out = np.clip((out - lo) * 255.0 / (hi - lo), 0, 255)
    h, w = out.shape
    xs, ys = np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)
    dist = {"left": (xs, 1), "right": (w - 1 - xs, 1), "top": (ys, 0), "bottom": (h - 1 - ys, 0)}
    for edge, px in edges.items():
        if px > 0:
            d, axis = dist[edge]
            m = _smooth(d, px)
            out = out * (m[None, :] if axis == 1 else m[:, None])
    return out / 255.0


def output_grid(k, size: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    """Pre-zoom output coordinates (X, Y) of the centres of the analysis grid `size`: the plate
    composes the layers, then the punch-in of takes[].zoom scales and crops around frame.face."""
    w, h = size
    X = (np.arange(w, dtype=np.float64) + 0.5) * adlib.OUTPUT_W / w
    Y = (np.arange(h, dtype=np.float64) + 0.5) * adlib.OUTPUT_H / h
    z = float(getattr(k, "zoom", 1.0) or 1.0)
    if abs(z - 1.0) > 1e-3:
        fx, fy = k.frame["face"]
        zw, zh = int(round(1080 * z / 2) * 2), int(round(1920 * z / 2) * 2)
        X = (X + int(fx * z - fx)) * 1080 / zw
        Y = (Y + int(fy * z - fy)) * 1920 / zh
    return X, Y


def place(alpha: np.ndarray, plan, X: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """The layer's alpha (source frame size) sampled at the output points X x Y (nearest)."""
    sh, sw = alpha.shape
    lx = (X - plan.layer["x"]) * sw / plan.shown[0]
    ly = (Y - plan.layer["y"]) * sh / plan.shown[1]
    cx, cy = np.floor(lx).astype(int), np.floor(ly).astype(int)
    okx, oky = (cx >= 0) & (cx < sw), (cy >= 0) & (cy < sh)
    out = np.zeros((len(Y), len(X)), np.float32)
    sub = alpha[np.ix_(cy[oky], cx[okx])]
    out[np.ix_(np.nonzero(oky)[0], np.nonzero(okx)[0])] = sub
    return out


def provider(ed, k, work, frames, size) -> dict | None:
    """capface.MATTE_PROVIDER: {output frame: alpha (h, w)} of the take's cut-out layers, or None
    when the take has no layer with `matte` or no finished matte. Frames outside the take (the
    intro lead) are left out."""
    layers = [(i, l) for i, l in enumerate(getattr(k, "layers", None) or []) if l.get("matte")]
    if not layers or not frames:
        return None
    import layer_plan
    lf = _lead_frames(ed, k)
    plans = {p.i: p for p in layer_plan.layer_plans(ed, k, k.frames + lf, lf)}
    first = int(round(k.out * ed.fps))
    rel = {f: f - first for f in frames if 0 <= f - first < k.frames}
    if not rel:
        return None
    X, Y = output_grid(k, size)
    # what the room's own furniture covers is no head for a caption to stay away from
    front = scene_mask.take_mask(ed, k)
    shown = None
    if front and front.path is not None and front.path.is_file():
        cover = scene_mask.read(front.path)
        shown = 1 - cover[np.ix_(np.clip(Y.astype(int), 0, 1919), np.clip(X.astype(int), 0, 1079))]
    out: dict[int, np.ndarray] = {}
    missing = []
    for i, _ in layers:
        plan = plans[i]
        src = _pha_source(plan, k)
        if src is None:
            missing.append(i)
            continue
        pha, base = src
        # plate frame p = r + lf; the layer's frame p - pad (the tpad clone holds the first one)
        idx = {f: base + max(0, r + lf - plan.pad) for f, r in rel.items()}
        got = decode_gray(pha, list(idx.values()), plan.size)
        edges = layer_plan.feather_edges(plan.layer, plan.size, plan.shown)
        for f, j in idx.items():
            if j not in got:
                continue
            at = X, Y
            if plan.move:                    # the push-in of the room enlarged her about the centre of the frame
                z = plan.move.zoom(rel[f] + lf)
                at = (X - adlib.OUTPUT_W / 2) / z + adlib.OUTPUT_W / 2, (Y - adlib.OUTPUT_H / 2) / z + adlib.OUTPUT_H / 2
            a = place(shaped_alpha(got[j], plan.layer, edges), plan, *at)
            if shown is not None:
                a = a * shown
            out[f] = a if f not in out else np.maximum(out[f], a)
    if missing and not out:
        media_tools.log(f"legenda × rosto: {k.id} tem camada recortada sem recorte pronto "
                        f"(layers {', '.join(map(str, missing))}; rode o build); sigo pela pele")
        return None
    return out
