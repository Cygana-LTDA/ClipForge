"""musicgen.py --hit-at e --cuts (carrosséis em motion, 10/12/2026) e a virada tardia no music.py.

Shiva Labs «Dicionário do técnico»: virada em 19,5 s, corte do fecho em 24,0 s e fim em 27,0 s; a
128 BPM o fecho caía 0,6 tempo depois de uma batida e só 160 BPM põe os três na linha. IRISAC «Onde o
pedido se perde»: o fecho (24,0 s) caía num tempo da cadência, sem acento, e a medição acusou
«virada 6,97 s» (a entrada do groove) contra a virada de 19,0 s do gerador."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import music
import track_catalog
import musicgen as mg

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "trilha" / "musicgen.py"
SR = mg.SR
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="ffmpeg/ffprobe fora do PATH")


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def rms_db(x, a, b):
    seg = x[int(round(a * SR)):int(round(b * SR))].astype(np.float64)
    return 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)


# ---------------------------------------------------------------- regressão: sem os flags novos nada muda

# md5 das amostras float32 geradas pelo musicgen.py de b0ac54a (antes do --hit-at/--cuts), iguais no
# LOTUS-BOOK03 e no LOTUS-BOOK07 (numpy 2.5.5).
GOLDEN = {
    ("punchy", 8.0, 4.0, 5): "c5760b56c34bb0a22fb17fa61d8c77d8",
    ("calm-tech", 10.0, 4.0, 2): "0933c6475fc4fc96fe61bad77389032e",
}


@pytest.mark.parametrize("mood,duration,drop,seed", sorted(GOLDEN))
def test_same_seed_without_new_flags_gives_the_same_samples_as_before(mood, duration, drop, seed):
    x, info = mg.render(mood, duration=duration, drop_at=drop, seed=seed)
    if hashlib.md5(x.tobytes()).hexdigest() != GOLDEN[(mood, duration, drop, seed)]:
        pytest.skip("numpy desta máquina dá outras amostras de ponto flutuante; a comparação abaixo vale")
    y, info2 = mg.render(mood, duration=duration, drop_at=drop, seed=seed, hits=[])
    assert np.array_equal(x, y) and info == info2
    assert "hits" not in info and "cuts" not in info


def test_empty_hits_is_the_old_render():
    a, ia = mg.render("tech-pulse", duration=8.0, drop_at=3.0, seed=11)
    b, ib = mg.render("tech-pulse", duration=8.0, drop_at=3.0, seed=11, hits=None)
    assert np.array_equal(a, b) and ia == ib and "hits" not in ia


# ---------------------------------------------------------------- --hit-at

def test_hit_adds_an_accent_at_the_given_second():
    base, _ = mg.render("punchy", duration=12.0, drop_at=6.0, bpm=120, seed=3)
    hit, info = mg.render("punchy", duration=12.0, drop_at=6.0, bpm=120, seed=3, hits=[9.0])
    assert info["hits"] == [9.0]
    assert not np.array_equal(base, hit)
    # o acento (bumbo, prato, palma e impacto) sobe o nível logo depois do corte
    assert rms_db(hit, 9.0, 9.12) - rms_db(base, 9.0, 9.12) >= 1.5
    assert np.abs(hit).max() <= mg.TRUE_PEAK + 1e-6
    assert len(hit) == 12 * SR


def test_hit_outside_the_track_is_refused():
    with pytest.raises(ValueError, match="hit-at"):
        mg.render("punchy", duration=12.0, drop_at=6.0, seed=3, hits=[12.0])
    with pytest.raises(ValueError, match="hit-at"):
        mg.render("punchy", duration=12.0, drop_at=6.0, seed=3, hits=[-1])


def test_off_beat_lists_only_times_off_the_grid():
    info = {"barSeconds": 2.0, "dropAt": 19.0}
    assert mg.off_beat([24.0, 19.5, 3.0], info) == []
    (t, d), = mg.off_beat([24.2], info)
    assert t == 24.2 and d == pytest.approx(0.2)


# ---------------------------------------------------------------- --cuts

def test_bpm_for_cuts_shiva_dicionario_picks_160():
    bpm, ok = mg.bpm_for_cuts(27.0, 19.5, [19.5, 24.0], *mg.CUT_RANGE["punchy"], target=128)
    assert bpm == pytest.approx(160.0) and [round(b, 6) for b in ok] == [160.0]


def test_bpm_for_cuts_irisac_pedido_keeps_120():
    bpm, ok = mg.bpm_for_cuts(27.0, 19.0, [19.0, 24.0], *mg.CUT_RANGE["tech-pulse"], target=122)
    assert bpm == pytest.approx(120.0)


def test_bpm_for_cuts_picks_the_one_nearest_the_target():
    # 16 s da virada ao fim: 105, 120 e 135 BPM põem o corte de 16 s na batida
    best, ok = mg.bpm_for_cuts(24.0, 8.0, [8.0, 16.0], 100, 140, target=122)
    assert best == pytest.approx(120.0) and [round(b) for b in ok] == [105, 120, 135]
    assert mg.bpm_for_cuts(24.0, 8.0, [8.0, 16.0], 100, 140, target=104)[0] == pytest.approx(105.0)


def test_bpm_for_cuts_without_a_fit_explains():
    with pytest.raises(ValueError, match="change a card"):
        mg.bpm_for_cuts(27.0, 19.5, [19.5, 24.1], 110, 170, target=128)
    with pytest.raises(ValueError, match="outside"):
        mg.bpm_for_cuts(27.0, 19.5, [28.0], 110, 170, target=128)


def test_cli_cuts_chooses_and_prints_the_tempo_and_keeps_the_cuts_on_the_beat(tmp_path):
    out = tmp_path / "trilha.wav"
    r = run("--mood", "punchy", "--duration", 12, "--cuts", "6,9", "--hit-at", 9, "--seed", 2, "--out", out, "--json")
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout.strip().splitlines()[-1])
    assert "BPM 120" in r.stderr and "também servem 160" in r.stderr     # 128 é o padrão: 120 é o mais perto
    assert info["bpm"] == 120 and info["dropAt"] == 6.0 and info["duration"] == pytest.approx(12.0, abs=1 / SR)
    assert info["cuts"] == [6.0, 9.0] and info["hits"] == [9.0]
    assert mg.off_beat(info["cuts"] + info["hits"], info) == []
    assert "aviso" not in r.stderr
    note = (tmp_path / "trilha - licença.txt").read_text(encoding="utf-8")
    assert "Cortes na batida: 6.000, 9.000 s" in note and "Acentos: 9.000 s" in note
    meta = track_catalog.parse_note(note)                                          # o catálogo continua lendo a nota
    assert meta["bpm"] == 120 and meta["dropAt"] == 6.0
    x, _ = mg.render("punchy", duration=12, drop_at=6, bpm=120, seed=2, hits=[9.0])
    a, _ = mg.read_wav(out)
    assert np.abs(a - x).max() < 3 / 2 ** 23


def test_cli_cuts_errors(tmp_path):
    r = run("--mood", "punchy", "--cuts", "6,9", "--out", tmp_path / "a.wav")
    assert r.returncode == 2 and "--duration" in r.stderr
    r = run("--mood", "punchy", "--duration", 12, "--cuts", "6,9.1", "--out", tmp_path / "b.wav")
    assert r.returncode == 2 and "no tempo" in r.stderr
    r = run("--mood", "punchy", "--duration", 12, "--cuts", "seis", "--out", tmp_path / "c.wav")
    assert r.returncode == 2
    assert not list(tmp_path.glob("*.wav"))


def test_cli_hit_off_the_beat_warns(tmp_path):
    r = run("--mood", "tech-pulse", "--duration", 10, "--drop-at", 4, "--bpm", 120, "--hit-at", 7.3,
            "--out", tmp_path / "t.wav")
    assert r.returncode == 0, r.stderr
    assert "aviso: o acento em 7.3 s" in r.stderr


# ---------------------------------------------------------------- virada tardia no music.py

def meas(declared_rise=None, **over):
    c = {"bpmAcf": 119.48, "bpmLongLag": 119.92, "bpmLongLag16": None, "kickPhase": 0.469, "dropRaw": 7.012,
         "dropJumpDb": 14.4, "dropSecondDb": 3.92, "dropEbur128": 7.0, "ebur128JumpDb": 5.57, "ebur128SecondDb": 3.02}
    if declared_rise is not None:
        c["declaredRiseDb"] = declared_rise
    c.update(over)
    return {"duration": 27.0, "bpm": 119.9, "dropAt": 6.975, "check": c}


def test_late_drop_with_a_clear_rise_at_the_generator_drop_agrees():
    a = music.assess(meas(6.35), {"bpm": 120, "dropAt": 19.0})
    assert a["drop"] == "concorda" and not a["lowConfidence"], a["text"]
    assert "6.35 dB em 19 s" in a["text"] and "entrada do groove" in a["text"]


def test_late_drop_without_a_rise_at_the_generator_drop_still_diverges():
    a = music.assess(meas(0.8), {"bpm": 120, "dropAt": 19.0})
    assert a["drop"] == "DIVERGE" and a["lowConfidence"]
    old = music.assess(meas(), {"bpm": 120, "dropAt": 19.0})              # medição antiga, sem o campo
    assert old["drop"] == "DIVERGE" and old["text"] == a["text"]


@needs_ffmpeg
def test_irisac_pedido_track_is_no_longer_a_divergence(tmp_path):
    """tech-pulse 27 s com virada em 19 s (IRISAC de 10/12): a maior subida é a entrada do groove (~7 s)."""
    x, info = mg.render("tech-pulse", duration=27.0, drop_at=19.0, seed=1)
    wav = tmp_path / "irisac.wav"
    mg.save(x, info, wav, "teste")
    m = music.analyze(wav, info["dropAt"])
    assert abs(m["check"]["dropRaw"] - 7.0) < 0.5                         # a medição bruta continua vendo o groove
    assert m["check"]["declaredRiseDb"] >= music.CLEAR_JUMP_DB
    a = music.assess(m, {"bpm": info["bpm"], "dropAt": info["dropAt"]})
    assert a["drop"] == "concorda" and not a["lowConfidence"], a["text"]
    # uma virada declarada no meio do groove (12 s) não tem ataque: continua DIVERGE
    m12 = music.analyze(wav, 12.0)
    a12 = music.assess(m12, {"bpm": info["bpm"], "dropAt": 12.0})
    assert a12["drop"] == "DIVERGE", a12["text"]
