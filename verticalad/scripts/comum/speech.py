"""The sound of a recording and what is said in it: reading and measuring the sound, Whisper, and the verified text of a take on
the times Whisper heard.

Only numpy, faster-whisper (from the ClipForge .venv) and FFmpeg on PATH are required.
"""
from __future__ import annotations

import difflib
import re
import wave
from pathlib import Path

import numpy as np

import media_tools

SR = 16000          # analysis sample rate
HOTWORDS_DEFAULT = ""


def wav_command(src: str, out: Path, start: float | None, dur: float | None, sr: int) -> list[str]:
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if start is not None:
        cmd += ["-ss", f"{start:.4f}"]
    cmd += ["-i", src]
    if dur is not None:
        cmd += ["-t", f"{dur:.4f}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(out)]
    return cmd


def extract_wav(src: str, out: Path, start: float | None = None, dur: float | None = None, sr: int = SR) -> Path:
    media_tools.run(wav_command(src, out, start, dur, sr))
    return out


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        return a.reshape(-1, w.getnchannels()).mean(1), w.getframerate()


SILENT_PEAK_DB = -70.0          # a take whose loudest sample stays under this has no sound: a muted microphone or
                               # a picture-only file (16-bit silence with dither peaks near -90 dB)


def peak_db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.abs(x).max() + 1e-9)) if len(x) else -180.0


def db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)) if len(x) else -99.0


def envelope(a: np.ndarray, sr: int, step: float = 0.01) -> np.ndarray:
    n = int(sr * step)
    return np.array([db(a[i:i + n]) for i in range(0, len(a) - n, n)])


def speech_edges(a: np.ndarray, sr: int, thr: float = -38.0, step: float = 0.01) -> tuple[float | None, float | None]:
    """First onset and last offset (seconds) where the 10 ms envelope crosses thr.
    Whisper starts the first word early and stretches the last one; these edges correct both."""
    e = envelope(a, sr, step)
    on = np.nonzero(e > thr)[0]
    if not len(on):
        return None, None
    return on[0] * step, (on[-1] + 1) * step


def speech_regions(a: np.ndarray, sr: int, thr: float = -42.0, gap: float = 0.4, min_len: float = 0.3):
    e = envelope(a, sr, 0.1)
    on = e > thr
    regs, i = [], 0
    g = int(gap / 0.1)
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and (on[j] or on[j:j + g].any()):
                j += 1
            if (j - i) * 0.1 >= min_len:
                seg = e[i:j]
                regs.append({"start": round(i * 0.1, 2), "end": round(j * 0.1, 2), "p85": round(float(np.percentile(seg, 85)), 1)})
            i = j
        else:
            i += 1
    return regs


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


def word_levels(words: list[dict], a: np.ndarray, sr: int, offset: float = 0.0) -> None:
    for w in words:
        w["db"] = round(db(a[int((w["start"] - offset) * sr):int((w["end"] - offset) * sr)]), 1)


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
