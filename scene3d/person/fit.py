"""Puts the recorded person on her floor mark: measures the cut-out and computes the layer's scale, x
and y (`python -m scene3d.person fit`, docs/index.html#cenario-3d-encaixe).

The recording sheet already gives an identity layer when the phone stood where the scene's camera
stands. A recording made without it (another distance, another height) puts the feet anywhere, and
the shadow, which follows the layer, goes with them. The measure is the median over the take of the
top, the feet and the centre of the alpha, so a step, a gesture or one bad frame of the matte does
not move the fit. It was preferred to a marker filmed on the floor, which would need a new recording.

With the feet out of the recording there is nothing to put on the mark: fit() refuses and asks for the
scale, and then only the top of the head is aligned. Nothing here moves the room or the document: the
result is the person's layer in the edit.json (author.set_layer), a revision like any other.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from media import media_tools
from scene3d.validate import registry as R

from . import composite, media, placement
from .footage import CastFootage, Footage, cast_footage

SAMPLES = 15                # frames of the take measured, evenly spaced
MEASURE_W = 360             # width the alpha is decoded at (1/3 of the matte, as in the boards)
MIN_ROW_PX = 3              # a row with fewer solid pixels is matte noise, not the person
# How far the feet may be from the mark before N0 says so, in metres at the mark. Sideways a person
# shifts her weight; up or down she floats or sinks, and that shows much earlier.
FEET_OFF_V_M = 0.06
FEET_OFF_U_M = 0.20


class FitError(ValueError):
    """The layer cannot be fitted; the message says what is missing."""


@dataclass(frozen=True)
class Measure:
    """The standing person in the MATTE frame (pixels of the 1080-wide normalized source)."""
    top: float
    feet: float
    center: float
    feet_out: bool          # the alpha touches the bottom of the matte: the real feet are below it
    top_out: bool
    frames: int


def measure(f: Footage, samples: int = SAMPLES) -> Measure:
    """Medians over the take. The centre is the middle of the legs (the lower third of the
    silhouette): an arm held out to a side is not where she stands."""
    ks = sorted({int(round(k)) for k in np.linspace(0, max(0, f.frames - 1), min(samples, max(1, f.frames)))})
    w = min(MEASURE_W, f.size[0])
    h = max(2, int(round(f.size[1] * w / f.size[0])))
    index = {k: f.index(k) for k in ks}
    decoded = media.decode_indices(f.pha, list(index.values()), (w, h), "gray")
    rows = []
    for k in ks:
        on = composite.levels(decoded[index[k]], f.alpha) >= 0.5
        ys = np.nonzero(on.sum(axis=1) >= MIN_ROW_PX)[0]
        if ys.size < 4:
            continue
        top, feet = int(ys[0]), int(ys[-1])
        legs = np.nonzero(on[feet - (feet - top) // 3:feet + 1])[1]
        rows.append((top, feet + 1, float(np.median(legs)) + 0.5, feet >= h - 1, top == 0))
    if not rows:
        raise FitError(f"o recorte do take {f.take} está vazio nos {len(ks)} quadros medidos ({f.pha})")
    a = np.array([r[:3] for r in rows], float)
    top, feet, center = np.median(a, axis=0) * f.size[0] / w
    return Measure(float(top), float(feet), float(center), sum(r[3] for r in rows) * 2 > len(rows),
                   sum(r[4] for r in rows) * 2 > len(rows), len(rows))


def recorded_width(f: Footage) -> int:
    """Width in px of the recording as filmed, upright as the ad decodes it: `size` is already 1080 wide."""
    return int(media_tools.probe_source(str(f.source))["width"])


def in_output(f: Footage, m: Measure) -> tuple[float, float, float]:
    """(top, feet, centre) in output pixels, with the layer as the edit places it now."""
    sx, sy = f.shown[0] / f.size[0], f.shown[1] / f.size[1]
    return f.y + m.top * sy, f.y + m.feet * sy, f.x + m.center * sx


def planned(camera: dict, cf: CastFootage) -> dict | None:
    """The figure N0 projects on her mark, or None with a moving camera, which has no single framing."""
    try:
        return placement.figure(camera, cf.mark, cf.height or R.TYPICAL_PERSON_HEIGHT_M)
    except ValueError:
        return None


def feet_expected(camera: dict, cf: CastFootage) -> bool:
    """True when the planned framing shows her feet: then the bottom edge of the recording cutting the
    body is a mistake (checks/matte.py `full_body`), not the waist-up framing it is otherwise."""
    fig = planned(camera, cf)
    return fig is not None and fig["cutAtMetres"] is None


def body_height(camera: dict, cf: CastFootage) -> float | None:
    """Her standing height in output pixels as composed: measured when the recording shows the feet,
    else the planned figure; None when neither exists (a moving camera and the feet out)."""
    try:
        m = measure(cf.footage)
        if not (m.feet_out or m.top_out):
            top, feet, _ = in_output(cf.footage, m)
            return feet - top
    except FitError:
        pass
    fig = planned(camera, cf)
    return fig["pixelHeight"] if fig else None


def fit(camera: dict, mark, height: float | None, m: Measure, scale: float | None = None) -> dict:
    """{"scale", "x", "y"} of the layer that makes the measured person `height` metres tall with the
    feet on `mark`. With `scale` (feet out of the recording) only the head and the centre are placed."""
    fig = placement.figure(camera, mark, height or R.TYPICAL_PERSON_HEIGHT_M)
    if m.feet_out and scale is None:
        raise FitError("os pés ficam fora do quadro da gravação: não há como medir a altura da pessoa. Diga a escala "
                       "com --scale (1 = a gravação como foi filmada, 1080 px de largura); o topo da cabeça vai para "
                       "a altura prevista na marca")
    if m.top_out:
        raise FitError("a gravação corta o topo da cabeça na maior parte do take: não há medida para encaixar")
    if scale is None:
        scale = fig["pixelHeight"] / (m.feet - m.top)
    if not scale > 0:
        raise FitError("--scale precisa ser maior que 0")
    scale = round(scale, 4)
    anchor = fig["topV"] - m.top * scale if m.feet_out else fig["feetV"] - m.feet * scale
    return {"scale": scale, "x": int(round(fig["centerU"] - m.center * scale)), "y": int(round(anchor))}


def off_mark(camera: dict, cf: CastFootage, m: Measure) -> dict | None:
    """How far the feet of the composed cut-out are from the projected mark, or None while within
    tolerance: {"px", "dv", "du", "metres"} (dv > 0: below the mark). Rows below the output frame count
    as its edge, so a framing that cuts the legs on purpose is not a finding."""
    fig = placement.figure(camera, cf.mark, cf.height or R.TYPICAL_PERSON_HEIGHT_M)
    per_metre = fig["pixelHeight"] / (cf.height or R.TYPICAL_PERSON_HEIGHT_M)
    _, feet, center = in_output(cf.footage, m)
    limit = float(R.FRAME["height"])
    dv, du = min(feet, limit) - min(fig["feetV"], limit), center - fig["centerU"]
    if abs(dv) <= FEET_OFF_V_M * per_metre and abs(du) <= FEET_OFF_U_M * per_metre:
        return None
    return {"px": int(round(max(abs(dv), abs(du)))), "dv": int(round(dv)), "du": int(round(du)),
            "metres": round(max(abs(dv), abs(du)) / per_metre, 2)}


def describe(off: dict) -> str:
    parts = []
    if off["dv"]:
        parts.append(f"{abs(off['dv'])} px {'abaixo' if off['dv'] > 0 else 'acima'}")
    if off["du"]:
        parts.append(f"{abs(off['du'])} px à {'direita' if off['du'] > 0 else 'esquerda'}")
    return " e ".join(parts) + f" da marca (~{off['metres']:.2f} m)".replace(".", ",")


def fit_take(scene, take: str, *, slot: str | None = None, matte: Path | None = None,
             scale: float | None = None) -> dict:
    """Measures one cast entry of a validated scene and returns {"layer" (index in takes[].layers),
    "changes", "measure", "room", "slot", "mode", "grows" (how much the push-in still enlarges her, 1 without
    one), "recordedWidth"}. Reads only; the caller writes (scene3d/person/__main__.py)."""
    people = [cf for cf in cast_footage(scene, {take: matte} if matte else None) if cf.take == take]
    if slot is not None:
        people = [cf for cf in people if cf.slot == slot]
    if len(people) != 1:
        listing = ", ".join(cf.slot for cf in people) or "nenhuma"
        raise FitError(f"o take {take} tem {len(people)} pessoa(s) na cena ({listing}); escolha com --slot")
    cf = people[0]
    if cf.footage is None:
        raise FitError(f"sem recorte para medir: {cf.reason}")
    m = measure(cf.footage)
    changes = fit(scene.data["camera"], cf.mark, cf.height, m, scale)
    return {"room": cf.room, "slot": cf.slot, "mode": cf.mode, "recordedWidth": recorded_width(cf.footage), "layer": cf.footage.layer, "changes": changes, "measure": m,
            "grows": max(cf.footage.zoom) if cf.footage.zoom else 1.0}
