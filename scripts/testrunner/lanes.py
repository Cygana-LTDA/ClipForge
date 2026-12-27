"""The three queues of the test runs and who has the turn in each (docs/index.html#fila-recursos, «Suítes de teste»).
Which lane a run goes to is in reserves.py; the place in the machine, in machine_turns.py."""
from __future__ import annotations

import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import jobqueue as jq
import scheduler
from testrunner import common

LIGHT_S = 60                    # the light lane: this long at most, this much memory, and nothing that renders. It
LIGHT_RAM_MIB = 1000            # takes no slot of the machine, so its size is what keeps it from being a third heavy job
QUICK_LANE_S = 120              # what the quick lane accepts; a run behind it waits about this much per run ahead
QUICK_FIRST_S = 45              # inside the quick lane, these pass ahead
GENERAL_FIRST_S = 300           # inside the general lane, these pass ahead
WAITS_S = 20                    # who waits this long for the machine lets the next of its lane in, and so does
# who runs longer than its lane is for; in the general lane, who runs at all. So two whole suites run together at the
# most there, and only when the scheduler finds room for the second (its limits are not looser for this).
OVERRUNS_S = {common.QUICK: QUICK_LANE_S, common.LIGHT: 2 * LIGHT_S, common.GENERAL: 0}


# A run of seconds used to wait 6 to 14 minutes behind the whole suites of the other agents. The general lane keeps
# the folder of the single queue there was before, so a runner of an older copy is still one at a time with it.
def lane_queue(lane: str, directory: Path | None = None) -> Path:
    base = directory or common.lock_dir()
    return base / "queue" if lane == common.GENERAL else base / lane / "queue"


OUT_OF_THE_LANE = "fora-da-faixa"

# Runs of the quick lane that may wait for the machine out of it, besides the one place that every lane has. With that
# place alone, one that waited for 33 minutes and then ran for 8 kept the next two in the lane, 20 minutes each, and all
# the short ones behind them (24/12/2026). They hold nothing while they wait: the slots of the machine limit who runs.
# The general lane has none: its next whole suite is told what passed meanwhile, and joins the deliveries of the others.
WAITERS_OUT = {common.QUICK: 4}


class LaneTicket(str):
    """The ticket of a lane, with what gives the lane to the next run (None inside the turn of another run)."""
    let_go = None


@contextmanager
def lane_for_who_waits(ticket: str, lane: str, description: str, poll: float = 1.0):
    """Around what a run does in its lane: when it waits for the machine longer than WAITS_S, or runs longer than
    OVERRUNS_S, the lane goes to the next one and this run goes on with the place it has in the machine, which decides
    what runs together. A run of 47 s that needed 1.8 GB held the lane for 6 minutes, in front of one that would have
    fitted; and in the general lane six runs waited 20 minutes with half of the memory free (24/12/2026). One run at a time
    out of each lane, and those of WAITERS_OUT that still wait; and only when somebody waits for something else: the same
    request waits for this one and reuses it. Yields what tells whether the machine was given."""
    clock = {"since": time.monotonic(), "running": False}

    def machine_given(running: bool) -> None:
        clock.update(since=time.monotonic(), running=running)

    let_go = getattr(ticket, "let_go", None)
    if let_go is None:
        yield machine_given
        return
    queue, done = lane_queue(lane), threading.Event()
    folder = queue.parent / OUT_OF_THE_LANE

    def a_place(running: bool):
        """The open and locked file of a free place out of the lane, or None. Who waits leaves for last the one place that
        serves who runs too, and that older copies of this file know."""
        extra = [] if running else [f"-{n}" for n in range(2, 2 + WAITERS_OUT.get(lane, 0))]
        for name in (*extra, ""):
            handle = open(folder.parent / f"{OUT_OF_THE_LANE}{name}.lock", "a+b")
            if jq._try_lock(handle):
                return handle
            handle.close()
        return None

    def watch() -> None:
        while not done.wait(poll):
            running, limit = clock["running"], OVERRUNS_S[lane] if clock["running"] else WAITS_S
            if time.monotonic() - clock["since"] < limit or not any(
                    t.name != ticket and jq._description(t, 10000) != " ".join(description.split()) for t in jq.live_tickets(queue)):
                continue
            folder.mkdir(parents=True, exist_ok=True)
            if (place := a_place(running)) is None:
                continue
            with place:
                try:
                    # the ticket goes on existing here: a run that one of our tests starts still finds its parent
                    with open(folder / ticket, "w+", encoding="utf-8") as mine:
                        mine.write(" ".join(description.split()))       # for --status; before the lock, which moves to its far offset
                        mine.flush()
                        jq._try_lock(mine)
                        why = f"{'passei' if running else 'espero a máquina há mais'} de {limit:.0f} s: " if limit else ""
                        common.say(f"{why}a {common.LANES[lane]} vai para o próximo, e eu sigo com o meu lugar na fila da máquina")
                        let_go()
                        done.wait()
                        jq._unlock(mine)
                    (folder / ticket).unlink(missing_ok=True)
                finally:
                    jq._unlock(place)
            return

    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    try:
        yield machine_given
    finally:
        done.set()
        thread.join(timeout=10)


def lane_status(lane: str) -> None:
    """The lane, and what each run that has its turn or has left it waits for in the machine."""
    queue, now = lane_queue(lane), time.time_ns()
    jq.status(queue, f"suítes de teste, {common.LANES[lane]}")
    machine = scheduler.scheduler_dir() / "queue"
    jobs = {job.ticket.pid: job for job in scheduler.live_jobs(machine)}

    def in_the_machine(ticket) -> str:
        if (job := jobs.get(ticket.pid)) is None:
            return "sem trabalho na máquina neste momento"
        return "rodando" if job.state == "running" else f"espera a máquina: {(job.info or {}).get('waitReason') or 'ainda sem motivo'}"

    has_the_turn = (jq.read_running(queue) or {}).get("ticket")
    for ticket in jq.live_tickets(queue) if queue.exists() else []:
        if ticket.name == has_the_turn:
            common.say(f"tem a vez, pid {ticket.pid}: {in_the_machine(ticket)}")
    for path in sorted((queue.parent / OUT_OF_THE_LANE).glob("*.ticket")):
        if not jq._is_stale(path, now):                                 # left by a run that was killed
            ticket = jq.parse_ticket(path)
            what = jq._description(ticket, 160)
            if what == "?" and ticket.pid in jobs:                      # an older copy writes no description
                what = jobs[ticket.pid].describe(160)
            common.say(f"cedeu a faixa, há {(now - ticket.enqueued_ns) / 1e9:.0f} s, pid {ticket.pid}: {what} — {in_the_machine(ticket)}")


def first_place(queue: Path) -> int | None:
    """The seniority that puts a short run ahead of the other short ones that wait. Never ahead of the oldest long one:
    after jobqueue.MAX_SHORT_BYPASS passes the queue goes by seniority, and that is what gives the long one its turn."""
    running = (jq.read_running(queue) or {}).get("ticket")
    waiting = [t for t in jq.live_tickets(queue) if t.name != running]
    long = min((t.seniority_ns for t in waiting if t.priority == jq.LONG), default=None)
    shorts = min((t.seniority_ns for t in waiting if t.priority == jq.SHORT), default=None)
    return None if shorts is None else max(shorts - 1, 0 if long is None else long + 1)


@contextmanager
def test_turn(description: str, short: bool, lane: str = common.GENERAL, directory: Path | None = None, poll: float = 2.0,
              first: bool = False, asked_ns: int | None = None, leave=None):
    """One test run at a time in each lane. A run started by a test of a run that holds a turn goes on inside it
    (it would wait for its own parent for ever). `first`: see common.FIRST_ENV; who runs is not interrupted.
    `asked_ns` keeps the place of a run that left the queue and came back; `leave`: see jobqueue.fifo_turn."""
    queue = lane_queue(lane, directory)
    if scheduler.measuring_tree() is not None:
        # measured (scheduler.py --measure): a run that holds this queue may be waiting for the machine,
        # that is, for this measurement to end
        yield ""
        return
    held = os.environ.get(common.HELD_ENV, "").strip()
    for any_lane in common.LANES if held and jq._TICKET_RE.match(held) else ():
        queue_of = lane_queue(any_lane, directory)
        for ticket in (queue_of / held, queue_of.parent / OUT_OF_THE_LANE / held):
            if ticket.is_file() and not jq._is_stale(ticket, time.time_ns()):
                yield LaneTicket(held)
                return
    with jq.fifo_turn(queue, description, poll=poll, label="run_tests" if lane == common.GENERAL else f"run_tests: {common.LANES[lane]}",
                      priority=jq.SHORT if short or first else jq.LONG,
                      seniority_ns=first_place(queue) if first else asked_ns, leave=leave) as turn:
        ticket = LaneTicket(turn.ticket)
        ticket.let_go = turn.let_go
        yield ticket
