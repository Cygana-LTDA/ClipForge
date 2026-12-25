"""Hand-over between pieces (F3.5, docs/index.html#fila-recursos, «Troca de vez entre pedaços»):
a long job in pieces (render_lock.BuildTurns, used by the vertical ad's build and by the Cenário 3D's
long render) gives its slots away at the end of a piece to a waiting job that goes first, keeps its
place with a seat that carries the remaining time measured in this run, gives way at most 3 times in
a row and always ends.

The remaining-time arithmetic runs without processes; the order, the cap and the proof in
history.jsonl run with real processes on private folders (conftest: machine folder, render-lock
folder, no measurement), so nothing here touches the user's real queues. The long job's pieces wait
for gate files the test opens, because a Python process takes ~1.5 s to start on this machine."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

import render_lock
import scheduler

SCRIPTS = Path(scheduler.__file__).resolve().parent

# The long job: `n` pieces of kind blender-cycles (GPU) through BuildTurns; piece i holds its turn
# until the gate file g<i> exists. Prints the hand-overs as JSON at the end. The log uses perf_counter,
# one clock for every process of the machine: time.time() repeats a value for up to 16 ms on Windows.
LONG = r"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import render_lock
log, gates, n = sys.argv[2], Path(sys.argv[3]), int(sys.argv[4])
def ev(s):
    open(log, "a").write(f"{s} {time.perf_counter()}\n")
with render_lock.BuildTurns("render longo", "long", poll=0.05, render_turns=n, kind="blender-cycles") as turns:
    for i in range(n):
        turns.begin(f"pedaco {i}", True)
        ev(f"P{i} start")
        while not (gates / f"g{i}").exists():
            time.sleep(0.02)
        ev(f"P{i} end")
        turns.end()
print(json.dumps(turns.handovers))
"""

# Another job of the machine queue: logs "<tag> start/end <time>" while it holds its turn.
JOB = r"""
import sys, time
sys.path.insert(0, sys.argv[1])
import scheduler
log, tag, kind, prio, est = sys.argv[2:7]
with scheduler.machine_turn(kind, tag, priority=prio, poll=0.05, label="t",
                            estimate_s=None if est == "none" else float(est)):
    open(log, "a").write(f"{tag} start {time.perf_counter()}\n")
    time.sleep(0.1)
    open(log, "a").write(f"{tag} end {time.perf_counter()}\n")
"""


def _env():
    return {**os.environ, "PYTHONIOENCODING": "utf-8"}


def _long(tmp_path, n):
    return subprocess.Popen([sys.executable, "-c", LONG, str(SCRIPTS), str(tmp_path / "log.txt"), str(tmp_path), str(n)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=_env())


def _job(tmp_path, tag, kind="blender-preview", prio="short", est="none"):
    return subprocess.Popen([sys.executable, "-c", JOB, str(SCRIPTS), str(tmp_path / "log.txt"), tag, kind, prio, est],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=_env())


def _events(tmp_path):
    log = tmp_path / "log.txt"
    if not log.exists():
        return []
    return [(tag, what, float(t)) for tag, what, t in (line.split() for line in log.read_text().splitlines())]


def _has(tmp_path, tag, what="start"):
    return any(t == tag and w == what for t, w, _ in _events(tmp_path))


def _wait(pred, timeout=30, what="condition"):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if pred():
            return
        time.sleep(0.02)
    raise AssertionError(f"{what} never happened")


def _waiting(tag):
    """True once the job `tag` is in the machine queue and has looked at it (it says why it waits)."""
    queue = scheduler.scheduler_dir() / "queue"
    for side in queue.glob("*.job.json"):
        try:
            info = json.loads(side.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if info.get("description") == tag and info.get("state") == "waiting" and info.get("waitReason"):
            return True
    return False


def _open(tmp_path, i):
    (tmp_path / f"g{i}").touch()


def _t(events, tag, what="start"):
    return next(t for g, w, t in events if g == tag and w == what)


def _finish(procs, timeout=60):
    outs = {}
    for tag, p in procs.items():
        out, err = p.communicate(timeout=timeout)
        assert p.returncode == 0, err.decode("utf-8", errors="replace")
        outs[tag] = (out.decode("utf-8", errors="replace"), err.decode("utf-8", errors="replace"))
    return outs


def _history():
    return scheduler.read_history()


@pytest.fixture
def procs():
    """The processes of one test; on a failure they are killed (a gate never opened would leave them
    waiting forever) and their output goes into the failure report."""
    started: dict[str, subprocess.Popen] = {}
    yield started
    alive = {tag: p for tag, p in started.items() if p.poll() is None}
    for p in alive.values():
        p.kill()
    if alive or any(p.returncode for p in started.values()):
        report = []
        for tag, p in started.items():
            out, err = p.communicate(timeout=30)
            report.append(f"--- {tag} (saída {p.returncode})\n{out.decode('utf-8', 'replace')}"
                          f"{err.decode('utf-8', 'replace')}")
        print("\n".join(report).encode("ascii", "replace").decode("ascii"))


# --------------------------------------------------------------------------- remaining time, no processes

def test_remaining_time_is_pieces_left_times_the_time_measured_per_piece():
    est = render_lock.remaining_estimate
    # equal pieces: 2 measured at 10 s and 14 s, 3 left -> 3 x 12 s
    assert est([10.0, 14.0], [1, 1, 1, 1, 1], 2) == pytest.approx(36.0)
    # weighted by frames (Cenário 3D sessions): 96 frames in 30 s -> 0.3125 s/frame x 165 frames left
    assert est([30.0], [96, 45, 120], 1) == pytest.approx(30.0 / 96 * 165)
    # before the first piece ends: the job's own forecast for the weight left, else the history median
    assert est([], [96, 165], 0, estimate_s=83.3) == pytest.approx(83.3)
    assert est([], [1, 1, 1], 0, per_turn_history_s=20.0) == pytest.approx(60.0)
    assert est([], [1, 1, 1], 0) is None
    # the measurement wins over the forecast as soon as one piece is measured
    assert est([5.0], [1, 1, 1], 1, estimate_s=1000.0, per_turn_history_s=99.0) == pytest.approx(10.0)
    # never 0 s while a piece is still running (a caller that miscounted its pieces)
    assert est([5.0, 5.0], [1, 1], 2) == pytest.approx(5.0)


def test_seat_and_turns_write_the_measured_remaining_time_beside_the_ticket():
    queue = scheduler.scheduler_dir() / "queue"

    def sidecar():
        (info,) = [json.loads(p.read_text(encoding="utf-8")) for p in queue.glob("*.job.json")]
        return info
    with render_lock.BuildTurns("cena", poll=0.01, render_turns=3, kind="blender-cycles",
                                weights=[2, 1, 1], estimate_s=40.0) as turns:
        turns.begin("take R1", render=True)
        first = sidecar()
        assert first["remainingS"] == pytest.approx(40.0)            # the forecast: nothing measured yet
        assert first["pieces"] == {"done": 0, "left": 3, "cessions": 0}
        time.sleep(0.2)
        turns.end()
        seat = sidecar()
        assert seat["state"] == "seat"
        run = turns.stages[-1]["runS"]
        # 2 units in `run` seconds, 2 units left: pieces left x the time measured per piece
        assert seat["remainingS"] == pytest.approx(run / 2 * 2)
        # the place of the seat: its class (delivery) and those seconds, in the number every client compares
        assert seat["estimateS"] == pytest.approx(2 * scheduler.CLASS_STEP_S + run)
        assert seat["pieces"] == {"done": 1, "left": 2, "cessions": 0}
        turns.begin("take R2", render=True)
        assert sidecar()["remainingS"] == pytest.approx(run / 2 * 2)
        turns.end()
        turns.begin("take R3", render=True)
        turns.end()
    # nobody waited: two boundaries, no hand-over counted
    assert turns.handovers == [{"after": 1, "ceded": False}, {"after": 2, "ceded": False}]
    starts = [r for r in _history() if r["event"] == "start"]
    assert [r["pieces"]["done"] for r in starts] == [0, 1, 2]
    assert all(r["passed"] is False and r["priority"] == "long" for r in starts)


def test_a_piece_as_short_as_a_clock_step_is_not_another_job():
    """23/12/2026: a piece that started and ended in one step of the Windows clock carried the time of
    its own boundary, and the job counted itself as somebody who had passed it."""
    with render_lock.BuildTurns("cena", poll=0.01, render_turns=2, kind="blender-cycles") as turns:
        turns.begin("take R1", render=True)
        turns.end()
        turns._boundary_ns = next(r["t"] for r in _history() if r["event"] == "start")
        turns.begin("take R2", render=True)
        turns.end()
    assert turns.handovers == [{"after": 1, "ceded": False}]


def test_weights_must_match_the_render_turns():
    with pytest.raises(ValueError):
        render_lock.BuildTurns("x", render_turns=2, weights=[1.0])


def test_dropping_a_ticket_never_raises_while_a_reader_holds_its_sidecar(tmp_path):
    """Regression found by F3.5: Windows refuses to delete a file another process has open, and every
    waiter reads the sidecars on each poll. The unguarded unlink in scheduler._drop crashed a long job
    while it released its seat between two pieces; deletes now retry and never raise, like the C#
    client's Drop."""
    queue, rqueue = tmp_path / "queue", tmp_path / "render"
    queue.mkdir()
    rqueue.mkdir()
    name = f"{time.time_ns():020d}-1-long-{time.time_ns():020d}-0.ticket"
    side = queue / (Path(name).stem + ".job.json")
    side.write_text("{}", encoding="utf-8")
    (queue / name).write_text("x", encoding="utf-8")
    with open(side, encoding="utf-8"):
        t0 = time.monotonic()
        scheduler._drop(queue, rqueue, name, None, None)       # must not raise
        assert time.monotonic() - t0 < 5
    assert not (queue / name).exists()
    assert scheduler._try_delete(side) and not side.exists()


# --------------------------------------------------------------------------- real processes

def test_a_job_that_ends_sooner_passes_the_seat_and_a_longer_one_waits_for_the_whole_job(tmp_path, procs):
    """Order by remaining time at the boundary (F3.5, and the build's stages alike): a waiting long
    job forecast to end sooner than the long job's remaining pieces starts in the gap; one forecast
    to end later waits behind the seat until the long job ends."""
    procs["long"] = _long(tmp_path, 2)
    _wait(lambda: _has(tmp_path, "P0"), what="P0 start")
    procs["curto"] = _job(tmp_path, "curto", prio="long", est="0.001")
    procs["demorado"] = _job(tmp_path, "demorado", prio="long", est="1000000")
    _wait(lambda: _waiting("curto") and _waiting("demorado"), what="both jobs waiting")
    _open(tmp_path, 0)
    _wait(lambda: _has(tmp_path, "P1"), what="P1 start")
    time.sleep(0.5)
    assert not _has(tmp_path, "demorado"), "the longer job passed the seat"
    _open(tmp_path, 1)
    outs = _finish(procs)
    ev = _events(tmp_path)
    assert _t(ev, "P0", "end") < _t(ev, "curto") < _t(ev, "curto", "end") < _t(ev, "P1")
    assert _t(ev, "P1", "end") < _t(ev, "demorado")
    assert json.loads(outs["long"][0]) == [{"after": 1, "ceded": True}]
    assert scheduler.overlaps(_history(), gpu_only=True) == []


def test_long_job_gives_way_between_pieces_at_most_three_times_in_a_row_and_ends(tmp_path, procs):
    """Aceites 1 and 3 of F3.5 with fake processes: a preview asked while a piece runs starts at the
    end of that piece (never earlier: no interruption), three in a row; at the fourth boundary the
    long job keeps its slots for the next piece (a `hold` line in the history), the count starts
    again, and the waiting preview gets the following boundary. The history proves the order."""
    n = 6
    procs["long"] = _long(tmp_path, n)
    _wait(lambda: _has(tmp_path, "P0"), what="P0 start")
    for b in range(5):
        tag = f"S{b}"
        if b <= 3:                         # S3 is asked during P3 and waits through the hold
            procs[tag] = _job(tmp_path, tag)
            _wait(lambda: _waiting(tag), what=f"{tag} waiting")
            time.sleep(0.2)
        _open(tmp_path, b)
        _wait(lambda: _has(tmp_path, f"P{b + 1}"), what=f"P{b + 1} start")
        if b == 3:
            time.sleep(0.5)
            assert not _has(tmp_path, "S3"), "the long job gave way a fourth time in a row"
    _open(tmp_path, 5)
    outs = _finish(procs)
    ev = _events(tmp_path)
    # the three first previews: each between the end of its piece and the start of the next one
    for b in range(3):
        assert _t(ev, f"P{b}", "end") < _t(ev, f"S{b}") < _t(ev, f"S{b}", "end") < _t(ev, f"P{b + 1}"), b
    # the cap: S3 waited through P4, then took the next boundary (the count started again)
    assert _t(ev, "P4", "end") < _t(ev, "S3") < _t(ev, "S3", "end") < _t(ev, "P5")
    assert json.loads(outs["long"][0]) == [{"after": 1, "ceded": True}, {"after": 2, "ceded": True},
                                           {"after": 3, "ceded": True}, {"after": 4, "held": True},
                                           {"after": 5, "ceded": True}]
    assert "cedeu a vez 3 vez(es) seguidas" in outs["long"][1]
    # proof in history.jsonl: the hold line, the long job's turns and the previews in between,
    # never two GPU jobs at once
    hist = _history()
    (hold,) = [r for r in hist if r["event"] == "hold"]
    assert hold["cessions"] == 3 and hold["stage"] == "pedaco 3" and hold["kind"] == "blender-cycles"
    order = [(r["event"], r.get("description", "").split(": ")[-1]) for r in hist
             if r["event"] == "start" or r["event"] == "hold"]
    assert order == [("start", "pedaco 0"), ("start", "S0"), ("start", "pedaco 1"), ("start", "S1"),
                     ("start", "pedaco 2"), ("start", "S2"), ("start", "pedaco 3"), ("hold", "pedaco 3"),
                     ("start", "S3"), ("start", "pedaco 5")]
    long_starts = [r for r in hist if r["event"] == "start" and r["kind"] == "blender-cycles"]
    assert [r["passed"] for r in long_starts] == [False, True, True, True, True]
    assert [r["pieces"]["cessions"] for r in long_starts] == [0, 0, 1, 2, 0]
    assert scheduler.overlaps(hist, gpu_only=True) == []
    assert not list((scheduler.scheduler_dir() / "queue").glob("*.ticket"))
