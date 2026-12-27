"""testrunner/rooms.py: the parts that fit in the machine at the start (how they open later is in test_suite_parts.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import common, machine_turns, reserves, rooms  # noqa: E402
import scheduler  # noqa: E402
import suite_map  # noqa: E402
from runner_support import machine  # noqa: E402


def test_as_many_parts_as_the_free_memory_takes_even_when_the_queue_is_empty(monkeypatch, tmp_path, capsys):
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 4000, "vramMiB": 0, "cpuPercent": 40, "stages": {}}
    monkeypatch.setattr(scheduler, "load_table", lambda: {common.MACHINE_KIND: row})
    monkeypatch.setitem(suite_map.SPLITS, "scripts", suite_map.Split(4, 1000, 10))
    def begin(ticket=""):
        capsys.readouterr()
        (room := rooms.MachineRoom("scripts", ticket)).begin(9)
        return room.open, capsys.readouterr().out
    fit = lambda **usage: (machine(monkeypatch, tmp_path, **usage), begin())[1]
    parts, said = fit(ramUsedMiB=5000)                      # the limit is 85%: 13175 MiB
    assert parts == 4 and "RAM" not in said
    parts, said = fit(ramUsedMiB=10500)
    assert parts == 2 and "RAM" in said
    assert fit(ramUsedMiB=15000)[0] == 1                    # never none: one at a time
    # declared for one part, as every run enters the queue; it starts with room for all, and the others get to know
    machine(monkeypatch, tmp_path, ramUsedMiB=5000)
    with machine_turns.machine_place("minha", need=reserves.at_once_need("scripts", 1, scheduler.load_profile())) as ticket:
        declared = lambda: [job.info["need"]["ramMiB"] for job in scheduler.live_jobs(scheduler.scheduler_dir() / "queue")]
        machine(monkeypatch, tmp_path, ramUsedMiB=15000)
        assert begin(ticket)[0] == 1 and declared() == [1000]
        machine(monkeypatch, tmp_path, ramUsedMiB=5000)
        assert begin(ticket)[0] == 4 and declared() == [4000]
    assert fit(ramUsedMiB=5000, cpuPercent=60)[0] == 2
    # what a run of the scheduler declared counts too, and not this run's own ticket
    machine(monkeypatch, tmp_path, ramUsedMiB=5000)
    with machine_turns.machine_place("outro", need=scheduler.Need(1, False, 11000.0, 0.0, 5.0)) as ticket:
        assert begin()[0] == 2
        assert begin(ticket)[0] == 4
    # what is declared is what will run
    need = lambda parts: reserves.machine_need({"scripts": [], "core": ["x"]}, False, {"scripts": parts})["need"]
    assert (need(4).ram_mib, need(4).cpu_percent) == (4000, 40)
    alone = reserves.machine_need({"scripts": []}, False, {"scripts": 2})["need"]
    assert (alone.ram_mib, alone.cpu_percent, alone.cpu_slots) == (2000, 20, 1)
