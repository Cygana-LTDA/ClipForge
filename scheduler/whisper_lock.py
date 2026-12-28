"""Run a command while holding the machine-wide Whisper queue: at most one transcription at a time.

Why: in a batch (one agent per video, all in parallel) several Whisper `medium` runs at once
saturate the CPU, while one video at a time takes a whole day. The approved batch method
(lote "Originais", 2026-12-01) is "parallel videos, one transcription at a time". Everything
that loads Whisper (speech.transcribe) goes through this wrapper:

  speakers.py, takes.py, review.py (unless --no-transcribe) and build.py when --stages
  includes `words` (or is omitted) without --no-whisper. Run build in two calls: `--stages words`
  through the queue, the remaining stages outside it.

usage (from the repository root):
  .venv/Scripts/python.exe scheduler/whisper_lock.py -- \
      .venv/Scripts/python.exe verticalad/scripts/material/speakers.py RAW --work DIR ...
  .venv/Scripts/python.exe scheduler/whisper_lock.py --audios 12 --media-seconds 95 -- COMMAND ...
  .venv/Scripts/python.exe scheduler/whisper_lock.py --status
  --audios N, --media-seconds S: how many audios the command will transcribe and how long they are in all (one
  of them is enough). The place among the machine's jobs then follows this batch (batch_seconds), not the median
  of the last transcriptions, which put a long batch in the queue as a short one. Without them, the median.
  --model NAME: the model the command loads (medium by default). It gives the time above, and each model learns its own
  memory (docs/index.html#reserva-de-memoria): a run of `small` must not lower what `medium` reserves.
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
import math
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

REPO = Path(__file__).resolve().parents[1]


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
# Whisper pads every audio to whole windows of 30 s, so ten takes of 3 s cost ten windows, not one.
WINDOW_S = 30.0
TAKE_S = 5.0                 # length of an audio nobody measured: a take of an ad
# model: seconds to load it, per window and per second of speech. Measured on 24/12/2026 on the desktop with
# scheduler.py --measure-turn (int8 on the CPU, machine at 66%): eight takes of ~3 s and one speech of 106 s.
COST_S = {"medium": (8.0, 3.5, 0.23), "small": (2.5, 2.2, 0.125)}
# MiB of the weights alone, one byte for each parameter (int8): a turn that took less never opened the model. It waited for a
# transcription that began outside the queue (`-- powershell Wait-Process`), or found the words already in the cache.
WEIGHTS_MIB = {"medium": 730, "small": 230}


def lock_dir(arg: str | None) -> Path:
    return Path(arg or os.environ.get("CLIPFORGE_WHISPER_LOCK_DIR") or DEFAULT_DIR)


def batch_seconds(audios: int | None = None, media_s: float | None = None, model: str = "medium") -> float | None:
    """How long a batch should take, for the order of the machine queue; None when nothing about it is known
    (the caller then gets the median of the last runs)."""
    if audios is None and media_s is None:
        return None
    if (audios is not None and audios < 0) or (media_s is not None and not 0 <= media_s < math.inf):
        raise ValueError(f"lote inválido: {audios} áudio(s), {media_s} s")
    load, window, second = COST_S[model]
    heard = (audios or 0) * TAKE_S if media_s is None else media_s
    windows = max(audios or 0, 1) + int(heard // WINDOW_S)
    return load + window * windows + second * heard


@contextmanager
def _queue_turn(queue: Path, command: str, poll: float = 2.0, label: str = "whisper_lock",
                priority: str = LONG, seniority_ns: int | None = None, report_every: float = REPORT_EVERY_S,
                replaces: tuple | None = None):
    """The turn of the Whisper queue. None inside a measurement (scheduler.measuring_tree) or inside a
    turn that holds the whole machine (scheduler.holds_whole_machine): whoever holds the Whisper turn
    there may be waiting for the machine, that is, for this very work to end. The machine still
    serializes its own jobs."""
    if scheduler.measuring_tree() is None and not scheduler.holds_whole_machine():
        if os.environ.get(scheduler.MEASURE_TURN_ENV) and jobqueue.held_turn(queue) is None:
            # the measured command already has a machine slot: waiting here for who waits for that slot never ends
            raise SystemExit("[whisper_lock] a medição avulsa tomou a máquina antes da fila do Whisper. Ponha a fila por "
                             "fora: whisper_lock.py -- <python> scheduler/scheduler.py --measure-turn --kind whisper-script "
                             "-- <comando>")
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
              replaces: tuple | None = None, estimate_s: float | None = None, model: str = "medium"):
    """The Whisper queue turn of jobqueue.fifo_turn (same arguments, same Turn), then a CPU slot of
    the machine scheduler, held until the block exits (module docstring for the order). `estimate_s`:
    batch_seconds of what will be heard. `model`: what the block loads; its memory is learnt apart."""
    with _queue_turn(queue, command, poll, label, priority, seniority_ns, report_every, replaces) as turn:
        with scheduler.machine_turn(MACHINE_KIND, command, priority=priority, poll=poll, label=label,
                                    nested=True, report_every=report_every, estimate_s=estimate_s, memory_label=model,
                                    least_mib=WEIGHTS_MIB.get(model, 0)):
            yield turn


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lock-dir", help=f"shared lock folder (default: {DEFAULT_DIR})")
    ap.add_argument("--poll", type=float, default=2.0, help="seconds between queue checks")
    ap.add_argument("--status", action="store_true", help="list the queue and exit")
    ap.add_argument("--log", help="queue progress to `stdout` or appended to this file instead of stderr "
                                  f"(sets ${LOG_ENV} for the command too)")
    ap.add_argument("--audios", type=int, help="how many audios the command will transcribe (its place in the queue)")
    ap.add_argument("--media-seconds", type=float, help="how long those audios are in all, in seconds")
    ap.add_argument("--model", choices=sorted(COST_S), default="medium",
                    help="the model the command loads, for its time and its memory (default: medium)")
    ap.add_argument("--class", dest="job_class", metavar="CLASSE",
                    help=f"{', '.join(scheduler.CLASSES)}: its place in the machine queue, and of what the command "
                         f"queues (sets ${scheduler.CLASS_ENV})")
    ap.add_argument("command", nargs=argparse.REMAINDER, help="-- command [args...]")
    args = ap.parse_args(argv)
    scheduler.declare_class(ap, args.job_class)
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
    try:
        estimate = batch_seconds(args.audios, args.media_seconds, args.model)
    except ValueError as error:
        ap.error(str(error))
    # CreateProcess does not resolve a relative path written with "/" (.venv/Scripts/python.exe).
    cmd[0] = str(Path(cmd[0]).resolve()) if Path(cmd[0]).exists() else (shutil.which(cmd[0]) or cmd[0])

    try:
        with _queue_turn(queue, subprocess.list2cmdline(cmd), args.poll) as turn:
            with scheduler.machine_turn(MACHINE_KIND, subprocess.list2cmdline(cmd), poll=args.poll,
                                        label="whisper_lock", nested=True, estimate_s=estimate,
                                        memory_label=args.model, least_mib=WEIGHTS_MIB[args.model]) as machine:
                # the command (ingest.py, or a build that queues by itself) runs inside both turns
                env = {**os.environ, HELD_ENV: turn.ticket}
                if machine.ticket:
                    env[scheduler.HELD_ENV] = machine.ticket
                code = subprocess.call(cmd, env=env)
                machine.failed = code != 0
                return code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
