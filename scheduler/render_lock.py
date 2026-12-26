"""Show the machine's render queue: CPU and GPU slots shared by the scripts and the API.

usage: .venv/Scripts/python.exe scheduler/render_lock.py [--status]

F1.5 (docs/index.html#agendador-regras): this file is a facade with its old interface. A render turn
(build.py base/frames/compose, a --range preview, color_preview.py) is a turn of the machine
scheduler (scheduler.py, kind `vertical-ad-render`): without machine.json one heavy job runs at a
time on the machine, scripts and API together (rule 1); with it, as many as the slots and the
measured use allow. Short jobs (`--range`, color_preview.py) go before waiting long ones, never
preempting the running job and at most MAX_SHORT_BYPASS in a row past a waiting job. A full build
takes the slot per heavy stage (BuildTurns), so a short preview can run between two stages of a
long build.

F3.5 (docs/index.html#fila-recursos, «Troca de vez entre pedaços»): BuildTurns is the hand-over
between pieces of every long job, the build's stages and the Cenário 3D's Blender sessions alike.
Its seat carries the remaining time measured in this run (pieces left x the time per piece), so a
waiting job that ends sooner also passes it, and it gives way at most MAX_SHORT_BYPASS (3) times in
a row: after that it keeps the slots for the next piece and the count starts again.

The render queue folder (`queue_path`, $CLIPFORGE_RENDER_LOCK_DIR or
%LOCALAPPDATA%\\ClipForge\\vertical-ad\\render-lock) is kept as the bridge for older copies of this
script in other clones and worktrees: every machine job keeps a live ticket there, so they wait as
before (scheduler.py, step 2).

`kind` (optional, default `vertical-ad-render`): the job-resources.json row the turn asks the
scheduler for. The Cenário 3D render (scene3d/render/queue.py) passes `blender-preview` or
`blender-cycles` so its Blender jobs reserve the GPU; every older caller keeps the default and
behaves as before. A kind missing from the table counts as the whole machine (scheduler.py).

`declare` (optional, {"ramMiB", "vramMiB"}): the job's own peaks, replacing the row's ceiling
(scheduler.resolve_need). The Cenário 3D gives them from the room's budget, so a small room's
preview fits beside a build while a big room still asks for (about) the whole ceiling. The build's
stages need nothing here: each turn passes its stage, and the row's `stages` (job-resources.json v2)
give the measured declaration of base, frames and compose.

`memory_label` (optional): another work of the same row and stage, which learns its memory apart
(docs/index.html#reserva-de-memoria), as the few frames of color_preview.py beside the build's.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import scheduler
from jobqueue import LONG, SHORT, _say, enqueue, fifo_turn, max_short_bypass, release, status  # noqa: F401  (re-exported, interface before F1.5)

KIND = "vertical-ad-render"        # default kind of a turn; callers may pass another (module docstring)


def queue_path() -> Path:
    # A user's clones and worktrees must contend for the same slot, including outside the repo.
    return scheduler.render_lock_dir() / "queue"


def render_turn(description: str, priority: str = LONG, seniority_ns: int | None = None, poll: float = 2.0,
                replaces: "scheduler.Seat | None" = None, stage: str | None = None, estimate_s: float | None = None,
                kind: str = KIND, pieces: dict | None = None, declare: dict | None = None, memory_label: str | None = None):
    return scheduler.machine_turn(kind, description, priority=priority, seniority_ns=seniority_ns, poll=poll,
                                  label="render_lock", replaces=replaces, stage=stage, estimate_s=estimate_s,
                                  pieces=pieces, declare=declare, memory_label=memory_label)


def remaining_estimate(measured_s: list[float], weights: list[float], done: int, estimate_s: float | None = None,
                       per_turn_history_s: float | None = None) -> float | None:
    """Remaining seconds of a job in pieces after `done` of them (F3.5, docs/index.html#fila-recursos).

    - With pieces measured in this run: the time measured per unit of weight x the weight left. With
      equal weights this is «pieces left x the time measured per piece»; the Cenário 3D weighs each
      Blender session by its frames, so a short take after a long one is not counted as long.
    - Before the first piece ends: `estimate_s` (the job's own forecast for all the pieces, e.g. the
      F0 seconds per frame) scaled to the weight left, else the history median per turn x pieces left
      (the F1.5 estimate), else None (unknown: last among the long jobs).
    The current piece counts as left: at a turn's start it has not been measured yet. At least one
    piece is always left, so a job is never estimated at 0 s while it still holds a turn."""
    weights = list(weights) or [1.0]
    done = max(0, min(done, len(weights)))
    left_w = sum(weights[done:]) or weights[-1]
    left_n = max(1, len(weights) - done)
    measured = measured_s[:done]
    if measured and sum(weights[:len(measured)]) > 0:
        return sum(measured) / sum(weights[:len(measured)]) * left_w
    if estimate_s is not None:
        return estimate_s * left_w / sum(weights)
    return per_turn_history_s * left_n if per_turn_history_s is not None else None


def max_cessions() -> int:
    """Hand-overs in a row a job in pieces accepts before it keeps the slots for its next piece: the
    starvation guard's MAX_SHORT_BYPASS (3, env CLIPFORGE_QUEUE_MAX_SHORT_BYPASS),
    docs/index.html#fila-recursos («Ordem»)."""
    return max_short_bypass()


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
    run in the gap. Each turn and seat declares the job's remaining time (`remaining_estimate`:
    pieces left x the time measured per piece in this run; before the first piece, `estimate_s`
    or the local history), the order key of the scheduler, so a waiting job that ends sooner
    passes the seat too (F3.5). `weights` (one per render turn) weighs unequal pieces, e.g. the
    frames of each Blender session of the Cenário 3D.

    Hand-overs are capped (F3.5): a boundary where someone else went first (the next turn did not
    start at its first look, MachineTurn.passed, or another job's `start` line is in the scheduler
    history since the boundary) is one hand-over; after MAX_SHORT_BYPASS (3, env CLIPFORGE_QUEUE_MAX_SHORT_BYPASS) in a row, the
    next boundary keeps the turn for the next render stage instead of leaving a seat, writes a
    `hold` line in the scheduler history and starts the count again. A stage is never interrupted
    and nothing is paused (rule 5): only the boundary decides.

    begin()/end() instead of one `with` per stage keeps run_build's stage dispatch unindented;
    used as a context manager, the object closes a turn or seat left open by an exception.
    With description=None nothing is locked (direct run_build calls in tests). `kind` is the
    scheduler kind of every turn and seat of the build (module docstring)."""

    def __init__(self, description: str | None = None, priority: str = LONG, poll: float = 2.0,
                 render_turns: int = 0, kind: str = KIND, weights: list[float] | None = None,
                 estimate_s: float | None = None, declare: dict | None = None, memory_label: str | None = None):
        if weights is not None and (len(weights) != render_turns or any(w < 0 for w in weights)):
            raise ValueError("weights: one non-negative weight per render turn")
        self.description = description
        self.kind = kind
        self.priority = priority
        self.poll = poll
        self.render_turns = render_turns
        self.weights = list(weights) if weights is not None else None
        self.estimate_s = estimate_s
        self.declare = scheduler.check_declare(declare)    # every turn and seat of the job (module docstring)
        self.memory_label = memory_label
        self.seniority_ns: int | None = None
        self.stages: list[dict] = []          # {"stage", "queueS", "runS", "render"} in run order
        self.cessions = 0                     # hand-overs in a row at the boundaries (F3.5)
        self.handovers: list[dict] = []       # one per boundary: {"after", "ceded" | "held"}
        self._cm = None
        self._turn = None                     # the MachineTurn of _cm
        self._held = None                     # (cm, turn) kept across a boundary after the cap
        self._seat = None                     # scheduler.Seat between two render stages
        self._taken = 0
        self._boundary_ns = 0                 # time.time_ns() when the last piece's turn ended
        self._tickets: set[str | None] = set()   # the turns this job already had
        self._current: dict | None = None
        self._started = 0.0

    def _remaining_s(self) -> float | None:
        measured = [s["runS"] for s in self.stages if s["render"]]
        weights = self.weights or [1.0] * max(1, self.render_turns)
        history = None
        if not measured[:self._taken] and self.estimate_s is None:
            history = scheduler.history_estimate(scheduler.scheduler_dir(), self.kind)
        return remaining_estimate(measured, weights, self._taken, self.estimate_s, history)

    def _pieces(self) -> dict:
        return {"done": self._taken, "left": max(0, self.render_turns - self._taken), "cessions": self.cessions}

    def begin(self, stage: str, render: bool) -> None:
        """Start timing `stage`; a render stage first waits for (and then holds) the slot."""
        self.end()
        self._current = {"stage": stage, "queueS": 0.0, "runS": 0.0, "render": render}
        if render and self.description is not None:
            if self._held is not None:
                # the cap was reached at the last boundary: this stage runs inside the kept turn, and declares its own need
                (self._cm, self._turn), self._held = self._held, None
                getattr(self._turn, "next_piece", lambda stage: None)(stage)
                self._taken += 1
                self._started = time.monotonic()
                return
            seat, self._seat = self._seat, None   # machine_turn releases it once its ticket exists
            boundary = self._taken > 0
            cm = render_turn(f"{self.description}: {stage}", self.priority, self.seniority_ns, self.poll,
                             replaces=seat, stage=stage, estimate_s=self._remaining_s(), kind=self.kind,
                             pieces=self._pieces(), declare=self.declare, memory_label=self.memory_label)
            turn = cm.__enter__()
            self._cm, self._turn = cm, turn
            if boundary:
                # gave way at this boundary: the turn did not start at its first look, or another job's
                # start is in the history since the boundary (it ran while the seat was being released).
                # The clock of Windows moves in steps of up to 16 ms: a piece shorter than one step starts
                # and ends at the same instant as its boundary, so this job's own turns never count.
                ticket = getattr(turn, "ticket", None)
                passed = bool(getattr(turn, "passed", False)) or any(
                    r.get("ticket") not in self._tickets for r in scheduler.started_since(self._boundary_ns, ticket))
                self.cessions = self.cessions + 1 if passed else 0
                self.handovers.append({"after": self._taken, "ceded": passed})
            self._tickets.add(getattr(turn, "ticket", None))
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
        turn, self._turn = self._turn, None
        if cm is None:
            return
        if exc_info[0] is None and self._taken < self.render_turns:
            cap = max_cessions()
            if self.cessions >= cap:
                # F3.5 cap: gave way `cap` times in a row; keep the slots for the next piece (the Blender
                # process of the piece has already ended, so its VRAM is free; only the slot is kept)
                self._held = (cm, turn)
                self.handovers.append({"after": self._taken, "held": True})
                scheduler.note_history({"event": "hold", "ticket": getattr(turn, "ticket", None), "kind": self.kind,
                                        "stage": cur["stage"], "cessions": self.cessions,
                                        "description": f"{self.description}: {cur['stage']}"[:120]})
                _say(f"[render_lock] cedeu a vez {self.cessions} vez(es) seguidas: segue com a vaga para o "
                     f"próximo pedaço ({self.description})")
                self.cessions = 0
                return
            # take the seat before the turn's ticket goes, so the build never leaves the queue
            self._boundary_ns = time.time_ns()
            self._seat = scheduler.enqueue_seat(self.kind, f"{self.description}: entre etapas", self.priority,
                                                self.seniority_ns, self._remaining_s(), pieces=self._pieces(),
                                                declare=self.declare)
        cm.__exit__(*exc_info)

    def close(self) -> None:
        seat, self._seat = self._seat, None
        held, self._held = self._held, None
        try:
            if held is not None:
                held[0].__exit__(None, None, None)
        finally:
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
