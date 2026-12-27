"""testrunner/common.py: the ceiling of memory."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import common  # noqa: E402


def test_the_ceiling_comes_from_the_option_then_the_environment(monkeypatch):
    assert common.ram_ceiling(None) == common.DEFAULT_RAM_MIB
    monkeypatch.setenv(common.RAM_ENV, "2048")
    assert common.ram_ceiling(None) == 2048 and common.ram_ceiling(0) == 0
    monkeypatch.setenv(common.RAM_ENV, "muito")
    with pytest.raises(common.UsageError):
        common.ram_ceiling(None)
