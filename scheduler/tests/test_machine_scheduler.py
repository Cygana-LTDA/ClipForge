"""Machine scheduler with real processes (F1.5, docs/index.html#agendador-regras): two GPU jobs never
together, a CPU job beside a GPU job when the profile has two slots, a dead holder frees its slots
(aceite 6), a declaration that does not fit waits and says why (aceite 4), the mixed queue with the
frozen copies of the old scripts (aceite 5), the heavy-measure lock, and Whisper + machine nested
without impasse.

Every job runs in its own process on private folders (machine folder, render-lock folder, Whisper
folder); nothing touches the user's real queues. As in test_render_queue.py, holders keep their
turn until the test opens a gate file, because a Python process takes ~1.5 s to start here."""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

import measure_window
import scheduler

SCRIPTS = Path(scheduler.__file__).resolve().parent
LEGACY = Path(__file__).resolve().parent / "fixtures" / "legacy_queue"

# A job: logs "<tag> start/end <time>" while it holds its turn (until the gate, if any).
# mode machine: scheduler.machine_turn with an explicit need; legacy / prio: the frozen copies of
# whisper_lock.py (before priorities / before the scheduler) on the render-lock queue.
JOB = r"""
import json, sys, time
from pathlib import Path
scripts, legacy, log, tag, mode, prio, need, secs = sys.argv[1:9]
gate = Path(sys.argv[9]) if len(sys.argv) > 9 else None
sys.path.insert(0, scripts)
if mode == "machine":
    import scheduler
    turn = scheduler.machine_turn("teste", tag, priority=prio, poll=0.05, label="t",
                                  need=scheduler.Need(**json.loads(need)))
else:
    sys.path.insert(0, legacy)
    import os
    queue = Path(os.environ["CLIPFORGE_RENDER_LOCK_DIR"]) / "queue"
    if mode == "legacy":
        import legacy_whisper_lock as w
        turn = w.fifo_turn(queue, tag, poll=0.05, label="t")
    else:
        import prio_whisper_lock as w
        turn = w.fifo_turn(queue, tag, poll=0.05, label="t", priority=prio)
with turn:
    open(log, "a").write(f"{tag} start {time.perf_counter()}\n")
    while gate is not None and not gate.exists():
        time.sleep(0.02)
    time.sleep(float(secs))
    open(log, "a").write(f"{tag} end {time.perf_counter()}\n")
"""

CPU = {"cpu_slots": 1, "gpu": False, "ram_mib": 500.0, "vram_mib": 0.0, "cpu_percent": 20.0, "whole": False,
       "render": True}
GPU = {**CPU, "gpu": True, "vram_mib": 1000.0}


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    d = {"machine": tmp_path / "machine", "render": tmp_path / "render", "log": tmp_path / "log.txt",
         "gate": tmp_path / "gate"}
    d["machine"].mkdir()
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_DIR", str(d["machine"]))
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(d["render"]))
    return d


def _profile(d, slots):
    (d["machine"] / "machine.json").write_text(json.dumps(
        {"schema": "clipforge.machine-profile", "version": 1, "cpuSlots": slots}), encoding="utf-8")


def _job(d, tag, mode="machine", prio="long", need=CPU, secs=0.1, gate=False, label=None):
    args = [sys.executable, "-c", JOB, str(SCRIPTS), str(LEGACY), str(d["log"]), tag, mode, prio, json.dumps(need),
            str(secs)] + ([str(d["gate"])] if gate else [])
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    env.pop(scheduler.LABEL_ENV, None)
    if label is not None:
        env[scheduler.LABEL_ENV] = label
    return subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)


def _events(d):
    if not d["log"].exists():
        return []
    return [(tag, what, float(t)) for tag, what, t in (line.split() for line in d["log"].read_text().splitlines())]


def _wait(pred, timeout=30, what="condition"):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if pred():
            return
        time.sleep(0.02)
    raise AssertionError(f"{what} never happened")


def _started(d, tag):
    return any(t == tag and w == "start" for t, w, _ in _events(d))


def _ended(d, tag):
    return any(t == tag and w == "end" for t, w, _ in _events(d))


def _render_tickets(d, n):
    _wait(lambda: len(list((d["render"] / "queue").glob("*.ticket"))) >= n, what=f"{n} tickets in the render queue")


def _finish(procs, timeout=60):
    errs = {}
    for tag, p in procs.items():
        out, err = p.communicate(timeout=timeout)
        assert p.returncode == 0, err.decode("utf-8", errors="replace")
        errs[tag] = err.decode("utf-8", errors="replace")
    return errs


def _assert_no_overlap(events):
    running = None
    for tag, what, _ in events:
        if what == "start":
            assert running is None, f"{tag} started while {running} was running"
            running = tag
        else:
            assert running == tag
            running = None


def _span(events, tag):
    return (next(t for g, w, t in events if g == tag and w == "start"),
            next(t for g, w, t in events if g == tag and w == "end"))


def test_two_gpu_jobs_never_together_while_a_cpu_job_uses_the_second_slot(dirs):
    _profile(dirs, 2)
    procs = {"G1": _job(dirs, "G1", need=GPU, gate=True)}
    _wait(lambda: _started(dirs, "G1"), what="G1 start")
    procs["C"] = _job(dirs, "C", need=CPU)
    _wait(lambda: _ended(dirs, "C"), what="C ran beside G1")          # second CPU slot, no GPU
    procs["G2"] = _job(dirs, "G2", need=GPU)
    _render_tickets(dirs, 2)
    time.sleep(1.0)
    assert not _started(dirs, "G2")                                    # one GPU slot per machine (rule 2)
    dirs["gate"].touch()
    errs = _finish(procs)
    ev = _events(dirs)
    g1, g2, c = _span(ev, "G1"), _span(ev, "G2"), _span(ev, "C")
    assert g2[0] >= g1[1] and c[0] < g1[1]
    assert "GPU ocupada" in errs["G2"]
    hist = scheduler.read_history(dirs["machine"])
    assert scheduler.overlaps(hist, gpu_only=True) == [] and len(scheduler.overlaps(hist)) == 1
    assert not list((dirs["machine"] / "queue").iterdir()) and not list((dirs["render"] / "queue").iterdir())


def test_without_machine_json_one_job_at_a_time(dirs):
    procs = {"A": _job(dirs, "A", need=CPU, gate=True)}
    _wait(lambda: _started(dirs, "A"), what="A start")
    procs["B"] = _job(dirs, "B", need=CPU)
    _render_tickets(dirs, 2)
    time.sleep(0.8)
    assert not _started(dirs, "B")
    dirs["gate"].touch()
    _finish(procs)
    _assert_no_overlap(_events(dirs))


def test_a_killed_holder_frees_its_slots_at_the_next_poll(dirs, monkeypatch):
    holder = _job(dirs, "H", need=GPU, gate=True)                     # never released by the gate
    _wait(lambda: _started(dirs, "H"), what="H start")
    waiter = _job(dirs, "W", need=GPU)
    _render_tickets(dirs, 2)
    time.sleep(0.5)
    assert not _started(dirs, "W")
    killed = time.perf_counter()
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(holder.pid)], capture_output=True)
    else:
        holder.kill()
    holder.communicate(timeout=30)
    _finish({"W": waiter})
    assert _span(_events(dirs), "W")[0] - killed < 5                  # the OS dropped the dead holder's locks
    # its ticket is removed (with its sidecar and its bridge) by the next reader once past the creation grace: the
    # age comes from the ticket's name, so the clock of this reader goes ahead instead of the test waiting for it
    past_grace = time.time_ns() + int(scheduler.jq.STALE_GRACE_S * 1e9)
    monkeypatch.setattr(scheduler.jq.time, "time_ns", lambda: past_grace)
    queue = dirs["machine"] / "queue"
    assert scheduler.live_jobs(queue) == [] and not list(queue.iterdir())
    assert scheduler.old_copy_blockers(dirs["render"] / "queue", f"{time.time_ns():020d}-1-long-{1:020d}-0.ticket") == []
    assert not list((dirs["render"] / "queue").glob("*.ticket"))


def test_a_job_that_declares_more_ram_than_fits_waits_and_says_why(dirs, monkeypatch, capsys):
    _profile(dirs, 2)
    usage = dirs["machine"] / "usage.json"
    usage.write_text(json.dumps({"cpuPercent": 10, "ramUsedMiB": 6000, "ramTotalMiB": 16384,
                                 "vramUsedMiB": 500, "vramTotalMiB": 8192}), encoding="utf-8")
    monkeypatch.setenv(scheduler.USAGE_ENV, f"file:{usage}")
    big = {**CPU, "ram_mib": 8000.0}
    procs = {"A": _job(dirs, "A", need=big, gate=True)}
    _wait(lambda: _started(dirs, "A"), what="A start")
    procs["B"] = _job(dirs, "B", need=big, label="aceite 2, rodada 1\n")
    queue = dirs["machine"] / "queue"

    def b_reason():
        for side in queue.glob("*.job.json"):
            try:
                info = json.loads(side.read_text(encoding="utf-8"))
            except PermissionError:             # Windows: the sidecar is being replaced at this instant
                continue
            if info.get("description") == "B" and info.get("waitReason"):
                return info["waitReason"]
        return None
    _wait(lambda: b_reason() is not None, what="B wait reason")
    assert b_reason().startswith("RAM: 7,8 GB de 16,0 GB reservados pelos trabalhos em curso (medidos: 5,9 GB), faltam 2,0 GB")
    assert not _started(dirs, "B")                                      # a free CPU slot is not enough
    scheduler.status(dirs["machine"], dirs["render"], sample=True)
    out = capsys.readouterr().out
    assert "cpu-0 ocupada" in out and "espera: RAM:" in out and "uso medido: CPU 10%" in out
    assert "script, aceite 2, rodada 1, pid" in out                     # the owner's label, one line
    # the same as JSON, ASCII only (a cp1252 pipe reads it whole)
    data = scheduler.status_data(dirs["machine"], dirs["render"], sample=True)
    text = json.dumps(data, ensure_ascii=True)
    assert text.isascii() and json.loads(text) == data
    waiting = [j for j in data["jobs"] if j["description"] == "B"]
    assert waiting[0]["state"] == "waiting" and waiting[0]["waitReason"].startswith("RAM: 7,8 GB")
    assert waiting[0]["label"] == "aceite 2, rodada 1" and waiting[0]["need"]["ramMiB"] == 8000
    assert [j["state"] for j in data["jobs"] if j["description"] == "A"] == ["running"]
    assert data["usage"]["cpuPercent"] == 10 and data["slots"]["cpu-0"] is True
    dirs["gate"].touch()
    errs = _finish(procs)
    assert "esperando há" in errs["B"] and "RAM:" in errs["B"]
    a, b = _span(_events(dirs), "A"), _span(_events(dirs), "B")
    assert b[0] >= a[1]
    # the history keeps why B waited (for the acceptance checks), its declaration and its owner
    hist = scheduler.read_history(dirs["machine"])
    start_a, start_b = ([r for r in hist if r["event"] == "start" and r["description"] == t][0] for t in "AB")
    assert start_a["waitReason"] is None and start_a["waitReasons"] == [] and "label" not in start_a
    assert start_b["waitReason"].startswith("RAM: 7,8 GB de 16,0 GB reservados pelos trabalhos em curso (medidos: 5,9 GB), faltam 2,0 GB")
    assert any(r.startswith("RAM:") for r in start_b["waitReasons"]) and start_b["need"]["ramMiB"] == 8000
    assert start_b["label"] == "aceite 2, rodada 1"
    assert [r.get("label") for r in hist if r["event"] == "end" and r.get("ticket") == start_b["ticket"]] \
        == ["aceite 2, rodada 1"]


def test_mixed_queue_with_both_frozen_copies_keeps_order_and_exclusivity(dirs):
    _profile(dirs, 2)
    procs = {"O": _job(dirs, "O", mode="legacy", gate=True)}          # older script (before priorities)
    _wait(lambda: _started(dirs, "O"), what="O start")
    for i, (tag, mode, prio) in enumerate([("P", "prio", "long"), ("N1", "machine", "long"),
                                           ("N2", "machine", "short"), ("O2", "legacy", "long")]):
        procs[tag] = _job(dirs, tag, mode=mode, prio=prio)
        _render_tickets(dirs, i + 2)
    time.sleep(0.8)
    assert [t for t, w, _ in _events(dirs) if w == "start"] == ["O"]  # nobody beside an old copy
    dirs["gate"].touch()
    errs = _finish(procs)
    ev = _events(dirs)
    # N2 (a preview) passes the waiting old copy P, which also lets it pass in its own order; N1 waits
    # for P, which is ahead of it in P's order; the oldest script O2 waits for every older name.
    assert [t for t, w, _ in ev if w == "start"] == ["O", "N2", "P", "N1", "O2"]
    _assert_no_overlap(ev)
    assert "cópia antiga do script" in errs["N1"]


@pytest.fixture
def living():
    """A process of its own (not an ancestor of the tests): the holder of a lock must exist to block."""
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"])
    yield process
    process.kill()
    process.wait()


def test_the_heavy_measure_lock_holds_new_jobs(dirs, monkeypatch, living):
    lock = dirs["machine"].parent / "heavy-measure.lock"
    lock.write_text(json.dumps({"owner": "scene3d-f0", "pid": living.pid,
                                "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}))
    monkeypatch.setenv(scheduler.MEASURE_LOCK_ENV, str(lock))
    p = _job(dirs, "A", need=CPU)
    _render_tickets(dirs, 1)
    time.sleep(1.0)
    assert not _started(dirs, "A")
    assert scheduler._try_delete(lock)                    # Windows refuses it at the instant that the job reads it
    errs = _finish({"A": p})
    assert "medição pesada em curso (scene3d-f0" in errs["A"]


# A command run by whisper_lock.py that takes a render turn, as build.py does inside the wrapper.
CHILD = (
    "import sys; sys.path.insert(0, sys.argv[1]); import render_lock\n"
    "with render_lock.render_turn('filho', poll=0.05) as t:\n"
    "    print('held', t.held, flush=True)\n"
)


def test_whisper_and_machine_nested_never_deadlock(dirs, tmp_path):
    whisper = tmp_path / "whisper"
    procs = {}
    for tag in ("W1", "W2"):
        procs[tag] = subprocess.Popen(
            [sys.executable, str(SCRIPTS / "whisper_lock.py"), "--lock-dir", str(whisper), "--poll", "0.05", "--",
             sys.executable, "-c", CHILD, str(SCRIPTS)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    procs["R"] = _job(dirs, "R", need=CPU)
    outs = {}
    for tag, p in procs.items():
        out, err = p.communicate(timeout=90)
        assert p.returncode == 0, err.decode("utf-8", errors="replace")
        outs[tag] = out.decode("utf-8", errors="replace")
    # the wrapper hands its machine slot to the command: the child's render turn runs inside it
    assert outs["W1"].strip() == "held True" and outs["W2"].strip() == "held True"


# --- --measure: the lock of the benchmarks and a quiet queue (fase K) ---------------------------

# `--measure` looks at the queue every 2 s, twice before the lock and twice after it. The tests of what happens around
# a measurement call the function behind it, with a short poll; the command line itself (arguments, row on stdout, exit
# code) is proved by test_measure_holds_the_lock_waits_for_the_running_job_and_releases.
MEASURE = ("import sys; sys.path.insert(0, sys.argv[1]); import measure_window, scheduler\n"
           "scheduler.jq.utf8_stdio()\n"
           "sys.exit(measure_window.measure(sys.argv[2:], poll=0.1))\n")


def _measure_command(*cmd: str) -> list[str]:
    return [sys.executable, "-c", MEASURE, str(SCRIPTS), *cmd]


def _measure_env(dirs, monkeypatch) -> Path:
    lock = dirs["machine"].parent / "heavy-measure.lock"
    monkeypatch.setenv(scheduler.MEASURE_LOCK_ENV, str(lock))
    return lock


def test_a_benchmark_with_its_own_lock_runs_inside_measure(dirs, monkeypatch):
    """--measure -- <benchmark> waited for ever: the benchmark waited for the lock its parent held."""
    lock = _measure_env(dirs, monkeypatch)
    child = ("import os, sys, pathlib; sys.path.insert(0, sys.argv[1]); import measure_lock\n"
             "path = pathlib.Path(os.environ[sys.argv[2]])\n"
             "with measure_lock.MeasurementLock(path, log=lambda event: None, timeout_seconds=20, "
             "poll_seconds=0.1) as held:\n"
             "    print('dentro', held['owner'])\n"
             "print('trava', path.exists())\n")
    done = subprocess.run(_measure_command(sys.executable, "-c", child, str(SCRIPTS), scheduler.MEASURE_LOCK_ENV),
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    assert "dentro scheduler-measure" in done.stdout and "trava True" in done.stdout    # its release left it
    assert not lock.exists()


def test_measure_holds_the_lock_waits_for_the_running_job_and_releases(dirs, monkeypatch, tmp_path):
    lock = _measure_env(dirs, monkeypatch)
    running = _job(dirs, "A", need=CPU, gate=True)
    measured = None
    try:
        _wait(lambda: _started(dirs, "A"), what="o trabalho em curso")
        out = tmp_path / "row.txt"
        seen = tmp_path / "seen.json"
        child = "import sys, pathlib; pathlib.Path(sys.argv[2]).write_text(pathlib.Path(sys.argv[1]).read_text())"
        measured = subprocess.Popen(
            [sys.executable, str(SCRIPTS / "scheduler.py"), "--measure", "--", sys.executable, "-c", child,
             str(lock), str(seen)], stdout=out.open("wb"), stderr=subprocess.PIPE)
        _wait(lambda: list((dirs["machine"] / "measure").glob("*.ticket")), what="a medição na fila dela")
        time.sleep(1.0)
        assert not lock.exists() and not seen.exists(), "a medição segurou a fila ou começou com um trabalho rodando"
        dirs["gate"].touch()
        _, err = measured.communicate(timeout=60)
    finally:
        dirs["gate"].touch()
        _finish({"A": running})
        if measured is not None and measured.poll() is None:
            measured.kill()
    assert measured.returncode == 0, err.decode("utf-8", "replace")
    assert "sem segurar ninguém" in err.decode("utf-8")
    assert json.loads(seen.read_text())["owner"] == scheduler.MEASURE_OWNER
    row = json.loads(out.read_text(encoding="utf-8"))
    assert row["exitCode"] == 0 and "baselineCpuPercent" in row and row["ramMiB"] >= 0
    assert not lock.exists()


def test_measure_waits_for_another_measurement_and_leaves_its_lock_alone(dirs, monkeypatch, living):
    lock = _measure_env(dirs, monkeypatch)
    other = json.dumps({"owner": "voice", "pid": living.pid,
                        "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())})
    lock.write_text(other)
    looks = []

    def sleep(_):
        if lock.exists() and lock.read_text() == other:
            looks.append(other)
            lock.unlink()                               # the other measurement ends
    monkeypatch.setattr(scheduler.time, "sleep", sleep)
    with measure_window.window("mede", poll=0.01):
        assert json.loads(lock.read_text())["owner"] == scheduler.MEASURE_OWNER
    assert looks == [other] and not lock.exists()


def test_measure_inside_a_benchmark_that_holds_the_lock_keeps_it(dirs, monkeypatch):
    lock = _measure_env(dirs, monkeypatch)
    lock.write_text(json.dumps({"owner": "voice", "pid": os.getpid()}))
    with measure_window.window("mede", poll=0.01) as holder:
        assert holder["owner"] == "voice"
    assert lock.exists()


def test_measure_removes_the_lock_of_a_measurement_that_died(dirs, monkeypatch, living):
    lock = _measure_env(dirs, monkeypatch)
    lock.write_text(json.dumps({"owner": "scheduler-measure", "pid": living.pid,
                                "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}))
    living.kill()                                        # killed by a timeout: nobody removed its lock
    living.wait()
    monkeypatch.setattr(scheduler.time, "sleep", lambda _: f'"pid": {living.pid},' in (lock.read_text() if lock.exists() else "")
                        and pytest.fail("esperou uma trava órfã"))
    with measure_window.window("mede", poll=0.01) as mine:
        assert mine["pid"] == os.getpid() and json.loads(lock.read_text())["pid"] == os.getpid()
    assert not lock.exists()


# The measured command: it waits until another job is already in the queue, then asks for its own turn.
MEASURED = (
    "import sys, time, pathlib; sys.path.insert(0, sys.argv[1]); import {module}\n"
    "while not pathlib.Path(sys.argv[2]).exists():\n"
    "    time.sleep(0.02)\n"
    "{body}"
)
OWN_TURN = "with render_lock.render_turn('medido', poll=0.05):\n    print('rodei', flush=True)\n"
OWN_WHISPER = ("with whisper_lock.fifo_turn(pathlib.Path(sys.argv[3]), 'medido', poll=0.05) as turn:\n"
               "    print('rodei', turn.held, flush=True)\n")


def _measured(lock_flag: Path, module: str, body: str, *args: str):
    code = MEASURED.format(module=module, body=body)
    return subprocess.Popen(
        _measure_command(sys.executable, "-c", code, str(SCRIPTS), str(lock_flag), *args),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, "PYTHONIOENCODING": "utf-8"})


def _end(*processes):
    for p in processes:
        if p is not None and p.poll() is None:
            p.kill()
            p.wait()


def test_a_measured_command_does_not_queue_behind_who_waits_for_the_measurement(dirs, monkeypatch, tmp_path):
    lock = _measure_env(dirs, monkeypatch)
    flag = tmp_path / "go"
    measured = outsider = None
    try:
        measured = _measured(flag, "render_lock", OWN_TURN)
        _wait(lock.exists, what="a trava de medição")
        outsider = _job(dirs, "fora", need=CPU)              # arrives first, waits for the measurement
        _render_tickets(dirs, 1)
        flag.touch()
        out, err = measured.communicate(timeout=60)
        assert measured.returncode == 0, err.decode("utf-8", "replace")
        assert "rodei" in out.decode("utf-8")
        _finish({"fora": outsider})
        assert _ended(dirs, "fora")
    finally:
        _end(measured, outsider)


def test_a_measured_whisper_job_does_not_wait_for_a_holder_that_waits_for_the_measurement(dirs, monkeypatch,
                                                                                         tmp_path):
    lock = _measure_env(dirs, monkeypatch)
    flag, whisper = tmp_path / "go", tmp_path / "whisper"
    measured = holder = None
    try:
        measured = _measured(flag, "whisper_lock", OWN_WHISPER, str(whisper / "queue"))
        _wait(lock.exists, what="a trava de medição")
        # outside: takes the Whisper turn and then waits for the machine, held by the measurement
        holder = subprocess.Popen(
            [sys.executable, str(SCRIPTS / "whisper_lock.py"), "--lock-dir", str(whisper), "--poll", "0.05", "--",
             sys.executable, "-c", "print('fora')"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        _wait(lambda: list((whisper / "queue").glob("*.ticket")), what="o ticket do Whisper de fora")
        flag.touch()
        out, err = measured.communicate(timeout=60)
        assert measured.returncode == 0, err.decode("utf-8", "replace")
        assert "rodei True" in out.decode("utf-8")
        out, err = holder.communicate(timeout=60)
        assert holder.returncode == 0, err.decode("utf-8", "replace")
    finally:
        _end(measured, holder)


def test_holding_turn_sees_the_turn_of_this_thread_and_of_the_command_around(dirs, monkeypatch):
    monkeypatch.delenv(scheduler.HELD_ENV, raising=False)
    assert not scheduler.holding_turn()
    with scheduler.machine_turn("whisper-script", "fora", poll=0.05) as turn:
        assert scheduler.holding_turn()
        ticket = turn.ticket
        monkeypatch.setenv(scheduler.HELD_ENV, ticket)               # what a child process receives
        monkeypatch.setattr(scheduler, "_held_stack", lambda: [])
        assert scheduler.holding_turn()
    assert not scheduler.holding_turn()                              # the ticket is gone


def test_any_job_removes_the_lock_of_a_process_that_is_gone(dirs, monkeypatch):
    lock = scheduler.measure_lock_path()
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"owner": "voice", "pid": 999999,
                                "startedAt": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")
    monkeypatch.setattr(scheduler, "_process_state", lambda pid: (False, None))
    with scheduler.machine_turn("whisper-script", "depois do desligamento", poll=0.05):
        assert not lock.exists()


def test_a_half_written_lock_goes_stale_by_the_date_of_the_file(dirs):
    lock = scheduler.measure_lock_path()
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_bytes(b"")
    assert scheduler.measure_lock_holder() is not None
    old = time.time() - scheduler.MEASURE_LOCK_STALE_S - 60
    os.utime(lock, (old, old))
    assert scheduler.measure_lock_holder() is None


def test_a_late_job_is_told_apart_by_sign_of_life(dirs, living, capsys, monkeypatch, tmp_path):
    up = tmp_path / "up"
    busy = subprocess.Popen([sys.executable, "-c", "import pathlib, sys\npathlib.Path(sys.argv[1]).touch()\n"
                             "while True: pass", str(up)])
    try:
        _wait(up.exists, what="the busy process")                    # a venv python is a launcher: let the child start
        jobs = [type("J", (), {"name": n, "ticket": type("T", (), {"pid": str(p.pid)})})() for n, p in
                (("busy", busy), ("idle", living))]
        assert scheduler._signs_of_life(jobs) == {"busy": True, "idle": False}
    finally:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(busy.pid)], capture_output=True) if os.name == "nt" else None
        busy.kill()
        busy.wait()
    monkeypatch.setattr(scheduler, "_is_late", lambda job, now: True)
    monkeypatch.setattr(scheduler, "_signs_of_life", lambda jobs: {j.name: False for j in jobs})
    with scheduler.machine_turn("whisper-script", "demorado", poll=0.05, estimate_s=15):
        capsys.readouterr()
        scheduler.status(dirs["machine"], dirs["render"], sample=False)
    assert "atrasado (estimativa ~15 s), sem sinal de CPU nem de GPU" in capsys.readouterr().out


def test_a_job_that_only_uses_the_gpu_is_alive(living, monkeypatch):
    job = type("J", (), {"name": "gpu", "ticket": type("T", (), {"pid": str(living.pid)})})()
    readings = iter([{living.pid: 3.0}, {living.pid: 3.5}, {living.pid: 3.5}, {living.pid: 3.5}])
    monkeypatch.setattr(scheduler, "gpu_seconds", lambda: next(readings))
    assert scheduler._signs_of_life([job], 0.2) == {"gpu": True}
    assert scheduler._signs_of_life([job], 0.2) == {"gpu": False}


def test_a_job_says_once_when_it_passes_its_estimate(dirs, capfd, monkeypatch):
    monkeypatch.setattr(scheduler, "LATE_MARGIN_S", 0.1)
    with scheduler.machine_turn("whisper-script", "demorado", poll=0.05, estimate_s=0.1):
        time.sleep(0.6)
    with scheduler.machine_turn("whisper-script", "no prazo", poll=0.05, estimate_s=5):
        pass
    said = capfd.readouterr()
    assert (said.out + said.err).count("passou da estimativa") == 1


def test_a_small_job_runs_beside_the_one_that_does_not_fit_at_most_three_times(dirs, monkeypatch):
    _profile(dirs, 3)
    usage = dirs["machine"] / "usage.json"
    usage.write_text(json.dumps({"cpuPercent": 10, "ramUsedMiB": 9000, "ramTotalMiB": 15000}), encoding="utf-8")
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_USAGE", f"file:{usage}")
    holder = _job(dirs, "roda", gate=True)
    _wait(lambda: _started(dirs, "roda"))
    big = _job(dirs, "grande", prio="short", need={**CPU, "ram_mib": 8000.0})
    try:
        _wait(lambda: any((j.info or {}).get("waitReason") for j in scheduler.live_jobs(dirs["machine"] / "queue")))
        small = scheduler.Need(1, False, 100.0, 0.0, 5.0)
        for turn in range(3):
            with scheduler.machine_turn("teste", f"pequeno {turn}", poll=0.05, estimate_s=5, need=small):
                assert "grande start" not in dirs["log"].read_text()
        assert [r.get("beside") for r in scheduler.read_history(dirs["machine"]) if r["event"] == "start"] == [None, True, True, True]
        assert scheduler.beside_count(dirs["machine"]) == 3                             # nobody else passes
        assert scheduler.jq.shorts_first(dirs["machine"] / "queue")                     # and the order stays
    finally:
        dirs["gate"].touch()
        for proc in (holder, big):
            proc.wait(timeout=30)


# Grandparent, parent and grandchild of the deadlock of 21/12/2026, none of them this test process: the
# grandparent holds the whole machine, and the grandchild comes without HELD_ENV.
NESTED_GRANDCHILD = (
    "import sys, pathlib; sys.path.insert(0, sys.argv[1]); import scheduler, whisper_lock\n"
    "with whisper_lock.fifo_turn(pathlib.Path(sys.argv[2]), 'neto', poll=0.05):\n"
    "    with scheduler.machine_turn('whisper-script', 'neto', poll=0.05) as turn:\n"
    "        print('rodei', turn.held, flush=True)\n")
NESTED_PARENT = (
    "import subprocess, sys\n"
    "sys.exit(subprocess.run([sys.executable, '-c', sys.argv[1], *sys.argv[2:]]).returncode)\n")
NESTED_GRANDPARENT = (
    "import os, pathlib, subprocess, sys, time; sys.path.insert(0, sys.argv[1]); import scheduler\n"
    "def wait(flag):\n"
    "    until = time.time() + 40\n"
    "    while not flag.exists() and time.time() < until: time.sleep(0.02)\n"
    "    assert flag.exists(), flag\n"
    "d = pathlib.Path(sys.argv[2]); env = {k: v for k, v in os.environ.items() if k != scheduler.HELD_ENV}\n"
    "with scheduler.machine_turn('teste', 'avo', poll=0.05,\n"
    "                            need=scheduler.whole_machine(scheduler.load_profile())):\n"
    "    (d / 'held').touch(); wait(d / 'go')\n"
    "    done = subprocess.run([sys.executable, '-c', *sys.argv[3:]], env=env, capture_output=True, text=True,\n"
    "                          encoding='utf-8', timeout=30)\n"
    "    print(done.returncode, done.stdout.strip(), done.stderr, flush=True)\n"
    "    (d / 'done').touch(); wait(d / 'release')\n")


def test_a_grandchild_without_the_environment_runs_inside_the_turn_of_its_ancestor(dirs, tmp_path):
    """A test run held the machine, an end-to-end test cleaned HELD_ENV and started a render, which
    queued behind the jobs that waited for the slots of its own grandparent: nobody ever moved."""
    flags = tmp_path / "flags"
    flags.mkdir()
    grandparent = subprocess.Popen(
        [sys.executable, "-c", NESTED_GRANDPARENT, str(SCRIPTS), str(flags), NESTED_PARENT, NESTED_GRANDCHILD,
         str(SCRIPTS), str(tmp_path / "whisper")], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8")
    behind = None
    try:
        _wait((flags / "held").exists, what="the grandparent's turn")
        behind = _job(dirs, "atras")                                  # waits for the slots held above
        _wait(lambda: len(list((dirs["machine"] / "queue").glob("*.ticket"))) == 2, what="the job behind")
        (flags / "go").touch()
        _wait((flags / "done").exists, timeout=60, what="the grandchild")
        assert not _started(dirs, "atras")                            # it did run ahead, not after
        (flags / "release").touch()
        out, err = grandparent.communicate(timeout=30)
    finally:
        (flags / "go").touch()
        (flags / "release").touch()
        if grandparent.poll() is None:
            grandparent.kill()
        if behind is not None:
            _finish({"atras": behind})
    assert grandparent.returncode == 0, err
    assert out.startswith("0 rodei True"), out

def test_a_recycled_parent_pid_is_not_an_ancestor(monkeypatch):
    born = {10: 100.0, 20: 200.0, 30: 50.0}                          # 20 was created after its "child" 10
    monkeypatch.setattr(scheduler.jq, "_parent_pids", lambda: {10: 20, 20: 30})
    monkeypatch.setattr(scheduler, "_process_times", lambda pid: (True, born.get(pid), 0.0))
    assert scheduler._verified_ancestors(10) == set()
    born[20] = 80.0
    assert scheduler._verified_ancestors(10) == {20, 30}


def test_a_process_gets_a_queued_turn_runs_and_gives_it_back(dirs):
    """The plain path, start to end in its own process: a failure after the slots are taken (a name
    left behind by a refactor, 21/12/2026) stops every render and test run of the machine."""
    done = subprocess.run([sys.executable, "-c",
                           "import sys; sys.path.insert(0, sys.argv[1]); import scheduler\n"
                           "with scheduler.machine_turn('whisper-script', 'sozinho', poll=0.05) as turn:\n"
                           "    print('rodei', turn.held, scheduler.holding_turn(), flush=True)\n", str(SCRIPTS)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    assert "rodei False True" in done.stdout
    assert not list((dirs["machine"] / "queue").glob("*.ticket"))
    assert [r["event"] for r in scheduler.read_history(dirs["machine"])] == ["start", "end"]
