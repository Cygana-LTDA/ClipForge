"""The Chrome or the Edge of this machine: the one CHROME_PATH names, and then the first of browsers.json that is installed.

The list is there once, in the order they are tried; browser.cjs reads it too. Nothing is downloaded. The animation engine is
apart: it has a browser of its own, of a fixed version."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

ENV = "CHROME_PATH"
FINDER = Path(__file__).with_name("browser.cjs")          # who chooses in the programs of Node: part of the key of what they draw
LIST = json.loads(Path(__file__).with_name("browsers.json").read_text(encoding="utf-8"))


def candidates() -> list[str]:
    """Where to look, in order."""
    return [p for p in (os.environ.get(ENV), *LIST["paths"]) if p]


def find() -> str | None:
    return next((p for p in candidates() if os.path.exists(p)), None)


def on_path() -> str | None:
    """One that is only found by its name, in PATH."""
    return next(filter(None, map(shutil.which, LIST["commands"])), None)
