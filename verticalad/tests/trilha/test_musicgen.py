"""musicgen.py: procedural background music (numpy only).

Short renders (8-12 s) keep the suite quick; the properties checked are the ones build.py and
music.py rely on: exact duration, drop on the requested second with a clear energy lift, end on
a bar line with a decayed final hit (no fade), no clipping, room for speech in 1-4 kHz, a licence
note that music.py scan reads, and determinism with --seed."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import musicgen as mg

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "trilha" / "musicgen.py"
SR = mg.SR


def rms_db(x: np.ndarray, a: float, b: float) -> float:
    seg = x[int(round(a * SR)):int(round(b * SR))]
    return 20 * np.log10(np.sqrt(np.mean(seg.astype(np.float64) ** 2)) + 1e-12)


@pytest.fixture(scope="module")
def renders():
    """One short render per mood: 12 s, drop at 4 s (seed 7)."""
    return {m: mg.render(m, duration=12.0, drop_at=4.0, seed=7) for m in mg.MOODS}


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def test_same_seed_same_samples_other_seed_differs():
    a, ia = mg.render("tech-pulse", duration=8.0, drop_at=3.0, seed=11)
    b, ib = mg.render("tech-pulse", duration=8.0, drop_at=3.0, seed=11)
    c, _ = mg.render("tech-pulse", duration=8.0, drop_at=3.0, seed=12)
    assert np.array_equal(a, b) and ia == ib
    assert not np.array_equal(a, c)


@pytest.mark.parametrize("mood", sorted(mg.MOODS))
def test_duration_format_and_drop_position(renders, mood):
    x, info = renders[mood]
    assert x.shape == (12 * SR, 2) and x.dtype == np.float32
    assert info["duration"] == pytest.approx(12.0, abs=1 / SR)
    assert info["dropAt"] == pytest.approx(4.0, abs=1e-6)
    assert abs(info["bpm"] / mg.MOODS[mood]["bpm"] - 1) <= 0.15          # tempo nudged at most 15 %


def test_bars_keep_exact_tempo():
    x, info = mg.render("punchy", bars=6, bpm=120, drop_at=4.0, seed=1)
    bar = 2.0
    assert info["bpm"] == 120 and info["barSeconds"] == pytest.approx(bar)
    assert len(x) == 6 * bar * SR
    assert info["dropAt"] == pytest.approx(2 * bar)                       # nearest bar line to 4 s


@pytest.mark.parametrize("mood", sorted(mg.MOODS))
def test_drop_is_a_clear_energy_lift(renders, mood):
    x, info = renders[mood]
    d = info["dropAt"]
    lift = rms_db(x, d, d + 1.5) - rms_db(x, d - 2.0, d - 0.3)
    assert lift >= 3.5, f"{mood}: drop lift {lift:.1f} dB"
    # and the energy right after the drop is the loud section, not a peak inside the build
    assert rms_db(x, d, d + 1.5) >= rms_db(x, 0, d) + 3


@pytest.mark.parametrize("mood", sorted(mg.MOODS))
def test_no_clipping_and_true_peak_ceiling(renders, mood):
    x, _ = renders[mood]
    assert np.isfinite(x).all()
    assert np.abs(x).max() <= mg.TRUE_PEAK + 1e-6
    assert mg.true_peak(x.T.astype(np.float64)) <= mg.TRUE_PEAK * 1.001


@pytest.mark.parametrize("mood", sorted(mg.MOODS))
def test_ends_on_a_bar_with_a_decayed_final_hit(renders, mood):
    x, info = renders[mood]
    bars_after_drop = (info["duration"] - info["dropAt"]) / info["barSeconds"] - 0.5 * info["shortCadenceBar"]
    assert abs(bars_after_drop - round(bars_after_drop)) < 1e-6
    fa = info["finalAt"]
    assert info["duration"] - fa == pytest.approx(info["barSeconds"], abs=1e-6)   # final hit = last bar
    assert info["sections"][-2:] == ["cadence", "final"]
    hit, tail = rms_db(x, fa, fa + 0.2), rms_db(x, info["duration"] - 0.05, info["duration"])
    assert hit > -20, "the last bar starts with a real hit (cadence), not silence"
    assert tail < -45 and hit - tail > 30, "the final hit has rung out by the bar line (no cut, no long fade needed)"


@pytest.mark.parametrize("mood", sorted(mg.MOODS))
def test_leaves_room_for_speech(renders, mood):
    """1-4 kHz carries far less energy than in a typical mastered track (~ -13 dB of total)."""
    x, info = renders[mood]
    s = x[int(info["dropAt"] * SR):, 0].astype(np.float64)
    f = np.fft.rfftfreq(len(s), 1 / SR)
    p = np.abs(np.fft.rfft(s)) ** 2
    mid = 10 * np.log10(p[(f >= 1000) & (f < 4000)].sum() / p.sum())
    assert mid <= -17, f"{mood}: 1-4 kHz at {mid:.1f} dB of total"


def test_short_span_after_drop_uses_a_two_beat_cadence():
    """CTA drop 5 s before the end at 122 BPM: 2 bars would be 96 BPM and 3 bars 144 BPM, so the
    plan keeps ~120 BPM with drop bar + 2-beat IV-V turnaround + final bar; the end is still the
    final bar's bar line."""
    x, info = mg.render("tech-pulse", duration=10.0, drop_at=5.0, seed=3)
    assert info["bpm"] == pytest.approx(120.0) and info["shortCadenceBar"] is True
    assert info["sections"][-3:] == ["drop", "cadence", "final"]
    assert info["outroAt"] == pytest.approx(7.0) and info["finalAt"] == pytest.approx(8.0)
    assert len(x) == 10 * SR
    assert rms_db(x, 5.0, 6.5) - rms_db(x, 3.0, 4.7) >= 3.5


def test_fit_plan_errors():
    with pytest.raises(ValueError):
        mg.fit_plan(120, duration=10, bars=None, drop_at=10)
    with pytest.raises(ValueError):
        mg.fit_plan(120, duration=10, bars=None, drop_at=8.8)     # 1.2 s: no bar count near 120 BPM
    p = mg.fit_plan(122, duration=30, bars=None, drop_at=5)
    assert p["drop"] == 5 and p["post"] * p["bar"] == pytest.approx(25)


def test_cli_writes_wav_and_licence_note_and_never_overwrites(tmp_path):
    out = tmp_path / "faixa.wav"
    r = run("--mood", "calm-tech", "--duration", 8, "--drop-at", 3, "--seed", 4, "--out", out, "--json")
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout.strip().splitlines()[-1])
    a, sr = mg.read_wav(out)
    assert sr == 48000 and a.shape == (8 * 48000, 2)
    x, ref = mg.render("calm-tech", duration=8, drop_at=3, seed=4)
    assert np.abs(a - x).max() < 3 / 2 ** 23                        # 24-bit + dither
    note = tmp_path / "faixa - licença.txt"
    text = note.read_text(encoding="utf-8")
    assert "Origem: gerada por código (ClipForge musicgen), uso livre em todas as plataformas e anúncios" in text
    assert "Plataformas: instagram, facebook, tiktok, youtube, ads" in text
    assert "seed=4" in text and f"BPM: {ref['bpm']}" in text and "Virada: 3.000 s" in text
    assert "Aprovação: pendente" in text and "http" not in text
    assert info["dropAt"] == 3.0 and info["seed"] == 4
    before = (md5(out), md5(note))
    r = run("--mood", "punchy", "--duration", 8, "--drop-at", 3, "--out", out)
    assert r.returncode == 2 and "already exists" in r.stderr
    assert (md5(out), md5(note)) == before
    assert not list(tmp_path.glob(".*tmp*"))


@pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="ffmpeg/ffprobe not on PATH")
def test_register_adds_catalog_entry_without_touching_others(tmp_path):
    other = tmp_path / "outra.mp3"
    other.write_bytes(b"not audio, must stay untouched")
    cat = {"schema": "clipforge.track-catalog", "version": 1,
           "tracks": [{"id": "outra", "file": "outra.mp3", "title": "Outra", "licenseNote": None, "bpm": 100, "dropAt": 9}]}
    (tmp_path / "catalogo.json").write_text(json.dumps(cat), encoding="utf-8")
    r = run("--mood", "tech-pulse", "--duration", 11, "--drop-at", 3, "--seed", 2, "--register", "--dir", tmp_path, "--json")
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout.strip().splitlines()[-1])
    tid = info["id"]
    assert tid == "musicgen-tech-pulse-120bpm-a-minor-s2-11s"          # 8 s after the drop = 4 bars at 120
    doc = json.loads((tmp_path / "catalogo.json").read_text(encoding="utf-8"))
    by = {t["id"]: t for t in doc["tracks"]}
    assert by["outra"] == cat["tracks"][0]
    t = by[tid]
    assert t["file"] == f"{tid}.wav" and t["licenseNote"] == f"{tid} - licença.txt"
    assert t["origin"] == "generated" and t["platforms"] == ["instagram", "facebook", "tiktok", "youtube", "ads"]
    assert t["approved"] is False and t["contentIdFree"] is True and t["author"] == "ClipForge musicgen"
    assert t["bpm"] == info["bpm"] and t["dropAt"] == 3.0 and t["outroAt"] == info["outroAt"]
    assert t["duration"] == pytest.approx(11.0, abs=0.01)
    assert other.read_bytes() == b"not audio, must stay untouched"
    r = run("--mood", "tech-pulse", "--duration", 11, "--drop-at", 3, "--seed", 2, "--register", "--dir", tmp_path)
    assert r.returncode == 2


def test_edit_mode_fits_video_and_anchor(tmp_path):
    """--edit/--work: duration = edit total, drop on the anchor word (timing.js of the build)."""
    timing = {"fps": 30, "frames": 240, "total": 8.0,
              "words": {"T1": [["ola", 1.2, 1.5], ["mundo", 1.6, 2.0]], "T2": [["compre", 4.2, 4.6], ["agora", 4.7, 5.0]]}}
    work = tmp_path / "work"; work.mkdir()
    (work / "timing.js").write_text(f"window.TIMING = {json.dumps(timing)};\n", encoding="utf-8")
    edit = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "teste", "brand": "atomx",
            "source": "nao-usado.mov", "fps": 30, "frame": {}, "intro": {"seconds": 1.0},
            "takes": [{"id": "T1", "start": 0, "end": 3, "text": "ola mundo"},
                      {"id": "T2", "start": 3, "end": 6, "text": "compre agora"}],
            "endCard": {"seconds": 1.0}, "overlay": {"timeline": "timeline.js"}, "output": "x.mp4"}
    (tmp_path / "edit.json").write_text(json.dumps(edit), encoding="utf-8")
    out = tmp_path / "fit.wav"
    r = run("--mood", "punchy", "--edit", tmp_path / "edit.json", "--work", work, "--drop-on", "T2:compre", "--out", out, "--json")
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout.strip().splitlines()[-1])
    assert info["duration"] == pytest.approx(8.0, abs=1 / SR)
    assert info["dropAt"] == pytest.approx(4.2, abs=1e-6)
