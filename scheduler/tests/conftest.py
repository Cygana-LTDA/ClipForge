"""Shared pytest setup of the machine scheduler: its files are plain modules in the parent folder (not a
package), so the tests import them by putting that folder on sys.path."""
import sys
from pathlib import Path

import pytest

SCHEDULER = Path(__file__).resolve().parents[1]
if str(SCHEDULER) not in sys.path:
    sys.path.insert(0, str(SCHEDULER))


@pytest.fixture(autouse=True)
def _isolated_machine_state(tmp_path_factory, monkeypatch):
    """Every test gets its own render and Whisper queues and its own machine folder without machine.json (the
    safe default of one job at a time), no real measurement (a test must not wait because this machine is
    busy) and no heavy-measure.lock (a measurement running on this machine must not hold the tests)."""
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(tmp_path_factory.mktemp("render-lock")))
    monkeypatch.setenv("CLIPFORGE_WHISPER_LOCK_DIR", str(tmp_path_factory.mktemp("whisper-lock")))
    sched = tmp_path_factory.mktemp("scheduler")
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_DIR", str(sched))
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_USAGE", "off")
    monkeypatch.setenv("CLIPFORGE_HEAVY_MEASURE_LOCK", str(sched / "no-heavy-measure.lock"))
    monkeypatch.delenv("CLIPFORGE_SCHEDULER_HELD", raising=False)
    monkeypatch.delenv("CLIPFORGE_JOB_CLASS", raising=False)     # the suite itself may run with a class
    monkeypatch.delenv("CLIPFORGE_QUEUE_LOG", raising=False)     # queue messages on stderr, as the tests expect
    monkeypatch.delenv("CLIPFORGE_WHISPER_LOCK_HELD", raising=False)   # pytest run inside whisper_lock.py
