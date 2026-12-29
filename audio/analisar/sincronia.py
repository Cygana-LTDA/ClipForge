"""Em que ponto de uma gravação de referência cada pedaço de outra entra, só pelo som das duas.

- envelope em dB de 10 ms (RMS), com piso em −70 dB: o log tira a diferença de ganho entre os microfones;
- NCC normalizada por janela com somas acumuladas, pelo FFT, com o pico refinado por parábola (precisão abaixo de 10 ms);
- as pausas da gravação vêm de quem chama, que pode olhar a imagem (`cuts_of`), e da quebra da correlação: janelas de 4 s a cada 1 s.

Por que assim, com os números do caso que ensinou: verticalad/scripts/material/sync.py, que faz a tabela do anúncio com isto."""
from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np

from audio.base.gravacao import SR_FALA as SR
from audio.base.gravacao import extract_wav, read_wav
from audio.base.processo import log as say

STEP = 0.01               # envelope hop (s)
FLOOR_DB = -70.0
WINDOW = 4.0              # correlation-break windows
HOP = 1.0
MIN_CORR = 0.6
SAME_OFFSET = 0.06        # two windows with offsets closer than this belong to the same piece
MIN_PIECE = 1.5           # shorter pieces are merged into a neighbour (too little speech to place)
SHORT = 4.0               # pieces shorter than this are placed but marked for review


def envelope_db(a: np.ndarray, sr: int = SR, step: float = STEP) -> np.ndarray:
    n = int(round(sr * step))
    k = len(a) // n
    if k == 0:
        return np.zeros(0)
    frames = a[:k * n].reshape(k, n).astype(np.float64)
    rms = np.sqrt((frames ** 2).mean(1))
    return np.maximum(20 * np.log10(rms + 1e-9), FLOOR_DB)


def load_envelope(path: str | Path) -> np.ndarray:
    with tempfile.TemporaryDirectory(prefix="sync-") as d:
        wav = extract_wav(str(path), Path(d) / "a.wav", sr=SR)
        a, sr = read_wav(wav)
    return envelope_db(a, sr)


def ncc(piece: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """Normalized cross-correlation of `piece` against every position of `ref` where it fits whole
    (len(ref) - len(piece) + 1 values, in [-1, 1]); 0 where the ref window is flat."""
    m, n = len(piece), len(ref)
    if m < 2 or n < m:
        return np.zeros(max(0, n - m + 1))
    p = piece - piece.mean()
    sp = np.sqrt((p ** 2).sum())
    size = 1 << int(np.ceil(np.log2(n + m)))
    num = np.fft.irfft(np.fft.rfft(ref, size) * np.conj(np.fft.rfft(p, size)), size)[:n - m + 1]
    c1 = np.concatenate([[0.0], np.cumsum(ref)])
    c2 = np.concatenate([[0.0], np.cumsum(ref ** 2)])
    s1 = c1[m:] - c1[:-m]
    s2 = c2[m:] - c2[:-m]
    var = np.maximum(s2 - s1 ** 2 / m, 0.0)
    den = sp * np.sqrt(var)
    out = np.zeros(n - m + 1)
    ok = den > 1e-9 * max(1.0, sp)
    out[ok] = num[ok] / den[ok]
    return np.clip(out, -1.0, 1.0)


def best_lag(piece: np.ndarray, ref: np.ndarray) -> tuple[float, float]:
    """(lag in envelope frames, refined by a parabola; correlation at the peak) of `piece` in `ref`.
    A piece longer than the reference is matched the other way round (negative lag)."""
    if len(piece) > len(ref):
        lag, corr = best_lag(ref, piece)
        return -lag, corr
    c = ncc(piece, ref)
    if not len(c):
        return 0.0, 0.0
    i = int(np.argmax(c))
    frac = 0.0
    if 0 < i < len(c) - 1:
        a, b, d = c[i - 1], c[i], c[i + 1]
        den = a - 2 * b + d
        if den < 0:
            frac = float(np.clip(0.5 * (a - d) / den, -0.5, 0.5))
    return i + frac, float(c[i])


def window_offsets(take: np.ndarray, ref: np.ndarray, a: int, b: int, window: float = WINDOW, hop: float = HOP,
                   step: float = STEP) -> list[tuple[int, float, float]]:
    """(window start frame, offset s, corr) of the windows of take[a:b]."""
    w, h = int(round(window / step)), int(round(hop / step))
    out = []
    for s in range(a, max(a + 1, b - w + 1), h):
        seg = take[s:min(b, s + w)]
        if len(seg) < w // 2 or seg.std() < 1.0:          # silence: no shape to match
            continue
        lag, corr = best_lag(seg, ref)
        out.append((s, lag * step - s * step, corr))
    return out


def _median(run: list) -> float:
    return float(np.median([w[1] for w in run]))


def _runs(wins: list, min_corr: float) -> list[list]:
    """Consecutive windows that agree on the offset. A lone window between others is a chance match
    of a short burst and is dropped; neighbouring runs with the same offset are joined."""
    runs: list[list] = []
    for w in (w for w in wins if w[2] >= min_corr):
        if runs and abs(w[1] - runs[-1][-1][1]) <= SAME_OFFSET:
            runs[-1].append(w)
        else:
            runs.append([w])
    if len(runs) > 1:
        runs = [r for r in runs if len(r) > 1] or runs
    merged: list[list] = []
    for r in runs:
        if merged and abs(_median(r) - _median(merged[-1])) <= SAME_OFFSET:
            merged[-1].extend(r)
        else:
            merged.append(r)
    return merged


LOCAL = 0.25               # half-window (s) of the local correlation that places a split
UNMATCHED_CORR = 0.5       # local correlation taken as "no match" when splitting off missing speech


def local_corr(take: np.ndarray, ref: np.ndarray, idx: np.ndarray, off: float, step: float = STEP) -> np.ndarray:
    """Correlation of the take around each frame of idx with the ref at `off`, in windows of ±LOCAL s.
    Invariant to the gain and to the noise floor of each microphone; 0 outside the ref or on flat audio."""
    lag, h = int(round(off / step)), int(round(LOCAL / step))
    lo, hi = max(0, idx[0] - h, -lag), min(len(take), idx[-1] + h + 1, len(ref) - lag)
    out = np.zeros(len(idx))
    if hi - lo < 2:
        return out
    x, y = take[lo:hi].astype(np.float64), ref[lo + lag:hi + lag].astype(np.float64)
    c = lambda v: np.concatenate([[0.0], np.cumsum(v)])
    sx, sy, sxx, syy, sxy = c(x), c(y), c(x * x), c(y * y), c(x * y)
    a = np.clip(idx - h - lo, 0, hi - lo)
    b = np.clip(idx + h + 1 - lo, 0, hi - lo)
    n = np.maximum(b - a, 1)
    mx, my = (sx[b] - sx[a]) / n, (sy[b] - sy[a]) / n
    cov = (sxy[b] - sxy[a]) / n - mx * my
    vx = np.maximum((sxx[b] - sxx[a]) / n - mx * mx, 0)
    vy = np.maximum((syy[b] - syy[a]) / n - my * my, 0)
    den = np.sqrt(vx * vy)
    ok = (den > 1e-6) & (b - a > h)
    out[ok] = cov[ok] / den[ok]
    return out


def split_point(take: np.ndarray, ref: np.ndarray, lo: int, hi: int, off_a: float | None, off_b: float | None,
                step: float = STEP) -> int:
    """Frame in [lo, hi] where the take stops matching the ref at off_a and starts matching it at off_b
    (None: no match): the split that maximizes the local correlation on both sides."""
    idx = np.arange(lo, hi)
    if not len(idx):
        return lo
    cost = lambda off: (np.full(len(idx), 1 - UNMATCHED_CORR) if off is None
                        else 1 - local_corr(take, ref, idx, off, step))
    da, db = cost(off_a), cost(off_b)
    total = np.concatenate([[0.0], np.cumsum(da)]) + np.concatenate([np.cumsum(db[::-1])[::-1], [0.0]])
    return int(lo + np.argmin(total))


def find_pieces(take: np.ndarray, ref: np.ndarray, cuts: list[float], min_corr: float = MIN_CORR,
                step: float = STEP) -> list[dict]:
    """Pieces of a take: split at the picture cuts, then at every break of the correlation inside each
    part, and off the speech at the head or tail of a part that is not in the reference. Each matched
    piece gets its own offset from a whole-piece NCC; an unmatched one has offset None and is marked."""
    n = len(take)
    w = int(round(WINDOW / step))
    bounds = [0] + sorted({int(round(c / step)) for c in cuts if 0 < c / step < n}) + [n]
    parts = [(a, b, "início" if a == 0 else "imagem") for a, b in zip(bounds, bounds[1:]) if b > a]
    pieces = []
    for a, b, how in parts:
        runs = _runs(window_offsets(take, ref, a, b, step=step), min_corr)
        if not runs:
            pieces.append({"a": a, "b": b, "split": how, "match": True})
            continue
        offs = [_median(r) for r in runs]
        first_match = True
        cuts_in = []                                       # (frame, matched after it)
        head_end = runs[0][0][0]
        if head_end - a > MIN_PIECE / step:                # speech before the first match
            f = split_point(take, ref, a, min(b, head_end + w), None, offs[0], step)
            if f - a > MIN_PIECE / step:
                first_match = False
                cuts_in.append((f, True))
        for i in range(len(runs) - 1):
            lo, hi = runs[i][-1][0], min(b, runs[i + 1][0][0] + w)
            cuts_in.append((split_point(take, ref, lo, hi, offs[i], offs[i + 1], step), True))
        if b - (runs[-1][-1][0] + w) > MIN_PIECE / step:   # speech after the last match
            f = split_point(take, ref, runs[-1][-1][0], b, offs[-1], None, step)
            if b - f > MIN_PIECE / step:
                cuts_in.append((f, False))
        starts = [(a, how, first_match)] + [(f, "correlação", m) for f, m in cuts_in]
        edges = [f for f, _, _ in starts] + [b]
        for (f, kind, match), e in zip(starts, edges[1:]):
            if e - f < MIN_PIECE / step and pieces and kind == "correlação":
                pieces[-1]["b"] = e          # too short to place on its own: stays with the previous one
                continue
            pieces.append({"a": f, "b": e, "split": kind, "match": match})
    out = []
    for p in pieces:
        seg = take[p["a"]:p["b"]]
        lag, corr = best_lag(seg, ref)
        start, end = p["a"] * step, p["b"] * step
        off = lag * step - start if p["match"] else None
        out.append({"start": round(start, 3), "end": round(end, 3), "offset": None if off is None else round(off, 3),
                    "refStart": None if off is None else round(start + off, 3),
                    "refEnd": None if off is None else round(end + off, 3), "corr": round(corr, 3),
                    "split": p["split"], "check": why_check(off, corr, end - start, min_corr)})
    return out


def why_check(off, corr: float, dur: float, min_corr: float) -> str | None:
    """Why a piece must be checked by ear, or None. A piece shorter than one window (4 s) has too
    little speech to be placed: in the IMG_0252, the 0.7 to 3.6 s pieces of the off-script line «Eu
    vou ter que ir falando também?» matched random points of the screen at 0.87 to 0.93."""
    if off is None:
        return "sem par"
    if corr < min_corr:
        return "correlação baixa"
    if dur < SHORT:
        return "curto"
    return None


REF_GAP = 30.0             # seconds of flat floor between references joined into one search signal


def joined_refs(envs: list[np.ndarray], step: float = STEP) -> tuple[np.ndarray, list[int]]:
    """Several references (the OBS recordings of the Cygana react: Tela 2 and Tela 3) as one signal
    with a flat gap between them, where the NCC is 0; returns it and the first frame of each."""
    gap = np.full(int(REF_GAP / step), FLOOR_DB)
    out, starts, pos = [], [], 0
    for i, e in enumerate(envs):
        if i:
            out.append(gap)
            pos += len(gap)
        starts.append(pos)
        out.append(e)
        pos += len(e)
    return np.concatenate(out), starts


def localize(pieces: list[dict], starts: list[int], lengths: list[int], step: float = STEP) -> list[dict]:
    """Offsets on the joined signal back to (reference index, offset in that reference)."""
    out = []
    for p in pieces:
        if p["offset"] is None:
            out.append({**p, "ref": None})
            continue
        mid = (p["refStart"] + p["refEnd"]) / 2 / step
        i = max(j for j, s0 in enumerate(starts) if s0 <= max(mid, 0)) if mid >= 0 else 0
        base = starts[i] * step
        inside = -1e-6 <= p["refStart"] - base and p["refEnd"] - base <= lengths[i] * step + 1e-6
        q = {**p, "ref": i, "offset": round(p["offset"] - base, 3), "refStart": round(p["refStart"] - base, 3),
             "refEnd": round(p["refEnd"] - base, 3)}
        if not inside:
            q["check"] = q["check"] or "passa da referência"     # runs past its reference's start or end
        out.append(q)
    return out


def align(refs: list, takes: list, min_corr: float = MIN_CORR, cuts_of=None, log=say) -> list[dict]:
    """The pieces of each take: {"file", "duration", "cuts", "pieces"}. `cuts_of(take, seconds)` says where its picture is cut."""
    envs = [load_envelope(r) for r in refs]
    ref_env, starts = joined_refs(envs)
    out = []
    for t in takes:
        env = load_envelope(t)
        dur = len(env) * STEP
        found = cuts_of(t, dur) if cuts_of else []
        pieces = localize(find_pieces(env, ref_env, found, min_corr), starts, [len(e) for e in envs])
        log(f"{Path(t).name}: {len(pieces)} pedaço(s)" + (f", cortes de imagem em {', '.join(f'{c:.2f}' for c in found)} s" if found else ""))
        out.append({"file": str(Path(t).resolve()), "duration": round(dur, 3), "cuts": found, "pieces": pieces})
    return out
