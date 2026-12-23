"""Only for whoever calls pytest by hand: scripts/run_tests.py sets the variable below in every suite it starts, so
its own output never shows this. It warns and does not stop: a test that takes a second needs no queue."""
import os

import pytest


@pytest.hookimpl(trylast=True)          # after pytest's own header
def pytest_sessionstart(session):
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    # present but empty while `scheduler.py --measure` runs the suites
    if reporter and "CLIPFORGE_TEST_LOCK_HELD" not in os.environ:
        reporter.write_line("Aviso: pytest chamado direto fica fora da fila da máquina. Prefira: "
                            "python scripts/run_tests.py <suíte> -- <arquivo>", yellow=True)
