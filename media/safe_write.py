"""Small files other programs read while the ad writes them (the application, another build, a review): the whole text goes to a
temporary file beside the final one and takes its place at once, so nobody reads half of it."""
from __future__ import annotations

import json
import os
import secrets
import time
from pathlib import Path

# Windows refuses to replace a file while someone has it open, and who reads one of these closes it in a moment.
# The queue waits as long (scheduler/jobqueue.py).
TRIES = 50
WAIT_S = 0.01


def new_temp(folder: Path, prefix: str, suffix: str) -> Path:
    """A new empty file in `folder`, with a name nobody has. Not tempfile: on Windows it takes a folder without permission for a name in use
    and tries two billion others. Here the refusal is the error, at once."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{prefix}{os.getpid()}-{secrets.token_hex(4)}{suffix}"
    open(path, "x").close()
    return path


def write_text(path: Path, text: str) -> None:
    """`path` with `text` in it, or the error of the write and the file of before. Nothing temporary is left."""
    tmp = new_temp(path.parent, f".{path.name}.", ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        for left in reversed(range(TRIES)):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if not left:
                    raise
                time.sleep(WAIT_S)
    finally:
        tmp.unlink(missing_ok=True)


def write_json(path: Path, data, indent: int | None = None, end: str = "") -> None:
    """write_text of `data` as JSON. `end` goes after it: some of these files end with a line break and some do not."""
    write_text(path, json.dumps(data, ensure_ascii=False, indent=indent) + end)
