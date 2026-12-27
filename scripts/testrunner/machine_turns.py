"""The place of a run in the machine: the turn of the scheduler and, for the tests that take it, heavy-measure.lock."""
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager, suppress
from datetime import datetime

import jobqueue as jq
import machine_usage
import scheduler
from testrunner import common


@contextmanager
def machine_place(description: str, stage: str | None = None, **need):
    """The machine scheduler's turn of the run (docs/index.html#fila-recursos). Always a long job: a
    test never passes ahead of a preview the user is waiting for. The ticket goes to the children
    (HELD_ENV), so a test that asks this same scheduler runs inside it instead of waiting for it. `stage`
    starts with the suite, which picks its row of `stages` in the table and keys its history; `need` is
    machine_need's, with the seconds this run is expected to take (`estimate_s`)."""
    with scheduler.machine_turn(common.MACHINE_KIND, description, priority=jq.LONG, label="run_tests: máquina",
                                stage=stage, meter=False, **need) as turn:
        yield turn.ticket


@contextmanager
def try_heavy_lock():
    """heavy-measure.lock, without waiting: the pid the children may treat as its holder, or None when someone
    else has it. Yields the measurement around this run when there is one (it already covers the children)."""
    outer = scheduler.measuring_tree()
    if outer is not None:
        yield outer
        return
    path = scheduler.measure_lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    except FileExistsError:
        yield None
        return
    record = {"owner": "run_tests", "pid": os.getpid(), "startedAt": datetime.now().astimezone().isoformat(timespec="milliseconds")}
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(record) + "\n")
    try:
        yield os.getpid()
    finally:
        if scheduler._read_measure_lock() == record:        # never the lock of whoever came after
            scheduler._try_delete(path, attempts=50)


def wait_heavy_lock_free(poll: float = 2.0) -> None:
    """Wait, holding nothing of the machine, until nobody else has heavy-measure.lock."""
    said = None
    while scheduler.measuring_tree() is None and (holder := scheduler._read_measure_lock()) is not None:
        if scheduler.reclaim_lock(scheduler.measure_lock_path(), holder):
            continue
        if holder != said:
            common.say(f"esperando a trava de medição pesada ({holder.get('owner', '?')}, pid {holder.get('pid', '?')}); se o dono "
                       f"morreu e ela não sair, apague {scheduler.measure_lock_path()}")
            said = holder
        time.sleep(poll)


@contextmanager
def heavy_place(description: str, stage: str | None = None, poll: float = 2.0, **need):
    """(machine ticket, pid that holds heavy-measure.lock) for the tests that take that lock themselves (golden
    frames, renderer integration, lint end to end). A test must not wait for it inside the machine turn: its
    holder may be waiting for the machine to get quiet, and the two would wait for each other. So the runner
    takes it for them, only once the machine is its own and without waiting; when someone else has it, the
    machine is given back before waiting. The children get the pid in CLIPFORGE_HEAVY_MEASURE_HELD."""
    while True:
        wait_heavy_lock_free(poll)
        with machine_place(description, stage, **need) as place, try_heavy_lock() as pid:
            if pid is not None:
                yield place, pid
                return
        common.say("a trava de medição pesada foi tomada por outro: devolvi a máquina e volto à fila")


def machine_now(ticket: str) -> dict:
    """For the log: the free memory when the tests began and what else the queue had running."""
    found = {}
    with suppress(Exception):               # only a note about the run
        if memory := machine_usage.memory():
            found["freeMiB"] = round(memory[0] - memory[1])
        found["beside"] = [f"{job.info.get('kind')}: {job.info.get('stage') or ''}".strip(": ")[:60] for job in scheduler.live_jobs(scheduler.scheduler_dir() / "queue")
                           if job.name != ticket and job.state == "running" and job.info][:5]
    return found
