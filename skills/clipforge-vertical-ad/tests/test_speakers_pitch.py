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
