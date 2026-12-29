"""python -m scene3d.checks.matte PASTA [--edit EDIT.json --take R1 [--layer N]] [--full-body] [--json]

The cut-out's edge, measured on pha.mp4 at FULL resolution (docs/index.html#cenario-3d-pranchas: the low
resolution of the previews hides the jagged cut of the hair and the matte; pitfall 25 of the ad).

Over every frame of the take (the matte frames the ad shows, scene3d/person/footage.Footage.index):
- soft edge width: semi-transparent pixels (0.1 < a < 0.9) per pixel of the silhouette's outline;
  a wide soft band is a halo or a blurred cut (median, px);
- jitter: how much the cut changes from one frame to the next beyond the person's own motion:
  the relative change of the silhouette's area (parts of the body or of the background popping
  in and out of the cut) and the change of the soft edge width (the edge going hard and soft),
  p95 over the take. A per-pixel alpha difference would measure motion instead: a 0.4 px sway
  already moves an anti-aliased edge by ~90 levels;
- border: the silhouette touching an edge of the phone's frame: a hand or an arm cut by the frame
  becomes a straight line in the composite. The layer's `feather` softens it, so an edge it already
  fades is counted but not flagged. The bottom edge is always counted and only flagged for a person
  filmed full body (`full_body`): in a waist-up shot the frame cuts the body there by design;
- inside: semi-transparent pixels more than INSIDE_PX inside the silhouette (a chair back, the gap
  between arm and body read as half person), as a share of the silhouette.
The limits are planning numbers for warnings: the user judges with the frames in front of them.

The command measures a loose matte.py --out folder, every frame of it, before there is a room; with
--edit and --take it reads the `feather` of the layer that will use it. The folder's matte.json is
only read. Exit codes: 0 measured (with or without warnings), 2 invalid input.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from scene3d.person import media

EDGES = {"left": "esquerda", "right": "direita", "top": "de cima", "bottom": "de baixo"}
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
            "border": {"left": bool(on[:, 0].any()), "right": bool(on[:, -1].any()), "top": bool(on[0].any()),
                       "bottom": bool(on[-1].any())},
            "area": area}


def edge_report(footage, frames: int | None = None, full_body: bool = False) -> dict:
    """Metrics of the matte frames shown by the take (all of them), at the matte's full size."""
    feather = footage.feather or {}
    n = footage.frames if frames is None else frames
    idx = [footage.index(k) for k in range(n)]
    first, last = min(idx), max(idx)
    soft, inside, areas = [], [], []
    border = dict.fromkeys(EDGES, 0)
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
           "borderFrames": border, "featheredEdges": sorted(e for e, px in feather.items() if px > 0),
           "fullBody": bool(full_body)}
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
        if not n_hit or side in rep["featheredEdges"] or (side == "bottom" and not full_body):
            continue
        fix = "os pés saíram do quadro da gravação" if side == "bottom" else "use feather na camada"
        flags.append(f"a pessoa encosta na borda {EDGES[side]} do quadro do celular em {n_hit} quadro(s): {fix}")
    rep["flags"] = flags
    return rep


def folder_footage(folder: Path, edit: Path | None = None, take: str | None = None, layer: int | None = None):
    """(every frame of a matte.py --out folder as a Footage, its matte.json), with the `feather` of
    the edit's layer when an edit is given."""
    from media.matte import read_matte_folder
    from scene3d.person import adlink
    from scene3d.person.footage import Footage
    found = read_matte_folder(folder)
    size = media.probe_size(found["pha"])
    feather = None
    if edit is not None:
        ed = adlink.adlib().load_edit(Path(edit))
        try:
            k = ed.take(take)
        except KeyError:
            raise ValueError(f"o edit não tem o take {take}") from None
        layers = k.layers or []
        cut = [i for i, item in enumerate(layers) if item.get("matte")]
        i = layer if layer is not None else (cut[0] if cut else None)
        if i is None or i not in cut:
            raise ValueError(f"o take {take} não tem camada com matte" + ("" if i is None else f" em layers[{i}]"))
        shown = tuple(max(2, int(round(v * layers[i]["scale"] / 2)) * 2) for v in size)
        feather = adlink.layer_plan().feather_edges(layers[i], size, shown)
    return Footage(take=take or "", layer=layer or 0, fgr=found["fgr"], pha=found["pha"], base=0, pad=0, lead=0,
                   frames=int(found["info"]["frames"]), size=size, shown=size, x=0, y=0, alpha=None,
                   origin="folder", feather=feather), found["info"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.checks.matte",
                                 description="Mede a borda de um recorte (pasta do matte.py --out) em tamanho cheio.")
    ap.add_argument("folder", type=Path, help="pasta com fgr.mp4, pha.mp4 e matte.json")
    ap.add_argument("--edit", type=Path, help="edit.json cuja camada usa o recorte: lê o feather dela")
    ap.add_argument("--take", help="take do edit (com --edit)")
    ap.add_argument("--layer", type=int, help="índice em takes[].layers (padrão: a primeira camada com matte)")
    ap.add_argument("--full-body", action="store_true",
                    help="a pessoa foi filmada de corpo inteiro: encostar na borda de baixo também é aviso")
    ap.add_argument("--json", action="store_true", help="imprime o relatório em JSON")
    a = ap.parse_args(argv)
    if (a.edit is None) != (a.take is None) or (a.layer is not None and a.edit is None):
        ap.error("--edit e --take andam juntos (--layer só com eles)")
    try:
        footage, info = folder_footage(a.folder, a.edit, a.take, a.layer)
        rep = edge_report(footage, full_body=a.full_body)
    except (OSError, ValueError, media.MediaError) as e:
        print(f"checks.matte: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps({"folder": str(a.folder), "model": info.get("model"), **rep}, ensure_ascii=False, indent=1))
        return 0
    px = lambda v: "sem pessoa" if v is None else f"{v:g} px"
    share = lambda v: "sem pessoa" if v is None else f"{v:.1%}"
    print(f"{a.folder}: {rep['frames']} quadros {rep['size'][0]}x{rep['size'][1]}, {info.get('model', 'modelo não anotado')}")
    print(f"  borda mole (mediana)        {px(rep['softWidthPx'])} (limite {LIMITS['softWidthPx']:g})")
    print(f"  salto de área (p95)         {share(rep['areaJumpP95'])} (limite {LIMITS['areaJumpP95']:.1%})")
    print(f"  oscilação da borda (p95)    {px(rep['softJitterP95'])} (limite {LIMITS['softJitterP95']:g})")
    print(f"  meio-tom dentro da silhueta {share(rep['insideShare'])} (limite {LIMITS['insideShare']:.1%})")
    print("  quadros encostando na borda " + ", ".join(f"{EDGES[e]} {n}" for e, n in rep["borderFrames"].items()))
    for flag in rep["flags"]:
        print(f"  ! {flag}")
    if not rep["flags"]:
        print("  sem avisos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
