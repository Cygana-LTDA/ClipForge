"""speakers.py --by pitch (2026-12-07, Pixel «O chamado que todo T.I. recebe»): the client is a phone
voice at almost the T.I.'s level, so the level split sees one voice. These synthetic takes (two
harmonic voices at 120 and 220 Hz, 3 dB apart) check the pitch measure (ingest.median_f0), the
split (ingest.pitch_groups), the labels, the default (still by level) and the speakers.json shape."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import adlib  # noqa: E402
import ingest  # noqa: E402
import speakers  # noqa: E402
import takes  # noqa: E402

SR = 16000


def voice(f0: float, dur: float, db: float, wobble: float = 0.03, seed: int = 0) -> np.ndarray:
    """A voiced vowel: 6 harmonics with falling amplitude, a slow intonation wobble and a little noise."""
    t = np.arange(int(dur * SR)) / SR
    f = f0 * (1 + wobble * np.sin(2 * np.pi * 3 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(k * ph) / k for k in range(1, 7))
    x += 0.02 * np.random.default_rng(seed).standard_normal(len(t))
    return x / np.sqrt(np.mean(x ** 2)) * 10 ** (db / 20)


def take(script):
    """script: [(text, f0 or None for noise, seconds, dB)] with 0.1 s gaps -> (audio, words)."""
    parts, words, t = [], [], 0.0
    for i, (text, f0, dur, db) in enumerate(script):
        seg = voice(f0, dur, db, seed=i) if f0 else np.random.default_rng(i).standard_normal(int(dur * SR)) * 10 ** (db / 20)
        parts += [seg, np.zeros(int(0.1 * SR))]
        words.append({"text": text, "start": round(t, 3), "end": round(t + dur, 3), "p": 0.9})
        t += dur + 0.1
    return np.concatenate(parts), words


# T.I. (120 Hz, -20 dB) and the client on the phone (220 Hz, -23 dB), alternating lines
DIALOGUE = [("Oi,", 220, 0.3, -23), ("por", 220, 0.25, -23), ("favor", 220, 0.35, -23),
            ("Qual", 120, 0.3, -20), ("computador?", 120, 0.5, -20),
            ("O", 220, 0.2, -23), ("meu", 220, 0.3, -23), ("sss", None, 0.15, -30), ("né?", 220, 0.3, -23),
            ("Tá,", 120, 0.3, -20), ("mas", 120, 0.25, -20), ("desde", 120, 0.35, -20), ("quando?", 120, 0.45, -20)]


@pytest.fixture
def dialogue():
    a, words = take(DIALOGUE)
    speakers.measure_levels(words, a, SR)
    speakers.measure_pitch(words, a, SR)
    return a, words


def test_pitch_is_measured_per_word(dialogue):
    _, words = dialogue
    for w, (_, f0, _, _) in zip(words, DIALOGUE):
        if f0:
            assert w["f0"] == pytest.approx(f0, rel=0.06), w
        else:
            assert w["f0"] is None, w                         # noise: unvoiced


def test_the_level_split_sees_one_voice_and_the_pitch_split_two(dialogue):
    _, words = dialogue
    assert speakers.speaker_threshold([w["db"] for w in words])["split"] is False
    g = ingest.pitch_groups([w["f0"] for w in words])
    assert g["split"] is True and 120 < g["threshold"] < 220


def test_the_louder_pitch_group_is_the_presenter_by_default(dialogue):
    _, words = dialogue
    g = ingest.pitch_groups([w["f0"] for w in words])
    assert speakers.label_by_pitch(words, g) == "low"
    who = {w["text"]: w["speaker"] for w in words}
    assert [who[x] for x in ("Qual", "computador?", "Tá,", "quando?")] == ["presenter"] * 4
    assert [who[x] for x in ("Oi,", "favor", "meu", "né?")] == ["offscreen"] * 4
    assert who["sss"] == "offscreen"                          # unvoiced: the nearest voiced word's side
    assert all(w["gaze"] == "unknown" for w in words)
    phrases = speakers.group_phrases(words)
    assert [p["speaker"] for p in phrases] == ["offscreen", "presenter", "offscreen", "presenter"]


def test_presenter_group_can_be_named(dialogue):
    _, words = dialogue
    g = ingest.pitch_groups([w["f0"] for w in words])
    assert speakers.label_by_pitch(words, g, "high") == "high"
    assert {w["text"]: w["speaker"] for w in words}["Oi,"] == "presenter"


def test_one_voice_with_intonation_is_not_split():
    a, words = take([(f"w{i}", f0, 0.3, -20) for i, f0 in enumerate([110, 125, 140, 118, 132, 105, 128, 138])])
    speakers.measure_levels(words, a, SR)
    speakers.measure_pitch(words, a, SR)
    g = ingest.pitch_groups([w["f0"] for w in words])
    assert g["split"] is False and "one voice" in g["reason"]
    assert speakers.label_by_pitch(words, g) is None
    assert {w["speaker"] for w in words} == {"presenter"}


def test_cli_by_pitch_keeps_the_speaker_map_shape(tmp_path, monkeypatch, dialogue):
    a, words = dialogue
    plain = [{k: w[k] for k in ("text", "start", "end", "p")} for w in words]
    monkeypatch.setattr(adlib, "ffprobe_json", lambda src: {"format": {"duration": str(len(a) / SR)}})
    monkeypatch.setattr(adlib, "extract_wav", lambda src, out, *rest: out)
    monkeypatch.setattr(adlib, "read_wav", lambda p: (a, SR))
    monkeypatch.setattr(speakers, "transcribe_by_region", lambda *args, **kw: [dict(w) for w in plain])
    monkeypatch.setattr(speakers.facelib, "probe_frame", lambda src: (1080, 1920, False))
    monkeypatch.setattr(speakers.facelib, "resolve_face", lambda *args, **kw: {"x": None, "y": None, "method": "none"})

    def run(*extra):
        monkeypatch.setattr(sys, "argv", ["speakers.py", "raw.MOV", "--work", str(tmp_path), *extra])
        speakers.main()
        return json.loads((tmp_path / "speakers.json").read_text(encoding="utf-8"))

    d = run("--by", "pitch")
    assert (d["schema"], d["version"], d["split"]) == ("clipforge.speaker-map", 1, True)
    assert isinstance(d["threshold"], float) and d["floorDb"] == -30.0          # the level evidence stays
    assert d["by"] == "pitch" and d["pitch"]["presenter"] == "low" and d["clusters"]["levelSplit"] is False
    assert {w["speaker"] for w in d["words"]} == {"presenter", "offscreen"}
    assert all(set(w) >= {"text", "start", "end", "speaker", "gaze", "db", "f0"} for w in d["words"])
    assert all(p["speaker"] in ("presenter", "offscreen") and "gazeStrip" in p for p in d["phrases"])
    # takes.py does not take the level threshold of a pitch map as the cut between the voices
    assert takes.pick_threshold(None, d) == (-30.0, "speakers.json por tom (piso de nível)")

    d = run()                                                                  # default: by level, as before
    assert "by" not in d and "pitch" not in d and d["split"] is False
    assert {w["speaker"] for w in d["words"]} == {"presenter"} and "f0" not in d["words"][0]
    with pytest.raises(SystemExit):
        run("--by", "pitch", "--threshold", "-27")


# IRISAC «O desconto das duas» (09/12): one man reading the client and answering, his intonation
# spread 1.68x, and the labels flipping inside the same sentence. Ratio alone called it two voices.
ONE_MAN = [("Então", 130, .25, -22), ("me", 140, .2, -22), ("manda", 215, .25, -22), ("uma", 135, .2, -22),
           ("só", 128, .25, -22), ("com", 210, .2, -22), ("o", 132, .15, -22), ("desconto", 220, .35, -22),
           ("das", 138, .2, -22), ("duas", 125, .3, -22), ("Fica", 230, .25, -22), ("trinta", 225, .3, -22),
           ("reais", 140, .3, -22), ("para", 205, .2, -22), ("você", 130, .3, -22)]


def test_labels_that_alternate_word_by_word_are_one_voice():
    a, words = take(ONE_MAN)
    speakers.measure_levels(words, a, SR)
    speakers.measure_pitch(words, a, SR)
    f0 = [w["f0"] for w in words]
    assert ingest.pitch_groups(f0)["split"] is True                           # ratio alone: "two voices"
    g = ingest.pitch_groups(f0, phrases=ingest.voiced_phrases(words))
    assert g["split"] is False and g["threshold"] is None
    assert g["alternating"] is True and g["flips"] >= 4 and "alternate word by word" in g["reason"]
    assert g["ratio"] >= 1.35                                                  # the evidence stays
    assert speakers.label_by_pitch(words, g) is None
    assert {w["speaker"] for w in words} == {"presenter"}


def test_a_lone_flip_inside_a_turn_takes_the_voice_of_its_phrase(dialogue):
    _, words = dialogue
    words[11]["f0"] = 230               # "desde", inside the T.I.'s last line, reads high for one word
    phrases = ingest.voiced_phrases(words)
    g = ingest.pitch_groups([w["f0"] for w in words], phrases=phrases)
    # one lone flip (8 % of this short window) is not enough to call it one voice: it takes 2
    assert g["split"] is True and g["flips"] == 1 and g["alternating"] is True
    assert speakers.label_by_pitch(words, g) == "low"
    desde = words[11]
    assert desde["speaker"] == "presenter" and desde["relabelled"] == "pitch"
    assert [p["speaker"] for p in speakers.group_phrases(words)] == ["offscreen", "presenter", "offscreen", "presenter"]


def test_a_pause_ends_the_phrase_so_a_one_word_reply_is_a_turn():
    w = lambda text, f0, s, e: {"text": text, "f0": f0, "start": s, "end": e}
    words = [w("Bom", 120, 0, .3), w("dia", 125, .3, .6), w("Oi?", 240, 1.4, 1.7), w("Tudo", 118, 2.5, 2.8), w("bem", 122, 2.8, 3.1)]
    phrases = ingest.voiced_phrases(words)
    assert [[x["text"] for x in p] for p in phrases] == [["Bom", "dia"], ["Oi?"], ["Tudo", "bem"]]
    assert ingest.flip_words(phrases, 170) == []
    glued = ingest.voiced_phrases([{**x, "start": i * .3, "end": i * .3 + .3} for i, x in enumerate(words)])
    assert [x["text"] for x in ingest.flip_words(glued, 170)] == ["Oi?"]


def test_cli_by_pitch_one_voice_alternating_keeps_everyone_presenter(tmp_path, monkeypatch):
    a, words = take(ONE_MAN)
    plain = [{k: w[k] for k in ("text", "start", "end", "p")} for w in words]
    monkeypatch.setattr(adlib, "ffprobe_json", lambda src: {"format": {"duration": str(len(a) / SR)}})
    monkeypatch.setattr(adlib, "extract_wav", lambda src, out, *rest: out)
    monkeypatch.setattr(adlib, "read_wav", lambda p: (a, SR))
    monkeypatch.setattr(speakers, "transcribe_by_region", lambda *args, **kw: [dict(w) for w in plain])
    monkeypatch.setattr(speakers.facelib, "probe_frame", lambda src: (1080, 1920, False))
    monkeypatch.setattr(speakers.facelib, "resolve_face", lambda *args, **kw: {"x": None, "y": None, "method": "none"})
    monkeypatch.setattr(sys, "argv", ["speakers.py", "raw.MOV", "--work", str(tmp_path), "--by", "pitch"])
    speakers.main()
    d = json.loads((tmp_path / "speakers.json").read_text(encoding="utf-8"))
    assert (d["schema"], d["version"], d["split"]) == ("clipforge.speaker-map", 1, False)
    assert d["pitch"]["alternating"] is True and d["pitch"]["split"] is False
    assert {w["speaker"] for w in d["words"]} == {"presenter"}
    # the old rule (no coherence) is one option away
    monkeypatch.setattr(sys, "argv", ["speakers.py", "raw.MOV", "--work", str(tmp_path), "--by", "pitch", "--pitch-max-flips", "1"])
    speakers.main()
    assert json.loads((tmp_path / "speakers.json").read_text(encoding="utf-8"))["split"] is True
