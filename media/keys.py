"""What a cache key is made of: the stamp of a file or of a program, the content of a file, and the key of all of it."""
from __future__ import annotations

import hashlib
import json
import shutil
import stat
from pathlib import Path


def file_stamp(path: Path) -> list | None:
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or not info.st_size:
        return None
    # Adding a hard link updates ctime on some filesystems without changing the artifact.
    return [str(path.resolve()), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]


def tool_stamp(name: str) -> list | None:
    executable = shutil.which(name)
    return file_stamp(Path(executable)) if executable else None


def input_key(*values) -> str:
    data = json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def content_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
