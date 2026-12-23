"""Shared setup of the scene3d tests: the repository root on sys.path (scene3d is a package at the
root, run as `python -m pytest scene3d/tests` from there) and the fixture helpers."""
import hashlib
import json
import os
import re
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FIXTURES = ROOT / "scene3d" / "fixtures"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def builder_stamp(root: Path = ROOT) -> tuple[str, str]:
    """(BUILDER_VERSION, digest of scene3d/builder) as they are on disk now: the commands an E2E starts read the
    files again, whatever this process imported."""
    text = (root / "scene3d" / "validate" / "registry.py").read_text(encoding="utf-8")
    digest = hashlib.sha256()
    for path in sorted((root / "scene3d" / "builder").glob("*.py")):
        digest.update(path.name.encode() + path.read_bytes())
    return re.search(r'^BUILDER_VERSION = "([^"]+)"', text, re.M).group(1), digest.hexdigest()


@contextmanager
def same_builder(root: Path = ROOT):
    """A failure inside, when someone changed the builder meanwhile, says so: the cache then rightly renders
    again and the room comes out different, which is no defect of what the test checks."""
    before = builder_stamp(root)
    try:
        yield
    except AssertionError as e:
        after = builder_stamp(root)
        if after == before:
            raise
        versions = f"versão {before[0]} → {after[0]}" if before[0] != after[0] else f"arquivos de scene3d/builder, versão {after[0]}"
        raise AssertionError(f"o construtor mudou durante o teste ({versions}): rode de novo com ele parado") from e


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
    scheduler.py folders): a test never reads or fills the real cache, never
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
