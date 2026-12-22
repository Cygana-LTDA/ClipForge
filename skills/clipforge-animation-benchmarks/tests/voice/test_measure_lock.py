import json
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
    assert not acquired and holder == {"owner": "unknown", "unreadable": True}
    assert not measure_lock.is_stale(holder)


def test_acquire_waits_reports_stale_once_and_never_deletes(tmp_path):
    path = tmp_path / "heavy-measure.lock"
    path.write_text('{"owner":"render","pid":1,"startedAt":"2000-01-01T00:00:00.000Z"}\n', encoding="utf-8")
    events, clock = [], [1_000_000_000.0]

    def sleep(seconds):
        clock[0] += seconds
        if clock[0] > 1_000_000_000.0 + 60:
            path.unlink()  # the other agent finishes

    holder = measure_lock.acquire(path, "voice", poll_seconds=30, sleep=sleep, log=events.append, now=lambda: clock[0])
    assert holder["owner"] == "voice"
    kinds = [event["event"] for event in events]
    assert kinds.count("stale") == 1 and kinds[-1] == "acquired"


def test_acquire_times_out(tmp_path):
    path = tmp_path / "heavy-measure.lock"
    measure_lock.try_acquire(path, "render", pid=5)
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
    measure_lock.try_acquire(path, "scheduler-measure", pid=333)
    monkeypatch.delenv(measure_lock.HELD_ENV, raising=False)
    with pytest.raises(TimeoutError):
        measure_lock.acquire(path, "voice", timeout_seconds=0, sleep=lambda _: None)
    monkeypatch.setenv(measure_lock.HELD_ENV, "333")
    events = []
    with measure_lock.MeasurementLock(path, log=events.append, timeout_seconds=0) as holder:
        assert holder["pid"] == 333
    assert [e["event"] for e in events] == ["covered", "release-skipped"] and path.exists()
