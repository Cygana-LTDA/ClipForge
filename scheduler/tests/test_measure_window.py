"""scheduler.py --measure waits for an empty queue without holding it, and several measurements share the window
(docs/index.html#agendador-regras, «Medições»). A clock of its own, no process and no wait."""
import json
import os

import pytest

import jobqueue
import measure_window
import scheduler


@pytest.fixture()
def clock(monkeypatch):
    """`steps`: what happens at each sleep. The lock must never be there while the measurement waits."""
    state = type("Clock", (), {"now": 0.0, "steps": [], "locked": []})()

    def sleep(seconds):
        state.locked.append(scheduler.measure_lock_path().exists())
        state.now += seconds
        if state.steps:
            state.steps.pop(0)()
        assert state.now < 100_000, "esperou sem fim"
    monkeypatch.setattr(scheduler.time, "monotonic", lambda: state.now)
    monkeypatch.setattr(scheduler.time, "sleep", sleep)
    return state


@pytest.fixture()
def queue(monkeypatch):
    busy = []
    monkeypatch.setattr(measure_window, "queue_now", lambda: list(busy))
    monkeypatch.setattr(scheduler, "running_now", lambda: [])
    return busy


def _lock():
    return json.loads(scheduler.measure_lock_path().read_text("utf-8"))


def test_the_lock_is_taken_only_after_two_looks_at_an_empty_queue(clock, queue):
    queue.append("suíte")
    clock.steps = [lambda: None, queue.clear]
    with measure_window.window("mede", poll=5.0) as held:
        assert held["pid"] == os.getpid() == _lock()["pid"]
    assert clock.locked[:3] == [False] * 3 and not scheduler.measure_lock_path().exists()


def test_who_started_just_before_the_lock_goes_first(clock, queue, monkeypatch):
    late = [["um render"]] * 8                  # more than QUIET_S of looks: the measurement gives up this window
    monkeypatch.setattr(scheduler, "running_now", lambda: late.pop() if late else [])
    with measure_window.window("mede", poll=5.0):
        pass
    assert clock.locked.count(True) >= 4 and False in clock.locked[4:]          # it held, let go and came back


def test_a_queue_that_never_empties_is_told_and_never_held(clock, queue, capfd):
    queue.append("suíte")
    clock.steps = [lambda: None] * 45 + [queue.clear]
    with measure_window.window("mede", poll=30.0):
        pass
    said = capfd.readouterr().err
    assert said.count("--measure-turn") == 2 and "não esvaziou em 10 min" in said and not any(clock.locked[:45])


def test_the_next_measurement_gets_the_lock_without_a_gap(clock, queue, living_ticket):
    with measure_window.window("primeira", poll=5.0) as held:
        since = held["windowSince"]
    after = _lock()
    assert (after["owner"], after["pid"], after["windowSince"]) == (scheduler.MEASURE_OWNER, living_ticket, since)


def test_a_window_that_lasted_enough_goes_back_to_the_queue(clock, queue, living_ticket, monkeypatch):
    with measure_window.window("primeira", poll=5.0):
        monkeypatch.setattr(measure_window, "WINDOW_S", 0.0)
    assert not scheduler.measure_lock_path().exists()


def test_the_one_that_got_the_lock_starts_and_gives_it_back(clock, queue):
    scheduler._write_json_atomic(scheduler.measure_lock_path(), measure_window._record(os.getpid(), 5.0))
    folder = scheduler.scheduler_dir() / "measure"
    folder.mkdir()
    measure_window._take(folder, "eu", 5.0)
    assert _lock()["windowSince"] == 5.0
    measure_window.hand_over(folder, "eu")
    assert not scheduler.measure_lock_path().exists()


@pytest.fixture()
def living_ticket():
    """Another measurement in line, by a process that is alive: the parent of the tests."""
    folder, pid = scheduler.scheduler_dir() / "measure", os.getppid()
    folder.mkdir()
    ns = scheduler.time.time_ns() + 10**12              # behind the one of the test
    ticket = scheduler._create_locked(folder / f"{ns:020d}-{pid}-long-{ns:020d}-0.ticket", "segunda")
    yield pid
    jobqueue._unlock(ticket)
    ticket.close()


def test_a_long_command_gives_the_machine_back_and_the_row_says_so(monkeypatch, capsys):
    class Process:
        pid, returncode, left = 4242, 0, 5

        def poll(self):
            self.left -= 1
            return None if self.left else 0
    now, gave = [0.0], []
    monkeypatch.setattr(scheduler.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(scheduler.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    monkeypatch.setattr(scheduler.subprocess, "Popen", lambda cmd, env: Process())
    monkeypatch.setattr("machine_usage.process_tree_peak_mib", lambda pid: 10.0)
    monkeypatch.setattr(scheduler, "UsageMonitor", lambda hint: type("M", (), {"sample": lambda self: scheduler.Usage()})())
    assert scheduler._measure(["x"], 10.0, None, 1, 25.0, lambda: gave.append(now[0])) == 0
    row = json.loads(capsys.readouterr().out)
    assert len(gave) == 1 and row["aloneS"] == 30.0 and row["seconds"] == 40.0


def test_the_queue_counts_who_waits_and_not_the_job_around(monkeypatch):
    seat = scheduler.enqueue_seat("whisper-script", "de fora", scheduler.LONG, None)
    try:
        assert measure_window.queue_now() == ["de fora"]
        monkeypatch.setenv(scheduler.HELD_ENV, seat.name)
        assert measure_window.queue_now() == []
    finally:
        scheduler.release_seat(seat)
