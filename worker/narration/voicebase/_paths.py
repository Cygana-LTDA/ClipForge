"""Acesso aos módulos irmãos do motor de narração.

`worker/narration` é uma pasta de scripts (o motor roda como `python narrate.py`, com os vizinhos no
sys.path), não um pacote. O voicebase só importa deles: quem muda o áudio das narrações são eles.
"""
from __future__ import annotations

import sys
from pathlib import Path

NARRATION = Path(__file__).resolve().parents[1]
REPO = NARRATION.parents[1]
VOICES = REPO / "voices" / "pt-BR"

if str(NARRATION) not in sys.path:
    sys.path.append(str(NARRATION))

import audio_post  # noqa: E402
import normalize_ptbr  # noqa: E402

__all__ = ["NARRATION", "REPO", "VOICES", "audio_post", "normalize_ptbr"]
