"""The vertical ad's scripts as modules (verticalad/scripts is not a package: its
modules import each other as top-level names, like scene3d/render/queue.py does with render_lock).

The scene module reads the person's layer through the ad's own code on purpose: the layer geometry
(normalized size, scale rounded to even pixels, `alpha` levels, the matte frame offset, the intro
lead of the first take) has one source of truth, layer_plan.LayerPlan. A copy here would drift.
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


def ad_grade():
    """The rules and the filters of the edit's `grade`."""
    scripts_on_path()
    import ad_grade as m
    return m


def media_tools():
    """FFmpeg and ffprobe, as the ad opens a recording."""
    scripts_on_path()
    import media_tools as m
    return m


def speech():
    """The text of a take on the times Whisper heard."""
    scripts_on_path()
    import speech as m
    return m


def adcolor():
    scripts_on_path()
    import adcolor as m
    return m


def start_edit(edit: dict, path: Path) -> dict:
    """The edit a command is about to write at `path` from a model. A new one asks for the interface colours as
    written (`overlay.color`) and for the voice on the mouth (`mix.voiceSync`). When the file already exists, its own
    choices stand: a piece made before a field, or whose author took it out, never changes because the command ran again."""
    path = Path(path)
    new = not path.exists()
    try:
        old = {} if new else json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    for block, field, value in (("overlay", "color", adlib().OVERLAY_COLORS[0]), ("mix", "voiceSync", True)):
        there = old.get(block) if isinstance(old, dict) else None
        kept = value if new else there.get(field) if isinstance(there, dict) else None
        if isinstance(edit.get(block), dict):
            edit[block].pop(field, None)
        if kept is not None:
            edit.setdefault(block, {})[field] = kept
    return edit


def layer_plan():
    scripts_on_path()
    import layer_plan as m
    return m


def take_speech():
    """The words of a take and their place in the cache. Only the pilot, which makes a whole ad, needs them."""
    scripts_on_path()
    import take_speech as m
    return m


def plate_filters():
    """The filters of the ad's plate, to compare a board with."""
    scripts_on_path()
    import plate_filters as m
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
