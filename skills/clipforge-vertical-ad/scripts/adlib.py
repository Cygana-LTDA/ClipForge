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


def _rate(v) -> float:
    try:
        n, d = str(v).split("/")
        return float(n) / float(d) if float(d) else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


def probe_source(path: str) -> dict:
    """Decoded geometry and timing of a raw take, as FFmpeg will decode it for the base plate.

    width/height have the display rotation applied (an iPhone take coded 1920x1080 with a -90
    degree display matrix decodes as 1080x1920, since FFmpeg autorotates). videoStart/audioStart
    are the stream start_time values: a raw camera file starts both at 0, while a `-c copy` concat
    can start the video later (the Pixel concat started at 0.0433 s), which is why v1 edits on a
    concatenated source had to shift every take time. ffprobe output is untrusted: a missing or
    non-positive size is an error, not a default."""
    info = ffprobe_json(path)
    for s in info.get("streams", []):
        if s.get("codec_type") != "video":
            continue
        w, h = int(s.get("width") or 0), int(s.get("height") or 0)
        if w <= 0 or h <= 0:
            raise ValueError(f"{path}: video stream without a valid size")
        rot = 0
        for sd in s.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = int(round(float(sd["rotation"])))
        if rot == 0 and "rotate" in (s.get("tags") or {}):
            rot = int(s["tags"]["rotate"])
        if abs(rot) % 180 == 90:
            w, h = h, w
        audio = next((a for a in info.get("streams", []) if a.get("codec_type") == "audio"), None)
        return {"width": w, "height": h, "rotation": rot, "fps": _rate(s.get("avg_frame_rate")) or _rate(s.get("r_frame_rate")),
                "hdr": s.get("color_transfer") in ("arib-std-b67", "smpte2084"),
                "videoStart": float(s.get("start_time") or 0.0),
                "audioStart": float(audio.get("start_time") or 0.0) if audio else None}
    raise ValueError(f"{path}: no video stream")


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

EDIT_SCHEMA = "clipforge.vertical-ad-edit"
EDIT_VERSIONS = (1, 2)
# A v1 edit has one top-level `source`; it is exposed as this source id so callers (build.py, the
# app, migrate_edit.py) handle v1 and v2 the same way. ed.data is left untouched (data["source"]).
MAIN_SOURCE_ID = "main"
# Source and take ids (contract v2, same regex as ClipForge.Core VerticalAdNames.IsIdentifier).
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
TONEMAPS = ("auto", "on", "off")
# Defaults of the base plate when `frame` omits a field. They predate v2 (build.py v1 used
# fr.get("scale", 1.2) etc.) and are documented behaviour, not a repair.
FRAME_DEFAULTS = {"scale": 1.2, "cropX": 0, "cropY": 220, "face": [648, 690]}
FRAME_KEYS = tuple(FRAME_DEFAULTS)


@dataclass
class Source:
    """One raw media file of the edit. `file` is the text of the edit.json (relative to its folder),
    `path` the resolved path, `tonemap` the effective value (its own in v2, else the top-level one)."""
    id: str
    file: str
    path: Path
    tonemap: str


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
    # v2 (filled for v1 too, from the single source and the global frame):
    source: str = MAIN_SOURCE_ID                 # source id; start/end are seconds of THAT file
    source_path: Path | None = None              # resolved raw file of this take
    tonemap: str = "auto"                        # effective tonemap of the take's source
    frame: dict = field(default_factory=dict)    # effective frame: defaults < global frame < take frame
    frame_override: dict | None = None           # takes[].frame as written (v2), None when absent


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
    version: int = 1
    sources: dict = field(default_factory=dict)  # id -> Source (v1: {"main": ...})

    def rel(self, p: str) -> Path:
        q = Path(p)
        return q if q.is_absolute() else (self.path.parent / q)

    def take(self, tid: str) -> Take:
        for k in self.takes:
            if k.id == tid:
                return k
        raise KeyError(f"unknown take {tid}")

    def source_of(self, k: Take) -> Source:
        return self.sources[k.source]


HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def validate_optional_fields(d: dict) -> None:
    """Types of the optional additive fields (contract clipforge.vertical-ad-edit, accepted in v1
    and v2): `colors` and `overlay.html` / `overlay.css`. Edits without them load exactly as before.
    Invalid values are rejected, never repaired. Whether a colour key exists in the brand kit and
    whether the scene files exist is checked by build.py's overlay stage, which reads the kit."""
    if "colors" in d:
        c = d["colors"]
        if not isinstance(c, dict):
            raise ValueError("edit.json colors must be an object {\"<brand colour key>\": \"#RRGGBB\"}")
        for k, v in c.items():
            if not isinstance(v, str) or not HEX_COLOR.match(v):
                raise ValueError(f"edit.json colors.{k} must be a \"#RRGGBB\" string, got {v!r}")
    ov = d.get("overlay")
    if ov is not None and not isinstance(ov, dict):
        raise ValueError("edit.json overlay must be an object")
    for key in ("html", "css"):
        if ov and key in ov and (not isinstance(ov[key], str) or not ov[key].strip()):
            raise ValueError(f"edit.json overlay.{key} must be a non-empty path relative to edit.json")


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate_frame(fr, where: str) -> dict:
    """Type check of a v2 `frame` object (global or per take). Every field is optional; a per-take
    frame replaces only the fields it names. Unknown keys are errors: a typo such as `cropx` would
    otherwise be ignored and the take rendered with the inherited crop."""
    if not isinstance(fr, dict):
        raise ValueError(f"{where} must be an object {{scale, cropX, cropY, face}}")
    unknown = sorted(set(fr) - set(FRAME_KEYS))
    if unknown:
        raise ValueError(f"{where}: unknown field(s) {', '.join(unknown)}; allowed: {', '.join(FRAME_KEYS)}")
    if "scale" in fr and not (_is_number(fr["scale"]) and fr["scale"] > 0):
        raise ValueError(f"{where}.scale must be a number > 0, got {fr['scale']!r}")
    for key in ("cropX", "cropY"):
        # crop offsets are whole pixels: a fraction would be truncated by crop=, so it is rejected
        if key in fr and not (_is_number(fr[key]) and float(fr[key]).is_integer() and fr[key] >= 0):
            raise ValueError(f"{where}.{key} must be a whole number of pixels >= 0, got {fr[key]!r}")
    if "face" in fr:
        f = fr["face"]
        if not (isinstance(f, list) and len(f) == 2 and all(_is_number(x) and x >= 0 for x in f)):
            raise ValueError(f"{where}.face must be [x, y] in the 1080x1920 output frame, got {f!r}")
    return fr


def _json_pairs(dups: dict):
    """object_pairs_hook that keeps the last value like json.loads, but remembers which objects
    had repeated keys (`sources` ids are JSON keys, and a repeated one would silently drop a source)."""
    def hook(pairs):
        obj, seen = {}, set()
        for k, v in pairs:
            if k in seen:
                dups.setdefault(id(obj), []).append(k)
            seen.add(k)
            obj[k] = v
        return obj
    return hook


def _load_sources(d: dict, ed_dir: Path, dups: dict) -> dict:
    """v2 `sources`: {"<id>": {"file": "...", "tonemap": "auto|on|off"?}}. Validated, never repaired.
    File existence is not checked here (the app lists missing files; the build stages fail on use)."""
    if "source" in d:
        raise ValueError("edit.json v2 must not have a top-level `source`; declare every raw file in `sources`")
    srcs = d.get("sources")
    if not isinstance(srcs, dict) or not srcs:
        raise ValueError("edit.json v2 needs `sources`: an object {\"<id>\": {\"file\": \"...\"}} with at least one source")
    if id(srcs) in dups:
        raise ValueError(f"edit.json sources: duplicate id(s) {', '.join(sorted(set(dups[id(srcs)])))}")
    top_tonemap = d.get("tonemap", "auto")
    out = {}
    for sid, s in srcs.items():
        if not ID_RE.match(sid):
            raise ValueError(f"edit.json sources: invalid id {sid!r}; ids must match {ID_RE.pattern}")
        if not isinstance(s, dict):
            raise ValueError(f"edit.json sources.{sid} must be an object {{\"file\": \"...\"}}")
        unknown = sorted(set(s) - {"file", "tonemap"})
        if unknown:
            raise ValueError(f"edit.json sources.{sid}: unknown field(s) {', '.join(unknown)}")
        f = s.get("file")
        if not isinstance(f, str) or not f.strip():
            raise ValueError(f"edit.json sources.{sid}.file must be a non-empty path relative to edit.json")
        tm = s.get("tonemap", top_tonemap)
        if tm not in TONEMAPS:
            raise ValueError(f"edit.json sources.{sid}.tonemap must be one of {', '.join(TONEMAPS)}, got {tm!r}")
        q = Path(f)
        out[sid] = Source(sid, f, q if q.is_absolute() else ed_dir / q, tm)
    return out


def load_edit(path: str | Path) -> Edit:
    """Read and validate clipforge.vertical-ad-edit v1 or v2 (references/edit-json.md).

    v1 is read as it always was (one top-level `source`, one global `frame`); it is exposed as a
    single source `main` so callers can use Take.source_path / Take.frame for both versions. v2
    names a source per take and may override the global frame field by field per take."""
    path = Path(path).resolve()
    dups: dict = {}
    d = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_json_pairs(dups))
    if not isinstance(d, dict) or d.get("schema") != EDIT_SCHEMA:
        raise ValueError(f"edit.json must declare schema '{EDIT_SCHEMA}'")
    version = d.get("version")
    if isinstance(version, bool) or version not in EDIT_VERSIONS:
        raise ValueError(f"edit.json: unsupported version {version!r} of {EDIT_SCHEMA} (this Skill reads 1 and 2)")
    validate_optional_fields(d)
    if not isinstance(d.get("takes"), list) or not d["takes"]:
        raise ValueError("edit.json takes must be a non-empty list")
    if version == 1:
        # Multi-source fields in a v1 file would be ignored by the v1 render (single source, global
        # frame), so they are errors instead of silent no-ops. Same rule as ClipForge.Core.
        if "sources" in d:
            raise ValueError("edit.json: `sources` requires version 2 (v1 has one top-level `source`); run migrate_edit.py")
        for t in d["takes"]:
            for key in ("source", "frame"):
                if isinstance(t, dict) and key in t:
                    raise ValueError(f"take {t.get('id')}: takes[].{key} requires version 2; run migrate_edit.py")
        # v1 never required `source` at load time (review/music only read timing); the stages that
        # cut media fail with a clear error when it is missing (Take.source_path is None).
        sources = {}
        if isinstance(d.get("source"), str) and d["source"].strip():
            q = Path(d["source"])
            sources[MAIN_SOURCE_ID] = Source(MAIN_SOURCE_ID, d["source"], q if q.is_absolute() else path.parent / q,
                                             d.get("tonemap", "auto"))
        global_frame = d.get("frame") or {}
    else:
        sources = _load_sources(d, path.parent, dups)
        global_frame = validate_frame(d.get("frame", {}), "edit.json frame")
    fps = int(d.get("fps", 30))
    intro = float(d["intro"]["seconds"])
    lead = float(d["intro"].get("videoLead", 0.0))
    takes = []
    seen_ids = set()
    for t in d["takes"]:
        if not isinstance(t, dict):
            raise ValueError("edit.json takes[] entries must be objects")
        tid = t.get("id")
        if version == 2 and (not isinstance(tid, str) or not ID_RE.match(tid)):
            raise ValueError(f"take id {tid!r} is invalid; ids must match {ID_RE.pattern}")
        if tid in seen_ids:
            raise ValueError(f"take id {tid!r} is duplicated; anchors such as '{tid}:word' would be ambiguous")
        seen_ids.add(tid)
        k = Take(t["id"], float(t["start"]), float(t["end"]), float(t.get("zoom", 1.0)), t.get("text", ""))
        if k.end <= k.start:
            raise ValueError(f"take {k.id}: end must be after start")
        if version == 2:
            sid = t.get("source")
            if not isinstance(sid, str) or not sid:
                raise ValueError(f"take {k.id}: `source` is required in v2 (one of {', '.join(sources)})")
            if sid not in sources:
                raise ValueError(f"take {k.id}: source {sid!r} is not declared in `sources` ({', '.join(sources)})")
            k.source = sid
            if "frame" in t:
                k.frame_override = validate_frame(t["frame"], f"take {k.id} frame")
        if k.source in sources:
            k.source_path = sources[k.source].path
            k.tonemap = sources[k.source].tonemap
        k.frame = {**FRAME_DEFAULTS, **global_frame, **(k.frame_override or {})}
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
    return Edit(path, d, takes, fps, intro_frames / fps, lead, intro_frames, end_frames, end_card, total_frames / fps, total_frames,
                version, sources)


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
