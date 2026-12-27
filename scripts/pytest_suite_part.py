"""What a pytest run really did (scripts/run_tests.py loads this plugin with -p in every run): one JSON line per event,
written as it happens, so a part that dies leaves what it had finished. The parts of a suite are compared with the
listing by it, and the time limit of new tests (time_limit.py) reads the seconds. It also ends a test that never does."""
import faulthandler
import json
import os
import sys
import time

import pytest

from suite_parts import RECORD_ENV

_seconds: dict[str, float] = {}
_facts: dict = {}                           # of the test that is running
_preparing = 0
# One test, with its preparation: hundreds of times what one without the `render` mark may take. A loop without end held the
# machine for two hours (27/12/2026), because the runner only waits for the process. A test that renders has no such limit.
HANGS_S = 600
_screen = os.dup(2)                         # pytest takes the file 2 of each test for itself


def _write(**event) -> None:
    path = os.environ.get(RECORD_ENV)
    if path:
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(event) + "\n")


def _process_started(event, _args) -> None:
    if event in ("subprocess.Popen", "_winapi.CreateProcess"):
        _facts["process"] = True


if os.environ.get(RECORD_ENV):
    sys.addaudithook(_process_started)


@pytest.hookimpl(tryfirst=True)             # before -m and -k take anything out
def pytest_collection_modifyitems(items):
    _write(collected=[item.nodeid for item in items])


def pytest_deselected(items):
    _write(deselected=[item.nodeid for item in items])


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item):
    """The watch is a thread of the interpreter: it works in a loop of pure Python and in a test that changed `time`. It says
    where every thread was and ends the process with code 1; the runner ends the ones that the test had started."""
    if not item.get_closest_marker("render"):
        faulthandler.dump_traceback_later(HANGS_S, file=_screen, exit=True)
    try:
        yield
    finally:
        faulthandler.cancel_dump_traceback_later()


def pytest_runtest_logstart(nodeid):
    _facts.clear()


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    if item.get_closest_marker("render"):
        _facts["render"] = True


@pytest.hookimpl(hookwrapper=True)
def pytest_fixture_setup(fixturedef, request):
    """What a fixture of a file, a class or the session takes: it serves other tests too."""
    global _preparing
    if fixturedef.scope == "function" or _preparing:
        yield
        return
    _preparing, started = 1, time.perf_counter()
    try:
        yield
    finally:
        _preparing = 0
        mine = fixturedef.baseid.partition("::")[0].endswith(".py")
        key = "sharedHere" if mine else "shared"
        _facts[key] = round(_facts.get(key, 0.0) + time.perf_counter() - started, 3)


def pytest_runtest_logreport(report):
    _seconds[report.nodeid] = _seconds.get(report.nodeid, 0.0) + report.duration
    if report.skipped and not hasattr(report, "wasxfail"):      # an expected failure did run
        _facts["skipped"] = True
    if report.failed:
        _facts["failed"] = True
        _facts.setdefault("error", _said(report))


def _said(report) -> str:
    """The message of a failure, without the code around it."""
    crash = getattr(report.longrepr, "reprcrash", None)
    return str(crash.message if crash else report.longrepr)[:2000]


def pytest_collectreport(report):
    """A file that does not load has no test that ends."""
    if report.failed:
        lines = [line for line in _said(report).splitlines() if line.strip()]
        # of an import or syntax error pytest gives the whole trace as text: the error is the last line, marked «E»
        _write(notLoaded=report.nodeid, error=next((line[1:].strip() for line in reversed(lines) if line.startswith("E ")), lines[-1] if lines else ""))


def pytest_runtest_logfinish(nodeid):
    _write(ended=nodeid, seconds=round(_seconds.pop(nodeid, 0.0), 3), **_facts)
