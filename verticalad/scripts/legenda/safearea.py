"""Safe area of the UI and the captions, shared by preview.py, review.py and build.py.

Pixel «O chamado que todo T.I. recebe» (07/12/2026): the key-frame preview reported one caption
overflow of +9 px in TikTok's button column and the review of the full render five, up to +86 px.
The measure was the same (renderer/probe.js boxes against zones.py), but the preview only probed
~12 key frames: at a take start the caption shows its first word, so the full width of a group
was never seen. Both now read the same per-frame rects of EVERY frame (load_rects: the frames
stage's rects.json, or a probe-only pass of frames.js in seconds) and the same zones.check_rects
rule (0.2 s minimum), so they report the same overflows.

Captions: renderer/capfit.js measures caption groups in the overlay page itself (engine, font,
pill, timeline) over the moments each group is on screen. plan_caption_fit splits a group that
enters a covered zone at word boundaries, choosing the break that leaves the smaller overflow and
then the narrower parts, recursively. Groups only get split: `|` breaks of the take text and the
maxWords limit stay satisfied and `*` keywords keep their word. With captions.fitSafe (opt-in in
edit.json) the overlay stage applies the plan to overlay/captions.js; without it preview/review
only warn and suggest the break (caption_advice). A full-width zone (top/bottom band) cannot be
fixed by breaking, and neither can a single word: those are reported, never "fixed".
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import module_home
from formats import zones
from media import media_tools


PUNCT = re.compile(r"[.!?,;:…]$")


def renderer_dir() -> Path:
    # read at call time: tests point module_home.MODULE_DIR at a copy of the module
    return module_home.MODULE_DIR / "renderer"


# ---------------------------------------------------------------- per-frame rects (all frames)

def load_rects(ed, work: Path, rv: Path, warnings: list, renderer: Path | None = None) -> dict | None:
    """rects.json of the frames stage when it is newer than the overlay, else the probe of a
    previous preview/review (rv/rects.json) when it is newer, else a probe-only pass of frames.js
    over every frame (render(t) without screenshots: seconds). None when the overlay or the
    renderer is missing (the checks are then skipped or approximated, and say so in `warnings`)."""
    renderer = renderer or renderer_dir()
    ov = work / "overlay" / "overlay.html"
    sources = [ov, work / "overlay" / "timeline.js", work / "overlay" / "timing.js", work / "overlay" / "captions.js",
               work / "overlay" / "data.js"]
    newest = max((f.stat().st_mtime for f in sources if f.exists()), default=0)
    # rv/rects.json is only ever written by the full probe below (the key-frame probe of preview.py
    # goes to preview-rects.json), so a fresh one covers every frame like the frames stage's file
    for built in (work / "rects.json", rv / "rects.json"):
        if built.exists() and built.stat().st_mtime >= newest:
            return json.loads(built.read_text(encoding="utf-8"))
    if not ov.exists():
        warnings.append("áreas seguras e ritmo não medidos: falta overlay/ (rode --stages words,overlay)")
        return None
    if not module_home.renderer_ready(renderer):
        warnings.append(f"áreas seguras e ritmo não medidos: {module_home.renderer_missing(renderer)}")
        return None
    rv.mkdir(parents=True, exist_ok=True)
    out = rv / "rects.json"
    r = subprocess.run(["node", str(renderer / "frames.js"), str(ov), str(rv / "probe"), "--fps", str(ed.fps),
                        "--frames", str(ed.total_frames), "--probe-only", "--rects", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not out.exists():
        warnings.append(f"áreas seguras e ritmo não medidos: frames.js --probe-only falhou ({r.stderr.strip()[-200:]})")
        return None
    media_tools.log(f"probe: {r.stdout.strip().splitlines()[0] if r.stdout.strip() else 'ok'}")
    return json.loads(out.read_text(encoding="utf-8"))


def check(ed, rects: dict, dests) -> tuple[list[dict], list[str]]:
    """(violations, summary lines) with the review rule: zones.check_rects at the edit's fps and
    the 0.2 s minimum. The single check behind preview.json and review.json `safeZones`."""
    v = zones.check_rects(rects, dests, ed.fps)
    return v, zones.summarize(v)


# ---------------------------------------------------------------- caption groups

def read_caps(path: Path) -> list[dict]:
    """window.CAPS of a captions.js (module_home.write_js format)."""
    text = path.read_text(encoding="utf-8")
    return json.loads(text.split("=", 1)[1].strip().rstrip(";"))


def caption_text(g: dict) -> str:
    return " ".join(w[0] for w in g["w"])


def subgroup(g: dict, i0: int, i1: int) -> dict:
    """Words i0..i1 (inclusive) of a caption group as a group of their own: keywords re-indexed,
    the end at the next word's start (or the group's end), exactly what a split leaves."""
    end = g["w"][i1 + 1][1] if i1 + 1 < len(g["w"]) else g["end"]
    out = {"w": [list(w) for w in g["w"][i0:i1 + 1]], "k": [i - i0 for i in g["k"] if i0 <= i <= i1],
           "c": g["c"], "end": round(end, 3)}
    if "s" in g:
        out["s"] = g["s"]          # the take's caption style (capstyle.py): the parts stay where the group was
    return out


def overflow(box, dests, tol: int = zones.TOLERANCE) -> tuple[int, bool]:
    """(deepest penetration in px, True when a full-width zone is involved). A caption box that
    enters only side zones or action columns can be fixed by a narrower line."""
    if box is None:
        return 0, False
    worst, band = 0, False
    for v in zones.frame_violations([["cap", "caption", *box, ""]], dests, tol):
        worst = max(worst, v["px"])
        x0, _, x1, _ = zones.DESTINATIONS[v["dest"]]["zones"][v["zone"]]
        band = band or (x0 == 0 and x1 == zones.W)
    return worst, band


def plan_caption_fit(caps: list[dict], measure, dests) -> list[dict]:
    """For every group whose box enters a covered zone: {"group": index, "text", "px", "parts":
    [(i0, i1), ...], "fixed": bool, "reason"}. `measure(items) -> [box | None]` is capfit.js (or a
    stub in tests); all groups are measured in one call and the sub-ranges of the bad ones in a
    second one."""
    boxes = measure(caps)
    bad = []
    for gi, (g, box) in enumerate(zip(caps, boxes)):
        px, band = overflow(box, dests)
        if px:
            bad.append((gi, px, band))
    keys = [(gi, i0, i1) for gi, _, band in bad if not band
            for i0 in range(len(caps[gi]["w"])) for i1 in range(i0, len(caps[gi]["w"]))
            if not (i0 == 0 and i1 == len(caps[gi]["w"]) - 1)]
    sub = dict(zip(keys, measure([subgroup(caps[gi], i0, i1) for gi, i0, i1 in keys]) if keys else []))

    def box_of(gi, i0, i1):
        return boxes[gi] if (i0, i1) == (0, len(caps[gi]["w"]) - 1) else sub[(gi, i0, i1)]

    def width(b):
        return (b[2] - b[0]) if b else 0

    def split(gi, i0, i1) -> list[tuple[int, int]]:
        if i0 == i1 or not overflow(box_of(gi, i0, i1), dests)[0]:
            return [(i0, i1)]
        # smallest overflow left, then the most balanced parts (a one-word line next to a long one
        # reads worse: «Tá,|mas o que que»), then a break after punctuation, then the earlier one
        best = min(range(i0, i1), key=lambda s: (
            max(overflow(box_of(gi, i0, s), dests)[0], overflow(box_of(gi, s + 1, i1), dests)[0]),
            max(width(box_of(gi, i0, s)), width(box_of(gi, s + 1, i1))),
            0 if PUNCT.search(caps[gi]["w"][s][0]) else 1, s))
        return split(gi, i0, best) + split(gi, best + 1, i1)

    plans = []
    for gi, px, band in bad:
        n = len(caps[gi]["w"])
        if band:
            plans.append({"group": gi, "text": caption_text(caps[gi]), "px": px, "parts": [(0, n - 1)], "fixed": False,
                          "reason": "faixa de cima ou de baixo: quebrar não resolve"})
            continue
        parts = split(gi, 0, n - 1)
        left = max(overflow(box_of(gi, a, b), dests)[0] for a, b in parts)
        plans.append({"group": gi, "text": caption_text(caps[gi]), "px": px, "parts": parts, "fixed": left == 0,
                      "reason": "" if left == 0 else f"uma palavra sozinha ainda passa (+{left} px)"})
    return plans


def apply_caption_fit(caps: list[dict], plans: list[dict]) -> list[dict]:
    """captions with the planned splits applied (groups not in `plans` are kept as they are)."""
    by_group = {p["group"]: p["parts"] for p in plans}
    out = []
    for gi, g in enumerate(caps):
        parts = by_group.get(gi, [(0, len(g["w"]) - 1)])
        out += [g] if len(parts) == 1 else [subgroup(g, a, b) for a, b in parts]
    return out


def take_of(timing: dict, t: float) -> str | None:
    """Take id of a caption group's first word. Word times are rounded to 0.01 s and cuts fall on
    frames, so a take's first word can read just before its cut: within half a frame it belongs to
    the take that starts there (same rule as capstyle.take_at)."""
    tol = 0.5 / (timing.get("fps") or 30)
    hit = None
    for k in timing.get("takes", []):
        if k["out"] - tol <= t < k["end"] + 1e-6:
            hit = k["id"]
    return hit


def describe(caps: list[dict], plans: list[dict], timing: dict | None = None) -> list[str]:
    """One line per planned group: take, before and after with `|` (the break to write in the
    take text, or what captions.fitSafe does)."""
    lines = []
    for p in plans:
        g = caps[p["group"]]
        tid = take_of(timing or {}, g["w"][0][1])
        after = "|".join(" ".join(w[0] for w in g["w"][a:b + 1]) for a, b in p["parts"])
        head = f"{tid}: " if tid else ""
        if len(p["parts"]) > 1:
            lines.append(f"{head}«{p['text']}» (+{p['px']} px) -> «{after}»" + ("" if p["fixed"] else f" ({p['reason']})"))
        else:
            lines.append(f"{head}«{p['text']}» (+{p['px']} px): {p['reason']}")
    return lines


def capfit_measure(html: Path, scratch: Path, renderer: Path | None = None, what: str = "boxes"):
    """measure(items) for plan_caption_fit, running renderer/capfit.js on the overlay page. `what`: "boxes"
    (clipped to the frame) or "lines" ([x0, x1] of the whole line, past the frame too)."""
    renderer = renderer or renderer_dir()

    def measure(items: list[dict]) -> list:
        if not items:
            return []
        if not module_home.renderer_ready(renderer):
            raise RuntimeError(module_home.renderer_missing(renderer))
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            src, dst = Path(tmp) / "groups.json", Path(tmp) / "boxes.json"
            src.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(["node", str(renderer / "capfit.js"), str(html), "--in", str(src), "--out", str(dst)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode != 0 or not dst.exists():
                raise RuntimeError(f"capfit.js failed ({r.returncode}): {r.stderr.strip()[:400]}")
            boxes = json.loads(dst.read_text(encoding="utf-8"))[what]
        if len(boxes) != len(items):
            raise RuntimeError(f"capfit.js measured {len(boxes)} groups, expected {len(items)}")
        return boxes
    return measure


def caption_advice(ed, work: Path, dests, violations: list[dict]) -> list[str]:
    """Warning lines that suggest the caption breaks, for preview.py and review.py: only when the
    rect check found a caption overflow, measured with capfit.js. Never changes a file."""
    if not any(v["role"] == "caption" for v in violations):
        return []
    caps_js, html = work / "overlay" / "captions.js", work / "overlay" / "overlay.html"
    if not caps_js.exists() or not html.exists():
        return []
    caps = read_caps(caps_js)
    try:
        plans = plan_caption_fit(caps, capfit_measure(html, work / "review"), dests)
    except RuntimeError as e:
        return [f"quebra de legenda não sugerida: {e}"]
    timing = json.loads((work / "timing.js").read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";")) \
        if (work / "timing.js").exists() else {}
    lines = [f"legenda fora da área segura, quebra sugerida: {line}" for line in describe(caps, plans, timing)]
    if lines and (ed.data.get("captions") or {}).get("fitSafe") is not True:
        lines.append("para aplicar: quebre com | no text do trecho ou use \"captions\": {\"fitSafe\": true} no edit.json")
    return lines


def cut_captions(ed, caps: list[dict], html: Path, scratch: Path) -> list[str]:
    """Warning lines of the words stage: groups whose line leaves the sides of the 1080 px frame, with the break
    that fits the safe area."""
    spans = capfit_measure(html, scratch, what="lines")(caps)
    wide = [(g, s) for g, s in zip(caps, spans) if s and (s[0] < 0 or s[1] > zones.W)]
    cut = [g for g, _ in wide]
    if not cut:
        return []
    plans = {p["group"]: p for p in plan_caption_fit(cut, capfit_measure(html, scratch), zones.destinations_of(ed))}
    timing = {"fps": ed.fps, "takes": [{"id": k.id, "out": k.out, "end": k.out_end} for k in ed.takes]}
    lines = []
    for i, (g, span) in enumerate(wide):
        start = g["w"][0][1]
        line = f"! legenda sai da tela: {take_of(timing, start) or '?'}, {start:.2f} a {g['end']:.2f} s, «{caption_text(g)}» tem {span[1] - span[0]:.0f} px (a tela tem {zones.W})"
        parts = plans[i]["parts"] if i in plans else []
        if len(parts) > 1:
            line += " -> «" + "|".join(" ".join(w[0] for w in g["w"][a:b + 1]) for a, b in parts) + "»"
        lines.append(line)
    lines.append("para corrigir: quebre com | no text do trecho ou use \"captions\": {\"fitSafe\": true} no edit.json")
    return lines


def fit_overlay_captions(ed, work: Path) -> list[str]:
    """captions.fitSafe in the overlay stage: measure overlay/captions.js in the overlay page and
    rewrite it with the planned splits. work/captions.js (the words stage's groups) is left as
    the words stage wrote it, so re-running the stage starts from the same groups. Returns the
    log lines."""
    ov = work / "overlay"
    caps = read_caps(ov / "captions.js")
    plans = plan_caption_fit(caps, capfit_measure(ov / "overlay.html", work / ".build-cache"), zones.destinations_of(ed))
    if not plans:
        return ["captions.fitSafe: todas as legendas cabem na área segura"]
    module_home.write_js(ov / "captions.js", "CAPS", apply_caption_fit(caps, plans))
    timing = json.loads((work / "timing.js").read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))
    return [("captions.fitSafe: " if p["fixed"] else "! captions.fitSafe: ") + line
            for p, line in zip(plans, describe(caps, plans, timing))]


# ---------------------------------------------------------------- free box of a card (2026-12-09)

def free_boxes(rects: dict, violations: list[dict], dests, fps: int | None = None) -> list[dict]:
    """For every element (not the caption: it has caption_advice) that leaves the safe area: its
    box over the frames it is out (the union of its rects.json boxes in those runs) and the largest
    box allowed at that height (zones.free_box). One entry per element: {unit, role, start, end,
    box, free}. IRISAC «O desconto das duas» (09/12): three rounds of preview to fit the panel,
    by trial, because the warning named the zone hit and not the rectangle left free."""
    fps = fps or int(rects.get("fps", 30))
    frames = rects.get("rects") or {}
    runs: dict[tuple, list] = {}
    for v in violations:
        if v["role"] != "caption":
            runs.setdefault((v["unit"], v["role"]), []).append(v)
    out = []
    for (unit, role), vs in runs.items():
        box = None
        for v in vs:
            for f in range(int(round(v["start"] * fps)), int(round(v["end"] * fps))):
                for u in frames.get(str(f), []):
                    if u[0] == unit:
                        b = list(u[2:6])
                        box = b if box is None else [min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3])]
        if box is not None:
            out.append({"unit": unit, "role": role, "start": min(v["start"] for v in vs), "end": max(v["end"] for v in vs),
                        "box": box, "free": zones.free_box(box, dests)})
    return out


def free_box_lines(entries: list[dict]) -> list[str]:
    """«elemento chat 3.10-9.40 s (x 44-1004 × y 860-1240): maior caixa permitida em y 860–1240: x 120–760 (640 px)»."""
    lines = []
    for e in entries:
        b, f = e["box"], e["free"]
        head = (f"{zones.ROLE_PT.get(e['role'], e['role'])} {e['unit']} {e['start']:.2f}-{e['end']:.2f} s "
                f"(x {b[0]}–{b[2]} × y {b[1]}–{b[3]})")
        if f["y"] is None or f["x"] is None:
            lines.append(f"{head}: está numa faixa coberta; a faixa livre vai de y {f['yFree'][0]} a {f['yFree'][1]}")
            continue
        (y0, y1), (x0, x1) = f["y"], f["x"]
        tail = f"; a faixa livre vai de y {f['yFree'][0]} a {f['yFree'][1]}" if f["clipped"] else ""
        lines.append(f"{head}: maior caixa permitida em y {y0}–{y1}: x {x0}–{x1} ({x1 - x0} px){tail}")
    return lines
