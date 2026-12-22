"""speakers.py / takes.py decisions that do not need Whisper or FFmpeg."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import speakers  # noqa: E402
import takes  # noqa: E402

# Word levels of the old Pixel map (IMG_0016, 4.5-8.0 s): ONE voice that k-means split in half.
PIXEL_ONE_VOICE = [-28.5, -17.1, -25.6, -23.6, -27.2, -20.9, -23.9]
# Cygana-like take: presenter -18..-28 dB, dictation -37..-48 dB.
CYGANA_TWO_VOICES = [-18.0, -21.5, -20.2, -24.0, -28.0, -22.3, -37.0, -41.0, -44.5, -48.0, -39.2]


def test_one_voice_take_is_not_split():
    r = speakers.speaker_threshold(PIXEL_ONE_VOICE)
    assert r["split"] is False
    assert r["low"] > speakers.DEFAULT_FLOOR
    assert "one voice" in r["reason"]


def test_two_voices_are_split_between_the_groups():
    r = speakers.speaker_threshold(CYGANA_TWO_VOICES)
    assert r["split"] is True
    assert -37.0 < r["threshold"] < -28.0
    assert r["separationDb"] >= speakers.DEFAULT_MIN_SEP


def test_low_group_below_floor_but_too_close_is_one_voice():
    # low centre -31.5 (< floor) but only 4 dB from the high centre
    r = speakers.speaker_threshold([-27.0, -28.0, -31.0, -32.0])
    assert r["split"] is False
    assert "apart" in r["reason"]
    # a looser minimum separation accepts the same values as two voices
    assert speakers.speaker_threshold([-27.0, -28.0, -31.0, -32.0], min_sep=3.0)["split"] is True


def test_floor_is_configurable():
    # with a floor above the quiet group the Pixel take still needs the 6 dB separation...
    assert speakers.speaker_threshold(PIXEL_ONE_VOICE, floor=-25.0)["split"] is False
    # ...and is split only when both guards are relaxed
    assert speakers.speaker_threshold(PIXEL_ONE_VOICE, floor=-25.0, min_sep=5.0)["split"] is True


@pytest.mark.parametrize("values", [[], [-95.0], [-99.0, -120.0]])
def test_no_measurable_words(values):
    r = speakers.speaker_threshold(values)
    assert r["split"] is False
    assert r["threshold"] == speakers.DEFAULT_FLOOR


def test_few_values():
    assert speakers.speaker_threshold([-22.0])["split"] is False
    assert speakers.speaker_threshold([-22.0, -24.0])["split"] is False
    r = speakers.speaker_threshold([-22.0, -41.0])
    assert r["split"] is True and r["threshold"] == pytest.approx(-31.5)


def test_quiet_only_window_is_never_promoted_to_presenter():
    r = speakers.speaker_threshold([-38.0, -40.0, -44.0, -47.0])
    assert r["split"] is True
    assert r["threshold"] == speakers.DEFAULT_FLOOR
    words = [{"text": "x", "db": v} for v in (-38.0, -40.0, -44.0, -47.0)]
    speakers.label_words(words, r["threshold"], r["split"])
    assert {w["speaker"] for w in words} == {"offscreen"}


def test_label_words_without_split_marks_everyone_presenter():
    words = [{"text": "a", "db": -45.0}, {"text": "b", "db": -20.0}]
    speakers.label_words(words, -27.0, False)
    assert [w["speaker"] for w in words] == ["presenter", "presenter"]
    assert all(w["gaze"] == "unknown" for w in words)


def test_label_words_with_split_uses_threshold():
    words = [{"text": "a", "db": -45.0}, {"text": "b", "db": -20.0}, {"text": "c", "db": -30.0}]
    speakers.label_words(words, -30.0, True)
    assert [w["speaker"] for w in words] == ["offscreen", "presenter", "presenter"]


def _w(text, start, end, db, speaker):
    return {"text": text, "start": start, "end": end, "db": db, "speaker": speaker}


def test_smooth_islands_returns_soft_words_inside_presenter_speech():
    # AtomX D (212.45-216.7 s): "o" and "visita" fell just under the -29.3 dB threshold
    words = [_w("com", 213.49, 213.71, -28.0, "presenter"), _w("o", 213.71, 213.77, -30.7, "offscreen"),
             _w("AtomX?", 213.77, 214.33, -28.0, "presenter"), _w("uma", 214.83, 214.99, -23.9, "presenter"),
             _w("visita", 214.99, 215.33, -29.4, "offscreen"), _w("técnica", 215.33, 215.77, -27.1, "presenter"),
             _w("da", 216.39, 216.57, -27.8, "presenter"), _w("bio.", 216.57, 216.73, -31.0, "offscreen")]
    changed = speakers.smooth_islands(words, -29.3)
    assert [w["text"] for w in changed] == ["o", "visita"]
    assert all(w["relabelled"] == "island" for w in changed)
    assert words[-1]["speaker"] == "offscreen"        # end of a phrase: never touched


def test_smooth_islands_keeps_real_dictation():
    words = [_w("padrão,", 34.98, 35.44, -22.2, "presenter"),            # Cygana R4, dictation 0.0 s later
             _w("Vai", 35.44, 35.68, -37.8, "offscreen"), _w("para", 35.68, 35.84, -35.9, "offscreen"),
             _w("que", 37.47, 37.6, -25.0, "presenter"),
             _w("Calma,", 38.35, 38.91, -41.7, "offscreen"),                 # pause before and too quiet
             _w("vai", 39.01, 39.12, -21.5, "presenter"),
             _w("x", 39.12, 39.2, -45.0, "offscreen"), _w("y", 39.2, 39.3, -21.0, "presenter")]  # 14 dB under
    assert speakers.smooth_islands(words, -31.6) == []
    long_run = [_w("a", 0.0, 0.2, -20.0, "presenter")] + \
        [_w(t, 0.2 + i * 0.2, 0.4 + i * 0.2, -33.0, "offscreen") for i, t in enumerate("bcd")] + \
        [_w("e", 0.8, 1.0, -20.0, "presenter")]
    assert speakers.smooth_islands(long_run, -31.0) == []         # 3 words: a dictated phrase, not an island


def test_group_phrases_by_speaker_and_gap():
    words = [
        {"text": "Seu", "start": 10.0, "end": 10.2, "db": -20.0, "speaker": "presenter"},
        {"text": "fluxo", "start": 10.3, "end": 10.6, "db": -22.0, "speaker": "presenter", "mouthMotion": 1.0},
        {"text": "de", "start": 11.6, "end": 11.7, "db": -21.0, "speaker": "presenter"},  # gap 1.0 s
        {"text": "pedidos", "start": 11.8, "end": 12.2, "db": -40.0, "speaker": "offscreen"},
    ]
    ph = speakers.group_phrases(words)
    assert [p["text"] for p in ph] == ["Seu fluxo", "de", "pedidos"]
    assert ph[0]["db"] == -21.0 and ph[0]["mouthMotion"] == 1.0
    assert "mouthMotion" not in ph[1]
    assert all(p["gazeStrip"] is None for p in ph)


def test_motion_check_flags_disagreement():
    ph = [{"speaker": "presenter", "start": 0, "end": 1, "mouthMotion": 0.1},
          {"speaker": "offscreen", "start": 1, "end": 2, "mouthMotion": 3.0},
          {"speaker": "presenter", "start": 2, "end": 3, "mouthMotion": 2.0},
          {"speaker": "offscreen", "start": 3, "end": 4}]
    notes = speakers.motion_check(ph, still=0.5)
    assert len(notes) == 2 and "phrase 0" in notes[0] and "phrase 1" in notes[1]


def test_split_by_level_separates_presenter_from_following_dictation():
    import numpy as np
    # Shiva-like region 0-5 s: presenter at -20 dB (with a 0.2 s dip), then dictation at -36 dB
    env = np.r_[np.full(10, -20.0), np.full(2, -40.0), np.full(10, -21.0), np.full(28, -36.0)]
    units = speakers.split_by_level(env, [{"start": 0.0, "end": 5.0}], -30.0)
    assert [(u["start"], u["end"], u["loud"]) for u in units] == [(0.0, 2.2, True), (2.2, 5.0, False)]


def test_split_by_level_keeps_short_soft_words_with_the_phrase():
    import numpy as np
    # Pixel-like one-voice region: a 0.5 s soft stretch inside loud speech stays in one clip
    env = np.r_[np.full(10, -60.0), np.full(11, -21.0), np.full(5, -31.0), np.full(11, -22.0)]   # 1 s silence first
    units = speakers.split_by_level(env, [{"start": 1.0, "end": 3.7}], -30.0)
    assert [(u["start"], u["end"], u["loud"]) for u in units] == [(1.0, 3.7, True)]


def test_transcribe_by_region_isolates_regions(monkeypatch):
    import numpy as np
    calls = []

    def fake_transcribe(audio, hotwords, language):
        calls.append(len(audio) / 16000)
        # Whisper stretches the last word past the clip: it must be clipped to the clip end
        return [{"text": "a", "start": 0.1, "end": 0.3, "p": 0.9}, {"text": "b", "start": 0.4, "end": 99.0, "p": 0.9}]

    monkeypatch.setattr(speakers.adlib, "transcribe", fake_transcribe)
    a = np.zeros(16000 * 10, np.float32)
    regions = [{"start": 1.0, "end": 2.0}, {"start": 2.2, "end": 3.0}, {"start": 8.0, "end": 8.05}]
    words = speakers.transcribe_by_region(a, 16000, regions, "", "pt")
    # region 1: 0.85-2.1 (pad stops at the middle of the 0.2 s gap); region 2: 2.1-3.15;
    # region 3 (0.05 s + pads = 0.35 s) is still transcribed
    assert calls[0] == pytest.approx(1.25) and calls[1] == pytest.approx(1.05)
    assert words[0]["start"] == pytest.approx(0.95) and words[1]["end"] == pytest.approx(2.1)
    assert words[2]["start"] == pytest.approx(2.2) and words[3]["end"] == pytest.approx(3.15)
    assert all(w["end"] >= w["start"] for w in words)


def test_measure_levels_gives_zero_length_words_a_real_level():
    import numpy as np
    sr = 16000
    a = np.zeros(sr * 2, np.float32)
    a[sr:sr + sr // 2] = 0.1 * np.sin(np.arange(sr // 2) * 0.3)      # tone at 1.0-1.5 s (~ -23 dB)
    words = [{"start": 1.2, "end": 1.2}, {"start": 1.1, "end": 1.4}, {"start": 0.2, "end": 0.5}]
    speakers.measure_levels(words, a, sr)
    assert -26 < words[0]["db"] < -20 and -26 < words[1]["db"] < -20
    assert words[2]["db"] < -90
    # offset: words in raw-file time, audio starting at 10 s
    w = [{"start": 11.2, "end": 11.2}]
    speakers.measure_levels(w, a, sr, offset=10.0)
    assert w[0]["db"] == words[0]["db"]


def test_phrase_level_ignores_unmeasured_words():
    words = [{"text": "a", "start": 0.0, "end": 0.2, "db": -20.0, "speaker": "presenter"},
             {"text": "b", "start": 0.2, "end": 0.2, "db": -99.0, "speaker": "presenter"}]
    assert speakers.group_phrases(words)[0]["db"] == -20.0


def test_write_json_atomic(tmp_path):
    p = tmp_path / "speakers.json"
    speakers.write_json_atomic(p, {"schema": speakers.SCHEMA, "text": "ação"})
    assert json.loads(p.read_text(encoding="utf-8"))["text"] == "ação"
    assert not (tmp_path / "speakers.json.tmp").exists()


# ---------------------------------------------------------------- takes.py

def _map(tmp_path, source, **kw):
    d = {"schema": "clipforge.speaker-map", "version": 1, "source": str(source), "threshold": -31.0,
         "floorDb": -30.0, "split": True, "face": {"x": 500, "y": 900, "method": "auto", "size": 200}}
    d.update(kw)
    (tmp_path / "speakers.json").write_text(json.dumps(d), encoding="utf-8")


def test_takes_threshold_precedence(tmp_path):
    src = tmp_path / "raw.MOV"
    assert takes.pick_threshold(None, None) == (takes.LEGACY_THRESHOLD, "default")
    assert takes.pick_threshold(-25.0, None)[0] == -25.0
    _map(tmp_path, src)
    smap = takes.speaker_map(tmp_path, str(src))
    assert takes.pick_threshold(None, smap)[0] == -31.0
    assert takes.pick_threshold(-25.0, smap)[0] == -25.0      # explicit flag still wins
    _map(tmp_path, src, split=False, threshold=-24.0)
    assert takes.pick_threshold(None, takes.speaker_map(tmp_path, str(src)))[0] == -30.0


def test_takes_ignores_maps_of_other_sources_and_legacy_maps_without_words(tmp_path):
    _map(tmp_path, tmp_path / "other.MOV")
    assert takes.speaker_map(tmp_path, str(tmp_path / "raw.MOV")) is None
    (tmp_path / "speakers.json").write_text(json.dumps({"source": str(tmp_path / "raw.MOV"), "threshold": -24.2}),
                                            encoding="utf-8")
    assert takes.speaker_map(tmp_path, str(tmp_path / "raw.MOV")) is None



def test_takes_reads_legacy_maps_with_the_v1_split_rule(tmp_path):
    # lote 30/11 maps have no schema; the contract reads them as v0. Their own threshold is not
    # trusted: the split is re-decided from the stored word levels (speakers.speaker_threshold).
    src = tmp_path / "raw.MOV"

    def legacy(levels, threshold):
        words = [{"text": f"w{i}", "start": i, "end": i + 0.5, "db": db, "speaker": "presenter"} for i, db in enumerate(levels)]
        (tmp_path / "speakers.json").write_text(json.dumps({"source": str(src), "threshold": threshold, "words": words}),
                                                encoding="utf-8")
        return takes.speaker_map(tmp_path, str(src))

    # Shiva Labs IMG_0041: presenter ~-24 dB, dictation ~-38 dB -> two voices, threshold between them
    smap = legacy([-23, -24, -25, -22, -26, -38, -39, -37, -40, -99], -32.1)
    assert smap["legacy"] and smap["split"] and smap["legacyThreshold"] == -32.1
    thr, src_name = takes.pick_threshold(None, smap)
    assert -33 < thr < -29 and "legado" in src_name
    # Pixel IMG_0016: one voice whose loud/soft words v0 split in half -> one voice, floor
    smap = legacy([-20, -21, -20.5, -24, -25, -24.6], -22.6)
    assert smap["split"] is False and takes.pick_threshold(None, smap)[0] == -30.0
    # another source, or no measurable words: ignored
    (tmp_path / "speakers.json").write_text(json.dumps({"source": str(tmp_path / "o.MOV"), "threshold": -30,
                                                        "words": [{"db": -20}, {"db": -40}]}), encoding="utf-8")
    assert takes.speaker_map(tmp_path, str(src)) is None

class _Args:
    source = "raw.MOV"
    face = None
    edit = None
    take = None
    no_auto_face = False


def test_takes_range_face_precedence(tmp_path):
    args = _Args()
    calls = []

    def fake_auto(src, t0, t1):
        calls.append((t0, t1))
        return {"x": 1.0, "y": 2.0, "method": "auto", "size": 50}

    # no speakers.json: heuristic on the range +-2 s
    assert takes.range_face(args, {}, None, 210.0, 215.0, auto=fake_auto)["x"] == 1.0
    assert calls == [(208.0, 217.0)]
    # speakers.json with a face track: the block covering the range, without running the heuristic
    smap = {"face": {"x": 400, "y": 900, "method": "auto"},
            "faceTrack": [{"start": 0, "end": 30, "x": 400, "y": 900, "method": "auto"},
                          {"start": 200, "end": 220, "x": 520, "y": 910, "method": "auto"}]}
    f = takes.range_face(args, {}, smap, 210.0, 215.0, auto=fake_auto)
    assert (f["x"], f["from"]) == (520, "speakers.json") and len(calls) == 1
    # speakers.json without a track: its single face
    assert takes.range_face(args, {}, {"face": smap["face"]}, 210.0, 215.0, auto=fake_auto)["x"] == 400
    # --face wins over everything
    args.face = "10,20"
    assert takes.range_face(args, {"x": 10.0, "y": 20.0, "method": "manual"}, smap, 0, 1)["method"] == "manual"
    # no face at all and the heuristic disabled: legacy crop
    args.face, args.no_auto_face = None, True
    assert takes.range_face(args, {}, None, 0, 1)["x"] is None


def test_takes_parse_range():
    assert takes.parse_range("59.5:64.5") == (59.5, 64.5)
    for bad in ("64.5:59.5", "a:b", "10", "-1:2"):
        with pytest.raises(SystemExit):
            takes.parse_range(bad)


def test_transcribe_by_region_flushes_one_progress_line_per_region(monkeypatch):
    """With stdout redirected to a file the run looked stuck for ~10 min on the first line: each
    transcribed region must reach the file (flushed) before the next Whisper pass starts."""
    import io
    import numpy as np

    class FileLikeStdout(io.StringIO):
        def __init__(self):
            super().__init__()
            self.flushed = ""

        def flush(self):
            self.flushed = self.getvalue()

    out = FileLikeStdout()
    monkeypatch.setattr(sys, "stdout", out)
    seen_before_call = []

    def fake_transcribe(audio, hotwords, language):
        seen_before_call.append(out.flushed)
        return [{"text": "a", "start": 0.1, "end": 0.3, "p": 0.9}]

    monkeypatch.setattr(speakers.adlib, "transcribe", fake_transcribe)
    a = np.zeros(16000 * 10, np.float32)
    regions = [{"start": 1.0, "end": 2.0}, {"start": 4.0, "end": 5.0}, {"start": 8.0, "end": 9.0}]
    speakers.transcribe_by_region(a, 16000, regions, "", "pt", offset=100.0)
    lines = [ln for ln in out.flushed.splitlines() if ln.startswith("região ")]
    assert [ln.split()[1] for ln in lines] == ["1/3", "2/3", "3/3"]
    assert "100.85-102.15" in lines[0] and "1 palavra" in lines[0]      # raw-file times (window offset)
    assert "região 1/3" in seen_before_call[1] and "região 2/3" in seen_before_call[2]


# ---------------------------------------------------------------- phrase limits by energy (2026-12-21)
SR = 16000


def _voice(spans, seconds, room=-62.0):
    """Synthetic audio: a noise floor at `room` dB and noise bursts [(start, end, dB)] over it."""
    import numpy as np
    rng = np.random.default_rng(7)
    a = rng.standard_normal(int(seconds * SR)).astype(np.float32) * 10 ** (room / 20)
    for s, e, level in spans:
        i, j = int(s * SR), int(e * SR)
        a[i:j] = rng.standard_normal(j - i).astype(np.float32) * 10 ** (level / 20)
    return a


def _word(text, start, end, speaker="presenter"):
    return {"text": text, "start": start, "end": end, "p": 0.9, "speaker": speaker}


def test_refine_moves_the_dictation_start_to_the_energy():
    # Shiva IMG_0038: Whisper starts the dictated line at 91.00 s, on the tail of the presenter's line;
    # the energy says 91.45 s. The audio starts at 85 s (a window), so `offset` is covered too.
    a = _voice([(3.0, 6.1, -20), (6.45, 8.0, -38)], 10)
    line = [_word("na", 88.0, 90.0), _word("cama.", 90.0, 91.0)]
    said = [_word("O", 91.0, 91.6, "offscreen"), _word("notebook", 91.6, 93.0, "offscreen")]
    changed = speakers.refine_phrases(line + said, [line, said], a, SR, offset=85.0)
    assert said[0]["start"] == pytest.approx(91.45, abs=0.03)
    assert line[-1]["end"] == pytest.approx(91.1, abs=0.03)
    assert said[0]["refined"] is True and said[0]["boundaryShiftMs"]["start"] == pytest.approx(450, abs=30)
    assert {id(w) for w in changed} == {id(said[0]), id(line[-1])}
    assert "refined" not in line[0] and "refined" not in said[1]       # inner limits are Whisper's


def test_refine_leaves_good_limits_stop_consonants_and_flat_audio_alone():
    ok = [_word("tudo", 1.0, 1.5), _word("bem", 1.5, 2.0)]
    assert speakers.refine_phrases(ok, [ok], _voice([(1.0, 2.0, -20)], 3), SR) == []
    # a 60 ms closure right after the start ("a-parelho") is not where the phrase begins
    stop = [_word("aparelho", 1.0, 2.0)]
    assert speakers.refine_phrases(stop, [stop], _voice([(1.0, 1.2, -20), (1.26, 2.0, -20)], 3), SR) == []
    # the room is as loud as the voice: no evidence, Whisper's times stay
    flat = [_word("oi", 1.0, 1.5)]
    assert speakers.refine_phrases(flat, [flat], _voice([(1.2, 1.5, -40)], 3, room=-46.0), SR) == []


def test_refine_never_squeezes_a_word_to_nothing():
    # a shout just before Whisper's word: the energy would leave 40 ms of it
    ph = [_word("quê?!", 1.42, 1.76)]
    assert speakers.refine_phrases(ph, [ph], _voice([(1.0, 1.46, -10)], 3), SR) == []
    assert (ph[0]["start"], ph[0]["end"]) == (1.42, 1.76)


def test_refine_is_bounded_by_the_window_and_the_neighbour():
    far = [_word("oi", 1.0, 2.5)]                             # the voice starts 1.2 s later: another problem
    speakers.refine_phrases(far, [far], _voice([(2.2, 2.5, -20)], 4), SR)
    assert far[0]["start"] == 1.0
    one, two = [_word("sim", 1.0, 1.5)], [_word("não", 1.5, 2.0, "offscreen")]
    speakers.refine_phrases(one + two, [one, two], _voice([(1.0, 2.0, -20)], 3), SR)     # glued, no pause
    assert one[0]["end"] <= two[0]["start"]
    assert (one[0]["start"], two[0]["end"]) == (1.0, 2.0)


def test_group_phrases_carries_the_refined_limits():
    words = [{**_word("a", 0.4, 0.6), "db": -20, "refined": True, "boundaryShiftMs": {"start": 400, "end": 0}},
             {**_word("b", 0.6, 1.0), "db": -20}]
    p, = speakers.group_phrases(words)
    assert p["refined"] is True and p["boundaryShiftMs"] == {"start": 400, "end": 0}
    assert "refined" not in speakers.group_phrases([{**_word("c", 0, 1), "db": -20}])[0]


def test_backstage_chat_near_the_threshold_is_not_the_presenter():
    # the chat sits around -33 dB with the cut at -31.5: its louder words crossed it one by one
    chat = [("você", -34.0), ("quer", -30.4), ("que", -33.5), ("eu", -30.9), ("repita", -33.0), ("de", -34.2)]
    words = [_w("padrão.", 0.0, 0.5, -20.0, "x")]
    words += [_w(t, 1.0 + i * 0.3, 1.3 + i * 0.3, db, "x") for i, (t, db) in enumerate(chat)]
    speakers.label_words(words, -31.5, True)
    assert [w["speaker"] for w in words].count("presenter") == 3
    speakers.smooth_islands(words, -31.5)
    assert [w["speaker"] for w in words] == ["presenter"] + ["offscreen"] * 6
    phrases = speakers.group_phrases(words)
    assert [p["text"] for p in speakers.mark_near_threshold(phrases, -31.5)] == [phrases[1]["text"]]
    assert phrases[1]["nearThreshold"] is True and "nearThreshold" not in phrases[0]


def test_a_presenter_reply_inside_the_chat_stays_the_presenters():
    words = [_w("repete?", 0.0, 0.4, -36.0, "offscreen"), _w("Sim.", 0.5, 0.8, -21.0, "presenter"),
             _w("vai", 0.9, 1.2, -35.0, "offscreen")]
    assert speakers.smooth_islands(words, -30.0) == []


def test_region_cache_transcribes_a_region_once(tmp_path, monkeypatch):
    import build
    import numpy as np
    assert speakers.WHISPER == build.WHISPER_TAG              # the same decoder settings as the takes' words
    raw = tmp_path / "raw.MOV"
    raw.write_bytes(b"not a video, only an identity")
    calls = []
    monkeypatch.setattr(speakers.adlib, "transcribe", lambda clip, hot, lang: calls.append(len(clip)) or [
        {"text": "oi", "start": 0.1, "end": 0.3, "p": 0.9}])
    a = np.zeros(SR * 4, np.float32)
    regions = [{"start": 1.0, "end": 2.0}]

    def run(hot=""):
        return speakers.transcribe_by_region(a, SR, regions, hot, "pt", offset=10.0,
                                             recognize=speakers.region_cache(str(raw), hot, "pt"))
    first = run()
    assert run() == first and len(calls) == 1
    run("Pixel")                                              # other hotwords: another reading
    assert len(calls) == 2


# ---------------------------------------------------------------- takes.py: the first word of a range

def test_range_words_uses_real_context_and_the_energy_onset(monkeypatch):
    heard = []

    def fake(clip, hotwords, language):
        heard.append(len(clip) / SR)
        return [{"text": "antes", "start": 0.0, "end": 0.4, "p": 0.9},        # 1.5-1.9 s: before the range
                {"text": "Tudo", "start": 0.5, "end": 1.2, "p": 0.9},         # glued to the range start (2.0)
                {"text": "bem", "start": 1.2, "end": 1.6, "p": 0.9}]
    monkeypatch.setattr(takes.adlib, "transcribe", fake)
    a = _voice([(1.2, 1.8, -20), (2.45, 3.1, -20)], 5)
    words, on, off = takes.range_words(a, SR, 2.0, 4.0, "", "pt")
    assert heard == [pytest.approx(2.5)]
    assert [w["text"] for w in words] == ["Tudo", "bem"]
    assert on == pytest.approx(2.45, abs=0.02) and off == pytest.approx(3.1, abs=0.02)
    assert words[0]["start"] == pytest.approx(on) and words[0]["startShiftMs"] == pytest.approx(450, abs=20)
    assert "startShiftMs" not in words[1]
    takes.measure_levels(words, a, SR)
    assert words[0]["db"] > -22                               # over silence it read about -24 and fell


def test_range_words_at_the_start_of_the_file_and_in_silence(monkeypatch):
    monkeypatch.setattr(takes.adlib, "transcribe", lambda clip, hot, lang: [{"text": "Oi", "start": 0.0, "end": 0.5, "p": 1.0}])
    a = _voice([(0.0, 0.5, -20)], 2)
    words, on, _ = takes.range_words(a, SR, 0.0, 1.0, "", "pt")
    assert words[0]["start"] == 0.0 and on == pytest.approx(0.0, abs=0.02) and "startShiftMs" not in words[0]
    words, on, off = takes.range_words(_voice([], 2), SR, 0.0, 1.0, "", "pt")
    assert (on, off) == (None, None) and len(words) == 1
