"""The safe zones per destination (formats/zones.py) in the preview sheet and in the review, and the caption baseline
of the template (moved from y 1250 to y 1180 on 2026-12-02 so it clears the ads' bottom line)."""
import re
from types import SimpleNamespace

import pytest

import adlib
import module_home
import preview
import review
from formats import zones

TEMPLATE = module_home.MODULE_DIR / "template" / "overlay.html"


def test_the_destinations_of_the_edit_are_the_ones_with_zones():
    assert zones.DEFAULT_DESTINATIONS == tuple(adlib.DESTINATIONS)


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
