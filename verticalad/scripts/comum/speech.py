"""What is said in a recording: Whisper, and the verified text of a take on the times Whisper heard. Reading and measuring the sound is of audio/.

Only numpy and faster-whisper (from the ClipForge .venv) are required.
"""
from __future__ import annotations

import difflib
import re

import numpy as np

_model = None


def whisper():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel("medium", device="cpu", compute_type="int8")
    return _model


def transcribe(audio: np.ndarray, hotwords: str = "", language: str = "pt") -> list[dict]:
    """faster-whisper medium WITHOUT VAD. The ClipForge worker uses vad_filter=True, which dropped
    most of the presenter's lines in the IRISAC take while keeping the off-camera dictation."""
    segs, _ = whisper().transcribe(audio, language=language, vad_filter=False, word_timestamps=True, beam_size=5,
                                   condition_on_previous_text=False, hotwords=hotwords or None, temperature=0)
    words = []
    for s in segs:
        for w in s.words or []:
            words.append({"text": w.word.strip(), "start": float(w.start), "end": float(w.end), "p": float(w.probability)})
    return words


def words_came_ready() -> None:
    """For the end of the work that transcribes: when the cache had every word and the model never opened, the machine
    queue must not learn from it that Whisper takes little memory (docs/index.html#reserva-de-memoria)."""
    if _model is None:
        import adpaths  # noqa: F401  (scheduler/ on sys.path)
        from scheduler import note_reused
        note_reused()


def norm(s: str) -> str:
    return re.sub(r"[^\w]", "", s.lower())


def fold(s: str) -> str:
    """norm() without accents: only for suggestions, anchors still match accents exactly
    ("e" and "é" are different words, so folding them would shift `#n` occurrences)."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", norm(s)) if unicodedata.category(c) != "Mn")


def parse_marked_text(text: str):
    """'Fora do *horário,|o *IRISAC' -> tokens with keyword flags and caption group breaks."""
    toks = []
    for gi, group in enumerate(text.split("|")):
        for raw in group.split():
            kw = raw.startswith("*")
            toks.append({"text": raw.lstrip("*"), "kw": kw, "group": gi})
    return toks


def align_text(whisper_words: list[dict], tokens: list[dict]) -> list[dict]:
    """Map the verified take text onto Whisper timings. The text is the authority for spelling
    (IRISAC, 'a próxima pergunta'); Whisper only provides times. Unmatched tokens get times
    interpolated inside the replaced span."""
    a = [norm(w["text"]) for w in whisper_words]
    b = [norm(t["text"]) for t in tokens]
    out = [None] * len(tokens)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(j2 - j1):
                w = whisper_words[i1 + k]
                out[j1 + k] = (w["start"], w["end"])
        elif op in ("replace", "insert"):
            if i2 > i1:
                s, e = whisper_words[i1]["start"], whisper_words[i2 - 1]["end"]
            else:
                s = whisper_words[i1 - 1]["end"] if i1 > 0 else (whisper_words[0]["start"] if whisper_words else 0.0)
                e = whisper_words[i1]["start"] if i1 < len(whisper_words) else s + 0.3 * (j2 - j1)
            n = j2 - j1
            for k in range(n):
                out[j1 + k] = (s + (e - s) * k / n, s + (e - s) * (k + 1) / n)
    return [{**tokens[i], "start": out[i][0], "end": out[i][1]} for i in range(len(tokens))]
