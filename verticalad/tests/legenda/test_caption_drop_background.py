"""captions.dropBackground (opt-in, 2026-12-10): the words stage leaves background voice out of the
generated caption, by the review's measure (audio/analisar/voz_de_fundo.py: heard words 25 dB or more under the median
word level of the take, raw audio). Cygana react 07/12: the director's «Localização» went into
Sabrina's caption. Without the field captions.js and timing.js stay byte-identical; the review
stops warning «voz de fundo na legenda» for a word the field took out."""
import json
import shutil

import numpy as np
import pytest

import adlib
import background_words
import module_home
import review
import speech
import take_speech
import words_stage
from test_voice_background import _wav

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")
SR = 16000
# take-relative seconds and dBFS: the presenter at -20 dB, the director at -52 dB
SPOKEN = [("Abre", 0.1, 0.5, -20), ("o", 0.6, 0.8, -21), ("site", 0.9, 1.3, -20), ("Localização.", 1.5, 2.0, -52),
          ("Agora", 2.3, 2.7, -20), ("vai", 2.8, 3.1, -20)]


def _audio():
    a = np.zeros(int(3.5 * SR), np.float32)
    t = np.arange(len(a)) / SR
    for _, s, e, d in SPOKEN:
        m = (t >= s) & (t < e)
        a[m] = 10 ** (d / 20) * np.sqrt(2) * np.sin(2 * np.pi * 220 * t[m])
    return a


def _doc(captions=None):
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "pixel", "overlay": {"timeline": "t.js"},
           "sources": {"A": {"file": "raw.wav"}}, "fps": 30, "intro": {"seconds": 1.0}, "endCard": {"seconds": 1.0},
           "takes": [{"id": "R1", "source": "A", "start": 0, "end": 3.5, "text": " ".join(w for w, *_ in SPOKEN)}],
           "output": "x.mp4"}
    if captions is not None:
        doc["captions"] = captions
    return doc


def _load(tmp_path, captions=None):
    (tmp_path / "edit.json").write_text(json.dumps(_doc(captions), ensure_ascii=False), encoding="utf-8")
    return adlib.load_edit(tmp_path / "edit.json")


def _words_stage(tmp_path, monkeypatch, captions=None):
    tmp_path.mkdir(exist_ok=True)
    ed = _load(tmp_path, captions)
    monkeypatch.setattr(take_speech, "extract_take_wav", lambda k, out, sr, cache: out)
    monkeypatch.setattr("audio.base.gravacao.read_wav", lambda p: (_audio(), SR))
    monkeypatch.setattr(take_speech, "cached_transcription", lambda k, a, hot, lang, cache: [
        {"text": " " + w, "start": s, "end": e} for w, s, e, _ in SPOKEN])
    words_stage.stage_words(ed, tmp_path)
    return ed, (tmp_path / "captions.js").read_bytes(), (tmp_path / "timing.js").read_bytes()


def test_caption_drops_match_text_and_time():
    heard = [{"text": " site", "start": 0.9, "end": 1.3}, {"text": " Localização", "start": 1.5, "end": 2.0}]
    aligned = [{"text": "site", "start": 0.95, "end": 1.3}, {"text": "Localização.", "start": 1.55, "end": 2.0}]
    assert background_words.caption_drops(aligned, heard, [False, True]) == [1]
    assert background_words.caption_drops(aligned, heard, [True, False]) == [0]
    far = [{"text": "Localização", "start": 3.0, "end": 3.4}]
    assert background_words.caption_drops(far, heard, [False, True]) == []                  # same word, other moment
    assert background_words.caption_drops([{"text": "Lugar", "start": 1.5, "end": 2.0}], heard, [False, True]) == []
    shifted = [{"text": "Localização", "start": 11.5, "end": 12.0}]
    assert background_words.caption_drops(shifted, heard, [False, True], offset=10.0) == [0]


def test_without_the_field_the_words_stage_files_do_not_change(tmp_path, monkeypatch):
    _, caps0, timing0 = _words_stage(tmp_path / "plain", monkeypatch)
    _, caps1, timing1 = _words_stage(tmp_path / "off", monkeypatch, {"dropBackground": False})
    assert caps1 == caps0 and timing1 == timing0
    assert "Localização" in caps0.decode("utf-8")


def test_drop_background_leaves_the_word_out_of_the_caption_only(tmp_path, monkeypatch):
    _, caps0, timing0 = _words_stage(tmp_path / "plain", monkeypatch)
    ed, caps1, timing1 = _words_stage(tmp_path / "drop", monkeypatch, {"dropBackground": True})
    caps = json.loads(caps1.decode("utf-8").split("=", 1)[1].rstrip().rstrip(";"))
    assert [" ".join(w[0] for w in g["w"]) for g in caps] == ["Abre o site", "Agora vai"]
    assert timing1 == timing0                                 # anchors still see every word
    assert ed.take("R1").words[3]["background"] is True


def test_the_dropped_word_still_closes_the_group_before_it():
    words = [{"text": "um", "group": None}, {"text": "fundo.", "group": None, "background": True}, {"text": "dois", "group": None}]
    shown = words_stage.caption_words(words)
    assert [w["text"] for w in shown] == ["um", "dois"] and shown[0].get("close") is True
    assert "close" not in words[0]                            # the take's words are not touched


def test_the_field_is_strictly_boolean(tmp_path):
    for bad in ("sim", 1, None):
        with pytest.raises(ValueError, match="captions.dropBackground must be true or false"):
            _load(tmp_path, {"dropBackground": bad})


def test_drop_background_marks_the_word_out_of_the_caption():
    heard = [{"text": t, "start": s, "end": e} for t, s, e, _ in SPOKEN]
    heard_words = [{**w, "norm": speech.norm(w["text"]), "wi": i} for i, w in enumerate(heard)]
    exp_words = [{"text": w["text"], "norm": speech.norm(w["text"]), "i": i} for i, w in enumerate(heard)]
    take_words = [{"text": w["text"], "start": w["start"], "end": w["end"]} for w in heard]
    bg = [{"i": 3, "text": "Localização", "start": 1.5, "end": 2.0, "db": -52.0, "below": 32.0, "inCaption": False}]
    shown = {(w["text"], round(w["start"], 3)) for n, w in enumerate(take_words) if n != 3}
    exp, hw = review.drop_background(exp_words, heard_words, bg, take_words, shown)
    assert "localização" not in [w["norm"] for w in exp] and "localização" not in [w["norm"] for w in hw]
    assert bg[0]["inCaption"] is False and bg[0]["droppedFromCaption"] is True


@needs_ffmpeg
@pytest.mark.parametrize("drop", [False, True])
def test_review_warns_only_when_the_caption_still_has_the_word(tmp_path, monkeypatch, drop):
    out0 = 1.0
    _wav(tmp_path / "raw.wav", 48000, [(s, e, d) for _, s, e, d in SPOKEN], 3.5)
    _wav(tmp_path / "voice.wav", 48000, [(s + out0, e + out0, d) for _, s, e, d in SPOKEN], 5.5)
    ed = _load(tmp_path, {"dropBackground": True} if drop else None)
    k = ed.takes[0]
    k.words = [{"text": t, "start": round(s + out0, 3), "end": round(e + out0, 3)} for t, s, e, _ in SPOKEN]
    shown = [w for w in k.words if not (drop and w["text"] == "Localização.")]
    module_home.write_js(tmp_path / "captions.js", "CAPS", [{"w": [[w["text"], w["start"]] for w in shown], "k": [], "c": "p", "end": 4.5}])

    def fake(clip, silence, hot, lang):
        s0 = k.out - review.TAKE_PAD
        return [{"text": " " + t, "start": s + out0 - s0 + silence, "end": e + out0 - s0 + silence} for t, s, e, _ in SPOKEN]
    monkeypatch.setattr(review, "_recognize", fake)
    problems, items, report = [], [], {"warnings": []}
    rv = tmp_path / "review"
    rv.mkdir()
    review.check_voice(ed, tmp_path, rv, problems, items, report)
    (b,) = report["voiceBackground"]
    assert b["text"].rstrip(".") == "Localização" and problems == []
    if drop:
        assert b["inCaption"] is False and b["droppedFromCaption"] is True and report["warnings"] == []
    else:
        assert b["inCaption"] is True and "droppedFromCaption" not in b
        assert [w for w in report["warnings"] if w.startswith("voz de fundo na legenda do trecho R1")]
