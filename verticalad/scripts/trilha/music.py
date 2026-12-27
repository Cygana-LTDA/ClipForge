"""Music catalog and "swap the track without re-rendering the video" (item 5).

  scan   measure every track in Clips/_trilhas (duration, BPM, drop) and create/update
         catalogo.json (clipforge.track-catalog v1; additive fields origin, platforms, approved,
         outroAt). Tracks made by musicgen.py ("Origem: gerada por código" in the note) keep the
         exact BPM / drop / outro the generator wrote in the note; the measurement is only logged.
         Every entry gets measureCheck (additive): the verdict of assess() on the measurement
         (concorda / dobra / metade / não aplicável / não verificado / ambíguo / DIVERGE per
         tempo and drop, plus lowConfidence when only listening can decide).
  apply  rebuild music.wav + mix.wav for another licensed track and remux the already rendered
         video with -c:v copy (no frame is re-encoded). The drop lands on --drop-on, else the
         edit's music.dropOn, else the track's anchor (dropOn), else the last take.

usage:
  .venv/Scripts/python.exe verticalad/scripts/trilha/music.py scan [--dir Clips/_trilhas]
  .venv/Scripts/python.exe verticalad/scripts/trilha/music.py apply EDIT.json --work DIR
       --track <id|file> [--drop-on ANCHOR] [--drop-at SEC] --output OUT.mp4 [--json] [--dir Clips/_trilhas]

Safety rules (see docs/index.html and the ARQUITETURA notes of item 5):
- scan never deletes, moves or rewrites audio files or licence notes; it only writes catalogo.json
  (atomic tmp + replace) and keeps entries whose file disappeared.
- apply never overwrites OUT (exit 2) and refuses a track without a licence note: the catalog is
  the record of what the user licensed, so a track without a note is never mixed in.
- apply writes OUT through a hidden partial file that is removed on failure, Ctrl+C, SIGTERM or
  SIGBREAK. A hard kill (TerminateProcess) cannot run cleanup; the next apply for the same OUT
  removes that stale partial (it is always our own ".<name>.partial.mp4").
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib  # noqa: E402

REPO = adlib.MODULE_DIR.parent
DEFAULT_DIR = REPO / "Clips" / "_trilhas"
CATALOG_NAME = "catalogo.json"
CATALOG_SCHEMA = "clipforge.track-catalog"
STEMS_SCHEMA = "clipforge.vertical-ad-stems"
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac"}
AN_SR = 22050
HOP = 512
FPS_ENV = AN_SR / HOP          # onset-envelope frames per second (~43.07)


class Cancelled(Exception):
    pass


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def progress(n: int) -> None:
    print(f"PROGRESS {int(n)}", flush=True)


# ---------------------------------------------------------------- process helpers

_child: subprocess.Popen | None = None


def run(cmd: list[str], binary: bool = False) -> subprocess.CompletedProcess:
    """Like adlib.run, but keeps a handle on the child so a cancellation kills FFmpeg before the
    partial output is removed (otherwise FFmpeg could keep the file open/locked on Windows)."""
    global _child
    _child = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = _child.communicate()
    except BaseException:
        _child.kill(); _child.wait()
        raise
    finally:
        rc = _child.returncode
        _child = None
    if not binary:
        out = out.decode("utf-8", "replace")
    err = err.decode("utf-8", "replace")
    if rc != 0:
        raise RuntimeError(f"command failed ({rc}): {' '.join(cmd[:6])} ...\n{err[-2000:]}")
    return subprocess.CompletedProcess(cmd, rc, out, err)


def _raise_cancel(signum, frame):
    raise Cancelled(f"signal {signum}")


def install_signal_handlers() -> None:
    for name in ("SIGTERM", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), _raise_cancel)


def probe_duration(path: Path) -> float:
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)])
    d = float(json.loads(r.stdout)["format"]["duration"])
    if not (0 < d < 24 * 3600):
        raise RuntimeError(f"ffprobe returned an implausible duration for {path}: {d}")
    return d


def decode_mono(path: Path, sr: int = AN_SR) -> np.ndarray:
    r = run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], binary=True)
    a = np.frombuffer(r.stdout, np.float32)
    if len(a) < sr:
        raise RuntimeError(f"{path}: decoded less than one second of audio")
    return a


def ebur128(path: Path, extra: str = "") -> tuple[list[tuple[float, float]], float | None, float | None]:
    """Momentary loudness series (t, M) plus integrated LUFS and true peak from FFmpeg's ebur128."""
    af = "ebur128=peak=true" + (f",{extra}" if extra else "")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", af, "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"ebur128 failed on {path}:\n{r.stderr[-1500:]}")
    series = [(float(t), float(m)) for t, m in re.findall(r"t:\s*([\d.]+)\s+TARGET:\S+\s+LUFS\s+M:\s*(-?[\d.]+)", r.stderr)]
    i = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", r.stderr)
    p = re.findall(r"Peak:\s+(-?(?:\d+(?:\.\d+)?|inf)) dBFS", r.stderr)
    return series, (float(i[-1]) if i else None), (float(p[-1]) if p else None)


# ---------------------------------------------------------------- analysis

def stft_mag(a: np.ndarray, n_fft: int = 2048, hop: int = HOP) -> np.ndarray:
    pad = np.concatenate([np.zeros(n_fft // 2, np.float32), a, np.zeros(n_fft // 2, np.float32)])
    n = 1 + (len(pad) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n)[:, None]
    return np.abs(np.fft.rfft(pad[idx] * np.hanning(n_fft).astype(np.float32), axis=1))   # (frames, bins)


def moving_avg(x: np.ndarray, n: int) -> np.ndarray:
    n = max(1, int(n))
    k = np.ones(n) / n
    return np.convolve(np.pad(x, (n // 2, n - 1 - n // 2), mode="edge"), k, mode="valid")


def onset_envelope(mag: np.ndarray) -> np.ndarray:
    s = np.log1p(100 * mag)
    flux = np.maximum(0, np.diff(s, axis=0)).sum(1)
    flux = np.concatenate([[0], flux])
    flux = np.maximum(0, flux - moving_avg(flux, FPS_ENV))   # remove slow loudness changes
    return flux / (flux.max() + 1e-9)


def tempo_acf(env: np.ndarray, lo: float = 60, hi: float = 200) -> float:
    """Autocorrelation of the onset envelope, weighted by a log-normal prior around 120 BPM to
    avoid octave errors (half/double tempo), then refined by parabolic interpolation."""
    x = env - env.mean()
    n = 1 << int(np.ceil(np.log2(2 * len(x))))
    f = np.fft.rfft(x, n)
    acf = np.fft.irfft(f * np.conj(f))[:len(x)]
    acf /= acf[0] + 1e-9
    lags = np.arange(int(FPS_ENV * 60 / hi), int(FPS_ENV * 60 / lo) + 1)
    bpm = 60 * FPS_ENV / lags
    w = np.exp(-0.5 * (np.log2(bpm / 120.0) / 0.9) ** 2)
    i = int(np.argmax(acf[lags] * w))
    L = lags[i]
    if 0 < i < len(lags) - 1:
        y0, y1, y2 = acf[L - 1], acf[L], acf[L + 1]
        den = y0 - 2 * y1 + y2
        L = L + (0.5 * (y0 - y2) / den if den else 0)
    return 60 * FPS_ENV / L


def refine_tempo(env: np.ndarray, bpm0: float, spread: float = 0.03) -> tuple[float, float]:
    """Comb search around bpm0 (+-spread): the tempo and beat phase whose pulse train collects the
    most onset energy over the whole track. Long tracks make this far more precise than the ACF
    lag resolution (1 frame = 23 ms). spread=0 only fits the phase. Returns (bpm, first beat time)."""
    t_env = np.arange(len(env)) / FPS_ENV
    dur = t_env[-1]
    best = (-1.0, bpm0, 0.0)
    tempos = np.arange(bpm0 * (1 - spread), bpm0 * (1 + spread), 0.02) if spread > 0 else [bpm0]
    for bpm in tempos:
        p = 60 / bpm
        beats = np.arange(0, dur - p, p)
        for ph in np.linspace(0, p, 24 if spread > 0 else 48, endpoint=False):
            s = np.interp(beats + ph, t_env, env).sum()
            if s > best[0]:
                best = (s, bpm, ph)
    return float(best[1]), float(best[2])


LONG_LAG_WINDOW = 0.012      # +-1.2 % around the lag: keeps out the peaks half a beat / one beat away


def tempo_long_lag(env: np.ndarray, bpm: float, beats: int = 32, window: float = LONG_LAG_WINDOW) -> float:
    """Alternative tempo estimate: the autocorrelation peak at a lag of `beats` beats, refined by
    parabolic interpolation. Over 32 beats one envelope frame is ~0.1 % of the lag, so this is
    precise and does not share the comb search's phase grid. Used only to report agreement, never
    to replace the tempo. NaN when the lag does not fit the track or the maximum sits on the edge of
    the window (no peak there).
    The window was +-4 % until 2026-12-10: at 32 beats that holds the peaks at 31 and 33 beats
    (+-3.1 %), and in half-time grooves (calm-tech) one of them wins: «ACF 32 tempos 95,15» against
    92,2 BPM in the Cygana Curto, 193,2 against 187,25 in the Parte 1 v2."""
    x = env - env.mean()
    n = 1 << int(np.ceil(np.log2(2 * len(x))))
    f = np.fft.rfft(x, n)
    acf = np.fft.irfft(f * np.conj(f))[:len(x)]
    lo, hi = int(FPS_ENV * 60 / (bpm * (1 + window)) * beats), int(np.ceil(FPS_ENV * 60 / (bpm * (1 - window)) * beats))
    if hi + 1 >= len(acf) or lo >= hi:
        return float("nan")
    i = lo + int(np.argmax(acf[lo:hi + 1]))
    if i in (lo, hi):
        return float("nan")
    y0, y1, y2 = acf[i - 1], acf[i], acf[i + 1]
    den = y0 - 2 * y1 + y2
    L = i + (0.5 * (y0 - y2) / den if den else 0.0)
    return 60 * FPS_ENV * beats / L


def jump_curve(level: np.ndarray, rate: float, win: float) -> np.ndarray:
    """score[t] = mean level in [t, t+win] - mean level in [t-win, t] (dB); -inf near the edges."""
    n = int(win * rate)
    c = np.concatenate([[0], np.cumsum(level)])
    sc = np.full(len(level), -np.inf)
    i = np.arange(n, len(level) - n)
    sc[i] = (c[i + n] - c[i]) / n - (c[i] - c[i - n]) / n
    return sc


JUMP_WIN = 4.0          # s of level compared on each side of a candidate drop: none is found before 4 s
DROP_TAIL = 6.0         # s at the end where no drop is searched


def plateau_jump(level: np.ndarray, rate: float, duration: float, evidence: dict | None = None) -> float | None:
    """Raw drop time: the largest rise of the mean level (4 s after vs 4 s before) among the points
    whose next 8 s sit on the track's main plateau (>= 75th percentile of 1 s levels - 2 dB).
    The plateau rule is what separates the drop from an intro -> verse rise (Party Pop rises at
    ~7 s into a quieter verse and only reaches the full section at ~15 s).
    `evidence` (optional) receives jumpDb (the rise at the drop) and secondDb (the best rise at
    least 2 s away, None without one): how clear the attack is."""
    n8 = int(8 * rate)
    sec = moving_avg(level, rate)
    plateau = np.percentile(sec, 75)
    c = np.concatenate([[0], np.cumsum(level)])
    idx = np.arange(len(level))
    end = np.minimum(idx + n8, len(level))
    after8 = (c[end] - c[idx]) / np.maximum(1, end - idx)
    sc = jump_curve(level, rate, JUMP_WIN)
    t = idx / rate
    sc[(after8 < plateau - 2) | (t < 3.0) | (t > duration - DROP_TAIL)] = -np.inf
    if not np.isfinite(sc).any():
        return None
    i = int(np.argmax(sc))
    if evidence is not None:
        other = sc.copy()
        other[max(0, i - int(2 * rate)):i + int(2 * rate) + 1] = -np.inf
        evidence.update({"jumpDb": float(sc[i]), "secondDb": float(other.max()) if np.isfinite(other).any() else None})
    return float(t[i])


def detect_drop(mag: np.ndarray, bpm: float, duration: float, evidence: dict | None = None) -> tuple[float, float, float]:
    """Return (raw drop, beat-aligned drop, kick-grid phase).
    The grid is fitted on the LOW-BAND onsets (kick/bass), not on the full-band flux: in Party Pop
    the full-band grid sits ~0.18 s off the kick, and a drop is felt on the kick. The aligned drop
    is the first kick-grid beat near the raw time whose hit is as strong as the section after it.
    `evidence`: see plateau_jump."""
    freqs = np.fft.rfftfreq(2 * (mag.shape[1] - 1), 1 / AN_SR)
    lowp = (mag[:, freqs < 200] ** 2).sum(1)
    low_db = 10 * np.log10(lowp + 1e-9)
    tot_db = 10 * np.log10((mag ** 2).sum(1) + 1e-9)
    lvl = moving_avg(0.5 * low_db + 0.5 * tot_db, 0.1 * FPS_ENV)
    raw = plateau_jump(lvl, FPS_ENV, duration, evidence)
    if raw is None:
        raise RuntimeError("no sustained energy rise found (track without a drop?)")
    _, kphase = refine_tempo(onset_envelope(mag[:, freqs < 150]), bpm, spread=0.0)
    p = 60 / bpm
    def hit(tb):
        i0, i1 = int((tb - 0.05) * FPS_ENV), int((tb + 0.08) * FPS_ENV) + 1
        return float(low_db[max(0, i0):i1].max()) if i0 < len(low_db) else -99.0
    k0 = int(np.ceil((raw - p - kphase) / p))
    grid = [kphase + k * p for k in range(max(0, k0), k0 + 30)]
    after = [hit(b) for b in grid if raw + 2 <= b <= raw + 10]
    if not after:
        return raw, raw, kphase
    ref = float(np.median(after))
    for b in grid:
        if b > raw + 4 * p:
            break
        if hit(b) >= ref - 3:
            return raw, float(b), kphase
    return raw, float(min(grid, key=lambda b: abs(b - raw))), kphase


EBUR_WARMUP = 0.4       # s: ebur128's first momentary values cover a partial 400 ms window


def drop_ebur128(series: list[tuple[float, float]], duration: float, evidence: dict | None = None) -> float | None:
    """Alternative drop estimate from FFmpeg's momentary loudness (400 ms window, 10 Hz): same
    plateau rule, independent decoder/filter. Resolution is ~0.5 s, so it checks the section, not
    the beat. The values before the first full window are left out: they read -70 LUFS and, until
    2026-12-10, made a "rise" at the first allowed point (3,9 s in almost every generated track)."""
    series = [s for s in series if s[0] >= EBUR_WARMUP - 1e-6]
    if len(series) < 100:
        return None
    m = np.maximum(np.array([s[1] for s in series]), -70)
    t0 = series[0][0]
    r = plateau_jump(m, 10.0, duration - t0, evidence)
    # ebur128 timestamps mark the END of the 400 ms window: shift back half a window
    return None if r is None else float(r + t0 - 0.2)


def _r(x: float | None, nd: int) -> float | None:
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


DECLARED_SEARCH = 0.3   # s: the rise at a declared drop is the best rise within this distance of it


def rise_at(mag: np.ndarray, at: float) -> float | None:
    """Subida de nível (dB, 4 s depois contra 4 s antes, a mesma medida do plateau_jump, sem a regra do
    platô) no ponto de maior subida a até DECLARED_SEARCH s de `at`. None fora da janela de medição.
    Serve para conferir a virada declarada pelo gerador quando a maior subida da faixa é outra seção
    (a entrada do groove numa virada tardia: «virada 6,97 s» no IRISAC de 10/12/2026, gerador 19 s)."""
    freqs = np.fft.rfftfreq(2 * (mag.shape[1] - 1), 1 / AN_SR)
    low_db = 10 * np.log10((mag[:, freqs < 200] ** 2).sum(1) + 1e-9)
    tot_db = 10 * np.log10((mag ** 2).sum(1) + 1e-9)
    lvl = moving_avg(0.5 * low_db + 0.5 * tot_db, 0.1 * FPS_ENV)
    sc = jump_curve(lvl, FPS_ENV, JUMP_WIN)
    i0, i1 = max(0, int((at - DECLARED_SEARCH) * FPS_ENV)), int((at + DECLARED_SEARCH) * FPS_ENV) + 1
    seg = sc[i0:min(i1, len(sc))]
    seg = seg[np.isfinite(seg)]
    return float(seg.max()) if len(seg) else None


def analyze(path: Path, declared_drop: float | None = None) -> dict:
    """Medição de andamento e virada. Com `declared_drop` (a virada do gerador, na nota da faixa),
    `check.declaredRiseDb` traz a subida de nível nesse ponto (rise_at), que o assess() usa quando a
    maior subida da faixa cai em outra seção."""
    duration = probe_duration(path)
    a = decode_mono(path)
    mag = stft_mag(a)
    env = onset_envelope(mag)
    bpm0 = tempo_acf(env)
    bpm, phase = refine_tempo(env, bpm0)
    ev, ev_e = {}, {}
    raw, drop, kphase = detect_drop(mag, bpm, duration, ev)
    series, _, _ = ebur128(path)
    drop_alt = drop_ebur128(series, duration, ev_e)
    extra = {} if declared_drop is None else {"declaredRiseDb": _r(rise_at(mag, float(declared_drop)), 2)}
    return {"duration": round(duration, 3), "bpm": round(bpm, 2), "dropAt": round(drop, 3),
            "check": {**extra, "bpmAcf": round(bpm0, 2), "bpmLongLag": _r(tempo_long_lag(env, bpm, 32), 2),
                      "bpmLongLag16": _r(tempo_long_lag(env, bpm, 16), 2),
                      "kickPhase": round(kphase, 3), "dropRaw": round(raw, 3),
                      "dropJumpDb": _r(ev.get("jumpDb"), 2), "dropSecondDb": _r(ev.get("secondDb"), 2),
                      "dropEbur128": _r(drop_alt, 2),
                      "ebur128JumpDb": _r(ev_e.get("jumpDb"), 2), "ebur128SecondDb": _r(ev_e.get("secondDb"), 2)}}


# Thresholds of assess() (2026-12-10, measured on the generated tracks of 07-09/12 and the
# synthetic tracks of the tests).
BPM_TOL = 0.005             # relative: two tempo estimates agree
DROP_TOL = 0.15             # s: measured drop vs the generator's
EBUR_TOL = 1.0              # s: STFT raw rise vs ebur128 rise (ebur128 resolution ~0.5 s)
CLEAR_JUMP_DB = 3.0         # a drop is a clear attack when the level rises at least this much...
CLEAR_MARGIN_DB = 1.0       # ...and this much more than at any other point 2 s away
EBUR_CLEAR_MARGIN_DB = 2.0  # ebur128 rises are flatter (LUFS, 400 ms): only this margin makes a disagreement DIVERGE
LONG_LAG_BEATS = (32, 16)   # the long ACF needs twice its lag after the drop: 32 beats, else 16, else none


def _octave(measured: float, ref: float, tol: float = BPM_TOL) -> float | None:
    """1, 2 or 0.5 when `measured` is `ref` (or its double / half) within `tol`, else None."""
    for f in (1.0, 2.0, 0.5):
        if abs(measured / (ref * f) - 1) < tol:
            return f
    return None


def _clear(jump: float | None, second: float | None, margin: float) -> bool:
    return jump is not None and jump >= CLEAR_JUMP_DB and (second is None or jump - second >= margin)


def assess(m: dict, declared: dict | None = None) -> dict:
    """Read the measurement of analyze() without false alarms. `declared` = {"bpm", "dropAt"} of a
    generated track (its note): then the generator is the reference and the measurement only checks.

    Tempo: against the generator, a measurement at 2x or 0.5x is "dobra"/"metade" (the meter caught
    the off-beats of a half-time groove; the generator's value holds), not a divergence. Without a
    generator, the comb tempo is checked by the long ACF, which needs twice its lag after the drop:
    32 beats, else 16 (short tracks), else nothing ("não verificado": a short track is not a doubt).
    Drop: outside the measurable window (4 s of level on each side, 6 s before the end) or without a
    clear attack (rise < 3 dB, or barely above other rises) it is "não aplicável". With a generator,
    the measured drop is compared with it; ebur128 is only reported. Without one, ebur128 confirms
    the STFT rise; in a short track (< 32 beats after the drop) it is only reported.
    -> {"bpm", "drop": status, "lowConfidence": bool, "reasons": [...], "text": log line}.
    lowConfidence marks a measurement that only listening can settle (the catalog keeps its values)."""
    c = m["check"]
    dur, bpm, drop = float(m["duration"]), float(m["bpm"]), float(m["dropAt"])
    d_bpm = (declared or {}).get("bpm")
    d_drop = (declared or {}).get("dropAt")
    low: list[str] = []
    ref_drop = float(d_drop) if d_drop is not None else drop
    post = max(0.0, dur - ref_drop)
    post_beats = post * float(d_bpm or bpm) / 60
    short = post_beats < 32 - 0.5

    # ---- tempo
    # beats at the measured tempo (the lag of tempo_long_lag), half a beat of slack for rounding
    beats = next((b for b in LONG_LAG_BEATS if post * bpm / 60 >= 2 * b - 0.5), None)
    ll = c.get("bpmLongLag" if beats == 32 else f"bpmLongLag{beats}") if beats else None
    ll_ok = ll is not None and abs(ll / bpm - 1) < BPM_TOL
    if beats is None:
        ll_txt = f"ACF longa não aplicável: {post_beats:.0f} tempos depois da virada"
    else:
        ll_txt = f"ACF {beats} tempos {ll if ll is not None else 'sem pico'}" + (", faixa curta" if beats < 32 else "")
    if d_bpm:
        f = _octave(bpm, float(d_bpm))
        if f == 1.0:
            b_stat, b_txt = "concorda", f"bpm concorda com o gerador (medido {bpm:.2f}, gerador {d_bpm:g}; {ll_txt})"
        elif f is not None:
            b_stat = "dobra" if f == 2.0 else "metade"
            b_txt = (f"bpm medido em {'dobro' if f == 2.0 else 'metade'} do gerador ({bpm:.2f} = {f:g} x {d_bpm:g}; "
                     f"vale o do gerador; {ll_txt})")
        else:
            b_stat, b_txt = "DIVERGE", f"bpm DIVERGE do gerador (medido {bpm:.2f}, gerador {d_bpm:g}; {ll_txt})"
            low.append("andamento medido longe do gerador, também no dobro e na metade")
    elif beats is None:
        b_stat, b_txt = "não verificado", f"bpm não verificado ({ll_txt}; ACF curta {c['bpmAcf']})"
    elif ll_ok:
        b_stat, b_txt = "concorda", f"bpm concorda (ACF curta {c['bpmAcf']}, {ll_txt})"
    elif ll is None:
        b_stat, b_txt = "ambíguo", f"bpm ambíguo (ACF curta {c['bpmAcf']}, {ll_txt})"
        low.append("a ACF longa não tem pico no andamento medido")
    else:
        b_stat, b_txt = "DIVERGE", f"bpm DIVERGE (ACF curta {c['bpmAcf']}, {ll_txt})"
        low.append("as duas medidas de andamento discordam")

    # ---- drop
    raw, jump, second = c["dropRaw"], c.get("dropJumpDb"), c.get("dropSecondDb")
    e = c.get("dropEbur128")
    e_txt = f"ebur128 {e if e is not None else 'sem subida'}" + (" (informativo, faixa curta)" if short and d_drop is None else "")
    rise = f"subida bruta {raw} s, {jump if jump is not None else '?'} dB"
    clear = _clear(jump, second, CLEAR_MARGIN_DB)
    no_attack = f"virada não aplicável: sem ataque claro ({rise}; outra subida de {second} dB)"
    if d_drop is not None:
        ok = min(abs(drop - float(d_drop)), abs(raw - float(d_drop))) <= DROP_TOL
        at_declared = c.get("declaredRiseDb")
        if not (JUMP_WIN + 0.25 <= ref_drop <= dur - DROP_TAIL):
            d_stat = "não aplicável"
            d_txt = (f"virada não aplicável: a do gerador ({ref_drop:g} s) fica fora da janela de medição "
                     f"(de {JUMP_WIN:g} s até {DROP_TAIL:g} s do fim)")
        elif ok:
            d_stat, d_txt = "concorda", f"virada concorda com o gerador (medida {drop} s, gerador {float(d_drop):g} s; {rise}; {e_txt})"
        elif at_declared is not None and at_declared >= CLEAR_JUMP_DB:
            # a maior subida é outra seção (a entrada do groove antes de uma virada tardia), mas no
            # ponto declarado também há um ataque claro: a virada do gerador está lá
            d_stat = "concorda"
            d_txt = (f"virada concorda com o gerador (subida de {at_declared:g} dB em {float(d_drop):g} s; a maior "
                     f"subida, {raw} s com {jump if jump is not None else '?'} dB, é uma seção anterior, "
                     f"como a entrada do groove; {e_txt})")
        elif not clear:
            d_stat, d_txt = "não aplicável", no_attack
        else:
            d_stat, d_txt = "DIVERGE", f"virada DIVERGE do gerador (medida {drop} s, gerador {float(d_drop):g} s; {rise}; {e_txt})"
            low.append("virada medida longe da do gerador")
    elif not clear:
        d_stat, d_txt = "não aplicável", no_attack
        low.append("virada sem ataque claro: o dropAt medido é só um palpite")
    elif raw < JUMP_WIN + 0.15:
        d_stat, d_txt = "ambíguo", f"virada ambígua: {rise}, no limite da janela ({JUMP_WIN:g} s); pode ser anterior"
        low.append("virada no limite da janela de medição")
    elif e is not None and abs(e - raw) <= EBUR_TOL:
        d_stat, d_txt = "concorda", f"virada concorda ({rise}; {e_txt})"
    elif short or e is None:
        d_stat, d_txt = "não verificado", f"virada não verificada ({rise}; {e_txt})"
    elif _clear(c.get("ebur128JumpDb"), c.get("ebur128SecondDb"), EBUR_CLEAR_MARGIN_DB):
        d_stat, d_txt = "DIVERGE", f"virada DIVERGE ({rise}; {e_txt})"
        low.append("as duas medidas da virada discordam")
    else:
        d_stat, d_txt = "ambíguo", f"virada ambígua ({rise}; {e_txt}, sem subida clara)"
        low.append("o ebur128 não confirma a virada")
    text = f"{b_txt}, {d_txt}"
    if low:
        text = f"BAIXA CONFIANÇA, decida pela escuta ({'; '.join(low)}): {text}"
    return {"bpm": b_stat, "drop": d_stat, "lowConfidence": bool(low), "reasons": low, "text": text}


def confidence(m: dict, declared: dict | None = None) -> str:
    return assess(m, declared)["text"]


# ---------------------------------------------------------------- licence notes / catalog

def find_note(audio: Path) -> Path | None:
    exact = audio.with_name(f"{audio.stem} - licença.txt")
    if exact.exists():
        return exact
    for p in sorted(audio.parent.glob(f"{audio.stem} - licen*.txt")):
        return p
    return None


PLATFORM_NAMES = ("instagram", "facebook", "tiktok", "youtube", "ads")


def _num(text: str, label: str) -> float | None:
    m = re.search(rf"^\s*{label}\s*:\s*(-?\d+(?:[.,]\d+)?)", text, re.M | re.I)
    return float(m.group(1).replace(",", ".")) if m else None


def parse_note(text: str) -> dict:
    """Licence note -> catalog metadata. Additive fields (v1 readers ignore them):
    origin     "generated" when the "Origem:" line says the track was made by code (musicgen),
               "licensed" for any other note (a track without a note gets None in the scan)
    platforms  names from a "Plataformas:" line (instagram, facebook, tiktok, youtube, ads), else None
    approved   False when an "Aprovação:" line says "pendente", True for any other text, None without the line
    bpm / dropAt / outroAt  only for generated tracks: the exact values the generator wrote
               ("BPM:", "Virada:", "Final:")
    derivedFrom  only when the note has a "Derivada de: <id>" line (musicgen --from-track): the
               track this one is a reajuste of
    dropOn     only when the note has an "Âncora da virada: <anchor>" line (musicgen --edit/--drop-on,
               inherited by --from-track): the edit anchor the drop was fitted to; music.py apply
               uses it after --drop-on and the edit's music.dropOn"""
    out = {"title": None, "author": None, "sourceUrl": None, "contentIdFree": None,
           "origin": "licensed", "platforms": None, "approved": None}
    m = re.search(r'^\s*Faixa:\s*"([^"]+)"\s*,\s*de\s+(.+?)\s*$', text, re.M | re.I)
    if m:
        out["title"], out["author"] = m.group(1).strip(), m.group(2).strip()
    for key, field in (("T[ií]tulo", "title"), ("Autor|Artista", "author")):
        m = re.search(rf"^\s*(?:{key})\s*:\s*(.+?)\s*$", text, re.M | re.I)
        if m and not out[field]:
            out[field] = m.group(1).strip().strip('"')
    m = re.search(r"^\s*(?:P[aá]gina|URL|Fonte|Link)\s*:\s*(https?://\S+)", text, re.M | re.I) or re.search(r"https?://\S+", text)
    if m:
        out["sourceUrl"] = m.group(1) if m.lastindex else m.group(0)
    m = re.search(r"^\s*Content ID\s*:\s*(.+)$", text, re.M | re.I)
    if m:
        v = m.group(1).lower()
        # "a página não mostrava 'Content ID Registered'" -> free; a bare "registered" -> not free
        if re.search(r"\bn[ãa]o\b|\bsem\b|\bnot\b|\bno\b", v):
            out["contentIdFree"] = True
        elif "registered" in v or "registrad" in v:
            out["contentIdFree"] = False
    m = re.search(r"^\s*Origem\s*:\s*(.+)$", text, re.M | re.I)
    if m and re.search(r"gerad[ao] por c[óo]digo|musicgen|generated", m.group(1), re.I):
        out["origin"] = "generated"
    m = re.search(r"^\s*Plataformas?\s*:\s*(.+)$", text, re.M | re.I)
    if m:
        found = [p for p in PLATFORM_NAMES if re.search(rf"\b{p}\b", m.group(1), re.I)]
        out["platforms"] = found or None
    m = re.search(r"^\s*Aprova[çc][ãa]o\s*:\s*(.+)$", text, re.M | re.I)
    if m:
        out["approved"] = not re.search(r"pendente|pending|n[ãa]o aprovad", m.group(1), re.I)
    if out["origin"] == "generated":
        out["bpm"], out["dropAt"], out["outroAt"] = _num(text, "BPM"), _num(text, "Virada"), _num(text, "Final")
    m = re.search(r"^\s*Derivada de\s*:\s*([^\s(]+)", text, re.M | re.I)
    if m:
        out["derivedFrom"] = m.group(1)
    m = re.search(r"^\s*[ÂA]ncora da virada\s*:\s*([^\s(]+)", text, re.M | re.I)
    if m:
        out["dropOn"] = m.group(1)
    return out


def load_catalog(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or d.get("schema") != CATALOG_SCHEMA or d.get("version") != 1 or not isinstance(d.get("tracks"), list):
        raise ValueError(f"{path}: not a {CATALOG_SCHEMA} v1 document")
    ids = set()
    for t in d["tracks"]:
        if not isinstance(t, dict) or not isinstance(t.get("id"), str) or not isinstance(t.get("file"), str):
            raise ValueError(f"{path}: every track needs string 'id' and 'file'")
        if Path(t["file"]).name != t["file"]:
            raise ValueError(f"{path}: track {t['id']}: 'file' must be a file name inside the catalog folder")
        if t["id"] in ids:
            raise ValueError(f"{path}: duplicate track id {t['id']}")
        ids.add(t["id"])
    return d


def write_atomic(path: Path, obj) -> None:
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def new_catalog() -> dict:
    return {"schema": CATALOG_SCHEMA, "version": 1, "tracks": []}


def scan_track(cat: dict, f: Path) -> dict:
    """Measure one audio file and create/update its catalog entry (in place); returns the entry."""
    note = find_note(f)
    meta = parse_note(note.read_text(encoding="utf-8", errors="replace")) if note else {"origin": None}
    generated = meta.get("origin") == "generated"
    try:
        m = analyze(f, meta.get("dropAt") if generated else None)
    except RuntimeError:
        if not generated:
            raise
        m = None                     # e.g. a very short generated track: the note has the exact values
    t = next((x for x in cat["tracks"] if x["id"] == f.stem), None)
    if t is None:
        t = {"id": f.stem, "file": f.name, "title": None, "author": None, "sourceUrl": None,
             "licenseNote": None, "contentIdFree": None}
        cat["tracks"].append(t)
    # metadata is filled only where the catalog has nothing: a human edit is never replaced
    for k in ("title", "author", "sourceUrl", "contentIdFree", "origin", "platforms", "derivedFrom", "dropOn"):
        if t.get(k) is None and meta.get(k) is not None:
            t[k] = meta[k]
    for k in ("origin", "platforms"):
        t.setdefault(k, None)
    # approval follows the note (a pending generated track becomes approved when the note says so),
    # but an approval already recorded in the catalog is never taken back by the scan
    if t.get("approved") is not True and meta.get("approved") is not None:
        t["approved"] = meta["approved"]
    if t.get("licenseNote") is None and note:
        t["licenseNote"] = note.name
    duration = m["duration"] if m else round(probe_duration(f), 3)
    if generated and meta.get("bpm") and meta.get("dropAt") is not None:
        t.update({"duration": duration, "bpm": meta["bpm"], "dropAt": meta["dropAt"], "measuredAt": now_iso()})
        if meta.get("outroAt") is not None:
            t["outroAt"] = meta["outroAt"]
        a = assess(m, {"bpm": meta["bpm"], "dropAt": meta["dropAt"]}) if m else None
        t["measureCheck"] = measure_check(m, a)
        check = f"medido: {m['bpm']:.2f} BPM, virada {m['dropAt']:.2f} s; {a['text']}" if m else "medição indisponível"
        adlib.log(f"{f.name}: gerada por código, {duration:.1f} s, {meta['bpm']} BPM, drop {meta['dropAt']:.3f} s, "
                  f"final {meta.get('outroAt')} s (valores do gerador; {check}); "
                  f"aprovada: {'sim' if t.get('approved') else 'NÃO (ouvir antes de usar)'}")
    else:
        if m is None:
            raise RuntimeError(f"{f}: no measurement and no declared BPM/drop")
        t.update({"duration": m["duration"], "bpm": m["bpm"], "dropAt": m["dropAt"], "measuredAt": now_iso()})
        a = assess(m)
        t["measureCheck"] = measure_check(m, a)
        adlib.log(f"{f.name}: {m['duration']:.1f} s, {m['bpm']:.2f} BPM, drop {m['dropAt']:.2f} s "
                  f"(fase do bumbo {m['check']['kickPhase']:.3f}); {a['text']}; "
                  f"licença: {t.get('licenseNote') or 'NENHUMA (não aplicável)'}")
    return t


def measure_check(m: dict | None, a: dict | None) -> dict:
    """Catalog field measureCheck (additive, v1): the verdict of assess() and the measured values.
    For a generated track bpm/dropAt of the entry stay the generator's; this only records the check."""
    if m is None or a is None:
        return {"bpm": "não aplicável", "drop": "não aplicável", "lowConfidence": False, "reasons": [],
                "measured": None, "text": "medição indisponível"}
    return {"bpm": a["bpm"], "drop": a["drop"], "lowConfidence": a["lowConfidence"], "reasons": a["reasons"],
            "measured": {"bpm": m["bpm"], "dropAt": m["dropAt"]}, "text": a["text"]}


def cmd_scan(args) -> int:
    folder = Path(args.dir).resolve() if args.dir else DEFAULT_DIR
    if not folder.is_dir():
        raise SystemExit(f"folder not found: {folder}")
    cpath = folder / CATALOG_NAME
    cat = load_catalog(cpath) if cpath.exists() else new_catalog()
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXT and not p.name.startswith("."))
    for i, f in enumerate(files):
        scan_track(cat, f)
        progress(100 * (i + 1) / max(1, len(files)))
    for t in cat["tracks"]:
        if not (folder / t["file"]).exists():
            adlib.log(f"! {t['id']}: {t['file']} não existe mais na pasta; entrada mantida")
    write_atomic(cpath, cat)
    adlib.log(f"catálogo: {cpath} ({len(cat['tracks'])} faixas)")
    return 0


def register(folder: Path, files: list[Path]) -> dict:
    """Add/update only `files` in folder/catalogo.json (musicgen.py --register); every other entry
    is kept as it is. Returns the catalog."""
    folder = Path(folder).resolve()
    cpath = folder / CATALOG_NAME
    cat = load_catalog(cpath) if cpath.exists() else new_catalog()
    for f in files:
        f = Path(f).resolve()
        if f.parent != folder:
            raise ValueError(f"{f} is not inside {folder}")
        scan_track(cat, f)
    write_atomic(cpath, cat)
    adlib.log(f"catálogo: {cpath} ({len(cat['tracks'])} faixas)")
    return cat


# ---------------------------------------------------------------- apply

def resolve_track(spec: str, folder: Path, drop_at: float | None) -> dict:
    """-> {id, path, licenseNote, bpm, dropAt}; refuses tracks without a licence note."""
    p = Path(spec)
    looks_like_file = p.suffix.lower() in AUDIO_EXT or os.sep in spec or "/" in spec
    if looks_like_file:
        p = p.resolve()
        if not p.is_file():
            raise SystemExit(f"track file not found: {p}")
        folder = p.parent
        tid = p.stem
    else:
        tid = spec
    cpath = folder / CATALOG_NAME
    entry = None
    if cpath.exists():
        entry = next((t for t in load_catalog(cpath)["tracks"] if t["id"] == tid), None)
    if entry is None and not looks_like_file:
        raise SystemExit(f"track '{tid}' is not in {cpath}; run music.py scan first")
    path = folder / entry["file"] if entry else p
    if not path.is_file():
        raise SystemExit(f"track file not found: {path}")
    note = None
    if entry and entry.get("licenseNote"):
        note = folder / entry["licenseNote"]
        if not note.is_file():
            raise SystemExit(f"track '{tid}': licence note {note.name} listed in the catalog is missing")
    elif entry is None:
        note = find_note(path)
    if note is None:
        raise SystemExit(f"track '{tid}' has no licence note (licenseNote null): it cannot be applied. "
                         "Only music the user licensed goes into a delivery.")
    bpm = entry.get("bpm") if entry else None
    da = drop_at if drop_at is not None else (entry.get("dropAt") if entry else None)
    if da is None:
        m = analyze(path)
        bpm, da = bpm or m["bpm"], m["dropAt"]
        adlib.log(f"{tid}: not in a catalog, measured now: {bpm} BPM, drop {da} s")
    if not isinstance(da, (int, float)) or da < 0:
        raise SystemExit(f"track '{tid}': invalid dropAt {da!r}")
    meta = parse_note(note.read_text(encoding="utf-8", errors="replace"))
    origin = entry.get("origin", meta["origin"]) if entry else meta["origin"]
    approved = entry.get("approved", meta["approved"]) if entry else meta["approved"]
    if origin == "generated" and approved is not True:
        adlib.log(f"! {tid}: faixa gerada por código ainda sem aprovação na nota; ouça e aprove antes de entregar")
    drop_on = (entry.get("dropOn") if entry else None) or meta.get("dropOn")
    return {"id": tid, "path": path, "licenseNote": note.name, "bpm": bpm, "dropAt": float(da),
            "origin": origin, "approved": approved, "dropOn": drop_on}


def drop_anchor(ed, cli: str | None, track: dict) -> tuple[str, str]:
    """(anchor, where it came from) for the drop: --drop-on > the edit's music.dropOn > the anchor
    of the track (its note / catalog dropOn, written by musicgen --edit) > the last take (CTA).
    IRISAC «O desconto das duas» (09/12): a track generated with --drop-on R5:30 fell back to the
    last take in apply and stopped with «music.dropAt is earlier than the anchor»."""
    music = ed.data.get("music") or {}
    if cli:
        return cli, "--drop-on"
    if music.get("dropOn"):
        return music["dropOn"], "music.dropOn do edit"
    if track.get("dropOn"):
        return track["dropOn"], "âncora da faixa"
    return ed.takes[-1].id, "último trecho"


def load_stems(work: Path) -> dict | None:
    sp = work / "stems" / "stems.json"
    if not sp.exists():
        return None
    s = json.loads(sp.read_text(encoding="utf-8"))
    if s.get("schema") != STEMS_SCHEMA or s.get("version") != 1:
        raise SystemExit(f"{sp}: not a {STEMS_SCHEMA} v1 document")
    for k in ("video", "voice", "sfx"):
        if not isinstance(s.get(k), str):
            raise SystemExit(f"{sp}: missing '{k}'")
    return s


def update_stems(work: Path, before: dict, *, output: Path, mdir: Path, track_id: str, mix: dict) -> bool:
    """After a remix is in place, point <work>/stems/stems.json at it, so review.py (which reviews the
    manifest's `output`) reviews the remix and not the previous delivery (Shiva Switch parte 2, 09/12;
    known gap of 1.4.0). Additive fields (still clipforge.vertical-ad-stems v1): `music` and
    `mixAudio` (work-relative music and mix of `output`; without them they are music.wav and mix.wav),
    `apply` (the apply.json) and `trackId`; `mix` becomes the settings of this mix. video, voice, sfx,
    fps, frames, total and createdAt stay. A fresh build rewrites the whole manifest (without the
    additive fields). The manifest is replaced atomically; nothing is done when it changed since the
    apply started (a build in between) and the delivery files are never touched."""
    now = load_stems(work)
    if now is None or any(now.get(k) != before.get(k) for k in ("video", "voice", "sfx", "frames", "total", "createdAt")):
        adlib.log("! stems/stems.json mudou durante o apply; manifesto mantido (revise a remixagem com --video)")
        return False
    rel = lambda p: Path(os.path.relpath(p, work)).as_posix()
    import ad_sound
    now.update({"output": str(Path(output).resolve()), "music": rel(mdir / "music.wav"), "mixAudio": rel(mdir / "mix.wav"),
                "apply": rel(mdir / "apply.json"), "trackId": track_id,
                "mix": {k: mix[k] for k in ad_sound.MIX_DEFAULTS if k in mix}, "remixedAt": now_iso()})
    sp = work / "stems" / "stems.json"
    tmp = sp.with_name(f".{sp.name}.tmp-{os.getpid()}")
    tmp.write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, sp)
    return True


def mux(video: Path, audio: Path, out: Path) -> None:
    """Fallback for ad_delivery.mux_delivery (same settings) while build.py does not expose it: video
    bitstream copied untouched, AAC 256k/48 kHz, +faststart, -shortest."""
    run(["ffmpeg", "-v", "error", "-n", "-i", str(video), "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest",
         "-movflags", "+faststart", "-f", "mp4", str(out)])


def video_md5(path: Path) -> str:
    r = run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "md5", "-"])
    return r.stdout.strip().split("=", 1)[-1]


def cmd_apply(args) -> int:
    # imported here: scan must keep working while the files of the build are being edited
    import ad_delivery
    import ad_sound
    import ad_timing

    t0 = time.monotonic()
    out = Path(args.output).resolve()
    partial = out.with_name(f".{out.stem}.partial{out.suffix or '.mp4'}")
    if out.exists():
        print(f"error: {out} already exists; deliveries are never overwritten, pick a new name", file=sys.stderr)
        return 2
    install_signal_handlers()
    progress(0)
    ed = adlib.load_edit(args.edit, hook=args.hook) if getattr(args, "hook", None) else adlib.load_edit(args.edit)
    work = Path(args.work).resolve()
    if not (work / "timing.js").exists():
        raise SystemExit(f"{work / 'timing.js'} not found: run the build first (anchors need the word timings)")
    ad_timing.load_timing(ed, work)
    folder = Path(args.dir).resolve() if args.dir else DEFAULT_DIR
    tr = resolve_track(args.track, folder, args.drop_at)

    stems = load_stems(work)
    if stems:
        video = work / stems["video"]; voice = work / stems["voice"]; sfx = work / stems["sfx"]
        if abs(float(stems.get("total", ed.total)) - ed.total) > 0.5 / ed.fps:
            raise SystemExit(f"stems.json total {stems.get('total')} != edit total {ed.total:.4f}: the edit changed after the render")
    else:
        # workspaces rendered before stems existed: the delivered MP4 is the video source (-map 0:v)
        video = ad_delivery.delivered_path(ed); voice = work / "voice.wav"; sfx = work / "sfx.wav"
    for p in (video, voice, sfx):
        if not p.is_file():
            raise SystemExit(f"missing input: {p}")
    if video.resolve() == out:
        raise SystemExit("output must differ from the source video")
    vdur = probe_duration(video)
    if abs(vdur - ed.total) > 0.1:
        raise SystemExit(f"video lasts {vdur:.3f} s but the edit says {ed.total:.3f} s: refusing to remix out of sync")

    m_edit = ed.data.get("music") or {}
    drop_on_spec, drop_on_from = drop_anchor(ed, args.drop_on, tr)
    try:
        drop_on = adlib.resolve(ed, drop_on_spec)
    except (KeyError, IndexError, ValueError) as e:
        if drop_on_from != "âncora da faixa":
            raise
        raise SystemExit(f"the track's drop anchor {drop_on_spec!r} ({tr['licenseNote']}) does not resolve in this edit: "
                         f"{e}; pass --drop-on") from None
    adlib.log(f"virada em {drop_on_spec} ({drop_on:.3f} s; âncora: {drop_on_from})")
    m = {"file": str(tr["path"]), "dropAt": tr["dropAt"], "dropOn": drop_on_spec}
    if tr["bpm"]:
        m["bpm"] = tr["bpm"]
    # an ending splice is in seconds of ONE track: reuse it only when the edit's music is this track
    if m_edit.get("ending") and m_edit.get("file") and ed.rel(m_edit["file"]).resolve() == tr["path"].resolve():
        m["ending"] = m_edit["ending"]
    mdir = work / "music" / tr["id"]
    mdir.mkdir(parents=True, exist_ok=True)
    progress(10)
    try:
        if partial.exists():
            partial.unlink()           # stale partial from a hard-killed earlier run (always ours)
        ad_sound.stage_music(ed, m, mdir)
        progress(35)
        mix = ad_sound.mix_settings(ed.data)
        # same graph and two-pass loudnorm as a fresh build (ad_sound.mix_tracks is the only copy);
        # `run` keeps FFmpeg killable on cancel
        ad_sound.mix_tracks(voice, mdir / "music.wav", sfx, mix, mdir / "mix.wav", run=run, on_measured=lambda: progress(60))
        progress(80)
        # one mux for builds and remixes: a delivery with a new track is muxed exactly like the original
        getattr(ad_delivery, "mux_delivery", mux)(video, mdir / "mix.wav", partial)
        progress(90)
        _, lufs, tp = ebur128(partial)
        same = video_md5(partial) == video_md5(video)
        if not same:
            raise RuntimeError("remux changed the video packets; refusing the output")
        # os.rename refuses an existing target on Windows; the link+unlink path does the same on POSIX
        if os.name == "nt":
            os.rename(partial, out)
        else:
            os.link(partial, out); partial.unlink()
    except BaseException:
        if partial.exists():
            partial.unlink()
        raise
    # the remix is now the last delivery of this folder: review.py follows stems.json `output`
    stems_updated = False
    if stems:
        try:
            stems_updated = update_stems(work, stems, output=out, mdir=mdir, track_id=tr["id"], mix=mix)
        except (OSError, ValueError, SystemExit) as e:      # the delivery is done; only the receipt failed
            adlib.log(f"! stems/stems.json não atualizado ({e}); revise a remixagem com --video")
    elapsed = time.monotonic() - t0
    res = {"output": str(out), "lufs": lufs, "truePeak": tp, "trackId": tr["id"], "dropOn": round(drop_on, 3), "dropAt": tr["dropAt"]}
    manifest = {**res, "dropOnAnchor": drop_on_spec, "dropOnFrom": drop_on_from, "trackStart": round(tr["dropAt"] - drop_on, 3), "bpm": tr["bpm"],
                "licenseNote": tr["licenseNote"], "origin": tr["origin"], "approved": tr["approved"], "edit": str(ed.path), "video": str(video), "videoSource": "stems" if stems else "delivered",
                "stemsUpdated": stems_updated, "mix": mix, "videoPacketsIdentical": same, "seconds": round(elapsed, 2), "createdAt": now_iso()}
    write_atomic(mdir / "apply.json", manifest)
    adlib.log(f"wrote {out} ({lufs} LUFS, TP {tp} dBFS, {elapsed:.1f} s, video packets identical)")
    progress(100)
    if args.json:
        print(json.dumps(res, ensure_ascii=False), flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--dir", help="track folder (default Clips/_trilhas)")
    a = sub.add_parser("apply")
    a.add_argument("edit", help="edit.json of the video")
    a.add_argument("--work", required=True, help="work folder of the build (timing and voice track)")
    a.add_argument("--track", required=True, help="catalog id or audio file (needs '<id> - licença.txt' beside it)")
    a.add_argument("--drop-on", help="anchor where the drop lands (default: music.dropOn of the edit, else the "
                                     "track's anchor from its note, else the last take)")
    a.add_argument("--drop-at", type=float, help="second of the drop in the track (default: catalog)")
    a.add_argument("--output", required=True, help="new video with the track")
    a.add_argument("--json", action="store_true",
                   help="print the result as one JSON line at the end (read by the app)")
    a.add_argument("--dir", help="catalog folder for track ids (default Clips/_trilhas)")
    a.add_argument("--hook", help="hook version (edit.json hooks[]): its timing; pass --work WORK/hooks/<id>")
    args = ap.parse_args()
    # the app reads stdout as UTF-8 (PROGRESS lines, the --json line, Portuguese file names)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        return cmd_scan(args) if args.cmd == "scan" else cmd_apply(args)
    except (KeyboardInterrupt, Cancelled) as e:
        print(f"cancelled ({e or 'Ctrl+C'}); partial output removed", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
