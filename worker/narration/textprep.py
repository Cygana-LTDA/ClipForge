"""Text preparation for GPU (Qwen3-TTS, VoxCPM2) narration: normalization, sentences and pauses.

docs/motor-animacao.md section 9 ("Humanização"): the text is normalized per
language before synthesis, split into sentences, and each sentence is
synthesized on its own with 150-300 ms of silence after it. Paragraph pauses
(400-700 ms recommended) come from the approved script and are inserted by the
master assembly in narrate.py, never here.

Everything in this module is deterministic: the same paragraph always yields
the same sentences and pauses, which keeps a fixed seed reproducible.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import normalize_en
import normalize_ptbr

# Silence after a sentence by its final punctuation. Questions and
# exclamations get the longest pause because the intonation needs room to
# land; a semicolon splits a long thought with a shorter breath.
SENTENCE_PAUSES_MS = {".": 250, "!": 300, "?": 300, "…": 300, ";": 200}
CLAUSE_PAUSE_MS = 150
MIN_SENTENCE_PAUSE_MS = 150
MAX_SENTENCE_PAUSE_MS = 300
# Longer sentences are split at the comma closest to their middle: the TTS keeps
# a steadier prosody on short inputs and the 120 s generation limit stays far.
MAX_SENTENCE_CHARS = 280
MAX_PARAGRAPH_CHARS = 6000

ABBREVIATIONS = {
    "pt": {"sr", "sra", "srta", "dr", "dra", "prof", "profa", "av", "etc", "ex", "p.ex", "obs", "pág", "cap", "vol", "fig"},
    "en": {"mr", "mrs", "ms", "dr", "prof", "st", "vs", "etc", "e.g", "i.e", "u.s", "u.k", "jr", "sr", "no", "fig", "vol"},
}

# Sentence end: punctuation, optional closing quotes or brackets, whitespace.
BOUNDARY = re.compile(r"([.!?…;]+)([\"'”’»)\]]*)\s+")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass(frozen=True)
class Sentence:
    text: str
    pause_after_ms: int


def language_family(language: str) -> str:
    """Map a profile language (en-us, en-gb, pt-br) to the normalizer family."""
    value = language.casefold()
    if value in ("pt-br", "pt"):
        return "pt"
    if value in ("en-us", "en-gb", "en"):
        return "en"
    raise ValueError(f"Unsupported narration language: {language}")


def normalize(text: str, language: str) -> str:
    if CONTROL.search(text):
        raise ValueError("Narration text contains control characters")
    text = text.replace("...", "…")
    module = normalize_ptbr if language_family(language) == "pt" else normalize_en
    return module.normalize(text, for_tts=True)


def _ends_with_abbreviation(chunk: str, family: str) -> bool:
    match = re.search(r"([\wÀ-ÿ.]+)\.$", chunk)
    return bool(match) and match.group(1).casefold() in ABBREVIATIONS[family]


def _pause_for(punctuation: str) -> int:
    pause = max((SENTENCE_PAUSES_MS.get(mark, 0) for mark in punctuation), default=SENTENCE_PAUSES_MS["."])
    return min(MAX_SENTENCE_PAUSE_MS, max(MIN_SENTENCE_PAUSE_MS, pause))


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_SENTENCE_CHARS:
        return [text]
    commas = [match.end() for match in re.finditer(r",\s+", text)]
    if not commas:
        return [text]
    middle = len(text) / 2
    cut = min(commas, key=lambda position: (abs(position - middle), position))
    head, tail = text[:cut].rstrip(), text[cut:].strip()
    if not head or not tail:
        return [text]
    return _split_long(head) + _split_long(tail)


def split_sentences(text: str, language: str) -> list[Sentence]:
    """Split a normalized paragraph into sentences with the pause after each.

    The last sentence has no pause: the paragraph pause belongs to the master.
    """
    family = language_family(language)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        raise ValueError("Narration text is empty")
    if len(text) > MAX_PARAGRAPH_CHARS:
        raise ValueError("Narration paragraph is too long")
    pieces: list[tuple[str, int]] = []
    start = 0
    for match in BOUNDARY.finditer(text):
        chunk = text[start:match.end()].strip()
        if _ends_with_abbreviation(text[start:match.end(1)], family) and match.group(1) == ".":
            continue
        pieces.append((chunk, _pause_for(match.group(1))))
        start = match.end()
    if start < len(text):
        pieces.append((text[start:].strip(), 0))

    sentences: list[Sentence] = []
    for chunk, pause in pieces:
        parts = _split_long(chunk)
        for index, part in enumerate(parts):
            last = index == len(parts) - 1
            sentences.append(Sentence(part, pause if last else CLAUSE_PAUSE_MS))
    # Sentences made only of punctuation carry nothing to say.
    sentences = [sentence for sentence in sentences if re.search(r"[\wÀ-ÿ]", sentence.text)]
    if not sentences:
        raise ValueError("Narration text has nothing to synthesize")
    last = sentences[-1]
    sentences[-1] = Sentence(last.text, 0)
    return sentences


def prepare(text: str, language: str) -> list[Sentence]:
    return split_sentences(normalize(text, language), language)
