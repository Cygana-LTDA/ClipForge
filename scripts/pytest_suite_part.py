"""What one part of a suite really did (scripts/run_tests.py loads this plugin with -p in every part, and in the
listing that the parts are compared with): one JSON line per event, written as it happens, so a part that dies leaves
what it had finished."""
import json
import os

import pytest

from suite_parts import RECORD_ENV

_seconds: dict[str, float] = {}


def _write(**event) -> None:
    path = os.environ.get(RECORD_ENV)
    if path:
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(event) + "\n")


@pytest.hookimpl(tryfirst=True)             # before -m and -k take anything out
def pytest_collection_modifyitems(items):
    _write(collected=[item.nodeid for item in items])


def pytest_deselected(items):
    _write(deselected=[item.nodeid for item in items])


def pytest_runtest_logreport(report):
    _seconds[report.nodeid] = _seconds.get(report.nodeid, 0.0) + report.duration


def pytest_runtest_logfinish(nodeid):
    _write(ended=nodeid, seconds=round(_seconds.pop(nodeid, 0.0), 3))
