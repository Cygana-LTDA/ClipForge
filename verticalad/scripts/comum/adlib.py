"""Shared helpers for the vertical ad scripts.

Only numpy, faster-whisper (from the ClipForge .venv) and FFmpeg/ffprobe on PATH are required.
Process output (FFmpeg, ffprobe, Whisper) is treated as untrusted: every value used for timing is
checked before it drives a cut.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import capstyle

MODULE_DIR = Path(__file__).resolve().parents[2]      # verticalad/: renderer/, template/, covers/
# The brand kits are content of the Skill. The one place that names their folder (covers/cover.js has the same
# path in Node; tests/recorte/test_cover.py compares the two).
BRANDS_DIR = MODULE_DIR.parent / "skills" / "clipforge-vertical-ad" / "brands"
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
# `grade` may also be an object {"preset", ...adjustments} (references/edit-json.md). Each
# adjustment is (min, max, neutral); a neutral or absent value adds no filter, so
# {"preset": "lotus-dark"} renders the same filter string as "lotus-dark".
GRADE_ADJUST = {
    "exposure": (-2.0, 2.0, 0.0),        # EV stops, `exposure` filter (linear light)
    "temperature": (-100.0, 100.0, 0.0),  # + warmer / - cooler, `colortemperature` (6500 K - 30 K per step)
    "tint": (-100.0, 100.0, 0.0),        # + magenta / - green: green channel gain 1 - 0.1 * tint/100
    "contrast": (0.5, 2.0, 1.0),          # `eq=contrast` multiplier
    "saturation": (0.0, 2.0, 1.0),        # `eq=saturation` multiplier
    "vignette": (0.0, 1.0, 0.0),          # extra `vignette`, angle = v * PI/3 (0.75 ~ the lotus-dark one)
}
GRADE_KEYS = ("preset",) + tuple(GRADE_ADJUST)
# A starting point of the video's own (2026-12-25): `preset` as an object, or "kit:<name>" for one written in `grades` of the
# brand's brand.json. It takes the adjustments above plus what "lotus-dark" is made of, and starts from the image as it is.
# brightness, contrast and saturation are the ones of the Edição area, with its ranges (SequenceFinishing.Video in Core).
GRADE_START = {**GRADE_ADJUST, "brightness": (-0.5, 0.5, 0.0), "gamma": (0.1, 10.0, 1.0)}
GRADE_BALANCE = {"shadows": "s", "midtones": "m", "highlights": "h"}     # [red, green, blue], each -1 to 1 (`colorbalance`)
GRADE_START_KEYS = (*GRADE_START, *GRADE_BALANCE, "curve")
GRADE_CURVE_MAX = 16
GRADE_KIT = "kit:"
# iPhone HLG/Dolby Vision footage looks flat and grey if decoded as SDR; hable at npl=100 gave the
# most natural skin in the IRISAC pilot.
TONEMAP_HDR = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
               "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")


def to_sdr(hdr: bool, convert: str = "") -> list[str]:
    """The filters that turn a recording into ordinary colour: the conversion of the ad's grade (adcolor.py) or the tone mapping of
    always, never one over the other."""
    return [convert] if convert else [TONEMAP_HDR] if hdr else []


def ff_value(value: str) -> str:
    """An option value for a filtergraph given as one argv (no shell): escaped for the option
    parser (\\ ' :) and then for the graph parser (\\ ' [ ] , ;), so a Windows path such as
    C:/Users/.../Exo2-VF.ttf keeps its drive colon and survives spaces and apostrophes."""
    v = value.replace("\\", "/")
    v = re.sub(r"([\\':])", r"\\\1", v)
    return re.sub(r"([\\'\[\],;])", r"\\\1", v)


def vignette_filter(v: float) -> str:
    return f"vignette=angle={v * 3.141592653589793 / 3:.4f}"


def validate_grade_start(p, where: str) -> None:
    if not isinstance(p, dict):
        raise ValueError(f"{where} must be an object {{{', '.join(GRADE_START_KEYS)}}}")
    unknown = sorted(set(p) - set(GRADE_START_KEYS))
    if unknown:
        raise ValueError(f"{where}: unknown field(s) {', '.join(unknown)}; allowed: {', '.join(GRADE_START_KEYS)}")
    for key, (lo, hi, _) in GRADE_START.items():
        if key in p and not (_is_number(p[key]) and lo <= p[key] <= hi):
            raise ValueError(f"{where}.{key} must be {lo:g} to {hi:g}, got {p[key]!r}")
    for key in GRADE_BALANCE:
        v = p.get(key, [0, 0, 0])
        if not isinstance(v, list) or len(v) != 3 or not all(_is_number(x) and -1 <= x <= 1 for x in v):
            raise ValueError(f"{where}.{key} must be [red, green, blue], each -1 to 1, got {v!r}")
    c = p.get("curve", [[0, 0], [1, 1]])
    if (not isinstance(c, list) or not 2 <= len(c) <= GRADE_CURVE_MAX
            or not all(isinstance(q, list) and len(q) == 2 and all(_is_number(x) and 0 <= x <= 1 for x in q) for q in c)
            or any(b[0] <= a[0] for a, b in zip(c, c[1:]))):
        raise ValueError(f"{where}.curve must be 2 to {GRADE_CURVE_MAX} points [input, output] from 0 to 1, in order of input, got {c!r}")


def kit_grade(name: str, brand) -> dict:
    """The starting point "kit:<name>" names, from `grades` of the brand kit."""
    known = {}
    if isinstance(brand, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", brand):
        try:
            known = json.loads((BRANDS_DIR / brand / "brand.json").read_text(encoding="utf-8")).get("grades") or {}
        except OSError:
            raise ValueError(f"edit.json grade.preset {GRADE_KIT}{name}: the brand kit {brand!r} was not found") from None
    if name not in known:
        raise ValueError(f"edit.json grade.preset {GRADE_KIT}{name}: the kit {brand!r} has no such grade; it has {', '.join(known) or 'none'}")
    validate_grade_start(known[name], f"brand.json grades.{name}")
    return known[name]


def grade_start_parts(p: dict) -> list[str]:
    """FFmpeg filters of an own starting point, in one fixed order: light, white balance, tone and colour, balance of
    each range, curve, vignette. What is neutral adds no filter."""
    def asked(*keys):
        return {k: float(p[k]) for k in keys if k in p and abs(p[k] - GRADE_START[k][2]) > 1e-9}

    parts = []
    if (v := asked("exposure")):
        parts.append(f"exposure=exposure={v['exposure']:g}")
    if (v := asked("temperature")):
        parts.append(f"colortemperature=temperature={6500 - 30 * v['temperature']:g}")
    if (v := asked("tint")):
        parts.append(f"colorchannelmixer=gg={1 - 0.1 * v['tint'] / 100:.4f}")
    if (v := asked("contrast", "saturation", "gamma", "brightness")):
        parts.append("eq=" + ":".join(f"{k}={x:g}" for k, x in v.items()))
    if (v := [f"{c}{end}={x:g}" for key, end in GRADE_BALANCE.items() for c, x in zip("rgb", p.get(key, ())) if x]):
        parts.append("colorbalance=" + ":".join(v))
    if "curve" in p:
        parts.append("curves=all='" + " ".join(f"{x:g}/{y:g}" for x, y in p["curve"]) + "'")
    if (v := asked("vignette")):
        parts.append(vignette_filter(v["vignette"]))
    return parts


# `grade` may also be a whole `clipforge.grade`, the adjustment of the Edição (docs/index.html#cor-anuncio), with the ad's own vignette
# beside it. Here only its shape is checked: the layers belong to the Core, which adcolor.py asks before anything is rendered.
COLOR_DOCUMENT_KEYS = ("version", "mathVersion", "layers")
# Also part of a clipforge.grade, and no table of colours holds them: the ad takes them only switched off.
COLOR_DOCUMENT_EFFECTS = {"halation": "halo (halation)", "grain": "grão de filme (grain)"}
COLOR_DOCUMENT_INSTEAD = {"preset": "o ponto de partida vira camadas adjust", "exposure": "exposure de uma camada adjust",
                          "temperature": "temperature de uma camada adjust", "tint": "tint de uma camada adjust",
                          "contrast": "contrast de uma camada adjust", "saturation": "saturation de uma camada adjust"}


def is_color_document(g) -> bool:
    return isinstance(g, dict) and any(k in g for k in COLOR_DOCUMENT_KEYS)


def validate_color_document(g: dict) -> None:
    mixed = [k for k in COLOR_DOCUMENT_INSTEAD if k in g]
    if mixed:
        raise ValueError("edit.json grade mistura os campos do anúncio com um clipforge.grade; deixe um dos dois. No clipforge.grade: "
                         + "; ".join(f"{k} → {COLOR_DOCUMENT_INSTEAD[k]}" for k in mixed))
    unknown = sorted(set(g) - {*COLOR_DOCUMENT_KEYS, *COLOR_DOCUMENT_EFFECTS, "vignette"})
    if unknown:
        raise ValueError(f"edit.json grade: unknown field(s) {', '.join(unknown)}; a clipforge.grade has {', '.join(COLOR_DOCUMENT_KEYS)}, "
                         "and the ad adds vignette")
    for key in COLOR_DOCUMENT_EFFECTS:
        if g.get(key) is not None and not isinstance(g[key], dict):
            raise ValueError(f"edit.json grade.{key} must be an object, got {g[key]!r}")
    on = [name for key, name in COLOR_DOCUMENT_EFFECTS.items() if g.get(key) is not None and g[key].get("enabled", True) is not False]
    if on:
        raise ValueError(f"edit.json grade: o anúncio vertical ainda não desenha {' nem '.join(on)}. Tire do grade ou desligue com \"enabled\": false.")
    for key in ("version", "mathVersion"):
        if not isinstance(g.get(key), int) or isinstance(g[key], bool):
            raise ValueError(f"edit.json grade.{key} must be a whole number, got {g.get(key)!r}")
    if not isinstance(g.get("layers"), list) or not all(isinstance(layer, dict) for layer in g["layers"]):
        raise ValueError("edit.json grade.layers must be a list of layers")
    # A mask needs a picture of its own, and the ad draws tables of colours only. A layer that is off draws nothing and passes.
    masked = next((layer for layer in g["layers"] if layer.get("mask") is not None and layer.get("enabled", True) is not False), None)
    if masked is not None:
        raise ValueError(f"edit.json grade: o anúncio vertical ainda não desenha máscara (mask), e a camada {masked.get('name') or masked.get('id')} tem uma. "
                         "Tire a máscara ou desligue a camada com \"enabled\": false.")
    if "vignette" in g and not (_is_number(g["vignette"]) and 0 <= g["vignette"] <= 1):
        raise ValueError(f"edit.json grade.vignette must be a number in [0, 1], got {g['vignette']!r}")


def validate_grade(g) -> None:
    """`grade`: a preset name or {"preset", "exposure", "temperature", "tint", "contrast",
    "saturation", "vignette"}. Unknown keys and out-of-range values are errors, never clamped."""
    if isinstance(g, str):
        if g not in GRADES:
            raise ValueError(f"edit.json grade must be one of {', '.join(GRADES)} or an object, got {g!r}")
        return
    if not isinstance(g, dict):
        raise ValueError("edit.json grade must be a preset name or an object {preset, exposure, ...}")
    if is_color_document(g):
        validate_color_document(g)
        return
    unknown = sorted(set(g) - set(GRADE_KEYS))
    if unknown:
        raise ValueError(f"edit.json grade: unknown field(s) {', '.join(unknown)}; allowed: {', '.join(GRADE_KEYS)}")
    if isinstance(g.get("preset"), dict):
        validate_grade_start(g["preset"], "edit.json grade.preset")
    elif not isinstance(g.get("preset", ""), str) or g.get("preset", "lotus-dark") not in GRADES:
        raise ValueError(f"edit.json grade.preset must be one of {', '.join(GRADES)}, \"{GRADE_KIT}<name>\" or an object, "
                         f"got {g.get('preset')!r}")
    for key, (lo, hi, _) in GRADE_ADJUST.items():
        if key in g and not (_is_number(g[key]) and lo <= g[key] <= hi):
            raise ValueError(f"edit.json grade.{key} must be a number in [{lo:g}, {hi:g}], got {g[key]!r}")


def grade_filter(g) -> str:
    """FFmpeg filters of a validated `grade`: the preset, then exposure, temperature, tint,
    contrast/saturation and an extra vignette (only the adjustments that differ from neutral)."""
    if g is None:
        g = "lotus-dark"
    if isinstance(g, str):
        return GRADES[g]
    if is_color_document(g):
        raise ValueError("um clipforge.grade não é um filtro do FFmpeg: peça a cor por adcolor.py")
    preset = g.get("preset", "lotus-dark")
    parts = grade_start_parts(preset) if isinstance(preset, dict) else [GRADES[preset]]

    def val(k):
        v = g.get(k, GRADE_ADJUST[k][2])
        return None if abs(float(v) - GRADE_ADJUST[k][2]) < 1e-9 else float(v)

    if (v := val("exposure")) is not None:
        parts.append(f"exposure=exposure={v:g}")
    if (v := val("temperature")) is not None:
        parts.append(f"colortemperature=temperature={6500 - 30 * v:g}")
    if (v := val("tint")) is not None:
        parts.append(f"colorchannelmixer=gg={1 - 0.1 * v / 100:.4f}")
    c, s = val("contrast"), val("saturation")
    if c is not None or s is not None:
        parts.append("eq=" + ":".join(x for x in (f"contrast={c:g}" if c is not None else "",
                                                  f"saturation={s:g}" if s is not None else "") if x))
    if (v := val("vignette")) is not None:
        parts.append(vignette_filter(v))
    return ",".join(parts) or "null"            # an empty starting point: the filter that changes nothing


def _main_checkout(start: Path) -> Path | None:
    """The main checkout of the git worktree that holds `start`, or None (not a worktree, or unreadable).

    A worktree's root has a `.git` FILE ("gitdir: <main>/.git/worktrees/<name>"); that folder's
    `commondir` points to the shared `<main>/.git`, whose parent is the main checkout. Read without
    running git (the scripts must not depend on it being on PATH)."""
    for root in [start, *start.parents]:
        marker = root / ".git"
        if marker.is_dir():
            return None                      # the main checkout itself (or a plain clone)
        if not marker.is_file():
            continue
        try:
            text = marker.read_text(encoding="utf-8").strip()
            if not text.startswith("gitdir:"):
                return None
            gitdir = Path(text[len("gitdir:"):].strip())
            common = (gitdir / (gitdir / "commondir").read_text(encoding="utf-8").strip()).resolve()
        except OSError:
            return None
        return common.parent if common.name == ".git" else None
    return None


def renderer_ready(renderer: Path) -> bool:
    """True when the renderer's Node modules (puppeteer-core) can be loaded by `node` children.

    The renderer's own node_modules wins. A git worktree has none (node_modules is ignored by Git and
    `npm install` is a download, which needs the user's authorization): then the MAIN checkout's copy is
    used, through NODE_PATH in this process's environment (every renderer script loads it with
    require(), which honours NODE_PATH; the children inherit it), but only when that checkout's
    package-lock.json is byte-identical to ours, so the pinned puppeteer-core version (and the frames
    it draws) is the same. Before this, agents in worktrees made a directory junction by hand, which a
    careless cleanup (rm -rf) would follow into the main checkout."""
    if (renderer / "node_modules" / "puppeteer-core").exists():
        return True
    main = _main_checkout(renderer.resolve())
    if main is None:
        return False
    try:
        rel = renderer.resolve().relative_to(_worktree_root(renderer))
    except ValueError:
        return False
    # The second folder is where the renderer lived before 22/12/2026: a main checkout still on that version
    # serves its worktrees. Remove it when the three machines are on the new version.
    for other in (main / rel, main / "skills" / "clipforge-vertical-ad" / "renderer"):
        modules = other / "node_modules"
        try:
            same_lock = (other / "package-lock.json").read_bytes() == (renderer / "package-lock.json").read_bytes()
        except OSError:
            continue
        if same_lock and (modules / "puppeteer-core").exists():
            break
    else:
        return False
    paths = [p for p in os.environ.get("NODE_PATH", "").split(os.pathsep) if p]
    if str(modules) not in paths:
        os.environ["NODE_PATH"] = os.pathsep.join([str(modules), *paths])
        log(f"renderer: usando o node_modules da checkout principal ({modules})")
    return True


def renderer_missing(renderer: Path) -> str:
    """The message of a build that cannot load the renderer's modules: what is missing and the command,
    which the agent only runs with the user's OK (npm install downloads puppeteer-core)."""
    main = _main_checkout(renderer.resolve())
    why = f"faltam os módulos do renderizador em {renderer / 'node_modules'}"
    if main is not None:
        why += (f"; esta é uma worktree e a checkout principal ({main}) não serve: não tem node_modules ou o "
                "package-lock.json dela é diferente do daqui")
    return f"{why}. Com o OK do usuário (baixa o puppeteer-core), rode uma vez: npm install --prefix \"{renderer}\""


def _worktree_root(start: Path) -> Path:
    for root in [start.resolve(), *start.resolve().parents]:
        if (root / ".git").exists():
            return root
    raise ValueError(f"{start} is not inside a git checkout")


def probe_count(stdout: str) -> int:
    """The one number of an ffprobe `-of csv=p=0` answer. ffprobe 9 ends the line with a comma when the
    stream carries side data."""
    return int(stdout.strip().rstrip(","))


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    if any(isinstance(a, str) and "<cor-" in a for a in cmd):      # a table of a clipforge.grade, still by its name
        import adcolor
        cmd = adcolor.ready(cmd)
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
# sources.<id>.kind (2026-12-10): what the source shows. "camera" (the default) is a filmed shot;
# "screen" is a screen capture or a plate built from one (a site, a panel). The review leaves
# screen takes out of the colour median and of the clipping/saturation/white warnings (a dark
# site is not a badly exposed shot). SCREEN_KINDS lists every kind treated as a screen. "site" is a
# page the build records scrolling with renderer/site.cjs (validate_site_source): a screen too.
# "scene3d" (F5 of the Cenário 3D, docs/index.html#cenario-3d-anuncio) is a room the build renders with
# `python -m scene3d.render` (validate_scene3d_source, build.ensure_scene3d). It counts as a screen
# like the F2 pilot's hand-declared room video: a dark server room is a look, not a badly exposed
# shot, and its exposure is checked by the Cenário 3D's own checks (scene3d/checks/image.py).
SOURCE_KINDS = ("camera", "screen", "site", "scene3d")
SCREEN_KINDS = ("screen", "site", "scene3d")
DEFAULT_SOURCE_KIND = "camera"
# Defaults of the base plate when `frame` omits a field. They predate v2 (build.py v1 used
# fr.get("scale", 1.2) etc.) and are documented behaviour, not a repair.
FRAME_DEFAULTS = {"scale": 1.2, "cropX": 0, "cropY": 220, "face": [648, 690]}
FRAME_KEYS = tuple(FRAME_DEFAULTS)
# `"defaults": "neutral"` (2026-12-23): what an absent field means in an edit that asks not to inherit the look of the
# first approved videos, whose grade is Lotus's and whose frame was measured on one recording (it cuts hands and feet).
# Without `defaults` nothing changes, ever: approved edits rely on the historical values.
DEFAULTS = ("historical", "neutral")
NEUTRAL_FRAME = {"scale": 1, "cropX": 0, "cropY": 0}


def apply_defaults(d: dict) -> dict:
    """The edit with the absent `grade` and `frame` fields written as `defaults` asks. Every reader of the loaded edit
    then sees explicit values, so none has to know the field. Validates `defaults` itself. A `grade` that starts from the
    brand kit is written out here too, for the same reason."""
    asked = d.get("grade")
    name = asked.get("preset") if isinstance(asked, dict) else asked
    if isinstance(name, str) and name.startswith(GRADE_KIT):
        d = {**d, "grade": {**(asked if isinstance(asked, dict) else {}), "preset": kit_grade(name[len(GRADE_KIT):], d.get("brand"))}}
    mode = d.get("defaults", DEFAULTS[0])
    if mode not in DEFAULTS:
        raise ValueError(f"edit.json defaults must be one of {', '.join(DEFAULTS)}, got {mode!r}")
    if mode == DEFAULTS[0]:
        return d
    grade, frame = d.get("grade", "neutral"), d.get("frame", {})
    if frame is None and d.get("version") == 1:
        frame = {}                             # v1 reads null as absent; v2 refuses it (validate_frame)
    return {**d, "grade": {"preset": "neutral", **grade} if isinstance(grade, dict) and not is_color_document(grade) else grade,
            "frame": {**NEUTRAL_FRAME, **frame} if isinstance(frame, dict) else frame}


@dataclass
class Source:
    """One raw media file of the edit. `file` is the text of the edit.json (relative to its folder),
    `path` the resolved path, `tonemap` the effective value (its own in v2, else the top-level one)."""
    id: str
    file: str
    path: Path
    tonemap: str
    # "camera" | "screen" | "site" | "scene3d" (SOURCE_KINDS); kind_declared is False when the edit omits it (v1 too).
    # A "site" is a page build.py records scrolling with renderer/site.cjs (validate_site_source):
    # `site` holds its spec, `path` the cached video (site_video_path) and `file` the url.
    kind: str = DEFAULT_SOURCE_KIND
    kind_declared: bool = False
    site: dict | None = None
    # A "scene3d" source (validate_scene3d_source): {"document": resolved Path of the
    # clipforge.scene3d-document, "profile": "N2" | "N6" | "N7"}; `file` is the document as written and
    # `path` the room video the build renders into the media cache (scene3d_video_path).
    scene3d: dict | None = None


TAKE_AUDIO = ("voice", "ambient", "mute")


@dataclass
class Take:
    id: str
    start: float
    end: float
    zoom: float
    text: str
    frames: int = 0
    # "voice" (default): the presenter speaks; transcribed, captioned and levelled to -20 LUFS.
    # "ambient": B-roll with its own sound (a clap, a slide down the wall) kept at the raw level,
    # no Whisper, no caption. "mute": B-roll in silence. Non-voice takes have no words.
    audio: str = "voice"
    out: float = 0.0
    out_end: float = 0.0
    words: list = field(default_factory=list)   # [{text, start, end}] in OUTPUT time
    # v2 (filled for v1 too, from the single source and the global frame):
    source: str = MAIN_SOURCE_ID                 # source id; start/end are seconds of THAT file
    source_path: Path | None = None              # resolved raw file of this take
    tonemap: str = "auto"                        # effective tonemap of the take's source
    frame: dict = field(default_factory=dict)    # effective frame: defaults < global frame < take frame
    frame_override: dict | None = None           # takes[].frame as written (v2), None when absent
    # v2 cutaway: the IMAGE of the take comes from another source/time while its audio, words and
    # captions stay its own (a dialogue skit shows who listens while the other one speaks: Pixel
    # 07/12, the client's voice over the T.I. reacting). {"source": id, "start": seconds}.
    picture: dict | None = None
    picture_path: Path | None = None
    picture_tonemap: str = "auto"
    # takes[].caption as written (capstyle.validate_style), None when absent: caption placement and
    # style of this take over captions.style (applied by build.py's overlay stage, capstyle.py)
    caption: dict | None = None
    # takes[].redact normalized by validate_redact, None when absent: regions of the plate hidden by
    # a blur or a solid fill, keyframed in output seconds from the take start (build.redact_filter)
    redact: list | None = None
    # takes[].layers normalized by validate_layers, None when absent (v2): images composed OVER the
    # take's image in the plate (layer_plan.LayerPlan), e.g. the presenter cut out (matte.py) over a site
    # in full screen (Cygana react of 07/12, which needed a hand-made "placa" per take)
    layers: list | None = None
    # takes[].caption.faceChecked (capstyle.validate_face_checked): {"by", "at", "note"?} of the person
    # who looked at the frames and found the caption clear of the face; capface.py then reports the
    # take as checked instead of warning. Kept out of `caption`, so it never reaches the overlay.
    face_checked: dict | None = None
    # takes[].caption.hide (capstyle.split_take_caption): no caption in this take (speech read from a
    # screen or a bubble). The overlay stage drops its groups; the voice review still uses `text`.
    caption_hidden: bool = False

    @property
    def video_source(self) -> str:
        return self.picture["source"] if self.picture else self.source

    @property
    def video_path(self) -> Path | None:
        return self.picture_path if self.picture else self.source_path

    @property
    def video_start(self) -> float:
        return float(self.picture["start"]) if self.picture else self.start

    @property
    def video_ramp(self) -> dict | None:
        """{"end", "from", "to"} when the picture is a speed ramp, else None."""
        if not self.picture or "speed" not in self.picture:
            return None
        return {"end": self.picture["end"], **self.picture["speed"]}

    @property
    def video_freeze(self) -> bool:
        return bool(self.picture and self.picture.get("freeze"))

    @property
    def video_tonemap(self) -> str:
        return self.picture_tonemap if self.picture else self.tonemap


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
    variant: str = "ad"                          # "ad" | "organic"
    end_card_mode: str = "card"                  # "card" | "none" (ends on the last take)
    destinations: tuple = ()                     # zones.DEFAULT_DESTINATIONS when absent
    hook: dict | None = None                     # {"id", "title"} when loaded with load_edit(path, hook=id)
    hook_ids: tuple = ()                         # ids of hooks[] declared in the edit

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

    def picture_source_of(self, k: Take) -> Source | None:
        """Source of what the take SHOWS (takes[].picture when it is a cutaway), None without one."""
        return self.sources.get(k.video_source)

    def is_screen(self, k: Take) -> bool:
        """True when the picture of the take comes from a source declared as a screen (SCREEN_KINDS)."""
        s = self.picture_source_of(k)
        return s is not None and s.kind in SCREEN_KINDS


HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def validate_optional_fields(d: dict) -> None:
    """Types of the optional additive fields (contract clipforge.vertical-ad-edit, accepted in v1
    and v2): `colors` and `overlay.html` / `overlay.css`. Edits without them load exactly as before.
    Invalid values are rejected, never repaired. A colour key the brand kit does not have is a colour of
    this video, and build.py's overlay stage names it in the log; that stage also checks that the scene
    files exist."""
    if "colors" in d:
        c = d["colors"]
        if not isinstance(c, dict):
            raise ValueError("edit.json colors must be an object {\"<colour key>\": \"#RRGGBB\"}")
        for k, v in c.items():
            # the key becomes the CSS variables --<key> and --<key>Rgb of brand.css, next to its --font
            if not COLOR_KEY.match(k) or k == "font" or k.endswith("Rgb"):
                raise ValueError(f"edit.json colors: {k!r} cannot name a colour (letters, digits, _ and -, starting with a "
                                 "letter; not \"font\" nor a name ending in Rgb, which brand.css already uses)")
            if not isinstance(v, str) or not HEX_COLOR.match(v):
                raise ValueError(f"edit.json colors.{k} must be a \"#RRGGBB\" string, got {v!r}")
    ov = d.get("overlay")
    if ov is not None and not isinstance(ov, dict):
        raise ValueError("edit.json overlay must be an object")
    for key in ("html", "css"):
        if ov and key in ov and (not isinstance(ov[key], str) or not ov[key].strip()):
            raise ValueError(f"edit.json overlay.{key} must be a non-empty path relative to edit.json")
    if ov and "data" in ov:
        validate_overlay_data(ov["data"])
    if ov and "browser" in ov and ov["browser"] not in BROWSER_MODES:
        raise ValueError(f"edit.json overlay.browser must be one of {', '.join(BROWSER_MODES)}, got {ov['browser']!r}")
    if ov and "color" in ov and ov["color"] not in OVERLAY_COLORS:
        raise ValueError(f"edit.json overlay.color must be \"{OVERLAY_COLORS[0]}\" when present, got {ov['color']!r}")
    if "grade" in d:
        validate_grade(d["grade"])
    mix = d.get("mix")
    if isinstance(mix, dict) and "voiceSync" in mix and not isinstance(mix["voiceSync"], bool):
        raise ValueError(f"edit.json mix.voiceSync must be true or false, got {mix['voiceSync']!r}")
    m = d.get("music")
    if isinstance(m, dict):
        if "ending" in m and not (isinstance(m["ending"], dict) or m["ending"] == "outro"):
            raise ValueError("edit.json music.ending must be an object {start, at, ...} or \"outro\"")
        if "outroAt" in m and not (_is_number(m["outroAt"]) and m["outroAt"] >= 0):
            raise ValueError("edit.json music.outroAt must be a number of seconds >= 0")
    if "variant" in d and d["variant"] not in VARIANTS:
        raise ValueError(f"edit.json variant must be one of {', '.join(VARIANTS)}, got {d['variant']!r}")
    if "destinations" in d:
        validate_destinations(d["destinations"])
    if "logo" in d:
        validate_logo(d["logo"])
    cap = d.get("captions")
    if isinstance(cap, dict) and "fitSafe" in cap and not isinstance(cap["fitSafe"], bool):
        # opt-in (2026-12-07): the overlay stage splits caption groups that enter a covered zone
        raise ValueError(f"edit.json captions.fitSafe must be true or false, got {cap['fitSafe']!r}")
    if isinstance(cap, dict) and "dropBackground" in cap and not isinstance(cap["dropBackground"], bool):
        # opt-in (2026-12-10): the words stage leaves background voice out of the caption (bgvoice.py)
        raise ValueError(f"edit.json captions.dropBackground must be true or false, got {cap['dropBackground']!r}")
    if isinstance(cap, dict) and "joinShort" in cap and not isinstance(cap["joinShort"], bool):
        # opt-in (2026-12-21): short connectives never close a group nor stay alone (capgroups.py)
        raise ValueError(f"edit.json captions.joinShort must be true or false, got {cap['joinShort']!r}")
    if isinstance(cap, dict) and "style" in cap:
        # caption placement/style default of every take (2026-12-09, capstyle.py), v1 and v2
        capstyle.validate_style(cap["style"], "edit.json captions.style")
    if "scenes" in d:
        validate_scenes(d["scenes"])
    if "review" in d:
        validate_review(d["review"])
    for i, ev in enumerate(d.get("sfx") or []):
        if isinstance(ev, dict) and ev.get("type") == "file":
            validate_sfx_file(ev, f"edit.json sfx[{i}]")


# An effect that is a recording (2026-12-25, v1 and v2): {"type": "file", "file": "<path inside the folder of edit.json>",
# "owner", "license"} or {"type": "file", "library": "<id>"}, whose card already says both. sfxfile.py opens it.
SFX_FILE_EXT = (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac")
SFX_FILE_KEYS = ("type", "at", "until", "file", "library", "owner", "license", "gain", "pan", "start", "dur")
SFX_FILE_RANGES = {"gain": (0.0, 1.0), "pan": (-1.0, 1.0), "start": (0.0, 600.0), "dur": (0.001, 600.0)}
SFX_LIBRARY_ID = re.compile(r"[a-z0-9-]+/(sound|track)/[A-Za-z0-9][A-Za-z0-9._:@-]*")


def validate_sfx_file(ev: dict, where: str) -> None:
    """Shape of a `"type": "file"` effect. Mirrored by VerticalAdEditContract.ReadSfxFile."""
    unknown = sorted(set(ev) - set(SFX_FILE_KEYS))
    if unknown:
        raise ValueError(f"{where}: unknown field(s) {', '.join(unknown)}; allowed: {', '.join(SFX_FILE_KEYS)}")
    if ("file" in ev) == ("library" in ev):
        raise ValueError(f"{where}: an effect of type \"file\" needs `file` (inside the folder of edit.json) or `library` (an id), one of them")
    if "library" in ev:
        if not isinstance(ev["library"], str) or len(ev["library"]) > 300 or not SFX_LIBRARY_ID.fullmatch(ev["library"]):
            raise ValueError(f"{where}.library must be the id of a sound of the library, like pixelstudio/sound/trovao, got {ev['library']!r}")
        if "owner" in ev or "license" in ev:
            raise ValueError(f"{where}: owner and license of a library sound come from the library; do not write them here")
    else:
        f = ev["file"]
        parts = re.split(r"[\\/]", f) if isinstance(f, str) else []
        if not parts or not f.strip() or len(f) > 1000 or "\0" in f or ":" in f or parts[0] == "" or ".." in parts:
            raise ValueError(f"{where}.file must be a path inside the folder of edit.json, with no drive and no \"..\", got {f!r}")
        if not f.lower().endswith(SFX_FILE_EXT):
            raise ValueError(f"{where}.file must be one of {', '.join(SFX_FILE_EXT)}, got {f!r}")
        for key in ("owner", "license"):
            v = ev.get(key)
            if not isinstance(v, str) or not v.strip() or len(v) > 1000 or "\0" in v:
                raise ValueError(f"{where}.{key} is required: a sound file only enters a video with its owner and its license written")
    for key, (lo, hi) in SFX_FILE_RANGES.items():
        if key in ev and not (_is_number(ev[key]) and lo <= ev[key] <= hi):
            raise ValueError(f"{where}.{key} must be {lo:g} to {hi:g}, got {ev[key]!r}")


# How the browser paints the interface frames (overlay.browser, 2026-12-22). Without the field it is "gpu", and that
# never changes: every video approved before it was painted that way, and the other mode moves the edges of the letters.
BROWSER_MODES = ("gpu", "software")


def browser_args(ed) -> list[str]:
    """The frames.js option of the edit's mode; empty for gpu, so commands and receipts stay as before the field."""
    mode = (ed.data.get("overlay") or {}).get("browser", "gpu")
    return [] if mode == "gpu" else ["--browser", mode]


# How the interface colours become video (overlay.color, 2026-12-23). Without the field FFmpeg converts them with the
# BT.601 matrix while the file says BT.709: a #BE1622 plays as #CB261E. That never changes by itself, because every
# video approved before the field looks like that. "bt709" converts with the matrix the file declares, so any colour plays
# as it was written. It is fidelity, not a rule about which colour to use, and nothing asks for it when it is missing.
OVERLAY_COLORS = ("bt709",)


def overlay_color(ed) -> str | None:
    return (ed.data.get("overlay") or {}).get("color")


# edit.json `review` (2026-12-23, v1 and v2): what the approved style asks of the warnings of review.py. The numbers
# without the field are the ones of Lotus's profile (qc.py). `musicUnderVoiceDb` has a floor and no "off": a track that
# hides the speech is a defect in any style.
REVIEW_RANGES = {"minGap": (0.0, 60.0), "maxGap": (0.0, 600.0)}
GLITCH_MAX_LIMIT = 100
MUSIC_UNDER_VOICE_DB = (6.0, 60.0)


def validate_review(v) -> dict:
    if not isinstance(v, dict):
        raise ValueError("edit.json review must be an object {rhythm, glitchMax, musicUnderVoiceDb}")
    unknown = sorted(set(v) - {"rhythm", "glitchMax", "musicUnderVoiceDb"})
    if unknown:
        raise ValueError(f"edit.json review: unknown field(s) {', '.join(unknown)}; allowed: rhythm, glitchMax, musicUnderVoiceDb")
    r = v.get("rhythm", "off")
    if r != "off":
        if not isinstance(r, dict) or not r or set(r) - set(REVIEW_RANGES):
            raise ValueError("edit.json review.rhythm must be \"off\" or {\"minGap\": seconds, \"maxGap\": seconds}")
        for key, x in r.items():
            lo, hi = REVIEW_RANGES[key]
            if not (_is_number(x) and lo <= x <= hi):
                raise ValueError(f"edit.json review.rhythm.{key} must be {lo:.0f} to {hi:.0f} s, got {x!r}")
    g = v.get("glitchMax", "off")
    if g != "off" and not (isinstance(g, int) and not isinstance(g, bool) and 0 <= g <= GLITCH_MAX_LIMIT):
        raise ValueError(f"edit.json review.glitchMax must be \"off\" or a whole number of 0-{GLITCH_MAX_LIMIT}, got {g!r}")
    if "musicUnderVoiceDb" in v:
        lo, hi = MUSIC_UNDER_VOICE_DB
        if not (_is_number(v["musicUnderVoiceDb"]) and lo <= v["musicUnderVoiceDb"] <= hi):
            raise ValueError(f"edit.json review.musicUnderVoiceDb must be {lo:.0f} to {hi:.0f} dB, got {v['musicUnderVoiceDb']!r}")
    return v


# scenes.shape: field -> (CSS variable, lowest value); template/scenes/core.js has the same names for `opts.shape`.
SCENE_SHAPE = {"text": ("scnText", 0.1), "corners": ("scnCorner", 0.0), "lines": ("scnLine", 0.0), "shadow": ("scnShadow", 0.0)}
SCENE_SHAPE_MAX = 10.0
SCENE_DISCS = {"round": "50%", "square": "calc(10px*var(--scnCorner,1))"}
SCENE_TEXT_EASY = (0.8, 1.25)       # outside it the texts of the cards of fixed size may be cut or hard to read: a warning


def validate_scenes(v) -> dict:
    """edit.json `scenes` (v1 and v2). `fitSafe` (2026-12-10): the overlay stage loads renderer/fitsafe.js, which keeps
    the cards of the Scenes library inside the safe area of the destinations. `shape` (2026-12-25): one small set of
    multipliers for the letters, corners, lines and shadows of every scene. Mirrored by VerticalAdEditContract."""
    if not isinstance(v, dict):
        raise ValueError("edit.json scenes must be an object {\"fitSafe\": true}")
    unknown = sorted(set(v) - {"fitSafe", "shape"})
    if unknown:
        raise ValueError(f"edit.json scenes: unknown field(s) {', '.join(unknown)}; allowed: fitSafe, shape")
    if "fitSafe" in v and not isinstance(v["fitSafe"], bool):
        raise ValueError(f"edit.json scenes.fitSafe must be true or false, got {v['fitSafe']!r}")
    if "shape" in v:
        s = v["shape"]
        if not isinstance(s, dict) or set(s) - {*SCENE_SHAPE, "discs"}:
            raise ValueError(f"edit.json scenes.shape must be an object {{{', '.join((*SCENE_SHAPE, 'discs'))}}}, got {s!r}")
        for key, (_, lo) in SCENE_SHAPE.items():
            if key in s and not (_is_number(s[key]) and lo <= s[key] <= SCENE_SHAPE_MAX):
                raise ValueError(f"edit.json scenes.shape.{key} must be {lo:g} to {SCENE_SHAPE_MAX:g} (1 is today's look), got {s[key]!r}")
        if "discs" in s and s["discs"] not in SCENE_DISCS:
            raise ValueError(f"edit.json scenes.shape.discs must be one of {', '.join(SCENE_DISCS)}, got {s['discs']!r}")
    return v


def scene_shape_css(scenes) -> str:
    """The rule of brand.css for `scenes.shape`; empty without it, so the page stays byte for byte the same."""
    s = (scenes or {}).get("shape") or {}
    css = [f"--{var}:{s[key]:g}" for key, (var, _) in SCENE_SHAPE.items() if key in s]
    if "discs" in s:
        css.append(f"--scnDisc:{SCENE_DISCS[s['discs']]}")
    return f":root{{{';'.join(css)}}}\n" if css else ""


OVERLAY_DATA_MAX = 64


def validate_overlay_data(v) -> dict:
    """edit.json `overlay.data` (2026-12-10, v1 and v2): {"<name>": "<file.json>"}, JSON files the
    overlay stage hands to the page as window.DATA[name] (build.stage_overlay_data). An entry named
    after a source id holding a renderer/site.cjs scroll.json is that source's page: Scenes.page /
    pageAt(take, x, y) follow its scroll. Names follow the source id rule; paths are relative to
    edit.json and end in .json. Whether the files exist and parse is checked by the overlay stage.
    Mirrored by VerticalAdEditContract.ReadOverlay."""
    if not isinstance(v, dict) or not v:
        raise ValueError("edit.json overlay.data must be an object {\"<name>\": \"<file>.json\"} with at least one entry")
    if len(v) > OVERLAY_DATA_MAX:
        raise ValueError(f"edit.json overlay.data takes at most {OVERLAY_DATA_MAX} files")
    for name, p in v.items():
        if not ID_RE.match(name):
            raise ValueError(f"edit.json overlay.data: invalid name {name!r}; names must match {ID_RE.pattern}")
        if not isinstance(p, str) or not p.strip() or not p.lower().endswith(".json"):
            raise ValueError(f"edit.json overlay.data.{name} must be a path to a .json file relative to edit.json, got {p!r}")
    return v


COLOR_KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}\Z")
LOGO_KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


def validate_logo(v) -> str:
    """edit.json `logo` (2026-12-09, v1 and v2): key of brand.json `logos` the template shows
    instead of the kit's default (build.overlay_logo_key), e.g. "red" or "vertical". Only the shape
    is checked here; whether the kit has that logo is checked by the overlay stage, which reads the
    kit (same split as `colors`). Mirrored by VerticalAdEditContract.ReadLogo."""
    if not isinstance(v, str) or not LOGO_KEY.match(v) or v == "onDark":
        raise ValueError(f"edit.json logo must be the name of a logo of the brand kit (e.g. \"red\"), got {v!r}")
    return v


VARIANTS = ("ad", "organic")
# Safe-zone destinations (zones.py holds the rectangles). Kept here so load_edit does not import zones.
DESTINATIONS = ("reels", "meta-ads", "tiktok", "shorts")
ORGANIC_END_CARD = 2.0                 # endCard.seconds of the variant organic when the edit has no endCard
END_CARD_MAX = 60.0                    # both variants: longer than this is a typo (seconds written as frames)


def validate_destinations(v) -> tuple:
    if not isinstance(v, list) or not v:
        raise ValueError(f"edit.json destinations must be a non-empty list of {', '.join(DESTINATIONS)}")
    for x in v:
        if x not in DESTINATIONS:
            raise ValueError(f"edit.json destinations: unknown destination {x!r}; use {', '.join(DESTINATIONS)}")
    if len(set(v)) != len(v):
        raise ValueError("edit.json destinations: repeated destination")
    return tuple(v)


def end_card_seconds(d: dict, variant: str) -> tuple[float, str]:
    """(seconds, mode) of the end card. An ad says what it wants: `endCard.seconds`, the CTA card, or
    `"endCard": "none"`, where the last take runs to the last frame; saying nothing is an error, so an
    ad never loses the card by a slip. Organic videos default to a short card (2.0 s) and take any
    length or `"none"`. Until 23/12/2026 an organic card
    had to last 1.5-2.5 s: that is a choice of style, and the style is the channel's."""
    ec = d.get("endCard")
    if ec == "none":
        return 0.0, "none"
    if ec is None and "endCard" not in d:
        if variant == "organic":
            return ORGANIC_END_CARD, "card"
        raise ValueError("edit.json needs endCard {\"seconds\": ...}, or \"none\" for no end card")
    if not isinstance(ec, dict) or not _is_number(ec.get("seconds")) or ec["seconds"] < 0:
        raise ValueError("edit.json endCard must be {\"seconds\": <number >= 0>} or \"none\"")
    s = float(ec["seconds"])
    if variant == "organic" and not 0 < s <= END_CARD_MAX:
        raise ValueError(f"edit.json endCard.seconds must be more than 0 and up to {END_CARD_MAX:.0f} s in variant organic, "
                         f"got {s:g}; for no end card use \"endCard\": \"none\"")
    return s, "card"


# ---------------------------------------------------------------- hooks (alternative openings)

HOOK_KEYS = ("id", "title", "takes", "intro", "cover", "output")
RESERVED_HOOK_IDS = ("main",)          # build.py --hook main selects the edit without hooks


def suffixed(path: str, hook_id: str) -> str:
    """'Clips/X/003 - T.mp4' -> 'Clips/X/003 - T - B.mp4' (delivery and cover of a hook)."""
    cut = max(path.rfind("/"), path.rfind("\\")) + 1          # keep the folder text as written
    folder, name = path[:cut], path[cut:]
    stem, dot, ext = name.rpartition(".")
    return f"{folder}{stem} - {hook_id}.{ext}" if dot else f"{folder}{name} - {hook_id}"


def validate_title(v, where: str) -> None:
    """Opening title in CONTENT.hook format: lines of words, '*' marks the keyword pill."""
    if not (isinstance(v, list) and v and all(isinstance(line, list) and line and all(isinstance(w, str) and w.strip() for w in line)
                                              for line in v)):
        raise ValueError(f"{where} must be a list of lines, each a non-empty list of words, e.g. [[\"Quem\", \"responde\"], [\"no\", \"*sábado?\"]]")


def validate_hooks(d: dict) -> list[dict]:
    """Shape of `hooks[]`. The derived edits are loaded (and their takes validated) by load_edit."""
    hooks = d.get("hooks")
    if hooks is None:
        return []
    if not isinstance(hooks, list) or not hooks or len(hooks) > 10:
        raise ValueError("edit.json hooks must be a list of 1 to 10 objects")
    take_ids = [t.get("id") for t in d.get("takes", []) if isinstance(t, dict)]
    seen = set()
    for i, h in enumerate(hooks):
        where = f"edit.json hooks[{i}]"
        if not isinstance(h, dict):
            raise ValueError(f"{where} must be an object")
        unknown = sorted(set(h) - set(HOOK_KEYS))
        if unknown:
            raise ValueError(f"{where}: unknown field(s) {', '.join(unknown)}; allowed: {', '.join(HOOK_KEYS)}")
        hid = h.get("id")
        if not isinstance(hid, str) or not ID_RE.match(hid) or hid in RESERVED_HOOK_IDS:
            raise ValueError(f"{where}.id must match {ID_RE.pattern} and not be {', '.join(RESERVED_HOOK_IDS)}, got {hid!r}")
        if hid in seen:
            raise ValueError(f"{where}.id {hid!r} is repeated")
        seen.add(hid)
        where = f"hook {hid}"
        if not any(k in h for k in ("title", "takes", "intro")):
            raise ValueError(f"{where} changes nothing: give it a title, opening takes or an intro")
        if "title" in h:
            validate_title(h["title"], f"{where} title")
        if "takes" in h:
            ht = h["takes"]
            if not isinstance(ht, list) or not ht or not all(isinstance(t, dict) for t in ht):
                raise ValueError(f"{where} takes must be a non-empty list of take objects")
            ids = [t.get("id") for t in ht]
            if ids != take_ids[:len(ids)] or len(ids) >= len(take_ids):
                raise ValueError(f"{where} takes must replace the opening takes in order, with the same ids "
                                 f"({', '.join(map(str, take_ids[:len(ids)]))}), and leave at least one body take")
        if "intro" in h and not (isinstance(h["intro"], dict) and set(h["intro"]) <= {"seconds", "videoLead"}
                                 and all(_is_number(v) and v >= 0 for v in h["intro"].values())):
            raise ValueError(f"{where} intro must be {{\"seconds\"?, \"videoLead\"?}} with numbers >= 0")
        if "cover" in h and not (isinstance(h["cover"], dict) and "at" in h["cover"] and isinstance(h["cover"].get("output"), str)):
            raise ValueError(f"{where} cover must be {{\"at\": <anchor>, \"output\": \"...png\"}}")
        if "output" in h and not (isinstance(h["output"], str) and h["output"].lower().endswith(".mp4")):
            raise ValueError(f"{where} output must be a .mp4 path")
    return hooks


def hook_data(d: dict, hook_id: str) -> dict:
    """The edit of one hook: the main edit with its opening takes, intro and cover replaced and the
    delivery suffixed with the hook id. Paths keep their meaning (relative to the same edit.json)."""
    h = next((x for x in d.get("hooks") or [] if x.get("id") == hook_id), None)
    if h is None:
        raise KeyError(f"edit.json has no hook {hook_id!r} (hooks: {', '.join(x.get('id', '?') for x in d.get('hooks') or []) or 'none'})")
    out = {k: v for k, v in d.items() if k != "hooks"}
    if "takes" in h:
        out["takes"] = list(h["takes"]) + list(d["takes"][len(h["takes"]):])
    if "intro" in h:
        out["intro"] = {**d.get("intro", {}), **h["intro"]}
    if "cover" in h:
        out["cover"] = h["cover"]
    elif isinstance(d.get("cover"), dict) and isinstance(d["cover"].get("output"), str):
        out["cover"] = {**d["cover"], "output": suffixed(d["cover"]["output"], hook_id)}
    out["output"] = h.get("output") or suffixed(d["output"], hook_id)
    return out


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate_frame(fr, where: str) -> dict:
    """Type check of a `frame` object (global or per take; what v1 ignores is taken out before). Every field is optional; a per-take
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


# sources.<id>.kind "site" (SOURCE_KINDS)
SITE_VIEWPORTS = ("mobile",)
SITE_KEYS = ("kind", "url", "viewport", "scroll", "targets", "still")
SITE_MAX_KEYS = 50
SITE_MAX_TARGETS = 50


def _site_url(url: str, ed_dir: Path) -> str:
    """http(s):// and file:// URLs as written; anything else is a local .html path relative to edit.json."""
    if re.match(r"^(https?|file)://", url, re.I):
        return url
    if "://" in url:
        raise ValueError("must be an http(s):// or file:// URL, or a path to a local .html file")
    if not re.search(r"\.html?$", url, re.I):
        raise ValueError("a local page must be a path to a .html file")
    q = Path(url)
    return (q if q.is_absolute() else ed_dir / q).resolve().as_uri()


def validate_site_source(sid: str, s: dict, ed_dir: Path) -> dict:
    """sources.<id> with "kind": "site": a page renderer/site.cjs records scrolling (the same rules as
    its spec, references/edit-json-fontes.md «Fonte site»). Returns the site.cjs spec fields, url resolved."""
    where = f"edit.json sources.{sid}"
    unknown = sorted(set(s) - set(SITE_KEYS))
    if unknown:
        raise ValueError(f"{where}: unknown field(s) {', '.join(unknown)} for a site source "
                         f"(allowed: {', '.join(SITE_KEYS)}; the video is recorded by the build, there is no `file`)")
    url = s.get("url")
    if not isinstance(url, str) or not url.strip():
        raise ValueError(f"{where}.url must be the page's URL or a local .html path")
    try:
        url = _site_url(url.strip(), ed_dir)
    except ValueError as e:
        raise ValueError(f"{where}.url {e}") from None
    vp = s.get("viewport", "mobile")
    if vp not in SITE_VIEWPORTS:
        raise ValueError(f"{where}.viewport must be one of {', '.join(SITE_VIEWPORTS)}, got {vp!r}")
    keys = s.get("scroll")
    if not isinstance(keys, list) or not keys or len(keys) > SITE_MAX_KEYS:
        raise ValueError(f"{where}.scroll must be a list of 1 to {SITE_MAX_KEYS} keys {{\"t\", \"y\"}} or {{\"t\", \"text\"}}")
    last = -1.0
    for i, k in enumerate(keys):
        w = f"{where}.scroll[{i}]"
        if not isinstance(k, dict):
            raise ValueError(f"{w} must be an object {{\"t\", \"y\"}}")
        bad = sorted(set(k) - {"t", "y", "text", "offset"})
        if bad:
            raise ValueError(f"{w}: unknown field(s) {', '.join(bad)}")
        if not _is_number(k.get("t")) or k["t"] < 0 or not math.isfinite(k["t"]):
            raise ValueError(f"{w}.t must be seconds >= 0")
        if k["t"] <= last:
            raise ValueError(f"{w}.t must be after the previous key ({last} s)")
        last = float(k["t"])
        if ("y" in k) == ("text" in k):
            raise ValueError(f"{w} needs exactly one of y (px, \"top\", \"bottom\" or a CSS selector) or text")
        if "y" in k and not ((_is_number(k["y"]) and math.isfinite(k["y"])) or (isinstance(k["y"], str) and k["y"].strip())):
            raise ValueError(f"{w}.y must be px, \"top\", \"bottom\" or a CSS selector")
        if "text" in k and not (isinstance(k["text"], str) and k["text"].strip()):
            raise ValueError(f"{w}.text must be a non-empty string")
        if "offset" in k and not (_is_number(k["offset"]) and math.isfinite(k["offset"])):
            raise ValueError(f"{w}.offset must be px")
    targets = s.get("targets", [])
    if not isinstance(targets, list) or len(targets) > SITE_MAX_TARGETS:
        raise ValueError(f"{where}.targets must be a list of at most {SITE_MAX_TARGETS} {{\"name\", \"selector\" | \"text\"}}")
    names = set()
    for i, tg in enumerate(targets):
        w = f"{where}.targets[{i}]"
        if not isinstance(tg, dict) or set(tg) - {"name", "selector", "text"}:
            raise ValueError(f"{w} must be {{\"name\", \"selector\" | \"text\"}}")
        if not isinstance(tg.get("name"), str) or not ID_RE.match(tg["name"]):
            raise ValueError(f"{w}.name must match {ID_RE.pattern}")
        if tg["name"] in names:
            raise ValueError(f"{w}.name {tg['name']!r} is repeated")
        names.add(tg["name"])
        if ("selector" in tg) == ("text" in tg) or not isinstance(tg.get("selector", tg.get("text")), str) \
                or not tg.get("selector", tg.get("text")).strip():
            raise ValueError(f"{w} needs exactly one non-empty selector or text")
    if "still" in s and not isinstance(s["still"], bool):
        raise ValueError(f"{where}.still must be true or false")
    spec = {"url": url, "viewport": vp, "scroll": keys}
    if targets:
        spec["targets"] = targets
    if s.get("still"):
        spec["still"] = True
    return spec


def site_video_path(spec: dict) -> Path:
    """Where the build records a site source: the shared media cache, by the hash of what decides the
    pixels except the duration (a longer recording replaces the file; site.cjs skips an unchanged one)."""
    import media_cache
    key = hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:20]
    return media_cache.root() / "site" / f"{key}.mp4"


# sources.<id>.kind "scene3d" (SOURCE_KINDS; F5 of the Cenário 3D, references/edit-json-fontes.md «Fonte scene3d»).
# Only the range profiles of the preview ladder that give the whole room as a video: N2 animatic, N6 draft
# and N7 delivery (the N7 render refuses to run without the user's piece approval, scene3d/approval). N5 is
# a 1-2 s segment of at most 60 frames and cannot cover a take; the frame profiles (N1, N3, N4) are PNGs.
SCENE3D_KEYS = ("kind", "document", "profile")
SCENE3D_PROFILES = ("N2", "N6", "N7")


def validate_scene3d_source(sid: str, s: dict, ed_dir: Path) -> dict:
    """sources.<id> with "kind": "scene3d": the scene document (a .json path relative to edit.json) and
    the render profile. The document itself is validated by scene3d when the build renders it (the
    vertical ad never imports scene3d at load time); here only the shape. Returns
    {"document": resolved Path, "profile"}."""
    where = f"edit.json sources.{sid}"
    unknown = sorted(set(s) - set(SCENE3D_KEYS))
    if unknown:
        raise ValueError(f"{where}: unknown field(s) {', '.join(unknown)} for a scene3d source "
                         f"(allowed: {', '.join(SCENE3D_KEYS)}; the video is rendered by the build, there is no `file`)")
    doc = s.get("document")
    if not isinstance(doc, str) or not doc.strip():
        raise ValueError(f"{where}.document must be the path of the scene document (.json) relative to edit.json")
    if "://" in doc or not doc.strip().lower().endswith(".json"):
        raise ValueError(f"{where}.document must be a path to a .json file (the clipforge.scene3d-document)")
    prof = s.get("profile")
    if prof not in SCENE3D_PROFILES:
        raise ValueError(f"{where}.profile must be one of {', '.join(SCENE3D_PROFILES)}, got {prof!r}")
    q = Path(doc.strip())
    return {"document": (q if q.is_absolute() else ed_dir / q).resolve(), "profile": prof}


def scene3d_video_path(document: Path, edit: Path, profile: str) -> Path:
    """Where the build keeps the room video of a scene3d source: the shared media cache, named by the
    document, the edit that times it and the profile. The pixels are decided by the Cenário 3D's own
    per-take cache (scene3d/render), which the build asks on every run; this file is only its latest
    result, replaced when the render's SHA-256 changes (build.ensure_scene3d)."""
    import media_cache
    key = hashlib.sha256(json.dumps({"document": str(Path(document).resolve()), "edit": str(Path(edit).resolve()),
                                     "profile": profile}, sort_keys=True).encode("utf-8")).hexdigest()[:20]
    return media_cache.root() / "scene3d" / f"{key}.mp4"


def _load_sources(d: dict, ed_dir: Path, dups: dict, edit_path: Path | None = None) -> dict:
    """v2 `sources`: {"<id>": {"file": "...", "tonemap": "auto|on|off"?, "kind": "camera|screen"?}}.
    Validated, never repaired.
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
        kind = s.get("kind", DEFAULT_SOURCE_KIND)
        if not isinstance(kind, str) or kind not in SOURCE_KINDS:
            raise ValueError(f"edit.json sources.{sid}.kind must be one of {', '.join(SOURCE_KINDS)}, got {kind!r}")
        if kind == "site":
            spec = validate_site_source(sid, s, ed_dir)
            out[sid] = Source(sid, spec["url"], site_video_path(spec), "off", kind="site", kind_declared=True, site=spec)
            continue
        if kind == "scene3d":
            sc = validate_scene3d_source(sid, s, ed_dir)
            video = scene3d_video_path(sc["document"], edit_path or ed_dir / "edit.json", sc["profile"])
            # the render is SDR BT.709 (scene3d/render/encode.py): never tonemapped
            out[sid] = Source(sid, s["document"].strip(), video, "off", kind="scene3d", kind_declared=True, scene3d=sc)
            continue
        unknown = sorted(set(s) - {"file", "tonemap", "kind"})
        if unknown:
            raise ValueError(f"edit.json sources.{sid}: unknown field(s) {', '.join(unknown)}")
        f = s.get("file")
        if not isinstance(f, str) or not f.strip():
            raise ValueError(f"edit.json sources.{sid}.file must be a non-empty path relative to edit.json")
        tm = s.get("tonemap", top_tonemap)
        if tm not in TONEMAPS:
            raise ValueError(f"edit.json sources.{sid}.tonemap must be one of {', '.join(TONEMAPS)}, got {tm!r}")
        q = Path(f)
        out[sid] = Source(sid, f, q if q.is_absolute() else ed_dir / q, tm, kind, "kind" in s)
    return out


def load_edit(path: str | Path, hook: str | None = None) -> Edit:
    """Read and validate clipforge.vertical-ad-edit v1 or v2 (references/edit-json.md).

    v1 is read as it always was (one top-level `source`, one global `frame`); it is exposed as a
    single source `main` so callers can use Take.source_path / Take.frame for both versions. v2
    names a source per take and may override the global frame field by field per take.

    `hook`: load the version of one `hooks[]` entry (its opening takes, intro, cover and suffixed
    output; see hook_data) instead of the main edit. Every hook is validated on every load, so a
    broken hook fails before any stage runs."""
    path = Path(path).resolve()
    dups: dict = {}
    d = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_json_pairs(dups))
    if not isinstance(d, dict) or d.get("schema") != EDIT_SCHEMA:
        raise ValueError(f"edit.json must declare schema '{EDIT_SCHEMA}'")
    version = d.get("version")
    if isinstance(version, bool) or version not in EDIT_VERSIONS:
        raise ValueError(f"edit.json: unsupported version {version!r} of {EDIT_SCHEMA} (this Skill reads 1 and 2)")
    d = apply_defaults(d)
    validate_optional_fields(d)
    hooks = validate_hooks(d)
    main = _edit_from_data(path, d, version, dups)
    main.hook_ids = tuple(h["id"] for h in hooks)
    derived = {}
    for h in hooks:
        try:
            derived[h["id"]] = _edit_from_data(path, hook_data(d, h["id"]), version, dups)
        except (ValueError, KeyError) as e:
            raise ValueError(f"hook {h['id']}: {e}") from e
        derived[h["id"]].hook = {"id": h["id"], "title": h.get("title")}
        derived[h["id"]].hook_ids = main.hook_ids
    if hook is None or hook == RESERVED_HOOK_IDS[0]:
        return main
    if hook not in derived:
        raise KeyError(f"edit.json has no hook {hook!r} (hooks: {', '.join(main.hook_ids) or 'none'})")
    return derived[hook]


def validate_picture(pic, tid: str, sources: dict) -> dict:
    """takes[].picture (v2): {"source": declared source id, "start": seconds >= 0 of that file,
    "freeze": optional bool, "end" + "speed": optional ramp}. The take keeps its own duration, so
    the picture runs from start to start + take length; with freeze the frame at `start` is held for
    the whole take; with speed {"from": f, "to": t (default 1)} the source span [start, end] is
    fitted to the take, starting at `from` x and arriving at `to` x on the cut. from < to is the
    ease-in slow motion (Pixel 07/12: the client's voice over the T.I. on the phone in slow motion,
    back to real speed when he answers; the still of the freeze looked odd); from > to is the fast
    run that slows down to `to` (Cygana 08/12: the skull hook at ~2x arriving at 1x on the first
    word, ramp_ease_out). A number ("speed": 8) is a constant speed over start..end (Shiva 09/12:
    a ~60 s boot on a black screen), stored as {"from": 8, "to": 8}."""
    if not isinstance(pic, dict):
        raise ValueError(f"take {tid}: picture must be an object with source and start")
    extra = set(pic) - {"source", "start", "freeze", "end", "speed"}
    if extra:
        raise ValueError(f"take {tid}: picture has unknown field(s) {', '.join(sorted(extra))} "
                         "(allowed: source, start, freeze, end, speed)")
    if "freeze" in pic and not isinstance(pic["freeze"], bool):
        raise ValueError(f"take {tid}: picture.freeze must be true or false")
    sid = pic.get("source")
    if not isinstance(sid, str) or sid not in sources:
        raise ValueError(f"take {tid}: picture.source {sid!r} is not declared in `sources` ({', '.join(sources)})")
    st = pic.get("start")
    if isinstance(st, bool) or not isinstance(st, (int, float)) or st < 0:
        raise ValueError(f"take {tid}: picture.start must be a number >= 0 (seconds of {sid})")
    out = {"source": sid, "start": float(st)}
    if pic.get("freeze"):
        out["freeze"] = True
    if ("speed" in pic) != ("end" in pic):
        raise ValueError(f"take {tid}: picture.speed and picture.end go together (the ramp covers start..end)")
    if "speed" in pic:
        if out.get("freeze"):
            raise ValueError(f"take {tid}: picture.freeze and picture.speed are exclusive")
        en, sp = pic["end"], pic["speed"]
        if isinstance(en, bool) or not isinstance(en, (int, float)) or en <= st:
            raise ValueError(f"take {tid}: picture.end must be a number after picture.start")
        if _is_number(sp):
            out["end"] = float(en)
            out["speed"] = validate_constant_speed(sp, tid)
            return out
        if not isinstance(sp, dict) or set(sp) - {"from", "to"} or "from" not in sp:
            raise ValueError(f"take {tid}: picture.speed must be a number (constant speed) or {{\"from\": x, \"to\": y (default 1)}}")
        lo, hi = sp["from"], sp.get("to", 1.0)
        # A ramp with a slow part (< 1x) is motion interpolated (build.ramp_plate), and 4x is its
        # sane ceiling: past that the interpolated span gets huge for little visible gain. A ramp
        # that never goes below 1x picks native frames (build.ramp_is_native), so nothing is
        # invented and it may go up to RAMP_MAX_NATIVE_SPEED (Shiva 09/12: a ~60 s boot on a black
        # screen needed two 4 -> 3.5 pieces). from == to is the number form ("speed": 8).
        bound = RAMP_MAX_NATIVE_SPEED if _is_number(lo) and _is_number(hi) and min(lo, hi) >= 1 else RAMP_MAX_SPEED
        if (any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in (lo, hi))
                or not (0 < lo <= bound and 0 < hi <= bound) or lo == hi):
            raise ValueError(f"take {tid}: picture.speed needs 0 < from, to <= {RAMP_MAX_SPEED:g} and from != to "
                             f"(up to {RAMP_MAX_NATIVE_SPEED:g} when neither goes below 1x; for a constant speed "
                             "use a number, \"speed\": 8) (from < to: slow motion easing in; from > to: fast, "
                             "slowing down to `to` on the cut)")
        out["end"] = float(en)
        out["speed"] = {"from": float(lo), "to": float(hi)}
    return out


RAMP_MAX_SPEED = 4.0   # picture.speed bound with a part below 1x, mirrored by VerticalAdEditContract.ReadPicture
# Bound of a speed that never goes below 1x (native frames, no interpolation). At 30x a 30 fps plate
# shows one native frame per second of source: past that it is a slideshow, not a fast-forward. The
# plate decodes the whole span once more to pick those frames (build._sparse_native_frames), so the
# bound also caps that cost (30x over a 10 s take = 5 min of source).
RAMP_MAX_NATIVE_SPEED = 30.0


def validate_constant_speed(sp, tid: str) -> dict:
    """picture.speed as a number (2026-12-09): a constant speed over start..end, stored as the
    degenerate ramp {"from": s, "to": s} (check_ramp/ramp_times have a constant branch). Below 1x it
    is interpolated like a slow ramp, so the same bounds apply: (0, 4] or up to the native bound."""
    if not (0 < sp <= (RAMP_MAX_NATIVE_SPEED if sp >= 1 else RAMP_MAX_SPEED)):
        raise ValueError(f"take {tid}: a constant picture.speed needs 0 < speed <= {RAMP_MAX_NATIVE_SPEED:g}")
    return {"from": float(sp), "to": float(sp)}


def ramp_constant(frames: int, fps: int, span: float, speed: float) -> float:
    """Effective speed of a constant-speed picture: span / duration, so the take ends exactly on
    picture.end like a ramp does. The declared speed must match it to one output frame (speed / fps
    seconds of source): the take length is rounded to whole frames, so an end computed as
    start + speed x (take end - take start) is always accepted."""
    dur = frames / fps
    if abs(span - speed * dur) > speed / fps + 1e-9:
        raise ValueError(f"a constant {speed:g}x over {dur:.3f} s ({frames} frames) covers {speed * dur:.3f} s of source, "
                         f"not {span:.3f} s; set picture.end to picture.start + {speed * dur:.3f}")
    return span / dur


def ramp_exponent(frames: int, fps: int, span: float, lo: float, hi: float) -> float:
    """Exponent p of the ease-in speed s(t) = lo + (hi - lo) (t/D)^p, D = frames/fps, whose area is
    the source span (so the take ends exactly on picture.end at `hi` x speed). Only for lo < hi."""
    dur = frames / fps
    avg = span / dur
    if not lo < avg <= (lo + hi) / 2:
        raise ValueError(f"a ramp from {lo}x to {hi}x over {dur:.2f} s covers between {lo * dur:.2f} and "
                         f"{(lo + hi) / 2 * dur:.2f} s of source, not {span:.2f} s; change picture.end or speed.from")
    return (hi - lo) / (avg - lo) - 1


def ramp_ease_out(frames: int, fps: int, span: float, lo: float, hi: float) -> float:
    """Seconds T of the cosine arrival of a fast ramp (lo > hi): s(t) = lo until D - T, then
    hi + (lo - hi) (1 + cos(pi u)) / 2 with u = (t - (D - T)) / T, D = frames/fps.

    Why not the ease-in power law mirrored: Leon compared the skull hook of 08/12 (Cygana) at a
    constant 2x and at ~2x easing down to 1x in a cosine over the last 0.5 s, and chose the cosine:
    its speed reaches `hi` with zero slope, so the cut into the 1x take that follows has no jolt.
    The area lo D - T (lo - hi) / 2 must equal the source span, which fixes T; T = D is a raised
    cosine over the whole take (the slowest admissible average, (lo + hi) / 2)."""
    dur = frames / fps
    avg = span / dur
    if not (lo + hi) / 2 - 1e-9 <= avg < lo:          # the raised cosine itself is admissible
        raise ValueError(f"a ramp from {lo:g}x to {hi:g}x over {dur:.2f} s covers between {(lo + hi) / 2 * dur:.2f} and "
                         f"{lo * dur:.2f} s of source, not {span:.2f} s; change picture.end or speed.from")
    return min(dur, 2 * (lo * dur - span) / (lo - hi))


def check_ramp(frames: int, fps: int, span: float, lo: float, hi: float) -> None:
    """Raise ValueError when the ramp cannot cover `span` seconds of source in `frames` frames."""
    if lo == hi:
        ramp_constant(frames, fps, span, lo)
    elif lo < hi:
        ramp_exponent(frames, fps, span, lo, hi)
    else:
        ramp_ease_out(frames, fps, span, lo, hi)


def ramp_times(frames: int, fps: int, span: float, lo: float, hi: float) -> list[float]:
    """Source offset (seconds after picture.start) of each output frame of a speed ramp."""
    dur = frames / fps
    ts = [n / fps for n in range(frames)]
    if lo == hi:
        rate = span / dur          # not ramp_constant(): the first plate also spans the intro lead
        return [rate * t for t in ts]
    if lo < hi:
        p = ramp_exponent(frames, fps, span, lo, hi)
        return [lo * t + (hi - lo) * dur / (p + 1) * (t / dur) ** (p + 1) for t in ts]
    ease = ramp_ease_out(frames, fps, span, lo, hi)
    t1 = dur - ease

    def pos(t: float) -> float:
        # closed-form integral of the speed: constant lo, then the cosine tail
        if t <= t1:
            return lo * t
        a = t - t1
        return lo * t1 + hi * a + (lo - hi) / 2 * (a + ease / math.pi * math.sin(math.pi * a / ease))
    return [pos(t) for t in ts]


# ---------------------------------------------------------------- takes[].redact (blur / fill regions)

# Shiva Switch part 2 (09/12): a third-party pack on a hand-held console screen could only be hidden
# by a static card, and the icons slipped out from under it as the console moved. takes[].redact
# hides regions of the PLATE (before the UI layer, so cards and captions stay on top), with boxes
# keyframed in output time. Mirrored by VerticalAdEditContract.ReadRedact.
REDACT_MODES = ("blur", "fill")
REDACT_KEYS = ("mode", "color", "keys")
REDACT_MAX_REGIONS = 8
REDACT_MAX_KEYS = 120
OUTPUT_W, OUTPUT_H = 1080, 1920


def validate_redact(v, tid: str, duration: float | None = None) -> list[dict]:
    """takes[].redact: [{"mode": "blur" | "fill", "color"?: "#RRGGBB" (fill only), "keys": [{"at": s,
    "box": [x, y, w, h]}, ...]}]. Boxes are pixels of the 1080x1920 OUTPUT frame (after frame/zoom);
    `at` is output seconds from the take start, strictly increasing and within the take when its
    `duration` is known. Invalid values are errors, never clamped (a clamped box would leave part of
    what had to be hidden on screen). Returns the normalized regions (floats, color only if given)."""
    where = f"take {tid}: redact"
    if not isinstance(v, list) or not 1 <= len(v) <= REDACT_MAX_REGIONS:
        raise ValueError(f"{where} deve ser uma lista de 1 a {REDACT_MAX_REGIONS} regiões "
                         "{\"mode\": \"blur\" | \"fill\", \"keys\": [{\"at\": s, \"box\": [x, y, w, h]}]}")
    out = []
    for i, r in enumerate(v):
        rw = f"{where}[{i}]"
        if not isinstance(r, dict):
            raise ValueError(f"{rw} deve ser um objeto {{mode, keys}}")
        unknown = sorted(set(r) - set(REDACT_KEYS))
        if unknown:
            raise ValueError(f"{rw}: campo(s) desconhecido(s) {', '.join(unknown)}; permitidos: {', '.join(REDACT_KEYS)}")
        mode = r.get("mode")
        if mode not in REDACT_MODES:
            raise ValueError(f"{rw}.mode {mode!r} desconhecido; use {' ou '.join(REDACT_MODES)}")
        region = {"mode": mode}
        if "color" in r:
            if mode != "fill":
                raise ValueError(f"{rw}.color só vale com mode \"fill\" (o desfoque não tem cor)")
            if not isinstance(r["color"], str) or not HEX_COLOR.match(r["color"]):
                raise ValueError(f"{rw}.color deve ser \"#RRGGBB\", veio {r['color']!r}")
            region["color"] = r["color"]
        keys = r.get("keys")
        if not isinstance(keys, list) or not 1 <= len(keys) <= REDACT_MAX_KEYS:
            raise ValueError(f"{rw}.keys deve ser uma lista de 1 a {REDACT_MAX_KEYS} chaves {{\"at\": s, \"box\": [x, y, w, h]}}")
        norm_keys, prev = [], None
        for j, key in enumerate(keys):
            kw = f"{rw}.keys[{j}]"
            if not isinstance(key, dict) or set(key) != {"at", "box"}:
                raise ValueError(f"{kw} deve ser {{\"at\": segundos, \"box\": [x, y, w, h]}}, sem outros campos")
            at = key["at"]
            if not _is_number(at) or at < 0:
                raise ValueError(f"{kw}.at deve ser um número de segundos >= 0 (contados do início do trecho), veio {at!r}")
            if prev is not None and at <= prev:
                raise ValueError(f"{kw}.at ({at:g} s) deve ser maior que o da chave anterior ({prev:g} s): "
                                 "as chaves vão em ordem de tempo, sem repetir")
            if duration is not None and at > duration + 1e-6:
                raise ValueError(f"{kw}.at ({at:g} s) passa da duração do trecho ({duration:.3f} s); "
                                 "`at` conta em segundos da saída a partir do início do trecho")
            box = key["box"]
            if not (isinstance(box, list) and len(box) == 4 and all(_is_number(x) for x in box)):
                raise ValueError(f"{kw}.box deve ser [x, y, w, h] em pixels do quadro de saída 1080x1920, veio {box!r}")
            x, y, w, h = (float(c) for c in box)
            if w <= 0 or h <= 0:
                raise ValueError(f"{kw}.box {box}: largura e altura devem ser > 0")
            if x < 0 or y < 0 or x + w > OUTPUT_W or y + h > OUTPUT_H:
                raise ValueError(f"{kw}.box {box} sai do quadro 1080x1920 (x {x:g}..{x + w:g}, y {y:g}..{y + h:g}); "
                                 "as caixas são em pixels da saída, depois do corte e da escala")
            norm_keys.append({"at": float(at), "box": [x, y, w, h]})
            prev = at
        region["keys"] = norm_keys
        out.append(region)
    return out


# ---------------------------------------------------------------- takes[].layers (composed images)

# Cygana react «site feito por IA» (07/12): the presenter, cut out with RVM, sits in a corner over the
# mobile site in full screen. takes[].picture only swaps the whole image, so each take needed a
# hand-made "placa" (site + fgr/pha alphamerge + iPhone audio) used as a source. A layer composes
# another source (optionally cut out) over the take's image inside the plate. Mirrored by
# VerticalAdEditContract.ReadLayers.
LAYER_KEYS = ("source", "start", "matte", "warmup", "scale", "x", "y", "feather", "alpha")
LAYER_MAX = 4
LAYER_FEATHER_EDGES = ("left", "right", "top", "bottom")
LAYER_MAX_SCALE = 4.0
LAYER_MAX_WARMUP = 5.0


def _whole(v) -> bool:
    return _is_number(v) and float(v).is_integer()


def validate_layers(v, tid: str, sources: dict, take_source: str, take_start: float) -> list[dict]:
    """takes[].layers (v2): [{"source": declared id, "start"?: s of that file (default: the take's
    start when it is the take's own source), "matte"?: "auto" | "<folder of matte.py --out>",
    "warmup"?: s (only with "auto"), "scale"?: (0, 4] of the 1080-wide normalized source (default 1),
    "x"/"y"?: whole px of the layer's top-left corner in the 1080x1920 frame (default 0),
    "feather"?: px of the source frame (a number: the edges that fall inside the output frame; an
    object: {left, right, top, bottom}), "alpha"?: [lo, hi] levels of the matte (only with matte)}].
    Invalid values are errors, never repaired. Returns the layers with every default filled in."""
    where = f"take {tid}: layers"
    if not isinstance(v, list) or not 1 <= len(v) <= LAYER_MAX:
        raise ValueError(f"{where} deve ser uma lista de 1 a {LAYER_MAX} camadas "
                         "{\"source\", \"matte\"?, \"scale\"?, \"x\"?, \"y\"?, \"feather\"?, \"alpha\"?}")
    out = []
    for i, ly in enumerate(v):
        lw = f"{where}[{i}]"
        if not isinstance(ly, dict):
            raise ValueError(f"{lw} deve ser um objeto {{source, matte?, scale?, x?, y?, ...}}")
        unknown = sorted(set(ly) - set(LAYER_KEYS))
        if unknown:
            raise ValueError(f"{lw}: campo(s) desconhecido(s) {', '.join(unknown)}; permitidos: {', '.join(LAYER_KEYS)}")
        sid = ly.get("source")
        if not isinstance(sid, str) or sid not in sources:
            raise ValueError(f"{lw}.source {sid!r} não está declarada em `sources` ({', '.join(sources)})")
        if "start" in ly:
            if not _is_number(ly["start"]) or ly["start"] < 0:
                raise ValueError(f"{lw}.start deve ser um número de segundos >= 0 do arquivo {sid}, veio {ly['start']!r}")
            start = float(ly["start"])
        elif sid == take_source:
            start = float(take_start)        # same file as the take's audio: in sync by definition
        else:
            raise ValueError(f"{lw}.start é obrigatório quando a camada vem de outra fonte ({sid}) que a do trecho "
                             f"({take_source}); use sync.py para achar o deslocamento")
        layer = {"source": sid, "start": start, "matte": None, "warmup": None, "scale": 1.0, "x": 0, "y": 0,
                 "feather": 0, "alpha": None}
        if "matte" in ly:
            m = ly["matte"]
            if not isinstance(m, str) or not m.strip():
                raise ValueError(f"{lw}.matte deve ser \"auto\" (o build recorta com matte.py) ou a pasta de um "
                                 f"matte.py --out, veio {m!r}")
            layer["matte"] = m
        if "warmup" in ly:
            if layer["matte"] != "auto":
                raise ValueError(f"{lw}.warmup só vale com \"matte\": \"auto\" (a pasta de recorte já foi aquecida)")
            if not _is_number(ly["warmup"]) or not 0 <= ly["warmup"] <= LAYER_MAX_WARMUP:
                raise ValueError(f"{lw}.warmup deve ser um número de 0 a {LAYER_MAX_WARMUP:g} s, veio {ly['warmup']!r}")
            layer["warmup"] = float(ly["warmup"])
        elif layer["matte"] == "auto":
            layer["warmup"] = 1.0
        if "scale" in ly:
            if not _is_number(ly["scale"]) or not 0 < ly["scale"] <= LAYER_MAX_SCALE:
                raise ValueError(f"{lw}.scale deve ser um número de 0 (exclusivo) a {LAYER_MAX_SCALE:g}, veio {ly['scale']!r}")
            layer["scale"] = float(ly["scale"])
        for key, size in (("x", OUTPUT_W), ("y", OUTPUT_H)):
            if key in ly:
                val = ly[key]
                if not _whole(val):
                    raise ValueError(f"{lw}.{key} deve ser um número inteiro de pixels do quadro de saída, veio {val!r}")
                if not -size * LAYER_MAX_SCALE < val < size:
                    raise ValueError(f"{lw}.{key} {val} deixa a camada fora do quadro 1080x1920")
                layer[key] = int(val)
        if "feather" in ly:
            f = ly["feather"]
            if _whole(f):
                if not 0 <= f <= OUTPUT_H:
                    raise ValueError(f"{lw}.feather deve ir de 0 a {OUTPUT_H} px, veio {f!r}")
                layer["feather"] = int(f)
            elif isinstance(f, dict) and f:
                bad = sorted(set(f) - set(LAYER_FEATHER_EDGES))
                if bad:
                    raise ValueError(f"{lw}.feather: borda(s) desconhecida(s) {', '.join(bad)}; use {', '.join(LAYER_FEATHER_EDGES)}")
                for e, px in f.items():
                    if not _whole(px) or not 0 <= px <= OUTPUT_H:
                        raise ValueError(f"{lw}.feather.{e} deve ser um número inteiro de 0 a {OUTPUT_H} px, veio {px!r}")
                layer["feather"] = {e: int(f.get(e, 0)) for e in LAYER_FEATHER_EDGES}
            else:
                raise ValueError(f"{lw}.feather deve ser um número inteiro de px (bordas dentro do quadro) ou "
                                 f"{{left, right, top, bottom}}, veio {f!r}")
        if "alpha" in ly:
            a = ly["alpha"]
            if layer["matte"] is None:
                raise ValueError(f"{lw}.alpha ajusta os níveis da máscara e só vale com matte")
            if not (isinstance(a, list) and len(a) == 2 and all(_whole(x) for x in a) and 0 <= a[0] < a[1] <= 255):
                raise ValueError(f"{lw}.alpha deve ser [lo, hi] inteiros com 0 <= lo < hi <= 255 "
                                 f"(alfa <= lo some, >= hi fica opaco), veio {a!r}")
            layer["alpha"] = [int(a[0]), int(a[1])]
        out.append(layer)
    return out


def redact_box_at(region: dict, t: float) -> tuple[float, float, float, float]:
    """(x, y, w, h) of a normalized redact region at `t` output seconds from the take start: linear
    between keys, the first key before it and the last key after it (the intro lead of the first take
    has negative t). build.redact_filter writes the same function as an FFmpeg expression."""
    keys = region["keys"]
    if t <= keys[0]["at"]:
        return tuple(keys[0]["box"])
    for a, b in zip(keys, keys[1:]):
        if t < b["at"]:
            u = (t - a["at"]) / (b["at"] - a["at"])
            return tuple(p + (q - p) * u for p, q in zip(a["box"], b["box"]))
    return tuple(keys[-1]["box"])


def _edit_from_data(path: Path, d: dict, version: int, dups: dict) -> Edit:
    if not isinstance(d.get("takes"), list) or not d["takes"]:
        raise ValueError("edit.json takes must be a non-empty list")
    if version == 1:
        # Multi-source fields in a v1 file would be ignored by the v1 render (single source, global
        # frame), so they are errors instead of silent no-ops. Same rule as ClipForge.Core.
        if "sources" in d:
            raise ValueError("edit.json: `sources` requires version 2 (v1 has one top-level `source`); run migrate_edit.py")
        for t in d["takes"]:
            for key in ("source", "frame", "picture"):
                if isinstance(t, dict) and key in t:
                    raise ValueError(f"take {t.get('id')}: takes[].{key} requires version 2; run migrate_edit.py")
        # v1 never required `source` at load time (review/music only read timing); the stages that
        # cut media fail with a clear error when it is missing (Take.source_path is None).
        sources = {}
        if isinstance(d.get("source"), str) and d["source"].strip():
            q = Path(d["source"])
            sources[MAIN_SOURCE_ID] = Source(MAIN_SOURCE_ID, d["source"], q if q.is_absolute() else path.parent / q,
                                             d.get("tonemap", "auto"))
        # v1 keeps its historical reading, as in ClipForge.Core: null (the object or a field) means absent and unknown
        # names are ignored. The fields themselves follow the v2 rule: a crop of 10.5 was cut to 10 without a word.
        frame = {} if d.get("frame") is None else d["frame"]
        if isinstance(frame, dict):
            frame = {key: v for key, v in frame.items() if key in FRAME_KEYS and v is not None}
        global_frame = validate_frame(frame, "edit.json frame")
    else:
        sources = _load_sources(d, path.parent, dups, path)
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
        k.audio = t.get("audio", "voice")
        if k.audio not in TAKE_AUDIO:
            raise ValueError(f"take {k.id}: audio {k.audio!r} is invalid; allowed: {', '.join(TAKE_AUDIO)}")
        if k.audio != "voice" and (k.text.strip() or t.get("keywords")):
            raise ValueError(f"take {k.id}: audio {k.audio!r} has no speech, so `text`/`keywords` must be empty "
                             "(captions follow the presenter's words only)")
        if "caption" in t:
            # per-take caption placement/style (capstyle.py), accepted in v1 and v2 like captions.style:
            # it only changes the overlay page. A take without speech has no caption to place.
            if k.audio != "voice":
                raise ValueError(f"take {k.id}: audio {k.audio!r} has no speech, so it has no `caption` to place")
            k.caption, k.face_checked, k.caption_hidden = capstyle.split_take_caption(t["caption"], f"take {k.id} caption")
        if version == 2:
            sid = t.get("source")
            if not isinstance(sid, str) or not sid:
                raise ValueError(f"take {k.id}: `source` is required in v2 (one of {', '.join(sources)})")
            if sid not in sources:
                raise ValueError(f"take {k.id}: source {sid!r} is not declared in `sources` ({', '.join(sources)})")
            if sources[sid].kind == "site":
                raise ValueError(f"take {k.id}: source {sid!r} is a site (no sound, no words); keep the take on the "
                                 f"presenter's source and show the site with \"picture\": {{\"source\": \"{sid}\", \"start\": ...}}")
            if sources[sid].kind == "scene3d":
                raise ValueError(f"take {k.id}: source {sid!r} is a scene3d room (no sound, no words); keep the take "
                                 f"on the presenter's source and show the room with \"picture\": {{\"source\": \"{sid}\", "
                                 f"\"start\": <seconds of the room in the scene>}}")
            k.source = sid
            if "frame" in t:
                k.frame_override = validate_frame(t["frame"], f"take {k.id} frame")
            if "picture" in t:
                k.picture = validate_picture(t["picture"], k.id, sources)
                k.picture_path = sources[k.picture["source"]].path
                k.picture_tonemap = sources[k.picture["source"]].tonemap
        if k.source in sources:
            k.source_path = sources[k.source].path
            k.tonemap = sources[k.source].tonemap
        k.frame = {**FRAME_DEFAULTS, **global_frame, **(k.frame_override or {})}
        # frame-exact durations keep audio and video aligned after concatenation
        k.frames = int(round((k.end - k.start) * fps))
        k.end = k.start + k.frames / fps
        if "redact" in t:
            k.redact = validate_redact(t["redact"], k.id, k.frames / fps)
        if "layers" in t:
            if version == 1:
                raise ValueError(f"take {k.id}: takes[].layers requires version 2; run migrate_edit.py")
            if k.video_ramp:
                raise ValueError(f"take {k.id}: layers com picture.speed (rampa) ainda não são suportadas; "
                                 "use uma imagem em velocidade normal ou congelada (freeze)")
            k.layers = validate_layers(t["layers"], k.id, sources, k.source, k.start)
        if k.video_ramp:
            r = k.video_ramp
            try:
                check_ramp(k.frames, fps, r["end"] - k.video_start, r["from"], r["to"])
            except ValueError as e:
                raise ValueError(f"take {k.id}: {e}") from None
        takes.append(k)
    intro_frames = int(round(intro * fps))
    t = intro_frames / fps
    for k in takes:
        k.out = t
        t += k.frames / fps
        k.out_end = t
    variant = d.get("variant", "ad")
    end_seconds, end_mode = end_card_seconds(d, variant)
    end_frames = int(round(end_seconds * fps))
    end_card = t
    total_frames = intro_frames + sum(k.frames for k in takes) + end_frames
    return Edit(path, d, takes, fps, intro_frames / fps, lead, intro_frames, end_frames, end_card, total_frames / fps, total_frames,
                version, sources, variant, end_mode, tuple(d.get("destinations") or DESTINATIONS))


def norm(s: str) -> str:
    return re.sub(r"[^\w]", "", s.lower())


def fold(s: str) -> str:
    """norm() without accents: only for suggestions, anchors still match accents exactly
    ("e" and "é" are different words, so folding them would shift `#n` occurrences)."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", norm(s)) if unicodedata.category(c) != "Mn")


def anchor_hint(words: list, w: str) -> str:
    """'; did you mean ...?' when the anchor only differs by accents (Pixel 07/12: R9:maquina for
    "máquina"), else the take's words, so the fix does not need a look at words.json."""
    same = sorted({norm(x["text"]) for x in words if fold(x["text"]) == fold(w)})
    if same:
        return f"; did you mean {', '.join(same)}? (anchors keep accents)"
    have = " ".join(norm(x["text"]) for x in words)
    return f"; words: {have}" if have else "; the take has no words (audio ambient/mute?)"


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
            raise KeyError(f"anchor {spec}: word not found in take {tid}" + anchor_hint(ed.take(tid).words, w))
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
