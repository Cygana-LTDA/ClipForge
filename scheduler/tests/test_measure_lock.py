import json
import os
import subprocess
import sys
import time
from datetime import datetime

import pytest

import measure_lock


def test_lock_is_exclusive_and_released_only_by_its_owner(tmp_path):
    path = tmp_path / "heavy-measure.lock"
    acquired, record = measure_lock.try_acquire(path, "voice", pid=111, now=1_000_000)
    assert acquired and json.loads(path.read_text(encoding="utf-8")) == record
    assert record["startedAt"].endswith("Z") and record["startedAt"].count(".") == 1
    again, holder = measure_lock.try_acquire(path, "render", pid=222)
    assert not again and holder["owner"] == "voice"
    assert not measure_lock.release(path, "render", pid=222)
    assert not measure_lock.release(path, "voice", pid=999)
    assert path.exists()
    assert measure_lock.release(path, "voice", pid=111)
    assert not path.exists()


def test_render_lock_format_is_understood(tmp_path):
    path = tmp_path / "heavy-measure.lock"
    path.write_text('{"owner":"render","pid":7636,"startedAt":"2026-12-10T23:50:49.742Z"}\n', encoding="utf-8")
    holder = measure_lock.read_holder(path)
    assert holder["owner"] == "render"
    started = datetime.fromisoformat("2026-12-10T23:50:49.742+00:00").timestamp()
    assert not measure_lock.is_stale(holder, now=started + 3 * 3600 - 1)
    assert measure_lock.is_stale(holder, now=started + 3 * 3600 + 1)


def test_unreadable_lock_still_blocks(tmp_path):
    path = tmp_path / "heavy-measure.lock"
    path.write_text("{half", encoding="utf-8")
    acquired, holder = measure_lock.try_acquire(path)
    assert not acquired and (holder["owner"], holder["unreadable"]) == ("unknown", True)
    assert not measure_lock.is_stale(holder)
    assert measure_lock.is_stale(holder, now=path.stat().st_mtime + 3 * 3600 + 1)      # dated by the file


def test_acquire_waits_reports_stale_once_and_never_deletes(tmp_path):
    path = tmp_path / "heavy-measure.lock"
    measure_lock.try_acquire(path, "render", pid=os.getpid())      # a living owner, however old the lock gets
    events, clock = [], [time.time() + 4 * 3600]
    start = clock[0]

    def sleep(seconds):
        clock[0] += seconds
        if clock[0] > start + 60:
            path.unlink()  # the other agent finishes

    holder = measure_lock.acquire(path, "voice", poll_seconds=30, sleep=sleep, log=events.append, now=lambda: clock[0])
    assert holder["owner"] == "voice"
    kinds = [event["event"] for event in events]
    assert kinds.count("stale") == 1 and kinds[-1] == "acquired"


def test_acquire_times_out(tmp_path):
    path = tmp_path / "heavy-measure.lock"
    measure_lock.try_acquire(path, "render", pid=os.getpid())
    clock = [0.0]

    def sleep(seconds):
        clock[0] += seconds

    with pytest.raises(TimeoutError):
        measure_lock.acquire(path, "voice", poll_seconds=30, timeout_seconds=60, sleep=sleep, now=lambda: clock[0])
    assert measure_lock.read_holder(path)["owner"] == "render"


def test_context_manager_releases_on_failure(tmp_path):
    path = tmp_path / "heavy-measure.lock"
    with pytest.raises(RuntimeError):
        with measure_lock.MeasurementLock(path, log=lambda event: None):
            assert path.exists()
            raise RuntimeError("measurement failed")
    assert not path.exists()


def test_the_lock_of_the_measurement_around_it_is_not_waited_for(tmp_path, monkeypatch):
    path = tmp_path / "heavy-measure.lock"
    measure_lock.try_acquire(path, "scheduler-measure", pid=os.getpid())
    monkeypatch.delenv(measure_lock.HELD_ENV, raising=False)
    with pytest.raises(TimeoutError):
        measure_lock.acquire(path, "voice", timeout_seconds=0, sleep=lambda _: None)
    monkeypatch.setenv(measure_lock.HELD_ENV, str(os.getpid()))
    events = []
    with measure_lock.MeasurementLock(path, log=events.append, timeout_seconds=0) as holder:
        assert holder["pid"] == os.getpid()
    assert [e["event"] for e in events] == ["covered", "release-skipped"] and path.exists()


def test_inside_a_turn_of_the_machine_it_refuses_instead_of_waiting_for_ever(tmp_path):
    import scheduler
    path = tmp_path / "heavy-measure.lock"
    path.write_text(json.dumps({"owner": "render", "pid": os.getpid(), "startedAt": measure_lock._iso(time.time())}),
                    encoding="utf-8")
    never = lambda s: pytest.fail("esperou de dentro da vez")
    with scheduler.machine_turn("whisper-script", "de fora", poll=0.05):
        with pytest.raises(measure_lock.InsideTurn, match="render.*já tem uma vez"):
            measure_lock.acquire(path, "voice", sleep=never)
        path.unlink()
        assert measure_lock.acquire(path, "voice", sleep=never)["owner"] == "voice"         # a free lock is no impasse


def test_the_lock_of_an_owner_that_is_gone_does_not_block(tmp_path):
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    path = tmp_path / "heavy-measure.lock"
    measure_lock.try_acquire(path, "render", pid=gone.pid)
    events = []
    holder = measure_lock.acquire(path, "voice", timeout_seconds=0, sleep=lambda _: None, log=events.append)
    assert holder["owner"] == "voice" and [e["event"] for e in events] == ["reclaimed", "acquired"]
