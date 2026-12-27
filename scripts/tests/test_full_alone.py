"""scripts/full_alone.py: a --full and the other test runs, never together."""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import full_alone  # noqa: E402
import run_tests  # noqa: E402
from testrunner import common, lanes  # noqa: E402
import run_log  # noqa: E402
import jobqueue as jq  # noqa: E402
from test_run_tests import _private_lock, sample, wait_for  # noqa: E402,F401


@pytest.fixture
def at_the_door(tmp_path, monkeypatch):
    """at_the_door(full): a run in a thread; `.said` is why it waits, `.inside` set when it passed, `.leave` lets it go."""
    monkeypatch.setattr(full_alone, "POLL_S", 0.01)
    runs = []

    class Run:
        def __init__(self, full: bool):
            self.said, self.inside, self.leave = [], threading.Event(), threading.Event()
            self.thread = threading.Thread(target=self.go, args=(full,), daemon=True)
            self.thread.start()
            runs.append(self)

        def go(self, full):
            with full_alone.door(tmp_path, full, self.said.append):
                self.inside.set()
                self.leave.wait(30)

        def left(self):
            self.leave.set()
            self.thread.join(30)

    yield Run
    for run in runs:
        run.left()


def test_the_full_waits_for_who_is_inside_and_nobody_passes_it(at_the_door):
    first, second = at_the_door(False), at_the_door(False)
    assert first.inside.wait(10) and second.inside.wait(10)                 # the others go on together
    full = at_the_door(True)
    wait_for(lambda: full.said, "a completa dizer que espera")
    late = at_the_door(False)
    wait_for(lambda: late.said, "quem chegou depois dizer que espera")
    first.left()
    assert not full.inside.wait(0.05)
    second.left()
    assert full.inside.wait(10) and not late.inside.is_set()
    full.left()
    assert late.inside.wait(10) and "validação completa em curso" in late.said[0]


def test_a_run_that_waits_for_it_is_in_no_queue_and_the_log_tells_that_wait_apart(sample, monkeypatch):
    monkeypatch.setattr(full_alone, "POLL_S", 0.01)
    folder, held, seen = common.lock_dir(), threading.Event(), []

    def full():
        with full_alone.door(folder, True, print):
            held.set()
            wait_for(lambda: run_log.alive(folder), "a rodada se registrar")
            time.sleep(0.3)
            seen.extend([len(run_log.alive(folder)), sample.runs(), *(len(jq.live_tickets(lanes.lane_queue(lane))) for lane in common.LANES)])

    thread = threading.Thread(target=full)
    thread.start()
    assert held.wait(10) and run_tests.main(["amostra"]) == 0
    thread.join(30)
    assert seen == [1, 0, *(0 for _ in common.LANES)]
    assert sample.runs() == 1 and run_log.read(folder)[-1]["fullS"] >= 0.2


def test_a_test_of_the_full_that_starts_the_runner_does_not_wait_for_its_own_parent(sample, monkeypatch):
    monkeypatch.setenv(common.HELD_ENV, "do pai")
    with full_alone.door(common.lock_dir(), True, print):
        assert run_tests.main(["amostra"]) == 0
