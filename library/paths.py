"""Paths as a card writes them: relative to the repository, or `~/...` for what lives outside it, so that a card
never carries the name of the machine's user."""
from __future__ import annotations

import os
import re
from pathlib import Path

from media import checkout

ROOT = Path(__file__).resolve().parents[1]
# The brand kits live in the Skill of the ad, and the manifest of the animation cites their fonts (docs/index.html#kits-de-marca).
KITS = "skills/clipforge-vertical-ad/brands"


def main_checkout(root: Path = ROOT) -> Path:
    """The main checkout of a worktree, where the folders outside Git live (Clips/, models/); `root` itself outside one."""
    return checkout.main_checkout(root) or root


def written(path: Path, root: Path = ROOT) -> str:
    path = Path(os.path.abspath(path))
    for base, prefix in ((root, ""), (Path.home(), "~/")):
        if path.is_relative_to(base):
            return prefix + path.relative_to(base).as_posix()
    return path.as_posix()


def is_url(text: str) -> bool:
    return bool(re.match(r"https?://", text))


def resolve(text: str, root: Path = ROOT) -> Path:
    return root / Path(text).expanduser()
