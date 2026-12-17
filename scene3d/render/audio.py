"""The sound of the N2 animatic (F3, docs/modulo-cenario-3d.md 7.9: "N2 Animatic: Workbench a 30 fps
com o áudio do trecho", to judge the rhythm, the dolly speed and the light event on its word).

The sound comes from the takes of the ad's edit.json, the temporal authority (section 5): for each
room bound to a take, the take's own source file from `start`, as long as the room; a room
without a take, and a take with `audio: mute`, is silence. It mirrors only what decides time in
the ad (skills/clipforge-vertical-ad/scripts/adlib.py): v2 takes name a source in `sources`
(file relative to the edit.json), v1 edits have one top-level `source`. `voice` takes are levelled
to -20 LUFS like the ad's speech (one-pass loudnorm, enough to judge a draft), `ambient` keeps the
source's level. The ad's music, captions and final mix are not here: the N2 is a draft of the
scene, the ad builds the piece.

The video chunks stay silent (their cache keys do not depend on sound); the sound is mixed once
over the joined MP4, by FFmpeg (its output is untrusted, checked by ffprobe before promotion). A
missing source file is an error that names the file: never a silent animatic.
"""
from __future__ import annotations

import os
from pathlib import Path

from scene3d.validate.issues import loads_strict, read_text

from . import encode

VOICE_FILTER = "loudnorm=I=-20:TP=-1.5:LRA=11"
RATE = 48000


class AudioError(RuntimeError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def take_sources(edit_path: Path) -> dict[str, dict]:
    """{take id: {"file": Path or None, "start", "audio"}} of an edit.json (v1 or v2)."""
    edit_path = Path(edit_path)
    data = loads_strict(read_text(edit_path))
    base = edit_path.parent
    sources = {}
    if data.get("version") == 1:
        if isinstance(data.get("source"), str) and data["source"].strip():
            sources["main"] = data["source"]
    else:
        for sid, s in (data.get("sources") or {}).items():
            if isinstance(s, dict) and isinstance(s.get("file"), str):
                sources[sid] = s["file"]
    out = {}
    for t in data.get("takes", []):
        sid = "main" if data.get("version") == 1 else t.get("source")
        f = sources.get(sid)
        path = None if f is None else (Path(f) if Path(f).is_absolute() else base / f)
        out[t["id"]] = {"file": path, "start": float(t["start"]), "audio": t.get("audio", "voice")}
    return out


def segments(rooms: list[dict], takes: dict[str, dict], first: int, end: int, fps: int) -> list[dict]:
    """The sound of scene frames [first, end) room by room: {"seconds", "file" or None (silence),
    "start" (seconds of the source), "audio"}. `rooms` are the render input's."""
    out = []
    for r in rooms:
        a, b = max(first, r["startFrame"]), min(end, r["startFrame"] + r["frames"])
        if a >= b:
            continue
        seconds = (b - a) / fps
        take = takes.get(r["take"]) if r["take"] else None
        if take is None or take["audio"] == "mute":
            out.append({"room": r["id"], "take": r["take"], "seconds": seconds, "file": None, "start": 0.0,
                        "audio": "mute" if take else None})
            continue
        if take["file"] is None or not Path(take["file"]).is_file():
            raise AudioError("audio.source_missing",
                             f"take {r['take']}: a fonte de áudio {take['file']} não existe (o N2 leva o áudio "
                             "do take; passe --no-audio para um animatic sem som)")
        out.append({"room": r["id"], "take": r["take"], "seconds": seconds, "file": Path(take["file"]),
                    "start": take["start"] + (a - r["startFrame"]) / fps, "audio": take["audio"]})
    return out


def mux_args(video: Path, segs: list[dict], output: Path) -> list[str]:
    """FFmpeg arguments: the video by stream copy and the segments, cut, levelled and joined into
    one AAC track exactly as long as the video."""
    files = []
    for s in segs:
        if s["file"] is not None and s["file"] not in files:
            files.append(s["file"])
    args = [*encode.QUIET, "-y", "-i", str(video)]
    for f in files:
        args += ["-i", str(f)]
    parts, labels = [], []
    fmt = f"aresample={RATE},aformat=sample_fmts=fltp:channel_layouts=stereo"
    for i, s in enumerate(segs):
        dur = f"{s['seconds']:.6f}"
        if s["file"] is None:
            parts.append(f"anullsrc=r={RATE}:cl=stereo,atrim=duration={dur},{fmt}[s{i}]")
        else:
            src = files.index(s["file"]) + 1
            level = f",{VOICE_FILTER}" if s["audio"] == "voice" else ""
            parts.append(f"[{src}:a]atrim=start={s['start']:.6f}:duration={dur},asetpts=PTS-STARTPTS{level},{fmt},"
                         f"apad=whole_dur={dur},atrim=duration={dur}[s{i}]")
        labels.append(f"[s{i}]")
    parts.append(f"{''.join(labels)}concat=n={len(segs)}:v=0:a=1[aout]")
    total = sum(s["seconds"] for s in segs)
    return args + ["-filter_complex", ";".join(parts), "-map", "0:v:0", "-map", "[aout]", "-c:v", "copy",
                   "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.6f}", "-movflags", "+faststart", "-f", "mp4",
                   str(output)]


def mux(video: Path, segs: list[dict], width: int, height: int, frames: int) -> dict:
    """Adds the sound to `video` in place: partial file, ffprobe (one video stream as before plus
    one audio stream), then os.replace. The partial is removed whatever happens."""
    video = Path(video)
    partial = video.with_name(video.name + ".audio.partial.mp4")
    partial.unlink(missing_ok=True)
    try:
        r = encode.run(mux_args(video, segs, partial))
        if r.returncode != 0:
            raise AudioError("audio.mix_failed", f"FFmpeg não misturou o áudio: {encode._tail(r.stderr)}")
        info = encode.probe(partial)
        problems = encode.probe_mismatches(info, width, height, frames, audio=True)
        if problems:
            raise AudioError("audio.probe_mismatch", "o MP4 com áudio não passou no ffprobe: " + "; ".join(problems))
        os.replace(partial, video)
        return info
    finally:
        partial.unlink(missing_ok=True)
