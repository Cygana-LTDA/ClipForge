"""Show the machine's render queue: CPU and GPU slots shared by the scripts and the API.

usage: .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/render_lock.py [--status]

F1.5 (docs/modulo-cenario-3d.md §7.11): this file is a facade with its old interface. A render turn
(build.py base/frames/compose, a --range preview, color_preview.py) is a turn of the machine
scheduler (scheduler.py, kind `vertical-ad-render`): without machine.json one heavy job runs at a
time on the machine, scripts and API together (rule 1); with it, as many as the slots and the
measured use allow. Short jobs (`--range`, color_preview.py) go before waiting long ones, never
preempting the running job and at most MAX_SHORT_BYPASS in a row past a waiting job. A full build
takes the slot per heavy stage (BuildTurns), so a short preview can run between two stages of a
long build.

The render queue folder (`queue_path`, $CLIPFORGE_RENDER_LOCK_DIR or
%LOCALAPPDATA%\\ClipForge\\vertical-ad\\render-lock) is kept as the bridge for older copies of this
script in other clones and worktrees: every machine job keeps a live ticket there, so they wait as
before (scheduler.py, step 2).

`kind` (optional, default `vertical-ad-render`): the job-resources.json row the turn asks the
scheduler for. The Cenário 3D render (scene3d/render/queue.py) passes `blender-preview` or
`blender-cycles` so its Blender jobs reserve the GPU; every older caller keeps the default and
behaves as before. A kind missing from the table counts as the whole machine (scheduler.py).
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import scheduler
from jobqueue import LONG, SHORT, enqueue, fifo_turn, release, status  # noqa: F401  (re-exported, interface before F1.5)

KIND = "vertical-ad-render"        # default kind of a turn; callers may pass another (module docstring)


def queue_path() -> Path:
    # A user's clones and worktrees must contend for the same slot, including outside the repo.
    return scheduler.render_lock_dir() / "queue"


def render_turn(description: str, priority: str = LONG, seniority_ns: int | None = None, poll: float = 2.0,
                replaces: "scheduler.Seat | None" = None, stage: str | None = None, estimate_s: float | None = None,
                kind: str = KIND):
    return scheduler.machine_turn(kind, description, priority=priority, seniority_ns=seniority_ns, poll=poll,
                                  label="render_lock", replaces=replaces, stage=stage, estimate_s=estimate_s)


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
    a seat in the machine queue (scheduler.enqueue_seat: a live ticket it does not wait on):
    younger long builds still wait for it, as when it kept the slot, but short jobs pass it and
    run in the gap. Each turn declares the build's remaining time (render stages left x the median
    stage time of the local history), the order key of the scheduler.

    begin()/end() instead of one `with` per stage keeps run_build's stage dispatch unindented;
    used as a context manager, the object closes a turn or seat left open by an exception.
    With description=None nothing is locked (direct run_build calls in tests). `kind` is the
    scheduler kind of every turn and seat of the build (module docstring)."""

    def __init__(self, description: str | None = None, priority: str = LONG, poll: float = 2.0,
                 render_turns: int = 0, kind: str = KIND):
        self.description = description
        self.kind = kind
        self.priority = priority
        self.poll = poll
        self.render_turns = render_turns
        self.seniority_ns: int | None = None
        self.stages: list[dict] = []          # {"stage", "queueS", "runS", "render"} in run order
        self._cm = None
        self._seat = None                     # scheduler.Seat between two render stages
        self._taken = 0
        self._current: dict | None = None
        self._started = 0.0

    def _remaining_s(self) -> float | None:
        per_stage = scheduler.history_estimate(scheduler.scheduler_dir(), self.kind)
        left = max(1, self.render_turns - self._taken)
        return per_stage * left if per_stage is not None else None

    def begin(self, stage: str, render: bool) -> None:
        """Start timing `stage`; a render stage first waits for (and then holds) the slot."""
        self.end()
        self._current = {"stage": stage, "queueS": 0.0, "runS": 0.0, "render": render}
        if render and self.description is not None:
            seat, self._seat = self._seat, None   # machine_turn releases it once its ticket exists
            cm = render_turn(f"{self.description}: {stage}", self.priority, self.seniority_ns, self.poll,
                             replaces=seat, stage=stage, estimate_s=self._remaining_s(), kind=self.kind)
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
            self._seat = scheduler.enqueue_seat(self.kind, f"{self.description}: entre etapas", self.priority,
                                                self.seniority_ns, self._remaining_s())
        cm.__exit__(*exc_info)

    def close(self) -> None:
        seat, self._seat = self._seat, None
        scheduler.release_seat(seat)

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
    ap.add_argument("--status", action="store_true", help="slots, measured use, queue and waits (the default)")
    ap.parse_args(argv)
    return scheduler.status()


if __name__ == "__main__":
    raise SystemExit(main())
