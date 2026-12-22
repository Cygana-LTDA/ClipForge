"""Medidas de sinal sobre uma gravação ou uma fala gerada: nível, fala, pausas e inspiração.

Todas são determinísticas e sem modelo. A inspiração é reconhecida por ser um trecho longo, mais fraco
que a fala, acima do piso de ruído e sem altura (não periódico). Os limiares vêm dos níveis medidos no
piloto N6 (respiração perto de -43 dBFS, corte de silêncio em -50) e ainda não foram calibrados com as
respirações gravadas pelo usuário: uma fricativa longa e fraca pode ser confundida.
"""
from __future__ import annotations

import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HOP_SECONDS = 0.010
WINDOW_SECONDS = 0.025
# A fala é o que fica até 18 dB abaixo dos quadros fortes, preso a uma faixa: assim uma gravação baixa
# não vira toda «silêncio» e uma alta não engole a respiração.
SPEECH_BELOW_PEAK_DB = 18.0
SPEECH_THRESHOLD_RANGE = (-40.0, -28.0)
MIN_SPEECH_SECONDS = 0.060
SOUND_FLOOR_DBFS = -55.0
MIN_BREATH_SECONDS = 0.120
MAX_BREATH_GAP_SECONDS = 0.400
# Só depois de um vale o som fraco no fim é uma inspiração; encostado na fala é a cauda dela.
MIN_DIP_SECONDS = 0.030
MAX_TAIL_SECONDS = 0.150
# Autocorrelação normalizada acima disto, entre 60 e 400 Hz, é voz (periódica), não respiração.
VOICED_PERIODICITY = 0.55


@dataclass(frozen=True)
class Recording:
    samples: np.ndarray
    rate: int
    bits: int
    channels: int

    @property
    def seconds(self) -> float:
        return self.samples.size / self.rate


def read_recording(path: Path) -> Recording:
    """WAV PCM de 16, 24 ou 32 bits em float mono. O formato original vai junto para a conferência."""
    try:
        with wave.open(str(path), "rb") as source:
            width, channels, rate = source.getsampwidth(), source.getnchannels(), source.getframerate()
            raw = source.readframes(source.getnframes())
    except (wave.Error, EOFError) as error:
        raise ValueError(f"WAV ilegível (use PCM, não float nem comprimido): {path.name}: {error}") from error
    if width not in (2, 3, 4) or not channels or not 8_000 <= rate <= 192_000:
        raise ValueError(f"Formato WAV não aceito: {path.name}")
    raw = raw[:len(raw) - len(raw) % (width * channels)]
    if width == 3:
        triples = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        values = triples[:, 0] | (triples[:, 1] << 8) | (triples[:, 2] << 16)
        values = np.where(values >= 1 << 23, values - (1 << 24), values)
    else:
        values = np.frombuffer(raw, dtype="<i2" if width == 2 else "<i4")
    samples = values.astype(np.float64) / float(1 << (8 * width - 1))
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    if not samples.size:
        raise ValueError(f"WAV vazio: {path.name}")
    return Recording(samples.astype(np.float32), rate, width * 8, channels)


def write_pcm24(path: Path, samples: np.ndarray, rate: int) -> None:
    values = np.rint(np.clip(samples, -1.0, 1.0 - 2 ** -23) * (1 << 23)).astype("<i4")
    data = values.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    with wave.open(str(path), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(3)
        target.setframerate(rate)
        target.writeframes(data)


def dbfs(value: float) -> float:
    return float(20 * np.log10(max(value, 1e-9)))


def frame_levels(samples: np.ndarray, rate: int) -> np.ndarray:
    """RMS em dBFS a cada 10 ms (janela de 25 ms)."""
    hop, window = max(1, round(rate * HOP_SECONDS)), max(1, round(rate * WINDOW_SECONDS))
    squares = np.concatenate([[0.0], np.cumsum(np.asarray(samples, dtype=np.float64) ** 2)])
    starts = np.arange(0, max(1, samples.size), hop)
    ends = np.minimum(starts + window, samples.size)
    mean = (squares[ends] - squares[starts]) / np.maximum(1, ends - starts)
    return 10 * np.log10(np.maximum(mean, 1e-18))


def speech_threshold(levels: np.ndarray) -> float:
    low, high = SPEECH_THRESHOLD_RANGE
    return float(np.clip(np.percentile(levels, 95) - SPEECH_BELOW_PEAK_DB, low, high))


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    edges = np.flatnonzero(np.diff(np.concatenate([[0], mask.astype(np.int8), [0]])))
    return [(int(start), int(end)) for start, end in zip(edges[::2], edges[1::2])]


def _periodicity(samples: np.ndarray, rate: int) -> float:
    """Maior autocorrelação normalizada na faixa de altura da voz."""
    frame = np.asarray(samples, dtype=np.float64)
    frame = frame - frame.mean()
    low, high = int(rate / 400), int(rate / 60)
    if frame.size <= high + 1:
        high = frame.size - 2
    best = 0.0
    for lag in range(low, high + 1):
        first, second = frame[:-lag], frame[lag:]
        norm = float(np.sqrt(np.dot(first, first) * np.dot(second, second)))
        if norm > 0:
            best = max(best, float(np.dot(first, second)) / norm)
    return best


def _is_voiced(samples: np.ndarray, rate: int) -> bool:
    size = round(rate * 0.040)
    if samples.size < size:
        return _periodicity(samples, rate) > VOICED_PERIODICITY
    scores = [_periodicity(samples[start:start + size], rate)
              for start in np.linspace(0, samples.size - size, 5).astype(int)]
    return float(np.median(scores)) > VOICED_PERIODICITY


@dataclass(frozen=True)
class Span:
    start: float
    end: float
    level_dbfs: float

    @property
    def seconds(self) -> float:
        return self.end - self.start


@dataclass(frozen=True)
class Speech:
    """Onde a fala começa e termina (segundos) e as inspirações coladas nas pontas."""

    start: float
    end: float
    threshold_dbfs: float
    floor_dbfs: float
    breath_before: Span | None
    breath_after: Span | None


def analyze(samples: np.ndarray, rate: int, noise_dbfs: float | None = None) -> Speech:
    """`noise_dbfs`: ruído de sala medido; sem ele, o piso fixo de -55 dBFS."""
    levels = frame_levels(samples, rate)
    threshold = speech_threshold(levels)
    floor = max(SOUND_FLOOR_DBFS, (noise_dbfs + 8) if noise_dbfs is not None else SOUND_FLOOR_DBFS)
    floor = min(floor, threshold - 6)
    hop = max(1, round(rate * HOP_SECONDS))
    seconds = lambda frame: min(samples.size, frame * hop) / rate
    speech = [(a, b) for a, b in _runs(levels >= threshold) if (b - a) * HOP_SECONDS >= MIN_SPEECH_SECONDS]
    if not speech:
        raise ValueError("Não há fala acima do limiar (gravação muda ou baixa demais)")
    onset, offset = speech[0][0], speech[-1][1]

    def span(a: int, b: int) -> Span:
        piece = samples[a * hop:min(samples.size, b * hop)]
        return Span(seconds(a), seconds(b), round(dbfs(float(np.sqrt(np.mean(np.square(piece, dtype=np.float64))))), 1))

    def breath(a: int, b: int) -> bool:
        return (b - a) * HOP_SECONDS >= MIN_BREATH_SECONDS and not _is_voiced(samples[a * hop:b * hop], rate)

    quiet = (levels >= floor) & (levels < threshold)
    before = None
    for a, b in reversed(_runs(quiet[:onset])):
        if (onset - b) * HOP_SECONDS > MAX_BREATH_GAP_SECONDS:
            break
        if breath(a, b):
            before = span(a, b)
            break
    # A cauda da fala segue enquanto o som não cai até o piso, no máximo MAX_TAIL_SECONDS.
    end = offset
    while end < levels.size and levels[end] >= floor and (end - offset) * HOP_SECONDS < MAX_TAIL_SECONDS:
        end += 1
    after = None
    dips = _runs(levels[offset:] < floor)
    first_dip = next((offset + a for a, b in dips if (b - a) * HOP_SECONDS >= MIN_DIP_SECONDS), None)
    if first_dip is not None:
        for a, b in _runs(quiet[first_dip:]):
            a, b = a + first_dip, b + first_dip
            if (a - offset) * HOP_SECONDS > MAX_BREATH_GAP_SECONDS:
                break
            if breath(a, b):
                after = span(a, b)
                end = min(end, first_dip)
                break
    return Speech(seconds(onset), seconds(end), round(threshold, 1), round(floor, 1), before, after)


def speech_level_dbfs(samples: np.ndarray, rate: int) -> float:
    """RMS médio só dos quadros de fala: o nível que a orientação de -23 a -18 dBFS descreve."""
    levels = frame_levels(samples, rate)
    loud = levels[levels >= speech_threshold(levels)]
    return float(10 * np.log10(np.mean(10 ** (loud / 10)))) if loud.size else float(levels.max())
