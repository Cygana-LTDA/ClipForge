"""Onde uma narração tem voz, de dez em dez milésimos: mostra a pausa que o Whisper esconde. Sem numpy, porque quem usa não precisa dele para mais nada."""
from __future__ import annotations

import array
import math
import sys
import wave
from pathlib import Path

# Windows of 10 ms; speech is what stays within 35 dB of the loud parts of the same narration, never below -55 dBFS.
WINDOW_SECONDS = 0.01
SPEECH_BELOW_LOUD_DB = 35.0
SPEECH_FLOOR_DB = -55.0
# A click of one window is not a word.
MIN_SPEECH_WINDOWS = 3


def loudness_windows(path: Path) -> list[float]:
    """dBFS of each 10 ms of a 16-bit PCM WAV, as the narration of the API is."""
    with wave.open(str(path), "rb") as wav:
        if wav.getsampwidth() != 2:
            raise ValueError(f"{path}: esperado WAV PCM de 16 bits")
        channels, rate = wav.getnchannels(), wav.getframerate()
        samples = array.array("h")
        samples.frombytes(wav.readframes(wav.getnframes()))
    if sys.byteorder == "big":
        samples.byteswap()
    size = max(1, round(rate * WINDOW_SECONDS)) * channels
    levels = []
    for at in range(0, len(samples), size):
        window = samples[at:at + size]
        mean = sum(s * s for s in window) / len(window)
        levels.append(10 * math.log10(mean / 32768**2) if mean else -120.0)
    return levels


def speech_windows(levels: list[float]) -> list[bool]:
    """Which windows have voice, relative to the loud parts of the same narration."""
    if not levels:
        return []
    loud = sorted(levels)[int(len(levels) * 0.95)] if len(levels) > 1 else levels[0]
    floor = max(SPEECH_FLOOR_DB, loud - SPEECH_BELOW_LOUD_DB)
    voiced = [level > floor for level in levels]
    start = None
    for i in range(len(voiced) + 1):
        if i < len(voiced) and voiced[i]:
            start = i if start is None else start
        elif start is not None:
            if i - start < MIN_SPEECH_WINDOWS:
                voiced[start:i] = [False] * (i - start)
            start = None
    return voiced
