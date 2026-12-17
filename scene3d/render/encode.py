"""PNG sequence -> H.264 MP4 with FFmpeg, checked by ffprobe before it is promoted.

Same pattern as the animation engine (animation/render/lib/ffmpeg.mjs and encode.mjs, F0 of the
engine): h264_amf on the AMD GPU with libx264 as the fallback, chosen ONCE per render by encoding
a few synthetic frames with the exact options (h264_amf exists in FFmpeg builds on machines
without an AMD GPU; only a real encode tells). A later failure is an error, never a silent switch,
so one MP4 never mixes encoders. The codec options per class (draft / delivery) are the engine's.

Colour: Blender writes full-range sRGB PNGs; they are converted once to limited-range BT.709
yuv420p and the frames are stamped with setparams (FFmpeg 9 takes colour metadata from the
frames; the CLI tags alone left the MP4 "unknown" in the engine's F0), plus the CLI tags.

`-threads` is fixed by the profile (registry.PROFILES threads): libx264 can produce other bytes
with another thread count (docs/modulo-cenario-3d.md, section 9, "Hash que muda com as threads").

FFmpeg and ffprobe output is untrusted process output: only exit codes, a bounded stderr tail and
the ffprobe JSON (read defensively) are used. Promotion is os.replace of a partial that passed
probe_mismatches(); callers delete the partial on any failure or cancellation.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from .tools import ffmpeg_path, ffprobe_path

FPS = 30
ENCODERS = ("h264_amf", "libx264")
TAG_FILTER = "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
COLOR_FILTER = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p," + TAG_FILTER
COLOR_TAGS = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
QUIET = ["-hide_banner", "-nostdin", "-v", "error"]
ENCODE_TIMEOUT_S = 600


class EncodeError(RuntimeError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def codec_args(klass: str, encoder: str) -> list[str]:
    """Codec options per class and encoder, verbatim from the animation engine (ffmpeg.mjs)."""
    table = {
        ("draft", "h264_amf"): ["-c:v", "h264_amf", "-usage", "transcoding", "-quality", "quality", "-rc", "vbr_peak",
                                "-b:v", "14M", "-maxrate", "16M", "-bufsize", "16M", "-profile:v", "high", "-g", "30"],
        ("draft", "libx264"): ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-profile:v", "high",
                               "-g", "30", "-keyint_min", "30", "-sc_threshold", "0"],
        ("delivery", "h264_amf"): ["-c:v", "h264_amf", "-usage", "transcoding", "-quality", "quality", "-rc", "vbr_peak",
                                   "-b:v", "14M", "-maxrate", "16M", "-bufsize", "32M", "-profile:v", "high", "-g", "30"],
        ("delivery", "libx264"): ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-profile:v", "high",
                                  "-maxrate", "16M", "-bufsize", "32M", "-g", "30", "-keyint_min", "30",
                                  "-sc_threshold", "0", "-bf", "2"],
    }
    try:
        return list(table[(klass, encoder)])
    except KeyError:
        raise ValueError(f"sem perfil de vídeo para {klass}/{encoder}") from None


def sequence_args(frames_dir: Path, first: int, count: int, klass: str, encoder: str, threads: int,
                  output: Path) -> list[str]:
    """f%06d.png from `first`, `count` frames, into an MP4 without audio."""
    return [*QUIET, "-y", "-f", "image2", "-framerate", str(FPS), "-start_number", str(first),
            "-i", str(Path(frames_dir) / "f%06d.png"), "-frames:v", str(count), "-vf", COLOR_FILTER,
            "-threads", str(threads), *codec_args(klass, encoder), "-pix_fmt", "yuv420p", *COLOR_TAGS,
            "-an", "-movflags", "+faststart", "-f", "mp4", str(output)]


def probe_encoder_args(klass: str, encoder: str, width: int, height: int, threads: int) -> list[str]:
    return [*QUIET, "-f", "lavfi", "-i", f"color=c=black:s={width}x{height}:r={FPS}:d=0.2", "-frames:v", "3",
            "-vf", COLOR_FILTER, "-threads", str(threads), *codec_args(klass, encoder), "-pix_fmt", "yuv420p",
            "-f", "null", "-"]


def concat_list(names: list[str]) -> str:
    for n in names:
        if not all(c.isalnum() or c in "._-" for c in n):
            raise ValueError(f"nome de pedaço inesperado: {n}")
    return "".join(f"file '{n}'\n" for n in names)


def concat_args(list_file: Path, output: Path) -> list[str]:
    return [*QUIET, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-map", "0:v:0", "-c", "copy",
            "-movflags", "+faststart", "-f", "mp4", str(output)]


def _tail(text, n: int = 800) -> str:
    text = text.decode("utf-8", "replace") if isinstance(text, bytes) else (text or "")
    return text[-n:]


def run(args: list[str], timeout: float = ENCODE_TIMEOUT_S, executable: str | None = None):
    try:
        return subprocess.run([executable or ffmpeg_path(), *args], capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise EncodeError("encode.timeout", f"FFmpeg não terminou em {timeout:.0f} s") from None


_chosen: dict = {}


def choose_encoder(klass: str, width: int, height: int, threads: int, preference=ENCODERS) -> str:
    key = (klass, width, height, threads, tuple(preference))
    if key in _chosen:
        return _chosen[key]
    attempts = []
    for enc in preference:
        r = run(probe_encoder_args(klass, enc, width, height, threads), timeout=60)
        if r.returncode == 0:
            _chosen[key] = enc
            return enc
        attempts.append(f"{enc}: código {r.returncode} {_tail(r.stderr, 300)}")
    raise EncodeError("encode.encoder_unavailable", "nenhum encoder funcionou: " + " | ".join(attempts))


def probe(path: Path) -> dict:
    """Summary of ffprobe's JSON; every field read defensively (missing -> None)."""
    try:
        r = subprocess.run([ffprobe_path(), "-v", "error", "-print_format", "json", "-show_streams", "-show_format",
                            str(path)], capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        raise EncodeError("encode.probe_failed", f"ffprobe não terminou para {path}") from None
    if r.returncode != 0:
        raise EncodeError("encode.probe_failed", f"ffprobe não leu {path}: {_tail(r.stderr, 300)}")
    try:
        data = json.loads(r.stdout.decode("utf-8", "replace"))
    except ValueError:
        raise EncodeError("encode.probe_failed", f"ffprobe devolveu JSON ilegível para {path}") from None
    streams = data.get("streams") if isinstance(data.get("streams"), list) else []
    video = [s for s in streams if isinstance(s, dict) and s.get("codec_type") == "video"]
    audio = [s for s in streams if isinstance(s, dict) and s.get("codec_type") == "audio"]

    def ratio(text):
        try:
            a, b = str(text).split("/")
            return int(a) / int(b) if int(b) else None
        except (ValueError, TypeError):
            return None

    def number(v, kind=float):
        try:
            return kind(v)
        except (TypeError, ValueError):
            return None

    v = video[0] if video else {}
    fmt = data.get("format") if isinstance(data.get("format"), dict) else {}
    return {"videoStreams": len(video), "audioStreams": len(audio), "codec": v.get("codec_name"),
            "width": v.get("width"), "height": v.get("height"), "pixFmt": v.get("pix_fmt"),
            "rFrameRate": ratio(v.get("r_frame_rate")), "avgFrameRate": ratio(v.get("avg_frame_rate")),
            "frames": number(v.get("nb_frames"), int), "colorSpace": v.get("color_space"),
            "colorPrimaries": v.get("color_primaries"), "colorTransfer": v.get("color_transfer"),
            "colorRange": v.get("color_range"), "duration": number(fmt.get("duration"))}


def probe_mismatches(p: dict, width: int, height: int, frames: int, audio: bool = False) -> list[str]:
    """What an MP4 of this render must be: one H.264 yuv420p stream of the profile's size at a
    constant 30 fps with exactly `frames` frames, BT.709 limited-range tags, and no audio, or
    exactly one audio stream for the N2 animatic (`audio`, F3: render/audio.py)."""
    problems = []

    def expect(label, got, want):
        if got != want:
            problems.append(f"{label}: esperado {want!r}, obtido {got!r}")

    expect("streams de vídeo", p["videoStreams"], 1)
    expect("codec", p["codec"], "h264")
    expect("largura", p["width"], width)
    expect("altura", p["height"], height)
    expect("pix_fmt", p["pixFmt"], "yuv420p")
    for k in ("rFrameRate", "avgFrameRate"):
        if p[k] is None or abs(p[k] - FPS) > 1e-6:
            problems.append(f"{k}: esperado {FPS} constante, obtido {p[k]!r}")
    expect("quadros", p["frames"], frames)
    expect("color_space", p["colorSpace"], "bt709")
    expect("color_primaries", p["colorPrimaries"], "bt709")
    expect("color_transfer", p["colorTransfer"], "bt709")
    expect("color_range", p["colorRange"], "tv")
    if p["duration"] is None or abs(p["duration"] - frames / FPS) > 0.05:
        problems.append(f"duração: esperado {frames / FPS:.3f} s ± 0,05, obtido {p['duration']!r}")
    expect("streams de áudio", p["audioStreams"], 1 if audio else 0)
    return problems


def encode_sequence(frames_dir: Path, first: int, count: int, klass: str, encoder: str, threads: int,
                    width: int, height: int, output: Path) -> dict:
    """Encode into `output`.partial, probe, then os.replace into `output`. The partial is removed
    whatever happens (a failed or cancelled encode leaves nothing behind)."""
    output = Path(output)
    partial = output.with_name(output.name + ".partial.mp4")
    partial.unlink(missing_ok=True)
    try:
        r = run(sequence_args(frames_dir, first, count, klass, encoder, threads, partial))
        if r.returncode != 0:
            raise EncodeError("encode.failed", f"FFmpeg ({encoder}) falhou: {_tail(r.stderr)}")
        info = probe(partial)
        problems = probe_mismatches(info, width, height, count)
        if problems:
            raise EncodeError("encode.probe_mismatch", "o MP4 não passou no ffprobe: " + "; ".join(problems))
        os.replace(partial, output)
        return info
    finally:
        partial.unlink(missing_ok=True)


def concat(parts: list[Path], output: Path, width: int, height: int, frames: int) -> dict:
    """Stream copy of per-take chunks (each starts with an IDR: it is its own encode)."""
    output = Path(output)
    partial = output.with_name(output.name + ".partial.mp4")
    lst = output.with_name(output.name + ".concat.txt")
    folder = {Path(p).parent for p in parts}
    if len(folder) != 1:
        raise ValueError("os pedaços precisam estar na mesma pasta")
    try:
        lst.write_text(concat_list([Path(p).name for p in parts]), encoding="utf-8")
        # the list names the chunks relatively: it must sit in their folder
        local_list = Path(parts[0]).parent / lst.name
        if local_list != lst:
            os.replace(lst, local_list)
            lst = local_list
        r = run(concat_args(lst, partial))
        if r.returncode != 0:
            raise EncodeError("encode.concat_failed", f"FFmpeg não juntou os pedaços: {_tail(r.stderr)}")
        info = probe(partial)
        problems = probe_mismatches(info, width, height, frames)
        if problems:
            raise EncodeError("encode.probe_mismatch", "o MP4 montado não passou no ffprobe: " + "; ".join(problems))
        os.replace(partial, output)
        return info
    finally:
        partial.unlink(missing_ok=True)
        lst.unlink(missing_ok=True)
