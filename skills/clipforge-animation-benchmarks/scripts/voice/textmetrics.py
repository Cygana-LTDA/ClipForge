"""WER and CER between a corpus sentence and a Whisper transcript.

Both sides pass through the same language normalizer (scoring form) before
tokenization, so "1969" in the transcript matches "mil novecentos e sessenta
e nove" in the reference. Whisper disagreement remains diagnostic: an ASR
error is not automatically a synthesis error, which is why the benchmark also
keeps a human listening panel.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

# Os normalizadores são os da narração de produção (só biblioteca padrão, servem também no venv do benchmark).
NARRATION = str(Path(__file__).resolve().parents[4] / "worker" / "narration")
if NARRATION not in sys.path:
    sys.path.append(NARRATION)        # no fim: nada de lá fica na frente dos módulos do benchmark

import normalize_en
import normalize_ptbr

# Spelling variants that are equally correct and must not count as errors.
ALIASES = {
    # Colloquial reductions ("pra", "tá") are how Whisper often writes a
    # correctly spoken "para"/"está"; they are not synthesis errors.
    "pt-BR": {"quatorze": "catorze", "e-mail": "email", "okay": "ok", "tá": "está", "pra": "para"},
    "en": {"okay": "ok", "e-mail": "email"},
}


def scoring_form(text: str, language: str) -> str:
    if language == "pt-BR":
        return normalize_ptbr.normalize(text, for_tts=False)
    if language == "en":
        return normalize_en.normalize(text, for_tts=False)
    raise ValueError(f"Unsupported language: {language}")


# Compounds Whisper may split or join; both spellings are the same speech.
PHRASES = {"en": {"honey bees": "honeybees"}, "pt-BR": {}}


def _collapse_letters(words: list[str]) -> list[str]:
    """Join runs of single letters: Whisper writes a spelled "A I" as "A, I".

    Applied to both sides, so a reference acronym ("ai") and a spelled
    transcript ("a i") compare equal. Runs need two or more letters, which
    keeps ordinary words such as "a" or "e" untouched.
    """
    result, run = [], []
    for word in [*words, ""]:
        if len(word) == 1 and word.isalpha():
            run.append(word)
            continue
        result.extend(["".join(run)] if len(run) > 1 else run)
        run = []
        if word:
            result.append(word)
    return result


def tokens(text: str, language: str) -> list[str]:
    text = unicodedata.normalize("NFC", scoring_form(text, language)).lower()
    text = text.replace("’", "'").replace("‘", "'")
    aliases = ALIASES[language]
    words = []
    for raw in text.split():
        # "p.m." -> "pm", "e-mail" -> alias, "sixty-nine" -> "sixty nine".
        raw = raw.replace(".", "")
        raw = re.sub(r"[^\w'\-]", "", raw).strip("'-")
        if not raw:
            continue
        raw = aliases.get(raw, raw)
        words.extend(part for part in raw.split("-") if part)
    joined = " ".join(aliases.get(word, word) for word in words)
    for phrase, replacement in PHRASES[language].items():
        joined = re.sub(rf"\b{phrase}\b", replacement, joined)
    words = joined.split()
    # Portuguese "a" and "e" are words, and "o i" is not an acronym reading,
    # so letter runs are collapsed only for English.
    return _collapse_letters(words) if language == "en" else words


def edit_counts(reference: list, hypothesis: list) -> dict[str, int]:
    """Levenshtein alignment returning substitutions, deletions and insertions."""
    previous = [(j, 0, 0, j) for j in range(len(hypothesis) + 1)]  # (distance, subs, dels, ins)
    for i in range(1, len(reference) + 1):
        current = [(i, 0, i, 0)]
        for j in range(1, len(hypothesis) + 1):
            if reference[i - 1] == hypothesis[j - 1]:
                current.append(previous[j - 1])
                continue
            substitution, deletion, insertion = previous[j - 1], previous[j], current[j - 1]
            current.append(min(
                (substitution[0] + 1, substitution[1] + 1, substitution[2], substitution[3]),
                (deletion[0] + 1, deletion[1], deletion[2] + 1, deletion[3]),
                (insertion[0] + 1, insertion[1], insertion[2], insertion[3] + 1),
            ))
        previous = current
    distance, substitutions, deletions, insertions = previous[-1]
    return {"distance": distance, "substitutions": substitutions, "deletions": deletions, "insertions": insertions}


def score(reference: str, hypothesis: str, language: str) -> dict:
    reference_words = tokens(reference, language)
    hypothesis_words = tokens(hypothesis, language)
    words = edit_counts(reference_words, hypothesis_words)
    reference_chars = list(" ".join(reference_words))
    chars = edit_counts(reference_chars, list(" ".join(hypothesis_words)))
    return {
        "referenceWords": len(reference_words),
        "wordErrors": words["distance"],
        "substitutions": words["substitutions"],
        "deletions": words["deletions"],
        "insertions": words["insertions"],
        "wer": words["distance"] / max(1, len(reference_words)),
        "referenceChars": len(reference_chars),
        "charErrors": chars["distance"],
        "cer": chars["distance"] / max(1, len(reference_chars)),
    }


def corpus_rates(items: list[dict]) -> dict:
    """Micro-averaged WER/CER over many scored clips (errors / reference size)."""
    words = sum(item["referenceWords"] for item in items)
    chars = sum(item["referenceChars"] for item in items)
    return {
        "clips": len(items),
        "wer": sum(item["wordErrors"] for item in items) / max(1, words),
        "cer": sum(item["charErrors"] for item in items) / max(1, chars),
    }
