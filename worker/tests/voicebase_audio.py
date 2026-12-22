"""Áudio sintético que imita o que as medidas procuram: fala periódica, inspiração e silêncio.

Nada aqui vem da voz do usuário: os casos do piloto N6 (inspiração copiada no começo, inspiração no fim)
são refeitos com ruído de semente fixa.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worker.narration.voicebase import analysis  # noqa: E402

RATE = 48_000


def _level(samples: np.ndarray, dbfs: float) -> np.ndarray:
    return samples * (10 ** (dbfs / 20) / float(np.sqrt(np.mean(samples ** 2))))


def speech(seconds: float, rate: int = RATE, dbfs: float = -20.0, pitch: float = 140.0, seed: int = 1) -> np.ndarray:
    """Harmônicos com altura que ondula e «sílabas» de 4 por segundo."""
    t = np.arange(int(rate * seconds)) / rate
    phase = 2 * np.pi * np.cumsum(pitch * (1 + 0.05 * np.sin(2 * np.pi * 1.7 * t + seed))) / rate
    voiced = sum(np.sin(harmonic * phase) / harmonic for harmonic in range(1, 8))
    envelope = 0.75 + 0.25 * np.sin(2 * np.pi * 4 * t)
    return _level(voiced * envelope, dbfs)


def breath(seconds: float, rate: int = RATE, dbfs: float = -43.0, seed: int = 5) -> np.ndarray:
    """Ruído grave sem altura, com entrada e saída suaves."""
    noise = np.random.Generator(np.random.PCG64(seed)).standard_normal(int(rate * seconds))
    noise = np.convolve(noise, np.full(12, 1 / 12), mode="same")
    ramp = min(noise.size // 4, rate // 50)
    noise[:ramp] *= np.linspace(0, 1, ramp)
    noise[-ramp:] *= np.linspace(1, 0, ramp)
    return _level(noise, dbfs)


def silence(seconds: float, rate: int = RATE, dbfs: float = -75.0, seed: int = 9) -> np.ndarray:
    return _level(np.random.Generator(np.random.PCG64(seed)).standard_normal(int(rate * seconds)), dbfs)


def take(*parts: np.ndarray) -> np.ndarray:
    return np.concatenate(parts).astype(np.float32)


def write(path: Path, samples: np.ndarray, rate: int = RATE, bits: int = 24) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if bits == 24:
        analysis.write_pcm24(path, samples, rate)
    else:
        import wave
        with wave.open(str(path), "wb") as target:
            target.setnchannels(1)
            target.setsampwidth(2)
            target.setframerate(rate)
            target.writeframes(np.rint(np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return path
