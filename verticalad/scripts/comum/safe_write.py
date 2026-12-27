"""Small files other programs read while the ad writes them (the application, another build, a review): the whole text goes to a
temporary file beside the final one and takes its place at once, so nobody reads half of it."""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path

# Windows refuses to replace a file while someone has it open, and who reads one of these closes it in a moment.
# The queue waits as long (scheduler/jobqueue.py).
TRIES = 50
WAIT_S = 0.01


def write_text(path: Path, text: str) -> None:
    """`path` with `text` in it, or the error of the write and the file of before. Nothing temporary is left."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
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
