"""Background behind the caption, per caption group (review.py; warnings only).

Cygana «site feito por IA» (07-08/12/2026): white caption words over the text of a website («são
simples» over «Maria S.») still fought for the reading after the outline; Shiva Switch parte 2
(09/12): at y 690 the caption sat on a light wall with little contrast. Nothing measured it, so it
was only seen in the previews.

For every caption group (a run of frames where the #cap unit of rects.json keeps its text) a few
frames of base.mp4 (the plate under the interface) are read inside the caption box, padded by PAD
px, at 1/3 size (capface.decode_frames). The template caption is white with a dark shadow; the
rules below are heuristics calibrated on the approved videos of 30/11-09/12 (camera videos: 0-2
flagged groups each, except the white walls and shirts of IRISAC; the Cygana site: the groups
over the testimonials and the «Sobre» text):

- «claro»: WCAG ratio between white text and the MEDIAN background luminance under CONTRAST_MIN
  (1.6:1, median luma ~203 and up): a white wall, a white shirt, a light site section. The p90
  was too strict: a camera shot always has some bright area behind a 700 px line;
- «carregado»: luma standard deviation and mean absolute gradient both over STD_BUSY and
  EDGE_BUSY (site text, cables, a bookshelf), or bright strokes (p98 >= STROKE_P98) over a dark
  median (p50 <= STROKE_P50): the white text of a dark site behind white caption words («são
  simples» over «Maria S.»), which a 1/3-size gradient blurs away.

Frames where the caption box overlaps another interface unit (a card, a plate, the CTA) are not
measured: there the caption sits over the overlay, not over the base. Each flagged group gets a
suggestion that follows the caption style of its take (capstyle.resolve): the outline (and the
strong shadow) when the take has none; when it already has them, a caption centre y inside the
safe band whose background measured better on the same frames, or the translucent box behind
each word (`box` in takes[].caption or captions.style, capstyle.py). Groups whose take already
has a box are measured but never flagged (row "box": true). Check the face (capface) before
moving the caption.

The text colour is the caption's own (`color`, and the keyword's when it has no pill): white and light words are
flagged over a light background («claro»), dark ones over a dark background («escuro»). With a `color` AND a `box`,
the words are measured over the box, which then may be the problem («caixa»).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import capface
import capstyle

PAD = 16                   # px of background around the caption ink box (outline, shadow, descenders)
CONTRAST_MIN = 1.6         # white text vs the median background luminance (luma ~203 and up)
STROKE_P98 = 235.0         # bright strokes (p98 luma) behind the caption ...
STROKE_P50 = 80.0          # ... over a dark background: white text of a site, a lamp
STD_BUSY = 45.0            # luma standard deviation (0-255) of a busy background
EDGE_BUSY = 12.0           # mean |gradient| (luma per analysis px, 1/3 size) of a busy background
MIN_FRAMES = 6             # a caption group shorter than this (0.2 s at 30 fps) is not measured
SAMPLES = 3                # frames per group
Y_STEP = 20                # candidate caption centres for the suggestion
BOX_CONTRAST_MIN = 3.0     # chosen text colour over its own box, or over the pill of `keyword` (WCAG large text)
OVER_UI = ("ui", "backdrop", "cta", "endcard", "decor")


# ---------------------------------------------------------------- pure

def caption_groups(rects: dict, min_frames: int = MIN_FRAMES) -> list[dict]:
    """Runs of contiguous frames with the same caption text (#cap unit, text hash u[7]).
    [{"frames": [...], "text": 40-char sample, "boxes": {frame: [x0, y0, x1, y1]}}]"""
    frames = rects.get("rects") or {}
    out, cur, prev = [], None, None
    for f in sorted(frames, key=int):
        fi = int(f)
        cap = next((u for u in frames[f] if u[1] == "caption"), None)
        key = None if cap is None else (cap[7] if len(cap) > 7 else cap[6])
        if cur is not None and (key != cur["key"] or prev is None or fi != prev + 1):
            out.append(cur); cur = None
        if key is not None:
            if cur is None:
                cur = {"key": key, "text": cap[6], "frames": [], "boxes": {}}
            cur["frames"].append(fi)
            cur["boxes"][fi] = [int(v) for v in cap[2:6]]
        prev = fi
    if cur is not None:
        out.append(cur)
    return [{k: v for k, v in g.items() if k != "key"} for g in out if len(g["frames"]) >= min_frames]


def over_ui(units: list, box) -> bool:
    """True when the caption box overlaps another visible interface unit in that frame."""
    for u in units:
        if u[1] in OVER_UI and min(box[2], u[4]) > max(box[0], u[2]) and min(box[3], u[5]) > max(box[1], u[3]):
            return True
    return False


def luminance(y: np.ndarray) -> np.ndarray:
    """Relative luminance of gamma-encoded luma 0-255 (sRGB/BT.709 transfer)."""
    c = y / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def contrast_white(y_p90: float) -> float:
    return round(1.05 / (float(luminance(np.array(y_p90))) + 0.05), 2)


def hex_luminance(color: str) -> float:
    r, g, b = (float(luminance(np.array(float(int(color[i:i + 2], 16))))) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a: float, b: float) -> float:
    """WCAG contrast of two relative luminances."""
    return round((max(a, b) + 0.05) / (min(a, b) + 0.05), 2)


def text_colors(style: dict) -> list[str]:
    """The colours of the words drawn straight on the picture, from the edit's style (not resolved). Empty when the
    edit sets none: the template's white, measured as always."""
    kw = style.get("keyword") or {}
    out = ([style["color"]] if "color" in style else []) + ([kw["color"]] if kw.get("look") == "text" else [])
    return out + ["#FFFFFF"] if out and "color" not in style else out


def color_issue(st: dict, colors: list[str], box: dict | None) -> tuple[float, str | None]:
    """(contrast of the worst word colour, issue) for a caption with colours of its own."""
    back = float(luminance(np.array(st["p50"])))
    if box is not None:
        b = {**capstyle.BOX_DEFAULTS, **box}
        # mixed in encoded values, as the browser does
        mix = [int(b["color"][i:i + 2], 16) * b["opacity"] + st["p50"] * (1 - b["opacity"]) for i in (1, 3, 5)]
        back = float(sum(w * float(luminance(np.array(v))) for w, v in zip((0.2126, 0.7152, 0.0722), mix)))
    worst = min(colors, key=lambda c: ratio(hex_luminance(c), back))
    contrast = ratio(hex_luminance(worst), back)
    if box is not None:
        return contrast, "caixa" if contrast < BOX_CONTRAST_MIN else None
    if contrast < CONTRAST_MIN:
        return contrast, "claro" if back > 0.18 else "escuro"
    if hex_luminance(worst) > 0.18:
        return contrast, issue({**st, "contrast": contrast})
    # bright strokes under dark words are not the white-on-white problem of `issue`: only the busy rule applies
    return contrast, "carregado" if st["std"] >= STD_BUSY and st["edge"] >= EDGE_BUSY else None


def pill_warnings(ed) -> list[str]:
    """Keyword pills whose chosen colours cannot be read (both ends known: `color` and the ink)."""
    default, out = (ed.data.get("captions") or {}).get("style") or {}, []
    for k in ed.takes:
        kw = {**default, **(k.caption or {})}.get("keyword") or {}
        if k.audio != "voice" or kw.get("look") != "pill" or "color" not in kw:
            continue
        c = ratio(hex_luminance(kw.get("ink", "#FFFFFF")), hex_luminance(kw["color"]))
        if c < BOX_CONTRAST_MIN:
            out.append(f"pílula da palavra-chave no trecho {k.id}: contraste {c:.1f}:1 entre o texto e a cor (mínimo "
                       f"{BOX_CONTRAST_MIN:.0f}:1); troque keyword.ink ou keyword.color")
    return out


def region_stats(img: np.ndarray, box, step: int = capface.STEP, pad: int = PAD) -> dict | None:
    """Background numbers of the caption box (output px) in one RGB image at 1/step size."""
    h, w = img.shape[:2]
    x0, y0 = max(0, int((box[0] - pad) // step)), max(0, int((box[1] - pad) // step))
    x1, y1 = min(w, int(-(-(box[2] + pad) // step))), min(h, int(-(-(box[3] + pad) // step)))
    if x1 - x0 < 3 or y1 - y0 < 3:
        return None
    f = img[y0:y1, x0:x1].astype(np.float32)
    y = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    gx, gy = np.abs(np.diff(y, axis=1)), np.abs(np.diff(y, axis=0))
    p50, p90, p98 = (float(v) for v in np.percentile(y, [50, 90, 98]))
    return {"p50": round(p50, 1), "p90": round(p90, 1), "p98": round(p98, 1), "contrast": contrast_white(p50), "std": round(float(y.std()), 1),
            "edge": round(float((gx.mean() + gy.mean()) / 2), 1)}


def combine(samples: list[dict]) -> dict:
    # (p50, p90 and p98 of the luma, contrast of white text over the p50, std, edge)
    """Median of the per-frame numbers of one group."""
    keys = ("p50", "p90", "p98", "contrast", "std", "edge")
    return {k: round(float(np.median([s[k] for s in samples])), 2 if k == "contrast" else 1) for k in keys}


def issue(st: dict) -> str | None:
    """'claro' (low contrast with white text), 'carregado' (busy background) or None."""
    if st["contrast"] < CONTRAST_MIN:
        return "claro"
    if (st["std"] >= STD_BUSY and st["edge"] >= EDGE_BUSY) or (st["p98"] >= STROKE_P98 and st["p50"] <= STROKE_P50):
        return "carregado"
    return None


def score(st: dict) -> float:
    """Lower is better: how far a background is from the limits (used to rank candidate rows)."""
    return max(0.0, CONTRAST_MIN - st["contrast"]) * 30 + max(0.0, st["std"] - STD_BUSY / 2) + max(0.0, st["edge"] - EDGE_BUSY / 2) * 2


# ---------------------------------------------------------------- check

def take_at_frame(ed, f: int):
    return capstyle.take_at(ed, f / ed.fps)


BOX_HINT = ("caixa escura translúcida atrás de cada palavra: \"box\": {\"opacity\": 0.55} em takes[].caption "
            "(ou captions.style; capstyle.py)")


def suggestion(style: dict, better_y: int | None) -> str:
    if style.get("_issue") == "caixa":
        return "a cor da legenda some na própria caixa: troque \"color\" ou \"box\" em takes[].caption (ou captions.style)"
    has_outline = "outline" in style and not style["outline"].startswith("0px")
    if not has_outline:
        return ("contorno: \"outline\": {\"width\": 1.5} e \"shadow\": \"strong\" em takes[].caption "
                "(ou captions.style)")
    if better_y is not None:
        return (f"posição: \"y\": {better_y} em takes[].caption (fundo mais limpo nos mesmos quadros; confira o rosto), "
                f"ou {BOX_HINT}")
    return f"{BOX_HINT}: o contorno não bastou e não há faixa limpa na área segura"


def check(ed, work: Path, rects: dict | None, dests, decode=None) -> dict:
    """{"checked", "reason"?, "groups": [...], "lines": [warning per take]}. `decode` replaces
    capface.decode_frames in tests."""
    base = work / "base.mp4"
    if rects is None:
        return {"checked": False, "reason": "sem rects.json", "groups": [], "lines": []}
    if not base.exists():
        return {"checked": False, "reason": "sem base.mp4", "groups": [], "lines": []}
    decode = decode or capface.decode_frames
    frames = rects.get("rects") or {}
    groups = caption_groups(rects)
    plan = []
    for g in groups:
        ok = [f for f in g["frames"] if not over_ui(frames.get(str(f), []), g["boxes"][f])]
        k = take_at_frame(ed, g["frames"][0])
        if k is None or not ok:
            continue
        plan.append((g, k, capface.sample(ok, SAMPLES)))
    if not plan:
        return {"checked": True, "groups": [], "lines": pill_warnings(ed)}
    by_take: dict[str, list[int]] = {}
    for _, k, fs in plan:
        by_take.setdefault(k.id, []).extend(fs)
    imgs = decode(base, list(by_take.values()), ed.fps)
    default = (ed.data.get("captions") or {}).get("style")
    top, bottom = capface.safe_band(dests)
    out, flagged = [], {}
    for g, k, fs in plan:
        samples = [s for s in (region_stats(imgs[f], g["boxes"][f]) for f in fs if f in imgs) if s]
        if not samples:
            continue
        st = combine(samples)
        style = capstyle.resolve(default, k.caption)
        # with a box (captions.style / takes[].caption) the words sit on their own dark background
        written = {**(default or {}), **(k.caption or {})}
        kind = None if "box" in style else issue(st)
        if colors := text_colors(written):
            st["contrast"], kind = color_issue(st, colors, written["box"] if "box" in style else None)
            style = {**style, "_issue": kind}
        box = g["boxes"][fs[0]]
        row = {"take": k.id, "start": round(g["frames"][0] / ed.fps, 2), "end": round((g["frames"][-1] + 1) / ed.fps, 2),
               "text": g["text"], "y": int(round((box[1] + box[3]) / 2)), **st, "issue": kind,
               **({"box": True} if "box" in style else {})}
        if kind:
            # the search for a cleaner row measures white text: with another colour it could point the wrong way
            row["suggest"] = suggestion(style, None if colors else _better_y(imgs, g, fs, top, bottom))
            flagged.setdefault(k.id, []).append(row)
        out.append(row)
    lines = []
    for tid, rows in flagged.items():
        total = sum(1 for r in out if r["take"] == tid)
        what = ", ".join(f"«{r['text']}» ({r['issue']}, "
                         f"contraste {r['contrast']:.1f}:1, desvio {r['std']:.0f})" for r in rows[:3])
        more = f" e mais {len(rows) - 3}" if len(rows) > 3 else ""
        lines.append(f"legenda sobre {_ground(rows)} no trecho "
                     f"{tid}: {len(rows)} de {total} grupo(s) ({what}{more}); sugestão: {rows[0]['suggest']}")
    return {"checked": True, "groups": out, "lines": lines + pill_warnings(ed)}


def _ground(rows: list[dict]) -> str:
    kinds = {r["issue"] for r in rows}
    if kinds == {"caixa"}:
        return "a própria caixa"
    return f"fundo {kinds.pop() if len(kinds) == 1 else 'carregado'}"


def _better_y(imgs: dict, g: dict, fs: list[int], top: int, bottom: int) -> int | None:
    """Caption centre inside the safe band whose background passes on the same sampled frames and
    scores best (closest to the current row on ties); None when no row passes."""
    box = g["boxes"][fs[0]]
    hh = (box[3] - box[1]) / 2
    cur = (box[1] + box[3]) / 2
    best = None
    for c in range(int(top + hh + PAD), int(bottom - hh - PAD) + 1, Y_STEP):
        ss = [s for s in (region_stats(imgs[f], [box[0], c - hh, box[2], c + hh]) for f in fs if f in imgs) if s]
        if not ss:
            continue
        cst = combine(ss)
        if issue(cst):
            continue
        key = (round(score(cst), 1), abs(c - cur))
        if best is None or key < best[0]:
            best = (key, c)
    return None if best is None else int(best[1])
