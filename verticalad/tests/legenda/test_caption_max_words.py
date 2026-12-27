"""Caption groups over captions.maxWords: preview.py and review.py say which take and which group.

Cygana «site feito por IA», frente A (07/12/2026): «que eu me sinto», «de que empresas são» and
«sobre o que é» went out with 4 words. The words stage applies maxWords only to takes without `|`
marks and keeps a marked group whole (so approved renders never change), and nothing warned."""
import json

import adlib
import capstyle
import overlay_folder
from test_caption_fit import group
from test_caption_hide import two_take_workspace


def test_groups_over_the_limit_are_listed_with_their_take(tmp_path):
    ed, work, caps = two_take_workspace(tmp_path)
    assert capstyle.max_words(ed) == 3
    over = capstyle.groups_over_max_words(ed, caps)
    assert over == [{"take": "R1", "words": 7, "text": "Fica trinta reais para você, meu querido"}]
    # exactly maxWords is fine
    assert capstyle.groups_over_max_words(ed, [group(["que", "eu", "me"], t0=3.5)]) == []
    assert capstyle.groups_over_max_words(ed, [group(["que", "eu", "me", "sinto"], t0=3.5)])[0]["take"] == "R2"


def test_the_limit_comes_from_the_edit(tmp_path):
    ed, work, caps = two_take_workspace(tmp_path)
    doc = json.loads(ed.path.read_text(encoding="utf-8"))
    doc["captions"] = {"maxWords": 7}
    ed.path.write_text(json.dumps(doc), encoding="utf-8")
    ed = adlib.load_edit(ed.path)
    assert capstyle.groups_over_max_words(ed, caps) == []


def test_report_reads_the_drawn_groups_and_never_changes_them(tmp_path):
    ed, work, caps = two_take_workspace(tmp_path)
    info, lines = capstyle.max_words_report(ed, work)          # no overlay yet: the words stage's file
    assert info["checked"] and info["maxWords"] == 3 and len(info["over"]) == 1
    assert lines == ["R1: grupo de legenda «Fica trinta reais para você, meu querido» com 7 palavras, acima de "
                     "captions.maxWords (3); grupos marcados com | não são divididos: quebre com | no text do "
                     "trecho ou aceite"]
    before = (work / "captions.js").read_bytes()
    overlay_folder.stage_overlay(ed, work)
    assert capstyle.max_words_report(ed, work)[1] == lines
    assert (work / "captions.js").read_bytes() == before
    # a hidden take draws no caption, so its group is not reported
    (tmp_path / "h").mkdir()
    edh, workh, _ = two_take_workspace(tmp_path / "h", {"hide": True})
    overlay_folder.stage_overlay(edh, workh)
    assert capstyle.max_words_report(edh, workh) == ({"maxWords": 3, "checked": True, "over": []}, [])


def test_without_captions_there_is_nothing_to_check(tmp_path):
    ed, work, _ = two_take_workspace(tmp_path)
    (work / "captions.js").unlink()
    assert capstyle.max_words_report(ed, work) == ({"maxWords": 3, "checked": False, "over": []}, [])
