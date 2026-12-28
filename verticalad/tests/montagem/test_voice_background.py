"""Background voice in the review (Cygana react 07/12, nota geral item 8): the director's
«Localização» at -54 dB went into the presenter's line. Heard words 25 dB or more under the median
word level of the take (raw audio) are «fundo»: out of the caption comparison, listed apart, and a
warning when the caption carries them."""
import shutil
import types
import wave

import numpy as np
import pytest

import review

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")


def test_background_flags_against_the_median():
    med, flags = review.background_flags([-20.0, -22.0, -21.0, -50.0, None, -45.0])
    assert med == -22.0 and flags == [False, False, False, True, False, False]   # -45 is 23 dB under: kept
    assert review.background_flags([-20.0, -60.0]) == (None, [False, False])        # too few words


def test_word_level_is_the_voiced_part_of_the_span():
    env = np.full(300, -60.0)
    env[100:150] = -18.0                       # 1.0-1.5 s voiced
    assert review.word_level(env, 0.01, 0.8, 1.6) == pytest.approx(-18.0)      # loose Whisper span
    assert review.word_level(env, 0.01, 2.0, 2.5) == pytest.approx(-60.0)
    assert review.word_level(env, 0.01, 5.0, 6.0) is None


def _words(*spec):
    return [{"text": t, "start": s, "end": e} for t, s, e in spec]


def test_drop_background_removes_the_word_and_its_caption_token():
    heard = _words(("Abre", 1.0, 1.3), ("o", 1.3, 1.4), ("site", 1.4, 1.8), ("Localização", 1.9, 2.4), ("agora", 2.5, 2.9))
    heard_words = [{**w, "norm": w["text"].lower(), "wi": i} for i, w in enumerate(heard)]
    caption = ["Abre", "o", "site", "Localização", "agora"]
    exp_words = [{"text": t, "norm": t.lower(), "i": i} for i, t in enumerate(caption)]
    take_words = [{"text": w["text"], "start": w["start"] + 0.05, "end": w["end"]} for w in heard]   # the build's alignment
    bg = [{"i": 3, "text": "Localização", "start": 1.9, "end": 2.4, "db": -54.0, "below": 30.0, "inCaption": False}]
    exp, hw = review.drop_background(exp_words, heard_words, bg, take_words)
    assert [w["norm"] for w in exp] == ["abre", "o", "site", "agora"]
    assert [w["norm"] for w in hw] == ["abre", "o", "site", "agora"]
    assert bg[0]["inCaption"] is True
    assert review.compare_take([w["norm"] for w in exp], [w["norm"] for w in hw])["diffs"] == []


def test_a_background_word_missing_from_the_caption_is_not_a_divergence():
    heard = _words(("Abre", 1.0, 1.3), ("o", 1.3, 1.4), ("site", 1.4, 1.8), ("Localização", 1.9, 2.4))
    heard_words = [{**w, "norm": w["text"].lower(), "wi": i} for i, w in enumerate(heard)]
    exp_words = [{"text": t, "norm": t.lower(), "i": i} for i, t in enumerate(["Abre", "o", "site"])]
    bg = [{"i": 3, "text": "Localização", "start": 1.9, "end": 2.4, "db": -54.0, "below": 30.0, "inCaption": False}]
    before = review.compare_take([w["norm"] for w in exp_words], [w["norm"] for w in heard_words])
    assert [d["kind"] for d in before["diffs"]] == ["caption"]
    exp, hw = review.drop_background(exp_words, heard_words, bg, heard)
    assert review.compare_take([w["norm"] for w in exp], [w["norm"] for w in hw])["diffs"] == []
    assert bg[0]["inCaption"] is False


def _wav(path, sr, segments, total):
    a = np.zeros(int(total * sr), np.float32)
    t = np.arange(len(a)) / sr
    for s, e, dbfs in segments:
        m = (t >= s) & (t < e)
        a[m] = (10 ** (dbfs / 20) * np.sqrt(2)) * np.sin(2 * np.pi * 220 * t[m])
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(np.clip(np.round(a * 32767), -32768, 32767).astype("<i2").tobytes())


@needs_ffmpeg
def test_background_of_take_measures_the_raw_audio(tmp_path):
    # raw: three words at -20 dB and one at -52 dB (the director), take = raw 0-4 s at output 1-5 s
    raw = tmp_path / "raw.wav"
    _wav(raw, 48000, [(0.2, 0.6, -20), (0.8, 1.2, -21), (1.4, 1.8, -20), (2.2, 2.7, -52)], 4.0)
    k = types.SimpleNamespace(id="R1", start=0.0, end=4.0, out=1.0, out_end=5.0, source_path=raw)
    ww = _words(("Abre", 1.2, 1.6), ("o", 1.8, 2.2), ("site", 2.4, 2.8), ("Localização", 3.2, 3.7))
    voice = np.zeros(16000 * 6, np.float32)          # voice.wav fallback is not used: the raw exists
    r = review.background_of_take(k, ww, voice, 16000, tmp_path)
    assert [b["text"] for b in r["words"]] == ["Localização"]
    assert r["words"][0]["below"] >= 25 and r["median"] == pytest.approx(-20, abs=2.5)
    # without the raw file the take is measured on voice.wav (output time)
    k.source_path = tmp_path / "missing.mov"
    v = np.zeros(16000 * 6, np.float32)
    tt = np.arange(len(v)) / 16000
    for s, e, dbfs in [(1.2, 1.6, -20), (1.8, 2.2, -20), (2.4, 2.8, -20), (3.2, 3.7, -55)]:
        m = (tt >= s) & (tt < e)
        v[m] = 10 ** (dbfs / 20) * np.sqrt(2) * np.sin(2 * np.pi * 220 * tt[m])
    r = review.background_of_take(k, ww, v, 16000, tmp_path)
    assert [b["text"] for b in r["words"]] == ["Localização"]


@needs_ffmpeg
def test_check_voice_with_numbers_and_a_background_word(tmp_path, monkeypatch):
    # the take says "Abre o site, dá trinta" with the director's «Localização» (-52 dB) in the middle;
    # the caption writes "Abre o site, dá 30." Whisper is replaced by fixed words (output seconds).
    import json
    import adlib
    spoken = [("Abre", 1.2, 1.6, -20), ("o", 1.7, 1.9, -21), ("site,", 2.0, 2.4, -20), ("Localização", 2.6, 3.1, -52),
              ("dá", 3.4, 3.6, -20), ("trinta", 3.7, 4.2, -20)]
    _wav(tmp_path / "raw.wav", 48000, [(s - 1.0, e - 1.0, d) for _, s, e, d in spoken], 4.0)
    _wav(tmp_path / "voice.wav", 48000, [(s, e, d) for _, s, e, d in spoken], 6.0)
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "pixel", "overlay": {"timeline": "t.js"},
           "sources": {"A": {"file": "raw.wav"}}, "fps": 30, "intro": {"seconds": 1.0}, "endCard": {"seconds": 1.0},
           "takes": [{"id": "R1", "source": "A", "start": 0, "end": 4, "text": "Abre o site, dá 30."}], "output": "x.mp4"}
    (tmp_path / "edit.json").write_text(json.dumps(doc), encoding="utf-8")
    ed = adlib.load_edit(tmp_path / "edit.json")
    k = ed.takes[0]
    k.words = [{"text": t, "start": s, "end": e} for t, s, e, _ in spoken if t != "Localização"]
    k.words[-1]["text"] = "30."

    def fake(clip, silence, hot, lang):
        s0 = k.out - review.TAKE_PAD
        return [{"text": " " + t, "start": s - s0 + silence, "end": e - s0 + silence} for t, s, e, _ in spoken]
    monkeypatch.setattr(review, "_recognize", fake)
    problems, items, report = [], [], {"warnings": []}
    rv = tmp_path / "review"; rv.mkdir()
    review.check_voice(ed, tmp_path, rv, problems, items, report)
    assert problems == [] and items == []
    t = report["takes"][0]
    assert t["similarityElided"] == 1.0 and not t["problem"]
    assert [(b["take"], b["text"], b["inCaption"]) for b in report["voiceBackground"]] == [("R1", "Localização", False)]
    assert report["warnings"] == []
