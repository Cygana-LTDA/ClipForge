"""The vertical ad, for the whole of scene3d: the only file here that opens its door (verticalad/scripts/montagem/for_scene3d.py),
where it is written what the room may use of the ad and why it does not have a copy.
"""
from __future__ import annotations

import json
from pathlib import Path

# The command that puts the ad together, which the pilot runs as the Skill does. It is not in the door: nothing of it is imported.
BUILD = Path(__file__).resolve().parents[2] / "verticalad" / "scripts" / "montagem" / "build.py"


def ad():
    """The door. Opened when somebody asks for it and never at the top of a file: most commands of the room do not
    look at the person, and what it hands over loads numpy and the rules of the ad."""
    import verticalad.scripts.montagem.for_scene3d as door
    return door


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
    for block, field, value in (("overlay", "color", ad().OVERLAY_COLORS[0]), ("mix", "voiceSync", True)):
        there = old.get(block) if isinstance(old, dict) else None
        kept = value if new else there.get(field) if isinstance(there, dict) else None
        if isinstance(edit.get(block), dict):
            edit[block].pop(field, None)
        if kept is not None:
            edit.setdefault(block, {})[field] = kept
    return edit
