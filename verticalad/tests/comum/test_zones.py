"""Safe zones per destination (zones.py), their use in the preview sheet, and the caption baseline
of the template (moved from y 1250 to y 1180 on 2026-12-02 so it clears the ads' bottom line)."""
import re
from types import SimpleNamespace

import pytest

import adlib
import module_home
import preview
import review
import zones

TEMPLATE = module_home.MODULE_DIR / "template" / "overlay.html"


def test_destinations_have_the_researched_zones():
    z = {d: zones.DESTINATIONS[d]["zones"] for d in zones.DESTINATIONS}
    assert z["reels"] == {"top": (0, 0, 1080, 220), "bottom": (0, 1500, 1080, 1920), "actions": (940, 1000, 1080, 1500)}
    assert z["meta-ads"]["top"][3] == 269 and z["meta-ads"]["bottom"][1] == 1248
    assert z["meta-ads"]["left"][2] == 65 and z["meta-ads"]["right"][0] == 1015
    assert z["tiktok"]["top"][3] == 240 and z["tiktok"]["bottom"][1] == 1260
    assert z["tiktok"]["left"][2] == 120 and z["tiktok"]["actions"] == (780, 840, 1080, 1920)
    assert z["shorts"]["top"][3] == 288 and z["shorts"]["bottom"][1] == 1248
    assert z["shorts"]["left"][2] == 48 and z["shorts"]["right"][0] == 888
    assert zones.DEFAULT_DESTINATIONS == tuple(adlib.DESTINATIONS)


def test_reels_only_mask_is_the_one_of_the_sheets_before_destinations_existed():
    boxes = re.findall(r"drawbox=[^,]+", zones.mask_filter(["reels"]))
    assert boxes == ["drawbox=x=0:y=0:w=1080:h=220:color=red@0.28:t=fill", "drawbox=x=0:y=1500:w=1080:h=420:color=red@0.28:t=fill",
                     "drawbox=x=940:y=1000:w=140:h=500:color=red@0.28:t=fill"]
    assert zones.mask_filter(["reels"]).startswith("format=rgba,")      # alpha blends in RGBA, not YUV
    assert "red@0.12" in zones.mask_filter(zones.DEFAULT_DESTINATIONS)


@pytest.mark.parametrize("dests", [["reels"], ["tiktok", "shorts"]])
def test_the_sheets_of_the_preview_and_of_the_review_shade_the_same_zones(tmp_path, monkeypatch, dests):
    class SheetMade(Exception):
        pass

    def run(command):
        if command[-1].endswith("sheet.png"):
            raise SheetMade(command[command.index("-vf") + 1])
        return SimpleNamespace(stdout="60")

    monkeypatch.setattr(review.media_tools, "run", run)
    monkeypatch.setattr(review.media_tools, "ffprobe_json", lambda path: {"streams": [{"codec_type": "video", "width": 1080, "height": 1920}]})
    monkeypatch.setattr(review, "load_timing", lambda ed, work: {})
    monkeypatch.setattr(review.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stderr="I: -14.0 LUFS Peak: -1.0 dBFS"))
    edit = SimpleNamespace(total_frames=60, total=2.0, fps=30, takes=[], data={})
    with pytest.raises(SheetMade) as made:
        review.run_review(edit, tmp_path, tmp_path, SimpleNamespace(destinations=",".join(dests), video="entrega.mp4"))
    timing = {"fps": 30, "frames": 60, "endCard": 1.5, "total": 2.0, "takes": [{"id": "R1", "out": 0.5, "end": 1.5}], "glitch": []}
    preview_sheet = preview.build_filter([{"frame": 10, "t": 0.333, "reason": ""}], 30, timing, True, dests=dests)
    assert zones.mask_filter(dests) in str(made.value) and zones.mask_filter(dests) in preview_sheet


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


def test_template_caption_baseline_is_1180_and_decorations_are_marked():
    html = TEMPLATE.read_text(encoding="utf-8")
    assert re.search(r"#cap\{[^}]*top:1180px", html)
    for el in ("eRipple", "eChev", "cursor"):
        assert re.search(rf'id="{el}"[^>]*data-safe="ignore"', html), el
    assert re.search(r'id="phone"[^>]*data-safe="decor"', html)
    assert html.index('src="hook.js"') < html.index('src="engine.js"')


def test_preview_caption_band_and_zone_drawing_follow_destinations():
    assert preview.CAPTION_BAND[1] + preview.CAPTION_BAND[3] / 2 == 1180
    timing = {"fps": 30, "frames": 60, "endCard": 1.5, "total": 2.0, "takes": [{"id": "R1", "out": 0.5, "end": 1.5}], "glitch": []}
    entries = [{"frame": 10, "t": 0.333, "reason": ""}]
    f = preview.build_filter(entries, 30, timing, True, font=None, dests=["meta-ads"])
    assert zones.mask_filter(["meta-ads"]) in f and "yellow" not in f       # Meta ads have no action column
    f = preview.build_filter(entries, 30, timing, True, font=None, dests=["reels", "tiktok"])
    assert f.count("color=yellow") == 2 and "Reels TikTok" in f
