"""music.assess: tempo and drop measurement without false alarms (2026-12-10).

Cygana frente A/B and Parte 1 v2 (07-08/12): generated tracks whose exact BPM/drop come from the
generator were logged as «bpm DIVERGE» (the long ACF caught the peak one beat away, or the meter
measured the double tempo of a half-time groove) and «drop DIVERGE» (ebur128's warm-up values made a
rise at 3,9 s). Unit cases on hand-made measurements, signals for the estimators and two renders of
musicgen with the parameters of those tracks."""
import io
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

import music
import musicgen as mg

MUSIC = Path(__file__).resolve().parents[2] / "scripts" / "trilha" / "music.py"
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="ffmpeg/ffprobe not on PATH")


def meas(duration=40.0, bpm=96.0, drop=8.0, **check):
    """A measurement as analyze() returns it; `check` overrides the agreeing defaults."""
    c = {"bpmAcf": bpm, "bpmLongLag": bpm, "bpmLongLag16": bpm, "kickPhase": 0.05, "dropRaw": drop + 0.03,
         "dropJumpDb": 8.0, "dropSecondDb": 4.0, "dropEbur128": drop, "ebur128JumpDb": 3.5, "ebur128SecondDb": 1.5}
    c.update(check)
    return {"duration": duration, "bpm": bpm, "dropAt": drop, "check": c}


# ---------------------------------------------------------------- tempo

def test_generated_track_measured_at_double_tempo_is_not_a_divergence():
    """Parte 1 v2: generator 93,634 BPM, measured 187,25 -> «dobra», the generator's value holds."""
    m = meas(duration=52.2, bpm=187.25, drop=3.8, bpmAcf=186.28, bpmLongLag=187.24, bpmLongLag16=187.19)
    a = music.assess(m, {"bpm": 93.634, "dropAt": 3.5})
    assert a["bpm"] == "dobra" and "DIVERGE" not in a["text"]
    assert "dobro do gerador" in a["text"] and "vale o do gerador" in a["text"]
    half = music.assess(meas(bpm=64.0), {"bpm": 128.0, "dropAt": 8.0})
    assert half["bpm"] == "metade" and not half["lowConfidence"]


def test_generated_tempo_far_from_the_generator_still_diverges():
    a = music.assess(meas(bpm=110.0), {"bpm": 96.0, "dropAt": 8.0})
    assert a["bpm"] == "DIVERGE" and a["lowConfidence"] and a["text"].startswith("BAIXA CONFIANÇA")


def test_short_track_skips_the_long_acf():
    """Less than 32 beats after the drop: no long ACF, and that alone is not a doubt."""
    m = meas(duration=20.0, bpm=97.0, drop=8.0, bpmLongLag=None, bpmLongLag16=None)
    a = music.assess(m)
    assert a["bpm"] == "não verificado" and not a["lowConfidence"]
    assert "ACF longa não aplicável" in a["text"] and "DIVERGE" not in a["text"]


def test_medium_track_uses_16_beats_and_long_track_32():
    # 31.3 s after the drop at ~96 BPM = 50 beats: the 32-beat lag has too little overlap
    m = meas(duration=36.9, bpm=95.79, drop=5.546, bpmLongLag=96.49, bpmLongLag16=95.73)
    a = music.assess(m, {"bpm": 95.745, "dropAt": 5.567})
    assert a["bpm"] == "concorda" and "ACF 16 tempos 95.73" in a["text"]
    lic = music.assess(m)
    assert lic["bpm"] == "concorda" and not lic["lowConfidence"]
    long = music.assess(meas(duration=60.0, bpm=96.0, drop=8.0, bpmLongLag=96.2, bpmLongLag16=90.0))
    assert long["bpm"] == "concorda" and "ACF 32 tempos 96.2" in long["text"]


def test_licensed_tempo_disagreement_is_low_confidence():
    a = music.assess(meas(duration=60.0, bpmLongLag=97.5))
    assert a["bpm"] == "DIVERGE" and a["lowConfidence"]
    b = music.assess(meas(duration=60.0, bpmLongLag=None))
    assert b["bpm"] == "ambíguo" and b["lowConfidence"]


# ---------------------------------------------------------------- drop

def test_generated_drop_is_checked_against_the_generator_not_ebur128():
    m = meas(dropEbur128=3.9, ebur128JumpDb=3.4, ebur128SecondDb=1.0)
    a = music.assess(m, {"bpm": 96.0, "dropAt": 8.0})
    assert a["drop"] == "concorda" and not a["lowConfidence"]
    far = music.assess(meas(drop=10.0), {"bpm": 96.0, "dropAt": 8.0})
    assert far["drop"] == "DIVERGE" and far["lowConfidence"]


def test_generated_drop_outside_the_measurable_window_is_not_applicable():
    a = music.assess(meas(duration=52.2, drop=3.8), {"bpm": 96.0, "dropAt": 3.5})
    assert a["drop"] == "não aplicável" and "fora da janela" in a["text"] and not a["lowConfidence"]


def test_drop_without_a_clear_attack_is_not_applicable():
    soft = dict(dropJumpDb=2.2, dropSecondDb=1.8)
    gen = music.assess(meas(drop=10.0, **soft), {"bpm": 96.0, "dropAt": 8.0})
    assert gen["drop"] == "não aplicável" and "sem ataque claro" in gen["text"] and not gen["lowConfidence"]
    flat = music.assess(meas(dropJumpDb=6.0, dropSecondDb=5.5))      # another rise as big elsewhere
    assert flat["drop"] == "não aplicável"
    # a licensed track keeps the measured dropAt, but it is only a guess: listen
    assert flat["lowConfidence"] and "sem ataque claro" in flat["reasons"][0]


def test_licensed_drop_ebur128_rules():
    assert music.assess(meas(duration=60.0))["drop"] == "concorda"
    # short track: ebur128 is only reported
    short = music.assess(meas(duration=20.0, drop=8.0, dropEbur128=4.3, bpmLongLag=None, bpmLongLag16=None))
    assert short["drop"] == "não verificado" and not short["lowConfidence"] and "informativo" in short["text"]
    # ebur128 elsewhere without a clear rise of its own: ambiguous, not DIVERGE
    amb = music.assess(meas(duration=60.0, dropEbur128=4.3, ebur128JumpDb=4.25, ebur128SecondDb=3.69))
    assert amb["drop"] == "ambíguo" and amb["lowConfidence"]
    # both clear and apart: a real divergence
    div = music.assess(meas(duration=60.0, dropEbur128=20.0, ebur128JumpDb=6.0, ebur128SecondDb=2.0))
    assert div["drop"] == "DIVERGE" and div["lowConfidence"]
    # rise on the first measurable point: the drop may be earlier
    edge = music.assess(meas(duration=60.0, drop=4.0, dropRaw=4.02))
    assert edge["drop"] == "ambíguo" and edge["lowConfidence"]


def test_confidence_keeps_its_signature():
    assert music.confidence(meas(duration=60.0)) == music.assess(meas(duration=60.0))["text"]


# ---------------------------------------------------------------- estimators

def test_long_lag_needs_a_peak_inside_its_narrow_window():
    bpm = 96.0
    n = int(40 * music.FPS_ENV)
    env = np.zeros(n)
    t = np.arange(0, 40, 60 / bpm)
    env[np.round(t * music.FPS_ENV).astype(int)[:-1]] = 1.0
    assert music.tempo_long_lag(env, bpm, 16) == pytest.approx(bpm, rel=0.002)
    # asked 2 % off: the true peak is outside +-1.2 %, so no estimate instead of a wrong one
    assert np.isnan(music.tempo_long_lag(env, bpm * 1.02, 16))
    assert np.isnan(music.tempo_long_lag(env, bpm, 64))                        # lag longer than the track


def test_ebur128_warmup_values_do_not_make_a_drop():
    """The first momentary values (partial 400 ms window) read -70 LUFS: before 2026-12-10 they made
    a rise at 3,9 s in almost every generated track."""
    t = np.round(np.arange(0.1, 30.0, 0.1), 1)
    m = np.where(t < 0.4, -70.0, np.where(t < 12.0, -18.0, -16.5))
    series = list(zip(t.tolist(), m.tolist()))
    ev = {}
    assert music.drop_ebur128(series, 30.0, ev) == pytest.approx(12.0, abs=0.25)
    assert ev["jumpDb"] == pytest.approx(1.5, abs=0.1)


# ---------------------------------------------------------------- real renders

def render_wav(path: Path, **kw) -> dict:
    x, info = mg.render("calm-tech", key="D", scale="major", **kw)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(2); w.setsampwidth(3); w.setframerate(mg.SR)
        w.writeframes(mg.wav_bytes(x, np.random.default_rng(0)))
    path.write_bytes(buf.getvalue())
    return info


@pytest.mark.render
@needs_ffmpeg
def test_cygana_curto_track_measures_without_alarm(tmp_path):
    """Frente A (07/12): the Curto track (92,16 BPM, drop 6,6 s, 27,4 s) was «bpm DIVERGE (ACF 32
    tempos 95,15)» and «drop DIVERGE (ebur128 3,9)»."""
    wav = tmp_path / "curto.wav"
    info = render_wav(wav, bpm=92.16, seed=1, duration=27.433, drop_at=6.6)
    m = music.analyze(wav)
    a = music.assess(m, {"bpm": info["bpm"], "dropAt": info["dropAt"]})
    assert (a["bpm"], a["drop"], a["lowConfidence"]) == ("concorda", "concorda", False), a["text"]
    assert abs(m["check"]["dropEbur128"] - info["dropAt"]) < 1.0


@pytest.mark.render
@needs_ffmpeg
def test_cygana_parte1_v2_track_doubled_tempo_is_reported_as_such(tmp_path):
    """Parte 1 v2 (08/12): 93,634 BPM measured as 187,25 «bpm DIVERGE»; drop at 3,5 s, before the
    first measurable point."""
    wav = tmp_path / "parte1.wav"
    info = render_wav(wav, bpm=93.634, seed=1, duration=52.2, drop_at=3.5)
    m = music.analyze(wav)
    a = music.assess(m, {"bpm": info["bpm"], "dropAt": info["dropAt"]})
    assert a["bpm"] in ("concorda", "dobra") and a["drop"] == "não aplicável", a["text"]
    assert not a["lowConfidence"] and "DIVERGE" not in a["text"]


@needs_ffmpeg
def test_scan_writes_measure_check(tmp_path):
    """The catalog entry gets measureCheck (additive, still v1); a generated track keeps the generator's values."""
    r = subprocess.run([sys.executable, str(mg.__file__), "--mood", "punchy", "--duration", "20", "--drop-at", "5",
                        "--register", "--dir", str(tmp_path), "--id", "gerada", "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout.strip().splitlines()[-1])
    cat = json.loads((tmp_path / "catalogo.json").read_text(encoding="utf-8"))
    assert cat["schema"] == "clipforge.track-catalog" and cat["version"] == 1
    t = cat["tracks"][0]
    assert (t["bpm"], t["dropAt"]) == (info["bpm"], info["dropAt"])
    mc = t["measureCheck"]
    assert set(mc) == {"bpm", "drop", "lowConfidence", "reasons", "measured", "text"}
    assert mc["bpm"] == "concorda" and mc["drop"] == "concorda" and mc["lowConfidence"] is False
    assert abs(mc["measured"]["bpm"] - info["bpm"]) < 1.0
    assert "DIVERGE" not in r.stderr
