"""Safe zones of the 1080x1920 frame per destination, and the checks that use them.

Each destination lists the rectangles its interface covers (x0, y0, x1, y1, half-open). Text,
cards, the CTA button and the end-card content must stay out of them. Sources (research
2026-12-02, raw/pesquisas/edicao-de-video-2026-12-02 in the Lotus base):
  reels     organic Reels (approved IRISAC 003 zones): top 220, bottom from y 1500, action column
            x 940+ for y 1000-1500
  meta-ads  Meta Reels ads guide: 14% top (269 px), 35% bottom (672 px, unsafe below y 1248),
            6% each side (65 px)
  tiktok    TikTok templates (measured): top 240, bottom 660, sides 120, right margin 300 from y 840
  shorts    Shorts ads: top 288, bottom 672, left 48, right 192
The area safe for all four at once is x 120-780 x y 288-1248.

Element boxes come from the overlay page itself (renderer/probe.js, written by frames.js
--rects into <work>/rects.json, clipforge.vertical-ad-rects v1). Pure module: no FFmpeg, no build.
"""
from __future__ import annotations

W, H = 1080, 1920
RECTS_SCHEMA = "clipforge.vertical-ad-rects"

DESTINATIONS = {
    "reels": {"label": "Reels", "zones": {
        "top": (0, 0, W, 220), "bottom": (0, 1500, W, H), "actions": (940, 1000, W, 1500)}},
    "meta-ads": {"label": "Meta Ads", "zones": {
        "top": (0, 0, W, 269), "bottom": (0, 1248, W, H), "left": (0, 0, 65, H), "right": (W - 65, 0, W, H)}},
    "tiktok": {"label": "TikTok", "zones": {
        "top": (0, 0, W, 240), "bottom": (0, H - 660, W, H), "left": (0, 0, 120, H), "right": (W - 120, 0, W, H),
        "actions": (W - 300, 840, W, H)}},
    "shorts": {"label": "Shorts", "zones": {
        "top": (0, 0, W, 288), "bottom": (0, 1248, W, H), "left": (0, 0, 48, H), "right": (W - 192, 0, W, H)}},
}
DEFAULT_DESTINATIONS = ("reels", "meta-ads", "tiktok", "shorts")

# Roles written by probe.js. Backdrops (full-screen plates) are not checked; ignored elements
# (data-safe="ignore": cursor, ripple, arrows, the intro phone) are never reported.
CHECKED_ROLES = ("caption", "ui", "cta", "endcard")
ROLE_PT = {"caption": "legenda", "ui": "elemento", "cta": "CTA", "endcard": "tela final"}
TOLERANCE = 2           # px of penetration ignored (anti-aliasing, sub-pixel transforms)
MIN_FRAMES = 6          # an overflow must last 0.2 s at 30 fps: entry/exit animations pass through


def destinations_of(ed_or_list) -> tuple:
    v = getattr(ed_or_list, "destinations", ed_or_list) or DEFAULT_DESTINATIONS
    unknown = [x for x in v if x not in DESTINATIONS]
    if unknown:
        raise ValueError(f"unknown destination(s) {', '.join(unknown)}; use {', '.join(DESTINATIONS)}")
    return tuple(v)


def parse_destinations(text: str | None) -> tuple | None:
    """'reels,tiktok' (CLI override) -> ('reels', 'tiktok'); None/'' -> None (use the edit's)."""
    if not text:
        return None
    return destinations_of([s.strip() for s in text.split(",") if s.strip()])


def unsafe_rects(dests) -> list[tuple[str, str, tuple]]:
    """[(destination, zone name, (x0, y0, x1, y1))] for the selected destinations."""
    return [(d, z, r) for d in destinations_of(dests) for z, r in DESTINATIONS[d]["zones"].items()]


def mask_filter(dests) -> str:
    """FFmpeg chain tinting the covered zones red, for the review sheet and the preview. It works in
    RGBA: drawbox on YUV blends the alpha far too strongly (red@0.28 came out nearly solid red), so
    the zones hid the picture. One destination: 28%; several: 12% each, so a zone that more
    platforms cover is darker and the clear area is safe for every selected destination."""
    rects = unsafe_rects(dests)
    alpha = 0.28 if len(destinations_of(dests)) == 1 else 0.12
    return "format=rgba," + ",".join(f"drawbox=x={x0}:y={y0}:w={x1 - x0}:h={y1 - y0}:color=red@{alpha}:t=fill"
                                     for _, _, (x0, y0, x1, y1) in rects)


def penetration(box, zone) -> int:
    """How deep (px) a box enters a zone: the smaller side of the overlap, 0 when apart."""
    ow = min(box[2], zone[2]) - max(box[0], zone[0])
    oh = min(box[3], zone[3]) - max(box[1], zone[1])
    return int(round(min(ow, oh))) if ow > 0 and oh > 0 else 0


def frame_violations(units: list, dests, tol: int = TOLERANCE) -> list[dict]:
    """Violations of one frame. `units` = [[name, role, x0, y0, x1, y1, text], ...] (rects.json)."""
    out = []
    zones = unsafe_rects(dests)
    for u in units:
        name, role, box, text = u[0], u[1], tuple(u[2:6]), (u[6] if len(u) > 6 else "")
        if role not in CHECKED_ROLES:
            continue
        for d, z, r in zones:
            p = penetration(box, r)
            if p > tol:
                out.append({"dest": d, "zone": z, "unit": name, "role": role, "px": p, "text": text})
    return out


def _final_texts(texts: list[str]) -> list[str]:
    """Captions build word by word ('Fora', 'Fora do', 'Fora do horário,'): keep only the texts
    that are not the start of a longer one seen in the same run, in order."""
    out = []
    for t in texts:
        if t and t not in out and not any(o != t and o.startswith(t) for o in texts):
            out.append(t)
    return out


def check_rects(doc: dict, dests, fps: int | None = None, min_frames: int = MIN_FRAMES) -> list[dict]:
    """Aggregate violations over a rects.json document ({"rects": {"<frame>": units}}): one entry
    per run of consecutive frames of (destination, zone, unit), with first/last time, the deepest
    penetration and the texts shown meanwhile. Runs shorter than min_frames (entry/exit motion)
    are dropped."""
    fps = fps or int(doc.get("fps", 30))
    frames = doc.get("rects") or {}
    runs: dict[tuple, list] = {}       # key -> [[first, last, maxpx, [texts]]]
    for f in sorted(frames, key=int):
        fi = int(f)
        for v in frame_violations(frames[f], dests):
            rs = runs.setdefault((v["dest"], v["zone"], v["unit"], v["role"]), [])
            if rs and rs[-1][1] == fi - 1:
                rs[-1][1] = fi
                rs[-1][2] = max(rs[-1][2], v["px"])
            else:
                rs.append([fi, fi, v["px"], []])
            if v["text"] and v["text"] not in rs[-1][3]:
                rs[-1][3].append(v["text"])
    out = []
    for (d, z, unit, role), rs in runs.items():
        for first, last, px, texts in rs:
            if last - first + 1 < min_frames:
                continue
            out.append({"dest": d, "zone": z, "unit": unit, "role": role, "frames": last - first + 1,
                        "start": round(first / fps, 2), "end": round((last + 1) / fps, 2), "maxPx": px,
                        "texts": _final_texts(texts)})
    out.sort(key=lambda v: (v["start"], v["unit"], list(DESTINATIONS).index(v["dest"])))
    return out


def summarize(violations: list[dict], max_lines: int = 12) -> list[str]:
    """Readable warnings, one per unit with its zones merged across destinations, e.g.
    'legenda cap 12.40-19.10 s (3 trechos): TikTok actions +52 px, Meta Ads right +8 px; "janela de atendimento."'."""
    groups: dict[tuple, list] = {}
    for v in violations:
        groups.setdefault((v["unit"], v["role"]), []).append(v)
    lines = []
    for (unit, role), vs in sorted(groups.items(), key=lambda g: min(v["start"] for v in g[1])):
        start, end = min(v["start"] for v in vs), max(v["end"] for v in vs)
        worst: dict[tuple, int] = {}
        for v in vs:
            k = (v["dest"], v["zone"])
            worst[k] = max(worst.get(k, 0), v["maxPx"])
        zones_txt = ", ".join(f"{DESTINATIONS[d]['label']} {z} +{px} px" for (d, z), px in worst.items())
        texts = _final_texts([t for v in vs for t in v["texts"]])
        runs = len({(v["start"], v["end"]) for v in vs})
        sample = "; ".join(f'"{t}"' for t in texts[:3]) + (f" (+{len(texts) - 3})" if len(texts) > 3 else "")
        lines.append(f"fora da área segura: {ROLE_PT.get(role, role)} {unit} {start:.2f}-{end:.2f} s"
                     + (f" ({runs} trechos)" if runs > 1 else "") + f": {zones_txt}" + (f"; {sample}" if sample else ""))
    if len(lines) > max_lines:
        lines = lines[:max_lines] + [f"... e mais {len(lines) - max_lines} elementos fora da área segura (review.json safeZones)"]
    return lines



def free_box(box, dests) -> dict:
    """The largest box the selected destinations allow at the height of `box` (x0, y0, x1, y1):
    {"yFree": [top, bottom] (between the full-width top and bottom bands), "y": [y0, y1] (the box's
    band clipped to yFree, None when the box sits entirely in a band), "x": [x0, x1] (the free
    interval of that band left by the side zones and action columns, the one that overlaps the
    box most), "clipped": the box's band went past yFree}. 2026-12-09 (IRISAC «O desconto das
    duas»): the panel took three previews to fit because the preview said what it hit, not which
    rectangle was free at that height («em y 860-1240: x 120-760»). template/optin/fitsafe.js
    (scenes.fitSafe) applies the same rule in the page."""
    x0, y0, x1, y1 = box
    rects = [r for _, _, r in unsafe_rects(dests)]
    full = [r for r in rects if r[0] <= 0 and r[2] >= W]
    top = max((r[3] for r in full if r[1] <= 0), default=0)
    bottom = min((r[1] for r in full if r[3] >= H), default=H)
    cy0, cy1 = max(y0, top), min(y1, bottom)
    if cy1 <= cy0:
        return {"yFree": [top, bottom], "y": None, "x": None, "clipped": True}
    blocked = sorted((r[0], r[2]) for r in rects if r not in full and r[1] < cy1 and r[3] > cy0)
    free, cur = [], 0
    for a, b in blocked:
        if a > cur:
            free.append((cur, a))
        cur = max(cur, b)
    if cur < W:
        free.append((cur, W))
    best = max(free, key=lambda f: (min(f[1], x1) - max(f[0], x0), f[1] - f[0])) if free else None
    return {"yFree": [top, bottom], "y": [int(cy0), int(cy1)], "x": list(best) if best else None,
            "clipped": (cy0, cy1) != (y0, y1)}
