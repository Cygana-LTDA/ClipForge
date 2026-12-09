"""Caption placement and style per take (contract clipforge.vertical-ad-edit, v1 and v2).

Cygana «site feito por IA» v002 (08/12/2026): the caption had one position for the whole video
(#cap at y 1180 in template/overlay.html). Moving it per take was hacked into the video's
timeline.js with an inline `!important` (the video's scene.css already used `!important`), and
three review rounds went to captions over the head and the neck. The edit now says it:

    "captions": {"style": {"y": 900, "size": 46, "outline": {"width": 1.5}, "shadow": "strong"}},
    "takes": [{"id": "caveira", ..., "caption": {"y": 1205}}]

`captions.style` is the default of every take and `takes[].caption` replaces it field by field.
Fields (all optional; an absent field keeps the template or the scene.css value):

- ``y``: output pixel row of the VERTICAL CENTRE of the caption line (#capLine is centred on the
  top of #cap with translateY(-50%)); the template default is 1180. 60-1860, so a line of the
  largest size stays inside the 1920 px frame.
- ``size``: font size in px (template 64), 24-120.
- ``outline``: ``"none"`` or ``{"width": 0-12 px (> 0), "color": "#RRGGBB" | "#RRGGBBAA"}``
  (colour default black at 85%), drawn with -webkit-text-stroke behind the fill. Keyword pills
  keep no stroke: they have their own background (the Cygana scene.css did the same).
- ``shadow``: a preset (``"default"`` = the template's own shadow, ``"soft"``, ``"strong"`` =
  the Cygana v002 shadow approved for white text over a website, ``"none"``) or
  ``{"x", "y": -40..40 px, "blur": 0..60 px, "color": "#RRGGBB" | "#RRGGBBAA"}``.

build.py's overlay stage resolves the fields per caption group (resolve/apply_to_caps) and writes
them as ``s`` into overlay/captions.js only when the edit has any of them, so edits without the
fields render byte-identically (timing.js and captions.js unchanged, engine.js does not touch the
DOM). engine.js applies ``s`` inline with priority `important`, so it wins over a scene.css rule
with `!important`. Pure module: no adlib import (adlib imports it to validate).
"""
from __future__ import annotations

import re

STYLE_KEYS = ("y", "size", "outline", "shadow")
Y_RANGE = (60.0, 1860.0)
SIZE_RANGE = (24.0, 120.0)
OUTLINE_WIDTH = (0.0, 12.0)            # exclusive minimum: use "none" for no outline
SHADOW_OFFSET = (-40.0, 40.0)
SHADOW_BLUR = (0.0, 60.0)
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$")
DEFAULT_OUTLINE_COLOR = "#000000D9"
DEFAULT_SHADOW_COLOR = "#000000BF"
# CSS text-shadow of each preset. "default" repeats template/overlay.html #capLine so a take can
# return to it when the video's scene.css or the global style changed it.
SHADOW_PRESETS = {
    "default": "0 4px 14px rgba(0,0,0,.75),0 0 3px rgba(0,0,0,.6)",
    "soft": "0 2px 8px rgba(0,0,0,.6)",
    "strong": "0 0 3px rgba(0,0,0,.95),0 2px 8px rgba(0,0,0,.85),0 0 18px rgba(0,0,0,.6)",
    "none": "none",
}


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _in(v, lo: float, hi: float) -> bool:
    return _num(v) and lo <= v <= hi


def validate_style(st, where: str) -> dict:
    """Type and range check of one style object (captions.style or takes[].caption). Unknown keys
    are errors: a typo such as `Y` would otherwise leave the caption where it was."""
    if not isinstance(st, dict):
        raise ValueError(f"{where} must be an object {{y, size, outline, shadow}}")
    unknown = sorted(set(st) - set(STYLE_KEYS))
    if unknown:
        raise ValueError(f"{where}: unknown field(s) {', '.join(unknown)}; allowed: {', '.join(STYLE_KEYS)}")
    if "y" in st and not _in(st["y"], *Y_RANGE):
        raise ValueError(f"{where}.y must be the caption centre in output pixels, {Y_RANGE[0]:.0f}-{Y_RANGE[1]:.0f}, got {st['y']!r}")
    if "size" in st and not _in(st["size"], *SIZE_RANGE):
        raise ValueError(f"{where}.size must be a font size of {SIZE_RANGE[0]:.0f}-{SIZE_RANGE[1]:.0f} px, got {st['size']!r}")
    if "outline" in st:
        o = st["outline"]
        if o != "none":
            if not isinstance(o, dict) or set(o) - {"width", "color"} or "width" not in o:
                raise ValueError(f"{where}.outline must be \"none\" or {{\"width\": px, \"color\": \"#RRGGBB[AA]\"}}")
            if not (_num(o["width"]) and OUTLINE_WIDTH[0] < o["width"] <= OUTLINE_WIDTH[1]):
                raise ValueError(f"{where}.outline.width must be > 0 and <= {OUTLINE_WIDTH[1]:.0f} px (use \"none\" for no outline)")
            if "color" in o and not (isinstance(o["color"], str) and COLOR_RE.match(o["color"])):
                raise ValueError(f"{where}.outline.color must be \"#RRGGBB\" or \"#RRGGBBAA\", got {o['color']!r}")
    if "shadow" in st:
        s = st["shadow"]
        if isinstance(s, str):
            if s not in SHADOW_PRESETS:
                raise ValueError(f"{where}.shadow must be one of {', '.join(SHADOW_PRESETS)} or an object {{x, y, blur, color}}")
        elif isinstance(s, dict):
            extra = set(s) - {"x", "y", "blur", "color"}
            if extra:
                raise ValueError(f"{where}.shadow: unknown field(s) {', '.join(sorted(extra))}; allowed: x, y, blur, color")
            for k in ("x", "y"):
                if k in s and not _in(s[k], *SHADOW_OFFSET):
                    raise ValueError(f"{where}.shadow.{k} must be {SHADOW_OFFSET[0]:.0f} to {SHADOW_OFFSET[1]:.0f} px")
            if "blur" in s and not _in(s["blur"], *SHADOW_BLUR):
                raise ValueError(f"{where}.shadow.blur must be {SHADOW_BLUR[0]:.0f} to {SHADOW_BLUR[1]:.0f} px")
            if "color" in s and not (isinstance(s["color"], str) and COLOR_RE.match(s["color"])):
                raise ValueError(f"{where}.shadow.color must be \"#RRGGBB\" or \"#RRGGBBAA\", got {s['color']!r}")
        else:
            raise ValueError(f"{where}.shadow must be a preset name or an object {{x, y, blur, color}}")
    return st


def _px(v) -> str:
    """CSS length without a trailing .0 (900 -> '900px', 1.5 -> '1.5px')."""
    return f"{float(v):g}px"


def resolve(default: dict | None, take: dict | None) -> dict:
    """Effective style of one take as the `s` object engine.js reads: {"y": px, "size": px,
    "outline": "<-webkit-text-stroke>", "shadow": "<text-shadow>"}, only the fields set by the
    edit. takes[].caption replaces captions.style field by field (an outline/shadow object is
    replaced whole, not merged)."""
    st = {**(default or {}), **(take or {})}
    out = {}
    if "y" in st:
        out["y"] = st["y"]
    if "size" in st:
        out["size"] = st["size"]
    if "outline" in st:
        o = st["outline"]
        # "none" is an explicit 0 stroke: it must also beat an outline of the video's scene.css
        out["outline"] = "0px transparent" if o == "none" else f"{_px(o['width'])} {o.get('color', DEFAULT_OUTLINE_COLOR)}"
    if "shadow" in st:
        s = st["shadow"]
        out["shadow"] = SHADOW_PRESETS[s] if isinstance(s, str) else \
            f"{_px(s.get('x', 0))} {_px(s.get('y', 0))} {_px(s.get('blur', 0))} {s.get('color', DEFAULT_SHADOW_COLOR)}"
    return out


def has_styles(ed) -> bool:
    """True when the edit sets any caption placement or style (global or per take)."""
    return bool((ed.data.get("captions") or {}).get("style")) or any(getattr(k, "caption", None) for k in ed.takes)


def take_styles(ed) -> dict:
    """{take id: resolved style} for the takes whose effective style is not empty."""
    default = (ed.data.get("captions") or {}).get("style")
    out = {}
    for k in ed.takes:
        s = resolve(default, getattr(k, "caption", None))
        if s:
            out[k.id] = s
    return out


def take_at(ed, t: float):
    """The take whose output span holds time t (a caption group's first word), or None.
    Caption word times are rounded to 0.01 s while cuts fall on frames, so the first word of a take
    can read up to 5 ms before its cut (real Pixel, R9 at frame 523 = 17.4333 s, word at 17.43): it
    went to the previous take and got R8's caption.y. A word within half a frame of a cut belongs
    to the take that starts there."""
    tol = 0.5 / getattr(ed, "fps", 30)
    hit = None
    for k in ed.takes:
        if k.out - tol <= t < k.out_end + 1e-6:
            hit = k              # later takes win: the cut itself is the next take's first instant
    return hit


def apply_to_caps(ed, caps: list[dict]) -> list[dict]:
    """Caption groups with `s` set from their take's effective style. Groups of takes without a
    style are returned untouched (no `s` key), so the engine leaves their DOM as the template
    and scene.css make it."""
    styles = take_styles(ed)
    out = []
    for g in caps:
        k = take_at(ed, g["w"][0][1]) if g.get("w") else None
        s = styles.get(k.id) if k is not None else None
        g = {key: v for key, v in g.items() if key != "s"}
        out.append({**g, "s": s} if s else g)
    return out


def effective_y(ed, take_id: str, template_y: float = 1180.0) -> float:
    """Caption centre requested for a take (its style, else captions.style, else the template's).
    A scene.css that moves #cap is not seen here: callers that need the real position read the
    probed rects."""
    k = ed.take(take_id)
    s = resolve((ed.data.get("captions") or {}).get("style"), getattr(k, "caption", None))
    return float(s.get("y", template_y))
