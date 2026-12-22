"""`props[].screen`: a video playing on the screen of a procedural prop
(docs/index.html#cenario-3d-tela).

    {"id": "monitor", "procedural": "carrinho-monitor", "at": [0, 0, -1],
     "screen": {"video": "telas/painel.mp4", "start": 1.5, "end": 6.0, "brightness": 1.2}}

`video` is an MP4 next to the scene document (relative path); room frame k shows the video at
start + k / 30 s, and the last frame of the interval stays when the room outlasts it. The video shows
only fictitious data: no real name, customer, price or third-party brand. No program can check that,
so it is a rule for whoever writes the document.

The validator reads the fields only. Whether the file exists, and what is in it, belongs to the render
command (scene3d/render/screens.py), which puts the file's SHA-256 in the take hash.
"""
from __future__ import annotations

from pathlib import PurePosixPath, PureWindowsPath

from . import registry as R

_FIELDS = {"video", "start", "end", "brightness"}


def _video_path(v) -> bool:
    """A relative .mp4 that stays in the document's folder or below it."""
    if not isinstance(v, str) or not v.lower().endswith(".mp4"):
        return False
    win, posix = PureWindowsPath(v), PurePosixPath(v.replace("\\", "/"))
    return not (win.is_absolute() or win.drive or win.root or posix.is_absolute() or ".." in posix.parts)


def check(c, prop: dict, kind: str | None, path: str) -> None:
    """Checks the `screen` of one prop. `c` is document._Checker, `kind` its procedural kind."""
    if "screen" not in prop:
        return
    iss, p, s = c.iss, path + "/screen", prop["screen"]
    if kind is None or "screen" not in R.PROCEDURAL_PROPS[kind]:
        kinds = ", ".join(k for k, spec in R.PROCEDURAL_PROPS.items() if "screen" in spec)
        iss.error("prop.no_screen", p, f"só têm tela viva: {kinds}")
        return
    if not c.fields(s, _FIELDS, {"video"}, p):
        return
    if "video" in s and not _video_path(s["video"]):
        iss.error("value.invalid", p + "/video", "caminho relativo de um .mp4 na pasta do documento ou abaixo dela")
    start = c.number(s, "start", p, 0.0, R.SCREEN["maxStart"])
    end = c.number(s, "end", p, 0.0, R.SCREEN["maxStart"])
    c.number(s, "brightness", p, *R.SCREEN["brightnessRange"])
    if end is not None and end - (start or 0.0) < 1.0 / R.FRAME["fps"]:
        iss.error("value.invalid", p + "/end", "end precisa vir pelo menos um quadro depois de start")


def screens_of(room_data: dict) -> list[tuple[int, str, dict, dict]]:
    """[(index in props[], prop id, prop, screen)] of the props of a valid room that show a video."""
    return [(j, q.get("id", q["procedural"]), q, q["screen"]) for j, q in enumerate(room_data.get("props", []))
            if "screen" in q]


def frame_size(kind: str) -> tuple[int, int]:
    """Pixel size the frames of this kind's screen are extracted at (even, for the filters)."""
    w, h = R.PROCEDURAL_PROPS[kind]["screen"]["size"]
    return R.SCREEN["width"], int(round(R.SCREEN["width"] * h / w / 2)) * 2
