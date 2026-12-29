"""Site pages under the overlay (2026-12-10, Cygana react «site feito por IA», frentes A and B).

A react plate shows a website scrolling full screen (renderer/site.cjs scroll). The site tool writes
<id>.scroll.json (clipforge.site-scroll v1) next to the video: the scrollY of every frame, the
target boxes and the text boxes of the page. edit.json `overlay.data` hands those files to the
page, under the id of the source that shows the site; this module is the Python side of
template/scenes/page.js:

- load_pages / page_takes: what build.py writes to overlay/data.js (window.DATA, window.DATA_TAKES);
- Mapper / source_frame / text_boxes: the page px -> output px mapping of Scenes.page, frame by
  frame (tests/test_page_data.py keeps both sides equal);
- check: overlay elements (rects.json, roles ui and cta) over the site's text for 0.2 s or more,
  the review.py warning that Scenes.avoid answers (frente B, item 6).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
from media import media_cache

SCHEMA = "clipforge.site-scroll"
CHECKED_ROLES = ("ui", "cta")   # captions and data-safe="decor" (outlines drawn around the text) stay out
MIN_SECONDS = 0.2               # same as the safe zones: entry and exit motion is not a finding
MIN_OVERLAP = 4                 # px of overlap, in both directions, that counts as covering


def load_pages(ed: adlib.Edit) -> dict:
    """{name: parsed JSON} of edit.json overlay.data (adlib.validate_overlay_data). A missing file
    or invalid JSON is an error naming the entry."""
    out = {}
    declared = (ed.data.get("overlay") or {}).get("data") or {}
    for sid, s in ed.sources.items():
        # sources.<id>.kind "site": its scroll.json is the page of that source, without an overlay.data entry
        if getattr(s, "kind", None) == "site" and sid not in declared:
            p = s.path.with_name(s.path.stem + ".scroll.json")
            if not p.is_file():
                # review.py of a work folder built before the cache moved: read the old folder, as media_cache does
                p = media_cache.lookup(Path("site") / p.name)
            if not p.is_file():
                if not any(k.video_source == sid for k in ed.takes):
                    continue
                raise FileNotFoundError(f"sources.{sid}: {p} not found; run the build (it records the site) first")
            out[sid] = json.loads(p.read_text(encoding="utf-8"))
    for name, rel in declared.items():
        p = ed.rel(rel)
        if not p.is_file():
            raise FileNotFoundError(f"overlay.data.{name}: {p} not found")
        try:
            out[name] = json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ValueError(f"overlay.data.{name}: {p} is not valid JSON ({e})") from None
    return out


def is_page(doc) -> bool:
    return isinstance(doc, dict) and doc.get("schema") == SCHEMA


def page_takes(ed: adlib.Edit, data: dict) -> dict:
    """window.DATA_TAKES: for every take whose IMAGE source (takes[].picture or its own) has a site
    scroll in DATA under the source id: the page name and the take's effective frame (scale, crop,
    face) and zoom, the values plate_filters.take_video_filter cuts the plate with."""
    out = {}
    for k in ed.takes:
        if is_page(data.get(k.video_source)):
            fr = k.frame
            out[k.id] = {"page": k.video_source, "scale": float(fr["scale"]), "cropX": int(fr["cropX"]),
                         "cropY": int(fr["cropY"]), "face": [float(v) for v in fr["face"]], "zoom": float(k.zoom)}
    return out


class Mapper:
    """Page px CSS -> output px for one take (Scenes.page mapper): the plate shows the page 1080 px
    wide, then the take's frame (scale, crop) and zoom (punch-in around frame.face)."""

    def __init__(self, doc: dict, take: dict):
        self.k = 1080 / doc["viewport"]["width"]
        self.scale, self.cx, self.cy = take["scale"], take["cropX"], take["cropY"]
        self.zx = self.zy = 1.0
        self.ox = self.oy = 0
        z = take["zoom"]
        if abs(z - 1) > 1e-3:
            fx, fy = take["face"]
            self.zx = round(1080 * z / 2) * 2 / 1080
            self.zy = round(1920 * z / 2) * 2 / 1920
            self.ox, self.oy = math.trunc(fx * z - fx), math.trunc(fy * z - fy)

    def x(self, px: float) -> float:
        return (px * self.k * self.scale - self.cx) * self.zx - self.ox

    def y(self, py: float) -> float:
        return (py * self.k * self.scale - self.cy) * self.zy - self.oy


def source_time(ed: adlib.Edit, k: adlib.Take, f: int) -> float:
    """Second of the take's image source at output frame f (engine.js srcTime): real speed, the
    freeze, the ramp (adlib.ramp_times) and the intro lead of the first take."""
    fps = ed.fps
    o = int(round(k.out * fps))
    lf = int(round(ed.lead * fps)) if k is ed.takes[0] else 0
    if k.video_freeze:
        return k.video_start
    ramp = k.video_ramp
    if ramp:
        times = adlib.ramp_times(k.frames + lf, fps, ramp["end"] - k.video_start, ramp["from"], ramp["to"])
        return k.video_start + times[max(0, min(len(times) - 1, f - (o - lf)))]
    return k.video_start + (f - o) / fps


def source_frame(doc: dict, time: float) -> int:
    return max(0, min(doc["frames"] - 1, int(round(time * doc["fps"]))))


def text_boxes(doc: dict, take: dict, frame: int) -> list[tuple[float, float, float, float]]:
    """Output boxes (x0, y0, x1, y1) of the site's text and icons on screen at a frame of the
    page's video (Scenes.page.text)."""
    m, sy, out = Mapper(doc, take), doc["scroll"][frame], []
    for rects, dy in ((doc.get("text") or [], sy), (doc.get("textFixed") or [], 0)):
        for x, y, w, h in rects:
            b = (m.x(x), m.y(y - dy), m.x(x + w), m.y(y + h - dy))
            if b[2] > 0 and b[0] < 1080 and b[3] > 0 and b[1] < 1920:
                out.append(b)
    return out


def _overlaps(a, b) -> bool:
    return min(a[2], b[2]) - max(a[0], b[0]) >= MIN_OVERLAP and min(a[3], b[3]) - max(a[1], b[1]) >= MIN_OVERLAP


def check(ed: adlib.Edit, rects: dict | None) -> dict | None:
    """Overlay over the site's text (review.py). None when the edit shows no page (review.json then
    keeps its keys); otherwise {"checked", "takes", "hits": [{unit, take, start, end, frames}], "lines"}.
    Only frames of takes with a page are looked at, and only units with role ui or cta."""
    try:
        data = load_pages(ed)
    except (OSError, ValueError) as e:
        return {"checked": False, "reason": str(e)[:200], "hits": [], "lines": [f"texto do site sob o overlay não conferido: {str(e)[:120]}"]}
    takes = page_takes(ed, data)
    if not takes:
        return None
    if rects is None:
        return {"checked": False, "reason": "sem rects.json", "takes": sorted(takes), "hits": [], "lines": []}
    frames = rects.get("rects") or {}
    fps = ed.fps
    runs: dict[tuple, list] = {}
    for k in ed.takes:
        info = takes.get(k.id)
        if not info:
            continue
        doc = data[info["page"]]
        f0, f1 = int(round(k.out * fps)), int(round(k.out_end * fps))
        for f in range(f0, f1):
            units = [u for u in frames.get(str(f), []) if u[1] in CHECKED_ROLES]
            if not units:
                continue
            boxes = text_boxes(doc, info, source_frame(doc, source_time(ed, k, f)))
            for u in units:
                box = tuple(u[2:6])
                if any(_overlaps(box, b) for b in boxes):
                    rs = runs.setdefault((u[0], k.id), [])
                    if rs and rs[-1][1] == f - 1:
                        rs[-1][1] = f
                    else:
                        rs.append([f, f])
    hits = []
    for (unit, tid), rs in runs.items():
        for a, b in rs:
            if (b - a + 1) / fps >= MIN_SECONDS - 1e-9:
                hits.append({"unit": unit, "take": tid, "start": round(a / fps, 2), "end": round((b + 1) / fps, 2), "frames": b - a + 1})
    hits.sort(key=lambda h: (h["start"], h["unit"]))
    lines = [f"overlay sobre texto do site: {h['unit']} {h['start']:.2f}-{h['end']:.2f} s (trecho {h['take']}); "
             f"desloque ou apague com Scenes.avoid" for h in hits]
    return {"checked": True, "takes": sorted(takes), "hits": hits, "lines": lines}
