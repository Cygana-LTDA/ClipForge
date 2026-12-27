"""testrunner/lanes.py: one run at a time in each lane, who passes ahead and when a run gives the lane to the next one."""
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import common, lanes  # noqa: E402
import jobqueue as jq  # noqa: E402
import scheduler  # noqa: E402
from runner_support import SCRIPTS, script, wait_for  # noqa: E402


HOLDER = """
    import sys, time
    sys.path.insert(0, sys.argv[1])
    import run_tests
    from testrunner import lanes
    with lanes.test_turn("holder", short=False, lane=sys.argv[3], poll=0.05):
        open(sys.argv[2], "w").write("ok")
        time.sleep(120)
"""


def test_a_second_run_waits_and_the_lock_of_a_dead_runner_is_released(tmp_path, capfd):
    ready = tmp_path / "ready"
    hold = [sys.executable, str(script(tmp_path, "holder.py", HOLDER)), str(SCRIPTS)]
    holder = subprocess.Popen([*hold, str(ready), common.GENERAL])
    waiter = other = None
    try:
        wait_for(ready.exists, "o primeiro rodador")
        waited = tmp_path / "second"
        waiter = subprocess.Popen([*hold, str(waited), common.GENERAL])
        beside = tmp_path / "beside"
        other = subprocess.Popen([*hold, str(beside), common.QUICK])
        wait_for(beside.exists, "a faixa rápida ao lado da geral")
        time.sleep(1.5)
        assert not waited.exists(), "dois rodadores ao mesmo tempo na mesma faixa"
        holder.kill()                               # dies without releasing anything
        holder.wait()
        wait_for(waited.exists, "o segundo rodador depois que o primeiro morreu")
    finally:
        for proc in (holder, waiter, other):
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.wait()


@pytest.mark.parametrize("outside, inside", [("geral", "geral"), ("rapida", "geral"), ("geral", "rapida")])
def test_a_run_started_by_a_running_test_goes_on_inside_its_turn(monkeypatch, outside, inside):
    with lanes.test_turn("fora", False, outside) as outer:
        monkeypatch.setenv(common.HELD_ENV, outer)
        with lanes.test_turn("dentro", False, inside, poll=0.05) as inner:
            assert inner == outer


def test_a_run_past_the_time_of_its_lane_lets_the_next_in_and_goes_on(monkeypatch, capfd):
    monkeypatch.setattr(lanes, "OVERRUNS_S", {common.QUICK: 0.1})
    queue, said = lanes.lane_queue(common.QUICK), []

    @contextmanager
    def run(name):
        with lanes.test_turn(name, True, common.QUICK, poll=0.05) as ticket, \
                lanes.lane_for_who_waits(ticket, common.QUICK, name, poll=0.05) as machine_given:
            machine_given(True)
            yield ticket

    with run("demorada") as first:
        time.sleep(0.4)
        assert (queue / first).is_file()                                # nobody waits: it keeps the lane
        same, handle = jq.enqueue(queue, "demorada")
        time.sleep(0.4)
        assert (queue / first).is_file()                                # the same request waits, to reuse this one
        jq.release(queue, same, handle)
        with run("seguinte") as second:                                 # would wait for ever if the first kept the lane
            assert second != first
            other, handle = jq.enqueue(queue, "terceira")
            time.sleep(0.4)
            assert (queue / second).is_file()                           # one at a time out of the lane
            jq.release(queue, other, handle)
            monkeypatch.setenv(common.HELD_ENV, first)               # what a test of the first run would start
            with lanes.test_turn("filha", True, common.QUICK) as inner:
                assert inner == first and inner.let_go is None
            monkeypatch.delenv(common.HELD_ENV)
    assert capfd.readouterr().out.count("vai para o próximo") == 1
    assert not list((queue.parent / lanes.OUT_OF_THE_LANE).iterdir())


def test_who_waits_for_the_machine_leaves_the_quick_lane_with_another_already_out(monkeypatch, capfd):
    """One run waited 33 minutes out of the lane, and the next two kept it 20 minutes each with short ones behind (24/12/2026)."""
    monkeypatch.setattr(lanes, "WAITS_S", 0.05)
    lane, queue = common.QUICK, lanes.lane_queue(common.QUICK)
    until = time.monotonic() + 5                                        # without a place out, the next would wait for ever

    @contextmanager
    def run(name):
        with lanes.test_turn(name, True, lane, poll=0.02, leave=lambda: time.monotonic() > until) as ticket, \
                lanes.lane_for_who_waits(ticket, lane, name, poll=0.02):
            yield ticket

    job = scheduler.Job(jq.parse_ticket(Path(f"{time.time_ns():020d}-{os.getpid()}-long-{time.time_ns():020d}-0.ticket")),
                        {"state": "waiting", "waitReason": "RAM: faltam 0,5 GB"})
    monkeypatch.setattr(scheduler, "live_jobs", lambda *_: [job])
    with run("primeira"), run("segunda"), run("terceira") as third:
        assert (queue / third).is_file()                                # nobody behind it: it keeps the lane
        lanes.lane_status(lane)
    out = "".join(capfd.readouterr())
    assert out.count("vai para o próximo") == 2
    for said in ("cedeu a faixa, há 0 s", ": primeira — espera a máquina: RAM: faltam 0,5 GB", ": segunda — espera", "tem a vez, pid"):
        assert said in out


def test_the_general_lane_lets_a_second_run_in_and_never_a_third(monkeypatch):
    """Six whole suites waited one by one with half of the memory free (24/12/2026). What fits is for the scheduler."""
    lane, queue = common.GENERAL, lanes.lane_queue(common.GENERAL)

    @contextmanager
    def run(name):
        with lanes.test_turn(name, False, lane, poll=0.05) as ticket, \
                lanes.lane_for_who_waits(ticket, lane, name, poll=0.05) as machine_given:
            yield ticket, machine_given

    with run("primeira") as (first, given):
        other, handle = jq.enqueue(queue, "segunda")
        time.sleep(0.3)
        assert (queue / first).is_file()                                # it has no place in the machine yet
        jq.release(queue, other, handle)
        given(True)
        with run("segunda") as (second, given_too):
            given_too(True)
            other, handle = jq.enqueue(queue, "terceira")
            time.sleep(0.3)
            assert (queue / second).is_file() and not (queue / first).exists()
            jq.release(queue, other, handle)


def test_a_long_run_is_passed_a_limited_number_of_times(monkeypatch):
    """The short runs of a lane go first, but the queue goes back to arrival order after the cap."""
    queue = lanes.lane_queue(common.QUICK)
    # one second older: the Windows clock moves in ticks, and two tickets of the same tick are not «older»
    name, handle = jq.enqueue(queue, "longa", priority=jq.LONG, seniority_ns=time.time_ns() - 10**9)
    try:
        for turn in range(jq.MAX_SHORT_BYPASS):
            with lanes.test_turn(f"curta {turn}", True, common.QUICK, poll=0.01):
                pass
        late = jq.parse_ticket(queue / f"{time.time_ns():020d}-1-short-{time.time_ns():020d}-0.ticket")
        assert [t.name for t in jq.ahead_of(late, jq.live_tickets(queue), jq.shorts_first(queue))] == [name]
    finally:
        jq.release(queue, name, handle)


def test_the_run_with_priority_passes_the_short_ones_and_the_long_one_keeps_its_turn():
    queue, second = lanes.lane_queue(common.QUICK), 10**9
    now = time.time_ns()
    assert lanes.first_place(queue) is None                         # nobody waits
    seats = [jq.enqueue(queue, name, priority=kind, seniority_ns=now - age * second)
             for name, kind, age in (("curta", jq.SHORT, 5), ("longa", jq.LONG, 9), ("outra curta", jq.SHORT, 3))]
    try:
        mine = jq.enqueue(queue, "minha", priority=jq.SHORT, seniority_ns=lanes.first_place(queue))
        seats.append(mine)
        ticket, live = jq.parse_ticket(queue / mine[0]), jq.live_tickets(queue)
        assert jq.ahead_of(ticket, live, True) == []
        assert [t.name for t in jq.ahead_of(ticket, live, False)] == [seats[1][0]]      # after three passes: the long one
        seats.append(jq.enqueue(queue, "curta de antes da longa", priority=jq.SHORT, seniority_ns=now - 20 * second))
        assert lanes.first_place(queue) == now - 9 * second + 1     # still behind the long one
    finally:
        for name, handle in seats:
            jq.release(queue, name, handle)


def test_a_measured_run_does_not_wait_for_the_test_queue(tmp_path, monkeypatch):
    """scheduler.py --measure holds the machine: a run that holds the test queue may be waiting for it."""
    lock = Path(os.environ["CLIPFORGE_HEAVY_MEASURE_LOCK"])
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"owner": "scheduler-measure", "pid": os.getpid()}), encoding="utf-8")
    with jq.fifo_turn(common.lock_dir() / "queue", "outra execução", label="run_tests"):
        with lanes.test_turn("medida", short=True, poll=0.01) as ticket:
            assert ticket == ""
