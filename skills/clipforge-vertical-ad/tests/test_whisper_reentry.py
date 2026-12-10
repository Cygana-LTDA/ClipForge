"""whisper_lock.py re-entry: a command wrapped by the queue that takes its own turn (ingest.py)
runs inside the wrapper's turn instead of waiting behind it, and the impasse that is still
possible is named in the log and in --status.

IRISAC «O desconto das duas» (09/12/2026): ingest.py ran inside whisper_lock.py, as the SKILL.md
showed for speakers.py, and waited 20 min at position 2 for the slot its own parent held."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

import whisper_lock

SCRIPT = Path(whisper_lock.__file__).resolve()
SCRIPTS = SCRIPT.parent

# A command that queues by itself, like ingest.py: prints whether it ran inside the parent's turn.
SELF_QUEUING = (
    "import sys\n"
    f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
    "from pathlib import Path\n"
    "import whisper_lock as w\n"
    "q = Path(sys.argv[1]) / 'queue'\n"
    "with w.fifo_turn(q, 'filho', poll=0.1, label='ingest') as t:\n"
    "    print('held', t.held, len(list(q.glob('*.ticket'))), flush=True)\n"
)


@pytest.fixture(autouse=True)
def _no_inherited_turn(monkeypatch):
    monkeypatch.delenv(whisper_lock.HELD_ENV, raising=False)


def test_a_self_queuing_command_inside_the_wrapper_runs_in_the_parent_turn(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPT), "--lock-dir", str(tmp_path), "--poll", "0.1", "--",
                        sys.executable, "-c", SELF_QUEUING, str(tmp_path)],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    # one ticket in the queue (the wrapper's), and the child did not wait for another slot
    assert "held True 1" in r.stdout
    assert "vez do comando pai" in r.stderr and "na fila: posição 2" not in r.stderr
    assert not list((tmp_path / "queue").glob("*.ticket"))


def test_the_variable_is_only_honoured_for_a_live_ticket_of_the_same_queue(tmp_path, monkeypatch):
    whisper = tmp_path / "whisper" / "queue"
    render = tmp_path / "render" / "queue"
    with whisper_lock.fifo_turn(whisper, "pai", poll=0.05) as outer:
        assert not outer.held
        monkeypatch.setenv(whisper_lock.HELD_ENV, outer.ticket)
        with whisper_lock.fifo_turn(whisper, "filho", poll=0.05) as inner:
            assert inner.held and inner.ticket == outer.ticket
            assert len(list(whisper.glob("*.ticket"))) == 1
        # another queue folder (the render queue, or a Whisper queue with its own --lock-dir) has
        # its own slot: the child queues there as usual
        with whisper_lock.fifo_turn(render, "render", poll=0.05) as other:
            assert not other.held and other.ticket != outer.ticket
    # the parent's ticket is gone: the variable left behind no longer skips the queue
    with whisper_lock.fifo_turn(whisper, "depois", poll=0.05) as late:
        assert not late.held


@pytest.mark.parametrize("value", ["", "x.ticket", "../queue/123.ticket", "00000000000000000001-1.ticket"])
def test_unknown_or_missing_tickets_are_ignored(tmp_path, monkeypatch, value):
    monkeypatch.setenv(whisper_lock.HELD_ENV, value)
    assert whisper_lock.held_turn(tmp_path / "queue") is None


def test_a_dead_holder_does_not_let_the_child_skip_the_queue(tmp_path, monkeypatch):
    queue = tmp_path / "queue"
    queue.mkdir()
    old = queue / f"{time.time_ns() - 60 * 10**9:020d}-999999-long-{time.time_ns() - 60 * 10**9:020d}-0.ticket"
    old.write_text("pai que morreu")                 # nobody holds its lock: stale
    monkeypatch.setenv(whisper_lock.HELD_ENV, old.name)
    assert whisper_lock.held_turn(queue) is None


def _ticket(pid: int, n: int) -> whisper_lock.Ticket:
    name = f"{1000 + n:020d}-{pid}-long-{1000 + n:020d}-0.ticket"
    return whisper_lock.parse_ticket(Path(name))


def test_impasse_is_a_ticket_waiting_behind_an_ancestor():
    # 10 (wrapper) -> 11 (venv launcher) -> 12 (ingest.py); 20 is an unrelated job
    parents = {12: 11, 11: 10, 10: 1, 20: 1, 21: 20}
    wrapper, ingest, other, other_child = _ticket(10, 1), _ticket(12, 2), _ticket(20, 3), _ticket(21, 4)
    assert whisper_lock.ancestors(12, parents) == [11, 10, 1]
    assert whisper_lock.impasses([wrapper, ingest], parents) == [(1, 0)]
    # an unrelated job between them does not hide it
    assert whisper_lock.impasses([wrapper, other, ingest], parents) == [(2, 0)]
    # a parent queued BEHIND its child is no impasse: the child runs first and ends
    assert whisper_lock.impasses([other_child, other], parents) == []
    assert whisper_lock.impasses([wrapper, other], parents) == []
    # a cycle in a stale parent table does not loop forever
    assert whisper_lock.ancestors(5, {5: 6, 6: 5}) == [6]


def test_parent_table_knows_this_process():
    parents = whisper_lock._parent_pids()
    if not parents:
        pytest.skip("process table not readable here")
    assert parents.get(os.getpid()) == os.getppid()


# A parent that holds the slot itself (fifo_turn, no wrapper, so no variable) and runs a child that
# queues too: the old impasse. The child is started with the variable removed.
HOLDER = (
    "import os, subprocess, sys\n"
    f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
    "from pathlib import Path\n"
    "import whisper_lock as w\n"
    "q = Path(sys.argv[1]) / 'queue'\n"
    "env = {k: v for k, v in os.environ.items() if k != w.HELD_ENV}\n"
    "with w.fifo_turn(q, 'pai segura a vaga', poll=0.1):\n"
    "    subprocess.call([sys.executable, '-c', sys.argv[2], sys.argv[1]], env=env)\n"
)


def test_status_and_the_waiting_child_name_the_impasse(tmp_path):
    env = {**{k: v for k, v in os.environ.items() if k != whisper_lock.HELD_ENV}, "PYTHONIOENCODING": "utf-8"}
    p = subprocess.Popen([sys.executable, "-c", HOLDER, str(tmp_path), SELF_QUEUING],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=os.name != "nt")
    try:
        deadline = time.time() + 30
        while time.time() < deadline and len(list((tmp_path / "queue").glob("*.ticket"))) < 2:
            time.sleep(0.1)
        time.sleep(0.5)                      # let the child print its waiting message
        r = subprocess.run([sys.executable, str(SCRIPT), "--lock-dir", str(tmp_path), "--status"],
                           capture_output=True, text=True, encoding="utf-8", timeout=30, env=env)
        assert "impasse: a posição 2 é filha da posição 1" in r.stdout, r.stdout
    finally:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        else:
            import signal
            os.killpg(p.pid, signal.SIGKILL)
        out, err = p.communicate(timeout=30)
    assert "impasse: quem está à frente" in err.decode("utf-8", "replace")
