"""Onde cortar uma fala: a energia da voz de dez em dez milésimos, os trechos com voz e o ponto de corte entre duas palavras. No vale, quando
há silêncio; sem ele, na borda do som de «s» (3 a 8 kHz), que é onde a emenda não come a palavra. Os segundos são os da gravação."""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

HOP = 0.01              # energy frame step (s)
WIN = 0.025             # energy frame length (s)
DIP_S = 0.08            # unvoiced gaps shorter than this are inside a word (stop consonants)
HF_BAND = (3000.0, 8000.0)
HF_RATIO = 0.5          # share of the frame power in HF_BAND for a fricative frame
FRIC_MIN_S = 0.03
SIBILANT_END = re.compile(r"[szx]\W*$", re.IGNORECASE)


@dataclass
class Energy:
    t0: float               # source time of frame 0's centre
    db: np.ndarray          # frame energy, dB (smoothed over 3 frames)
    hf: np.ndarray          # share of the frame power in HF_BAND
    floor: float            # noise floor (10th percentile)
    thr: float              # voice threshold

    def t(self, i: int) -> float:
        return self.t0 + i * HOP

    def i(self, t: float) -> int:
        return int(np.clip(round((t - self.t0) / HOP), 0, len(self.db) - 1))

    def voiced(self) -> np.ndarray:
        v = self.db >= self.thr
        # close short dips (stops inside a word)
        gap = int(round(DIP_S / HOP))
        idx = np.nonzero(v)[0]
        for a, b in zip(idx[:-1], idx[1:]):
            if 1 < b - a <= gap:
                v[a:b] = True
        return v


def analyse(a: np.ndarray, sr: int, t0: float = 0.0) -> Energy:
    """10 ms frames of a mono signal starting at source time t0."""
    n, hop = int(round(WIN * sr)), int(round(HOP * sr))
    if len(a) < n:
        a = np.pad(a, (0, n - len(a)))
    count = 1 + (len(a) - n) // hop
    idx = np.arange(n)[None, :] + hop * np.arange(count)[:, None]
    frames = a[idx] * np.hanning(n)[None, :]
    spec = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    band = (freqs >= HF_BAND[0]) & (freqs <= min(HF_BAND[1], sr / 2))
    total = spec.sum(axis=1) + 1e-20
    hf = spec[:, band].sum(axis=1) / total
    db = 10 * np.log10(np.mean(frames ** 2, axis=1) / np.mean(np.hanning(n) ** 2) + 1e-12)
    db = np.convolve(np.pad(db, 1, mode="edge"), np.ones(3) / 3, mode="valid")
    floor, peak = float(np.percentile(db, 10)), float(np.percentile(db, 98))
    thr = max(floor + 8.0, peak - 40.0)
    return Energy(t0 + WIN / 2, db, hf, floor, thr)


def runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """[(i0, i1)) of the True runs."""
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))


def voice_run_at(en: Energy, voiced: np.ndarray, t: float, search: float, after: bool) -> tuple[int, int] | None:
    """The voiced run that holds t, else the nearest one within `search` s on the preferred side
    (after t for a first word, whose Whisper start is early; before t for a last word, whose end is
    stretched), else the nearest on the other side, else None."""
    i = en.i(t)
    rs = runs(voiced)
    for a, b in rs:
        if a <= i < b:
            return a, b
    fwd = [(a - i, (a, b)) for a, b in rs if a > i and (a - i) * HOP <= search]
    back = [(i - b + 1, (a, b)) for a, b in rs if b <= i and (i - b + 1) * HOP <= search]
    for side in ((fwd, back) if after else (back, fwd)):
        if side:
            return min(side)[1]
    return None


def cut_point(en: Energy, t0: float, t1: float, before: str | None = None) -> dict:
    """Where to cut between two words in [t0, t1] (source seconds). `before` is the text of the word
    that ends there (a word ending in s/z/x keeps its own fricative)."""
    a, b = en.i(t0), en.i(t1) + 1
    seg = en.db[a:b]
    iv = a + int(np.argmin(seg))
    valley = {"t": round(en.t(iv), 3), "db": round(float(en.db[iv]), 1), "aboveThr": round(float(en.db[iv] - en.thr), 1)}
    fr = (en.hf[a:b] >= HF_RATIO) & (en.db[a:b] >= en.floor + 6.0)
    fric = next(((a + x, a + y) for x, y in runs(fr) if (y - x) * HOP >= FRIC_MIN_S), None)
    out = {"window": [round(t0, 3), round(t1, 3)], "valley": valley,
           "fricative": [round(en.t(fric[0]) - HOP / 2, 3), round(en.t(fric[1]) - HOP / 2, 3)] if fric else None}
    if en.db[iv] < en.thr:
        out.update(t=valley["t"], why="vale abaixo do limiar de voz (pausa curta)")
    elif fric and before and SIBILANT_END.search(before):
        out.update(t=round(out["fricative"][1] + 0.01, 3), why=f"fim da fricativa de «{before}» (3–8 kHz)")
    elif fric:
        out.update(t=round(out["fricative"][0] - 0.01, 3), why="antes do início da fricativa (3–8 kHz)")
    else:
        out.update(t=valley["t"], why=f"vale de energia ({valley['aboveThr']:+.1f} dB sobre o limiar)")
    return out
