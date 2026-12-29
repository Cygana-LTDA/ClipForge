"""The words of a background voice («voz de fundo», audio/analisar/voz_de_fundo.py) that would show in the caption: captions.dropBackground leaves them out."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import speech

BACKGROUND_SLACK = 0.15        # s around a background word where its caption token is looked for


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
