"""testrunner/execution.py and process_tree.py: a process tree below normal priority that leaves nothing behind, a RAM
ceiling that says when it refused something, and what a run used."""
import signal
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import common, execution  # noqa: E402
from runner_support import SCRIPTS, SPAWNER, alive, pids_from, script, wait_for, windows  # noqa: E402


@windows
def test_the_children_run_below_normal_priority(tmp_path):
    out = tmp_path / "priority"
    code = script(tmp_path, "prio.py", """
        import ctypes, sys
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.GetPriorityClass.argtypes = [ctypes.c_void_p]
        open(sys.argv[1], "w").write(str(k.GetPriorityClass(k.GetCurrentProcess())))
    """)
    assert execution.run_process([sys.executable, str(code), str(out)], tmp_path, common.child_env(),
                                 0, execution.Peaks()) == 0
    assert int(out.read_text()) == subprocess.BELOW_NORMAL_PRIORITY_CLASS


@windows
def test_what_a_step_leaves_behind_is_killed(tmp_path, capsys):
    pids = tmp_path / "pids"
    cmd = [sys.executable, str(script(tmp_path, "spawn.py", SPAWNER)), str(pids), "0"]
    peaks = execution.Peaks()
    assert execution.run_process(cmd, tmp_path, common.child_env(), 0, peaks) == 0
    child, grandchild = pids_from(pids)
    wait_for(lambda: not alive(grandchild), "o neto morrer")
    assert "deixou para trás" in capsys.readouterr().out
    assert peaks.total_processes >= 2 and peaks.commit_mib > 0


RUNNER = """
    import sys
    sys.path.insert(0, sys.argv[1])
    import signal
    import run_tests
    from testrunner import common, execution
    from pathlib import Path
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    try:
        execution.run_process([sys.executable, sys.argv[2], sys.argv[3], "120"], Path(sys.argv[4]),
                              common.child_env(), 0, execution.Peaks())
    except KeyboardInterrupt:
        sys.exit(130)
"""


@windows
@pytest.mark.parametrize("how", ["death", "ctrl-break"])
def test_the_whole_tree_dies_with_the_runner(tmp_path, how):
    """Ctrl+C (sent here as Ctrl+Break, the only console event one process can aim at another) and a
    runner killed from outside both take the grandchildren with them."""
    pids = tmp_path / "pids"
    runner = subprocess.Popen(
        [sys.executable, str(script(tmp_path, "runner.py", RUNNER)), str(SCRIPTS),
         str(script(tmp_path, "spawn.py", SPAWNER)), str(pids), str(tmp_path)],
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        child, grandchild = pids_from(pids)
        assert alive(child) and alive(grandchild)
        if how == "death":
            runner.kill()
        else:
            runner.send_signal(signal.CTRL_BREAK_EVENT)
        runner.wait(timeout=30)
        wait_for(lambda: not alive(child) and not alive(grandchild), "a árvore morrer")
    finally:
        if runner.poll() is None:
            runner.kill()


@windows
def test_the_ram_ceiling_refuses_the_allocation_and_says_so(tmp_path, capsys):
    code = script(tmp_path, "hog.py", """
        try:
            data = bytearray(600 * 1024 * 1024)
        except MemoryError:
            raise SystemExit(3)
    """)
    peaks = execution.Peaks()
    assert execution.run_process([sys.executable, str(code)], tmp_path, common.child_env(), 300, peaks) == 3
    assert "teto de RAM de 300 MiB" in capsys.readouterr().out
    assert peaks.commit_mib <= 300
