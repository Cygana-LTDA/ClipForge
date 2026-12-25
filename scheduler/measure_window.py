"""scheduler.py --measure: a clean measurement, that never holds the queue while it waits
(docs/index.html#agendador-regras, «Medições»).

It waits, without the lock, for a moment with nothing running and nobody waiting in the machine queue. Only then it takes
heavy-measure.lock, looks again (a job may have started in between) and runs the command. Before 24/12/2026 it took the
lock first and waited for the running jobs to end: nothing new started for up to 15 minutes, 24 minutes of that day.

Several measurements that wait share the window: whoever ends hands the lock to the next one, by writing its pid in the
file, so no job starts between the two. The window closes after WINDOW_S, and a command longer than its `hold_s` goes on
without the lock: the row then says for how long it was alone.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import jobqueue as jq
import scheduler

WARN_S = 10 * 60.0          # without a window for this long: says so, and says it again
QUIET_S = 20.0              # with the lock in hand, how long a job that had just started may keep it
HOLD_S = 5 * 60.0           # how long one command may hold the machine
WINDOW_S = 10 * 60.0        # how long the measurements that follow one another may hold it, all together


def queue_now() -> list[str]:
    """Who is using the machine or waiting for it. A job this process runs inside does not count, nor who waits inside
    another measurement: that one has the lock."""
    mine = os.environ.get(scheduler.HELD_ENV, "").strip()
    waiting = [j.describe() for j in scheduler.live_jobs(scheduler.scheduler_dir() / "queue")
               if j.state != "running" and j.name != mine]
    return scheduler.running_now() + waiting


def _mine(holder: dict | None) -> bool:
    return holder is not None and holder.get("owner") == scheduler.MEASURE_OWNER and holder.get("pid") == os.getpid()


def _record(pid: int, since: float) -> dict:
    started = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return {"owner": scheduler.MEASURE_OWNER, "pid": pid, "startedAt": started, "windowSince": since}


def let_go() -> None:
    """Give the lock back, only while it is this process's."""
    if _mine(scheduler._read_measure_lock()):
        scheduler._try_delete(scheduler.measure_lock_path(), attempts=50)


def hand_over(folder: Path, me: str) -> None:
    """The lock to the next measurement in line, while the window is open; else back to the queue."""
    holder = scheduler._read_measure_lock()
    if not _mine(holder):
        return
    following = [t for t in jq.live_tickets(folder, "medição") if t.name != me and t.pid.isdigit()]
    since = holder.get("windowSince") or time.time()
    if following and time.time() - since < WINDOW_S:
        scheduler._write_json_atomic(scheduler.measure_lock_path(), _record(int(following[0].pid), since))
    else:
        let_go()


def _take(folder: Path, me: str, poll: float) -> None:
    path = scheduler.measure_lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    started = warned = time.monotonic()
    empty, said = 0, None
    while True:
        holder = scheduler._read_measure_lock()
        if holder is not None and not _mine(holder):
            if scheduler._holder_gone(holder) and scheduler.reclaim_lock(path, holder):
                continue
            busy = [f"medição de {holder.get('owner', '?')} (pid {holder.get('pid', '?')}, desde {holder.get('startedAt') or '?'})"
                    + ("" if scheduler.measure_lock_holder() else f": tem mais de 3 h, confira se morreu e apague {path} à mão")]
        elif holder is None:
            line = jq.live_tickets(folder, "medição")
            busy = queue_now() if not line or line[0].name == me else ["outra medição à frente"]
        else:
            busy = []                                       # handed over by the measurement before this one
        empty = 0 if busy else empty + 1
        if holder is None and empty >= 2:
            try:
                with open(path, "x", encoding="utf-8") as f:
                    f.write(json.dumps(_record(os.getpid(), time.time())) + "\n")
            except FileExistsError:
                continue
            holder = scheduler._read_measure_lock()
        if _mine(holder):
            if scheduler.wait_quiet(poll, QUIET_S):
                return
            let_go()                                        # somebody started just before the lock: it goes first
            empty = 0
        now = time.monotonic()
        if busy and busy != said and said is None:
            jq._say(f"[medição] espero a fila ficar vazia, sem segurar ninguém: {'; '.join(busy)}")
            said = busy
        if now - warned >= WARN_S:
            warned = now
            jq._say(f"[medição] a fila não esvaziou em {(now - started) / 60:.0f} min ({'; '.join(busy) or 'trabalhos novos'}). "
                    "Continuo esperando, sem segurar ninguém. Para medir agora, com vizinhos: scheduler.py --measure-turn "
                    "-- <comando>")
        time.sleep(poll)


@contextmanager
def window(command: str, poll: float = 2.0):
    """The machine for one measurement. Yields the lock's record. Inside a process that already holds the lock (a
    benchmark around this one) nothing is taken."""
    holder = scheduler._read_measure_lock()
    if holder is not None and scheduler._own_holder(holder):
        scheduler.wait_quiet(poll)
        yield holder
        return
    folder = scheduler.scheduler_dir() / "measure"
    folder.mkdir(parents=True, exist_ok=True)
    name, _ = scheduler._new_name(jq.LONG, None)
    ticket = scheduler._create_locked(folder / name, command[:300])
    try:
        _take(folder, name, poll)
        try:
            yield scheduler._read_measure_lock()
        finally:
            hand_over(folder, name)
    finally:
        jq._unlock(ticket)
        ticket.close()
        scheduler._try_delete(folder / name, attempts=50)


def measure(cmd: list[str], every: float = 0.5, out=None, poll: float = 2.0, hold_s: float = HOLD_S) -> int:
    with window(subprocess.list2cmdline(cmd), poll) as held:
        return scheduler._measure(cmd, every, out, held.get("pid"), hold_s if _mine(held) else None, let_go)
