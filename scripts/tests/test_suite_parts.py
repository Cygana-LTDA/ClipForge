"""Tests for the suites that run in parts (scripts/suite_parts.py, run_tests.py run_parts): every test in one part,
once, and a part that fails, dies, does not start or hides a test makes the run fail with its name."""
from __future__ import annotations

import re
import signal
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import run_tests  # noqa: E402
from testrunner import builds, commands, common, execution, process_tree, reserves, timing  # noqa: E402
import scheduler  # noqa: E402
import suite_map  # noqa: E402
import suite_parts  # noqa: E402
from suite_parts import Record  # noqa: E402
from test_run_tests import SPAWNER, _private_lock, alive, own_root, pids_from, script, wait_for, windows  # noqa: E402,F401


# --- who goes where -----------------------------------------------------------------------------

def test_every_file_goes_to_one_part_the_long_ones_apart_and_the_ones_that_share_together():
    units = [f"{name}.py" for name in "abcdefg"]
    seconds = {"a.py": 90, "b.py": 80, "c.py": 70, "d.py": 5, "e.py": 5, "apagado.py": 500}
    parts = suite_parts.balance(units, seconds, 3, (("d.py", "a.py"), ("apagado.py", "outro.py")))
    assert sorted(unit for part in parts for unit in part) == units         # f and g: nobody timed them
    assert len(parts) == 3 and len({next(i for i, p in enumerate(parts) if u in p) for u in ("a.py", "b.py", "c.py")}) == 3
    assert any({"a.py", "d.py"} <= set(part) for part in parts)
    assert suite_parts.balance(["só.py"], {}, 3) == [["só.py"]]


def test_the_long_files_go_first_and_no_piece_is_too_short_for_a_process():
    seconds = {"a.py": 200, "b.py": 133, "c.py": 68, **{f"{n}.py": 12 for n in range(20)}}
    cut = lambda units, slots=3: suite_parts.pieces(units, seconds, slots, 3, 20)
    parts = cut(list(seconds))
    took = [sum(seconds[unit] for unit in part) for part in parts]
    assert sorted(unit for part in parts for unit in part) == sorted(seconds)
    assert parts[0] == ["a.py"] and took == sorted(took, reverse=True)
    assert 3 < len(parts) <= 3 * 3 + 1 and min(took) >= 20
    assert len(cut([f"{n}.py" for n in range(4)])) == 3                 # 48 s: a part for each slot, as before
    assert len(suite_parts.pieces(list("abcdefghi"), {}, 3, 3, 20)) == 3            # nobody timed them yet
    assert suite_parts.pieces([], {}, 3, 3, 20) == []
    pair = suite_parts.pieces(list(seconds), seconds, 3, 3, 20, (("a.py", "0.py"),))
    assert pair[0] == ["0.py", "a.py"]


def matches(expression: str, test: str) -> bool:
    """The subset of the vstest filter language the parts use."""
    def one(term: str) -> bool:
        how, value = re.fullmatch(r"FullyQualifiedName(!?[=~])(.+)", term).groups()
        return (test == value if "=" in how else value in test) != how.startswith("!")
    return all(one(t) for t in expression.split("&")) if "&" in expression or "!" in expression else any(one(t) for t in expression.split("|"))


def test_the_dotnet_filters_take_each_test_once_and_the_last_takes_what_nobody_listed():
    tests = [f"N.Longa.M{i}" for i in range(7)] + ["N.Fila.A", "N.Fila.B", "N.FilaCurta.A", "N.Outra.A", "N.Longa.M1Extra"]
    filters = suite_parts.dotnet_filters(tests, {"N.Longa.M0": 50, "N.Fila": 9}, 3, ("Longa",))
    assert len(filters) == 3
    for test in [*tests, "N.Nova.Z", "N.Longa.MNovo", "N.FilaNova.A"]:
        assert sum(matches(f, test) for f in filters) == 1, test
    # a class goes whole; the methods of the long one are spread
    assert len({next(i for i, f in enumerate(filters) if matches(f, t)) for t in tests if ".Longa." in t}) == 3
    assert suite_parts.dotnet_filters(["N.Fila.A"], {}, 3, ()) == [""]


def test_a_test_in_no_part_in_two_or_out_of_the_list_is_said_by_name():
    listed = ["a::1", "a::2", "b::1"]
    whole = {"p1": Record(ended=["a::1"], deselected=["a::2"]), "p2": Record(ended=["b::1"])}
    assert suite_parts.differences(listed, whole) == []
    assert "não rodaram em nenhuma parte: b::1" in suite_parts.differences(listed, {"p1": whole["p1"]})[0]
    assert "mais de uma vez: b::1" in suite_parts.differences(listed, whole | {"p3": Record(ended=["b::1"])})[0]
    assert "não estão na lista da suíte: c::1" in suite_parts.differences(listed, whole | {"p3": Record(ended=["c::1"])})[0]
    assert suite_parts.differences([], {"p1": Record()}) == ["a lista da suíte veio vazia"]


def test_the_split_of_every_suite_points_at_what_exists():
    profile = scheduler.MachineProfile(cpu_slots=2)
    for suite, split in suite_map.SPLITS.items():
        one = reserves.at_once_need(suite, 1, profile)
        assert one.ram_mib >= split.ram_mib / 2 and one.cpu_percent > 0, f"{suite}: a linha é das {split.parts} partes juntas"
        assert commands.splits(suite, []) and not commands.splits(suite, ["x"])
        steps = [step for step in suite_map.SUITES[suite] if step.tests]
        if steps[0].kind == "pytest":
            files = suite_parts.test_files(common.ROOT / steps[0].target, common.ROOT)
            assert {file for group in split.together for file in group} <= set(files), suite
        for name in split.by_method:
            assert any(f"class {name}" in f.read_text(encoding="utf-8-sig") for f in (common.ROOT / steps[0].target).parent.glob("*.cs")), name


def test_a_trx_says_each_method_once_and_adds_its_cases(tmp_path):
    trx = tmp_path / "r.trx"
    trx.write_text('<TestRun xmlns="x"><Results><UnitTestResult testId="1" duration="00:01:02.5"/><UnitTestResult testId="2" duration="00:00:01"/>'
                   '<UnitTestResult testId="3"/></Results><TestDefinitions>'
                   + "".join(f'<UnitTest id="{i}"><TestMethod className="N.C" name="{name}"/></UnitTest>' for i, name in ((1, "M"), (2, "M"), (3, "P")))
                   + "</TestDefinitions></TestRun>", encoding="utf-8")
    record = suite_parts.read_trx(trx)
    assert record.ended == ["N.C.M", "N.C.P"] and record.seconds == {"N.C.M": 63.5, "N.C.P": 0}
    trx.write_text(trx.read_text(encoding="utf-8")[:200], encoding="utf-8")         # the part died while writing it
    assert suite_parts.read_trx(trx).ended == [] == suite_parts.read_trx(tmp_path / "nada.trx").ended


# --- the parts running --------------------------------------------------------------------------

@pytest.fixture
def suite(tmp_path, monkeypatch):
    """Three small files; returns the function that runs the suite, in three parts when nothing else is asked."""
    own_root(tmp_path)
    folder = tmp_path / "testes"
    folder.mkdir()
    for name in ("test_a", "test_b", "test_c"):
        script(folder, f"{name}.py", f"def test_{name}(): print('sou {name}')")
    monkeypatch.setitem(suite_map.SUITES, "amostra", (suite_map.Step("pytest", "testes"),))
    monkeypatch.setitem(suite_map.SPLITS, "amostra", suite_map.Split(3, 100, 5, ceiling_mib=1024))
    # What each of the four processes spends besides its test: plugins these files do not use, and up to 0.25 s until the runner
    # looks again and sees that it ended.
    env = common.child_env(sys.executable) | {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    sleep = time.sleep
    monkeypatch.setattr(time, "sleep", lambda seconds: sleep(min(seconds, 0.02)))
    return lambda quick=False, args=(), at_once=3: run_tests.run_suite("amostra", list(args), sys.executable, common.DEFAULT_RAM_MIB, env, None,
                                                            root=tmp_path, quick=quick, at_once=at_once)


def test_the_parts_are_the_suite_or_the_run_fails(suite, tmp_path, monkeypatch, capfd):
    assert suite() == 0
    out = capfd.readouterr().out
    assert "os 3 testes da lista rodaram uma vez cada, em 3 partes" in out
    assert set(timing.part_seconds("amostra", False)) == {f"testes/test_{x}.py" for x in "abc"}      # the next balance
    # a file that no part received
    with monkeypatch.context() as m:
        m.setattr(suite_parts, "test_files", lambda *a: ["testes/test_a.py", "testes/test_b.py"])
        assert suite() == common.PARTS_DIFFER
    assert "não rodaram em nenhuma parte: testes/test_c.py::test_test_c" in capfd.readouterr().out
    # one fails, one ends in the middle saying that all is well: the names, and the log of each
    script(tmp_path / "testes", "test_a.py", "def test_a(): assert 1 == 2")
    script(tmp_path / "testes", "test_b.py", "import os\ndef test_um(): pass\ndef test_dois(): os._exit(0)")
    assert suite() == 1
    out = capfd.readouterr().out
    assert "assert 1 == 2" in out and re.search(r"FALHARAM parte \d de 3\. O registro", out)
    assert "1 teste(s) não rodaram em nenhuma parte: testes/test_b.py::test_dois" in out


@pytest.mark.parametrize("at_once", [1, 2])
def test_the_suite_is_divided_the_same_whatever_fits_at_the_start(suite, monkeypatch, at_once):
    """A slot that opens in the middle has to find a part waiting."""
    opened = []

    def run_parts(name, parts, together, cwd, ram_mib, peaks):
        opened.append((len([part for part in parts if not part.quiet]), together, ram_mib))
        return real(name, parts, together, cwd, ram_mib, peaks)

    real = execution.run_parts
    monkeypatch.setattr(execution, "run_parts", run_parts)
    assert suite(at_once=at_once) == 0
    assert opened == [(3, at_once, 1024)]


def test_a_suite_of_a_single_part_has_the_ceiling_of_the_run():
    assert run_tests.part_ceiling("api", common.DEFAULT_RAM_MIB, 1) == common.DEFAULT_RAM_MIB
    assert run_tests.part_ceiling("api", common.DEFAULT_RAM_MIB, 2) == suite_map.SPLITS["api"].ceiling_mib


@pytest.mark.parametrize("at_once", [1, 3])
def test_the_dotnet_suite_too(tmp_path, monkeypatch, at_once):
    tests, opened = [f"N.C{n}.T" for n in range(20)], []

    def run_process(cmd, *_):
        for path in [arg.partition(":")[2] for arg in cmd if arg.startswith("--ListTestsTargetPath:")]:
            Path(path).write_text("\n".join(tests), encoding="utf-8")
        return 0

    def run_parts(name, parts, together, *_):
        opened.append((len(parts), together, sum("--filter" in part.cmd for part in parts)))
        return {part.name: 1 for part in parts}

    monkeypatch.setattr(execution, "run_process", run_process)
    monkeypatch.setattr(execution, "run_parts", run_parts)
    monkeypatch.setattr(builds, "before_the_build", lambda *_: None)
    assert run_tests.run_suite("api", [], None, 0, {}, None, root=tmp_path, at_once=at_once) == 1
    pieces = suite_map.SPLITS["api"].parts * run_tests.PIECES_PER_SLOT["dotnet"]
    assert opened == [(pieces, at_once, pieces)]


def test_a_focused_run_opens_no_parts(suite, monkeypatch):
    monkeypatch.setattr(execution, "run_parts", lambda *a, **k: pytest.fail("abriu partes"))
    assert suite(args=["testes/test_a.py::test_test_a"]) == 0


def test_the_quick_level_of_a_suite_in_parts(suite, tmp_path, monkeypatch, capfd):
    script(tmp_path / "testes", "test_b.py", "import pytest\n@pytest.mark.render\ndef test_x(): assert False\n@pytest.mark.render\ndef test_y(): assert False")
    env = common.child_env(sys.executable) | {common.DESELECTED_ENV: str(tmp_path / "fora")}
    assert run_tests.run_suite("amostra", [], sys.executable, 0, env, None, root=tmp_path, quick=True, at_once=3) == 0
    assert (tmp_path / "fora").read_text().split() == ["2"]
    assert "os 4 testes da lista" in capfd.readouterr().out


def test_never_more_parts_together_than_what_fits_even_after_the_listing_ends(tmp_path, monkeypatch):
    """The listing is one more process, not one more place: a second part once started when it ended (24/12/2026)."""
    clock, live, together = FakeTime(), [], []

    class Tree:
        """The first word of its command is its name and the second, the seconds it takes."""
        def __init__(self, _): pass

        def start(self, cmd, *_):
            self.name, ends = cmd[0], clock.now + cmd[1]
            live.append(self.name)
            together.append(sorted(live))
            self.proc = SimpleNamespace(poll=lambda: 0 if clock.now >= ends else None, returncode=0)

        close = lambda self: live.remove(self.name)
        peak_commit_mib = lambda self: 0.0

    monkeypatch.setattr(execution, "time", clock)
    monkeypatch.setattr(process_tree, "ProcessTree", Tree)
    monkeypatch.setattr(execution, "end_tree", lambda *_: None)
    monkeypatch.setattr(execution.Peaks, "sample", lambda *_: 0.0)
    takes = {"lista": 1, "p0": 3, "p1": 3, "p2": 3}                     # the listing ends in the middle of the first part
    parts = [execution.Part(name, [name, seconds], tmp_path / name, {}, quiet=name == "lista") for name, seconds in takes.items()]
    assert execution.run_parts("amostra", parts, 1, tmp_path, 0, execution.Peaks()) == dict.fromkeys(takes, 0)
    assert together == [["lista"], ["lista", "p0"], ["p1"], ["p2"]]


# --- slots that open while the suite runs ----------------------------------------------------------

class FakeTime:
    """The clock of run_parts: a sleep costs nothing."""
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


FREE, FULL = 5000, 12500            # MiB in use of 15,500, limit 13,175: room for the three slots of 1,000, or for none more


@pytest.fixture
def slots(monkeypatch, tmp_path):
    """run(cpu, ram): a suite of six parts of 20 s, or `takes`, and three slots over a machine where both are functions of the time.
    `run.opened` is when each slot opened, `run.killed` the parts stopped before their end."""
    run_tests_row = {"cpuSlots": 1, "gpu": False, "ramMiB": 3000, "vramMiB": 0, "cpuPercent": 30, "stages": {}}
    monkeypatch.setattr(scheduler, "load_table", lambda: {common.MACHINE_KIND: run_tests_row})
    monkeypatch.setitem(suite_map.SPLITS, "amostra", suite_map.Split(3, 1000, 10))
    clock, alive_now, declared = FakeTime(), [], []

    class Tree:
        ram_mib = 0

        def __init__(self, _):
            self.proc = None

        def start(self, cmd, *_):
            alive_now.append(self)
            assert len(alive_now) * 1000 <= declared[-1]                # the machine heard of it before
            if len(alive_now) > len(run.opened):
                run.opened.append(clock.now)
            ends = clock.now + run.takes
            self.proc = subprocess.Popen.__new__(subprocess.Popen)
            self.proc.returncode, self.proc._child_created = 0, False
            self.proc.poll = lambda: 0 if clock.now >= ends else None

        def kill(self, code=1):
            if self.proc.poll() is None:
                run.killed.append(code)
            alive_now.remove(self)

        pids = lambda self: []
        accounting = lambda self: (1, 0)
        peak_commit_mib = cpu_seconds = lambda self: 0.0
        ceiling_hit = lambda self: False
        close = lambda self: None

    def run(cpu=lambda t: 20, ram=lambda t: FREE, takes=20):
        usage = lambda: scheduler.Usage(cpu_percent=cpu(clock.now), ram_used_mib=ram(clock.now), ram_total_mib=15500)
        run.opened, run.killed, run.takes = [], [], takes
        parts = [execution.Part(f"p{n}", [], tmp_path / f"{n}.log", {}) for n in range(6)]
        run.peaks = execution.Peaks()
        codes = execution.run_parts("amostra", parts, run_tests.MachineRoom("amostra", "minha", usage=usage, clock=clock.monotonic),
                                    tmp_path, 0, run.peaks)
        assert codes == {f"p{n}": 0 for n in range(6)} and not run.killed
        run.seconds = clock.now
        return run.opened

    monkeypatch.setattr(execution, "time", clock)
    monkeypatch.setattr(process_tree, "ProcessTree", Tree)
    monkeypatch.setattr(scheduler, "redeclare", lambda ticket, need, *_: declared.append(need.ram_mib))
    return run


def test_a_cpu_busy_only_at_the_start_costs_seconds(slots):
    """25/12/2026: 89% in the half second of the only look, and the whole suite in one process."""
    assert slots() == [0, 0, 0]
    opened = slots(cpu=lambda t, start=slots.seconds: 89 if t == start else 20)
    assert len(opened) == 3 and opened[2] - opened[0] < 5
    assert slots.peaks.settled == 3                                     # it teaches what three slots take


def test_memory_tight_all_along_is_one_slot_to_the_end(slots):
    assert slots(ram=lambda t: FULL) == [0] and slots.seconds >= 6 * 20


def test_memory_that_frees_in_the_middle_opens_the_others(slots):
    opened = slots(ram=lambda t: FULL if t < 30 else FREE)
    assert len(opened) == 3 and 30 <= opened[1] < opened[2] <= 40       # free for some seconds, not for an instant
    assert slots.peaks.settled == 1


def test_memory_that_tightens_stops_nothing_and_opens_nothing(slots):
    opened = slots(cpu=lambda t: 89 if t == 0 else 20, ram=lambda t: FREE if t < 3 else FULL)
    assert len(opened) == 2 and opened[1] < 3                           # `run` says that every part went to its end


def test_a_lone_spike_of_the_cpu_delays_nothing(slots):
    freed = lambda t: FULL if t < 30 else FREE
    calm = slots(cpu=lambda t: 50, ram=freed)
    start = slots.seconds
    spike = slots(cpu=lambda t: 100 if calm[1] <= t - start < calm[1] + 1 else 50, ram=lambda t: freed(t - start))
    assert [t - start for t in spike] == calm


def test_a_cpu_that_stays_full_holds_a_slot_for_a_while_not_for_ever(slots, capfd):
    opened = slots(cpu=lambda t: 100, takes=60)
    assert len(opened) == 3 and all(30 <= b - a <= 35 for a, b in zip(opened, opened[1:]))
    assert "CPU: 100% em uso na média" in capfd.readouterr().out


def test_who_waits_for_memory_in_the_queue_is_not_passed(slots, monkeypatch):
    waits = {"reason": "RAM: 12,0 GB em uso"}
    ticket = scheduler.jq.parse_ticket(Path(f"1-{1:020d}-7-abcd.ticket"))
    need = scheduler.Need(1, False, 6000.0, 0.0, 10.0)
    job = lambda: scheduler.Job(ticket, {"state": "waiting", "waitReason": waits["reason"], "need": need.to_json()})
    monkeypatch.setattr(scheduler, "live_jobs", lambda *_: [job()])
    assert slots() == [slots.opened[0]]
    waits["reason"] = "vagas de CPU: 2 de 2 ocupadas"                   # it does not lack memory: it would not start anyway
    assert len(slots()) == 3
    waits["reason"] = None                                              # it just arrived: only what fits beside it
    assert len(slots(ram=lambda t: 4000)) == 3
    assert len(slots(ram=lambda t: 5000)) == 2


def test_the_memory_the_open_parts_already_have_is_not_counted_twice(slots, monkeypatch):
    clock = FakeTime()
    usage = lambda: scheduler.Usage(cpu_percent=5, ram_used_mib=11500, ram_total_mib=15500)
    opened = []
    for mine in (0, 900):
        room = run_tests.MachineRoom("amostra", usage=usage, clock=clock.monotonic)
        room.begin(6)
        for _ in range(5):
            clock.sleep(2)
            room.look(mine)
        opened.append(room.open)
    assert opened == [1, 2]                                             # 10,600 of the others, 2,000 declared, limit 13,175


def test_a_program_that_divides_itself_is_decided_by_the_memory_alone(slots):
    usage = lambda ram: lambda: scheduler.Usage(cpu_percent=100, ram_used_mib=ram, ram_total_mib=15500)
    for ram, most in ((FREE, 3), (FULL, 1)):
        room = run_tests.MachineRoom("amostra", usage=usage(ram))
        room.begin(3, grows=False)
        assert room.open == most


def test_a_part_that_does_not_start_fails_and_the_others_go_on(tmp_path, capfd):
    ok = execution.Part("parte 2 de 2", [sys.executable, "-c", "print('rodei')"], tmp_path / "2.log", common.child_env())
    lost = execution.Part("parte 1 de 2", [str(tmp_path / "nada.exe")], tmp_path / "1.log", common.child_env())
    assert execution.run_parts("amostra", [lost, ok], 1, tmp_path, 0, execution.Peaks()) == {"parte 1 de 2": 1, "parte 2 de 2": 0}
    out = capfd.readouterr().out
    assert "parte 1 de 2: NÃO COMEÇOU" in out and "rodei" in out


RUNNER = """
    import signal, sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    import run_tests
    from testrunner import common, execution
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    here = Path(sys.argv[3])
    parts = [execution.Part(f"parte {n}", [sys.executable, sys.argv[2], str(here / f"pids{n}"), "120"], here / f"{n}.log",
                            common.child_env()) for n in (1, 2)]
    try:
        execution.run_parts("amostra", parts, 2, here, 0, execution.Peaks())
    except KeyboardInterrupt:
        sys.exit(130)
"""


@windows
@pytest.mark.parametrize("how", ["death", "ctrl-break"])
def test_every_part_and_its_children_die_with_the_runner(tmp_path, how):
    runner = subprocess.Popen([sys.executable, str(script(tmp_path, "runner.py", RUNNER)), str(SCRIPTS),
                               str(script(tmp_path, "spawn.py", SPAWNER)), str(tmp_path)],
                              creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        pids = [pid for n in (1, 2) for pid in pids_from(tmp_path / f"pids{n}")]
        assert len(pids) == 4 and all(map(alive, pids))
        if how == "death":
            runner.kill()
        else:
            runner.send_signal(signal.CTRL_BREAK_EVENT)
        runner.wait(timeout=30)
        wait_for(lambda: not any(map(alive, pids)), "as partes morrerem")
    finally:
        if runner.poll() is None:
            runner.kill()
