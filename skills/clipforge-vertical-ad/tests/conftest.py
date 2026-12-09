"""Shared pytest setup for the clipforge-vertical-ad Skill: the scripts are plain modules in
scripts/ (not a package), so tests import them by putting that folder on sys.path."""
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


@pytest.fixture(autouse=True)
def _private_queues(tmp_path_factory, monkeypatch):
    """Tests that run build.main() take render turns; without this they would join the user's
    real render queue (%LOCALAPPDATA%) and wait behind, or delay, a real render. Subprocesses
    inherit the variables too."""
    root = tmp_path_factory.mktemp("queues")
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(root / "render"))
    monkeypatch.setenv("CLIPFORGE_WHISPER_LOCK_DIR", str(root / "whisper"))
