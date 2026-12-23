"""The vertical ad's scripts as modules (verticalad/scripts is not a package: its
modules import each other as top-level names, like scene3d/render/queue.py does with render_lock).

The scene module reads the person's layer through the ad's own code on purpose: the layer geometry
(normalized size, scale rounded to even pixels, `alpha` levels, the matte frame offset, the intro
lead of the first take) has one source of truth, build.LayerPlan. A copy here would drift.
Importing them needs numpy (the venv has it); nothing here runs the RVM or Whisper.
"""
from __future__ import annotations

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
