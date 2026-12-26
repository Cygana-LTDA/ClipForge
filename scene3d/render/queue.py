"""The render queue of the machine, through the PUBLIC interface of `scheduler/render_lock.py`
(docs/index.html#cenario-3d-render).

Only `render_turn(description, priority, kind=)`, `BuildTurns(description, priority,
render_turns=n, kind=, weights=, estimate_s=)` with begin()/end()/close(), `SHORT` and `LONG` are
used: F1.5 rewrites the queue behind that interface (scheduler.py), so nothing here reaches inside it.

`kind` is the row of the scheduler's job-resources.json (KINDS below): Workbench and EEVEE run as
`blender-preview`, Cycles as `blender-cycles`, so the scheduler reserves the GPU for them (the
default `vertical-ad-render` of render_lock is a CPU-only job and would let a second GPU job in).

- A preview (registry.PROFILES `queue: short`: N1-N5) is one short job: it goes before waiting
  long jobs, never preempting the running one.
- A long render (N6, N7) takes one turn per Blender session (one or more takes, render/sessions.py),
  like a build takes one per stage, and keeps its seat in between, so a preview can run between two
  sessions and the long render keeps its place among the long jobs.
- Declaration (docs/index.html#agendador-regras): Workbench and EEVEE declare the RAM and VRAM of the
  rooms they render (registry.scheduler_declaration, from the budget the validator computes) instead of
  the `blender-preview` row's ceiling, which is sized for a room at the budget limit; Cycles keeps the
  row. `declare` goes to render_lock (and from there to scheduler.resolve_need).
- F3.5 (docs/index.html#fila-recursos): the Blender process ends with its session, so the VRAM is
  free when the seat is taken; the seat carries the remaining time (frames left x the seconds per
  frame measured in this run, the F0 forecast before the first session), so a waiting job that ends
  sooner also goes first, and BuildTurns gives way at most 3 times in a row. A session is never
  interrupted.

The queue folders follow render_lock: $CLIPFORGE_RENDER_LOCK_DIR and, since F1.5,
$CLIPFORGE_SCHEDULER_DIR; tests point both at private folders.
"""
from __future__ import annotations

import sys
from contextlib import contextmanager, nullcontext
from pathlib import Path

SCHEDULER = Path(__file__).resolve().parents[2] / "scheduler"

# Scheduler kind per render engine (registry.PROFILES `engine`): N1, N2, N3 and N6 are previews and
# drafts on the GPU, N4, N5 and N7 the Cycles proof, segment and delivery. Both rows exist in
# scheduler/job-resources.json; a new engine needs a row here.
KINDS = {"workbench": "blender-preview", "eevee": "blender-preview", "cycles": "blender-cycles"}


def kind_for(profile: dict) -> str:
    return KINDS[profile["engine"]]


def declaration(profile: dict, budgets: list[dict]) -> dict | None:
    """{"ramMiB", "vramMiB"} of a Blender job on these rooms' budgets, or None (the table row): module docstring."""
    from scene3d.validate.registry import scheduler_declaration
    return scheduler_declaration(profile["engine"], budgets)


def render_lock():
    """The render_lock module of the scheduler (its files import each other as top-level modules)."""
    if str(SCHEDULER) not in sys.path:
        sys.path.insert(0, str(SCHEDULER))
    import render_lock as rl
    return rl


def utf8_stdio() -> None:
    """UTF-8 on stdout and stderr whatever the pipe says (cp1252 on Windows): the same helper the
    queue's own command line uses. First line of the `main` of a command that prints in Portuguese."""
    render_lock()       # puts the scheduler's folder on the path
    import jobqueue
    jobqueue.utf8_stdio()


@contextmanager
def short_turn(description: str, kind: str, enabled: bool = True, declare: dict | None = None, stage: str | None = None,
               memory_label: str | None = None):
    """`stage` keeps the times of a job apart from the others of its kind in the machine's history. `memory_label` keeps its
    memory apart (docs/index.html#reserva-de-memoria): a mask or a light probe says little of a render of the same room."""
    if not enabled:
        yield None
        return
    rl = render_lock()
    extra = {k: v for k, v in (("declare", declare), ("stage", stage), ("memory_label", memory_label)) if v is not None}
    with rl.render_turn(description, rl.SHORT, kind=kind, **extra) as turn:
        yield turn


class LongTurns:
    """One turn per Blender session of a long render, keeping the seat between sessions. `frames`
    (one count per session) weighs the remaining-time estimate and `estimate_s` is the F0 forecast
    of all the sessions (render/sessions.py)."""

    def __init__(self, description: str, chunks: int, kind: str, enabled: bool = True,
                 frames: list[int] | None = None, estimate_s: float | None = None, declare: dict | None = None):
        self.enabled = enabled and chunks > 0
        if self.enabled:
            rl = render_lock()
            extra = {"declare": declare} if declare is not None else {}
            self.turns = rl.BuildTurns(description, rl.LONG, render_turns=chunks, kind=kind,
                                       weights=[float(n) for n in frames] if frames is not None else None,
                                       estimate_s=estimate_s, **extra)
        self.waits: list[float] = []

    @property
    def handovers(self) -> list[dict]:
        """What happened at each boundary between sessions (BuildTurns.handovers)."""
        return list(getattr(self.turns, "handovers", [])) if self.enabled else []

    def chunk(self, stage: str):
        if not self.enabled:
            return nullcontext()
        return _Stage(self, stage)

    def close(self) -> None:
        if self.enabled:
            self.turns.end()
            self.turns.close()


class _Stage:
    def __init__(self, owner: LongTurns, stage: str):
        self.owner = owner
        self.stage = stage

    def __enter__(self):
        self.owner.turns.begin(self.stage, render=True)
        return self

    def __exit__(self, *exc):
        self.owner.turns.end(exc)
        self.owner.waits.append(self.owner.turns.stages[-1]["queueS"])
        return False
