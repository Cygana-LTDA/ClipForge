"""Render/Whisper queue priorities: short jobs first without preemption, a starvation guard, builds
that release the slot between stages, mixed old/new tickets, and the waiting messages.

Every job runs in its own process (OS byte-range locks are per process on POSIX) on a private
lock folder; nothing here touches the user's real queues. The first holder keeps the slot until
the test opens a gate file: a Python process takes ~1.5 s to start on this machine, so fixed
sleeps would let it finish before the next jobs are even queued."""
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

import jobqueue
import render_lock
import whisper_lock

SCRIPTS = Path(whisper_lock.__file__).resolve().parent
LEGACY = Path(__file__).resolve().parent / "fixtures" / "legacy_queue"

# A queue job: logs "<tag> start/end <time>" while holding the turn (until the gate, if any).
JOB = r"""
import sys, time
sys.path.insert(0, sys.argv[1])
from pathlib import Path
lock, log, tag, prio, secs = sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], float(sys.argv[6])
gate = Path(sys.argv[7]) if len(sys.argv) > 7 else None
if prio == "legacy":
    import legacy_whisper_lock as w
    turn = w.fifo_turn(Path(lock) / "queue", tag, poll=0.05, label="t")
else:
    import whisper_lock as w
    turn = w.fifo_turn(Path(lock) / "queue", tag, poll=0.05, label="t", priority=prio)
with turn:
    open(log, "a").write(f"{tag} start {time.perf_counter()}\n")
    while gate is not None and not gate.exists():
        time.sleep(0.02)
    time.sleep(secs)
    open(log, "a").write(f"{tag} end {time.perf_counter()}\n")
"""

# A long build: base and frames under the render slot, audio between them without it.
BUILD = r"""
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import render_lock
log, gate = sys.argv[2], Path(sys.argv[3])
def ev(s):
    open(log, "a").write(f"{s} {time.perf_counter()}\n")
with render_lock.BuildTurns("ws", "long", poll=0.05, render_turns=2) as turns:
    for st, render, secs in (("base", True, 0.1), ("audio", False, 0.8), ("frames", True, 0.2)):
        turns.begin(st, render)
        ev(f"B{st} start")
        while st == "base" and not gate.exists():
            time.sleep(0.02)
        time.sleep(secs)
        ev(f"B{st} end")
        turns.end()
print(turns.summary())
"""


def _env(extra=None):
    return {**os.environ, **(extra or {}), "PYTHONIOENCODING": "utf-8"}


def _job(lock_dir, log, tag, prio, secs, env=None, gate=None):
    path = LEGACY if prio == "legacy" else SCRIPTS
    args = [sys.executable, "-c", JOB, str(path), str(lock_dir), str(log), tag, prio, str(secs)]
    return subprocess.Popen(args + ([str(gate)] if gate else []), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=_env(env))


def _wait_tickets(lock_dir, n, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if len(list((lock_dir / "queue").glob("*.ticket"))) >= n:
            return
        time.sleep(0.02)
    raise AssertionError(f"{n} tickets never appeared")


def _finish(procs):
    errs = {}
    for tag, p in procs.items():
        out, err = p.communicate(timeout=60)
        assert p.returncode == 0, err.decode("utf-8", errors="replace")
        errs[tag] = err.decode("utf-8", errors="replace")
    return errs


def _events(log):
    return [(tag, what, float(t)) for tag, what, t in (line.split() for line in log.read_text().splitlines())]


def _starts(events):
    return [tag for tag, what, _ in events if what == "start"]


def _assert_no_overlap(events):
    running = None
    for tag, what, _ in events:
        if what == "start":
            assert running is None, f"{tag} started while {running} was running"
            running = tag
        else:
            assert running == tag
            running = None


def _queue_behind_holder(tmp_path, holder, others, env=None):
    """Start `holder` (tag, priority), queue `others` in order behind it, then let it finish."""
    log, gate = tmp_path / "log.txt", tmp_path / "gate"
    tag, prio = holder
    procs = {tag: _job(tmp_path, log, tag, prio, 0.05, env, gate)}
    _wait_tickets(tmp_path, 1)
    for i, (tag, prio) in enumerate(others):
        procs[tag] = _job(tmp_path, log, tag, prio, 0.1, env)
        _wait_tickets(tmp_path, i + 2)
    time.sleep(0.3)                     # let every waiter print its position once
    gate.touch()
    return _finish(procs), _events(log)


def test_short_job_goes_before_waiting_long_but_never_preempts(tmp_path):
    errs, events = _queue_behind_holder(tmp_path, ("A", "long"), [("L", "long"), ("S", "short")])
    assert _starts(events) == ["A", "S", "L"]
    _assert_no_overlap(events)          # S waited for A to finish: no preemption
    # visible queue: position, who is ahead and whether it runs, the wait and the run time
    assert "na fila: posição 2 de 3 (curta" in errs["S"] and "A (rodando há" in errs["S"]
    assert "À frente: A (rodando" in errs["L"] and "S (na fila há" in errs["L"]
    assert "vez obtida após" in errs["S"] and "vez liberada após" in errs["S"]
    # refreshed when the queue changes, not on every poll
    assert errs["S"].count("na fila: posição") <= 2
    assert not list((tmp_path / "queue").glob("*.ticket"))
    assert not (tmp_path / "running.json").exists()


def test_starvation_guard_lets_the_long_job_in_after_the_cap(tmp_path):
    errs, events = _queue_behind_holder(tmp_path, ("A", "long"),
                                        [("L", "long"), ("S1", "short"), ("S2", "short"), ("S3", "short")],
                                        env={"CLIPFORGE_QUEUE_MAX_SHORT_BYPASS": "2"})
    # two shorts pass L, then L runs (and clears the marks), then the last short
    assert _starts(events) == ["A", "S1", "S2", "L", "S3"]
    _assert_no_overlap(events)
    assert whisper_lock.bypass_count(tmp_path / "queue") == 0


def test_a_finished_long_job_does_not_count_as_passed_over(tmp_path, monkeypatch):
    """The guard counts the shorts that pass a waiting long job. One that ended while the short took the slot is not
    waiting: its mark let the next long in one short too soon (1 run in 30 of the test above, 25/12/2026)."""
    queue = tmp_path / "queue"
    name, ticket = jobqueue.enqueue(queue, "long", "t", "long")
    take = jobqueue._try_lock

    def long_ends_first(fh):                                 # after the short looked at the queue, before the slot is its own
        nonlocal ticket
        if ticket is not None and Path(fh.name).name == "active.lock":
            jobqueue.release(queue, name, ticket)
            ticket = None
        return take(fh)

    monkeypatch.setattr(jobqueue, "_try_lock", long_ends_first)
    with jobqueue.fifo_turn(queue, "short", poll=0.01, label="t", priority="short"):
        assert ticket is None and jobqueue.bypass_count(queue) == 0


def test_a_job_leaves_the_queue_before_the_slot_is_free(tmp_path, monkeypatch):
    queue, free = tmp_path / "queue", jobqueue._unlock
    left = []

    def unlock(fh):
        if Path(fh.name).name == "active.lock":
            left.append(sorted(p.name for p in queue.glob("*.ticket")))
        free(fh)

    monkeypatch.setattr(jobqueue, "_unlock", unlock)
    with jobqueue.fifo_turn(queue, "job", poll=0.01, label="t"):
        pass
    assert left == [[]]


def test_long_build_releases_the_slot_between_stages(tmp_path):
    log, gate = tmp_path / "log.txt", tmp_path / "gate"
    build = subprocess.Popen([sys.executable, "-c", BUILD, str(SCRIPTS), str(log), str(gate)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             env=_env({"CLIPFORGE_RENDER_LOCK_DIR": str(tmp_path)}))
    _wait_tickets(tmp_path, 1)
    procs = {"L2": _job(tmp_path, log, "L2", "long", 0.1)}    # a younger long build
    _wait_tickets(tmp_path, 2)
    procs["S"] = _job(tmp_path, log, "S", "short", 0.1)       # a range preview
    _wait_tickets(tmp_path, 3)
    gate.touch()
    out, err = build.communicate(timeout=60)
    assert build.returncode == 0, err.decode("utf-8", errors="replace")
    _finish(procs)
    events = _events(log)
    # the preview runs in the gap; the younger long build waits for the whole build (its seat)
    starts = _starts(events)
    assert starts in (["Bbase", "S", "Baudio", "Bframes", "L2"], ["Bbase", "Baudio", "S", "Bframes", "L2"])
    _assert_no_overlap([e for e in events if e[0] != "Baudio"])   # audio runs outside the slot
    assert re.fullmatch(r"fila \d+ s · base \d+ s · audio \d+ s · frames \d+ s", out.decode().strip())


def test_build_turns_keep_seniority_and_record_times(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(tmp_path))
    queue = tmp_path / "queue"
    with render_lock.BuildTurns("ws", poll=0.01, render_turns=2) as turns:
        turns.begin("base", render=True)
        first = turns.seniority_ns
        assert [whisper_lock.parse_ticket(p).priority for p in queue.glob("*.ticket")] == ["long"]
        turns.end()
        seat = [whisper_lock.parse_ticket(p) for p in queue.glob("*.ticket")]
        assert len(seat) == 1 and seat[0].seniority_ns == first          # the seat between stages
        turns.begin("audio", render=False)
        turns.end()
        while time.time_ns() == first:             # the clock of Windows moves in steps: let it pass
            time.sleep(0.001)
        turns.begin("frames", render=True)
        (ticket,) = [whisper_lock.parse_ticket(p) for p in queue.glob("*.ticket")]
        assert ticket.seniority_ns == first and ticket.enqueued_ns > first
        turns.end()
        assert not list(queue.glob("*.ticket"))                          # last render turn: no seat
    assert [s["stage"] for s in turns.stages] == ["base", "audio", "frames"]
    assert [s["render"] for s in turns.stages] == [True, False, True]
    assert all(s["queueS"] >= 0 and s["runS"] >= 0 for s in turns.stages)
    assert turns.summary() == "fila 0 s · base 0 s · audio 0 s · frames 0 s"


def test_build_turns_release_everything_on_error(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(tmp_path))
    with pytest.raises(RuntimeError):
        with render_lock.BuildTurns("ws", poll=0.01, render_turns=3) as turns:
            turns.begin("base", render=True)
            turns.end()                                  # leaves a seat
            turns.begin("frames", render=True)
            raise RuntimeError("ffmpeg failed")
    assert not list((tmp_path / "queue").glob("*.ticket"))
    with render_lock.render_turn("next", poll=0.01) as turn:     # the slot is free again
        assert turn.wait_s < 1


def test_mixed_legacy_tickets_keep_order_and_exclusivity(tmp_path):
    errs, events = _queue_behind_holder(tmp_path, ("O", "legacy"),
                                        [("S", "short"), ("L", "long"), ("O2", "legacy")])
    # O2 (old code) waits for every older ticket by name; S and L order themselves by priority
    assert _starts(events) == ["O", "S", "L", "O2"]
    _assert_no_overlap(events)
    # an old holder writes no running.json: a new waiter lists it as a legacy ticket ahead or,
    # when no ticket is ahead by its own order, says an older script holds the slot
    assert "O (na fila há" in errs["L"] and "legado" in errs["L"]
    assert "processo sem registro (versão anterior do script)" in errs["S"]


def test_old_waiter_and_younger_short_race_without_deadlock(tmp_path):
    # W (old code) does not wait for the younger S; S does not wait for the long W: both try
    # active.lock when O finishes and the OS lock decides
    errs, events = _queue_behind_holder(tmp_path, ("O", "legacy"), [("W", "legacy"), ("S", "short")])
    assert _starts(events)[0] == "O" and sorted(_starts(events)[1:]) == ["S", "W"]
    _assert_no_overlap(events)


def test_a_ticket_another_job_is_looking_at_goes_all_the_same(tmp_path):
    """Windows does not delete an open file, and the ticket stayed in front of the next job until it counted as abandoned."""
    name, handle = jobqueue.enqueue(tmp_path / "queue", "quem acabou")
    looking = open(tmp_path / "queue" / name, "rb")
    closing = threading.Timer(0.05, looking.close)
    closing.start()
    jobqueue.release(tmp_path / "queue", name, handle)
    closing.join()
    assert not (tmp_path / "queue" / name).exists()


def test_stale_tickets_of_both_formats_are_removed(tmp_path):
    queue = tmp_path / "queue"
    queue.mkdir()
    old_ns = time.time_ns() - 60 * 10**9
    legacy = queue / f"{old_ns:020d}-999998.ticket"
    new = queue / f"{old_ns:020d}-999999-short-{old_ns:020d}-0.ticket"
    for p in (legacy, new):
        p.write_text("crashed caller")
    (tmp_path / "running.json").write_text('{"ticket": "%s", "startedNs": 1}' % new.name)
    log = tmp_path / "log.txt"
    err = _finish({"A": _job(tmp_path, log, "A", "long", 0)})["A"]
    assert not legacy.exists() and not new.exists()
    assert "ticket abandonado removido" in err
    assert _starts(_events(log)) == ["A"]


def test_order_key_and_ticket_names():
    q = Path("q")
    legacy = whisper_lock.parse_ticket(q / f"{5:020d}-10.ticket")
    assert legacy.legacy and legacy.priority == "long" and legacy.seniority_ns == 5
    short = whisper_lock.parse_ticket(q / f"{9:020d}-11-short-{9:020d}-0.ticket")
    seat = whisper_lock.parse_ticket(q / f"{8:020d}-12-long-{1:020d}-3.ticket")
    assert not short.legacy and seat.seniority_ns == 1 and seat.enqueued_ns == 8
    key = whisper_lock.order_key
    assert sorted([legacy, short, seat], key=lambda t: key(t, True)) == [short, seat, legacy]
    assert sorted([legacy, short, seat], key=lambda t: key(t, False)) == [seat, legacy, short]
    # the name keeps the old `<time_ns>-<pid>` prefix, so old scripts order new tickets by arrival
    assert whisper_lock._ticket_ns(short.name) == 9


def test_status_shows_priority_state_and_age(tmp_path, capsys):
    queue = tmp_path / "queue"
    with whisper_lock.fifo_turn(queue, "ws: base", poll=0.01, label="t"):
        queue.joinpath(f"{time.time_ns():020d}-4242.ticket").write_text("old script job")
        whisper_lock.status(queue, "render_lock")
    out = capsys.readouterr().out
    lines = out.splitlines()
    assert "curtas primeiro" in out
    assert any("rodando" in ln and "longa" in ln and "ws: base" in ln for ln in lines)
    assert any("na fila" in ln and "legado" in ln and "old script job" in ln for ln in lines)


def _sidecars(directory: Path) -> list[dict]:
    import json
    return [json.loads(p.read_text(encoding="utf-8")) for p in (directory / "queue").glob("*.job.json")]


def _history_kinds() -> list[tuple]:
    import json
    import scheduler
    path = scheduler.scheduler_dir() / "history.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [(r["event"], r["kind"], r.get("stage")) for r in rows]


def test_render_turn_kind_defaults_to_vertical_ad_and_is_passed_on():
    """`kind` reaches the scheduler (ticket sidecar and history); the default stays
    vertical-ad-render, so every caller from before the parameter is unchanged."""
    import scheduler
    machine = scheduler.scheduler_dir()
    with render_lock.render_turn("antigo", poll=0.01) as turn:
        assert turn.kind == "vertical-ad-render"
        assert [i["kind"] for i in _sidecars(machine)] == ["vertical-ad-render"]
    with render_lock.render_turn("cena 3d", render_lock.SHORT, poll=0.01, kind="blender-preview") as turn:
        assert turn.kind == "blender-preview"
        (info,) = _sidecars(machine)
        assert info["kind"] == "blender-preview"
        # the row of job-resources.json, not the vertical ad's: the Blender jobs reserve the GPU
        assert info["need"] == scheduler.resolve_need("blender-preview", scheduler.load_profile(machine)).to_json()
    assert [k for e, k, _ in _history_kinds() if e == "end"] == ["vertical-ad-render", "blender-preview"]


def test_build_turns_kind_reaches_every_turn_and_seat():
    import scheduler
    machine = scheduler.scheduler_dir()
    with render_lock.BuildTurns("cena", poll=0.01, render_turns=2, kind="blender-cycles") as turns:
        turns.begin("take R1", render=True)
        assert [i["kind"] for i in _sidecars(machine)] == ["blender-cycles"]
        turns.end()
        (seat,) = _sidecars(machine)                                    # the seat between takes
        assert seat["kind"] == "blender-cycles" and seat["state"] == "seat"
        turns.begin("take R2", render=True)
        turns.end()
    assert [(e, k) for e, k, _ in _history_kinds()] == [("start", "blender-cycles"), ("end", "blender-cycles")] * 2
    with render_lock.BuildTurns("ws", poll=0.01, render_turns=1) as turns:
        turns.begin("base", render=True)
        assert [i["kind"] for i in _sidecars(machine)] == ["vertical-ad-render"]
        turns.end()
