"""The `grade` of the edit.json: what it may say (references/edit-json.md) and the FFmpeg filters of a look of the ad.

A `grade` that is a whole `clipforge.grade` only has its shape checked here: its colours come from the Core, through adcolor.py.
"""
from __future__ import annotations

import json
import re

import module_home
from field_check import is_number, refuse_unknown

# Colour presets applied after the HDR->SDR conversion. "lotus-dark" is the approved IRISAC 003
# look: dark, contrasty, warm skin, vignette (closer to the reference ad than a neutral grade).
GRADES = {
    "lotus-dark": "eq=contrast=1.12:saturation=1.12:gamma=0.92:brightness=-0.02,"
                  "colorbalance=rs=-0.04:gs=0.0:bs=0.05:rm=0.03:gm=-0.01:bm=-0.03:rh=0.04:bh=-0.03,"
                  "curves=all='0/0 0.25/0.20 0.6/0.6 1/0.97',vignette=PI/4.2",
    "neutral": "eq=contrast=1.05:saturation=1.05",
}
# `grade` may also be an object {"preset", ...adjustments} (references/edit-json.md). Each
# adjustment is (min, max, neutral); a neutral or absent value adds no filter, so
# {"preset": "lotus-dark"} renders the same filter string as "lotus-dark".
GRADE_ADJUST = {
    "exposure": (-2.0, 2.0, 0.0),        # EV stops, `exposure` filter (linear light)
    "temperature": (-100.0, 100.0, 0.0),  # + warmer / - cooler, `colortemperature` (6500 K - 30 K per step)
    "tint": (-100.0, 100.0, 0.0),        # + magenta / - green: green channel gain 1 - 0.1 * tint/100
    "contrast": (0.5, 2.0, 1.0),          # `eq=contrast` multiplier
    "saturation": (0.0, 2.0, 1.0),        # `eq=saturation` multiplier
    "vignette": (0.0, 1.0, 0.0),          # extra `vignette`, angle = v * PI/3 (0.75 ~ the lotus-dark one)
}
GRADE_KEYS = ("preset",) + tuple(GRADE_ADJUST)
# A starting point of the video's own (2026-12-25): `preset` as an object, or "kit:<name>" for one written in `grades` of the
# brand's brand.json. It takes the adjustments above plus what "lotus-dark" is made of, and starts from the image as it is.
# brightness, contrast and saturation are the ones of the Edição area, with its ranges (SequenceFinishing.Video in Core).
GRADE_START = {**GRADE_ADJUST, "brightness": (-0.5, 0.5, 0.0), "gamma": (0.1, 10.0, 1.0)}
GRADE_BALANCE = {"shadows": "s", "midtones": "m", "highlights": "h"}     # [red, green, blue], each -1 to 1 (`colorbalance`)
GRADE_START_KEYS = (*GRADE_START, *GRADE_BALANCE, "curve")
GRADE_CURVE_MAX = 16
GRADE_KIT = "kit:"


def vignette_filter(v: float) -> str:
    return f"vignette=angle={v * 3.141592653589793 / 3:.4f}"


def validate_grade_start(p, where: str) -> None:
    if not isinstance(p, dict):
        raise ValueError(f"{where} must be an object {{{', '.join(GRADE_START_KEYS)}}}")
    refuse_unknown(p, GRADE_START_KEYS, where)
    for key, (lo, hi, _) in GRADE_START.items():
        if key in p and not (is_number(p[key]) and lo <= p[key] <= hi):
            raise ValueError(f"{where}.{key} must be {lo:g} to {hi:g}, got {p[key]!r}")
    for key in GRADE_BALANCE:
        v = p.get(key, [0, 0, 0])
        if not isinstance(v, list) or len(v) != 3 or not all(is_number(x) and -1 <= x <= 1 for x in v):
            raise ValueError(f"{where}.{key} must be [red, green, blue], each -1 to 1, got {v!r}")
    c = p.get("curve", [[0, 0], [1, 1]])
    if (not isinstance(c, list) or not 2 <= len(c) <= GRADE_CURVE_MAX
            or not all(isinstance(q, list) and len(q) == 2 and all(is_number(x) and 0 <= x <= 1 for x in q) for q in c)
            or any(b[0] <= a[0] for a, b in zip(c, c[1:]))):
        raise ValueError(f"{where}.curve must be 2 to {GRADE_CURVE_MAX} points [input, output] from 0 to 1, in order of input, got {c!r}")


def kit_grade(name: str, brand) -> dict:
    """The starting point "kit:<name>" names, from `grades` of the brand kit."""
    known = {}
    if isinstance(brand, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", brand):
        try:
            known = json.loads((module_home.BRANDS_DIR / brand / "brand.json").read_text(encoding="utf-8")).get("grades") or {}
        except OSError:
            raise ValueError(f"edit.json grade.preset {GRADE_KIT}{name}: the brand kit {brand!r} was not found") from None
    if name not in known:
        raise ValueError(f"edit.json grade.preset {GRADE_KIT}{name}: the kit {brand!r} has no such grade; it has {', '.join(known) or 'none'}")
    validate_grade_start(known[name], f"brand.json grades.{name}")
    return known[name]


def grade_start_parts(p: dict) -> list[str]:
    """FFmpeg filters of an own starting point, in one fixed order: light, white balance, tone and colour, balance of
    each range, curve, vignette. What is neutral adds no filter."""
    def asked(*keys):
        return {k: float(p[k]) for k in keys if k in p and abs(p[k] - GRADE_START[k][2]) > 1e-9}

    parts = []
    if (v := asked("exposure")):
        parts.append(f"exposure=exposure={v['exposure']:g}")
    if (v := asked("temperature")):
        parts.append(f"colortemperature=temperature={6500 - 30 * v['temperature']:g}")
    if (v := asked("tint")):
        parts.append(f"colorchannelmixer=gg={1 - 0.1 * v['tint'] / 100:.4f}")
    if (v := asked("contrast", "saturation", "gamma", "brightness")):
        parts.append("eq=" + ":".join(f"{k}={x:g}" for k, x in v.items()))
    if (v := [f"{c}{end}={x:g}" for key, end in GRADE_BALANCE.items() for c, x in zip("rgb", p.get(key, ())) if x]):
        parts.append("colorbalance=" + ":".join(v))
    if "curve" in p:
        parts.append("curves=all='" + " ".join(f"{x:g}/{y:g}" for x, y in p["curve"]) + "'")
    if (v := asked("vignette")):
        parts.append(vignette_filter(v["vignette"]))
    return parts


# `grade` may also be a whole `clipforge.grade`, the adjustment of the Edição (docs/index.html#cor-anuncio), with the ad's own vignette
# beside it. Here only its shape is checked: the layers belong to the Core, which adcolor.py asks before anything is rendered.
COLOR_DOCUMENT_KEYS = ("version", "mathVersion", "layers")
# Also part of a clipforge.grade, and no table of colours holds them: the ad takes them only switched off.
COLOR_DOCUMENT_EFFECTS = {"halation": "halo (halation)", "grain": "grão de filme (grain)"}
COLOR_DOCUMENT_INSTEAD = {"preset": "o ponto de partida vira camadas adjust", "exposure": "exposure de uma camada adjust",
                          "temperature": "temperature de uma camada adjust", "tint": "tint de uma camada adjust",
                          "contrast": "contrast de uma camada adjust", "saturation": "saturation de uma camada adjust"}


def is_color_document(g) -> bool:
    return isinstance(g, dict) and any(k in g for k in COLOR_DOCUMENT_KEYS)


def validate_color_document(g: dict, where: str = "edit.json grade") -> None:
    mixed = [k for k in COLOR_DOCUMENT_INSTEAD if k in g]
    if mixed:
        raise ValueError(f"{where} mistura os campos do anúncio com um clipforge.grade; deixe um dos dois. No clipforge.grade: "
                         + "; ".join(f"{k} → {COLOR_DOCUMENT_INSTEAD[k]}" for k in mixed))
    refuse_unknown(g, (*COLOR_DOCUMENT_KEYS, *COLOR_DOCUMENT_EFFECTS, "vignette"), where,
                   f"; a clipforge.grade has {', '.join(COLOR_DOCUMENT_KEYS)}, and the ad adds vignette")
    for key in COLOR_DOCUMENT_EFFECTS:
        if g.get(key) is not None and not isinstance(g[key], dict):
            raise ValueError(f"{where}.{key} must be an object, got {g[key]!r}")
    on = [name for key, name in COLOR_DOCUMENT_EFFECTS.items() if g.get(key) is not None and g[key].get("enabled", True) is not False]
    if on:
        raise ValueError(f"{where}: o anúncio vertical ainda não desenha {' nem '.join(on)}. Tire do grade ou desligue com \"enabled\": false.")
    for key in ("version", "mathVersion"):
        if not isinstance(g.get(key), int) or isinstance(g[key], bool):
            raise ValueError(f"{where}.{key} must be a whole number, got {g.get(key)!r}")
    if not isinstance(g.get("layers"), list) or not all(isinstance(layer, dict) for layer in g["layers"]):
        raise ValueError(f"{where}.layers must be a list of layers")
    # A mask needs a picture of its own, and the ad draws tables of colours only. A layer that is off draws nothing and passes.
    masked = next((layer for layer in g["layers"] if layer.get("mask") is not None and layer.get("enabled", True) is not False), None)
    if masked is not None:
        raise ValueError(f"{where}: o anúncio vertical ainda não desenha máscara (mask), e a camada {masked.get('name') or masked.get('id')} tem uma. "
                         "Tire a máscara ou desligue a camada com \"enabled\": false.")
    if "vignette" in g and not (is_number(g["vignette"]) and 0 <= g["vignette"] <= 1):
        raise ValueError(f"{where}.vignette must be a number in [0, 1], got {g['vignette']!r}")


def converts_recording(layer: dict) -> bool:
    """GradeConversion.Of of the Core, as far as the document alone says it."""
    options = layer.get("options") if isinstance(layer.get("options"), dict) else {}
    return layer.get("type") in ("hdr", "log") or (layer.get("type") == "lut" and options.get("role") == "technical" and options.get("expects") != "bt709")


def validate_take_grade(g, where: str) -> dict:
    """takes[].grade: a clipforge.grade for this take alone, before the look of the ad. It is a correction that stands still: what turns a recording into
    ordinary colour, what moves with the ad and the vignette belong to the `grade` of the whole ad."""
    if not is_color_document(g):
        raise ValueError(f"{where} é o ajuste de cor da área Edição só para este trecho: um objeto com {', '.join(COLOR_DOCUMENT_KEYS)}. "
                         "Os pontos de partida do anúncio e os campos deles valem só no grade do vídeo inteiro.")
    if "vignette" in g:
        raise ValueError(f"{where}.vignette: a vinheta é do vídeo inteiro. Ponha-a no grade do anúncio.")
    validate_color_document(g, where)
    for layer in (layer for layer in g["layers"] if layer.get("enabled", True) is not False):
        name = layer.get("name") or layer.get("id")
        if converts_recording(layer):
            raise ValueError(f"{where}: a camada {name} converte a gravação, e a conversão vale para a fonte inteira. Ponha-a no grade do anúncio.")
        if layer.get("keys"):
            raise ValueError(f"{where}: a camada {name} tem keys, e o ajuste de um trecho fica parado. Para uma cor que muda, use o grade do anúncio.")
    return g


def validate_grade(g) -> None:
    """`grade`: a preset name or {"preset", "exposure", "temperature", "tint", "contrast",
    "saturation", "vignette"}. Unknown keys and out-of-range values are errors, never clamped."""
    if isinstance(g, str):
        if g not in GRADES:
            raise ValueError(f"edit.json grade must be one of {', '.join(GRADES)} or an object, got {g!r}")
        return
    if not isinstance(g, dict):
        raise ValueError("edit.json grade must be a preset name or an object {preset, exposure, ...}")
    if is_color_document(g):
        validate_color_document(g)
        return
    refuse_unknown(g, GRADE_KEYS, "edit.json grade")
    if isinstance(g.get("preset"), dict):
        validate_grade_start(g["preset"], "edit.json grade.preset")
    elif not isinstance(g.get("preset", ""), str) or g.get("preset", "lotus-dark") not in GRADES:
        raise ValueError(f"edit.json grade.preset must be one of {', '.join(GRADES)}, \"{GRADE_KIT}<name>\" or an object, "
                         f"got {g.get('preset')!r}")
    for key, (lo, hi, _) in GRADE_ADJUST.items():
        if key in g and not (is_number(g[key]) and lo <= g[key] <= hi):
            raise ValueError(f"edit.json grade.{key} must be a number in [{lo:g}, {hi:g}], got {g[key]!r}")


def grade_filter(g) -> str:
    """FFmpeg filters of a validated `grade`: the preset, then exposure, temperature, tint,
    contrast/saturation and an extra vignette (only the adjustments that differ from neutral)."""
    if g is None:
        g = "lotus-dark"
    if isinstance(g, str):
        return GRADES[g]
    if is_color_document(g):
        raise ValueError("um clipforge.grade não é um filtro do FFmpeg: peça a cor por adcolor.py")
    preset = g.get("preset", "lotus-dark")
    parts = grade_start_parts(preset) if isinstance(preset, dict) else [GRADES[preset]]

    def val(k):
        v = g.get(k, GRADE_ADJUST[k][2])
        return None if abs(float(v) - GRADE_ADJUST[k][2]) < 1e-9 else float(v)

    if (v := val("exposure")) is not None:
        parts.append(f"exposure=exposure={v:g}")
    if (v := val("temperature")) is not None:
        parts.append(f"colortemperature=temperature={6500 - 30 * v:g}")
    if (v := val("tint")) is not None:
        parts.append(f"colorchannelmixer=gg={1 - 0.1 * v / 100:.4f}")
    c, s = val("contrast"), val("saturation")
    if c is not None or s is not None:
        parts.append("eq=" + ":".join(x for x in (f"contrast={c:g}" if c is not None else "",
                                                  f"saturation={s:g}" if s is not None else "") if x))
    if (v := val("vignette")) is not None:
        parts.append(vignette_filter(v))
    return ",".join(parts) or "null"            # an empty starting point: the filter that changes nothing
