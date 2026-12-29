"""takes[].caption.hide: no caption in a take whose speech is read from a screen or a bubble.

IRISAC «O desconto das duas» (09/12/2026): «sem legenda de fala: a mensagem no painel já é o texto
do que ele lê». takes[].caption only moved and styled the caption, so it was hidden in the video's
timeline.js (NO_CAP, opacity of #cap zeroed after engine.caption() ran)."""
import json
from pathlib import Path

import numpy as np
import pytest

import adlib
import capface
import capstyle
import module_home
import overlay_folder
import paperedit
import review
import safearea
import speech
from test_caption_fit import group, real_page
from test_caption_style import DESTS, caption_boxes, fake_edit, irisac_doc, load, skin_frame

FIXTURES = Path(__file__).resolve().parents[3] / "backend" / "tests" / "ClipForge.Core.Tests" / "Fixtures" / "vertical-ad"


# ---------------------------------------------------------------- contract (same fixtures as the C# tests)

def test_hide_is_read_per_take_and_is_not_a_style():
    ed = adlib.load_edit(FIXTURES / "edit-v2-caption-hide.json")
    r1, r2 = ed.takes
    assert r1.caption_hidden and r1.caption == {} and r1.face_checked is None
    assert not r2.caption_hidden and r2.caption == {"y": 1205}           # hide: false is the same as absent
    assert capstyle.hidden_takes(ed) == {"R1"}
    plain = adlib.load_edit(FIXTURES / "edit-v2-caption-style.json")
    assert capstyle.hidden_takes(plain) == set() and not any(k.caption_hidden for k in plain.takes)


@pytest.mark.parametrize("fixture, match", [
    ("edit-v2-invalid-caption-hide-with-style.json", r"hide: true hides the caption.*\by\b"),
    ("edit-v2-invalid-caption-hide-null.json", r"\.hide must be true or false"),
    ("edit-v2-invalid-caption-hide-global.json", r"captions\.style: unknown field\(s\) hide.*only exists in takes"),
])
def test_invalid_hides_are_rejected_like_the_app_does(fixture, match):
    with pytest.raises(ValueError, match=match):
        adlib.load_edit(FIXTURES / fixture)


@pytest.mark.parametrize("caption, match", [
    ({"hide": 1}, "true or false"),
    ({"hide": "yes"}, "true or false"),
    ({"hide": True, "faceChecked": {"by": "Leon", "at": "2026-12-09"}}, "faceChecked has nothing"),
])
def test_hide_values(tmp_path, caption, match):
    doc = irisac_doc()                                 # v1: accepted like the rest of takes[].caption
    doc["takes"][0]["caption"] = caption
    with pytest.raises(ValueError, match=match):
        load(tmp_path, doc)


def test_hide_is_accepted_in_v1_and_not_on_a_take_without_speech(tmp_path):
    doc = irisac_doc()
    doc["takes"][0]["caption"] = {"hide": True}
    ed = load(tmp_path, doc)
    assert capstyle.hidden_takes(ed) == {ed.takes[0].id} and not capstyle.has_styles(ed)
    t = doc["takes"][0]
    t["audio"] = "mute"
    t.pop("text", None)
    t.pop("keywords", None)
    with pytest.raises(ValueError, match="no `caption`"):
        load(tmp_path, doc)


# ---------------------------------------------------------------- overlay stage

def two_take_workspace(tmp_path, caption=None):
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "pixel",
           "sources": {"A": {"file": "raw.mp4"}}, "fps": 30, "intro": {"seconds": 0.0},
           "variant": "organic", "endCard": "none", "destinations": ["tiktok"],
           "takes": [{"id": "R1", "source": "A", "start": 0.0, "end": 3.0, "text": "x"},
                     {"id": "R2", "source": "A", "start": 10.0, "end": 13.0, "text": "y"}],
           "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4"}
    if caption is not None:
        doc["takes"][0]["caption"] = caption
    (tmp_path / "edit.json").write_text(json.dumps(doc), encoding="utf-8")
    (tmp_path / "timeline.js").write_text("const CONTENT = {hook: [['Teste']]};\nsetup(CONTENT, t => {});\n", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    # R1 says a group too wide for TikTok's button column (it would be a safe-zone overflow)
    caps = [group(["Fica", "trinta", "reais", "para", "você,", "meu", "querido"], t0=0.2, step=0.2, end=2.9),
            group(["Peraí...", "30?"], t0=3.2, end=5.9)]
    module_home.write_js(work / "timing.js", "TIMING", {"fps": 30, "frames": 180,
                                                   "takes": [{"id": "R1", "out": 0.0, "end": 3.0}, {"id": "R2", "out": 3.0, "end": 6.0}],
                                                   "words": {"R1": [], "R2": []}, "glitch": []})
    module_home.write_js(work / "captions.js", "CAPS", caps)
    return adlib.load_edit(tmp_path / "edit.json"), work, caps


def test_drop_hidden_keeps_the_groups_of_the_other_takes(tmp_path):
    ed, _, caps = two_take_workspace(tmp_path, {"hide": True})
    assert capstyle.drop_hidden(ed, caps) == [caps[1]]
    (tmp_path / "p").mkdir()
    plain, _, caps0 = two_take_workspace(tmp_path / "p")
    assert capstyle.drop_hidden(plain, caps0) is caps0


def test_overlay_drops_the_hidden_groups_and_leaves_the_words_stage_files(tmp_path):
    ed, work, caps = two_take_workspace(tmp_path, {"hide": True})
    before = (work / "captions.js").read_bytes()
    overlay_folder.stage_overlay(ed, work)
    assert safearea.read_caps(work / "overlay" / "captions.js") == [caps[1]]
    assert (work / "captions.js").read_bytes() == before
    assert (work / "overlay" / "timing.js").read_bytes() == (work / "timing.js").read_bytes()
    # without the field the overlay keeps the words stage's file byte for byte
    (tmp_path / "p").mkdir()
    ed0, work0, _ = two_take_workspace(tmp_path / "p")
    overlay_folder.stage_overlay(ed0, work0)
    assert (work0 / "overlay" / "captions.js").read_bytes() == (work0 / "captions.js").read_bytes()


@real_page
def test_hidden_take_has_no_caption_to_check_in_the_page(tmp_path):
    ed, work, _ = two_take_workspace(tmp_path, {"hide": True})
    overlay_folder.stage_overlay(ed, work)
    warnings = []
    rects = safearea.load_rects(ed, work, work / "review", warnings)
    assert rects is not None, warnings
    cap_frames = sorted(int(f) for f, units in rects["rects"].items() if any(u[1] == "caption" for u in units))
    assert cap_frames and min(cap_frames) >= 90                 # only R2 (3.0-6.0 s) shows a caption
    violations, _ = safearea.check(ed, rects, ["tiktok"])
    assert not [v for v in violations if v["role"] == "caption"]
    # the same edit without hide: R1's wide group enters TikTok's button column
    (tmp_path / "p").mkdir()
    ed0, work0, _ = two_take_workspace(tmp_path / "p")
    overlay_folder.stage_overlay(ed0, work0)
    rects0 = safearea.load_rects(ed0, work0, work0 / "review", [])
    v0, _ = safearea.check(ed0, rects0, ["tiktok"])
    assert [v for v in v0 if v["role"] == "caption"]


# ---------------------------------------------------------------- caption × face, review, paper edit

def test_caption_face_skips_a_hidden_take(tmp_path, monkeypatch):
    ed = fake_edit(tmp_path)
    doc = json.loads(ed.path.read_text(encoding="utf-8"))
    doc["takes"][0]["caption"] = {"hide": True}
    ed = load(tmp_path, doc)
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    (work / "base.mp4").write_bytes(b"")
    img = skin_frame()
    monkeypatch.setattr(capface, "decode_frames", lambda video, groups, fps, step=capface.STEP:
                        {f: img for g in groups for f in g})
    # even if a scene drew something probed as a caption over the neck, the take is not checked
    rects = {"rects": {str(f): [["cap", "caption", *b, "texto", "h"]] for f, b in caption_boxes(1110).items()}}
    r = capface.check(ed, work, rects, DESTS)
    assert r["checked"] and r["lines"] == [] and r["takes"] == []
    assert capface.caption_bands(ed, rects) == {}


def _voice_review(tmp_path, monkeypatch, caption):
    ed = fake_edit(tmp_path)
    doc = json.loads(ed.path.read_text(encoding="utf-8"))
    doc["takes"][0]["text"] = "Fica trinta reais|para você"
    if caption is None:
        doc["takes"][0].pop("caption")
    else:
        doc["takes"][0]["caption"] = caption
    ed = load(tmp_path, doc)
    k = ed.takes[0]
    expected = speech.parse_marked_text(k.text)
    # what Whisper "heard": the approved text with one word changed (a caption divergence)
    heard = [{"text": t["text"], "start": k.out + 0.1 + 0.2 * i, "end": k.out + 0.25 + 0.2 * i} for i, t in enumerate(expected)]
    heard[-1] = {**heard[-1], "text": "outra"}
    monkeypatch.setattr("audio.base.gravacao.read_wav", lambda p: (np.full(int(ed.total * 16000), .001, np.float32), 16000))
    monkeypatch.setattr(review, "take_identity", lambda k: None)

    def decode(clip, silence, s0, kk, hot, lang):
        ww = heard if kk.id == k.id else [{"text": t["text"], "start": kk.out + 0.1, "end": kk.out + 0.2}
                                          for t in speech.parse_marked_text(kk.text)]
        return ww, [{**w, "norm": t} for w in ww for t in review.norm_tokens(w["text"])]

    monkeypatch.setattr(review, "_decode_take", decode)
    problems, items, report = [], [], {"warnings": []}
    rv = tmp_path / "rv"
    rv.mkdir()
    review.check_voice(ed, tmp_path, rv, problems, items, report)
    return k, problems, items, report


def test_review_compares_the_voice_but_does_not_ask_for_the_caption(tmp_path, monkeypatch):
    k, problems, items, report = _voice_review(tmp_path, monkeypatch, None)
    assert [it["kind"] for it in items if it["take"] == k.id] == ["caption"]
    (tmp_path / "h").mkdir()
    k, problems, items, report = _voice_review(tmp_path / "h", monkeypatch, {"hide": True})
    assert not [it for it in items if it["take"] == k.id]
    entry = next(t for t in report["takes"] if t["id"] == k.id)
    assert entry["captionHidden"] is True and entry["similarity"] < 1.0      # the voice is still compared


def test_paper_edit_says_the_caption_is_hidden(tmp_path):
    ed = fake_edit(tmp_path)
    doc = json.loads(ed.path.read_text(encoding="utf-8"))
    doc["takes"][0]["caption"] = {"hide": True}
    ed = load(tmp_path, doc)
    k = ed.takes[0]
    words = {k.id: [["outra", k.out + 0.1, k.out + 0.3]]}
    row = paperedit.rows(ed, words, {})[0]
    assert "legenda escondida (caption.hide)" in row["notes"] and "fala ≠ legenda" not in row["warnings"]
