"""`defaults` and `review` of edit.json (2026-12-23): the look and the warnings of Lotus's first videos are what an
absent field means only while the edit does not say otherwise."""
import json

import pytest

import ad_grade
import adlib
import audio
import migrate_edit
import qc


def load(tmp_path, **over):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "t", "brand": "pixel", "overlay": {"timeline": "t.js"}, "source": "a.mp4", "intro": {"seconds": 0},
         "endCard": {"seconds": 1}, "takes": [{"id": "R1", "start": 0, "end": 1, "text": "oi"}], "output": "x.mp4", **over}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return adlib.load_edit(p)


def look(ed):
    return ad_grade.grade_filter(ed.data.get("grade")), {k: ed.takes[0].frame[k] for k in ("scale", "cropX", "cropY")}


OLD_FRAME = {"scale": 1.2, "cropX": 0, "cropY": 220}


def test_without_defaults_the_look_is_the_historical_one(tmp_path):
    assert look(load(tmp_path)) == (ad_grade.grade_filter("lotus-dark"), OLD_FRAME)
    assert look(load(tmp_path, defaults="historical")) == look(load(tmp_path))
    assert "grade" not in load(tmp_path).data


@pytest.mark.parametrize("given, grade, frame", [
    ({}, "neutral", {"scale": 1, "cropX": 0, "cropY": 0}),
    ({"frame": {"scale": 1.4}}, "neutral", {"scale": 1.4, "cropX": 0, "cropY": 0}),
    ({"frame": None}, "neutral", {"scale": 1, "cropX": 0, "cropY": 0}),
    ({"grade": {"exposure": 0.2}}, {"preset": "neutral", "exposure": 0.2}, {"scale": 1, "cropX": 0, "cropY": 0}),
    ({"grade": "lotus-dark"}, "lotus-dark", {"scale": 1, "cropX": 0, "cropY": 0}),
])
def test_neutral_defaults_fill_only_what_is_absent(tmp_path, given, grade, frame):
    assert look(load(tmp_path, defaults="neutral", **given)) == (ad_grade.grade_filter(grade), frame)


def test_neutral_defaults_reach_hooks_receipts_and_the_migration(tmp_path):
    p = tmp_path / "edit.json"
    load(tmp_path, defaults="neutral", hooks=[{"id": "b", "title": [["Oi"]]}])
    assert look(adlib.load_edit(p, hook="b"))[0] == ad_grade.grade_filter("neutral")
    doc = json.loads(p.read_text(encoding="utf-8"))
    del doc["hooks"]
    assert migrate_edit.migrate(doc, tmp_path, tmp_path, 2160)["frame"]["scale"] == 2          # the raw's 1080 px again, not 1.2 of them


@pytest.mark.parametrize("over, msg", [
    ({"defaults": "lotus"}, "defaults must be one of"),
    ({"defaults": None}, "defaults must be one of"),
    ({"review": []}, "review must be an object"),
    ({"review": {"rythm": "off"}}, "unknown field"),
    ({"review": {"rhythm": {}}}, "review.rhythm must be"),
    ({"review": {"rhythm": {"maxGap": "5"}}}, "review.rhythm.maxGap must be"),
    ({"review": {"glitchMax": True}}, "review.glitchMax must be"),
    ({"review": {"glitchMax": -1}}, "review.glitchMax must be"),
    ({"review": {"musicUnderVoiceDb": "off"}}, "review.musicUnderVoiceDb must be"),
    ({"review": {"musicUnderVoiceDb": 3}}, "review.musicUnderVoiceDb must be"),
])
def test_invalid_values_are_refused(tmp_path, over, msg):
    with pytest.raises(ValueError, match=msg):
        load(tmp_path, **over)


TIMING = {"endCard": 9.0, "total": 10.0, "takes": [{"out": 0.0}], "glitch": []}
DENSE = [{"t": t, "kind": "entry", "role": "ui"} for t in (0.5, 1.2, 1.9)]


def test_the_rhythm_warnings_follow_the_edit():
    usual = qc.rhythm(TIMING, DENSE)
    assert len(usual["warnings"]) == 2 and "1,5-3 s" in usual["warnings"][0]
    assert qc.rhythm(TIMING, DENSE, "rects", {"minGap": 0.5, "maxGap": 8})["warnings"] == []
    off = qc.rhythm(TIMING, DENSE, "rects", "off")
    assert off["warnings"] == [] and off["longGaps"] == usual["longGaps"]              # still measured
    assert "review.rhythm.minGap" in qc.rhythm(TIMING, DENSE, "rects", {"minGap": 2})["warnings"][0]


def test_the_glitch_and_music_limits_follow_the_edit():
    import numpy as np
    assert qc.glitch_warning(9, "off") is None and qc.glitch_warning(5, 5) is None
    assert "glitchMax do edit (0)" in qc.glitch_warning(1, 0)
    t = np.arange(50) / 10
    voice, music = np.c_[t, np.full(50, -20.0)], np.c_[t, np.full(50, -34.0)]
    assert audio.voice_music_gap(voice, music)["shareUnder"] == 1.0
    gap = audio.voice_music_gap(voice, music, 12.0)
    assert gap["shareUnder"] == 0.0 and gap["targetDb"] == 12.0
    assert "alvo >= 12" in qc.format_summary({"audio": {"voiceMusic": gap}})
