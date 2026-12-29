"""O andamento e a virada (drop) de uma música, com duas medidas de cada um: quando elas não concordam, a ficha diz para decidir pela escuta."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from audio.analisar.volume import ebur128
from audio.base.processo import probe_duration, run

AN_SR = 22050
HOP = 512
FPS_ENV = AN_SR / HOP          # onset-envelope frames per second (~43.07)


def decode_mono(path: Path, sr: int = AN_SR) -> np.ndarray:
    r = run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], binary=True)
    a = np.frombuffer(r.stdout, np.float32)
    if len(a) < sr:
        raise RuntimeError(f"{path}: decoded less than one second of audio")
    return a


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


def medir(faixa: Path, drop_perto: float | None = None) -> dict:
    """BPM e drop de uma faixa pronta. Com `drop_perto`, o drop é o tempo do bumbo perto desse instante (±2 s) com o maior salto de graves: serve
    quando a faixa tem vários."""
    m = analyze(faixa)
    if drop_perto is None:
        return {"bpm": float(m["bpm"]), "drop": float(m["dropAt"])}
    mag = stft_mag(decode_mono(faixa))
    freqs = np.fft.rfftfreq(2048, 1 / AN_SR)
    bpm = float(m["bpm"])
    _, fase = refine_tempo(onset_envelope(mag[:, freqs < 150]), bpm, spread=0.0)
    p = 60 / bpm
    graves = mag[:, freqs < 150].sum(1)
    tempos = fase + p * np.arange(int((drop_perto - 2 - fase) / p), int((drop_perto + 2 - fase) / p) + 1)

    def salto(b):
        i, w = int(b * FPS_ENV), int(p * FPS_ENV)
        return graves[i:i + 4 * w].mean() / (graves[max(i - 4 * w, 0):i].mean() + 1e-9)
    return {"bpm": bpm, "drop": float(max(tempos, key=salto))}


def abertura_fraca(wav: Path, segundos: int = 3, limite_db: float = 6.0) -> bool:
    """True se os primeiros `segundos` ficam mais de `limite_db` abaixo da mediana do resto (vídeo abre fraco)."""
    a = decode_mono(wav)
    n = len(a) // AN_SR
    db = np.array([20 * np.log10(np.sqrt(np.mean(a[i * AN_SR:(i + 1) * AN_SR] ** 2)) + 1e-9) for i in range(n)])
    return bool(db[:segundos].mean() < np.median(db[segundos:]) - limite_db)
