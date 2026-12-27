"""conftest.py at the root: pytest called by hand says that it is outside the machine queue, and a run started by
run_tests.py says nothing."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import run_tests
from testrunner import common


@pytest.mark.parametrize("ticket, warned", [(None, True), ("some.ticket", False), ("", False)])
def test_only_a_direct_run_is_warned(ticket, warned):
    env = {k: v for k, v in os.environ.items() if k != common.HELD_ENV} | {"PYTHONUTF8": "1"}
    if ticket is not None:
        env[common.HELD_ENV] = ticket
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--collect-only",
                           "library/tests/test_contract.py"], cwd=ROOT, env=env, capture_output=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout + done.stderr
    assert ("fora da fila da máquina" in done.stdout) is warned
