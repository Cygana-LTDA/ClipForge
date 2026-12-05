"""Show the shared, single-slot render queue for the current desktop user."""
import os
from pathlib import Path

from whisper_lock import fifo_turn, status


def queue_path() -> Path:
    override = os.environ.get("CLIPFORGE_RENDER_LOCK_DIR")
    if override:
        return Path(override) / "queue"
    # A user's clones and worktrees must contend for the same slot, including outside the repo.
    local_state = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    return local_state / "ClipForge" / "vertical-ad" / "render-lock" / "queue"


def render_turn(description: str):
    return fifo_turn(queue_path(), description, label="render_lock")


if __name__ == "__main__":
    raise SystemExit(status(queue_path()))
