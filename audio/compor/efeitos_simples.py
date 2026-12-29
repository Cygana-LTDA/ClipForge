"""Sound effects: synthesized here (no third-party samples, so no licence question) or a recording with owner and licence.

Events come from edit.json "sfx": {"type", "at" (anchor), optional "pan" -1..1, "gain" (peak 0..1; 0 is mute,
absent is the volume of the type) and type parameters}. Types: pop(freq,dur), click, tick, ding, whoosh(dur, up), glitch(dur),
impact, typing(until), ticks(count, step), file(file or library, start, dur, until): a recording, which verticalad/scripts/montagem/sfxfile.py reads.
"""
from __future__ import annotations

import wave

import numpy as np

SR = 48000
_rng = np.random.default_rng(7)   # fixed seed: rebuilding the same edit gives the same audio


def _env(n, a, d):
    t = np.arange(n) / SR
    e = np.exp(-t / d)
    na = max(1, int(a * SR)); e[:na] *= np.linspace(0, 1, na)
    return e


def _bp_noise(n, lo, hi):
    x = _rng.standard_normal(n)
    X = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, n)


def _norm(x, peak):
    return x / (np.max(np.abs(x)) + 1e-9) * peak


def pop(freq=900, dur=.09, gain=.5):
    n = int(dur * SR); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(freq * np.exp(-t * 18)) / SR
    return _norm(np.sin(ph) * _env(n, .002, .03), gain)


def click(gain=.45):
    n = int(.03 * SR)
    x = _bp_noise(n, 2000, 9000) * _env(n, .0005, .004) + np.sin(2 * np.pi * 3200 * np.arange(n) / SR) * _env(n, .0005, .006) * .5
    return _norm(x, gain)


def tick(gain=.3):
    n = int(.04 * SR)
    return _norm(_bp_noise(n, 3000, 8000) * _env(n, .0005, .005), gain)


def ding(gain=.38):
    n = int(.9 * SR); t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * 1318.5 * t) + .6 * np.sin(2 * np.pi * 1975.5 * t) * (t > .07)) * _env(n, .003, .22)
    return _norm(x, gain)


def whoosh(dur=.5, gain=.45, up=True):
    n = int(dur * SR); t = np.arange(n) / SR
    out = np.zeros(n); seg = 2048
    for i in range(0, n, seg):
        c = 300 + 3500 * (i / n if up else 1 - i / n)
        out[i:i + seg] = _bp_noise(seg, c * .6, c * 1.6)[:len(out[i:i + seg])]
    return _norm(out * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.6, gain)


def glitch(dur=.32, gain=.42):
    n = int(dur * SR); x = np.zeros(n); pos = 0
    while pos < n:
        L = int(_rng.uniform(.012, .05) * SR); tt = np.arange(min(L, n - pos)) / SR
        k = _rng.integers(3)
        s = (np.sign(np.sin(2 * np.pi * _rng.uniform(200, 1400) * tt)) if k == 0 else
             np.round(_rng.standard_normal(len(tt)) * 2) / 2 if k == 1 else np.sin(2 * np.pi * _rng.uniform(60, 120) * tt))
        x[pos:pos + len(tt)] = s * _rng.uniform(.3, 1); pos += L
    return _norm(x * _env(n, .002, dur * .7), gain)


def impact(gain=.7):
    n = int(1.2 * SR); t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(42 + 80 * np.exp(-t * 25)) / SR) * _env(n, .002, .35)
    return _norm(body + _bp_noise(n, 200, 4000) * _env(n, .001, .03) * .6, gain)


def expand(ev: dict, at: float, until: float | None):
    """One event -> list of (time, mono signal)."""
    t = ev["type"]; asked = ev.get("gain")
    vol = lambda default: default if asked is None else asked
    if t == "pop":
        return [(at, pop(ev.get("freq", 900), ev.get("dur", .09), vol(.3)))]
    if t == "click":
        return [(at, click(vol(.45)))]
    if t == "tick":
        return [(at, tick(vol(.22)))]
    if t == "ding":
        return [(at, ding(vol(.3)))]
    if t == "whoosh":
        return [(at, whoosh(ev.get("dur", .5), vol(.45), ev.get("up", True)))]
    if t == "glitch":
        return [(at, glitch(ev.get("dur", .3), vol(.4)))]
    if t == "impact":
        return [(at, impact(vol(.65)))]
    if t == "ticks":
        rise = 0 if asked == 0 else .02            # each tick is a little louder than the last, unless muted
        return [(at + i * ev.get("step", .06), tick(vol(.16) + rise * i)) for i in range(ev.get("count", 6))]
    if t == "typing":
        out, x = [], at
        while x < until:
            out.append((x, tick(_rng.uniform(.12, .2) * vol(1.0)))); x += _rng.uniform(.045, .09)
        return out
    raise ValueError(f"unknown sfx type {t}")


def render(events: list[tuple[float, np.ndarray, float]], duration: float, path: str) -> None:
    n = int(duration * SR)
    L = np.zeros(n + SR); R = np.zeros(n + SR)
    for at, x, pan in events:
        i = max(0, int(at * SR)); j = min(len(L), i + x.shape[-1]); x = x[..., :max(0, j - i)]
        if not x.shape[-1]:
            continue                            # an effect anchored after the end of the video
        left, right = (x[0], x[-1]) if x.ndim == 2 else (x, x)        # a recording may bring its own two sides
        L[i:j] += left * np.sqrt((1 - pan) / 2); R[i:j] += right * np.sqrt((1 + pan) / 2)
    st = np.clip(np.stack([L[:n], R[:n]], 1), -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
