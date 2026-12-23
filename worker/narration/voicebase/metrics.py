"""Métricas objetivas de uma fala gerada: WER, duração por palavra, inspiração, começos copiados e
similaridade de locutor.

Nenhuma substitui a audição: o Whisper erra estrangeirismos que a voz disse certo, e as métricas de
respiração dependem dos limiares de analysis.py. Servem para comparar candidatas sob o mesmo conjunto de
teste, o mesmo modelo de transcrição e a mesma versão destas regras.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Callable, Sequence

import numpy as np

from . import analysis
from ._paths import normalize_ptbr

# Suba ao mudar qualquer regra daqui ou de analysis.py: relatórios de versões diferentes não se comparam.
METRICS_VERSION = 1
# Grafias igualmente certas de uma fala certa (o Whisper escreve a redução ou junta o composto). Só
# entra o que não muda o sentido: «tão» não vira «estão», para não esconder erro.
EQUIVALENCES = {"pra": "para", "tá": "está", "quatorze": "catorze", "okay": "ok", "e mail": "email",
                "wi fi": "wifi", "down load": "download", "back up": "backup"}
SECONDS_PER_WORD_RANGE = (0.22, 0.65)
ONSET_SECONDS = 0.5
ONSET_LAG_SECONDS = 0.2
COPIED_ONSET_CORRELATION = 0.9


def tokens(text: str, equivalences: dict[str, str] | None = None) -> list[str]:
    """Forma de pontuação: números por extenso (9 = nove), sem caixa nem pontuação, reduções igualadas."""
    joined = _spelled(text)
    # As da pessoa vêm como se escreve («9h30»), e o texto já está por extenso: a grafia passa pela mesma regra.
    own = {_spelled(source): _spelled(target) for source, target in (equivalences or {}).items()}
    for source, target in {**EQUIVALENCES, **own}.items():
        joined = re.sub(rf"(?<!\S){re.escape(source)}(?!\S)", target, joined)
    return joined.split()


def _spelled(text: str) -> str:
    text = normalize_ptbr.normalize(unicodedata.normalize("NFC", text).replace("…", " "), for_tts=False).lower()
    return " ".join(re.findall(r"\w+", text))


def load_equivalences(path: Path) -> dict[str, str]:
    """Lista de grafias da mesma fala: JSON {"grafia ouvida": "grafia esperada"}."""
    found = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(found, dict) or not all(isinstance(target, str) and _spelled(source) and _spelled(target)
                                              for source, target in found.items()):
        raise ValueError(f'{path}: esperado um objeto {{"grafia ouvida": "grafia esperada"}}, sem lado vazio')
    return found


def align(reference: list[str], hypothesis: list[str]) -> list[tuple[str | None, str | None]]:
    """Erros do alinhamento de menor distância: (esperado, ouvido), com None na falta ou na sobra."""
    table = np.zeros((len(reference) + 1, len(hypothesis) + 1), dtype=np.int32)
    table[:, 0] = np.arange(len(reference) + 1)
    table[0, :] = np.arange(len(hypothesis) + 1)
    for i in range(1, len(reference) + 1):
        for j in range(1, len(hypothesis) + 1):
            table[i, j] = min(table[i - 1, j - 1] + (reference[i - 1] != hypothesis[j - 1]),
                              table[i - 1, j] + 1, table[i, j - 1] + 1)
    errors, i, j = [], len(reference), len(hypothesis)
    while i or j:
        if i and j and table[i, j] == table[i - 1, j - 1] + (reference[i - 1] != hypothesis[j - 1]):
            if reference[i - 1] != hypothesis[j - 1]:
                errors.append((reference[i - 1], hypothesis[j - 1]))
            i, j = i - 1, j - 1
        elif i and table[i, j] == table[i - 1, j] + 1:
            errors.append((reference[i - 1], None))
            i -= 1
        else:
            errors.append((None, hypothesis[j - 1]))
            j -= 1
    return errors[::-1]


def last_word_missing(expected: str, heard: str) -> str | None:
    """A última palavra do texto, quando a transcrição acaba antes dela. Ouvida de outro jeito não é falta
    («rack» que virou «rec»): o Whisper erra a grafia, mas havia som ali."""
    reference, hypothesis = tokens(expected), tokens(heard)
    if not reference:
        return None
    errors = len(align(reference, hypothesis))
    without = len(align(reference[:-1], hypothesis)) + 1
    swapped = len(align(reference[:-1], hypothesis[:-1])) + 1 if hypothesis else without + 1
    return reference[-1] if without == errors and swapped > errors else None


def word_errors(expected: str, heard: str, equivalences: dict[str, str] | None = None) -> dict:
    reference = tokens(expected, equivalences)
    errors = align(reference, tokens(heard, equivalences))
    return {"referenceWords": len(reference), "wordErrors": len(errors),
            "wer": round(len(errors) / max(1, len(reference)), 4), "errors": [list(pair) for pair in errors]}


def speech_measures(samples: np.ndarray, rate: int, reference_words: int, noise_dbfs: float | None = None) -> dict:
    """Duração por palavra pelo sinal (não depende do Whisper) e inspiração antes da fala."""
    found = analysis.analyze(samples, rate, noise_dbfs)
    seconds_per_word = (found.end - found.start) / max(1, reference_words)
    breath = found.breath_before
    return {"durationSeconds": round(samples.size / rate, 3), "speechSeconds": round(found.end - found.start, 3),
            "secondsPerWord": round(seconds_per_word, 3),
            "paceOutOfRange": not SECONDS_PER_WORD_RANGE[0] <= seconds_per_word <= SECONDS_PER_WORD_RANGE[1],
            "breathBefore": None if breath is None else
            {"startSeconds": round(breath.start, 3), "endSeconds": round(breath.end, 3), "levelDbfs": breath.level_dbfs}}


def _from_first_sound(samples: np.ndarray, rate: int) -> np.ndarray:
    loud = np.flatnonzero(analysis.frame_levels(samples, rate) >= analysis.SOUND_FLOOR_DBFS)
    start = int(loud[0]) * round(rate * analysis.HOP_SECONDS) if loud.size else 0
    return np.asarray(samples[start:], dtype=np.float64)


def onset_correlation(first: np.ndarray, second: np.ndarray, rate: int) -> float:
    """Maior correlação normalizada entre os primeiros 0,5 s de som de duas falas, com folga de 0,2 s.

    Perto de 1 é a mesma onda: foi assim que a inspiração repetida do piloto N6 apareceu (0,98).
    """
    size, lag = round(rate * ONSET_SECONDS), round(rate * ONSET_LAG_SECONDS)

    def against(template_source: np.ndarray, search_source: np.ndarray) -> float:
        template = template_source[:size]
        search = np.pad(search_source[:size + lag], (0, max(0, template.size + lag - min(search_source.size, size + lag))))
        energy = float(np.dot(template, template))
        if energy <= 0 or template.size == 0:
            return 0.0
        length = 1 << int(np.ceil(np.log2(search.size + template.size)))
        cross = np.fft.irfft(np.fft.rfft(search, length) * np.conj(np.fft.rfft(template, length)), length)
        cross = cross[:search.size - template.size + 1]
        squares = np.concatenate([[0.0], np.cumsum(search ** 2)])
        windows = squares[template.size:] - squares[:-template.size]
        return float(np.max(cross / np.sqrt(np.maximum(windows * energy, 1e-18))))

    a, b = _from_first_sound(first, rate), _from_first_sound(second, rate)
    return round(min(1.0, max(against(a, b), against(b, a))), 4)


def copied_onsets(clips: Sequence[tuple[str, np.ndarray]], rate: int) -> dict:
    pairs, highest, involved = [], 0.0, set()
    for index, (name, samples) in enumerate(clips):
        for other_name, other in clips[index + 1:]:
            value = onset_correlation(samples, other, rate)
            highest = max(highest, value)
            if value >= COPIED_ONSET_CORRELATION:
                pairs.append({"a": name, "b": other_name, "correlation": value})
                involved |= {name, other_name}
    return {"maxOnsetCorrelation": highest, "copiedOnsetRate": round(len(involved) / max(1, len(clips)), 4),
            "copiedOnsets": sorted(pairs, key=lambda pair: -pair["correlation"])}


SIMILARITY_UNAUTHORIZED = "modelo não autorizado"


def speaker_similarity(generated: Sequence[str], real: Sequence[str], real_pairs: Sequence[tuple[str, str]],
                       embedder: Callable[[str], np.ndarray] | None = None) -> dict:
    """Cosseno médio entre falas geradas e gravações reais de teste, e o teto real × real.

    Precisa de um verificador de locutor, um modelo que só entra com a autorização do usuário; sem
    `embedder` a métrica não existe (nunca um número aproximado no lugar).
    """
    if embedder is None:
        return {"status": SIMILARITY_UNAUTHORIZED, "value": None, "ceiling": None}
    cache: dict[str, np.ndarray] = {}

    def vector(path: str) -> np.ndarray:
        if path not in cache:
            value = np.asarray(embedder(path), dtype=np.float64)
            cache[path] = value / np.linalg.norm(value)
        return cache[path]

    def mean(pairs: list) -> float | None:
        return round(float(np.mean([np.dot(vector(a), vector(b)) for a, b in pairs])), 4) if pairs else None

    return {"status": "medido", "value": mean([(a, b) for a in generated for b in real]), "ceiling": mean(list(real_pairs))}
