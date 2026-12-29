"""Which checkout is the main one: a git worktree has neither the old caches nor what is not in Git."""
from __future__ import annotations

from pathlib import Path


def main_checkout(start: Path) -> Path | None:
    """The main checkout of the git worktree that holds `start`, or None (not a worktree, or unreadable).

    A worktree's root has a `.git` FILE ("gitdir: <main>/.git/worktrees/<name>"); that folder's
    `commondir` points to the shared `<main>/.git`, whose parent is the main checkout. Read without
    running git (the scripts must not depend on it being on PATH)."""
    for root in [start, *start.parents]:
        marker = root / ".git"
        if marker.is_dir():
            return None                      # the main checkout itself (or a plain clone)
        if not marker.is_file():
            continue
        try:
            text = marker.read_text(encoding="utf-8").strip()
            if not text.startswith("gitdir:"):
                return None
            gitdir = Path(text[len("gitdir:"):].strip())
            common = (gitdir / (gitdir / "commondir").read_text(encoding="utf-8").strip()).resolve()
        except OSError:
            return None
        return common.parent if common.name == ".git" else None
    return None
