"""Shared pytest setup of scripts/tests."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import common  # noqa: E402  (first: it finds the folder of the scheduler)
import scheduler  # noqa: E402


@pytest.fixture(autouse=True)
def _private_lock(tmp_path_factory, monkeypatch):
    """A test never waits behind the run that is running it, nor behind the machine's real queue, and never reads who is there
    now: one of agent_folder.py failed whenever another agent waited for more than a minute (27/12/2026)."""
    directory = tmp_path_factory.mktemp("run-tests-lock")
    monkeypatch.setenv(common.LOCK_DIR_ENV, str(directory))
    monkeypatch.delenv(common.HELD_ENV, raising=False)
    monkeypatch.delenv(common.RAM_ENV, raising=False)
    # the machine scheduler too: a private queue, no measurement, no real measure lock
    machine = tmp_path_factory.mktemp("run-tests-machine")
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_DIR", str(machine / "scheduler"))
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(machine / "render-lock"))
    monkeypatch.setenv("CLIPFORGE_HEAVY_MEASURE_LOCK", str(machine / "no-heavy-measure.lock"))
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_USAGE", "off")
    monkeypatch.delenv(scheduler.HELD_ENV, raising=False)
    return directory
