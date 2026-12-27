"""testrunner/machine_turns.py: the machine is never held while the run waits for heavy-measure.lock."""
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import machine_turns  # noqa: E402


def test_the_heavy_lock_is_never_waited_for_with_the_machine_in_hand(monkeypatch):
    """Its holder may be waiting for the machine to get quiet: the runner gives the machine back and only then
    waits. Here another process takes the lock between the look and the turn, once."""
    lock = Path(os.environ["CLIPFORGE_HEAVY_MEASURE_LOCK"])
    events, holder = [], subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    real = machine_turns.machine_place

    @contextmanager
    def place(*args, **need):
        with real(*args, **need) as ticket:
            events.append("máquina")
            if len(events) == 1:
                lock.write_text(json.dumps({"owner": "outro", "pid": holder.pid,
                                            "startedAt": "2999-01-01T00:00:00Z"}), encoding="utf-8")
            yield ticket
        events.append("devolvida")

    def sleep(seconds):
        assert events == ["máquina", "devolvida"], "esperou a trava com a máquina na mão"
        events.append("esperou")
        lock.unlink()

    try:
        monkeypatch.setattr(machine_turns, "machine_place", place)
        monkeypatch.setattr(time, "sleep", sleep)
        with machine_turns.heavy_place("teste") as (ticket, pid):
            assert ticket and pid == os.getpid()
            assert json.loads(lock.read_text(encoding="utf-8"))["owner"] == "run_tests"
        assert events == ["máquina", "devolvida", "esperou", "máquina", "devolvida"]
        assert not lock.exists()
    finally:
        holder.kill()
        holder.wait()


def test_the_wait_holds_nothing_says_once_who_has_the_lock_and_takes_it_from_a_dead_owner(monkeypatch, capfd):
    lock, slept = Path(os.environ["CLIPFORGE_HEAVY_MEASURE_LOCK"]), []

    @contextmanager
    def place(*_, **__):
        assert not lock.exists(), "pediu a máquina sem esperar a trava"
        yield "vez"

    def sleep(seconds):
        slept.append(seconds)
        assert len(slept) < 4, "a espera não acaba"         # this sleep takes no time: a broken wait would turn for ever
        if len(slept) == 2:
            lock.unlink()

    monkeypatch.setattr(machine_turns, "machine_place", place)
    monkeypatch.setattr(time, "sleep", sleep)
    lock.write_text(json.dumps({"owner": "outro"}), encoding="utf-8")                   # no pid: in doubt it is alive
    with machine_turns.heavy_place("teste", poll=0.5) as (_, pid):
        assert pid == os.getpid() and slept == [0.5, 0.5]
    assert "".join(capfd.readouterr()).count("esperando a trava de medição pesada (outro") == 1
    lock.write_text(json.dumps({"owner": "morto", "pid": 0xFFFFFFFC}), encoding="utf-8")
    machine_turns.wait_heavy_lock_free()
    assert not lock.exists() and len(slept) == 2 and "esperando" not in "".join(capfd.readouterr())


def test_a_run_inside_a_measurement_uses_its_lock_and_leaves_it(monkeypatch):
    lock = Path(os.environ["CLIPFORGE_HEAVY_MEASURE_LOCK"])
    lock.write_text(json.dumps({"owner": "scheduler-measure", "pid": os.getpid()}), encoding="utf-8")
    with machine_turns.heavy_place("medida") as (_, pid):
        assert pid == os.getpid()
    assert "scheduler-measure" in lock.read_text(encoding="utf-8")
