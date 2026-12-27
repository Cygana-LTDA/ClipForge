"""timing.js: where each take sits in the ad, and the picture placement the overlay reads from it."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import module_home

# Destinations whose covered zones the template's historical layout breaks: the intro title at
# y 228 (top band 269-288), the brand flash at x 40 (side margins 65/120) and the end card (500 px
# button + ring and a one-line sub-line past x 780, under TikTok's buttons). See references/style.md.
SAFE_LAYOUT_DESTINATIONS = {"meta-ads", "tiktok", "shorts"}


def layout_keys(ed: adlib.Edit) -> dict:
    """timing.js keys for the template layout. `safeLayout` (engine.js adds body.safe-layout and the
    overlay.html rules move title, brand flash and end card inside x 120-780 x y 288-1248) only when
    the edit DECLARES `destinations` with Meta ads, TikTok or Shorts. Edits without the field (every
    video approved before 2026-12-02) keep the historical layout and render byte-identically, even
    though review.py checks them against the four default destinations."""
    declared = ed.data.get("destinations")
    if declared and SAFE_LAYOUT_DESTINATIONS & set(declared):
        return {"safeLayout": True}
    return {}


def take_picture_timing(k: adlib.Take) -> dict:
    """TIMING.takes[i].picture: where the take's IMAGE comes from, exactly as build_plates cuts it.
    {"source", "start"} for every take (its own source and start when it has no takes[].picture),
    plus "freeze": true or "end" + "speed" {"from", "to"} (from == to: constant speed). The values
    are the edit's own floats, unrounded, so engine.js srcTime(t) lands on the plate's frame times."""
    pic = {"source": k.video_source, "start": k.video_start}
    if k.video_freeze:
        pic["freeze"] = True
    ramp = k.video_ramp
    if ramp:
        pic["end"] = ramp["end"]
        pic["speed"] = {"from": ramp["from"], "to": ramp["to"]}
    return pic


def add_picture_timing(ed: adlib.Edit, timing: dict) -> dict:
    """Source time of every output frame for the overlay (2026-12-09, Shiva Switch part 2: the boot
    stopwatch rebuilt the output -> raw mapping by hand and interpolated straight over a curved
    ramp). Adds TIMING.lead (the intro frames shown by the first plate, seconds) and
    TIMING.takes[i].picture (take_picture_timing); engine.js srcTime(t) reads them."""
    timing["lead"] = int(round(ed.lead * ed.fps)) / ed.fps
    by_id = {k.id: k for k in ed.takes}
    for t in timing["takes"]:
        t["picture"] = take_picture_timing(by_id[t["id"]])
    return timing


def refresh_picture_timing(ed: adlib.Edit, path: Path) -> None:
    """Rewrite the overlay's timing.js only when its picture keys no longer match the edit: a
    changed picture.speed or picture.start needs no words stage (it moves no word), but --stages
    overlay must still hand the new curve to the page. Untouched files keep their bytes, and so
    does a timing.js written before these keys existed (no "lead"): the words stage adds them."""
    try:
        timing = json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
    except (ValueError, IndexError):
        return
    if not isinstance(timing, dict) or "lead" not in timing:
        return
    if [t.get("id") for t in timing.get("takes", [])] != [k.id for k in ed.takes]:
        return                      # stale takes: preview/build regenerate the words stage first
    before = json.dumps(timing, sort_keys=True)
    add_picture_timing(ed, timing)
    if json.dumps(timing, sort_keys=True) != before:
        module_home.write_js(path, "TIMING", timing)


def load_timing(ed: adlib.Edit, work: Path):
    t = json.loads((work / "timing.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
    for k in ed.takes:
        k.words = [{"text": w[0], "start": w[1], "end": w[2]} for w in t["words"][k.id]]
    return t
