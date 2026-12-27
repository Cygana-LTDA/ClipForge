"""Background voice («voz de fundo»): heard words BACKGROUND_DB or more under the median word level
of their take, measured on the RAW audio of the take.

Cygana react (07/12/2026): the director's «Localização», at -54 dB, went into Sabrina's line.
review.py uses this measure to take those words out of the voice comparison and to warn when the
caption carries one; build.py's words stage uses the same measure for `captions.dropBackground`
(opt-in, 2026-12-10), which leaves them out of the generated caption (captions.js). Pure module
(numpy and adlib only), so both import it without importing each other.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import speech

BACKGROUND_DB = 25.0
BACKGROUND_STEP = 0.01         # envelope step of the word levels
BACKGROUND_MIN_WORDS = 3       # fewer heard words: no median to compare with
BACKGROUND_SLACK = 0.15        # s around a background word where its caption token is looked for


def word_level(env: np.ndarray, step: float, start: float, end: float) -> float | None:
    """Level (dB) of a word: 90th percentile of the envelope over its span (seconds from the start
    of `env`). Whisper spans are loose (the first word starts ~0.3 s early), the p90 keeps the
    voiced part."""
    i0 = max(0, int(start / step))
    i1 = min(len(env), max(i0 + 1, int(np.ceil(end / step))))
    seg = env[i0:i1]
    return float(np.percentile(seg, 90)) if len(seg) else None


def background_flags(levels: list, below: float = BACKGROUND_DB, min_words: int = BACKGROUND_MIN_WORDS):
    """(median level, [True for each word at least `below` dB under it]). None levels never count."""
    valid = [x for x in levels if x is not None]
    if len(valid) < min_words:
        return None, [False] * len(levels)
    med = float(np.median(valid))
    return med, [x is not None and x <= med - below for x in levels]


def word_levels(a: np.ndarray, sr: int, words: list[dict], offset: float = 0.0) -> list:
    """Level of every word of `words` in the audio `a` (word times minus `offset` = seconds from
    the start of `a`)."""
    env = speech.envelope(a, sr, BACKGROUND_STEP)
    return [word_level(env, BACKGROUND_STEP, w["start"] - offset, w["end"] - offset) for w in words]


def caption_drops(aligned: list[dict], heard: list[dict], flags: list[bool], offset: float = 0.0,
                  slack: float = BACKGROUND_SLACK) -> list[int]:
    """Indices of the caption tokens (`aligned`, the take text aligned to the heard words; times
    minus `offset` are take-relative like `heard`) that spell a flagged heard word (speech.norm)
    and fall within `slack` s of it: the other person's word in the take text."""
    out: list[int] = []
    for i, f in enumerate(flags):
        if not f:
            continue
        h = heard[i]
        n = speech.norm(h["text"])
        if not n:
            continue
        for j, w in enumerate(aligned):
            if j in out or speech.norm(w["text"]) != n:
                continue
            if w["start"] - offset <= h["end"] + slack and w["end"] - offset >= h["start"] - slack:
                out.append(j)
                break
    return sorted(out)
