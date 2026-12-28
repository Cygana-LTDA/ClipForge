"""The memory each kind of job reserves follows what the last ones took (docs/index.html#reserva-de-memoria). The rule, the
file and the kinds of wait come from tests/fixtures/scheduler/, shared with the C# client (MachineSchedulerFixtureTests)."""
import json
import math
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import job_memory
import machine_usage
import render_lock
import scheduler
import whisper_lock

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "scheduler"
MEMORY = json.loads((FIXTURES / "job-memory.json").read_text(encoding="utf-8"))
REASONS = json.loads((FIXTURES / "wait-reasons.json").read_text(encoding="utf-8"))["cases"]
ROW = scheduler.load_table()["whisper-script"]["ramMiB"]
named = lambda cases: pytest.mark.parametrize("case", cases, ids=lambda case: case.get("name") or case["key"])


# --- the shared cases ----------------------------------------------------------------------------

def test_the_numbers_of_the_rule_are_those_of_the_contract():
    assert (job_memory.KEEP, job_memory.MARGIN, job_memory.LIMIT, job_memory.MIN_S) \
        == (MEMORY["keep"], MEMORY["margin"], MEMORY["limit"], MEMORY["minSeconds"])
    assert all(job_memory.job_key(case["kind"], case["stage"], case["label"]) == case["key"] for case in MEMORY["keys"])


@named(MEMORY["rules"])
def test_what_is_reserved_and_when_it_warns(case):
    reserve = job_memory.reservation(case["base"], case["measures"], case["calculated"], case.get("repeats", False))
    assert reserve == case["reserve"]
    said = job_memory.warning(case["used"], reserve, case["base"], "«corte»")
    assert (said is not None) == case["warns"] and job_memory.needs_review(case["used"], case["base"]) == case["review"]
    if said:
        assert f"{case['used']} MiB" in said and f"reservado {reserve:.0f}" in said
        assert ("precisa de revisão" in said) == case["review"]


@named(MEMORY["notes"])
def test_which_measures_are_kept(case, tmp_path):
    store, name = job_memory.Store(tmp_path / "job-memory.json"), "factors" if case["calculated"] else "peaks"
    store.path.write_text(json.dumps({"schema": job_memory.SCHEMA, "version": 1, "jobs": {"k": {name: case["before"]}}}), encoding="utf-8")
    kept = store.note("k", case["used"], case["base"], case["calculated"], case["whole"])
    assert store.measures("k", case["calculated"]) == case["after"] and kept == (case["after"] != case["before"])


@named(MEMORY["files"])
def test_a_file_broken_missing_or_of_another_version(case, tmp_path):
    store = job_memory.Store(tmp_path / "job-memory.json")
    if case["text"] is not None:
        store.path.write_text(case["text"], encoding="utf-8")
    assert (store.measures("k"), store.measures("k", True)) == (case["peaks"], case["factors"])
    assert store.note("k", 30, 100) == case["writable"]
    if not case["writable"]:
        assert store.path.read_text(encoding="utf-8") == case["text"]
        return
    after = json.loads(store.path.read_text(encoding="utf-8"))
    assert after["jobs"]["k"]["peaks"] == [*case["peaks"], 30] and store.measures("k", True) == case["factors"]
    if "later" in (case["text"] or ""):                 # what nobody here knows stays
        assert after["later"] is True and after["jobs"]["k"]["new"] == 1


@named(REASONS)
def test_the_kind_of_a_wait_reason(case):
    assert scheduler.wait_key(case["reason"]) == case["key"]


# --- the file, with others writing ---------------------------------------------------------------

def test_who_writes_at_the_same_time_loses_nothing(tmp_path):
    def write(who):
        for n in range(8):
            assert job_memory.Store(tmp_path / "job-memory.json").note(f"{who}-{n}", 100 + n, 1000)
    threads = [threading.Thread(target=write, args=(who,)) for who in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    jobs = job_memory.Store(tmp_path / "job-memory.json").jobs()
    assert {key: entry["peaks"] for key, entry in jobs.items()} == {f"{w}-{n}": [100 + n] for w in range(4) for n in range(8)}


def test_a_lock_nobody_releases_costs_one_measure_and_no_more(tmp_path, monkeypatch):
    monkeypatch.setattr(job_memory, "LOCK_S", 0.05)
    store = job_memory.Store(tmp_path / "job-memory.json")
    with open(tmp_path / "job-memory.lock", "a+b") as other:
        assert scheduler._try_lock(other)
        assert not store.note("k", 100, 1000)
        scheduler._unlock(other)
    assert store.note("k", 100, 1000)
    assert not job_memory.Store(tmp_path / "job-memory.json" / "nunca").note("k", 100, 1000)       # a file where the folder should be


def test_old_requests_go_away_only_where_it_was_asked(tmp_path):
    old = {"schema": job_memory.SCHEMA, "version": 1, "jobs": {"velho": {"peaks": [1], "updatedNs": 1}}}
    for keep_s, left in ((None, {"velho", "k"}), (60, {"k"})):
        path = tmp_path / f"{keep_s}.json"
        path.write_text(json.dumps(old), encoding="utf-8")
        store = job_memory.Store(path, keep_s)
        assert store.note("k", 100, 1000, args=["a"]) and set(store.jobs()) == left and store.jobs()["k"]["args"] == ["a"]


# --- what is measured ----------------------------------------------------------------------------

def test_the_tree_has_the_orphans_and_not_who_got_a_reused_id():
    table = {1: (0, 10, 5.0), 2: (1, 20, 7.0), 3: (2, 30, 11.0), 4: (1, 5, 100.0), 9: (0, 1, 100.0), 8: (7, 40, 13.0)}
    assert set(job_memory.tree(table, {1: 10})) == {1, 2, 3}        # 4 is older than its parent: the id was somebody else's
    assert set(job_memory.tree(table, {1: 10, 8: 40})) == {1, 2, 3, 8}      # 8 was seen before its parent ended
    assert set(job_memory.tree(table, {1: 10, 9: 2})) == {1, 2, 3}          # the id 9 is of a new process now


@pytest.mark.skipif(os.name != "nt", reason="a chamada é do Windows")
def test_the_memory_of_this_process_and_of_a_child_counts():
    table = machine_usage.processes()
    assert table[os.getpid()][0] == os.getppid() and table[os.getpid()][2] > 1
    meter = job_memory.Meter(every=0.05).start()
    here = meter.lap()[0]
    mine = bytearray(os.urandom(1 << 20) * 60)
    assert here + 50 < (both := meter.lap()[0])
    child = subprocess.Popen([sys.executable, "-c", "x = b'ab' * (40 << 20); print('ok', flush=True); input()"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    child.stdout.readline()
    assert both + 70 < meter.lap()[0]
    child.communicate(b"\n")
    meter.stop()
    del mine


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A machine whose processes are told by the test: `took[0]` is what this one takes."""
    took = [100.0]
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_USAGE", f"file:{tmp_path / 'uso.json'}")
    monkeypatch.setattr(machine_usage, "processes", lambda: {os.getpid(): (0, 1, took[0])})
    monkeypatch.setattr(job_memory, "MIN_S", 0.0)
    return took


def _learnt(directory=None):
    return {key: entry.get("factors") or entry["peaks"]
            for key, entry in job_memory.Store(scheduler.scheduler_dir() / job_memory.FILE).jobs().items()}


def _reserves(kind="whisper-script", **options):
    with scheduler.machine_turn(kind, "x", poll=0.01, **options) as turn:
        return scheduler.reserved_mib(turn.ticket)


def _ends():
    return [line for line in scheduler.read_history() if line["event"] == "end"]


def test_the_next_job_reserves_what_the_last_ones_took(machine, capsys):
    machine[0] = 1000.0
    assert _reserves() == ROW                           # nothing measured yet
    assert _ends()[-1]["peakRamMiB"] == 1000 and _ends()[-1]["reservedRamMiB"] == ROW
    machine[0] = 200.0
    # one small job lowers nothing: until there are 5, the row is the least; then the 1000 holds while it is among them
    assert [_reserves() for _ in range(6)] == [ROW] * 4 + [1100, 220]
    assert "aviso" not in capsys.readouterr().err
    machine[0] = 3000.0
    assert _reserves() == 220 and _reserves() == ROW * job_memory.LIMIT
    said = capsys.readouterr().err
    assert "usou 3000 MiB de RAM e tinha reservado 220" in said and "precisa de revisão" in said


def test_a_job_that_failed_or_ended_at_once_teaches_only_that_more_is_needed(machine, monkeypatch):
    def fails(error):
        with pytest.raises(type(error)), scheduler.machine_turn("whisper-script", "x", poll=0.01):
            raise error
    machine[0] = 50.0
    fails(ValueError())
    fails(KeyboardInterrupt())
    assert _learnt() == {}
    fails(SystemExit(0))
    assert _learnt() == {"whisper-script": [50]}
    machine[0] = 700.0
    fails(ValueError())
    assert _learnt() == {"whisper-script": [50, 700]}
    monkeypatch.setattr(job_memory, "MIN_S", 60.0)
    machine[0] = 80.0
    _reserves()
    assert _learnt() == {"whisper-script": [50, 700]}


# 60 MiB is less than the weights of the model: a command that only waited for a transcription that began outside the queue
@pytest.mark.parametrize("code, took, learnt", [(0, 900.0, {"whisper-script//medium": [900]}), (3, 900.0, {}), (0, 60.0, {})])
def test_a_wrapped_command_teaches_only_when_it_ended_well_and_opened_the_model(machine, monkeypatch, tmp_path, code, took, learnt):
    machine[0] = took
    monkeypatch.setattr(whisper_lock.subprocess, "call", lambda cmd, env: code)
    assert whisper_lock.main(["--lock-dir", str(tmp_path), "--poll", "0.01", "--", sys.executable, "-V"]) == code
    assert _learnt() == learnt


def test_work_that_found_the_heavy_part_ready_only_teaches_that_more_is_needed(machine):
    def cached(said):
        with scheduler.machine_turn("whisper-script", "x", poll=0.01) as turn:
            with scheduler.machine_turn("matte", "dentro", poll=0.01):          # inside the slots of the other: one measure
                said(turn)
    machine[0] = 1000.0
    assert _reserves() == ROW
    machine[0] = 130.0
    for _ in range(6):
        cached(lambda turn: scheduler.note_reused())
    assert _learnt() == {"whisper-script": [1000]} and _reserves() == ROW
    machine[0] = 1700.0
    cached(lambda turn: setattr(turn, "reused", True))
    assert _learnt() == {"whisper-script": [1000, 130, 1700]}
    scheduler.note_reused()                             # outside a turn: nobody to tell


def test_a_command_inside_the_turn_of_another_process_says_that_it_reused(machine, monkeypatch, tmp_path):
    def command(cmd, env):                              # as the child sees it: only the ticket, in its environment
        kept, scheduler._local.stack = scheduler._local.stack, []
        with monkeypatch.context() as child:
            child.setenv(scheduler.HELD_ENV, env[scheduler.HELD_ENV])
            scheduler.note_reused()
        scheduler._local.stack = kept
        return 0
    monkeypatch.setattr(whisper_lock.subprocess, "call", command)
    assert whisper_lock.main(["--lock-dir", str(tmp_path), "--poll", "0.01", "--", sys.executable, "-V"]) == 0
    assert _learnt() == {} and _ends()[-1]["peakRamMiB"] == 100


def test_each_whisper_model_learns_by_itself(machine, monkeypatch, tmp_path):
    monkeypatch.setattr(whisper_lock.subprocess, "call", lambda cmd, env: 0)
    machine[0] = 300.0
    for _ in range(5):
        whisper_lock.main(["--lock-dir", str(tmp_path), "--poll", "0.01", "--model", "small", "--", sys.executable, "-V"])
    with whisper_lock.fifo_turn(tmp_path / "whisper.lock", "x", poll=0.01, model="small"):
        assert scheduler._held_stack()[-1].need.ram_mib == 330
    machine[0] = 900.0
    with whisper_lock.fifo_turn(tmp_path / "whisper.lock", "x", poll=0.01):
        assert scheduler._held_stack()[-1].need.ram_mib == ROW
    assert set(_learnt()) == {"whisper-script//small", "whisper-script//medium"}


def test_what_a_job_calculates_is_corrected_and_never_replaced(machine):
    machine[0] = 400.0
    assert _reserves("blender-preview", stage="take R1", declare={"ramMiB": 1000, "vramMiB": 10}) == 1000
    assert _learnt() == {"blender-preview/take": [0.4]}
    machine[0] = 40.0
    assert _reserves("blender-preview", stage="take R2", declare={"ramMiB": 2000, "vramMiB": 10}) == 2000
    for _ in range(3):
        _reserves("blender-preview", stage="take", declare={"ramMiB": 2000, "vramMiB": 10})
    assert _reserves("blender-preview", stage="take R3", declare={"ramMiB": 3000, "vramMiB": 10}) == 1320
    need = scheduler.Need(1, False, 500.0, 0.0, 10.0)
    assert _reserves("blender-preview", stage="take", need=need) == 11                  # the 0.4 has left the last 5
    # its row knows nothing of that, and neither does a job of the same row that takes other memory
    row = scheduler.load_table()["blender-preview"]["ramMiB"]
    assert _reserves("blender-preview", stage="take") == row == _reserves("blender-preview", memory_label="outra")


def test_who_takes_the_whole_machine_is_measured_and_reserves_as_before(machine):
    machine[0] = 900.0
    with scheduler.machine_turn("nunca-visto", "x", poll=0.01) as turn:
        assert turn.need.whole and turn.need.ram_mib == 0
    assert _ends()[-1]["peakRamMiB"] == 900 and _learnt() == {}


def test_a_turn_inside_another_is_of_the_one_around_it(machine):
    with scheduler.machine_turn("whisper-script", "fora", poll=0.01):
        with scheduler.machine_turn("matte", "dentro", poll=0.01) as inner:
            machine[0] = 800.0
            outer_sees = scheduler._held_stack()[-1].account.meter.sample()
    assert inner.held and outer_sees is None and _learnt() == {"whisper-script": [800]}


def test_a_turn_that_asks_for_more_than_the_one_around_it_has_is_counted_by_itself(machine):
    with scheduler.machine_turn("whisper-script", "fora", poll=0.01) as outer:
        with scheduler.machine_turn("animation-lint", "dentro", poll=0.01) as inner:       # the card, which the other has not
            machine[0] = 800.0
            outer.account.meter.sample()
        machine[0] = 150.0
    assert not inner.held and _learnt() == {"whisper-script": [150], "animation-lint": [800]}
    # and in another process: who has a running turn of its own is left out, whoever waits is not
    queue = scheduler.scheduler_dir() / "queue"
    for pid, state in ((501, "running"), (502, "waiting")):
        name = f"{pid:020d}-{pid}-long-{pid:020d}-0"
        (queue / f"{name}.ticket").write_text("", encoding="utf-8")
        (queue / f"{name}.job.json").write_text(json.dumps({"schema": scheduler.TICKET_SCHEMA, "state": state}), encoding="utf-8")
    assert scheduler._turns_apart(queue, {501, 502, 503}) == {501}


def test_the_meter_leaves_out_who_has_a_turn_and_its_children(monkeypatch):
    me = os.getpid()
    monkeypatch.setattr(machine_usage, "processes", lambda: {me: (0, 1, 10.0), 71: (me, 2, 20.0), 72: (me, 2, 40.0), 73: (72, 3, 80.0)})
    meter = job_memory.Meter(lambda pids: pids & {72})
    meter.sample()
    assert meter.lap()[0] == 30.0
    monkeypatch.setattr(machine_usage, "processes", lambda: 1 / 0)
    assert meter.lap()[0] == 0.0                        # it cannot be read: no measure, and no error


def test_a_turn_kept_for_the_next_piece_teaches_each_piece_its_own(machine, monkeypatch):
    monkeypatch.setattr(render_lock, "max_cessions", lambda: 0)         # keeps the slots at every boundary
    with render_lock.BuildTurns("video", poll=0.01, render_turns=2) as turns:
        machine[0] = 300.0
        turns.begin("base", render=True)
        turns.end()
        turns.begin("frames [hook h1]", render=True)
        machine[0] = 700.0
        turns.end()
    assert _learnt() == {"vertical-ad-render/base": [300], "vertical-ad-render/frames": [700]}
    assert _ends()[-1]["peakRamMiB"] == 700


def test_a_turn_kept_for_the_next_piece_declares_what_that_piece_reserves(machine, monkeypatch):
    monkeypatch.setattr(render_lock, "max_cessions", lambda: 0)
    stages = scheduler.load_table()["vertical-ad-render"]["stages"]
    row = lambda stage: stages[stage]["ramMiB"]
    reserved = lambda turns: scheduler.reserved_mib(turns._turn.ticket)
    assert row("base") < row("frames")
    for learnt, memory_label in ((row("frames"), None), (row("frames") * 1.1, "prova")):
        with render_lock.BuildTurns("video", poll=0.01, render_turns=2, memory_label=memory_label) as turns:
            turns.begin("base", render=True)
            assert reserved(turns) == row("base")
            turns.end()
            machine[0] = float(row("frames"))
            turns.begin("frames", render=True)
            assert math.isclose(reserved(turns), learnt, abs_tol=1)
            need = scheduler.read_info(scheduler.scheduler_dir() / "queue", turns._turn.ticket)["need"]
            assert need["vramMiB"] == stages["frames"]["vramMiB"] and need["cpuPercent"] == stages["base"]["cpuPercent"]
            turns.end()
        machine[0] = 100.0
        job_memory.Store(scheduler.scheduler_dir() / job_memory.FILE).note("vertical-ad-render/frames/prova", row("frames"), row("frames"))


def test_the_runner_says_its_own_peak_and_teaches_nothing_here(machine):
    with scheduler.machine_turn("test-suite", "x", poll=0.01, stage="scripts", meter=False) as turn:
        assert turn.account is None
        scheduler.note_peak(321.4)
        scheduler.note_peak(20)
    assert _ends()[-1]["peakRamMiB"] == 321 and _learnt() == {}
    scheduler.note_peak(5)                              # outside a turn: nobody to tell


def test_the_history_has_the_seconds_of_each_reason_and_they_add_up(tmp_path, machine):
    use = lambda ram, cpu: (tmp_path / "uso.json").write_text(json.dumps({"ramUsedMiB": ram, "ramTotalMiB": 1000, "cpuPercent": cpu}), encoding="utf-8")
    steps = iter([(990, 99), (990, 10), (10, 10)])
    use(*next(steps))
    real = scheduler.live_jobs

    def look(*args):                                    # each look finds the machine a step ahead
        jobs = real(*args)
        if (step := next(steps, None)) and looks:
            use(*step)
        looks.append(1)
        return jobs
    looks = [1]
    use(990, 99)
    scheduler.live_jobs, before = look, scheduler.live_jobs
    try:
        _reserves()
    finally:
        scheduler.live_jobs = before
    (start,) = [line for line in scheduler.read_history() if line["event"] == "start"]
    assert set(start["waitSecondsBy"]) == {"ram"} and len(start["waitReasons"]) == 1
    assert math.isclose(sum(start["waitSecondsBy"].values()), start["waitS"], abs_tol=0.005)
