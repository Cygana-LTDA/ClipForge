"""bounds.py: take bounds, pause splits and cut points from the energy of the voice, on synthetic
signals (harmonic "words", band-limited noise for the «s», a -60 dB floor).

Cygana «site feito por IA» (07/12/2026): frente B set every take's bounds by hand from the energy
(Whisper edges ate syllables or left breaths) and split a take at a 1.1 s pause; frente A found the
cut after «imagens» at the start of the «s» of «mostra», because the valley was still -18 dB."""
import json
import wave

import numpy as np
import pytest

import adlib
import bounds
import media_cache
import module_home
import take_speech

SR = bounds.SR


def tone(n, f0=150.0, amp=0.2, harmonics=12):
    t = np.arange(n) / SR
    return amp * sum(np.sin(2 * np.pi * f0 * h * t) / h for h in range(1, harmonics + 1)) / 1.5


def hiss(n, lo=3500.0, hi=7500.0, amp=0.08, seed=1):
    spec = np.fft.rfft(np.random.default_rng(seed).normal(size=n))
    f = np.fft.rfftfreq(n, 1 / SR)
    spec[(f < lo) | (f > hi)] = 0
    x = np.fft.irfft(spec, n)
    return amp * x / (np.std(x) + 1e-12)


def signal(total, parts, seed=0):
    """parts: [(start, end, kind, amp)] with kind 'voice' or 'hiss'."""
    a = np.random.default_rng(seed).normal(scale=0.001, size=int(total * SR))     # -60 dB floor
    for t0, t1, kind, amp in parts:
        i0, i1 = int(t0 * SR), int(t1 * SR)
        seg = tone(i1 - i0, amp=amp) if kind == "voice" else hiss(i1 - i0, amp=amp)
        ramp = np.minimum(1, np.minimum(np.arange(i1 - i0), np.arange(i1 - i0)[::-1]) / (0.005 * SR))
        a[i0:i1] += seg * ramp
    return a.astype(np.float32)


def W(text, start, end):
    return {"text": text, "start": start, "end": end}


# "Agora veja | (1.1 s) | esse aqui": Whisper starts 0.28 s early and stretches the last word 0.6 s
PAUSED = [(1.00, 1.80, "voice", 0.2), (1.86, 2.40, "voice", 0.2), (3.50, 4.20, "voice", 0.2), (4.26, 4.90, "voice", 0.2)]
PAUSED_WORDS = [W("Agora", 0.72, 1.80), W("veja", 1.86, 2.40), W("esse", 3.50, 4.20), W("aqui.", 4.26, 5.50)]


def test_bounds_follow_the_voice_not_the_whisper_edges():
    en = bounds.analyse(signal(6.0, PAUSED), SR, 0.0)
    r = bounds.take_bounds(en, PAUSED_WORDS, (0.8, 5.6))
    s, e = r["suggest"]
    assert s == pytest.approx(1.00 - bounds.LEAD, abs=0.02)
    assert e == pytest.approx(4.90 + bounds.TAIL, abs=0.02)
    assert not r["start"]["joined"] and not r["end"]["joined"]
    assert r["start"]["onset"] == pytest.approx(1.00, abs=0.02) and r["end"]["offset"] == pytest.approx(4.90, abs=0.02)


def test_a_pause_over_the_limit_splits_the_take():
    en = bounds.analyse(signal(6.0, PAUSED), SR, 0.0)
    (p,) = bounds.take_bounds(en, PAUSED_WORDS, (0.8, 5.6))["pauses"]
    assert (p["after"], p["before"]) == ("veja", "esse")
    assert p["seconds"] == pytest.approx(1.1, abs=0.05)          # the 25 ms frames smear the edges a little
    (a0, a1), (b0, b1) = p["pieces"]
    assert a1 == pytest.approx(2.40 + bounds.TAIL, abs=0.02) and b0 == pytest.approx(3.50 - bounds.LEAD, abs=0.02)
    assert a0 < a1 < b0 < b1
    # the same silence under --pause 1.2 is not a split point, and short gaps between words never are
    assert bounds.take_bounds(en, PAUSED_WORDS, (0.8, 5.6), pause=1.2)["pauses"] == []


def test_the_suggestion_widens_a_take_that_cuts_a_syllable():
    en = bounds.analyse(signal(6.0, PAUSED), SR, 0.0)
    r = bounds.take_bounds(en, PAUSED_WORDS, (1.20, 4.60))       # current bounds inside the voice
    assert r["suggest"][0] < 1.0 and r["suggest"][1] > 4.9


def test_tail_and_lead_stop_halfway_to_the_neighbouring_voice():
    # another sentence 0.16 s after: the tail (0.12 s) shrinks to half the silence (0.08 s)
    parts = [(0.50, 0.89, "voice", 0.2), (1.05, 1.80, "voice", 0.2), (1.96, 2.40, "voice", 0.2)]
    en = bounds.analyse(signal(3.0, parts), SR, 0.0)
    r = bounds.take_bounds(en, [W("só", 1.05, 1.80)], (1.0, 1.85))
    assert not r["start"]["joined"] and not r["end"]["joined"]
    assert r["suggest"][0] == pytest.approx(1.05 - bounds.LEAD, abs=0.02)
    assert r["suggest"][1] == pytest.approx(1.88, abs=0.02)


# "imagem|sem": the voice runs on without a pause; a soft dip, then the «s» of the next word
JOINED = [(1.00, 2.00, "voice", 0.2), (2.00, 2.06, "voice", 0.03), (2.06, 2.20, "hiss", 0.08), (2.20, 3.20, "voice", 0.2)]


def test_joined_speech_is_cut_before_the_fricative_of_the_next_word():
    en = bounds.analyse(signal(4.0, JOINED), SR, 0.0)
    r = bounds.take_bounds(en, [W("Uma", 0.7, 1.4), W("imagem", 1.45, 2.0)], (0.9, 2.1))
    assert r["end"]["joined"]
    c = r["end"]["cut"]
    assert c["fricative"][0] == pytest.approx(2.06, abs=0.02) and c["fricative"][1] == pytest.approx(2.20, abs=0.02)
    assert c["valley"]["aboveThr"] > 0                       # no silence to cut in
    assert c["t"] == pytest.approx(2.05, abs=0.02) and "antes" in c["why"]
    assert r["suggest"][1] == c["t"]


def test_a_word_ending_in_s_keeps_its_own_fricative():
    en = bounds.analyse(signal(4.0, JOINED), SR, 0.0)
    c = bounds.take_bounds(en, [W("imagens", 1.0, 2.1)], (0.9, 2.2))["end"]["cut"]
    assert c["t"] == pytest.approx(2.21, abs=0.02) and "imagens" in c["why"]


def test_a_short_silence_is_the_cut_and_a_flat_join_uses_the_valley():
    gap = [(1.00, 2.00, "voice", 0.2), (2.10, 3.00, "voice", 0.2)]
    c = bounds.cut_point(bounds.analyse(signal(3.5, gap), SR, 0.0), 1.85, 2.3)
    assert c["valley"]["aboveThr"] < 0 and 2.0 <= c["t"] <= 2.1 and "pausa" in c["why"]
    flat = [(1.00, 2.00, "voice", 0.2), (2.00, 2.08, "voice", 0.02), (2.08, 3.00, "voice", 0.2)]
    c = bounds.cut_point(bounds.analyse(signal(3.5, flat), SR, 0.0), 1.85, 2.3)
    assert c["fricative"] is None and c["t"] == pytest.approx(2.04, abs=0.04) and "vale" in c["why"]


def test_joined_start_is_cut_between_the_sentences():
    parts = [(0.40, 1.94, "voice", 0.2), (1.94, 2.00, "voice", 0.03), (2.00, 3.00, "voice", 0.2)]
    en = bounds.analyse(signal(3.5, parts), SR, 0.0)
    r = bounds.take_bounds(en, [W("Agora", 2.0, 2.6), W("vou", 2.6, 3.0)], (1.9, 3.1))
    assert r["start"]["joined"] and r["suggest"][0] == pytest.approx(1.97, abs=0.04)


def test_without_words_the_voice_inside_the_take_is_used():
    en = bounds.analyse(signal(6.0, PAUSED), SR, 0.0)
    r = bounds.take_bounds(en, [], (0.8, 5.6))
    assert r["suggest"][0] == pytest.approx(0.94, abs=0.02) and r["suggest"][1] == pytest.approx(5.02, abs=0.02)
    assert any("só pela energia" in n for n in r["notes"])


def test_cut_after_a_named_word():
    en = bounds.analyse(signal(4.0, JOINED), SR, 0.0)
    words = [W("Uma", 0.7, 1.4), W("imagem", 1.45, 2.0), W("sem", 2.06, 2.5), W("nada", 2.5, 3.2)]
    c = bounds.cut_after(en, words, 1)
    assert c["after"] == "imagem" and c["t"] == pytest.approx(2.05, abs=0.02)
    assert bounds.parse_cuts(["R2:imagem", "R1:o#2"]) == [("R2", "imagem", 1), ("R1", "o", 2)]
    assert bounds.find_word(words, "Imagem", 1) == 1 and bounds.find_word(words, "imagem", 2) is None


# ---------------------------------------------------------------- the CLI on an edit

def write_wav(path, a):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


def edit_workspace(tmp_path, take=(0.8, 5.6)):
    write_wav(tmp_path / "raw.wav", signal(6.5, PAUSED))
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "pixel",
           "sources": {"A": {"file": "raw.wav"}}, "fps": 30, "intro": {"seconds": 0.0},
           "variant": "organic", "endCard": "none",
           "takes": [{"id": "R1", "source": "A", "start": take[0], "end": take[1], "text": "Agora veja|esse aqui."},
                     {"id": "B1", "source": "A", "start": 0.0, "end": 0.5, "audio": "mute"}],
           "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4"}
    (tmp_path / "edit.json").write_text(json.dumps(doc), encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    return tmp_path / "edit.json", work


def test_cli_reads_words_json_and_writes_the_report(tmp_path, capsys):
    edit, work = edit_workspace(tmp_path)
    # words stage output: OUTPUT seconds, the take at out 0.0 with src [0.8, 5.6]
    module_home.write_js(work / "timing.js", "TIMING", {"takes": [{"id": "R1", "out": 0.0, "end": 4.8, "src": [0.8, 5.6]}]})
    (work / "words.json").write_text(json.dumps({"R1": [[w["text"], round(w["start"] - 0.8, 3), round(w["end"] - 0.8, 3)]
                                                        for w in PAUSED_WORDS]}), encoding="utf-8")
    before = edit.read_bytes()
    assert bounds.main([str(edit), "--work", str(work), "--cut", "R1:veja"]) == 0
    out = capsys.readouterr().out
    rep = json.loads((work / "review" / "bounds.json").read_text(encoding="utf-8"))
    (r,) = rep["takes"]                                     # the mute B-roll has no voice to bound
    assert r["take"] == "R1" and r["words"] == "words.json"
    assert r["suggest"][0] == pytest.approx(0.94, abs=0.02) and r["suggest"][1] == pytest.approx(5.02, abs=0.02)
    assert len(r["pauses"]) == 1 and r["cuts"][0]["after"] == "veja"
    assert "R1  src 0.800–5.600 -> sugerido" in out and "pausa de 1.0" in out and "corte depois de «veja»" in out
    assert edit.read_bytes() == before                     # the edit never changes


def test_cli_falls_back_to_the_shared_whisper_cache(tmp_path, capsys):
    edit, work = edit_workspace(tmp_path)
    # timing.js of other bounds: words.json is stale and ignored
    module_home.write_js(work / "timing.js", "TIMING", {"takes": [{"id": "R1", "out": 0.0, "end": 4.0, "src": [1.0, 5.0]}]})
    (work / "words.json").write_text(json.dumps({"R1": [["x", 0.0, 0.1]]}), encoding="utf-8")
    ed = adlib.load_edit(edit)
    k = ed.takes[0]
    shared, meta = take_speech.shared_words(k, "", "pt")
    media_cache.write_entry_json(shared, {**meta, "words": [{**w, "start": max(0.0, w["start"] - k.start), "end": w["end"] - k.start}
                                                             for w in PAUSED_WORDS]})
    assert bounds.main([str(edit), "--work", str(work), "--json", str(tmp_path / "b.json")]) == 0
    (r,) = json.loads((tmp_path / "b.json").read_text(encoding="utf-8"))["takes"]
    assert r["words"] == "cache (shared)" and len(r["pauses"]) == 1
    # without any words: energy only, and it says so
    shared.unlink()
    (work / "words.json").unlink()
    assert bounds.main([str(edit), "--work", str(work), "--json", str(tmp_path / "c.json")]) == 0
    (r,) = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))["takes"]
    assert r["words"] is None and r["suggest"][0] == pytest.approx(0.94, abs=0.02)
    assert "sem palavras em cache" in capsys.readouterr().out


def test_cli_rejects_a_cut_in_an_unknown_take(tmp_path):
    edit, work = edit_workspace(tmp_path)
    with pytest.raises(SystemExit, match="R9"):
        bounds.main([str(edit), "--work", str(work), "--cut", "R9:x"])
