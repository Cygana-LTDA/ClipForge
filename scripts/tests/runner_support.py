"""What the tests of the runner share (scripts/run_tests.py and testrunner/): small files, trees, queues and suites of their own."""
import json
import os
import subprocess
import sys
import textwrap
import time
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import common, kept_results, rendering  # noqa: E402
import jobqueue as jq  # noqa: E402
import suite_map  # noqa: E402

SCRIPTS = Path(__file__).resolve().parents[1]
windows = pytest.mark.skipif(os.name != "nt", reason="Job Object do Windows")


def alive(pid: int) -> bool:
    return pid in jq._parent_pids()


def wait_for(condition, what: str, seconds: float = 30.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, f"esperando {what}"
        time.sleep(0.05)


def script(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(textwrap.dedent(body), encoding="utf-8")
    return path


# a child that leaves a grandchild sleeping and records both pids
SPAWNER = """
    import os, subprocess, sys, time
    grandchild = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    open(sys.argv[1], "w").write(f"{os.getpid()} {grandchild.pid}")
    time.sleep(float(sys.argv[2]))
"""


def own_rules(monkeypatch, *rules) -> None:
    """The rules of --changed for the suites of this test (call it after changing suite_map.SUITES)."""
    monkeypatch.setattr(suite_map, "CHANGE_RULES", list(rules))
    monkeypatch.setattr(suite_map, "LINK_TESTS", {})
    monkeypatch.setattr(suite_map, "API_USES_TESTS", {})


def own_root(tmp_path: Path) -> None:
    """A test file of its own, outside the repository: without an ini, pytest would take a folder
    far above the temp one as its root and try to collect it."""
    script(tmp_path, "pytest.ini", "[pytest]\nmarkers =\n    render: x\n")


def pids_from(path: Path) -> list[int]:
    wait_for(lambda: path.exists() and len(path.read_text().split()) == 2, "os pids do filho e do neto")
    return [int(p) for p in path.read_text().split()]


@pytest.fixture
def no_switch(monkeypatch):
    for name in [k for k in os.environ if rendering.E2E_SWITCH.fullmatch(k)]:
        monkeypatch.delenv(name)


@contextmanager
def somebody_with_the_machine(slots: int, ram_mib: int):
    """Another process, not a parent of the run under test: a child of who has the machine goes on inside its turn."""
    code = """
        import sys; sys.path.insert(0, sys.argv[1]); import run_tests as r
        from testrunner import machine_turns
        with machine_turns.machine_place("outro", need=r.scheduler.Need(int(sys.argv[2]), False, float(sys.argv[3]), 0.0, 50.0)):
            print("tenho", flush=True); sys.stdin.read()
    """
    holder = subprocess.Popen([sys.executable, "-c", textwrap.dedent(code), str(SCRIPTS), str(slots), str(ram_mib)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
                              env={**os.environ, "CLIPFORGE_SCHEDULER_USAGE": "off"})
    try:
        while "tenho" not in (line := holder.stdout.readline()):
            assert line, "o dono das vagas morreu"
        yield
    finally:
        holder.communicate(timeout=20)


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True,
                   capture_output=True)


def machine(monkeypatch, tmp_path, **usage) -> None:
    (tmp_path / "uso.json").write_text(json.dumps({"cpuPercent": 5, "ramTotalMiB": 15500, "vramUsedMiB": 0,
                                                   "vramTotalMiB": 8000, **usage}), encoding="utf-8")
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_USAGE", f"file:{tmp_path / 'uso.json'}")


@pytest.fixture
def sample(tmp_path, monkeypatch):
    """A suite of one test that counts its runs outside the tree and fails while `fail` exists. `state` is the
    tree the runner sees; the tools are not asked, to keep it quick."""
    own_root(tmp_path)
    case = script(tmp_path, "test_sample.py", f"""
        from pathlib import Path
        def test_x():
            here = Path({str(tmp_path)!r})
            with open(here / "runs", "a") as stream:
                stream.write("x")
            assert not (here / "fail").exists()
    """)

    class Sample:
        state = kept_results.TreeState("a", "d", "s")
        fail = tmp_path / "fail"

        def runs(self) -> int:
            return len((tmp_path / "runs").read_text()) if (tmp_path / "runs").exists() else 0

    it = Sample()
    monkeypatch.setattr(suite_map, "SUITES", {"amostra": (suite_map.Step("pytest", str(case)),)})
    monkeypatch.setenv(common.PYTHON_ENV, sys.executable)
    monkeypatch.setattr(kept_results, "tree_state", lambda: it.state)
    monkeypatch.setattr(common, "tool_answer", lambda *a: "x")
    for switch in [k for k in os.environ if rendering.E2E_SWITCH.fullmatch(k)]:
        monkeypatch.delenv(switch)
    return it
