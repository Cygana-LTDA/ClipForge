"""takes[].audio (2026-12-07, Pixel «O chamado que todo T.I. recebe»): B-roll takes without speech.

The shoot had takes nobody speaks in (a slide down the wall, a clap on the floor, a screen insert).
Before, every take went through Whisper (`no speech recognized` stopped the build) and was levelled
to -20 LUFS, which would raise a clap or room tone by 30 dB or more."""
import json

import pytest

import ad_sound
import adlib
import review
import take_speech
import words_stage


def _doc(takes):
    return {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "t", "brand": "pixel", "source": "raw.mp4",
            "fps": 30, "intro": {"seconds": 0.1}, "variant": "organic", "endCard": "none", "takes": takes,
            "overlay": {"timeline": "timeline.js"}, "cover": {"at": 0.0, "output": "out/capa.png"}, "output": "out/001 - T.mp4"}


def _load(tmp_path, takes):
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(_doc(takes), ensure_ascii=False), encoding="utf-8")
    return adlib.load_edit(p)


SPEECH = {"id": "R1", "start": 0.0, "end": 1.0, "text": "Chamado *bom"}


def test_voice_is_the_default_and_broll_modes_load(tmp_path):
    ed = _load(tmp_path, [SPEECH, {"id": "B1", "start": 2.0, "end": 3.0, "audio": "ambient"},
                          {"id": "B2", "start": 4.0, "end": 4.5, "audio": "mute", "text": ""}])
    assert [k.audio for k in ed.takes] == ["voice", "ambient", "mute"]
    assert ed.takes[1].out == pytest.approx(ed.takes[0].out_end)


@pytest.mark.parametrize("take,msg", [
    ({"id": "B1", "start": 0.0, "end": 1.0, "audio": "silent"}, "audio 'silent' is invalid"),
    ({"id": "B1", "start": 0.0, "end": 1.0, "audio": "mute", "text": "Chamado bom"}, "must be empty"),
    ({"id": "B1", "start": 0.0, "end": 1.0, "audio": "ambient", "keywords": ["bom"]}, "must be empty"),
])
def test_invalid_broll_takes_are_errors(tmp_path, take, msg):
    with pytest.raises(ValueError, match=msg):
        _load(tmp_path, [SPEECH, take])


def test_take_gain_levels_speech_only(tmp_path):
    ed = _load(tmp_path, [SPEECH, {"id": "B1", "start": 2.0, "end": 3.0, "audio": "ambient"},
                          {"id": "B2", "start": 4.0, "end": 4.5, "audio": "mute"}])
    measured = []
    meas = lambda w: measured.append(w) or -32.5
    assert ad_sound.take_voice_gain(ed.takes[0], "a.wav", meas) == "volume=12.50dB"
    assert ad_sound.take_voice_gain(ed.takes[1], "b.wav", meas) == "volume=0.00dB"
    assert ad_sound.take_voice_gain(ed.takes[2], "c.wav", meas) == "volume=0"
    assert measured == ["a.wav"]          # B-roll is never measured, so a silent take cannot fail


def test_words_stage_skips_whisper_for_broll(tmp_path, monkeypatch):
    ed = _load(tmp_path, [SPEECH, {"id": "B1", "start": 2.0, "end": 3.0, "audio": "ambient"}])
    seen = []
    monkeypatch.setattr(take_speech, "extract_take_wav", lambda k, out, sr, cache: seen.append(k.id) or out)
    # a faint room tone (-60 dB): a voice take with no sound at all is an error (test_synthetic_words)
    monkeypatch.setattr("audio.base.gravacao.read_wav", lambda p: (__import__("numpy").full(16000, .001, "float32"), 16000))
    monkeypatch.setattr(take_speech, "cached_transcription", lambda k, a, hot, lang, cache: [
        {"text": "Chamado", "start": 0.1, "end": 0.5}, {"text": "bom", "start": 0.5, "end": 0.9}])
    words_stage.stage_words(ed, tmp_path)
    assert seen == ["R1"]
    assert ed.take("B1").words == []
    caps = (tmp_path / "captions.js").read_text(encoding="utf-8")
    assert "Chamado" in caps
    with pytest.raises(KeyError):
        adlib.resolve(ed, "B1:bom")
    assert adlib.resolve(ed, "B1+0.25") == pytest.approx(ed.take("B1").out + 0.25)


def test_review_skips_broll_takes(tmp_path, monkeypatch):
    ed = _load(tmp_path, [{"id": "B1", "start": 2.0, "end": 3.0, "audio": "mute"}])
    monkeypatch.setattr("audio.base.gravacao.extract_wav", lambda *a, **k: tmp_path / "x.wav")
    monkeypatch.setattr("audio.base.gravacao.read_wav", lambda p: (__import__("numpy").zeros(16000, "float32"), 16000))
    report, problems, items = {}, [], []
    review.check_voice(ed, tmp_path, tmp_path, problems, items, report)
    assert report["takes"] == [] and problems == [] and items == []
    review.check_cut_edges(ed, tmp_path, items, report)
    assert report["cutEdges"] == []


def test_anchor_errors_suggest_the_accented_word(tmp_path):
    ed = _load(tmp_path, [{"id": "R9", "start": 0.0, "end": 1.0, "text": "A *máquina?"},
                          {"id": "B1", "start": 2.0, "end": 3.0, "audio": "mute"}])
    ed.take("R9").words = [{"text": "A", "start": 0.1, "end": 0.2}, {"text": "máquina?", "start": 0.2, "end": 0.6}]
    with pytest.raises(KeyError, match="did you mean máquina"):
        adlib.resolve(ed, "R9:maquina")
    with pytest.raises(KeyError, match="words: a máquina"):
        adlib.resolve(ed, "R9:computador")
    with pytest.raises(KeyError, match="no words"):
        adlib.resolve(ed, "B1:x")
