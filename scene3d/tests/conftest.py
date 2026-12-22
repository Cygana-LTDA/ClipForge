"""Shared setup of the scene3d tests: the repository root on sys.path (scene3d is a package at the
root, run as `python -m pytest scene3d/tests` from there) and the fixture helpers."""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FIXTURES = ROOT / "scene3d" / "fixtures"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    return FIXTURES


@pytest.fixture(scope="session")
def context():
    """Edit, words and test catalog of the fixtures (fixtures/context.json)."""
    from scene3d.library.catalog import load_library
    from scene3d.validate.edit import load_edit, load_words
    ctx = load_json(FIXTURES / "context.json")
    edit = load_edit(FIXTURES / ctx["edit"])
    return {"edit": edit, "words": load_words(FIXTURES / ctx["words"], edit),
            "words_path": FIXTURES / ctx["words"], "library": load_library(FIXTURES / ctx["library"]),
            "library_path": FIXTURES / ctx["library"]}


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """No test may reach the network: downloads only run against the local fake server, through
    the opener the test passes explicitly."""
    import urllib.request

    def refuse(*a, **k):
        raise AssertionError("teste tentou acessar a rede pelo urlopen padrão")
    monkeypatch.setattr(urllib.request, "urlopen", refuse)


# What this process inherited, before _private_render_state hides it: the machine's queue folders and the
# turn of the command that runs the suite (scripts/run_tests.py holds every slot while pytest runs).
QUEUE_ENV = ("CLIPFORGE_RENDER_LOCK_DIR", "CLIPFORGE_SCHEDULER_DIR", "CLIPFORGE_SCHEDULER_USAGE",
             "CLIPFORGE_HEAVY_MEASURE_LOCK", "CLIPFORGE_SCHEDULER_HELD")
INHERITED_QUEUE = {name: os.environ.get(name) for name in QUEUE_ENV}


def use_real_queue(monkeypatch, inherited=INHERITED_QUEUE) -> None:
    """Back to the machine's real queue, for an E2E whose render must take its turn there. The turn and
    the folders come back together: without CLIPFORGE_SCHEDULER_HELD the render would wait in the real
    queue for the slots its own test run holds, and neither would ever end."""
    for name, value in inherited.items():
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)


@pytest.fixture(autouse=True)
def _private_render_state(tmp_path_factory, monkeypatch):
    """Every test gets its own render cache and its own machine queue (the render_lock.py and
    scheduler.py folders of the vertical ad): a test never reads or fills the real cache, never
    waits behind a real render and never blocks one, and an F0-style measurement holding the
    shared heavy-measure.lock does not hold the tests."""
    sched = tmp_path_factory.mktemp("scheduler")
    monkeypatch.setenv("CLIPFORGE_SCENE3D_CACHE", str(tmp_path_factory.mktemp("scene3d-cache")))
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(tmp_path_factory.mktemp("render-lock")))
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_DIR", str(sched))
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_USAGE", "off")
    monkeypatch.setenv("CLIPFORGE_HEAVY_MEASURE_LOCK", str(sched / "no-heavy-measure.lock"))
    # the inherited turn belongs to the real folder and means nothing in the private one
    monkeypatch.delenv("CLIPFORGE_SCHEDULER_HELD", raising=False)
