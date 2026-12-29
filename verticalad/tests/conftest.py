"""Shared pytest setup of the vertical ad: the scripts are plain modules in scripts/<subject>/ (not a package), so
tests import them through adpaths; a test may also import a helper from a test of another subject."""
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import adpaths  # noqa: E402

for _folder in (Path(__file__).resolve().parent, *(Path(__file__).resolve().parent / name for name in adpaths.SUBJECTS)):
    if str(_folder) not in sys.path:
        sys.path.append(str(_folder))
import quick_media  # noqa: E402
from frame_determinism import shell_path  # noqa: E402

# Before the tests are collected: their skip marks look for a browser while they are imported.
_NO_TEST_BROWSER = quick_media.use_test_browser(shell_path())


def pytest_configure(config):
    if _NO_TEST_BROWSER:
        config.issue_config_time_warning(UserWarning(_NO_TEST_BROWSER), stacklevel=2)


def pytest_collection_finish(session):
    """The colour program is compiled once for the machine, in seconds: here it counts for no test."""
    if any("color_program" in getattr(item, "fixturenames", ()) for item in session.items):
        import adcolor
        adcolor.program()


@pytest.fixture
def color_program():
    """The test uses the real program of backend/tools/ClipForge.Color. Without this fixture it is out of reach (_isolated_machine_state)."""


@pytest.fixture
def final_quality():
    """FFmpeg encodes as in a delivery (quick_media.py)."""


@pytest.fixture
def everyday_browser(monkeypatch):
    """No CHROME_PATH: the program looks for the browser by itself, as in a delivery."""
    monkeypatch.delenv(quick_media.ENV, raising=False)


@pytest.fixture
def common_chrome(monkeypatch):
    """The Chrome installed on the machine, named in CHROME_PATH. Without one, the search of the program."""
    monkeypatch.delenv(quick_media.ENV, raising=False)
    if path := quick_media.common_chrome():
        monkeypatch.setenv(quick_media.ENV, path)


@pytest.fixture(autouse=True)
def _quick_encode(request, monkeypatch):
    if "final_quality" not in request.fixturenames:
        monkeypatch.setattr(subprocess, "Popen", quick_media.Popen)


@pytest.fixture(autouse=True)
def _isolated_machine_state(request, tmp_path_factory, monkeypatch):
    """Every test gets its own empty shared cache (media_cache.py) and its own render and Whisper
    queues: a test must never read or fill the machine's cache (~/.cache/clipforge/vertical-ad), see entries
    of another test, or wait behind (or block) a real render running on this machine."""
    import adcolor
    from media import media_cache
    if "color_program" in request.fixturenames:
        monkeypatch.delenv(adcolor.PROGRAM_ENV, raising=False)
    else:
        monkeypatch.setenv(adcolor.PROGRAM_ENV, "so-com-a-fixture-color_program")
    adcolor.program.cache_clear()
    adcolor._sweep.cache_clear()
    monkeypatch.setenv(media_cache.ENV, str(tmp_path_factory.mktemp("va-cache")))
    # The fake RVM models of the tests are not in the MODELS of media/matte.py; the tests of the check itself unset this.
    monkeypatch.setenv("CLIPFORGE_RVM_ALLOW_UNKNOWN", "1")
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(tmp_path_factory.mktemp("render-lock")))
    monkeypatch.setenv("CLIPFORGE_WHISPER_LOCK_DIR", str(tmp_path_factory.mktemp("whisper-lock")))
    # The machine scheduler (scheduler.py): a private folder without machine.json (the safe default of
    # one job at a time), no real measurement (a test must not wait because this machine is busy) and
    # no heavy-measure.lock (an F0 measurement running on this machine must not hold the tests).
    sched = tmp_path_factory.mktemp("scheduler")
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_DIR", str(sched))
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_USAGE", "off")
    monkeypatch.setenv("CLIPFORGE_HEAVY_MEASURE_LOCK", str(sched / "no-heavy-measure.lock"))
    monkeypatch.delenv("CLIPFORGE_SCHEDULER_HELD", raising=False)
    monkeypatch.delenv("CLIPFORGE_QUEUE_LOG", raising=False)     # queue messages on stderr, as the tests expect
    monkeypatch.delenv("CLIPFORGE_WHISPER_LOCK_HELD", raising=False)   # pytest run inside whisper_lock.py
    monkeypatch.setattr(media_cache, "_override", None)
    monkeypatch.setattr(media_cache, "_ids", {})


@pytest.fixture(scope="session")
def molds(tmp_path_factory):
    """Work folders built once for the whole session and handed to each test as they were (build_molds.py)."""
    from build_molds import Molds
    return Molds(tmp_path_factory.mktemp("molds"))
