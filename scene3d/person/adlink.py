"""The vertical ad's scripts as modules (verticalad/scripts is not a package: its
modules import each other as top-level names, like scene3d/render/queue.py does with render_lock).

The scene module reads the person's layer through the ad's own code on purpose: the layer geometry
(normalized size, scale rounded to even pixels, `alpha` levels, the matte frame offset, the intro
lead of the first take) has one source of truth, build.LayerPlan. A copy here would drift.
Importing them needs numpy (the venv has it); nothing here runs the RVM or Whisper.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "verticalad" / "scripts"


def scripts_on_path() -> None:
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import adpaths  # noqa: F401  (every subject folder of the ad on sys.path)


def adlib():
    scripts_on_path()
    import adlib as m
    return m


def start_edit(edit: dict, path: Path) -> dict:
    """The edit a command is about to write at `path` from a model. A new one asks for the interface colours as
    written (`overlay.color`). When the file already exists, its own choice stands: a piece made before the field, or
    whose author took it out, never changes colour because the command ran again."""
    path = Path(path)
    overlay = edit.setdefault("overlay", {})
    if not path.exists():
        overlay["color"] = adlib().OVERLAY_COLORS[0]
        return edit
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))["overlay"].get("color")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        kept = None
    overlay.pop("color", None)
    if kept is not None:
        overlay["color"] = kept
    return edit


def build():
    scripts_on_path()
    import build as m
    return m


def matte():
    scripts_on_path()
    import matte as m
    return m


def media_cache():
    scripts_on_path()
    import media_cache as m
    return m


def contact_shadow():
    scripts_on_path()
    import contact_shadow as m
    return m


def scene_light():
    scripts_on_path()
    import scene_light as m
    return m


def scene_move():
    scripts_on_path()
    import scene_move as m
    return m


def capface():
    scripts_on_path()
    import capface as m
    return m


def capgroups():
    scripts_on_path()
    import capgroups as m
    return m


def zones():
    scripts_on_path()
    import zones as m
    return m
