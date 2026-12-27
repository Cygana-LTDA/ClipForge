"""scheduler.py --measure-turn: one job measured inside its own turn, with other jobs running beside it
(docs/index.html#agendador-regras). Fake processes, but one short real run."""
import io
import json
import os
import sys
import time
from pathlib import Path

import pytest

import machine_usage
import measure_turn
import scheduler
import whisper_lock


class Vram:
    readings = [100.0, 700.0, 300.0]

    def __init__(self, hint=None):
        self.left = list(self.readings)

    def read_mib(self, pids):
        return self.left.pop(0) if self.left else None

    def close(self):
        pass


@pytest.fixture()
def fake(monkeypatch):
    """A run of three samples by the pid 4242, looking at the neighbours in every one."""
    tests = measure_turn.runner()
    seen = {}

    class Tree:
        def pids(self):
            return [4242]

    def run_process(cmd, cwd, env, ram_mib, peaks):
        seen.update(cmd=cmd, env=env, jobs=scheduler.live_jobs(scheduler.scheduler_dir() / "queue"))
        for _ in range(3):
            peaks.sample(Tree())
        peaks.commit_mib, peaks.cpu_seconds, peaks.total_processes = 900.0, 2.0, 3
        return 7
    from testrunner import process_tree            # measure_turn.runner() found its folder
    monkeypatch.setattr(process_tree, "process_info", lambda pid: ("python.exe", 512.0, 400.0))
    monkeypatch.setattr(tests, "run_process", run_process)
    monkeypatch.setattr(machine_usage, "ProcessVram", Vram)
    monkeypatch.setattr(measure_turn, "BESIDE_EVERY_S", 0.0)
    return seen


def _measure(*args, **kw):
    out = io.StringIO()
    code = measure_turn.measure(list(args), out=out, poll=0.01, **kw)
    return code, json.loads(out.getvalue())


def _job(name, pid, state="running"):
    """Another job of the queue, as the scheduler reads it."""
    ticket = scheduler.jq.parse_ticket(Path(f"{pid:020d}-{pid}-long-{pid:020d}-0.ticket"))
    return scheduler.Job(ticket, {"kind": "test-suite", "description": name, "state": state})


def test_it_runs_in_a_turn_of_the_queue_and_reports_only_its_tree(fake, capsys):
    code, row = _measure("python", "x.py", kind="whisper-script", estimate_s=30.0)
    (job,) = fake["jobs"]
    assert (job.state, job.info["kind"], job.estimate_s) == ("running", "whisper-script", 30.0)
    assert fake["env"][scheduler.HELD_ENV] == job.name                  # its own turns run inside this one
    assert code == row["exitCode"] == 7
    assert (row["ramMiB"], row["commitMiB"], row["vramMiB"], row["cpuSeconds"], row["processes"]) == (512, 900, 700, 2.0, 3)
    assert row["measure"] == "turn" and row["beside"] == []
    said = capsys.readouterr().err
    assert "sem vizinho da fila" in said and "a medida limpa é a do --measure" in said
    assert scheduler.live_jobs(scheduler.scheduler_dir() / "queue") == []
    # the memory is in the history, and the jobs whose row it borrowed learn nothing from it
    assert scheduler.read_history()[-1]["peakRamMiB"] == 400
    assert not (scheduler.scheduler_dir() / "job-memory.json").exists()


def test_who_ran_beside_it_is_named_once_and_its_own_turns_are_not(fake, monkeypatch, capsys):
    jobs = [_job("suíte da api", 11), _job("turno do próprio comando", 4242), _job("esperando", 12, "waiting")]
    original = scheduler.live_jobs
    monkeypatch.setattr(scheduler, "live_jobs", lambda queue, label="agendador":
                        jobs if label == "medição" else original(queue, label))
    _, row = _measure("python", "x.py", kind="whisper-script")
    assert row["beside"] == ["test-suite: suíte da api"]
    assert "com 1 vizinho(s) da fila" in capsys.readouterr().err


def test_without_a_kind_it_declares_the_whole_machine(fake):
    _measure("python", "x.py")
    (job,) = fake["jobs"]
    assert job.info["need"]["wholeMachine"] and job.info["need"]["gpu"]


@pytest.mark.parametrize("cmd, options, said", [
    ([], {}, "informe o comando"),
    (["python"], {"kind": "nada"}, "job-resources.json"),
    (["python"], {"estimate_s": float("nan")}, "--estimate-s"),
    (["python", "scripts/run_tests.py", "api"], {}, "run_tests.py --measure"),
])
def test_a_wrong_request_never_enters_the_queue(cmd, options, said):
    with pytest.raises(ValueError, match=said):
        measure_turn.measure(cmd, **options)
    assert not (scheduler.scheduler_dir() / "queue").exists()


def test_the_whisper_queue_is_refused_inside_the_measured_turn(tmp_path, monkeypatch):
    """Whisper first, machine second: with the machine slot in hand, waiting for the Whisper queue could never end."""
    monkeypatch.setattr(scheduler, "holds_whole_machine", lambda directory=None: False)
    monkeypatch.setenv(scheduler.MEASURE_TURN_ENV, "1")
    with pytest.raises(SystemExit, match="por fora"):
        with whisper_lock.fifo_turn(tmp_path / "queue", "x", poll=0.01):
            pytest.fail("entrou na fila do Whisper com a vaga da máquina na mão")
    monkeypatch.delenv(scheduler.MEASURE_TURN_ENV)
    with whisper_lock.fifo_turn(tmp_path / "queue", "fora", poll=0.01) as outer:       # the queue outside: allowed
        monkeypatch.setenv(whisper_lock.HELD_ENV, outer.ticket)
        monkeypatch.setenv(scheduler.MEASURE_TURN_ENV, "1")
        with whisper_lock.fifo_turn(tmp_path / "queue", "dentro", poll=0.01) as inner:
            assert inner.held


def test_the_video_memory_is_of_the_processes_asked_on_the_card_asked():
    mib = machine_usage.MIB
    values = [("pid_12_luid_0x0_0xa_phys_0", 300 * mib), ("pid_13_luid_0x0_0xa_phys_0", 50 * mib),
              ("pid_12_luid_0x0_0xb_phys_0", 900 * mib), ("pid_123_luid_0x0_0xa_phys_0", 4000 * mib)]
    assert machine_usage.vram_of(values, [12, 13], "luid_0x0_0xA") == 350


@pytest.mark.skipif(os.name != "nt", reason="the process tree is a Windows Job Object")
def test_a_real_command_and_its_child_are_measured(monkeypatch):
    child = "x = bytearray(80 * 2**20); import time; time.sleep(0.4)"
    monkeypatch.setattr(machine_usage, "ProcessVram", Vram)
    started = time.monotonic()
    code, row = _measure(sys.executable, "-c", f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}])",
                         kind="whisper-script")
    assert code == 0 and row["ramMiB"] > 80 and row["commitMiB"] > 80 and row["processes"] >= 2
    assert 0.4 <= row["seconds"] <= time.monotonic() - started + 0.05           # the report rounds to 0.1 s
