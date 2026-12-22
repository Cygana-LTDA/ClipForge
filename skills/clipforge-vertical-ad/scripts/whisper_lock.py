"""Run a command while holding the machine-wide Whisper queue: at most one transcription at a time.

Why: in a batch (one agent per video, all in parallel) several Whisper `medium` runs at once
saturate the CPU, while one video at a time takes a whole day. The approved batch method
(lote "Originais", 2026-12-01) is "parallel videos, one transcription at a time". Everything
that loads Whisper (adlib.transcribe) goes through this wrapper:

  speakers.py, takes.py, review.py (unless --no-transcribe) and build.py when --stages
  includes `words` (or is omitted) without --no-whisper. Run build in two calls: `--stages words`
  through the queue, the remaining stages outside it.

usage (from the repository root):
  .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/whisper_lock.py -- \
      .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/speakers.py RAW --work DIR ...
  .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/whisper_lock.py --status
  --log stdout | --log FILE: the queue progress (stderr by default) goes to stdout or to FILE, also
  for the wrapped command's own render turns (Windows PowerShell 5.1 shows stderr as errors).

F1.5 (docs/index.html#agendador-regras): this file is a facade. The queue code and its rules live in
jobqueue.py (tickets, order, starvation guard, seats, re-entry); the machine slots live in
scheduler.py. `fifo_turn` keeps its interface and now takes two turns, always in this order:
1. the Whisper queue of `queue` (one transcription at a time, same folder and rules as before);
2. a CPU slot of the machine scheduler (kind `whisper-script` of job-resources.json), so a
   transcription never runs beside a build, a Blender render or an API job beyond what the
   machine profile allows.
Whisper first, machine second, never the other way round: a job never holds a machine slot while
waiting for the Whisper queue, so the two queues cannot wait on each other (no impasse). The wrapped
command gets both tickets ($CLIPFORGE_WHISPER_LOCK_HELD and $CLIPFORGE_SCHEDULER_HELD) and runs its
own turns of either queue inside the parent's (jobqueue «Re-entry», scheduler «Re-entry»).

Lock dir: --lock-dir, else $CLIPFORGE_WHISPER_LOCK_DIR, else `artifacts/vertical-ad/_whisper-lock`
of the MAIN checkout (git-ignored), from a worktree too: one queue per clone, the folder older
copies of this script in the main checkout already use. Every caller must use the same directory.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import jobqueue
import scheduler
# Re-exported: callers and tests use these names from whisper_lock (the interface before F1.5).
from jobqueue import (  # noqa: F401
    HELD_ENV, IMPASSE_HINT, LOCK_OFFSET, LOG_ENV, LONG, MAX_SHORT_BYPASS, PRIORITY_PT, REPORT_EVERY_S, SHORT,
    STALE_GRACE_S, Ticket, Turn, _is_stale, _parent_pids, _pid, _say, _ticket_ns, _try_lock, _unlock, ahead_of,
    ancestors, bypass_count, enqueue, held_turn, impasses, live_ahead, live_tickets, max_short_bypass, order_key,
    parse_ticket, queue_view, read_running, release, shorts_first, status,
)

REPO = Path(__file__).resolve().parents[3]


def main_checkout(repo: Path) -> Path:
    """The main checkout when `repo` is a git worktree (its `.git` is a file that points into the main
    `.git`), else `repo`. Read from the files, with no git process."""
    pointer = repo / ".git"
    try:
        text = pointer.read_text(encoding="utf-8").strip() if pointer.is_file() else ""
        if not text.startswith("gitdir:"):
            return repo
        git_dir = repo / text.removeprefix("gitdir:").strip()
        common = (git_dir / (git_dir / "commondir").read_text(encoding="utf-8").strip()).resolve()
    except (OSError, ValueError):               # a submodule has no commondir
        return repo
    return common.parent if common.name == ".git" else repo


DEFAULT_DIR = main_checkout(REPO) / "artifacts" / "vertical-ad" / "_whisper-lock"
MACHINE_KIND = "whisper-script"


def lock_dir(arg: str | None) -> Path:
    return Path(arg or os.environ.get("CLIPFORGE_WHISPER_LOCK_DIR") or DEFAULT_DIR)


@contextmanager
def _queue_turn(queue: Path, command: str, poll: float = 2.0, label: str = "whisper_lock",
                priority: str = LONG, seniority_ns: int | None = None, report_every: float = REPORT_EVERY_S,
                replaces: tuple | None = None):
    """The turn of the Whisper queue. None inside a measurement (scheduler.measuring_tree) or inside a
    turn that holds the whole machine (scheduler.holds_whole_machine): whoever holds the Whisper turn
    there may be waiting for the machine, that is, for this very work to end. The machine still
    serializes its own jobs."""
    if scheduler.measuring_tree() is None and not scheduler.holds_whole_machine():
        with jobqueue.fifo_turn(queue, command, poll, label, priority, seniority_ns, report_every, replaces) as turn:
            yield turn
        return
    if replaces is not None:
        jobqueue.release(queue, *replaces)
    turn = jobqueue.Turn("", priority, seniority_ns or time.time_ns(), held=True)
    ran = time.monotonic()
    try:
        yield turn
    finally:
        turn.run_s = time.monotonic() - ran


@contextmanager
def fifo_turn(queue: Path, command: str, poll: float = 2.0, label: str = "whisper_lock",
              priority: str = LONG, seniority_ns: int | None = None, report_every: float = REPORT_EVERY_S,
              replaces: tuple | None = None):
    """The Whisper queue turn of jobqueue.fifo_turn (same arguments, same Turn), then a CPU slot of
    the machine scheduler, held until the block exits (module docstring for the order)."""
    with _queue_turn(queue, command, poll, label, priority, seniority_ns, report_every, replaces) as turn:
        with scheduler.machine_turn(MACHINE_KIND, command, priority=priority, poll=poll, label=label,
                                    nested=True, report_every=report_every):
            yield turn


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lock-dir", help=f"shared lock folder (default: {DEFAULT_DIR})")
    ap.add_argument("--poll", type=float, default=2.0, help="seconds between queue checks")
    ap.add_argument("--status", action="store_true", help="list the queue and exit")
    ap.add_argument("--log", help="queue progress to `stdout` or appended to this file instead of stderr "
                                  f"(sets ${LOG_ENV} for the command too)")
    ap.add_argument("command", nargs=argparse.REMAINDER, help="-- command [args...]")
    args = ap.parse_args(argv)
    if args.log:
        os.environ[LOG_ENV] = args.log if args.log.lower() in ("stdout", "-") else str(Path(args.log).resolve())
    queue = lock_dir(args.lock_dir) / "queue"
    if args.status:
        rc = status(queue, "whisper_lock")
        print("vagas da máquina (CPU, GPU, uso medido): render_lock.py --status")
        return rc

    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not cmd:
        ap.error("informe o comando depois de --")
    # CreateProcess does not resolve a relative path written with "/" (.venv/Scripts/python.exe).
    cmd[0] = str(Path(cmd[0]).resolve()) if Path(cmd[0]).exists() else (shutil.which(cmd[0]) or cmd[0])

    try:
        with _queue_turn(queue, subprocess.list2cmdline(cmd), args.poll) as turn:
            with scheduler.machine_turn(MACHINE_KIND, subprocess.list2cmdline(cmd), poll=args.poll,
                                        label="whisper_lock", nested=True) as machine:
                # the command (ingest.py, or a build that queues by itself) runs inside both turns
                env = {**os.environ, HELD_ENV: turn.ticket}
                if machine.ticket:
                    env[scheduler.HELD_ENV] = machine.ticket
                return subprocess.call(cmd, env=env)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
