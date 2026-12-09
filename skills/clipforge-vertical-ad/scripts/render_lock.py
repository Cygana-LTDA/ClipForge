"""Show the shared, single-slot render queue for the current desktop user.

usage: .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/render_lock.py [--status]

One render (build.py base/frames/compose, a --range preview, color_preview.py) runs at a time per
desktop user. The queue code and its rules live in whisper_lock.py. Short jobs (`--range`,
color_preview.py) go before waiting long ones, never preempting the running job and at most
MAX_SHORT_BYPASS in a row past a waiting long job. A full build takes the slot per heavy stage
(BuildTurns), so a short preview can run between two stages of a long build.
"""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

from whisper_lock import LONG, SHORT, enqueue, fifo_turn, release, status  # noqa: F401  (SHORT re-exported)


def queue_path() -> Path:
    override = os.environ.get("CLIPFORGE_RENDER_LOCK_DIR")
    if override:
        return Path(override) / "queue"
    # A user's clones and worktrees must contend for the same slot, including outside the repo.
    local_state = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    return local_state / "ClipForge" / "vertical-ad" / "render-lock" / "queue"


def render_turn(description: str, priority: str = LONG, seniority_ns: int | None = None, poll: float = 2.0,
                replaces: tuple | None = None):
    return fifo_turn(queue_path(), description, poll=poll, label="render_lock",
                     priority=priority, seniority_ns=seniority_ns, replaces=replaces)


class BuildTurns:
    """Render turns per heavy stage of one build, plus the queue wait and processing time of
    every stage (the build's closing summary and, later, a build report).

    Why per stage: a build holding the slot across all of its stages kept four ~90 s range
    previews waiting ~33 min (Cygana, frente A, difficulty 13). Releasing the slot between stages
    is safe because the slot only limits CPU: each workspace has its own files and the build
    keeps its workspace lock (build_cache.workspace_lock) for the whole run, so a job rendering
    in ANOTHER workspace between two stages cannot touch this build's state. Later turns reuse
    the first turn's seniority, so among long jobs the build keeps its place in the queue.

    Between two render stages (`render_turns` tells how many the build will take) the build keeps
    a seat in the queue (whisper_lock: a live ticket it does not wait on): younger long builds
    still wait for it, as when it kept the slot, but short jobs pass it and run in the gap.

    begin()/end() instead of one `with` per stage keeps run_build's stage dispatch unindented;
    used as a context manager, the object closes a turn or seat left open by an exception.
    With description=None nothing is locked (direct run_build calls in tests)."""

    def __init__(self, description: str | None = None, priority: str = LONG, poll: float = 2.0,
                 render_turns: int = 0):
        self.description = description
        self.priority = priority
        self.poll = poll
        self.render_turns = render_turns
        self.seniority_ns: int | None = None
        self.stages: list[dict] = []          # {"stage", "queueS", "runS", "render"} in run order
        self._cm = None
        self._seat = None                     # (name, fh) from whisper_lock.enqueue
        self._taken = 0
        self._current: dict | None = None
        self._started = 0.0

    def begin(self, stage: str, render: bool) -> None:
        """Start timing `stage`; a render stage first waits for (and then holds) the slot."""
        self.end()
        self._current = {"stage": stage, "queueS": 0.0, "runS": 0.0, "render": render}
        if render and self.description is not None:
            seat, self._seat = self._seat, None   # fifo_turn releases it once its ticket exists
            cm = render_turn(f"{self.description}: {stage}", self.priority, self.seniority_ns, self.poll,
                             replaces=seat)
            turn = cm.__enter__()
            self._cm = cm
            self._taken += 1
            if self.seniority_ns is None:
                self.seniority_ns = turn.seniority_ns
            self._current["queueS"] = turn.wait_s
        self._started = time.monotonic()

    def end(self, exc_info=(None, None, None)) -> None:
        """Stop timing the current stage and release its render turn, if any."""
        if self._current is None:
            return
        cur, self._current = self._current, None
        cur["runS"] = time.monotonic() - self._started
        self.stages.append(cur)
        cm, self._cm = self._cm, None
        if cm is None:
            return
        if exc_info[0] is None and self._taken < self.render_turns:
            # take the seat before the turn's ticket goes, so the build never leaves the queue
            self._seat = enqueue(queue_path(), f"{self.description}: entre etapas", "render_lock",
                                 self.priority, self.seniority_ns)
        cm.__exit__(*exc_info)

    def close(self) -> None:
        seat, self._seat = self._seat, None
        if seat is not None:
            release(queue_path(), *seat)

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        try:
            self.end(exc_info)
        finally:
            self.close()
        return False

    @property
    def queue_s(self) -> float:
        return sum(s["queueS"] for s in self.stages)

    def summary(self) -> str:
        """e.g. "fila 12 s · base 40 s · frames 31 s · compose 25 s"."""
        return " · ".join([f"fila {self.queue_s:.0f} s", *(f"{s['stage']} {s['runS']:.0f} s" for s in self.stages)])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--status", action="store_true", help="list the queue and exit (the default)")
    ap.parse_args(argv)
    return status(queue_path(), "render_lock")


if __name__ == "__main__":
    raise SystemExit(main())
