"""The areas of the screen that each app covers (formats/zones.py), by themselves: the rectangles, what enters them and the largest box left at a
height. How the ad uses them is in verticalad/tests (test_zones.py and test_free_box.py)."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from formats import zones  # noqa: E402

ALL = zones.DEFAULT_DESTINATIONS


def test_destinations_have_the_researched_zones():
    z = {d: zones.DESTINATIONS[d]["zones"] for d in zones.DESTINATIONS}
    assert z["reels"] == {"top": (0, 0, 1080, 220), "bottom": (0, 1500, 1080, 1920), "actions": (940, 1000, 1080, 1500)}
    assert z["meta-ads"]["top"][3] == 269 and z["meta-ads"]["bottom"][1] == 1248
    assert z["meta-ads"]["left"][2] == 65 and z["meta-ads"]["right"][0] == 1015
    assert z["tiktok"]["top"][3] == 240 and z["tiktok"]["bottom"][1] == 1260
    assert z["tiktok"]["left"][2] == 120 and z["tiktok"]["actions"] == (780, 840, 1080, 1920)
    assert z["shorts"]["top"][3] == 288 and z["shorts"]["bottom"][1] == 1248
    assert z["shorts"]["left"][2] == 48 and z["shorts"]["right"][0] == 888


def test_reels_only_mask_is_the_one_of_the_sheets_before_destinations_existed():
    boxes = re.findall(r"drawbox=[^,]+", zones.mask_filter(["reels"]))
    assert boxes == ["drawbox=x=0:y=0:w=1080:h=220:color=red@0.28:t=fill", "drawbox=x=0:y=1500:w=1080:h=420:color=red@0.28:t=fill",
                     "drawbox=x=940:y=1000:w=140:h=500:color=red@0.28:t=fill"]
    assert zones.mask_filter(["reels"]).startswith("format=rgba,")      # alpha blends in RGBA, not YUV
    assert "red@0.12" in zones.mask_filter(zones.DEFAULT_DESTINATIONS)


def test_unknown_destination_is_an_error():
    with pytest.raises(ValueError):
        zones.destinations_of(["reels", "kwai"])
    assert zones.parse_destinations("reels, tiktok") == ("reels", "tiktok")
    assert zones.parse_destinations("") is None


@pytest.mark.parametrize("box,zone,px", [
    ((100, 200, 300, 260), (0, 0, 1080, 269), 60),       # 60 px into the Meta top band
    ((100, 300, 300, 400), (0, 0, 1080, 269), 0),
    ((700, 900, 900, 1000), (780, 840, 1080, 1920), 100),  # TikTok action column: overlap 120x100 -> 100
    ((44, 500, 500, 600), (0, 0, 120, 1920), 76),
])
def test_penetration(box, zone, px):
    assert zones.penetration(box, zone) == px


def _doc(frames: dict) -> dict:
    return {"schema": zones.RECTS_SCHEMA, "version": 1, "fps": 30, "frames": len(frames), "rects": frames}


def test_check_rects_aggregates_runs_and_drops_short_motion():
    inside = ["cap", "caption", 300, 1140, 780, 1220, "um recado", "h1"]
    low = ["cap", "caption", 300, 1210, 780, 1290, "na bio", "h2"]           # 42 px under y 1248
    frames = {str(f): [inside] for f in range(0, 10)}
    frames.update({str(f): [low] for f in range(10, 20)})                    # 10 frames low: reported
    frames.update({str(f): [inside] for f in range(20, 30)})
    frames.update({str(f): [low] for f in range(30, 33)})                    # 3 frames: entry motion, dropped
    v = zones.check_rects(_doc(frames), ["meta-ads"])
    assert len(v) == 1
    assert v[0] == {"dest": "meta-ads", "zone": "bottom", "unit": "cap", "role": "caption", "frames": 10,
                    "start": 0.33, "end": 0.67, "maxPx": 42, "texts": ["na bio"]}


def test_backdrops_decor_and_ignored_roles_are_not_checked():
    units = [["endbg", "backdrop", 0, 0, 1080, 1920, ""], ["phone", "decor", 0, 0, 600, 1550, ""],
             ["eBtn", "cta", 290, 1060, 790, 1164, "Monte seu plano"]]
    v = zones.frame_violations(units, zones.DEFAULT_DESTINATIONS)
    assert {(x["unit"], x["dest"], x["zone"]) for x in v} == {("eBtn", "tiktok", "actions")}


def test_summary_merges_destinations_and_caption_texts():
    words = ["janela", "janela de", "janela de atendimento."]
    frames = {str(f): [["cap", "caption", 200, 1150, 900, 1230, words[min(f // 4, 2)], "x"]] for f in range(12)}
    v = zones.check_rects(_doc(frames), zones.DEFAULT_DESTINATIONS)
    lines = zones.summarize(v)
    assert len(lines) == 1
    assert "legenda cap" in lines[0] and "TikTok actions +80 px" in lines[0] and "Shorts right +12 px" in lines[0]
    assert '"janela de atendimento."' in lines[0] and '"janela"' not in lines[0]


def test_free_box_below_the_tiktok_action_column_start():
    f = zones.free_box((44, 860, 1004, 1240), ALL)
    assert f == {"yFree": [288, 1248], "y": [860, 1240], "x": [120, 780], "clipped": False}


def test_free_box_above_the_action_column_is_wider():
    assert zones.free_box((100, 300, 1000, 800), ALL)["x"] == [120, 888]          # Shorts' right margin
    assert zones.free_box((100, 300, 1000, 800), ("reels",))["x"] == [0, 1080]


def test_free_box_clips_the_band_and_reports_a_box_inside_a_band():
    f = zones.free_box((200, 150, 600, 500), ALL)
    assert f["y"] == [288, 500] and f["clipped"] is True
    f = zones.free_box((200, 1300, 600, 1500), ALL)
    assert f["y"] is None and f["x"] is None and f["yFree"] == [288, 1248]


def test_free_box_picks_the_free_interval_that_overlaps_the_box():
    f = zones.free_box((900, 1100, 1060, 1200), ("reels",))
    assert f["x"] == [0, 940] and f["yFree"] == [220, 1500]
