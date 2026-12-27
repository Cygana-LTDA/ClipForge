"""Caption groups of the words stage (capgroups.py): the historical grouping, captions.joinShort and
captions.json (`clipforge.vertical-ad-captions` v1, docs/index.html#contratos)."""
import copy
import json
import random
import re
from pathlib import Path

import numpy as np
import pytest

import adlib
import capgroups
import capstyle
import speech
import take_speech
import words_stage
from test_broll_takes import _doc

FIXTURE = Path(__file__).parents[1] / "fixtures" / "captions" / "captions-v1.json"


def _load(tmp_path, takes, **extra):
    path = tmp_path / "edit.json"
    path.write_text(json.dumps({**_doc(takes), **extra}, ensure_ascii=False), encoding="utf-8")
    return adlib.load_edit(path)


def words(text: str, group=None) -> list[dict]:
    return [{"text": t, "group": group} for t in text.split()]


def shown(ws, *a, **k) -> list[str]:
    return [" ".join(ws[i]["text"] for i in g) for g in capgroups.group_words(ws, *a, **k)]


def historical(ws, max_words):
    """The loop build.py had until 1.8.3, kept to prove that nothing changes with joinShort off."""
    groups, cur = [], []

    def flush():
        if cur:
            groups.append(list(cur)); cur.clear()
    for i, w in enumerate(ws):
        if cur and w.get("group") is not None and w["group"] != ws[cur[-1]].get("group"):
            flush()
        cur.append(i)
        if w.get("group") is None and (len(cur) >= max_words or re.search(r"[.!?,;:]$", w["text"])):
            flush()
        elif w.get("close"):
            flush()
        elif w.get("group") is not None and re.search(r"[.!?]$", w["text"]) and i + 1 < len(ws) and ws[i + 1].get("group") == w["group"]:
            flush()
    flush()
    return groups


def random_take(rng) -> list[dict]:
    marked, ws, g = rng.random() < .5, [], 0
    for _ in range(rng.randint(0, 14)):
        g += marked and rng.random() < .3
        ws.append({"text": rng.choice(["e", "a", "de", "casa", "rede", "muito"]) + rng.choice(["", "", "", ",", ".", "?"]),
                   "group": g if marked else None, **({"close": True} if rng.random() < .1 else {})})
    return ws


def test_without_join_short_the_groups_are_the_historical_ones():
    rng = random.Random(21)
    for _ in range(3000):
        ws, n = random_take(rng), rng.randint(1, 5)
        assert capgroups.group_words(ws, n) == historical(ws, n), ws


def test_join_short_never_loses_a_word_nor_passes_the_cap():
    rng = random.Random(22)
    for _ in range(3000):
        ws, n = random_take(rng), rng.randint(1, 5)
        got = capgroups.group_words(ws, n, True)
        assert [i for g in got for i in g] == list(range(len(ws))), ws
        if ws and ws[0]["group"] is None:
            assert max(map(len, got)) <= n + 1, ws
        else:
            assert got == historical(ws, n), ws          # `|` marks are the author's


@pytest.mark.parametrize("text,off,on", [
    ("o servidor caiu e ninguém viu", ["o servidor caiu", "e ninguém viu"], ["o servidor caiu", "e ninguém viu"]),
    ("salva tudo e a rede volta", ["salva tudo e", "a rede volta"], ["salva tudo", "e a rede volta"]),
    ("ele fala muito e", ["ele fala muito", "e"], ["ele fala muito e"]),
    ("a rede caiu, e, depois disso, voltou", ["a rede caiu,", "e,", "depois disso,", "voltou"], ["a rede caiu,", "e, depois disso,", "voltou"]),
    ("a rede caiu. E, depois", ["a rede caiu.", "E,", "depois"], ["a rede caiu.", "E, depois"]),
    ("isso já é bom", ["isso já é", "bom"], ["isso já é", "bom"]),              # a verb is no connective
])
def test_join_short(text, off, on):
    assert shown(words(text), 3) == off
    assert shown(words(text), 3, True) == on


def test_join_short_follows_the_language():
    assert shown(words("we lost it to an error"), 3, True, "en") == ["we lost it", "to an error"]
    assert shown(words("the end of the day"), 3, True, "en") == ["the end", "of the day"]
    assert shown(words("the end of the day"), 3, True, "de") == ["the end of", "the day"]          # unknown language: off


def test_the_edit_takes_only_true_or_false(tmp_path):
    with pytest.raises(ValueError, match="captions.joinShort must be true or false"):
        _load(tmp_path, [{"id": "R1", "start": 0.0, "end": 1.0}], captions={"joinShort": "sim"})


def run_words(tmp_path, monkeypatch, takes, **extra):
    ed = _load(tmp_path, takes, **extra)
    heard = "o servidor caiu e ninguém viu e".split()
    monkeypatch.setattr(take_speech, "extract_take_wav", lambda k, out, sr, cache: out)
    monkeypatch.setattr(speech, "read_wav", lambda p: (np.full(32000, .001, np.float32), 16000))
    monkeypatch.setattr(take_speech, "cached_transcription", lambda k, a, hot, lang, cache: [
        {"text": w, "start": .1 + i * .2, "end": .25 + i * .2} for i, w in enumerate(heard)])
    words_stage.stage_words(ed, tmp_path)
    caps = json.loads((tmp_path / "captions.js").read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))
    return ed, caps, capgroups.read(tmp_path / "captions.json")


def test_the_words_stage_writes_captions_json_beside_captions_js(tmp_path, monkeypatch):
    takes = [{"id": "R1", "start": 0.0, "end": 2.0, "keywords": ["servidor"]}, {"id": "B1", "start": 2.0, "end": 3.0, "audio": "mute"},
             {"id": "R2", "start": 4.0, "end": 6.0, "text": "o *servidor|caiu e ninguém|viu e", "caption": {"hide": True}}]
    ed, caps, doc = run_words(tmp_path, monkeypatch, takes)
    assert doc["joinShort"] is False and doc["maxWords"] == 3 and doc["frames"] == ed.total_frames and "synthetic" not in doc
    assert [[w["text"] for w in g["words"]] for g in doc["groups"]] == [[w[0] for w in c["w"]] for c in caps]
    assert [(g["start"], g["end"]) for g in doc["groups"]] == [(c["w"][0][1], c["end"]) for c in caps]
    assert [[j for j, w in enumerate(g["words"]) if w["keyword"]] for g in doc["groups"]] == [c["k"] for c in caps]
    assert [(g["take"], g.get("hidden", False)) for g in doc["groups"]] == [("R1", False)] * 3 + [("R2", True)] * 3
    spoken = json.loads((tmp_path / "words.json").read_text(encoding="utf-8"))
    for g in doc["groups"]:                                       # index = the word's place in words.json
        assert [spoken[g["take"]][w["index"]][0] for w in g["words"]] == [w["text"] for w in g["words"]]


def test_join_short_in_the_edit_reaches_the_overlay_without_a_warning(tmp_path, monkeypatch):
    ed, caps, doc = run_words(tmp_path, monkeypatch, [{"id": "R1", "start": 0.0, "end": 2.0}], captions={"joinShort": True})
    assert doc["joinShort"] is True
    assert [" ".join(w[0] for w in c["w"]) for c in caps] == ["o servidor caiu", "e ninguém viu e"]
    assert capstyle.groups_over_max_words(ed, caps) == []         # the extra connective is the option's own


def test_index_skips_the_background_words_left_out(tmp_path, monkeypatch):
    monkeypatch.setattr(words_stage, "background_tokens", lambda *a: {1})
    _, _, doc = run_words(tmp_path, monkeypatch, [{"id": "R1", "start": 0.0, "end": 2.0}], captions={"dropBackground": True})
    assert [w["index"] for g in doc["groups"] for w in g["words"]] == [0, 2, 3, 4, 5, 6]


def test_fixture_is_valid():
    assert len(capgroups.read(FIXTURE)["groups"]) == 3


@pytest.mark.parametrize("path,value,message", [
    (("schema",), "x", "schema"), (("version",), 2, "version 2"), (("fps",), 0, "fps"), (("joinShort",), 1, "joinShort"),
    (("groups",), {}, "groups"), (("groups", 0, "take"), "", "take"), (("groups", 0, "end"), .5, "start < end"),
    (("groups", 1, "start"), .2, "antes do grupo anterior"), (("groups", 0, "words"), [], "pelo menos uma palavra"),
    (("groups", 1, "words", 0, "index"), 0, "fora de ordem"), (("groups", 0, "words", 0, "keyword"), None, "keyword"),
    (("synthetic",), "sim", "synthetic"), (("groups", 2, "hidden"), 1, "hidden"),
])
def test_invalid_documents_are_refused(path, value, message, tmp_path):
    doc = copy.deepcopy(json.loads(FIXTURE.read_text(encoding="utf-8")))
    node = doc
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    file = tmp_path / "captions.json"
    file.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        capgroups.read(file)
