"""The cut-out's edge, measured on pha.mp4 at FULL resolution (docs/index.html#cenario-3d-pranchas: the low
resolution of the previews hides the jagged cut of the hair and the matte; pitfall 25 of the ad).

Over every frame of the take (the matte frames the ad shows, scene3d/person/footage.Footage.index):
- soft edge width: semi-transparent pixels (0.1 < a < 0.9) per pixel of the silhouette's outline;
  a wide soft band is a halo or a blurred cut (median, px);
- jitter: how much the cut changes from one frame to the next beyond the person's own motion:
  the relative change of the silhouette's area (parts of the body or of the background popping
  in and out of the cut) and the change of the soft edge width (the edge going hard and soft),
  p95 over the take. A per-pixel alpha difference would measure motion instead: a 0.4 px sway
  already moves an anti-aliased edge by ~90 levels;
- border: the silhouette touching the left, right or top edge of the phone's frame: a hand or an
  arm cut by the frame becomes a straight line in the composite (the layer's `feather` softens it);
- inside: semi-transparent pixels more than INSIDE_PX inside the silhouette (a chair back, the gap
  between arm and body read as half person), as a share of the silhouette.
The limits are planning numbers for warnings: the user judges with the frames in front of them.
"""
from __future__ import annotations

import numpy as np

from scene3d.person import media

SOFT_LO, SOFT_HI = 0.1, 0.9
INSIDE_PX = 4
CHUNK = 24
LIMITS = {"softWidthPx": 4.0, "areaJumpP95": 0.015, "softJitterP95": 1.0, "insideShare": 0.01}


def _erode(mask: np.ndarray, n: int) -> np.ndarray:
    out = mask.copy()
    for _ in range(n):
        m = out.copy()
        m[1:] &= out[:-1]
        m[:-1] &= out[1:]
        m[:, 1:] &= out[:, :-1]
        m[:, :-1] &= out[:, 1:]
        out = m
    return out


def frame_metrics(a: np.ndarray) -> dict:
    f = a.astype(np.float32) / 255.0
    on = f >= 0.5
    semi = (f > SOFT_LO) & (f < SOFT_HI)
    outline = int(np.count_nonzero(on[1:] != on[:-1]) + np.count_nonzero(on[:, 1:] != on[:, :-1]))
    inner = _erode(on, INSIDE_PX)
    area = int(np.count_nonzero(on))
    return {"soft": int(np.count_nonzero(semi)) / max(1, outline) if outline else 0.0,
            "inside": int(np.count_nonzero(semi & inner)) / max(1, area),
            "border": {"left": bool(on[:, 0].any()), "right": bool(on[:, -1].any()), "top": bool(on[0].any())},
            "area": area}


def edge_report(footage, frames: int | None = None) -> dict:
    """Metrics of the matte frames shown by the take (all of them), at the matte's full size."""
    n = footage.frames if frames is None else frames
    idx = [footage.index(k) for k in range(n)]
    first, last = min(idx), max(idx)
    soft, inside, areas = [], [], []
    border = {"left": 0, "right": 0, "top": 0}
    k = first
    while k <= last:
        count = min(CHUNK, last - k + 1)
        for a in media.decode_range(footage.pha, k, count, None, "gray"):
            m = frame_metrics(a)
            areas.append(m["area"])
            soft.append(m["soft"] if m["area"] else None)
            if m["area"]:
                inside.append(m["inside"])
                for side, hit in m["border"].items():
                    border[side] += int(hit)
        k += count
    jumps = [abs(b - a) / max(a, b) for a, b in zip(areas, areas[1:]) if max(a, b)]
    soft_j = [abs(b - a) for a, b in zip(soft, soft[1:]) if a is not None and b is not None]
    soft = [s for s in soft if s is not None]
    rep = {"frames": last - first + 1, "size": list(footage.size),
           "softWidthPx": round(float(np.median(soft)), 2) if soft else None,
           "insideShare": round(float(np.max(inside)), 4) if inside else None,
           "areaJumpP95": round(float(np.percentile(jumps, 95)), 4) if jumps else None,
           "softJitterP95": round(float(np.percentile(soft_j, 95)), 2) if soft_j else None,
           "borderFrames": border}
    flags = []
    if rep["softWidthPx"] is not None and rep["softWidthPx"] > LIMITS["softWidthPx"]:
        flags.append(f"borda mole/halo: {rep['softWidthPx']} px de meio-tom por pixel de contorno")
    if rep["areaJumpP95"] is not None and rep["areaJumpP95"] > LIMITS["areaJumpP95"]:
        flags.append(f"recorte pulando entre quadros (área muda {rep['areaJumpP95']:.1%} no p95)")
    if rep["softJitterP95"] is not None and rep["softJitterP95"] > LIMITS["softJitterP95"]:
        flags.append(f"borda alternando dura e mole (p95 {rep['softJitterP95']} px)")
    if rep["insideShare"] is not None and rep["insideShare"] > LIMITS["insideShare"]:
        flags.append(f"partes semitransparentes dentro da silhueta ({rep['insideShare']:.1%})")
    for side, n_hit in border.items():
        if n_hit:
            flags.append(f"a pessoa encosta na borda {'esquerda' if side == 'left' else 'direita' if side == 'right' else 'de cima'} "
                         f"do quadro do celular em {n_hit} quadro(s): use feather na camada")
    rep["flags"] = flags
    return rep
