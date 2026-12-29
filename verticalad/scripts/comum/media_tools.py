"""FFmpeg and ffprobe for every program that opens a recording: the ad, Edição (the API copies this file) and the Cenário 3D.

Nothing here knows the edit.json. Process output is untrusted: every value used for timing is checked before it drives a cut.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys

TONEMAPS = ("auto", "on", "off")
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


def probe_count(stdout: str) -> int:
    """The one number of an ffprobe `-of csv=p=0` answer. ffprobe 9 ends the line with a comma when the
    stream carries side data."""
    return int(stdout.strip().rstrip(","))


# A filter names a table of colour as <cor-…>, by its content and never by a path, so that the cache keys are the same in any folder.
# Who makes the tables signs up here and puts the files in the place of the names: these tools know no module that uses them.
COLOUR_NAME = "<cor-"
_fill_colours = None


def fill_colours_with(fill) -> None:
    """`fill` receives a command (a list) or a filter (a text) with names in it and gives it back with the files in their place."""
    global _fill_colours
    _fill_colours = fill


def with_colours(command):
    """A command or a filter ready for FFmpeg. A name that nobody signed up to change is refused here: FFmpeg would look for a file with it."""
    if not any(isinstance(a, str) and COLOUR_NAME in a for a in ([command] if isinstance(command, str) else command)):
        return command
    if _fill_colours is None:
        raise RuntimeError("O filtro cita uma tabela de cor pelo nome (<cor-…>) e ninguém se inscreveu para pôr o arquivo no lugar: "
                           "quem usa a cor do anúncio importa adcolor antes de rodar o FFmpeg.")
    return _fill_colours(command)


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    cmd = with_colours(cmd)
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


def log(*a):
    print(*a, flush=True)
    sys.stdout.flush()
