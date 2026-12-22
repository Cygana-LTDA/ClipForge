"""«Pés × sombra»: does the shadow start where the soles are? (docs/index.html#cenario-3d-sombra-contato)

The shadow Blender draws comes from an invisible plane standing on the floor mark, so on the image it
starts at the row N0 projects for the mark, or, with `cast[].contactShadow`, at the soles followed by
scene3d/person/stance.py (`starts`). The soles are wherever the recording has them, frame by
frame: above that row the person floats, below it they sink. The contact shadow (`cast[].contactShadow`)
is drawn at the soles themselves and gives the touch. Where the room's shadow starts past a few
centimetres of them (no contactShadow, a jump, or a stance the follower refused), its straight edge reads
as a second, separate shadow. Unlike lint/cutout.py, which takes the median of the take to place
the layer, this looks at every frame: a step or a jump in one stretch shows up here only.
"""
from __future__ import annotations

import numpy as np

from scene3d.person import adlink
from scene3d.validate import registry as R

# On the first real recording placed in a room (N4, 21/12/2026) the edge of the room's shadow was plainly
# apart from the shoe at 5.5 cm, still inside the 6 cm N0 allows for the median of the take (person/fit.py).
GAP_M = 0.04
MIN_RUN = 3                       # frames: a shorter stretch is one bad frame of the matte


def _runs(ks: list[int]) -> list[list[int]]:
    out: list[list[int]] = []
    for k in ks:
        if out and k == out[-1][1] + 1:
            out[-1][1] = k
        else:
            out.append([k, k])
    return [r for r in out if r[1] - r[0] + 1 >= MIN_RUN]


def hidden(mask: np.ndarray, fig: dict | None) -> bool:
    """True when the furniture of props[].front covers the place of the feet (`mask` of render/masks.py, any
    scale): there is no sole and no shadow start to compare."""
    if fig is None:
        return False
    h, w = mask.shape
    v, u = (int(np.clip(fig[k] * n / full, 0, n - 1)) for k, n, full in (
        ("feetV", h, R.FRAME["height"]), ("centerU", w, R.FRAME["width"])))
    return bool(mask[v, u] > 0.5)


def feet_shadow(alphas: dict[int, np.ndarray], fig: dict | None, height: float | None, contact: dict | None,
                floor: int | None = None, starts=None) -> dict:
    """`alphas` {frame of the take: alpha (h, w) of the person on the output frame, any scale}; `fig` the
    figure projected on the mark (placement.figure; None with a moving camera); `contact` the settings of
    the contact shadow or None; `floor` the first row below the recording, in the scale of the alphas; `starts` the output row of each frame
    where the shadow starts when it follows the soles (stance.start_rows), None = the mark.

    {"frames", "contact", "gapPx" (median, soles - shadow start, output pixels, > 0 = soles below),
    "gapMetres", "worst": [frame, px, metres], "gapRuns": [[first, last]], "noFeetRuns": [[first, last]],
    "flags"}. A gap counts beyond GAP_M."""
    find = adlink.contact_shadow().find_feet
    expected = fig is not None and fig["cutAtMetres"] is None
    metre = fig["pixelHeight"] / (height or R.TYPICAL_PERSON_HEIGHT_M) if fig else None
    gaps, lost = {}, []
    for k, a in sorted(alphas.items()):
        feet = find(a, floor)
        if feet is None:
            lost.append(k)
        elif fig is not None:
            gaps[k] = feet.sole * R.FRAME["height"] / a.shape[0] - (fig["feetV"] if starts is None else float(starts[k]))
    out = {"frames": len(alphas), "contact": contact is not None, "gapPx": None, "gapMetres": None, "worst": None,
           "gapRuns": [], "noFeetRuns": _runs(lost) if expected else [], "flags": []}
    if gaps and expected:
        k = max(gaps, key=lambda n: abs(gaps[n]))
        middle = float(np.median(list(gaps.values())))
        out.update(gapPx=round(middle, 1), gapMetres=round(middle / metre, 3),
                   worst=[k, round(gaps[k], 1), round(gaps[k] / metre, 3)],
                   gapRuns=_runs([n for n, v in gaps.items() if abs(v) > GAP_M * metre]))
    text = lambda runs: ", ".join(f"{a}-{b}" for a, b in runs)
    if out["gapRuns"]:
        _, px, m = out["worst"]
        out["flags"].append(f"a sola fica até {abs(px):.0f} px ({abs(m):.2f} m)".replace(".", ",")
                            + f" {'acima' if px < 0 else 'abaixo'} de onde a sombra da sala começa, nos quadros "
                            f"{text(out['gapRuns'])} do take: "
                            + ("encaixe a camada (person fit)" if starts is None else "confira se é salto ou passo; a sombra não acompanha"))
    if out["noFeetRuns"] and contact is not None:
        out["flags"].append(f"sem pés no recorte nos quadros {text(out['noFeetRuns'])} do take: a sombra de contato não sai neles")
    return out
