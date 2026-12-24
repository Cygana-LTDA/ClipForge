"""The video formats every module shares: contract `clipforge.frame-format` v1 (docs/index.html#contratos).

    import formats
    f = formats.get()                  # vertical: what every project that says nothing is
    f = formats.get('horizontal')      # f.width, f.height, f.pixel_grid.scale, f.caption_area.bottom...
    formats.get('quadrado')            # ValueError, in Portuguese

formats.json is the authority and Python reads it. ClipForge.Core reads no disk and the browser has none, so both keep
the same table in code (FrameFormat.cs, animation/src/frame-formats.ts); a test on each side compares it with the file.
Standard library only, and nothing here depends on the current folder: a program outside the package, or a child
process, only needs the repository root at the end of sys.path."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

FILE = Path(__file__).with_name("formats.json")
CONTRACT = "clipforge.frame-format"
VERSION = 1


@dataclass(frozen=True)
class Rect:
    """Edges in pixels of the final video. `right` and `bottom` are where the area ends, not its size."""
    left: int
    top: int
    right: int
    bottom: int


@dataclass(frozen=True)
class PixelGrid:
    """The canvas the pixel art draws on, and how many times each of its pixels is enlarged."""
    width: int
    height: int
    scale: int


@dataclass(frozen=True)
class FrameFormat:
    """`max_frames` of the vertical is a limit only where one already existed (the animation document): the pixel art
    and the sequences of Edição never had one. `text_area` and `caption_area` are None in the vertical, where each
    module keeps its own ruler."""
    name: str
    width: int
    height: int
    fps: int
    max_frames: int
    pixel_grid: PixelGrid
    text_area: Rect | None
    caption_area: Rect | None


def load(path: Path = FILE) -> tuple[tuple[FrameFormat, ...], str]:
    """(formats, name of the default one). A file of another version, or with a missing or unknown field, is refused."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if (data.get("contract"), data.get("version")) != (CONTRACT, VERSION):
        raise ValueError(f"{path}: esperava {CONTRACT} v{VERSION}")
    try:
        found = tuple(_read(**entry) for entry in data["formats"])
    except (KeyError, TypeError) as error:
        raise ValueError(f"{path}: campo que falta ou que não conheço ({error})") from error
    return found, data["default"]


def _read(*, maxFrames, pixelGrid, textArea, captionArea, **same) -> FrameFormat:
    area = lambda edges: None if edges is None else Rect(**edges)
    return FrameFormat(**same, max_frames=maxFrames, pixel_grid=PixelGrid(**pixelGrid), text_area=area(textArea),
                       caption_area=area(captionArea))


ALL, DEFAULT = load()


def get(name: str | None = None) -> FrameFormat:
    """The format of a project; None (the project says nothing) is the vertical."""
    wanted = DEFAULT if name is None else name
    for found in ALL:
        if found.name == wanted:
            return found
    raise ValueError(f"Formato de vídeo desconhecido: «{wanted}». Use {' ou '.join(f.name for f in ALL)}.")


def for_size(width: int, height: int) -> FrameFormat | None:
    """The format of a canvas, for a document or a file that only says its size; None when it is no format."""
    return next((f for f in ALL if (f.width, f.height) == (width, height)), None)
