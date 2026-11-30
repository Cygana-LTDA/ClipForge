"""Shared helpers for the clipforge-vertical-ad scripts.

Only numpy, faster-whisper (from the ClipForge .venv) and FFmpeg/ffprobe on PATH are required.
Process output (FFmpeg, ffprobe, Whisper) is treated as untrusted: every value used for timing is
checked before it drives a cut.
"""
from __future__ import annotations

import difflib
import json
import re
import subprocess
import sys
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

SKILL_DIR = Path(__file__).resolve().parents[1]
SR = 16000          # analysis sample rate
HOTWORDS_DEFAULT = ""

# Colour presets applied after the HDR->SDR conversion. "lotus-dark" is the approved IRISAC 003
# look: dark, contrasty, warm skin, vignette (closer to the reference ad than a neutral grade).
GRADES = {
    "lotus-dark": "eq=contrast=1.12:saturation=1.12:gamma=0.92:brightness=-0.02,"
                  "colorbalance=rs=-0.04:gs=0.0:bs=0.05:rm=0.03:gm=-0.01:bm=-0.03:rh=0.04:bh=-0.03,"
                  "curves=all='0/0 0.25/0.20 0.6/0.6 1/0.97',vignette=PI/4.2",
    "neutral": "eq=contrast=1.05:saturation=1.05",
}
# iPhone HLG/Dolby Vision footage looks flat and grey if decoded as SDR; hable at npl=100 gave the
# most natural skin in the IRISAC pilot.
TONEMAP_HDR = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
               "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode != 0:
        raise RuntimeError(f"command failed ({r.returncode}): {' '.join(cmd[:6])} ...\n{r.stderr[-2000:]}")
    return r


def ffprobe_json(path: str) -> dict:
    return json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]).stdout)


def is_hdr(path: str) -> bool:
    for s in ffprobe_json(path).get("streams", []):
        if s.get("codec_type") == "video" and s.get("color_transfer") in ("arib-std-b67", "smpte2084"):
            return True
    return False


def extract_wav(src: str, out: Path, start: float | None = None, dur: float | None = None, sr: int = SR) -> Path:
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if start is not None:
        cmd += ["-ss", f"{start:.4f}"]
    cmd += ["-i", src]
    if dur is not None:
        cmd += ["-t", f"{dur:.4f}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(out)]
    run(cmd)
    return out


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        return a.reshape(-1, w.getnchannels()).mean(1), w.getframerate()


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


def word_levels(words: list[dict], a: np.ndarray, sr: int, offset: float = 0.0) -> None:
    for w in words:
        w["db"] = round(db(a[int((w["start"] - offset) * sr):int((w["end"] - offset) * sr)]), 1)


def two_cluster_threshold(values: list[float]) -> float:
    """Midpoint between two 1-D k-means centres: separates the lavalier voice from far voices."""
    v = np.array([x for x in values if x > -90])
    if len(v) < 4:
        return -27.0
    lo, hi = np.percentile(v, 20), np.percentile(v, 80)
    for _ in range(50):
        m = (lo + hi) / 2
        a, b = v[v < m], v[v >= m]
        if not len(a) or not len(b):
            break
        lo, hi = a.mean(), b.mean()
    return float((lo + hi) / 2)


# ---------------------------------------------------------------- edit.json

@dataclass
class Take:
    id: str
    start: float
    end: float
    zoom: float
    text: str
    frames: int = 0
    out: float = 0.0
    out_end: float = 0.0
    words: list = field(default_factory=list)   # [{text, start, end}] in OUTPUT time


@dataclass
class Edit:
    path: Path
    data: dict
    takes: list[Take]
    fps: int
    intro: float
    lead: float
    intro_frames: int
    end_frames: int
    end_card: float
    total: float
    total_frames: int

    def rel(self, p: str) -> Path:
        q = Path(p)
        return q if q.is_absolute() else (self.path.parent / q)

    def take(self, tid: str) -> Take:
        for k in self.takes:
            if k.id == tid:
                return k
        raise KeyError(f"unknown take {tid}")


def load_edit(path: str | Path) -> Edit:
    path = Path(path).resolve()
    d = json.loads(path.read_text(encoding="utf-8"))
    if d.get("schema") != "clipforge.vertical-ad-edit" or d.get("version") != 1:
        raise ValueError("edit.json must declare schema 'clipforge.vertical-ad-edit' version 1")
    fps = int(d.get("fps", 30))
    intro = float(d["intro"]["seconds"])
    lead = float(d["intro"].get("videoLead", 0.0))
    takes = []
    for t in d["takes"]:
        k = Take(t["id"], float(t["start"]), float(t["end"]), float(t.get("zoom", 1.0)), t.get("text", ""))
        if k.end <= k.start:
            raise ValueError(f"take {k.id}: end must be after start")
        # frame-exact durations keep audio and video aligned after concatenation
        k.frames = int(round((k.end - k.start) * fps))
        k.end = k.start + k.frames / fps
        takes.append(k)
    intro_frames = int(round(intro * fps))
    t = intro_frames / fps
    for k in takes:
        k.out = t
        t += k.frames / fps
        k.out_end = t
    end_frames = int(round(float(d["endCard"]["seconds"]) * fps))
    end_card = t
    total_frames = intro_frames + sum(k.frames for k in takes) + end_frames
    return Edit(path, d, takes, fps, intro_frames / fps, lead, intro_frames, end_frames, end_card, total_frames / fps, total_frames)


def norm(s: str) -> str:
    return re.sub(r"[^\w]", "", s.lower())


def resolve(ed: Edit, spec) -> float:
    """Anchor grammar: number | 'R1' (take start) | 'R1:recado' | 'R1:o#2' (nth match) |
    'R1@2' (word index) | 'end' (end-card start) | 'total'; optional '+0.1' / '-0.3' suffix."""
    if isinstance(spec, (int, float)):
        return float(spec)
    m = re.match(r"^(.*?)([+\-]\d+(?:\.\d+)?)?$", spec.replace(" ", ""))
    base, off = m.group(1), float(m.group(2) or 0)
    if base == "end":
        v = ed.end_card
    elif base == "total":
        v = ed.total
    elif "@" in base:
        tid, i = base.split("@")
        v = ed.take(tid).words[int(i)]["start"]
    elif ":" in base:
        tid, w = base.split(":", 1)
        nth = 1
        if "#" in w:
            w, n = w.split("#")
            nth = int(n)
        hits = [x for x in ed.take(tid).words if norm(x["text"]) == norm(w)]
        if len(hits) < nth:
            raise KeyError(f"anchor {spec}: word not found in take {tid}")
        v = hits[nth - 1]["start"]
    else:
        v = ed.take(base).out
    return v + off


# ---------------------------------------------------------------- text alignment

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


def write_js(path: Path, name: str, obj) -> None:
    path.write_text(f"window.{name} = {json.dumps(obj, ensure_ascii=False, indent=1)};\n", encoding="utf-8")


def log(*a):
    print(*a, flush=True)
    sys.stdout.flush()
