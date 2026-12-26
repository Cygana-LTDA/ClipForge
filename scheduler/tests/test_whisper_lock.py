"""whisper_lock.py: one transcription at a time, in arrival order, and no orphan blocks the queue."""
import subprocess
import sys
import time
from pathlib import Path

import whisper_lock

SCRIPT = Path(whisper_lock.__file__).resolve()

# Child: logs "<tag> start/end <time>", waits for the gate file (if any) and sleeps, so overlaps and order are visible.
CHILD = """
import sys, time
from pathlib import Path
p, tag, d = sys.argv[1], sys.argv[2], float(sys.argv[3])
gate = Path(sys.argv[4]) if len(sys.argv) > 4 else None
open(p, "a").write(f"{tag} start {time.perf_counter()}\\n")
until = time.monotonic() + 60
while gate is not None and not gate.exists():
    assert time.monotonic() < until, "the test never opened the gate"
    time.sleep(0.02)
time.sleep(d)
open(p, "a").write(f"{tag} end {time.perf_counter()}\\n")
"""


def _spawn(lock_dir, log, tag, secs, gate=None):
    return subprocess.Popen([sys.executable, str(SCRIPT), "--lock-dir", str(lock_dir), "--poll", "0.1",
                             "--", sys.executable, "-c", CHILD, str(log), tag, str(secs)] + ([str(gate)] if gate else []),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def _wait_ticket(lock_dir, n):
    deadline = time.time() + 10
    while time.time() < deadline:
        if len(list((lock_dir / "queue").glob("*.ticket"))) >= n:
            return
        time.sleep(0.05)
    raise AssertionError(f"{n} tickets never appeared")


def test_fifo_and_no_overlap(tmp_path):
    log, gate = tmp_path / "log.txt", tmp_path / "gate"
    procs = []
    try:
        for i, tag in enumerate(["A", "B", "C", "D"]):
            procs.append(_spawn(tmp_path, log, tag, 0.3, gate if i == 0 else None))
            _wait_ticket(tmp_path, i + 1)  # enforce arrival order
    finally:
        gate.touch()                       # A holds its turn until the other three are in the queue
    for p in procs:
        assert p.wait(timeout=60) == 0, p.stderr.read().decode(errors="replace")
    events = [line.split() for line in log.read_text().splitlines()]
    assert [e[0] for e in events if e[1] == "start"] == ["A", "B", "C", "D"]
    for prev_end, nxt_start in zip(events[1::2], events[2::2]):
        assert prev_end[1] == "end" and nxt_start[1] == "start"
        assert float(nxt_start[2]) >= float(prev_end[2])
    assert not list((tmp_path / "queue").glob("*.ticket"))


def test_stale_ticket_is_removed(tmp_path):
    queue = tmp_path / "queue"
    queue.mkdir()
    old = queue / f"{time.time_ns() - 60 * 10**9:020d}-999999.ticket"
    old.write_text("crashed caller")
    log = tmp_path / "log.txt"
    p = _spawn(tmp_path, log, "A", 0)
    assert p.wait(timeout=30) == 0
    assert not old.exists()
    assert "A start" in log.read_text()


def test_young_unlocked_ticket_is_not_stale(tmp_path):
    young = tmp_path / f"{time.time_ns():020d}-1.ticket"
    young.write_text("x")
    assert not whisper_lock._is_stale(young, time.time_ns())
    later = time.time_ns() + int((whisper_lock.STALE_GRACE_S + 1) * 1e9)
    assert whisper_lock._is_stale(young, later)


def test_exit_code_is_forwarded(tmp_path):
    rc = subprocess.call([sys.executable, str(SCRIPT), "--lock-dir", str(tmp_path), "--",
                          sys.executable, "-c", "raise SystemExit(7)"])
    assert rc == 7


def test_a_worktree_uses_the_queue_of_the_main_checkout(tmp_path, monkeypatch):
    """Two checkouts must not run Whisper side by side, each with a queue of its own."""
    main = tmp_path / "main"
    git_dir = main / ".git" / "worktrees" / "w"
    git_dir.mkdir(parents=True)
    (git_dir / "commondir").write_text("../..\n", encoding="utf-8")
    worktree = tmp_path / "main" / ".claude" / "worktrees" / "w"
    worktree.mkdir(parents=True)
    (worktree / ".git").write_text(f"gitdir: {git_dir.as_posix()}\n", encoding="utf-8")
    assert whisper_lock.main_checkout(worktree) == main.resolve()
    assert whisper_lock.main_checkout(main) == main                          # `.git` is a folder
    assert whisper_lock.main_checkout(tmp_path) == tmp_path                  # no git at all
    submodule = tmp_path / "sub"
    submodule.mkdir()
    (submodule / ".git").write_text("gitdir: ../main/.git\n", encoding="utf-8")
    assert whisper_lock.main_checkout(submodule) == submodule

    monkeypatch.delenv("CLIPFORGE_WHISPER_LOCK_DIR", raising=False)
    default = whisper_lock.main_checkout(whisper_lock.REPO) / "artifacts" / "vertical-ad" / "_whisper-lock"
    assert whisper_lock.lock_dir(None) == whisper_lock.DEFAULT_DIR == default
    monkeypatch.setenv("CLIPFORGE_WHISPER_LOCK_DIR", str(tmp_path / "other"))
    assert whisper_lock.lock_dir(None) == tmp_path / "other"
    assert whisper_lock.lock_dir(str(tmp_path / "arg")) == tmp_path / "arg"
