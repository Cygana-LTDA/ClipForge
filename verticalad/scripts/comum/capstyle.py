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
- ``size``: font size in px (template 64), 1-1920.
- ``outline``: ``"none"`` or ``{"width": 0-1080 px (> 0), "color": "#RRGGBB" | "#RRGGBBAA"}``
  (colour default black at 85%), drawn with -webkit-text-stroke behind the fill. Keyword pills
  keep no stroke: they have their own background (the Cygana scene.css did the same).
- ``shadow``: a preset (``"default"`` = the template's own shadow, ``"soft"``, ``"strong"`` =
  the Cygana v002 shadow approved for white text over a website, ``"none"``) or
  ``{"x", "y": -1080..1080 px, "blur": 0..1080 px, "color": "#RRGGBB" | "#RRGGBBAA"}``.
- ``box`` (2026-12-10): ``"none"`` or ``{"color": "#RRGGBB", "opacity": 0-1 (> 0), "padding": 0-1080 px,
  "radius": 0-1080 px}`` (defaults black, 0.55, 8 px, 12 px): a translucent box behind EACH caption
  word (engine.js sets it inline on the word spans), for a caption over a light or busy background
  that the outline did not fix (capcontrast.py suggests it). Keyword pills keep their own
  background. ``"none"`` in takes[].caption turns a box of captions.style off for the take.

The rest of the look (2026-12-23; before, white bold centred words that pop one by one were the only caption):

- ``color``: ``"#RRGGBB"`` of the words (template white). capcontrast.py measures with it.
- ``weight``: font weight 100-900 (template 800); the kit's font must have it.
- ``case``: ``"upper"``, ``"lower"`` or ``"none"`` (as written).
- ``align``: ``"center"`` (template), ``"left"`` or ``"right"``, and ``x``: the output column of that edge or
  centre (0-1080; without it 540, 120 and 780, the sides of the area safe in every destination).
- ``enter``: ``"pop"`` (template: each word grows in as it is spoken), ``"fade"`` and ``"cut"`` (each word, without
  movement) or ``"group"`` (the whole group with its first word).
- ``keyword``: ``{"look": "pill", "color", "ink", "radius"}`` (background, text and corner of the pill; absent ones stay
  the kit's) or ``{"look": "text", "color"}``: the keyword only changes colour, with no pill.

`takes[].caption.faceChecked` ({"by", "at", "note"?}) is not a style: split_face_checked takes it
out before validation and capface.py reports the take as checked instead of warning.

`takes[].caption.hide` (true/false) hides the caption of one take: the overlay stage drops its
groups from overlay/captions.js (drop_hidden), so engine.js shows no caption there, the probe
measures none, and the safe-zone and caption-over-face checks have nothing to check in it. For
speech read from a screen or a chat bubble (IRISAC «O desconto das duas», 09/12: hidden by hand in
timeline.js). The take text stays the approved speech: review.py still compares the voice with it.

build.py's overlay stage resolves the fields per caption group (resolve/apply_to_caps) and writes
them as ``s`` into overlay/captions.js only when the edit has any of them, so edits without the
fields render byte-identically (timing.js and captions.js unchanged, engine.js does not touch the
DOM). engine.js applies ``s`` inline with priority `important`, so it wins over a scene.css rule
with `!important`. Pure module: no adlib import (adlib imports it to validate).
"""
from __future__ import annotations

import re

STYLE_KEYS = ("y", "size", "outline", "shadow", "box", "color", "weight", "case", "align", "x", "enter", "keyword")
CASES = ("upper", "lower", "none")
ALIGN_X = {"center": 540, "left": 120, "right": 780}      # the default x of each
ENTERS = ("pop", "fade", "cut", "group")
WEIGHT_RANGE = (100, 900)
X_RANGE = (0.0, 1080.0)
KEYWORD_KEYS = {"pill": ("look", "color", "ink", "radius"), "text": ("look", "color")}
KEYWORD_RADIUS = (0.0, 1080.0)
Y_RANGE = (60.0, 1860.0)
# The limits in px are the frame's: a letter taller than its 1920 rows, or a stroke, shadow or box wider than its
# 1080 columns, has nothing left to show. What only makes the caption hard to read is a warning (reading_notes).
SIZE_RANGE = (1.0, 1920.0)
OUTLINE_WIDTH = (0.0, 1080.0)          # exclusive minimum: use "none" for no outline
SHADOW_OFFSET = (-1080.0, 1080.0)
SHADOW_BLUR = (0.0, 1080.0)
READ_SIZE = (24.0, 120.0)              # below, too small on a phone; above, a word of 10 letters is wider than the frame
READ_OUTLINE = 12.0                    # from here the strokes of neighbour letters meet and close the word
READ_OFFSET = 40.0                     # from here the shadow leaves the letter and reads as a second text
READ_PADDING = 40.0                    # from here the box of a word covers the words beside it
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$")
BOX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")       # the alpha is `opacity`
BOX_KEYS = ("color", "opacity", "padding", "radius")
BOX_OPACITY = (0.0, 1.0)               # exclusive minimum: use "none" for no box
BOX_PADDING = (0.0, 1080.0)
BOX_RADIUS = (0.0, 1080.0)
BOX_DEFAULTS = {"color": "#000000", "opacity": 0.55, "padding": 8, "radius": 12}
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
        raise ValueError(f"{where} must be an object {{{', '.join(STYLE_KEYS)}}}")
    unknown = sorted(set(st) - set(STYLE_KEYS))
    if unknown:
        per_take = [x for x in ("faceChecked", "hide") if x in unknown]
        hint = f" ({' and '.join(per_take)} only exist{'s' if len(per_take) == 1 else ''} in takes[].caption)" if per_take else ""
        raise ValueError(f"{where}: unknown field(s) {', '.join(unknown)}; allowed: {', '.join(STYLE_KEYS)}{hint}")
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
    if "box" in st:
        b = st["box"]
        if b != "none":
            if not isinstance(b, dict):
                raise ValueError(f"{where}.box must be \"none\" or an object {{color, opacity, padding, radius}}")
            extra = set(b) - set(BOX_KEYS)
            if extra:
                raise ValueError(f"{where}.box: unknown field(s) {', '.join(sorted(extra))}; allowed: {', '.join(BOX_KEYS)}")
            if "color" in b and not (isinstance(b["color"], str) and BOX_COLOR_RE.match(b["color"])):
                raise ValueError(f"{where}.box.color must be \"#RRGGBB\" (the alpha is box.opacity), got {b['color']!r}")
            if "opacity" in b and not (_num(b["opacity"]) and BOX_OPACITY[0] < b["opacity"] <= BOX_OPACITY[1]):
                raise ValueError(f"{where}.box.opacity must be > 0 and <= 1 (use \"none\" for no box)")
            if "padding" in b and not _in(b["padding"], *BOX_PADDING):
                raise ValueError(f"{where}.box.padding must be {BOX_PADDING[0]:.0f} to {BOX_PADDING[1]:.0f} px")
            if "radius" in b and not _in(b["radius"], *BOX_RADIUS):
                raise ValueError(f"{where}.box.radius must be {BOX_RADIUS[0]:.0f} to {BOX_RADIUS[1]:.0f} px")
    if "color" in st:
        _hex(st["color"], f"{where}.color")
    if "weight" in st and not (isinstance(st["weight"], int) and _in(st["weight"], *WEIGHT_RANGE)):
        raise ValueError(f"{where}.weight must be a whole font weight of {WEIGHT_RANGE[0]}-{WEIGHT_RANGE[1]}, got {st['weight']!r}")
    for key, names in (("case", CASES), ("align", tuple(ALIGN_X)), ("enter", ENTERS)):
        if key in st and not (isinstance(st[key], str) and st[key] in names):
            raise ValueError(f"{where}.{key} must be one of {', '.join(names)}, got {st[key]!r}")
    if "x" in st and not _in(st["x"], *X_RANGE):
        raise ValueError(f"{where}.x must be an output column of {X_RANGE[0]:.0f}-{X_RANGE[1]:.0f} px, got {st['x']!r}")
    if "keyword" in st:
        _validate_keyword(st["keyword"], f"{where}.keyword")
    return st


def _hex(v, where: str) -> None:
    if not (isinstance(v, str) and BOX_COLOR_RE.match(v)):
        raise ValueError(f"{where} must be \"#RRGGBB\", got {v!r}")


def _validate_keyword(kw, where: str) -> None:
    look = kw.get("look") if isinstance(kw, dict) else None
    if not isinstance(look, str) or look not in KEYWORD_KEYS:
        raise ValueError(f"{where} must be {{\"look\": \"pill\", color, ink, radius}} or {{\"look\": \"text\", \"color\": \"#RRGGBB\"}}")
    extra = set(kw) - set(KEYWORD_KEYS[look])
    if extra:
        raise ValueError(f"{where}: unknown field(s) {', '.join(sorted(extra))} for look {look}; allowed: {', '.join(KEYWORD_KEYS[look])}")
    if look == "text" and "color" not in kw:
        raise ValueError(f"{where}.color is required with look text: without it the keyword looks like any other word")
    for key in ("color", "ink"):
        if key in kw:
            _hex(kw[key], f"{where}.{key}")
    if "radius" in kw and not _in(kw["radius"], *KEYWORD_RADIUS):
        raise ValueError(f"{where}.radius must be {KEYWORD_RADIUS[0]:.0f} to {KEYWORD_RADIUS[1]:.0f} px")


def keyword_css(kw: dict | None) -> dict:
    """{"kw": inline CSS of the keyword's span, "kwText": True when it has no pill}. A pill of a chosen colour has
    white ink unless the edit says another: the kit's ink was picked for the kit's colour."""
    if kw is None:
        return {}
    if kw["look"] == "text":
        return {"kw": f"color:{kw['color']}", "kwText": True}
    css = [f"background:{kw['color']};box-shadow:none"] if "color" in kw else []
    if "ink" in kw:
        css.append(f"color:{kw['ink']}")
    elif "color" in kw:
        css.append("color:#fff")
    if "radius" in kw:
        css.append(f"border-radius:{_px(kw['radius'])}")
    return {"kw": ";".join(css)} if css else {}


def box_css(b: dict) -> str:
    """Inline CSS of the box behind each caption word (engine.js puts it in the span's style)."""
    b = {**BOX_DEFAULTS, **b}
    c = b["color"]
    rgb = ",".join(str(int(c[i:i + 2], 16)) for i in (1, 3, 5))
    return f"background:rgba({rgb},{float(b['opacity']):g});padding:{_px(b['padding'])};border-radius:{_px(b['radius'])}"


def _px(v) -> str:
    """CSS length without a trailing .0 (900 -> '900px', 1.5 -> '1.5px')."""
    return f"{float(v):g}px"


def resolve(default: dict | None, take: dict | None) -> dict:
    """Effective style of one take as the `s` object engine.js reads: {"y": px, "size": px,
    "outline": "<-webkit-text-stroke>", "shadow": "<text-shadow>", "box": "<inline CSS of each
    word span>"}, only the fields set by the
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
    if "box" in st and st["box"] != "none":
        # "none" leaves no key: the words are rebuilt per group, so there is nothing to clear
        out["box"] = box_css(st["box"])
    for key in ("color", "weight", "case", "enter"):
        if key in st:
            out[key] = st[key]
    if "align" in st or "x" in st:
        out["align"] = st.get("align", "center")
        out["x"] = st.get("x", ALIGN_X[out["align"]])
    return {**out, **keyword_css(st.get("keyword"))}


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


def reading_notes(ed) -> list[str]:
    """What a chosen style may cost to who reads, one line per value and with its takes. Never an error: the size of a
    caption is the video's choice."""
    default = (ed.data.get("captions") or {}).get("style") or {}
    found: dict[str, list[str]] = {}
    for k in ed.takes:
        st = {**default, **(getattr(k, "caption", None) or {})}
        size, outline, shadow, box = (st.get(key) for key in ("size", "outline", "shadow", "box"))
        notes = []
        if size is not None and size < READ_SIZE[0]:
            notes.append(f"size {_px(size)}: pequena demais para ler no celular (abaixo de {_px(READ_SIZE[0])})")
        if size is not None and size > READ_SIZE[1]:
            notes.append(f"size {_px(size)}: palavra longa sai do quadro (acima de {_px(READ_SIZE[1])})")
        if isinstance(outline, dict) and outline["width"] > READ_OUTLINE:
            notes.append(f"outline {_px(outline['width'])}: as letras se fecham (acima de {_px(READ_OUTLINE)})")
        if isinstance(shadow, dict) and max(abs(shadow.get("x", 0)), abs(shadow.get("y", 0))) > READ_OFFSET:
            notes.append(f"shadow a mais de {_px(READ_OFFSET)} da letra: parece um segundo texto")
        if isinstance(box, dict) and box.get("padding", 0) > READ_PADDING:
            notes.append(f"box.padding {_px(box['padding'])}: a caixa cobre a palavra vizinha (acima de {_px(READ_PADDING)})")
        for note in notes:
            found.setdefault(note, []).append(k.id)
    return [f"legenda, {note}, em {', '.join(ids)}" for note, ids in found.items()]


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


# ---------------------------------------------------------------- takes[].caption.faceChecked

FACE_CHECK_KEYS = ("by", "at", "note")
FACE_CHECK_BY_MAX, FACE_CHECK_NOTE_MAX = 80, 300
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")        # fullmatch; ASCII digits like the C# contract


def validate_face_checked(fc, where: str) -> dict:
    """`{"by": "Leon", "at": "2026-12-09", "note"?: "..."}`: who looked at the frames of the take and
    found the caption clear of the face, and when. Shiva Switch parte 2 (09/12): capface.py took the
    hands for the face and warned «sobre o rosto» on every review of a take whose caption sat on the
    chest. Only per take (a global confirmation would silence takes nobody looked at); `true` is
    refused so the review can say who checked."""
    import datetime
    if not isinstance(fc, dict):
        raise ValueError(f"{where} must be {{\"by\": \"<who checked>\", \"at\": \"YYYY-MM-DD\"}}")
    unknown = sorted(set(fc) - set(FACE_CHECK_KEYS))
    if unknown:
        raise ValueError(f"{where}: unknown field(s) {', '.join(unknown)}; allowed: {', '.join(FACE_CHECK_KEYS)}")
    def text(v, limit: int) -> bool:          # the C# ContractReader.ReadString rules
        return isinstance(v, str) and bool(v.strip()) and len(v) <= limit and "\0" not in v

    if not text(fc.get("by"), FACE_CHECK_BY_MAX):
        raise ValueError(f"{where}.by must be the name of who checked (1-{FACE_CHECK_BY_MAX} characters)")
    at = fc.get("at")
    try:
        ok = isinstance(at, str) and bool(DATE_RE.fullmatch(at)) and datetime.date.fromisoformat(at) is not None
    except ValueError:
        ok = False
    if not ok:
        raise ValueError(f"{where}.at must be the date of the check, YYYY-MM-DD, got {at!r}")
    if "note" in fc and not text(fc["note"], FACE_CHECK_NOTE_MAX):
        raise ValueError(f"{where}.note must be a non-empty text of at most {FACE_CHECK_NOTE_MAX} characters")
    return fc


def split_face_checked(st, where: str) -> tuple[dict, dict | None]:
    """takes[].caption -> (style for validate_style and the overlay, faceChecked or None). The
    confirmation is review metadata: the style returned without it renders exactly as before."""
    if isinstance(st, dict) and "faceChecked" in st:
        fc = validate_face_checked(st["faceChecked"], f"{where}.faceChecked")
        return validate_style({k: v for k, v in st.items() if k != "faceChecked"}, where), fc
    return validate_style(st, where), None


# ---------------------------------------------------------------- takes[].caption.hide

def split_take_caption(st, where: str) -> tuple[dict, dict | None, bool]:
    """takes[].caption -> (style, faceChecked or None, hide). `hide` is true or false (false is the
    same as leaving it out); with true, a style or a faceChecked next to it is an error, because
    nothing is drawn to place or to check."""
    hide = False
    if isinstance(st, dict) and "hide" in st:
        hide = st["hide"]
        if not isinstance(hide, bool):
            raise ValueError(f"{where}.hide must be true or false, got {hide!r}")
        st = {k: v for k, v in st.items() if k != "hide"}
        if hide and st:
            raise ValueError(f"{where}: hide: true hides the caption of the take, so {', '.join(sorted(st))} "
                             "has nothing to place or check; remove it")
    style, fc = split_face_checked(st, where)
    return style, fc, hide


def hidden_takes(ed) -> set[str]:
    """Ids of the takes whose caption is hidden (takes[].caption.hide)."""
    return {k.id for k in ed.takes if getattr(k, "caption_hidden", False)}


def drop_hidden(ed, caps: list[dict]) -> list[dict]:
    """Caption groups without those of hidden takes (the take of a group is the one of its first
    word, as in apply_to_caps)."""
    hidden = hidden_takes(ed)
    if not hidden:
        return caps
    out = []
    for g in caps:
        k = take_at(ed, g["w"][0][1]) if g.get("w") else None
        if k is None or k.id not in hidden:
            out.append(g)
    return out


# ---------------------------------------------------------------- groups over captions.maxWords

def max_words(ed) -> int:
    return int((ed.data.get("captions") or {}).get("maxWords", 3))


def group_limit(ed) -> int:
    """The longest group the words stage makes by itself: captions.joinShort may add one connective."""
    return max_words(ed) + (1 if (ed.data.get("captions") or {}).get("joinShort") is True else 0)


def groups_over_max_words(ed, caps: list[dict]) -> list[dict]:
    """Caption groups with more words than captions.maxWords: [{take, words, text}]. The words
    stage applies maxWords only to takes without `|` marks; a marked group (and a take text with
    no `|`, which is one group per sentence) is kept whole, so approved renders never change.
    Cygana frente A (07/12): «que eu me sinto» went out with 4 words and nothing said so."""
    marked, unmarked, out = max_words(ed), group_limit(ed), []
    for g in caps:
        n = len(g.get("w") or [])
        if n > marked:
            k = take_at(ed, g["w"][0][1])
            if n <= unmarked and k is not None and not k.text:
                continue                       # joinShort's extra word, only in a take the stage grouped
            out.append({"take": k.id if k is not None else None, "words": n, "text": " ".join(w[0] for w in g["w"])})
    return out


def max_words_report(ed, work) -> tuple[dict, list[str]]:
    """({maxWords, over}, warning lines) for preview.py and review.py, from the groups drawn
    (overlay/captions.js: after caption.hide and fitSafe), else the words stage's captions.js.
    Never changes a file: break the group with `|` in the take text, or raise maxWords."""
    import json
    from pathlib import Path
    work = Path(work)
    path = next((p for p in (work / "overlay" / "captions.js", work / "captions.js") if p.exists()), None)
    if path is None:
        return {"maxWords": max_words(ed), "checked": False, "over": []}, []
    text = path.read_text(encoding="utf-8")
    over = groups_over_max_words(ed, json.loads(text.split("=", 1)[1].strip().rstrip(";")))
    lines = [f"{o['take'] or '?'}: grupo de legenda «{o['text']}» com {o['words']} palavras, acima de "
             f"captions.maxWords ({max_words(ed)}); grupos marcados com | não são divididos: quebre com | no "
             "text do trecho ou aceite" for o in over]
    return {"maxWords": max_words(ed), "checked": True, "over": over}, lines
