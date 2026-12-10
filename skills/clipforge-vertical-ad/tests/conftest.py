"""Shared pytest setup for the clipforge-vertical-ad Skill: the scripts are plain modules in
scripts/ (not a package), so tests import them by putting that folder on sys.path."""
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


@pytest.fixture(autouse=True)
def _isolated_machine_state(tmp_path_factory, monkeypatch):
    """Every test gets its own empty shared cache (media_cache.py) and its own render and Whisper
    queues: a test must never read or fill the machine's artifacts/vertical-ad/_cache, see entries
    of another test, or wait behind (or block) a real render running on this machine."""
    import media_cache
    monkeypatch.setenv(media_cache.ENV, str(tmp_path_factory.mktemp("va-cache")))
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(tmp_path_factory.mktemp("render-lock")))
    monkeypatch.setenv("CLIPFORGE_WHISPER_LOCK_DIR", str(tmp_path_factory.mktemp("whisper-lock")))
    monkeypatch.delenv("CLIPFORGE_QUEUE_LOG", raising=False)     # queue messages on stderr, as the tests expect
    monkeypatch.delenv("CLIPFORGE_WHISPER_LOCK_HELD", raising=False)   # pytest run inside whisper_lock.py
    monkeypatch.setattr(media_cache, "_override", None)
    monkeypatch.setattr(media_cache, "_ids", {})
