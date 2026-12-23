"""The largest box allowed at a card's height (zones.free_box, safearea.free_boxes; 2026-12-10).
IRISAC «O desconto das duas» (09/12): three preview rounds to fit the panel, because the preview
named the zone hit and not the rectangle free at that height."""
import safearea
import zones

ALL = zones.DEFAULT_DESTINATIONS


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


def _rects(frames):
    return {"schema": zones.RECTS_SCHEMA, "fps": 30, "rects": {str(f): units for f, units in frames.items()}}


def test_free_boxes_per_card_from_the_frames_it_is_out():
    frames = {f: [["scn-chat", "ui", 44, 860, 1004 if f < 20 else 700, 1240, "Painel"],
                  ["cap", "caption", 100, 1180, 900, 1250, "legenda"]] for f in range(30)}
    doc = _rects(frames)
    v = zones.check_rects(doc, ALL, 30)
    free = safearea.free_boxes(doc, v, ALL, 30)
    assert [e["unit"] for e in free] == ["scn-chat"]                                  # captions have their own advice
    e = free[0]
    assert e["box"] == [44, 860, 1004, 1240] and e["free"]["x"] == [120, 780]
    line, = safearea.free_box_lines(free)
    assert line.startswith("elemento scn-chat 0.00-1.00 s (x 44–1004 × y 860–1240)")
    assert line.endswith("maior caixa permitida em y 860–1240: x 120–780 (660 px)")


def test_free_box_lines_for_a_card_in_a_band():
    e = {"unit": "chip", "role": "ui", "start": 1.0, "end": 2.0, "box": [100, 1300, 500, 1400],
         "free": zones.free_box((100, 1300, 500, 1400), ALL)}
    assert safearea.free_box_lines([e]) == [
        "elemento chip 1.00-2.00 s (x 100–500 × y 1300–1400): está numa faixa coberta; a faixa livre vai de y 288 a 1248"]
