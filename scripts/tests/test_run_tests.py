"""Tests for scripts/run_tests.py: one run at a time, below normal priority, a process tree that leaves
nothing behind and a RAM ceiling. The process tests start small Python children only."""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import textwrap
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import run_tests  # noqa: E402

windows = pytest.mark.skipif(os.name != "nt", reason="Job Object do Windows")


@pytest.fixture(autouse=True)
def _private_lock(tmp_path_factory, monkeypatch):
    """A test never waits behind the run that is running it, nor behind the machine's real queue."""
    directory = tmp_path_factory.mktemp("run-tests-lock")
    monkeypatch.setenv(run_tests.LOCK_DIR_ENV, str(directory))
    monkeypatch.delenv(run_tests.HELD_ENV, raising=False)
    monkeypatch.delenv(run_tests.RAM_ENV, raising=False)
    # the machine scheduler too: a private queue, no measurement, no real measure lock
    machine = tmp_path_factory.mktemp("run-tests-machine")
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_DIR", str(machine / "scheduler"))
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(machine / "render-lock"))
    monkeypatch.setenv("CLIPFORGE_HEAVY_MEASURE_LOCK", str(machine / "no-heavy-measure.lock"))
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_USAGE", "off")
    monkeypatch.delenv(run_tests.scheduler.HELD_ENV, raising=False)
    return directory


def alive(pid: int) -> bool:
    return pid in run_tests.jq._parent_pids()


def wait_for(condition, what: str, seconds: float = 30.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, f"esperando {what}"
        time.sleep(0.05)


def script(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(textwrap.dedent(body), encoding="utf-8")
    return path


# a child that leaves a grandchild sleeping and records both pids
SPAWNER = """
    import os, subprocess, sys, time
    grandchild = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    open(sys.argv[1], "w").write(f"{os.getpid()} {grandchild.pid}")
    time.sleep(float(sys.argv[2]))
"""


def own_rules(monkeypatch, *rules) -> None:
    """The rules of --changed for the suites of this test (call it after changing run_tests.SUITES)."""
    monkeypatch.setattr(run_tests.suite_map, "SUITES", run_tests.SUITES)
    monkeypatch.setattr(run_tests.suite_map, "CHANGE_RULES", list(rules))


def own_root(tmp_path: Path) -> None:
    """A test file of its own, outside the repository: without an ini, pytest would take a folder
    far above the temp one as its root and try to collect it."""
    script(tmp_path, "pytest.ini", "[pytest]\nmarkers =\n    render: x\n")


def pids_from(path: Path) -> list[int]:
    wait_for(lambda: path.exists() and len(path.read_text().split()) == 2, "os pids do filho e do neto")
    return [int(p) for p in path.read_text().split()]


# --------------------------------------------------------------------------- commands

def test_every_suite_points_at_something_that_exists():
    for name, steps in run_tests.SUITES.items():
        for step in steps:
            base = run_tests.ROOT / step.cwd
            if step.kind == "npm":
                assert f'"{step.target}"' in (base / "package.json").read_text(encoding="utf-8"), name
            else:
                assert (base / step.target.split("*", 1)[0]).exists(), f"{name}: {step.target}"


def test_both_dotnet_projects_cap_xunit_at_two_threads():
    for project in ("ClipForge.Core.Tests", "ClipForge.Api.Tests"):
        folder = run_tests.ROOT / "backend" / "tests" / project
        assert '"maxParallelThreads": 2' in (folder / "xunit.runner.json").read_text(encoding="utf-8")
        assert 'Update="xunit.runner.json" CopyToOutputDirectory="PreserveNewest"' in \
            (folder / f"{project}.csproj").read_text(encoding="utf-8-sig")


def test_a_focused_path_replaces_the_default_target_from_any_starting_folder():
    step = run_tests.SUITES["scripts"][0]
    for written in ("test_run_tests.py", "scripts/tests/test_run_tests.py", "tests/test_run_tests.py"):
        root_relative = written if written != "tests/test_run_tests.py" else "scripts/tests/test_run_tests.py"
        cmd = run_tests.command_for(step, [root_relative, "-q"], "py")
        assert cmd == ["py", "-m", "pytest", "scripts/tests/test_run_tests.py", "-q"]
    node_id = run_tests.command_for(step, ["test_run_tests.py::test_x"], "py")
    assert node_id[-1] == "scripts/tests/test_run_tests.py::test_x"


def test_a_filter_keeps_the_default_target_and_option_values_are_not_paths():
    step = run_tests.SUITES["scripts"][0]
    assert run_tests.command_for(step, ["-k", "tests"], "py")[3:] == ["scripts/tests", "-k", "tests"]
    ignored = run_tests.command_for(step, ["--ignore", "scripts/tests/test_run_tests.py"], "py")
    assert ignored[3:] == ["scripts/tests", "--ignore", "scripts/tests/test_run_tests.py"]
    dotnet = run_tests.command_for(run_tests.SUITES["core"][0], ["--filter", "Name~X"], None)
    assert dotnet[:2] == ["dotnet", "test"] and dotnet[-2:] == ["--filter", "Name~X"]


def test_node_options_go_before_the_files():
    step = run_tests.SUITES["animation"][1]
    cmd = run_tests.command_for(step, [], None)
    assert cmd[1:] == ["--test", "tests/**/*.test.ts"]
    focused = run_tests.command_for(step, ["animation/tests/nothing.test.ts", "--test-name-pattern=a"], None)
    assert focused[1:3] == ["--test", "--test-name-pattern=a"]


def test_measure_asks_each_runner_for_per_test_times(tmp_path):
    assert any(a.startswith("--junitxml=") for a in run_tests.command_for(
        run_tests.SUITES["scripts"][0], [], "py", tmp_path / "r.xml"))
    assert "trx;LogFileName=r.trx" in run_tests.command_for(run_tests.SUITES["core"][0], [], None, tmp_path / "r.trx")


def test_the_frontend_suite_runs_its_tests_before_the_build():
    steps = run_tests.SUITES["frontend"]
    assert [(s.kind, s.target, s.tests) for s in steps] == [
        ("node", "tests/**/*.test.ts", True), ("npm", "build", False), ("npm", "lint", False)]
    scripts = json.loads((run_tests.ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))["scripts"]
    assert scripts["test"] == f'node --test "{steps[0].target}"'          # the two stay the same command


def test_usage_errors_do_not_start_anything(capsys, monkeypatch):
    monkeypatch.setitem(run_tests.SUITES, "so-build", (run_tests.Step("npm", "build", "frontend", tests=False),))
    assert run_tests.main([]) == 2
    assert run_tests.main(["nada"]) == 2
    assert run_tests.main(["core", "scripts", "--", "--filter", "x"]) == 2      # the .NET suites do take one filter together
    assert run_tests.main(["so-build", "--", "x"]) == 2
    assert run_tests.main(["scripts", "--ram-mib", "-1"]) == 2
    assert "suíte desconhecida: nada" in capsys.readouterr().out


def test_the_ceiling_comes_from_the_option_then_the_environment(monkeypatch):
    assert run_tests.ram_ceiling(None) == run_tests.DEFAULT_RAM_MIB
    monkeypatch.setenv(run_tests.RAM_ENV, "2048")
    assert run_tests.ram_ceiling(None) == 2048 and run_tests.ram_ceiling(0) == 0
    monkeypatch.setenv(run_tests.RAM_ENV, "muito")
    with pytest.raises(run_tests.UsageError):
        run_tests.ram_ceiling(None)


def test_slowest_table_and_both_report_formats(tmp_path):
    junit = tmp_path / "r.xml"
    junit.write_text('<testsuites><testsuite><testcase classname="m" name="slow" time="3.0"/>'
                     '<testcase classname="m" name="fast" time="1.0"/></testsuite></testsuites>', encoding="utf-8")
    trx = tmp_path / "r.trx"
    trx.write_text('<TestRun xmlns="http://microsoft.com/schemas/VisualStudio/TeamTest/2010"><Results>'
                   '<UnitTestResult testName="C.T" duration="00:01:02.5000000"/></Results></TestRun>', encoding="utf-8")
    assert run_tests.test_times(trx) == [("C.T", 62.5)]
    table = run_tests.slowest_table(run_tests.test_times(junit), limit=1)
    assert "2 teste(s), 4.0 s somados" in table and "75%" in table and "m::slow" in table and "fast" not in table


# --------------------------------------------------------------------------- one run at a time

HOLDER = """
    import sys, time
    sys.path.insert(0, sys.argv[1])
    import run_tests
    with run_tests.test_turn("holder", short=False, lane=sys.argv[3], poll=0.05):
        open(sys.argv[2], "w").write("ok")
        time.sleep(120)
"""


def test_a_second_run_waits_and_the_lock_of_a_dead_runner_is_released(tmp_path, capfd):
    ready = tmp_path / "ready"
    hold = [sys.executable, str(script(tmp_path, "holder.py", HOLDER)), str(SCRIPTS)]
    holder = subprocess.Popen([*hold, str(ready), run_tests.GENERAL])
    waiter = other = None
    try:
        wait_for(ready.exists, "o primeiro rodador")
        waited = tmp_path / "second"
        waiter = subprocess.Popen([*hold, str(waited), run_tests.GENERAL])
        beside = tmp_path / "beside"
        other = subprocess.Popen([*hold, str(beside), run_tests.QUICK])
        wait_for(beside.exists, "a faixa rápida ao lado da geral")
        time.sleep(1.5)
        assert not waited.exists(), "dois rodadores ao mesmo tempo na mesma faixa"
        holder.kill()                               # dies without releasing anything
        holder.wait()
        wait_for(waited.exists, "o segundo rodador depois que o primeiro morreu")
    finally:
        for proc in (holder, waiter, other):
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.wait()


@pytest.mark.parametrize("outside, inside", [("geral", "geral"), ("rapida", "geral"), ("geral", "rapida")])
def test_a_run_started_by_a_running_test_goes_on_inside_its_turn(monkeypatch, outside, inside):
    with run_tests.test_turn("fora", False, outside) as outer:
        monkeypatch.setenv(run_tests.HELD_ENV, outer)
        with run_tests.test_turn("dentro", False, inside, poll=0.05) as inner:
            assert inner == outer


# --- lanes: a run of seconds does not wait for the whole suites ----------------------------------

@pytest.fixture
def no_switch(monkeypatch):
    for name in [k for k in os.environ if run_tests.E2E_SWITCH.fullmatch(k)]:
        monkeypatch.delenv(name)


def lane(plan: dict, quick: bool = False, root: Path = run_tests.ROOT) -> tuple[str, bool]:
    return run_tests.lane_of(plan, run_tests.expected_seconds(plan, quick, root), root)


def test_what_was_asked_for_chooses_the_lane(no_switch):
    light, quick, general = run_tests.LIGHT, run_tests.QUICK, run_tests.GENERAL
    assert lane({"scripts": ["test_run_tests.py"]}) == (light, True)
    assert lane({"api": ["--filter", "FullyQualifiedName~MachineSchedulerFixture"]}) == (light, True)
    assert lane({"library": []}) == (quick, True)
    assert lane({"scene3d": []}) == (quick, False)                      # under two minutes, after the shorter ones
    assert lane({"pixelstudio": []}) == (general, False)
    assert lane({"pixelstudio": []}, quick=True) == (general, True)     # over them, and under five
    assert lane({"api": [], "scripts": []}, quick=True) == (general, True)
    assert lane({"vertical-ad": []}) == (general, False)
    assert lane({"scene3d": ["test_e2e_cancel.py"]}) == (general, True)     # draws for real: never beside another run
    # a few tests by name do not wait for whole suites, even in a file marked `render`; Blender still does
    assert lane({"pixelstudio": ["test_comandos.py", "-k", "medir"]}) == (quick, True)
    assert lane({"pixelstudio": ["test_comandos.py"]})[0] == general == lane({"scene3d": ["test_e2e_cancel.py", "-k", "x"]})[0]
    assert lane({"nova": []}) == (general, False)                       # nobody knows how long it takes
    # one test of a render suite passes ahead of the long runs, the whole suite does not
    assert lane({"animation-integration": ["--test-name-pattern=software"]}) == (general, True)
    assert lane({"animation-golden": []}) == (general, False)


def test_the_lane_follows_what_the_same_request_took_before(no_switch):
    ask = {"scene3d": ["test_plan.py"]}                                 # its suite is too big for the light lane
    assert lane(ask) == (run_tests.QUICK, True)
    run_tests.keep_seconds("scene3d", ask["scene3d"], False, 400, 0)
    assert lane(ask) == (run_tests.GENERAL, False)
    run_tests.keep_seconds("scene3d", ask["scene3d"], False, 3, 1)      # stopped at the first line: says nothing
    assert run_tests.known_seconds("scene3d", ask["scene3d"], False) == 400
    run_tests.keep_seconds("scene3d", ask["scene3d"], False, 50, 0)
    assert lane(ask) == (run_tests.QUICK, False)
    assert lane({"scene3d": ["test_plan.py", "-q"]}) == (run_tests.QUICK, True)


def test_only_a_small_focused_run_that_renders_nothing_is_light(no_switch, monkeypatch, tmp_path):
    seconds, keep = run_tests.expected_seconds, run_tests.keep_seconds
    light = lambda plan: run_tests.light_ram_mib(plan, seconds(plan, False))
    file = {"scripts": ["test_run_tests.py"]}
    assert 0 < light(file) <= run_tests.LIGHT_RAM_MIB
    assert light({"scripts": []}) is None                               # a whole suite never is
    keep("scripts", ["test_run_tests.py"], False, 20, 0, 5000, 100)     # what it used, not what it committed
    assert light(file) == 110
    keep("scripts", ["test_other.py"], False, 20, 0, 5000, 3000)
    assert light(file) == 110 and light({"scripts": ["test_new.py"]}) is None   # never seen: the largest of its suite
    keep("scripts", ["test_run_tests.py"], False, run_tests.LIGHT_S + 1, 0, 100, 100)
    assert light(file) is None
    # a render mark, unless the run leaves those tests out
    assert light({"pixelstudio": ["test_sons.py"]}) is None
    keep("pixelstudio", ["test_sons.py", "-m", "not render"], False, 20, 0, 900, 700)
    assert light({"pixelstudio": ["test_sons.py", "-m", "not render"]}) == 770
    # .NET: a filter that names a class with render tests, and the compiler when there is something to compile
    named = "FullyQualifiedName~SequenceReviewTests"
    assert light({"api": ["--filter", named]}) is None
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: suite == "api")
    assert light({"api": ["--filter", f"{named}&{run_tests.NOT_RENDER_DOTNET}"]}) == round(run_tests.DOTNET_BUILD_MIB["api"] * 1.1)
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: False)
    ask = ["--filter", "FullyQualifiedName~MachineSchedulerFixture"]
    keep("api", ask, False, 20, 0, 985, 850, compiled=True)             # says nothing of a run that does not compile
    assert light({"api": ask}) == round(run_tests.DOTNET_TEST_MIB * 1.1)
    keep("api", ask, False, 4, 0, 208, 180)
    assert light({"api": ask}) == 198


def test_a_run_compiles_when_a_source_is_newer_than_what_the_lane_built(tmp_path):
    source = tmp_path / "backend" / "src" / "A.cs"
    source.parent.mkdir(parents=True)
    source.write_text("class A;", encoding="utf-8")
    assert run_tests.compiles("api", run_tests.LIGHT, tmp_path) and not run_tests.compiles("scripts", run_tests.LIGHT, tmp_path)
    built = tmp_path / run_tests.DOTNET_OUTPUT / run_tests.LIGHT / "bin" / "ClipForge.Api.Tests" / "debug" / "ClipForge.Api.dll"
    built.parent.mkdir(parents=True)
    built.write_bytes(b"")
    os.utime(source, (1000, 1000))
    assert not run_tests.compiles("api", run_tests.LIGHT, tmp_path)
    assert run_tests.compiles("api", run_tests.QUICK, tmp_path)
    os.utime(source, (time.time() + 60,) * 2)
    assert run_tests.compiles("api", run_tests.LIGHT, tmp_path)


@contextmanager
def somebody_with_the_machine(slots: int, ram_mib: int):
    """Another process, not a parent of the run under test: a child of who has the machine goes on inside its turn."""
    code = """
        import sys; sys.path.insert(0, sys.argv[1]); import run_tests as r
        with r.machine_place("outro", need=r.scheduler.Need(int(sys.argv[2]), False, float(sys.argv[3]), 0.0, 50.0)):
            print("tenho", flush=True); sys.stdin.read()
    """
    holder = subprocess.Popen([sys.executable, "-c", textwrap.dedent(code), str(SCRIPTS), str(slots), str(ram_mib)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
                              env={**os.environ, "CLIPFORGE_SCHEDULER_USAGE": "off"})
    try:
        while "tenho" not in (line := holder.stdout.readline()):
            assert line, "o dono das vagas morreu"
        yield
    finally:
        holder.communicate(timeout=20)


def test_a_light_run_goes_beside_a_whole_suite_with_every_slot_taken(tmp_path, monkeypatch, capfd):
    """What an agent asks for all day: seconds of test that waited 8 minutes behind a suite (24/12/2026)."""
    own_root(tmp_path)
    machine(monkeypatch, tmp_path, ramUsedMiB=11000, cpuPercent=99)
    case = script(tmp_path, "test_sample.py", "def test_ok(): pass\n")
    monkeypatch.setattr(run_tests, "SUITES", {"amostra": (run_tests.Step("pytest", str(case)),)})
    monkeypatch.setenv(run_tests.PYTHON_ENV, sys.executable)
    run_tests.keep_seconds("amostra", [str(case)], False, 5, 0, 300, 200)
    with run_tests.test_turn("suíte inteira", False), run_tests.test_turn("outra", False, run_tests.QUICK), \
            somebody_with_the_machine(run_tests.scheduler.load_profile().cpu_slots, 3000):
        started = time.monotonic()
        assert run_tests.main(["amostra", "--", str(case)]) == 0, capfd.readouterr()
        assert time.monotonic() - started < 15


LANE_RUN = """
    import sys; sys.path.insert(0, sys.argv[1]); import run_tests as r
    from functools import partial
    r.WAITS_S = 0.3
    r.test_turn, r.scheduler.machine_turn = partial(r.test_turn, poll=0.1), partial(r.scheduler.machine_turn, poll=0.1)
    r.SUITES = {sys.argv[4]: (r.Step("pytest", sys.argv[2]),)}
    r.lane_of = lambda *a: (r.QUICK, True)
    r.expected_seconds = lambda *a: 5.0
    r.light_ram_mib = lambda *a: None
    r.machine_need = lambda *a: {"need": r.scheduler.Need(1, False, float(sys.argv[3]), 0.0, 5.0)}
    sys.exit(r.main([sys.argv[4], "--no-reuse"]))
"""


def test_a_run_that_finds_no_room_in_the_machine_gives_its_lane_to_the_next(tmp_path, monkeypatch):
    """47 s of test that needed 1.8 GB held the lane for 6 minutes, with one that fitted behind it (24/12/2026)."""
    own_root(tmp_path)
    ran = tmp_path / "ordem.txt"
    monkeypatch.setenv(run_tests.PYTHON_ENV, sys.executable)
    machine(monkeypatch, tmp_path, ramUsedMiB=11000)                    # the limit is 13175
    folder = Path(os.environ["CLIPFORGE_SCHEDULER_DIR"])
    folder.mkdir()
    (folder / "machine.json").write_text(json.dumps({"schema": "clipforge.machine-profile", "version": 1, "cpuSlots": 2}))

    def ask(name: str, ram: int) -> subprocess.Popen:
        case = script(tmp_path, f"test_{name}.py", f"def test_ok(): open({str(ran)!r}, 'a').write('{name} ')\n")
        return subprocess.Popen([sys.executable, "-c", textwrap.dedent(LANE_RUN), str(SCRIPTS), str(case), str(ram), name],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")

    queue = run_tests.lane_queue(run_tests.QUICK)
    with somebody_with_the_machine(1, 100):
        big = ask("grande", 4000)
        try:
            wait_for(lambda: run_tests.jq.read_running(queue), "a rodada grande com a faixa")
            small = ask("pequena", 100)
            said, _ = small.communicate(timeout=40)
            assert small.returncode == 0, said
            assert ran.read_text() == "pequena " and big.poll() is None
            machine(monkeypatch, tmp_path, ramUsedMiB=5000)             # room at last
            said, _ = big.communicate(timeout=40)
            assert big.returncode == 0 and ran.read_text() == "pequena grande ", said
            assert "vai para o próximo" in said
        finally:
            big.kill()


def test_a_run_past_the_time_of_its_lane_lets_the_next_in_and_goes_on(monkeypatch, capfd):
    monkeypatch.setattr(run_tests, "OVERRUNS_S", {run_tests.QUICK: 0.1})
    queue, said = run_tests.lane_queue(run_tests.QUICK), []

    @contextmanager
    def run(name):
        with run_tests.test_turn(name, True, run_tests.QUICK, poll=0.05) as ticket, \
                run_tests.lane_for_who_waits(ticket, run_tests.QUICK, name, poll=0.05) as machine_given:
            machine_given(True)
            yield ticket

    with run("demorada") as first:
        time.sleep(0.4)
        assert (queue / first).is_file()                                # nobody waits: it keeps the lane
        same, handle = run_tests.jq.enqueue(queue, "demorada")
        time.sleep(0.4)
        assert (queue / first).is_file()                                # the same request waits, to reuse this one
        run_tests.jq.release(queue, same, handle)
        with run("seguinte") as second:                                 # would wait for ever if the first kept the lane
            assert second != first
            other, handle = run_tests.jq.enqueue(queue, "terceira")
            time.sleep(0.4)
            assert (queue / second).is_file()                           # one at a time out of the lane
            run_tests.jq.release(queue, other, handle)
            monkeypatch.setenv(run_tests.HELD_ENV, first)               # what a test of the first run would start
            with run_tests.test_turn("filha", True, run_tests.QUICK) as inner:
                assert inner == first and inner.let_go is None
            monkeypatch.delenv(run_tests.HELD_ENV)
    assert capfd.readouterr().out.count("vai para o próximo") == 1
    assert not list((queue.parent / run_tests.OUT_OF_THE_LANE).iterdir())


def test_who_waits_for_the_machine_leaves_the_quick_lane_with_another_already_out(monkeypatch, capfd):
    """One run waited 33 minutes out of the lane, and the next two kept it 20 minutes each with short ones behind (24/12/2026)."""
    monkeypatch.setattr(run_tests, "WAITS_S", 0.05)
    lane, queue = run_tests.QUICK, run_tests.lane_queue(run_tests.QUICK)
    until = time.monotonic() + 5                                        # without a place out, the next would wait for ever

    @contextmanager
    def run(name):
        with run_tests.test_turn(name, True, lane, poll=0.02, leave=lambda: time.monotonic() > until) as ticket, \
                run_tests.lane_for_who_waits(ticket, lane, name, poll=0.02):
            yield ticket

    job = run_tests.scheduler.Job(run_tests.jq.parse_ticket(Path(f"{time.time_ns():020d}-{os.getpid()}-long-{time.time_ns():020d}-0.ticket")),
                                  {"state": "waiting", "waitReason": "RAM: faltam 0,5 GB"})
    monkeypatch.setattr(run_tests.scheduler, "live_jobs", lambda *_: [job])
    with run("primeira"), run("segunda"), run("terceira") as third:
        assert (queue / third).is_file()                                # nobody behind it: it keeps the lane
        run_tests.lane_status(lane)
    out = "".join(capfd.readouterr())
    assert out.count("vai para o próximo") == 2
    for said in ("cedeu a faixa, há 0 s", ": primeira — espera a máquina: RAM: faltam 0,5 GB", ": segunda — espera", "tem a vez, pid"):
        assert said in out


def test_the_general_lane_lets_a_second_run_in_and_never_a_third(monkeypatch):
    """Six whole suites waited one by one with half of the memory free (24/12/2026). What fits is for the scheduler."""
    lane, queue = run_tests.GENERAL, run_tests.lane_queue(run_tests.GENERAL)

    @contextmanager
    def run(name):
        with run_tests.test_turn(name, False, lane, poll=0.05) as ticket, \
                run_tests.lane_for_who_waits(ticket, lane, name, poll=0.05) as machine_given:
            yield ticket, machine_given

    with run("primeira") as (first, given):
        other, handle = run_tests.jq.enqueue(queue, "segunda")
        time.sleep(0.3)
        assert (queue / first).is_file()                                # it has no place in the machine yet
        run_tests.jq.release(queue, other, handle)
        given(True)
        with run("segunda") as (second, given_too):
            given_too(True)
            other, handle = run_tests.jq.enqueue(queue, "terceira")
            time.sleep(0.3)
            assert (queue / second).is_file() and not (queue / first).exists()
            run_tests.jq.release(queue, other, handle)


def test_two_runs_of_one_lane_never_write_in_the_same_folder(monkeypatch):
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: True)     # not what this checkout has compiled
    quick, second = run_tests.QUICK, f"{run_tests.QUICK}-2"
    with run_tests.output_folder("api", quick) as api, run_tests.output_folder("core", quick) as core, \
            run_tests.output_folder("vertical-ad", quick) as ad:
        assert (api, core, ad) == (quick, second, quick)                # the .NET suites build the same projects
    with run_tests.output_folder("core", quick) as core:
        assert core == quick
    entered = threading.Event()

    def golden():
        with run_tests.output_folder("animation-golden", quick, poll=0.02):
            entered.set()
    with run_tests.output_folder("animation-golden", quick):            # a program that writes where it wants: alone
        (other := threading.Thread(target=golden)).start()
        assert not entered.wait(0.2)
    other.join(5)
    assert entered.is_set()


def test_every_suite_has_a_first_guess_of_its_time():
    assert set(run_tests.SUITE_SECONDS) == set(run_tests.SUITES)


def test_a_long_run_is_passed_a_limited_number_of_times(monkeypatch):
    """The short runs of a lane go first, but the queue goes back to arrival order after the cap."""
    queue = run_tests.lane_queue(run_tests.QUICK)
    jq = run_tests.jq
    # one second older: the Windows clock moves in ticks, and two tickets of the same tick are not «older»
    name, handle = jq.enqueue(queue, "longa", priority=jq.LONG, seniority_ns=time.time_ns() - 10**9)
    try:
        for turn in range(jq.MAX_SHORT_BYPASS):
            with run_tests.test_turn(f"curta {turn}", True, run_tests.QUICK, poll=0.01):
                pass
        late = jq.parse_ticket(queue / f"{time.time_ns():020d}-1-short-{time.time_ns():020d}-0.ticket")
        assert [t.name for t in jq.ahead_of(late, jq.live_tickets(queue), jq.shorts_first(queue))] == [name]
    finally:
        jq.release(queue, name, handle)


def test_the_run_with_priority_passes_the_short_ones_and_the_long_one_keeps_its_turn():
    queue, jq, second = run_tests.lane_queue(run_tests.QUICK), run_tests.jq, 10**9
    now = time.time_ns()
    assert run_tests.first_place(queue) is None                         # nobody waits
    seats = [jq.enqueue(queue, name, priority=kind, seniority_ns=now - age * second)
             for name, kind, age in (("curta", jq.SHORT, 5), ("longa", jq.LONG, 9), ("outra curta", jq.SHORT, 3))]
    try:
        mine = jq.enqueue(queue, "minha", priority=jq.SHORT, seniority_ns=run_tests.first_place(queue))
        seats.append(mine)
        ticket, live = jq.parse_ticket(queue / mine[0]), jq.live_tickets(queue)
        assert jq.ahead_of(ticket, live, True) == []
        assert [t.name for t in jq.ahead_of(ticket, live, False)] == [seats[1][0]]      # after three passes: the long one
        seats.append(jq.enqueue(queue, "curta de antes da longa", priority=jq.SHORT, seniority_ns=now - 20 * second))
        assert run_tests.first_place(queue) == now - 9 * second + 1     # still behind the long one
    finally:
        for name, handle in seats:
            jq.release(queue, name, handle)


def test_each_lane_compiles_dotnet_into_its_own_folder():
    step = run_tests.SUITES["core"][0]
    output = lambda lane, *args: (lambda cmd: cmd[cmd.index("--artifacts-path") + 1])(
        run_tests.command_for(step, list(args), None, lane=lane))
    assert output(run_tests.QUICK) != output(run_tests.GENERAL)
    assert Path(output(run_tests.QUICK)).is_relative_to(run_tests.ROOT)       # tests find the root above the DLL
    assert output(run_tests.QUICK, "--artifacts-path", "minha") == "minha"
    assert "artifacts" in run_tests.GENERATED


def test_a_build_waits_for_who_reads_its_folder_and_readers_do_not_wait_for_each_other(monkeypatch):
    build, read = run_tests.SUITES["animation"][0], run_tests.SUITES["library"][0]
    waited = []

    class Waited(Exception):
        pass

    def sleep(seconds):
        waited.append(seconds)
        raise Waited

    monkeypatch.setattr(run_tests.time, "sleep", sleep)
    with run_tests.shared_output("library", read), run_tests.shared_output("animation-e2e", run_tests.SUITES["animation-e2e"][1]):
        with run_tests.shared_output("frontend", run_tests.SUITES["frontend"][1]), \
                run_tests.shared_output("scripts", run_tests.SUITES["scripts"][0]):
            assert not waited
        with pytest.raises(Waited):
            with run_tests.shared_output("animation", build):
                pytest.fail("recompilou o que a biblioteca está lendo")
    with run_tests.shared_output("animation", build):
        assert len(waited) == 1


# --------------------------------------------------------------------------- the process tree

@windows
def test_the_children_run_below_normal_priority(tmp_path):
    out = tmp_path / "priority"
    code = script(tmp_path, "prio.py", """
        import ctypes, sys
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.GetPriorityClass.argtypes = [ctypes.c_void_p]
        open(sys.argv[1], "w").write(str(k.GetPriorityClass(k.GetCurrentProcess())))
    """)
    assert run_tests.run_process([sys.executable, str(code), str(out)], tmp_path, run_tests.child_env(),
                                 0, run_tests.Peaks()) == 0
    assert int(out.read_text()) == subprocess.BELOW_NORMAL_PRIORITY_CLASS


@windows
def test_what_a_step_leaves_behind_is_killed(tmp_path, capsys):
    pids = tmp_path / "pids"
    cmd = [sys.executable, str(script(tmp_path, "spawn.py", SPAWNER)), str(pids), "0"]
    peaks = run_tests.Peaks()
    assert run_tests.run_process(cmd, tmp_path, run_tests.child_env(), 0, peaks) == 0
    child, grandchild = pids_from(pids)
    wait_for(lambda: not alive(grandchild), "o neto morrer")
    assert "deixou para trás" in capsys.readouterr().out
    assert peaks.total_processes >= 2 and peaks.commit_mib > 0


RUNNER = """
    import sys
    sys.path.insert(0, sys.argv[1])
    import signal
    import run_tests
    from pathlib import Path
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    try:
        run_tests.run_process([sys.executable, sys.argv[2], sys.argv[3], "120"], Path(sys.argv[4]),
                              run_tests.child_env(), 0, run_tests.Peaks())
    except KeyboardInterrupt:
        sys.exit(130)
"""


@windows
@pytest.mark.parametrize("how", ["death", "ctrl-break"])
def test_the_whole_tree_dies_with_the_runner(tmp_path, how):
    """Ctrl+C (sent here as Ctrl+Break, the only console event one process can aim at another) and a
    runner killed from outside both take the grandchildren with them."""
    pids = tmp_path / "pids"
    runner = subprocess.Popen(
        [sys.executable, str(script(tmp_path, "runner.py", RUNNER)), str(SCRIPTS),
         str(script(tmp_path, "spawn.py", SPAWNER)), str(pids), str(tmp_path)],
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        child, grandchild = pids_from(pids)
        assert alive(child) and alive(grandchild)
        if how == "death":
            runner.kill()
        else:
            runner.send_signal(signal.CTRL_BREAK_EVENT)
        runner.wait(timeout=30)
        wait_for(lambda: not alive(child) and not alive(grandchild), "a árvore morrer")
    finally:
        if runner.poll() is None:
            runner.kill()


@windows
def test_the_ram_ceiling_refuses_the_allocation_and_says_so(tmp_path, capsys):
    code = script(tmp_path, "hog.py", """
        try:
            data = bytearray(600 * 1024 * 1024)
        except MemoryError:
            raise SystemExit(3)
    """)
    peaks = run_tests.Peaks()
    assert run_tests.run_process([sys.executable, str(code)], tmp_path, run_tests.child_env(), 300, peaks) == 3
    assert "teto de RAM de 300 MiB" in capsys.readouterr().out
    assert peaks.commit_mib <= 300


def test_the_runner_runs_a_suite_end_to_end_and_measures_it(tmp_path, monkeypatch, capfd):
    own_root(tmp_path)
    case = script(tmp_path, "test_sample.py", """
        import os
        def test_env():
            assert os.environ["PYTHONUTF8"] == "1" and os.environ["CLIPFORGE_TEST_LOCK_HELD"]
    """)
    monkeypatch.setitem(run_tests.SUITES, "amostra", (run_tests.Step("pytest", str(case)),))
    monkeypatch.setenv(run_tests.PYTHON_ENV, sys.executable)
    report = tmp_path / "medida"
    assert run_tests.main(["amostra", "--measure", "--report", str(report)]) == 0
    out = capfd.readouterr().out
    assert "amostra: ok" in out and "teste(s)" in out
    assert (report / "amostra.json").is_file() and (report / "amostra-0.xml").is_file()


# --- two levels: --changed and --full -----------------------------------------------------------

@pytest.mark.parametrize("files, expected", [
    (["backend/src/ClipForge.Core/Editing/X.cs"], {"core": [], "api": []}),
    (["animation/render/lib/a.mjs"], {"animation-render": []}),
    (["animation/src/a.ts"], {"animation": [], "animation-render": [], "frontend": []}),
    (["animation/scripts/new-template.ts"], {"animation": []}),
    (["verticalad/scripts/comum/media_cache.py"], {"scripts": [], "vertical-ad": [], "worker": ["test_person_matting.py"], "scene3d": run_tests.AD_USERS_SCENE3D}),
    (["animation/fixtures/x.json"], {"core": ["--filter", "FullyQualifiedName~Animation"], "animation": []}),
    (["scripts/check_skills.py"], {"scripts": []}),
    (["docs/index.html", "skills/clipforge-vertical-ad/SKILL.md"], {"scripts": []}),
    # a contract shared by Python and C# runs on both sides
    (["scheduler/job-resources.json"],
     {"scripts": [], "scheduler": [], "vertical-ad": run_tests.SCHEDULER_USERS_AD, "animation-benchmarks": [], "scene3d": ["test_render.py"],
      "worker": ["test_person_matting.py"], "api": run_tests.SCHEDULER_FILTER}),
    (["backend/src/ClipForge.Api/Services/Scheduling/JobResourceTable.cs"],
     {"scheduler": run_tests.SCHEDULER_TESTS, "api": []}),
    (["backend/tests/ClipForge.Api.Tests/JobMemoryTests.cs"], {"scheduler": run_tests.SCHEDULER_TESTS, "api": [], "scripts": ["test_map_reads.py"]}),
    # what a test of another module reads
    (["backend/tests/ClipForge.Core.Tests/Fixtures/word-box.json"], {"core": [], "frontend": ["tests/sequenceWordBox.test.ts"]}),
    (["animation/src/lint/motion.ts"], {"animation": [], "animation-render": [], "frontend": [], "scene3d": ["test_flash.py"]}),
    (["library/index.py"], {"library": [], "vertical-ad": ["test_sfx_file.py"]}),
    # the vertical ad runs the subject that changed and the ones that import it
    (["verticalad/scripts/trilha/music.py"], {"scripts": [], "vertical-ad": ["trilha", "material", "montagem"], "motion-composer": []}),
    (["verticalad/tests/material/test_sync.py"], {"scripts": [], "vertical-ad": ["material", "comum", "legenda", "montagem", "revisao"]}),
    (["canais/lotus.md"], {"scripts": []}),
    (["skills/clipforge-story-animation/SKILL.md"], {"scripts": [], "pixelstudio": ["test_organizacao.py"]}),
    (["pixelstudio/README.md"], {"pixelstudio": ["test_organizacao.py"]}),
    (["pixelstudio/historias/shiva-plantao/video.py"], {"pixelstudio": ["test_historias.py"]}),
    (["pixelstudio/historias/shiva-plantao/LEIA.md"], {"pixelstudio": ["test_historias.py", "test_organizacao.py"]}),
    (["skills/clipforge-publication-packager/fixtures/a.json"],
     {"scripts": [], "api": ["--filter", "FullyQualifiedName~PublicationArchiveTests"]}),
    (["backend/tools/ClipForge.Color/ColorTables.cs"], {"core": ["--filter", "FullyQualifiedName~ColorProgram"], "vertical-ad": ["test_ad_color.py"]}),
    (["backend/src/ClipForge.Core/Color/Grading.cs"], {"core": [], "api": [], "vertical-ad": ["test_ad_color.py"]}),
    (["backend/src/ClipForge.Api/Services/Editing/Color/GradeGraph.cs"], {"api": [], "vertical-ad": ["test_ad_color.py"]}),
    (["backend/tests/ClipForge.Api.Tests/Fixtures/color-filter.json"], {"api": [], "vertical-ad": ["test_ad_color.py"]}),
    (["backend/tests/ClipForge.Core.Tests/Fixtures/color-curves.json"], {"core": [], "frontend": ["tests/sequenceColor.test.ts"]}),
    (["backend/src/ClipForge.Api/Services/Editing/Color/SequencePerson.cs"], {"api": [], "worker": ["test_person_matting.py"]}),
    (["backend/src/ClipForge.Api/ClipForge.Api.csproj"], {"api": [], "worker": ["test_person_matting.py"]}),
    (["backend/src/ClipForge.Core/Animation/AnimationLint.cs"], {"core": [], "api": [], "animation": ["tests/f5-close.test.ts"]}),
    (["backend/tests/ClipForge.Core.Tests/Fixtures/source-framing.json"], {"core": [], "frontend": ["tests/sequenceFraming.test.ts"]}),
    # the voice benchmark imports the narration
    (["worker/narration/narrate.py"], {"worker": [], "animation-benchmarks": []}),
    (["worker/reframing/detect.py"], {"worker": [], "animation-benchmarks": [], "api": ["--filter", "FullyQualifiedName~SequenceReframing"]}),
    # the room opens build.py in two files only, and the plan of the person in all of them
    (["verticalad/scripts/montagem/build.py"], {"scripts": [], "vertical-ad": [], "scene3d": ["test_boards.py", "test_fit.py"]}),
    (["verticalad/scripts/montagem/layer_plan.py"], {"scripts": [], "vertical-ad": [], "scene3d": run_tests.AD_USERS_SCENE3D}),
    (["verticalad/scripts/montagem/scene_move.py"], {"scripts": [], "vertical-ad": [], "scene3d": run_tests.AD_USERS_SCENE3D}),
    (["verticalad/covers/cover.js"], {"scripts": [], "vertical-ad": ["recorte"]}),
    (["verticalad/renderer/frames.js"], {"scripts": [], "vertical-ad": []}),
    (["skills/clipforge-vertical-ad/brands/pixel/brand.json"],
     {"scripts": [], "library": [], "vertical-ad": [], "scene3d": ["test_registry.py"], "motion-composer": []}),
    (["animation/src/brand/lotus.guide.ts"], {"animation": [], "animation-render": [], "frontend": [], "library": [], "motion-composer": []}),
    (["library/brand_copies.py"], {"library": [], "motion-composer": []}),
    ([f"skills/clipforge-{'motion-composer'}/scripts/motion_base.py"],     # in parts: naming it is not using it (check_skills.py)
     {"scripts": [], "library": [], "motion-composer": []}),
    (["pixelstudio/estudio.py"], {"pixelstudio": [], "library": []}),
    (["pixelstudio/comandos/imagens.py"], {"pixelstudio": [], "library": []}),
    (["animation/scripts/lib/preview-plan.ts"], {"animation": [], "library": []}),
    (["animation/scripts/preview.ts"], {"animation": [], "library": []}),
    (["skills/clipforge-clip-producer/tests/test_produce_clips.py"], {"scripts": [], "clip-producer": []}),
    (["verticalad/README.md"], {"scripts": []}),
    # the shared video formats: only the tests that compare the copies, never a whole suite
    (["formats/formats.json"], run_tests.FORMAT_PARITY),
    (["formats/__init__.py"], {"scripts": ["test_formats.py"], "pixelstudio": ["test_formato.py"], "animation-composer": ["test_composer.py"]}),
    (["formats/formats.json", "pixelstudio/motor/motor.py"], {**run_tests.FORMAT_PARITY, "pixelstudio": []}),
    (["README.md"], {}),
])
def test_changed_files_choose_their_suites(files, expected):
    plan, unmapped = run_tests.plan_changed(files)
    assert plan == expected
    assert unmapped == (files if not expected else [])


def test_every_versioned_file_has_a_rule_or_is_on_the_list_of_what_nothing_tests():
    # the new ones too: whoever creates a file finds out before the commit
    files = run_tests.git_lines(run_tests.ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    _, unmapped = run_tests.plan_changed(files)
    lost = [f for f in unmapped if not run_tests.NO_SUITE.match(f)]
    assert not lost, f"dê uma regra em CHANGE_RULES, no scripts/suite_map.py (ou NO_SUITE, se for só texto) a: {lost[:10]}"
    # and the focused side of every rule points at a test that is there
    for _, suites in run_tests.CHANGE_RULES:
        for suite, args in suites.items():
            assert not run_tests.missing_paths({suite: args or []}), suite
            for name in "|".join(args[1:]).split("|") if args and args[0] == "--filter" else []:
                word = name.partition("~")[2]
                tests = [f for f in files if f.startswith("backend/tests/") and word in Path(f).stem]
                assert tests, f"nenhum arquivo de teste de .NET lembra {word}"


@pytest.mark.parametrize("name, free", [
    ("clipforge-animation-package_meu-video_rev2_pt-BR.json", True), ("clipforge-animation-package.json", False), ("outro.json", False),
    ("animation/clipforge-animation-package_a_rev1_en.json", False)])
def test_only_the_exported_packages_at_the_root_need_no_suite(name, free):
    assert bool(run_tests.NO_SUITE.match(name)) is free


def test_two_contract_filters_of_one_project_are_joined():
    plan, _ = run_tests.plan_changed(["animation/fixtures/a.json", "verticalad/scripts/comum/adlib.py"])
    assert plan["core"] == ["--filter", "FullyQualifiedName~Animation|FullyQualifiedName~VerticalAdEdit"]


def test_the_quick_level_leaves_the_render_tests_out_of_both_runners():
    pytest_step, dotnet_step = run_tests.SUITES["scripts"][0], run_tests.SUITES["api"][0]
    assert run_tests.quick_args(pytest_step, ["a.py"]) == ["a.py", "-m", "not render"]
    assert run_tests.quick_args(dotnet_step, []) == ["--filter", "Category!=Render"]
    assert run_tests.quick_args(dotnet_step, ["--filter", "A|B"]) == ["--filter", "(A|B)&Category!=Render"]


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True,
                   capture_output=True)


def test_the_contract_runs_every_class_that_reads_its_fixtures():
    tests = Path(run_tests.__file__).parents[1] / "backend" / "tests" / "ClipForge.Api.Tests"
    readers = {path.stem for path in tests.glob("*.cs") if "SchedulerRepository.Fixtures" in path.read_text(encoding="utf-8")}
    named = [part.removeprefix("FullyQualifiedName~") for part in run_tests.SCHEDULER_FILTER[1].split("|")]
    assert "JobMemoryTests" in readers and all(any(name in reader for name in named) for reader in readers)
    folder = Path(run_tests.scheduler.__file__).parent / "tests"
    assert {path.name for path in folder.glob("test_*.py") if '/ "fixtures" / "scheduler"' in path.read_text(encoding="utf-8")} \
        <= set(run_tests.SCHEDULER_TESTS)


def test_changed_reads_git_status_and_falls_back_to_the_branch(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    (repo / "a.py").write_text("1\n", encoding="utf-8")
    (repo / "b.py").write_text("1\n" * 20, encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "x")
    git(repo, "checkout", "-b", "work")
    (repo / "a.py").write_text("2\n", encoding="utf-8")
    git(repo, "mv", "b.py", "c.py")
    (repo / "pasta nova").mkdir()
    (repo / "pasta nova" / "d.py").write_text("x", encoding="utf-8")
    files, origin = run_tests.changed_files(None, repo)
    assert files == ["a.py", "b.py", "c.py", "pasta nova/d.py"] and origin == "arquivos não commitados"
    git(repo, "add", ".")
    git(repo, "commit", "-m", "y")
    files, origin = run_tests.changed_files(None, repo)
    assert files == ["a.py", "c.py", "pasta nova/d.py"] and "desde o main" in origin


def test_a_folder_means_what_changed_inside_it_and_a_wrong_path_is_refused(tmp_path):
    repo = tmp_path / "repo"
    (repo / "a" / "b").mkdir(parents=True)
    git(repo, "init", "-b", "main")
    for name in ("a/x.py", "a/b/y.py", "ab.py"):
        (repo / name).write_text("1", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "x")
    git(repo, "checkout", "-b", "work")
    with pytest.raises(run_tests.UsageError, match="nada mudou em a"):
        run_tests.named_files(["a"], repo)
    (repo / "a" / "b" / "y.py").write_text("2", encoding="utf-8")
    (repo / "ab.py").unlink()
    git(repo, "commit", "-am", "y")
    assert run_tests.named_files(["a"], repo) == ["a/b/y.py"]               # from the commits of the branch
    (repo / "a" / "novo.py").write_text("x", encoding="utf-8")
    assert run_tests.named_files(["a/", str(repo / "a" / "x.py")], repo) == ["a/novo.py", "a/x.py"]
    assert run_tests.named_files(["ab.py"], repo) == ["ab.py"]              # deleted, and git knows it
    git(repo, "checkout", "main")
    git(repo, "merge", "work")
    git(repo, "mv", "a/b", "a/c")
    git(repo, "commit", "-m", "z")                                          # now main has it all: no difference left
    assert run_tests.named_files(["ab.py", "a/b/y.py"], repo) == ["ab.py", "a/b/y.py"]
    git(repo, "mv", "a/c", "d")
    assert run_tests.named_files(["a/c"], repo) == ["a/c/y.py"]             # a folder that was moved, not committed
    for wrong in ("a/nada.py", "../fora.py"):
        with pytest.raises(run_tests.UsageError):
            run_tests.named_files([wrong], repo)


def test_a_file_no_rule_knows_is_not_an_ok(sample, monkeypatch, capfd):
    own_rules(monkeypatch, (r"mudou/", {"amostra": None}))
    monkeypatch.setattr(run_tests, "named_files", lambda paths: paths)
    monkeypatch.setattr(run_tests, "uncommitted", lambda: ["mudou/a.py", "de/outro.py"])
    assert run_tests.main(["--changed", "README.md"]) == 0
    assert "nada a testar: README.md" in capfd.readouterr().out
    assert run_tests.main(["--changed", "pasta/nova.py"]) == run_tests.NO_RULE and sample.runs() == 0
    assert run_tests.main(["--changed", "mudou/a.py", "pasta/nova.py"]) == run_tests.NO_RULE and sample.runs() == 1
    out = capfd.readouterr().out
    assert "NADA testou pasta/nova.py" in out.splitlines()[-1] and "de/outro.py" not in out
    sample.fail.touch()
    assert run_tests.main(["--changed", "mudou/a.py", "--no-reuse"]) == 1
    assert "fora dos caminhos que você passou" in (out := capfd.readouterr().out) and "de/outro.py" in out


def test_a_filter_that_finds_nothing_is_not_an_ok(monkeypatch, capfd):
    trx = '<TestRun><Results>{}</Results></TestRun>'
    found = {"core": 0, "api": 0}

    def run_process(cmd, *args, **kwargs):
        suite = "core" if "Core.Tests" in cmd[2] else "api"
        folder = Path(cmd[cmd.index("--results-directory") + 1])
        name = next(a for a in cmd if a.startswith("trx;")).partition("=")[2]
        (folder / name).write_text(trx.format('<UnitTestResult testName="x"/>' * found[suite]), encoding="utf-8")
        return 0

    monkeypatch.setattr(run_tests, "compiles", lambda *a: False)            # no build ahead of the queue
    monkeypatch.setattr(run_tests, "run_process", run_process)
    ask = ["core", "api", "--no-reuse", "--", "--filter", "FullyQualifiedName~X"]
    assert run_tests.main(ask) == run_tests.NO_TEST_FOUND
    assert "nenhum teste rodou" in capfd.readouterr().out
    found["api"] = 2                                        # one of the two suites is enough, and the other is named
    assert run_tests.main(ask) == 0
    assert "core: o filtro não achou NENHUM teste" in capfd.readouterr().out


@pytest.fixture
def node_suite(tmp_path, monkeypatch):
    """A repository of its own with a node suite and a pytest one."""
    for name in ("web/tests/captions.test.ts", "web/tests/caption-look.test.ts", "web/tests/sub/time.test.ts", "web/tests/helpers/tool.ts",
                 "py/tests/test_fit.py", "py/tests/shapes/test_round.py", "captions/other.txt", "shapes/other.txt"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("test('one thing', () => {});\n" if name.endswith(".ts") else "def test_one_thing(): pass\n", encoding="utf-8")
    monkeypatch.setattr(run_tests, "SUITES", {"web": (run_tests.Step("node", "tests/**/*.test.ts", "web"),),
                                              "py": (run_tests.Step("pytest", "py/tests"),),
                                              "both": (run_tests.Step("pytest", "py/tests"), run_tests.Step("node", "tests/captions.test.ts", "web")),
                                              "quadros": (run_tests.Step("script", "run.ts", "web"),)})
    return lambda suite, *args: run_tests.short_names(suite, list(args), tmp_path)[0]


def test_a_short_name_becomes_the_one_file_it_names(node_suite):
    # a folder of the repository with the same name and no test of the suite inside does not count
    assert node_suite("web", "captions", "-x") == ["web/tests/captions.test.ts", "-x"]
    assert node_suite("web", "Time", "tests/captions.test.ts") == ["web/tests/sub/time.test.ts", "tests/captions.test.ts"]
    assert node_suite("web", "look") == node_suite("web", "tests/caption-l*") == ["web/tests/caption-look.test.ts"]
    assert node_suite("web", "tests/sub") == ["web/tests/sub/time.test.ts"]                         # node does not open a folder
    assert node_suite("py", "fit::test_one_thing", "-k", "nada") == ["py/tests/test_fit.py::test_one_thing", "-k", "nada"]
    assert node_suite("py", "shapes") == ["py/tests/shapes"]


@pytest.mark.parametrize("suite, args, says", [
    ("web", ["captions.test.ts", "legendas"], "«legendas» não é nenhum arquivo de teste de web"),
    ("web", ["captoins"], "Parecidos: web/tests/captions.test.ts"),
    ("web", ["caption"], "serve para 2 arquivos"),
    ("web", ["zz*.test.ts"], "não é nenhum arquivo"),
    ("web", ["tests/helpers/tool.ts"], "não é um arquivo de teste"),
    ("web", ["captions.test.ts::one"], "--test-name-pattern=one"),
    ("quadros", ["story"], "--suite"),
])
def test_a_name_of_no_test_file_is_refused(node_suite, suite, args, says):
    with pytest.raises(run_tests.UsageError, match=re.escape(says)):
        node_suite(suite, *args)


def test_each_tool_of_a_suite_gets_only_its_own_files(node_suite, monkeypatch):
    pytest_step, node_step = run_tests.SUITES["both"]
    assert [run_tests.meant_for(step, ["test_fit.py", "-q"]) for step in (pytest_step, node_step)] == [True, False]
    assert [run_tests.meant_for(step, ["captions.test.ts"]) for step in (pytest_step, node_step)] == [False, True]
    assert run_tests.meant_for(pytest_step, ["-q"]) and run_tests.meant_for(node_step, ["-q"])


def test_every_spelling_of_a_filter_is_the_same_filter():
    assert run_tests.one_spelling(["--filter=A=b", "-q", "--test-name-pattern", "x y"]) == ["--filter", "A=b", "-q", "--test-name-pattern=x y"]
    with pytest.raises(run_tests.UsageError, match="sem valor"):
        run_tests.one_spelling(["--test-name-pattern"])


def test_what_ran_is_counted_without_the_skipped_and_the_empty_files(tmp_path):
    lines = tmp_path / "times.jsonl"
    node, py = run_tests.Step("node", "x"), run_tests.Step("pytest", "x")
    assert run_tests.focused_count(node, lines) is None
    write = lambda *events: lines.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
    empty = {"file": "C:\\a\\tests\\b.test.ts", "path": ["tests\\b.test.ts"], "seconds": 0.1}
    write(empty)
    assert run_tests.focused_count(node, lines) == (0, 0)
    write(empty, {**empty, "path": ["grupo", "um"]}, {**empty, "path": ["dois"], "skipped": True})
    assert run_tests.focused_count(node, lines) == (1, 1)
    write({"collected": ["a"]}, {"ended": "a", "seconds": 0}, {"ended": "b", "seconds": 0, "skipped": True})
    assert run_tests.focused_count(py, lines) == (1, 1)


@pytest.mark.parametrize("events, code", [([], 5), ([{"ended": "a", "seconds": 0, "skipped": True}], 5), ([{"ended": "a", "seconds": 0}], 0)])
def test_a_focused_run_where_nothing_ran_is_not_an_ok_nor_reused(sample, monkeypatch, capfd, events, code):
    def run_process(cmd, cwd, env, *args):
        Path(env[run_tests.suite_parts.RECORD_ENV]).write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
        return 0

    monkeypatch.setattr(run_tests, "run_process", run_process)
    assert run_tests.main(["amostra", "--", "-q"]) == code
    out = capfd.readouterr().out
    assert ("NADA RODOU" in out and "NENHUM teste rodou" in out) == bool(code)
    assert run_tests.main(["amostra", "--", "-q"]) == code
    assert ("REAPROVEITADO" in capfd.readouterr().out) == (not code)


def test_a_filter_that_finds_nothing_suggests_names():
    step = run_tests.SUITES["scripts"][0]
    asked = ["test_run_tests.py", "-k", "every_spelling_of_the_filter"]
    assert "test_every_spelling_of_a_filter_is_the_same_filter" in run_tests.alike_tests("scripts", step, asked)


def test_the_contract_filters_of_the_quick_level_still_name_something():
    """`--changed` runs them beside whole suites, so one that finds nothing would not be seen there."""
    backend = "".join(path.read_text(encoding="utf-8-sig") for path in (run_tests.ROOT / "backend" / "tests").glob("*/**/*.cs"))
    for _, suites in run_tests.CHANGE_RULES:
        for suite, args in suites.items():
            if args and args[0] == "--filter":
                assert all(re.search(rf"\b(?:class|namespace|void|Task) \w*{word}", backend) for word in re.findall(r"~(\w+)", args[1])), args
            elif args:
                files = run_tests.suite_files(suite)
                for name, _, test in (arg.partition("::") for arg in args):
                    found = [file for file in files if f"/{name}" in f"/{file}"]
                    assert found and (not test or f"def {test}(" in (run_tests.ROOT / found[0]).read_text(encoding="utf-8")), (suite, args)


def test_changed_and_full_do_not_mix_with_other_selections():
    assert run_tests.main(["--changed", "--full"]) == 2
    assert run_tests.main(["--full", "scripts"]) == 2
    assert run_tests.main(["--changed", "--", "-k", "x"]) == 2
    assert run_tests.main(["scripts", "--base", "main"]) == 2


def test_the_quick_run_says_how_many_render_tests_it_left_out(tmp_path, monkeypatch, capfd):
    own_root(tmp_path)
    case = script(tmp_path, "test_sample.py", """
        import pytest
        def test_fast():
            pass
        @pytest.mark.render
        def test_slow():
            raise AssertionError("um teste de render rodou na validação rápida")
    """)
    monkeypatch.setattr(run_tests, "SUITES", {"amostra": (run_tests.Step("pytest", str(case)),),
                                              "outra": (run_tests.Step("pytest", str(case)),)})
    own_rules(monkeypatch, (r"mudou/", {"amostra": None}))
    monkeypatch.setattr(run_tests, "named_files", lambda paths: paths)
    monkeypatch.setenv(run_tests.PYTHON_ENV, sys.executable)
    assert run_tests.main(["--changed", "mudou/a.py"]) == 0
    out = capfd.readouterr().out
    assert "1 passed, 1 deselected" in out and "1 teste(s) do pytest" in out
    assert "validação RÁPIDA" in out and "não rodaram: outra" in out


def test_a_run_holds_the_machine_and_hands_its_ticket_to_the_tests(tmp_path, monkeypatch, capfd):
    own_root(tmp_path)
    case = script(tmp_path, "test_sample.py", """
        import os, json
        from pathlib import Path
        def test_inside_the_machine_turn():
            queue = Path(os.environ["CLIPFORGE_SCHEDULER_DIR"]) / "queue"
            ticket = os.environ["CLIPFORGE_SCHEDULER_HELD"]
            info = json.loads((queue / (ticket[:-len(".ticket")] + ".job.json")).read_text(encoding="utf-8"))
            assert info["kind"] == "test-suite" and info["state"] == "running"
    """)
    monkeypatch.setattr(run_tests, "SUITES", {"amostra": (run_tests.Step("pytest", str(case)),)})
    monkeypatch.setenv(run_tests.PYTHON_ENV, sys.executable)
    assert run_tests.main(["amostra"]) == 0, capfd.readouterr()
    assert not list((Path(os.environ["CLIPFORGE_SCHEDULER_DIR"]) / "queue").glob("*.ticket"))


def test_a_measured_run_does_not_wait_for_the_test_queue(tmp_path, monkeypatch):
    """scheduler.py --measure holds the machine: a run that holds the test queue may be waiting for it."""
    lock = Path(os.environ["CLIPFORGE_HEAVY_MEASURE_LOCK"])
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"owner": "scheduler-measure", "pid": os.getpid()}), encoding="utf-8")
    with run_tests.jq.fifo_turn(run_tests.lock_dir() / "queue", "outra execução", label="run_tests"):
        with run_tests.test_turn("medida", short=True, poll=0.01) as ticket:
            assert ticket == ""


def test_a_focused_run_that_renders_for_real_queues_as_long(tmp_path, monkeypatch):
    for name in list(os.environ):
        if run_tests.E2E_SWITCH.fullmatch(name):
            monkeypatch.delenv(name)
    tests = tmp_path / "scene3d" / "tests"
    tests.mkdir(parents=True)
    (tests / "test_e2e_room.py").write_text("def test_x(): pass\n", encoding="utf-8")
    (tests / "test_plate.py").write_text("@pytest.mark.render\ndef test_x(): pass\n", encoding="utf-8")
    (tests / "test_plan.py").write_text("def test_x(): pass\n", encoding="utf-8")
    (tests / "test_module.py").write_text("pytestmark = [pytest.mark.render]\ndef test_x(): pass\n", encoding="utf-8")
    (tests / "test_text.py").write_text("CODE = '''\n@pytest.mark.render\n'''\ndef test_x(): pass\n", encoding="utf-8")
    long_run = lambda suite, *args: run_tests.renders_for_real({suite: list(args)}, tmp_path)
    assert not long_run("scene3d", "test_plan.py", "-k", "x")
    assert long_run("scene3d", "test_plan.py", "scene3d/tests/test_e2e_room.py::test_x")
    assert long_run("scene3d", "tests/test_plate.py") and long_run("scene3d", "test_module.py")
    assert not long_run("scene3d", "test_text.py")              # the mark inside a string is not a mark
    assert long_run("api", "--filter", "FullyQualifiedName~AnimationLintEndToEnd")
    assert not long_run("api", "--filter", "Category!=Render&FullyQualifiedName~Scheduler")
    monkeypatch.setenv("CLIPFORGE_SCENE3D_E2E", "1")
    assert long_run("scene3d", "test_plan.py")


def test_an_option_in_the_wrong_place_is_understood_or_told_where_it_goes(capsys):
    def read(*argv):
        options, args = run_tests.read_options(list(argv))
        return options.suites, options.no_reuse, args
    assert read("scripts", "--", "test_x.py", "--no-reuse") == (["scripts"], True, ["test_x.py"])
    assert read("scripts", "--no-reuse", "--", "-k", "x") == (["scripts"], True, ["-k", "x"])
    assert read("--changed", "a.py", "--no-reuse", "b.py") == (["a.py", "b.py"], True, [])
    for argv, says in ((["scripts", "--", "test_x.py", "--ram-mib", "300"], "--ram-mib é uma opção do rodador e vai antes do «--»"),
                       (["scripts", "-k", "x"], "vai depois de «--»: run_tests.py SUITE -- -k"),
                       (["scripts", "test_x.py"], "vai depois de «--»: run_tests.py scripts -- test_x.py")):
        assert run_tests.main(argv) == 2
        assert says in capsys.readouterr().out


def test_the_last_line_tells_slow_from_broken(capsys):
    assert run_tests.how_it_ended(run_tests.TOO_SLOW) == "passou, mas acima do limite de tempo (código 7)"
    assert run_tests.how_it_ended(1) == "FALHOU (código 1)"
    run_tests.summarize({"core": 0, "api": 7, "scripts": 1}, {"core": [], "api": [], "scripts": []}, 0, False)
    assert "FALHARAM: scripts; passaram, mas acima do limite de tempo: api (core, api, scripts)" in capsys.readouterr().out


def test_a_focused_path_that_is_not_there_is_refused_before_the_queue(capsys, monkeypatch):
    monkeypatch.setattr(run_tests, "test_turn", lambda *a, **k: pytest.fail("entrou na fila"))
    assert run_tests.main(["scripts", "--", "nao_existe.py", "-k", "x"]) == 2
    assert "não existe: nao_existe.py" in capsys.readouterr().out
    # a file of the suite's tests folder, written without it, is found; an option's value is not a path
    assert run_tests.missing_paths({"scene3d": ["test_document.py::test_x", "-s", "-k", "a.py"]}) == []
    assert run_tests.missing_paths({"scene3d": ["-s", "nada.py"]}) == ["nada.py"]
    assert run_tests.missing_paths({"animation-benchmarks": ["test_corpus.py"], "api": ["--filter", "A.ts"]}) == []


def test_only_an_end_to_end_run_takes_the_whole_machine_and_the_wider_ceiling(monkeypatch):
    for switch in [k for k in os.environ if run_tests.E2E_SWITCH.fullmatch(k)]:
        monkeypatch.delenv(switch)
    monkeypatch.delenv(run_tests.RAM_ENV, raising=False)
    assert not run_tests.end_to_end({"vertical-ad": ["test_scene_mask.py"]})       # render tests, on the CPU
    assert run_tests.renders_for_real({"vertical-ad": ["test_scene_mask.py"]})
    assert run_tests.end_to_end({"api": ["--filter", "FullyQualifiedName~EndToEnd"]})
    assert run_tests.ram_ceiling(None) < run_tests.ram_ceiling(None, True) == run_tests.E2E_RAM_MIB
    assert run_tests.machine_need({"core": []}, True)["need"].whole
    monkeypatch.setenv("CLIPFORGE_SCENE3D_E2E", "1")
    assert run_tests.end_to_end({"scripts": []})


def test_a_render_suite_takes_the_whole_machine(monkeypatch):
    for switch in [k for k in os.environ if run_tests.E2E_SWITCH.fullmatch(k)]:
        monkeypatch.delenv(switch)
    assert all(run_tests.end_to_end({suite: []}) and run_tests.takes_heavy_lock({suite: []}) for suite in run_tests.GPU_SUITES)
    # drawn by software: one CPU slot and no lock, but never in the quick lane
    assert not run_tests.end_to_end({"animation-golden": []}) and not run_tests.takes_heavy_lock({"animation-golden": []})
    assert run_tests.renders_for_real({"animation-golden": []})
    assert not run_tests.takes_heavy_lock({"api": []})
    monkeypatch.setenv("CLIPFORGE_ANIMATION_E2E", "1")       # the lint end to end inside `api` takes the lock too
    assert run_tests.takes_heavy_lock({"api": []})


def test_the_browser_that_compares_its_own_frames_takes_the_card_and_one_slot():
    moved, whole = "test/integration/moved-layer/moved-layer.test.mjs", "test/integration/run.mjs"
    need = run_tests.machine_need({"animation-integration": [moved]}, True)["need"]
    assert (need.cpu_slots, need.gpu, need.whole) == (1, True, False)
    for args in ([], [whole], [moved, whole], ["--test-name-pattern=retomado"]):
        assert run_tests.machine_need({"animation-integration": args}, True)["need"].whole


def test_the_class_of_a_run_in_the_machine_queue(monkeypatch):
    focused = {"scripts": ["test_x.py"]}
    monkeypatch.setattr(run_tests, "only_a_guess", lambda plan, quick: True)
    assert run_tests.job_class(focused, 30.0, False, False) is None                 # nobody knows that it is short
    assert run_tests.job_class(focused, 30.0, False, True) == 4
    monkeypatch.setattr(run_tests, "only_a_guess", lambda plan, quick: False)
    assert run_tests.job_class(focused, 30.0, False, False) == 1
    assert run_tests.job_class(focused, 300.0, False, False) is None
    assert run_tests.job_class({"scripts": []}, 30.0, False, False) is None
    assert run_tests.job_class(focused, 30.0, True, False) is None                  # --changed is a delivery
    assert run_tests.job_class(focused, 30.0, False, True) == 4


def test_a_focused_run_declares_the_cpu_it_uses_not_the_whole_suite(no_switch, monkeypatch):
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: False)
    monkeypatch.setattr(run_tests, "may_render", lambda plan, *_: "Render" in str(plan))
    monkeypatch.setattr(run_tests, "renders_for_real", lambda plan, *_: "Render" in str(plan))
    row = run_tests.scheduler.resolve_need(run_tests.MACHINE_KIND, run_tests.scheduler.load_profile(), stage="api").cpu_percent
    cpu = lambda name: need["need"].cpu_percent if "need" in (need := run_tests.machine_need({"api": ["--filter", name]}, False)) else row
    keep = lambda name, used: run_tests.keep_seconds("api", ["--filter", name], False, 30, 0, 900, 800, cpu_percent=used)
    assert cpu("A") == row                                                      # nothing is known
    keep("Render", 40)
    assert cpu("A") == row and cpu("Render") == 50 and cpu("OtherRender") == row
    keep("B", 16)
    assert cpu("A") == cpu("B") == 20 and cpu("OtherRender") == row             # another render says nothing
    keep("A", 2)
    assert cpu("A") == run_tests.CPU_FLOOR
    keep("A", 90)
    assert cpu("A") == row                                                      # never more than the whole suite


def test_one_suite_declares_its_row_and_several_the_largest_peaks(monkeypatch):
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 900, "vramMiB": 90, "cpuPercent": 50,
           "stages": {"core": {"ramMiB": 400, "vramMiB": 0, "cpuPercent": 20},
                      "scripts": {"ramMiB": 200, "vramMiB": 5, "cpuPercent": 9}}}
    monkeypatch.setattr(run_tests.scheduler, "load_table", lambda: {run_tests.MACHINE_KIND: row})
    monkeypatch.delitem(run_tests.SPLITS, "scripts")                                  # the row is of one process

    def peaks(*suites):
        need = run_tests.machine_need({suite: [] for suite in suites}, False)["need"]
        return need.cpu_slots, need.gpu, need.ram_mib, need.vram_mib, need.cpu_percent

    assert run_tests.machine_need({"core": []}, False) == {}
    # a focused run declares what such runs have used here
    focused = {"core": ["--filter", "Name~X"]}
    assert run_tests.machine_need(focused, False) == {}
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: False)
    run_tests.keep_seconds("core", ["--filter", "Name~Y"], False, 9, 0, 500, 200)
    run_tests.keep_seconds("core", [], False, 9, 0, 5000, 350)                        # the whole suite says nothing about it
    assert run_tests.machine_need(focused, False) == {"declare": {"ramMiB": 220}}
    assert run_tests.machine_need({"core": []}, False) == {"declare": {"ramMiB": 385}}
    run_tests.keep_seconds("core", ["--filter", "Name~Z"], False, 9, 0, 500, 390)
    assert run_tests.machine_need(focused, False) == {"declare": {"ramMiB": 429}}     # above the row, when that is what it takes
    for _ in range(5):
        run_tests.keep_seconds("core", [], False, 9, 0, 5000, 5000)
    assert run_tests.machine_need({"core": []}, False) == {"declare": {"ramMiB": 600}}      # and never above 1.5 times it
    for _ in range(5):
        run_tests.keep_seconds("core", [], False, 9, 0, 500, 100)
    assert peaks("core", "scripts") == (1, False, 200, 5, 20)
    assert peaks("core", "api") == (1, False, 900, 90, 50)
    # --changed leaves the render tests out: it declares what it used the last time, and only then
    quick = lambda *suites: run_tests.machine_need({suite: [] for suite in suites}, False, quick=True)
    assert quick("scripts") == {}
    run_tests.keep_seconds("scripts", [], True, 9, 0, 500, 100)
    run_tests.keep_seconds("core", [], True, 9, 0, 500, 100)
    assert quick("scripts") == {"declare": {"ramMiB": 110}} and run_tests.machine_need({"scripts": []}, False) == {}
    assert quick("core") == {"declare": {"ramMiB": 110}} and quick("core", "scripts")["need"].ram_mib == 110
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: suite == "core")     # the compiler may take more than the tests
    assert quick("core") == {"declare": {"ramMiB": round(run_tests.DOTNET_BUILD_MIB["core"] * 1.1)}}
    assert quick("scripts", "animation")["need"].ram_mib == 900


def test_the_compiler_never_pushes_out_the_largest_of_the_last_five(monkeypatch):
    lane = {"compiles": False}
    monkeypatch.setattr(run_tests, "compiles", lambda suite, _: lane["compiles"])
    ask = ["--filter", "Name~X"]
    for used in (3900, 2000, 2000, 2000, 2000):
        run_tests.keep_peak("api", ask, False, used, whole=True)
    declared = lambda: run_tests.job_memory.reservation(4000, run_tests.declared_peaks("api", ask, False), repeats=True)
    assert declared() == 4290
    lane["compiles"] = True
    assert declared() == 4290
    monkeypatch.setitem(run_tests.DOTNET_BUILD_MIB, "api", 4500)            # and when it is the larger, it is what counts
    assert declared() == 4950


def test_focused_suites_together_declare_the_largest_of_what_each_would_alone(no_switch, monkeypatch):
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 4000, "vramMiB": 90, "cpuPercent": 50,
           "stages": {"core": {"ramMiB": 400, "vramMiB": 5, "cpuPercent": 20}, "worker": {"ramMiB": 300, "vramMiB": 7, "cpuPercent": 30},
                      "pixelstudio": {"ramMiB": 3000, "vramMiB": 0, "cpuPercent": 9}}}
    monkeypatch.setattr(run_tests.scheduler, "load_table", lambda: {run_tests.MACHINE_KIND: row})
    monkeypatch.delitem(run_tests.SPLITS, "pixelstudio")                        # the row is of one process
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: False)
    monkeypatch.setattr(run_tests, "may_render", lambda plan, *_: "Render" in str(plan))
    monkeypatch.setattr(run_tests, "renders_for_real", lambda plan, *_: "Render" in str(plan))
    keep = lambda suite, name, ram, cpu: run_tests.keep_seconds(suite, ["--filter", name], False, 30, 0, 9000, ram, cpu_percent=cpu)

    def declared(*asked):
        need = run_tests.machine_need({suite: ["--filter", name] for suite, name in asked}, False)["need"]
        return need.ram_mib, need.vram_mib, need.cpu_percent, need.cpu_slots

    keep("core", "A", 100, 8)
    keep("api", "A", 900, 16)
    assert declared(("core", "A"), ("api", "A")) == (990, 90, 20, 1)            # the row of the api is 4,000 MiB and 50%
    assert declared(("core", "New"), ("api", "New")) == (990, 90, 20, 1)        # the most that focused runs of each used
    assert declared(("core", "A"), ("worker", "A")) == (300, 7, 30, 1)          # nothing is known of one: its row
    # one that renders declares its row until the same request went to the end, and what it took then
    assert declared(("core", "A"), ("pixelstudio", "Render"))[0] == 3000
    keep("pixelstudio", "Render", 1000, 4)
    assert declared(("core", "A"), ("pixelstudio", "Render")) == (1100, 5, run_tests.CPU_FLOOR, 1)
    assert declared(("core", "A"), ("pixelstudio", "OtherRender"))[0] == 3000


def test_a_record_without_the_memory_in_use_does_not_count_what_was_committed(monkeypatch):
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: False)
    old = run_tests.times_path("worker", ["test_velho.py"], False)
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_text(json.dumps({"seconds": 9, "args": ["test_velho.py"], "commitMiB": 2718}), encoding="utf-8")
    assert run_tests.focused_ram_mib("worker", ["test_velho.py"], run_tests.QUICK) is None
    run_tests.keep_seconds("worker", ["test_novo.py"], False, 9, 0, 900, 70)
    assert run_tests.focused_ram_mib("worker", ["test_outro.py"], run_tests.QUICK) == 70
    assert old.is_file()


def test_the_render_mark_without_a_file_renders_for_real(no_switch, monkeypatch):
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: False)
    renders = lambda *args: run_tests.renders_for_real({"vertical-ad": list(args)})
    assert renders("-m", "render") and renders("-q", "-m", "render and not slow")
    assert not renders("-m", "not render") and not renders("-k", "render") and not run_tests.renders_for_real({"core": ["-m:2"]})
    # what it used says nothing about a request that renders nothing
    run_tests.keep_seconds("vertical-ad", ["-m", "render"], False, 90, 0, 5000, 2700)
    assert run_tests.focused_ram_mib("vertical-ad", ["-k", "nada"], run_tests.QUICK) is None


def test_two_lanes_of_ordinary_suites_fit_together_in_the_machine():
    """The admission adds what each run declares: rows that never fit two by two would make the second lane useless."""
    scheduler = run_tests.scheduler
    table, desktop = scheduler.load_table(), scheduler.MachineProfile(cpu_slots=2)
    ordinary = [s for s in run_tests.SUITES if s not in run_tests.GPU_SUITES]
    assert set(ordinary) <= set(table[run_tests.MACHINE_KIND]["stages"])
    need = {s: scheduler.resolve_need(run_tests.MACHINE_KIND, desktop, table, s) for s in ordinary}
    # the row of a suite in parts is all of them together; beside another suite it opens, and declares, what fits
    need |= {suite: run_tests.at_once_need(suite, 1, desktop) for suite in ("api", "scripts")}
    idle = scheduler.Usage(cpu_percent=5, ram_used_mib=7500, ram_total_mib=15500, vram_used_mib=0, vram_total_mib=8000)
    for small in ("scripts", "core", "api", "library"):
        assert scheduler.admission(need[small], [need["vertical-ad"]], idle, desktop)[0], small
        assert scheduler.admission(need[small], [need["animation-golden"]], idle, desktop)[0], small


# --- suites in parts -----------------------------------------------------------------------------

def machine(monkeypatch, tmp_path, **usage) -> None:
    (tmp_path / "uso.json").write_text(json.dumps({"cpuPercent": 5, "ramTotalMiB": 15500, "vramUsedMiB": 0,
                                                   "vramTotalMiB": 8000, **usage}), encoding="utf-8")
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_USAGE", f"file:{tmp_path / 'uso.json'}")


def test_as_many_parts_as_the_free_memory_takes_even_when_the_queue_is_empty(monkeypatch, tmp_path, capsys):
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 4000, "vramMiB": 0, "cpuPercent": 40, "stages": {}}
    monkeypatch.setattr(run_tests.scheduler, "load_table", lambda: {run_tests.MACHINE_KIND: row})
    monkeypatch.setitem(run_tests.SPLITS, "scripts", run_tests.Split(4, 1000, 10))
    def begin(ticket=""):
        capsys.readouterr()
        (room := run_tests.MachineRoom("scripts", ticket)).begin(9)
        return room.open, capsys.readouterr().out
    fit = lambda **usage: (machine(monkeypatch, tmp_path, **usage), begin())[1]
    parts, said = fit(ramUsedMiB=5000)                      # the limit is 85%: 13175 MiB
    assert parts == 4 and "RAM" not in said
    parts, said = fit(ramUsedMiB=10500)
    assert parts == 2 and "RAM" in said
    assert fit(ramUsedMiB=15000)[0] == 1                    # never none: one at a time
    # declared for one part, as every run enters the queue; it starts with room for all, and the others get to know
    machine(monkeypatch, tmp_path, ramUsedMiB=5000)
    with run_tests.machine_place("minha", need=run_tests.at_once_need("scripts", 1, run_tests.scheduler.load_profile())) as ticket:
        declared = lambda: [job.info["need"]["ramMiB"] for job in run_tests.scheduler.live_jobs(run_tests.scheduler.scheduler_dir() / "queue")]
        machine(monkeypatch, tmp_path, ramUsedMiB=15000)
        assert begin(ticket)[0] == 1 and declared() == [1000]
        machine(monkeypatch, tmp_path, ramUsedMiB=5000)
        assert begin(ticket)[0] == 4 and declared() == [4000]
    assert fit(ramUsedMiB=5000, cpuPercent=60)[0] == 2
    # what a run of the scheduler declared counts too, and not this run's own ticket
    machine(monkeypatch, tmp_path, ramUsedMiB=5000)
    with run_tests.machine_place("outro", need=run_tests.scheduler.Need(1, False, 11000.0, 0.0, 5.0)) as ticket:
        assert begin()[0] == 2
        assert begin(ticket)[0] == 4
    # what is declared is what will run
    need = lambda parts: run_tests.machine_need({"scripts": [], "core": ["x"]}, False, {"scripts": parts})["need"]
    assert (need(4).ram_mib, need(4).cpu_percent) == (4000, 40)
    alone = run_tests.machine_need({"scripts": []}, False, {"scripts": 2})["need"]
    assert (alone.ram_mib, alone.cpu_percent, alone.cpu_slots) == (2000, 20, 1)


def test_a_focused_run_of_a_suite_in_parts_never_declares_the_parts_together(no_switch, monkeypatch):
    """The first run of a file declared the memory of three processes to open one."""
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 9000, "vramMiB": 0, "cpuPercent": 90,
           "stages": {"scripts": {"ramMiB": 2900, "vramMiB": 0, "cpuPercent": 40}}}
    monkeypatch.setattr(run_tests.scheduler, "load_table", lambda: {run_tests.MACHINE_KIND: row})
    monkeypatch.setitem(run_tests.SPLITS, "scripts", run_tests.Split(3, 1000, 15))
    assert run_tests.machine_need({"scripts": ["test_new.py"]}, False) == {"declare": {"ramMiB": 900}}
    assert run_tests.light_ram_mib({"scripts": ["test_new.py"]}, 20) == 990
    assert run_tests.machine_need({"scripts": []}, False) == {}


def test_the_golden_frames_run_several_suites_at_a_time_and_a_focused_run_does_not(monkeypatch):
    ran = []
    monkeypatch.setattr(run_tests, "run_process", lambda cmd, *args, **kwargs: ran.append(cmd[1:]) or 0)
    run_tests.run_suite("animation-golden", [], None, 0, {}, None, at_once=3)
    run_tests.run_suite("animation-golden", ["--suite", "story"], None, 0, {}, None, at_once=3)
    assert ran == [["tests/golden/run.ts", "--jobs", "3"], ["tests/golden/tilted-text.ts"], ["tests/golden/run.ts", "--suite", "story"]]


def test_golden_sets_are_expected_to_take_what_each_one_took():
    expected = lambda *args: run_tests.expected_seconds({"animation-golden": list(args)}, False)
    run_tests.keep_seconds("animation-golden", ["--suite", "story"], False, 15, 0)
    assert expected("--suite", "nova") == run_tests.GOLDEN_SET_S
    assert expected("--suite", "story,nova,story", "--update") == 15 + run_tests.GOLDEN_SET_S
    assert expected("--suite", "story,nova", "--jobs", "2") == 15               # never less than the longest one
    assert expected("--suite", "nova", "--frames", ",".join("1" * 100)) == 100 * run_tests.GOLDEN_FRAME_S
    assert expected("--jobs", "2") == expected() == run_tests.SUITE_SECONDS["animation-golden"][1]


def test_a_focused_render_declares_one_part_or_what_it_took_before(no_switch, monkeypatch):
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: False)
    row = lambda suite: run_tests.scheduler.resolve_need(run_tests.MACHINE_KIND, run_tests.scheduler.load_profile(), stage=suite)
    declared = lambda suite, *args: run_tests.machine_need({suite: list(args)}, False).get("need", row(suite)).ram_mib
    split = run_tests.SPLITS["vertical-ad"]
    ask = ["test_scene_mask.py"]
    assert declared("vertical-ad", *ask) == row("vertical-ad").ram_mib - (split.parts - 1) * split.ram_mib
    golden = run_tests.SPLITS["animation-golden"]
    assert declared("animation-golden", "--suite", "a,b") == row("animation-golden").ram_mib - 3 * golden.ram_mib
    assert declared("animation-golden", "--suite", "a,b", "--jobs", "4") == row("animation-golden").ram_mib
    # until this same request went to the end here: one part, or the row of a suite that is one process
    ask, split = ["test_comandos.py"], run_tests.SPLITS["pixelstudio"]
    assert declared("pixelstudio", *ask) == row("pixelstudio").ram_mib - (split.parts - 1) * split.ram_mib
    monkeypatch.delitem(run_tests.SPLITS, "pixelstudio")
    assert declared("pixelstudio", *ask) == row("pixelstudio").ram_mib
    run_tests.keep_seconds("pixelstudio", ask, False, 1, 1, 50, 40)             # died at the first line
    run_tests.keep_seconds("pixelstudio", ["test_sons.py"], False, 30, 0, 50, 40)
    assert declared("pixelstudio", *ask) == row("pixelstudio").ram_mib
    run_tests.keep_seconds("pixelstudio", ask, False, 30, 0, 900, 800)
    assert declared("pixelstudio", *ask) == 880


def test_a_filter_that_names_a_class_that_renders_reserves_a_render(no_switch, monkeypatch):
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: False)
    row = run_tests.scheduler.resolve_need(run_tests.MACHINE_KIND, run_tests.scheduler.load_profile(), stage="api").ram_mib
    split = run_tests.SPLITS["api"]
    slot = row - (split.parts - 1) * split.ram_mib
    asked = lambda text: ["--filter", text]
    first_guess = lambda text: run_tests.asked_row("api", asked(text), run_tests.scheduler.load_profile()).ram_mib
    declared = lambda text, quick=False: run_tests.suite_need("api", asked(text), quick, run_tests.scheduler.load_profile()).ram_mib
    assert split.render_mib > slot
    for text in ("Category=Render", "FullyQualifiedName~SequenceGradeRenderTests", "FullyQualifiedName~SequenceReviewTests.A"):
        assert first_guess(text) == declared(text) == split.render_mib, text
    # a word that a render file only mentions, a class left out, and the level that leaves every render out
    for text in ("FullyQualifiedName~MachineScheduler", "FullyQualifiedName!~SequenceGradeRenderTests", "Category!=Render&FullyQualifiedName~SequenceGradeRenderTests"):
        assert first_guess(text) == slot and declared(text) < split.render_mib, text
    assert declared("FullyQualifiedName~SequenceGradeRenderTests", quick=True) < split.render_mib
    run_tests.keep_seconds("api", asked("FullyQualifiedName~SequenceGradeRenderTests"), False, 30, 0, 900, 800)
    assert declared("FullyQualifiedName~SequenceGradeRenderTests") == 880          # what this request took, from the first time on


# --- the memory a request declares ---------------------------------------------------------------

@pytest.fixture
def three_parts(no_switch, monkeypatch):
    """A suite of 3,000 MiB in 3 parts, 1,000 each."""
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 9000, "vramMiB": 0, "cpuPercent": 60,
           "stages": {"scripts": {"ramMiB": 3000, "vramMiB": 0, "cpuPercent": 45}}}
    monkeypatch.setattr(run_tests.scheduler, "load_table", lambda: {run_tests.MACHINE_KIND: row})
    monkeypatch.setitem(run_tests.SPLITS, "scripts", run_tests.Split(3, 1000, 15))
    return lambda parts, quick=False: run_tests.machine_need({"scripts": []}, False, {"scripts": parts}, quick)["need"].ram_mib


def test_one_part_does_not_teach_the_size_of_three(three_parts, monkeypatch):
    keep = lambda ram, parts, quick=False: run_tests.keep_seconds("scripts", [], quick, 30, 0, 5000, ram, parts=parts)
    assert [three_parts(n) for n in (1, 2, 3)] == [1000, 2000, 3000]
    keep(500, 1)
    keep(1500, 3, True)
    assert [three_parts(n) for n in (1, 2, 3)] == [550, 2000, 3000]
    assert [three_parts(n, True) for n in (1, 2, 3)] == [1000, 2000, 1650]      # --changed declares what it took
    keep(4000, 2)
    assert three_parts(2) == 3000                                               # 1.5 times the row of two parts
    monkeypatch.setenv("CLIPFORGE_ANIMATION_E2E", "1")                          # the same words, other tests
    assert three_parts(2) == 2000 and run_tests.known_seconds("scripts", [], False) == 30


def test_a_run_that_changed_its_slots_only_teaches_that_more_is_needed(three_parts):
    def ran(settled, code=0, **slots):
        peaks = run_tests.Peaks(private_mib=9000, slots_mib={int(n[1:]): mib for n, mib in slots.items()}, settled=settled)
        run_tests.keep_seconds("scripts", [], False, 30, code, 5000, 9000, slots=peaks.by_slots(1))
        return [three_parts(n) for n in (1, 2, 3)]
    assert ran(1, s1=400, s2=500, s3=600) == [1000, 2000, 3000]     # the third opened near the end: it says nothing of three
    assert ran(1, s1=300, s2=2400) == [1000, 2640, 3000]            # but this much was needed
    assert ran(3, 1, s3=600) == [1000, 2640, 3000]                  # it failed
    assert ran(3, s1=100, s2=200, s3=1500) == [1000, 2640, 1650]    # seconds after the start, before any part ended
    assert run_tests.Peaks(private_mib=70).by_slots(2) == {2: (70, True)}       # one program that divides itself


def test_the_largest_of_the_last_five_and_a_failure_never_lowers_it(three_parts):
    ask, declared = ["test_a.py"], lambda: run_tests.machine_need({"scripts": ["test_a.py"]}, False).get("declare")
    keep = lambda ram, code=0: run_tests.keep_seconds("scripts", ask, False, 30, code, 5000, ram)
    keep(100, 1)
    assert run_tests.request_peaks("scripts", ask, False) == []                 # it failed below the row: says nothing
    keep(600)
    for _ in range(4):
        keep(200)
    keep(50, 1)
    assert declared() == {"ramMiB": 660}
    keep(200)
    assert declared() == {"ramMiB": 220}
    keep(700, 1)                                                                # it failed, but it did take that
    assert declared() == {"ramMiB": 770}


def test_an_older_runner_beside_this_one_changes_nothing_that_was_learnt(three_parts):
    ask = ["test_a.py"]
    record = lambda **fields: (path := run_tests.times_path("scripts", ask, False)).parent.mkdir(parents=True, exist_ok=True) or \
        path.write_text(json.dumps({"seconds": 9, "args": ask, **fields}), encoding="utf-8")
    record(ramMiB=300, code=0)
    assert run_tests.request_peaks("scripts", ask, False) == [300]              # until there is one of this runner
    assert run_tests.focused_ram_mib("scripts", ["test_b.py"], run_tests.QUICK) == 300
    run_tests.keep_seconds("scripts", ask, False, 9, 0, 900, 400)
    record(ramMiB=50, code=0)
    assert run_tests.request_peaks("scripts", ask, False) == [400]
    # a suite in parts: the record does not say of how many it is
    run_tests.times_path("scripts", [], True).write_text(json.dumps({"seconds": 9, "args": [], "ramMiB": 70, "code": 0}), encoding="utf-8")
    assert run_tests.request_peaks("scripts", [], True, 3) == []


def test_a_run_says_when_it_took_more_than_it_declared_and_an_interrupted_one_still_teaches(tmp_path, monkeypatch, capsys):
    own_root(tmp_path)
    case = script(tmp_path, "test_sample.py", "def test_ok(): pass\n")
    monkeypatch.setattr(run_tests, "SUITES", {"amostra": (run_tests.Step("pytest", str(case)),)})
    monkeypatch.setenv(run_tests.PYTHON_ENV, sys.executable)
    monkeypatch.setattr(run_tests, "tools_identity", lambda *a: {})
    monkeypatch.setattr(run_tests, "tree_state", lambda: run_tests.TreeState("a", "d", "s"))     # reading the whole repository takes most of the test

    def takes(mib, code):
        def run_process(cmd, cwd, env, ram_mib, peaks):
            peaks.private_mib = mib
            if code is None:
                raise KeyboardInterrupt
            return code
        monkeypatch.setattr(run_tests, "run_process", run_process)
        run_tests.main(["amostra", "--no-reuse"])
        return capsys.readouterr().out
    row = run_tests.scheduler.load_table()[run_tests.MACHINE_KIND]["ramMiB"]
    run_tests.keep_peak("amostra", [], False, 100, whole=True)
    said = takes(300.0, None)
    assert "aviso" in said
    assert "interrompido" in said and run_tests.request_peaks("amostra", [], False) == [100, 300]
    assert f"usou {row * 2:.0f} MiB de RAM e tinha reservado 330" in (said := takes(row * 2.0, 0)) and "precisa de revisão" in said
    ends = [line for line in run_tests.scheduler.read_history() if line["event"] == "end"]
    assert [(end["peakRamMiB"], end["reservedRamMiB"]) for end in ends] == [(300, 110), (row * 2, 330)]


def test_every_file_the_application_loads_from_the_ad_or_the_queue_calls_the_test_that_checks_the_list():
    root = run_tests.ROOT
    editing = root / "backend/src/ClipForge.Api/Services/Editing"
    names = lambda file, field: re.findall(r'"([\w./-]+\.(?:py|json))"', (editing / file).read_text(encoding="utf-8").split(f"string[] {field} =")[1].split(";")[0])
    person, detector = names("Color/SequencePerson.cs", "Files"), names("SequenceReframingRenderer.cs", "DetectorFiles")
    assert len(person) > 5 and len(detector) > 2
    for path in person:
        assert "worker" in run_tests.plan_changed([path])[0], path
    for name in detector:
        path = "worker/reframing/detect.py" if name == "detect.py" else f"verticalad/scripts/comum/{name}"
        assert (root / path).is_file() and "FullyQualifiedName~SequenceReframing" in run_tests.plan_changed([path])[0]["api"][1], path


# --- the suites that render with the real browser: only --full or their name ---------------------

def test_the_render_suites_never_enter_the_quick_level_and_it_says_so(monkeypatch, capsys):
    changed = ["animation/src/a.ts", "animation/render/lib/a.mjs", "backend/src/ClipForge.Api/Services/Animation/X.cs"]
    plan, _ = run_tests.plan_changed(changed)
    assert plan and not run_tests.RENDER_SUITES & set(plan)
    assert run_tests.render_suites_of(changed) == ["animation-golden", "animation-transitions", "animation-integration", "animation-e2e"]
    assert run_tests.render_suites_of(["animation/README.md", "scene3d/a.py"]) == []
    run_tests.summarize({"animation": 0}, {"animation": []}, 0, True, touched=["animation-golden"])
    out = capsys.readouterr().out
    assert "só o --full roda: animation-golden, animation-transitions, animation-integration, animation-e2e" in out
    assert "O que mudou passa por animation-golden" in out


def test_the_end_to_end_suite_turns_its_switch_on_and_keeps_its_filter():
    step = run_tests.SUITES["animation-e2e"][1]
    assert dict(step.env) == {"CLIPFORGE_ANIMATION_E2E": "1"}
    assert run_tests.command_for(step, [], None)[-2:] == ["--filter", "FullyQualifiedName~EndToEnd"]
    assert run_tests.command_for(step, ["--filter", "A|B"], None)[-2:] == ["--filter", "(FullyQualifiedName~EndToEnd)&(A|B)"]


def test_a_golden_that_fails_does_not_hide_the_next_program_but_a_failed_build_stops(monkeypatch):
    codes, ran = {}, []

    def run_process(cmd, *args, **kwargs):
        ran.append(cmd[2] if cmd[1] == "run" else cmd[1])
        return codes.get(ran[-1], 0)

    monkeypatch.setattr(run_tests, "run_process", run_process)
    run = lambda suite: run_tests.run_suite(suite, [], None, 0, {}, None)
    codes["tests/golden/run.ts"] = 1
    assert run("animation-golden") == 1 and ran == ["tests/golden/run.ts", "tests/golden/tilted-text.ts"]
    codes["build"] = 2
    ran.clear()
    assert run("animation-e2e") == 2 and ran == ["build"]


def test_every_animation_end_to_end_test_is_in_its_suite_and_marked_render():
    """A filter that matches nothing passes: a renamed class would leave the suite without a word."""
    tests = run_tests.ROOT / "backend" / "tests" / "ClipForge.Api.Tests"
    found = 0
    for source in tests.glob("*.cs"):
        lines = source.read_text(encoding="utf-8-sig").splitlines()
        for number, line in enumerate(lines):
            if line.strip().startswith("[AnimationEndToEndFact]"):
                found += 1
                assert "EndToEnd" in source.stem and f"class {source.stem}" in "\n".join(lines), source.name
                assert run_tests.RENDER_TRAIT in "\n".join(lines[number - 1:number + 2]), f"{source.name}:{number + 1}"
    assert found >= 4


def test_the_full_level_says_what_it_could_not_run_and_the_name_alone_is_refused(monkeypatch, capsys):
    monkeypatch.setattr(run_tests, "missing_for_render", lambda: "o navegador")
    monkeypatch.setattr(run_tests, "SUITES", {"animation-golden": run_tests.SUITES["animation-golden"]})
    monkeypatch.setattr(run_tests, "test_turn", lambda *a, **k: pytest.fail("entrou na fila"))
    assert run_tests.main(["animation-golden"]) == 2
    assert "falta o navegador" in capsys.readouterr().out
    assert run_tests.main(["--full"]) == 0
    out = capsys.readouterr().out
    assert "validação INCOMPLETA: animation-golden não rodaram, falta o navegador" in out and "validação completa" not in out


def test_the_heavy_lock_is_never_waited_for_with_the_machine_in_hand(monkeypatch):
    """Its holder may be waiting for the machine to get quiet: the runner gives the machine back and only then
    waits. Here another process takes the lock between the look and the turn, once."""
    lock = Path(os.environ["CLIPFORGE_HEAVY_MEASURE_LOCK"])
    events, holder = [], subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    real = run_tests.machine_place

    @run_tests.contextmanager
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
        monkeypatch.setattr(run_tests, "machine_place", place)
        monkeypatch.setattr(run_tests.time, "sleep", sleep)
        with run_tests.heavy_place("teste") as (ticket, pid):
            assert ticket and pid == os.getpid()
            assert json.loads(lock.read_text(encoding="utf-8"))["owner"] == "run_tests"
        assert events == ["máquina", "devolvida", "esperou", "máquina", "devolvida"]
        assert not lock.exists()
    finally:
        holder.kill()
        holder.wait()


def test_a_run_inside_a_measurement_uses_its_lock_and_leaves_it(monkeypatch):
    lock = Path(os.environ["CLIPFORGE_HEAVY_MEASURE_LOCK"])
    lock.write_text(json.dumps({"owner": "scheduler-measure", "pid": os.getpid()}), encoding="utf-8")
    with run_tests.heavy_place("medida") as (_, pid):
        assert pid == os.getpid()
    assert "scheduler-measure" in lock.read_text(encoding="utf-8")


# --- reuse of a result that passed ---------------------------------------------------------------

def test_the_tree_hash_sees_everything_a_test_can_see(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "core.autocrlf", "true")
    (repo / ".gitignore").write_text("dist/\nnode_modules/\n*.wav\nartifacts/\n", encoding="utf-8")
    (repo / "a.py").write_bytes(b"1\r\n")
    (repo / "package-lock.json").write_text("{}", encoding="utf-8")
    dist = repo / "animation" / "dist"
    dist.mkdir(parents=True)
    (dist / "runtime.js").write_text("1", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "x")
    base = run_tests.tree_state(repo)
    assert base == run_tests.tree_state(repo)
    seen = {base.content}

    def changed(what: str) -> None:
        state = run_tests.tree_state(repo)
        assert state.content not in seen, what
        seen.add(state.content)

    (repo / "a.py").write_bytes(b"1\n")                     # `git diff` shows nothing here
    changed("fim de linha")
    (repo / "a.py").write_bytes(b"2\r\n")
    changed("diff")
    (repo / "nova pasta").mkdir()
    (repo / "nova pasta" / "é.py").write_text("x", encoding="utf-8")
    changed("arquivo novo")
    git(repo, "add", ".")
    changed("índice")
    git(repo, "commit", "-m", "y")
    changed("HEAD")
    (repo / "voz.wav").write_bytes(b"1")
    changed("ignorado que um teste pode ler")
    (repo / "node_modules").mkdir()
    (repo / "node_modules" / ".package-lock.json").write_text("{}", encoding="utf-8")
    changed("pacotes instalados")
    (repo / "a.py").unlink()
    changed("arquivo apagado")

    before = run_tests.tree_state(repo)
    (dist / "runtime.js").write_text("2", encoding="utf-8")
    after = run_tests.tree_state(repo)
    assert after.content == before.content and after.dist != before.dist
    (repo / "artifacts").mkdir()
    (repo / "artifacts" / "log.txt").write_text("x", encoding="utf-8")
    assert run_tests.tree_state(repo) == after              # what the tests only write

    # what the frontend's build writes is not a reason to run anything again; its sources are
    built = repo / "frontend" / "dist"
    built.mkdir(parents=True)
    (built / "index.html").write_text("1", encoding="utf-8")
    assert run_tests.tree_state(repo) == after
    (repo / "frontend" / "app.ts").write_text("1", encoding="utf-8")
    changed("fonte do frontend")
    after = run_tests.tree_state(repo)

    lock = repo / "package-lock.json"                       # edited and put back during a run: same content, other time
    os.utime(lock, ns=(1, 1))
    back = run_tests.tree_state(repo)
    assert back.content == after.content and back.stamps != after.stamps
    assert run_tests.tree_state(tmp_path / "nada") is None


def test_the_tree_hash_does_not_go_into_another_copy_of_the_repository(tmp_path, monkeypatch):
    git(tmp_path, "init", "-b", "main")
    (tmp_path / ".gitignore").write_text(".claude/\nmodelos/\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "x")
    copy, model = tmp_path / ".claude" / "worktrees" / "copia", tmp_path / "modelos" / "voz"
    for file in (copy / "scripts" / "run_tests.py", copy / "docs" / "a.md", model / ".git" / "HEAD", model / "pesos.bin",
                 tmp_path / "modelos" / "node_modules" / "x.js", tmp_path / ".claude" / "settings.local.json"):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("1", encoding="utf-8")
    (copy / ".git").write_text("gitdir: x", encoding="utf-8")
    seen, scandir = [], os.scandir
    monkeypatch.setattr(os, "scandir", lambda path=".": seen.append(Path(path)) or scandir(path))
    base = run_tests.tree_state(tmp_path)
    assert model in seen and not [path for path in seen if path.is_relative_to(copy) or "node_modules" in path.parts]

    (copy / "docs" / "a.md").write_text("outro", encoding="utf-8")
    (copy / "novo.py").write_text("x", encoding="utf-8")
    (tmp_path / "modelos" / "node_modules" / "x.js").write_text("outro", encoding="utf-8")
    assert run_tests.tree_state(tmp_path) == base
    for file in (model / "pesos.bin", tmp_path / ".claude" / "settings.local.json"):         # one that came with a .git is still a model
        file.write_text("outro", encoding="utf-8")
        after = run_tests.tree_state(tmp_path)
        assert after.content != base.content, file
        base = after


def test_nothing_reads_the_folder_the_tree_hash_leaves_out():
    """A test that starts to read frontend/dist has to take it out of WRITTEN_ONLY: its result depends on it."""
    assert run_tests.WRITTEN_ONLY == ("frontend/dist",)
    found = subprocess.run(["git", "-C", str(run_tests.ROOT), "grep", "-l", "-i", "-E", "--untracked", r"""frontend[]/\\"', )(]+dist""",
                            "--", "*.py", "*.cs", "*.ts", "*.tsx", "*.mjs", "*.js", "*.cjs", "*.json", "*.ps1", "*.csproj"],
                           capture_output=True, text=True).stdout.split()
    assert "scripts/run_tests.py" in found, "a busca não acha nem o que está lá"
    assert set(found) <= {"scripts/run_tests.py", "scripts/tests/test_run_tests.py"}, found
    inside = [p for p in (run_tests.ROOT / "frontend" / "tests").rglob("*.ts") if "/dist" in p.read_text(encoding="utf-8")]
    assert not inside, inside


@pytest.fixture
def sample(tmp_path, monkeypatch):
    """A suite of one test that counts its runs outside the tree and fails while `fail` exists. `state` is the
    tree the runner sees; the tools are not asked, to keep it quick."""
    own_root(tmp_path)
    case = script(tmp_path, "test_sample.py", f"""
        from pathlib import Path
        def test_x():
            here = Path({str(tmp_path)!r})
            with open(here / "runs", "a") as stream:
                stream.write("x")
            assert not (here / "fail").exists()
    """)

    class Sample:
        state = run_tests.TreeState("a", "d", "s")
        fail = tmp_path / "fail"

        def runs(self) -> int:
            return len((tmp_path / "runs").read_text()) if (tmp_path / "runs").exists() else 0

    it = Sample()
    monkeypatch.setattr(run_tests, "SUITES", {"amostra": (run_tests.Step("pytest", str(case)),)})
    monkeypatch.setenv(run_tests.PYTHON_ENV, sys.executable)
    monkeypatch.setattr(run_tests, "tree_state", lambda: it.state)
    monkeypatch.setattr(run_tests, "_answer", lambda *a: "x")
    for switch in [k for k in os.environ if run_tests.E2E_SWITCH.fullmatch(k)]:
        monkeypatch.delenv(switch)
    return it


def test_a_result_that_passed_is_reused_and_said_so(sample, monkeypatch, capfd):
    assert run_tests.main(["amostra"]) == 0 and sample.runs() == 1
    assert "REAPROVEITADO" not in capfd.readouterr().out
    with monkeypatch.context() as m:
        m.setattr(run_tests, "test_turn", lambda *a, **k: pytest.fail("entrou na fila"))
        assert run_tests.main(["amostra"]) == 0
        # the whole suite asked by name is what --full runs
        assert run_tests.main(["--full"]) == 0
    out = capfd.readouterr().out
    assert "REAPROVEITADO" in out and "--no-reuse" in out and "amostra [reaproveitado]" in out
    assert sample.runs() == 1
    assert run_tests.main(["amostra", "--no-reuse"]) == 0 and sample.runs() == 2


def test_anything_the_result_depends_on_makes_it_run_again(sample, monkeypatch):
    runs = 0

    def ran(*argv: str) -> None:
        nonlocal runs
        assert run_tests.main(list(argv)) == 0
        runs += 1
        assert sample.runs() == runs, argv

    ran("amostra")
    ran("amostra", "--", "-q")
    ran("amostra", "--ram-mib", "3000")
    own_rules(monkeypatch, ("x", {"amostra": None}))
    monkeypatch.setattr(run_tests, "named_files", lambda paths: paths)
    ran("--changed", "x")
    sample.state = run_tests.TreeState("b", "d", "s")
    ran("amostra")
    sample.state = run_tests.TreeState("b", "e", "s")
    ran("amostra")
    monkeypatch.setenv("CLIPFORGE_FFMPEG", "outro")
    ran("amostra")
    monkeypatch.setattr(run_tests, "_answer", lambda *a: "outra versão")
    ran("amostra")
    ran("amostra", "--", "--tb=short")                      # an argument that is not only a choice of tests
    ran("amostra", "--", "--tb=short")
    monkeypatch.setattr(run_tests.time, "time", lambda now=time.time: now() + run_tests.REUSE_MAX_AGE_S + 60)
    ran("amostra")


def test_a_failure_is_never_reused_and_takes_the_old_pass_with_it(sample):
    sample.fail.touch()
    assert run_tests.main(["amostra"]) == 1 and run_tests.main(["amostra"]) == 1 and sample.runs() == 2
    sample.fail.unlink()
    assert run_tests.main(["amostra"]) == 0 and sample.runs() == 3
    sample.fail.touch()
    assert run_tests.main(["amostra", "--no-reuse"]) == 1
    assert run_tests.main(["amostra"]) == 1 and sample.runs() == 5


def test_a_tree_that_changed_during_the_run_or_an_interrupted_run_is_not_reused(sample, monkeypatch, capfd):
    real = run_tests.run_suite

    def touches(*args, **kwargs):
        code = real(*args, **kwargs)
        sample.state = run_tests.TreeState("a", "d", "outra hora")     # edited and put back
        return code

    monkeypatch.setattr(run_tests, "run_suite", touches)
    assert run_tests.main(["amostra"]) == 0
    assert "a árvore mudou durante a rodada" in capfd.readouterr().out

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(run_tests, "run_suite", interrupted)
    assert run_tests.main(["amostra"]) == 130
    monkeypatch.setattr(run_tests, "run_suite", real)
    assert run_tests.main(["amostra"]) == 0 and sample.runs() == 2
    sample.state = None                                     # a tree that could not be read
    assert run_tests.main(["amostra"]) == 0 and sample.runs() == 3


def test_who_waited_in_the_queue_looks_again_when_its_turn_comes(sample, monkeypatch, capfd):
    real = run_tests.test_turn

    @run_tests.contextmanager
    def after_an_equal_run(*args, **kwargs):
        monkeypatch.setattr(run_tests, "test_turn", real)
        assert run_tests.main(["amostra"]) == 0             # the run it was waiting for
        with real(*args, **kwargs) as ticket:
            yield ticket

    monkeypatch.setattr(run_tests, "test_turn", after_an_equal_run)
    assert run_tests.main(["amostra"]) == 0
    assert sample.runs() == 1 and "REAPROVEITADO" in capfd.readouterr().out


def test_what_renders_with_the_gpu_and_what_is_measured_always_runs(sample, monkeypatch, tmp_path):
    assert not any(run_tests.Reuse.allowed(suite, []) for suite in run_tests.RENDER_SUITES)
    assert run_tests.main(["amostra"]) == 0
    assert run_tests.main(["amostra", "--measure", "--report", str(tmp_path / "m")]) == 0 and sample.runs() == 2
    monkeypatch.setenv("CLIPFORGE_SCENE3D_E2E", "1")
    assert run_tests.main(["amostra"]) == 0 and run_tests.main(["amostra"]) == 0 and sample.runs() == 4


def test_only_arguments_that_choose_tests_of_the_tree_allow_reuse(tmp_path):
    for fine in ([], ["a.py::test_x", "-k", "--lf", "-q"], ["--filter", "A|B"], ["--test-name-pattern=a"]):
        assert run_tests.reusable_args(fine), fine
    for unsafe in (["--lf"], ["-s"], ["--junitxml=x.xml"], [str(tmp_path / "fora.py")], ["../fora.py"], ["-p", "x"]):
        assert not run_tests.reusable_args(unsafe), unsafe


# --- the library reads the catalogues of the other modules ------------------------------------------

def test_a_catalogue_the_library_reads_also_runs_the_library():
    own = {"scene3d/library/library.json": "scene3d", "pixelstudio/acervo/objetos/casa.py": "pixelstudio",
           "verticalad/caption-looks.json": "vertical-ad", "skills/clipforge-vertical-ad/references/scenes.md": "scripts",
           "skills/clipforge-vertical-ad/brands/pixel/brand.json": "vertical-ad",
           "backend/src/ClipForge.Api/Services/Narration/NarrationEngines.cs": "api"}
    for path, suite in own.items():
        assert (run_tests.ROOT / path).parent.is_dir(), path
        plan, _ = run_tests.plan_changed([path])
        assert plan["library"] == [] and suite in plan, path
    assert "library" not in run_tests.plan_changed(["scene3d/render/run.py", "pixelstudio/gente/gente.py", "library/README.md"])[0]


# --- what a focused run nobody made before should take ------------------------------------------

def timed(group: str, **tests: float) -> list:
    return [run_tests.time_limit.Timed(group, name.removesuffix("_render"), {"": seconds}, "render" if name.endswith("_render") else "logic")
            for name, seconds in tests.items()]


def foresee(suite: str, *args: str) -> tuple[float, bool]:
    seconds, guess = run_tests.foresee(suite, list(args), False)
    return seconds - (run_tests.START_S[run_tests.SUITES[suite][-1 if suite != "animation" else 1].kind]), guess


def test_a_dotnet_filter_is_expected_to_take_the_tests_it_chooses(monkeypatch):
    """404 s of `Sequence|Editing|Montage` went in as 30 (24/12/2026)."""
    monkeypatch.setattr(run_tests, "compiles", lambda *a: False)
    run_tests.keep_test_seconds("api", [*timed("N.SequenceMontageTests", Um=300, Dois_render=60), *timed("N.EditingTests", Tres=40), *timed("N.Outra", Quatro=9)], True)
    ask = lambda expression: foresee("api", "--filter", expression)
    assert ask("FullyQualifiedName~Sequence|FullyQualifiedName~Editing") == (360, False)    # two classes at a time, never less than one
    assert ask("FullyQualifiedName~Sequence&Category!=Render") == (300, False)
    assert ask("(FullyQualifiedName~Editing|ClassName=N.Outra)&FullyQualifiedName!~Quatro") == (40, False)
    assert ask("Name=Tres") == ask("editingtests") == (40, False)
    assert ask("FullyQualifiedName~Editing|FullyQualifiedName~Nova")[1]             # one of the two was never timed
    assert ask("FullyQualifiedName~(")[1] and ask("Name=")[1]                       # nor is what does not parse


def test_a_class_counts_by_the_last_run_in_parts_until_its_tests_are_timed(monkeypatch):
    monkeypatch.setattr(run_tests, "compiles", lambda *a: False)
    monkeypatch.setattr(run_tests, "part_seconds", lambda suite, quick: {"N.EditingTests": 70.0, "N.Outra": 50.0})
    run_tests.keep_test_seconds("api", timed("N.Outra", Quatro=9), False)
    assert foresee("api", "--filter", "FullyQualifiedName~Editing") == (70, False)
    assert foresee("api", "--filter", "FullyQualifiedName~Outra") == (9, False)


def test_a_file_of_pytest_or_of_node_is_expected_to_take_its_tests():
    file = "scripts/tests/test_run_tests.py"
    run_tests.keep_test_seconds("scripts", [*timed(file, test_a=20, test_b=5, test_c_render=70), *timed("scripts/tests/test_deliveries.py", test_a=3)], True)
    assert foresee("scripts", "test_run_tests.py") == (95, False)
    assert foresee("scripts", f"{file}::test_a") == (20, False)
    assert foresee("scripts", "test_run_tests.py", "-k", "test_a or test_c", "-m", "not render") == (20, False)
    assert foresee("scripts", "-k", "not test_c") == (28, False)
    assert foresee("scripts", "test_run_tests.py", "test_commit_paths.py")[1]
    node = sorted((run_tests.ROOT / "animation" / "tests").glob("*.test.ts"))[0].relative_to(run_tests.ROOT).as_posix()
    run_tests.keep_test_seconds("animation", [*timed(node, um=2), *timed(node, **{"grupo > dois": 4})], True)
    assert foresee("animation", node) == (6, False) and foresee("animation", node, "--test-name-pattern=^grupo dois$") == (4, False)


def test_what_nobody_timed_is_a_guess_as_long_as_the_long_runs_of_its_suite():
    assert run_tests.foresee("scripts", ["test_run_tests.py"], False) == (run_tests.UNKNOWN_FOCUS_S, True)
    for index, seconds in enumerate((5, 10, 50, 70)):
        run_tests.keep_seconds("scripts", [f"test_{index}.py"], False, seconds, 0)
    assert run_tests.foresee("scripts", ["test_run_tests.py"], False) == (70, True)
    assert run_tests.foresee("scripts", ["test_1.py"], False) == (10, False)        # this same request, the last time
    assert not run_tests.only_a_guess({"scripts": []}, False) and run_tests.only_a_guess({"scripts": [], "core": ["x"]}, False)


def test_the_time_of_each_test_is_kept_from_the_ones_that_passed():
    run_tests.keep_test_seconds("scripts", timed("a.py", test_a=1, test_b=2), True)
    failed, skipped = timed("a.py", test_a=9, test_b=9)
    failed.failed, skipped.skipped = True, True
    run_tests.keep_test_seconds("scripts", [failed, skipped, *timed("b.py", test_c=3)], False)
    assert {test: took[0] for test, took in run_tests.known_tests("scripts").items()} == {"a.py::test_a": 1, "a.py::test_b": 2, "b.py::test_c": 3}
    run_tests.keep_test_seconds("scripts", timed("b.py", test_c=4), True)           # the whole suite: the others are gone
    assert list(run_tests.known_tests("scripts")) == ["b.py::test_c"]


# --- what does not compile is said before the queue ---------------------------------------------

@pytest.fixture
def compiler(monkeypatch):
    """The commands of the builds, with nothing compiled yet and a compiler that only answers `code`."""
    ran = SimpleNamespace(code=0, commands=[], stale={"api", "core"})
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane, *a: suite in ran.stale)
    monkeypatch.setattr(run_tests, "run_process", lambda cmd, *a, **k: ran.commands.append(cmd) or ran.code)
    return ran


def test_what_does_not_compile_never_enters_the_queue(compiler, monkeypatch, capfd):
    """Three agents waited for the whole queue to read an error of C# (24/12/2026)."""
    compiler.code = 1
    monkeypatch.setattr(run_tests, "test_turn", lambda *a, **k: pytest.fail("entrou na fila"))
    assert run_tests.main(["core", "--no-reuse", "--", "--filter", "FullyQualifiedName~X"]) == 1
    assert [cmd[:2] for cmd in compiler.commands] == [["dotnet", "build"]]
    assert "não compila. Parei antes da fila" in capfd.readouterr().out


def test_the_build_ahead_of_the_queue_goes_where_the_tests_look_and_only_when_needed(compiler):
    ahead = lambda plan: run_tests.compile_first(plan, run_tests.QUICK, {}, 0)
    assert ahead({"scripts": [], "api": []}) == {} and len(compiler.commands) == 1
    cmd = compiler.commands.pop()
    assert "-m:2" in cmd and cmd[-1] == str(run_tests.ROOT / run_tests.DOTNET_OUTPUT / run_tests.QUICK)
    compiler.stale.clear()
    assert ahead({"api": []}) == {} == ahead({"core": []}) and not compiler.commands


def test_no_build_goes_ahead_beside_a_measurement_or_another_build(compiler, monkeypatch):
    ahead = lambda: run_tests.compile_first({"api": []}, run_tests.QUICK, {}, 0)
    with monkeypatch.context() as patch:
        patch.setattr(run_tests.scheduler, "measure_lock_holder", lambda: {"pid": 1})
        assert ahead() == {} and not compiler.commands
    monkeypatch.setattr(run_tests, "BUILD_WAIT_S", 0.1)
    with run_tests.only_compiler() as first:
        assert first and ahead() == {} and not compiler.commands
    assert ahead() == {} and compiler.commands


def test_the_types_are_checked_ahead_only_for_the_whole_suite(compiler, tmp_path):
    tsc = tmp_path / "animation" / "node_modules" / "typescript" / "bin" / "tsc"
    ahead = lambda args: run_tests.compile_first({"animation": args}, run_tests.QUICK, {}, 0, tmp_path)
    compiler.code = 2
    assert ahead([]) == {}                                              # no packages here: its build will say so
    tsc.parent.mkdir(parents=True)
    tsc.write_text("")
    assert ahead(["tests/a.test.ts"]) == {} and not compiler.commands   # node runs them without the types
    assert ahead([]) == {"animation": 2} and compiler.commands[0][1] == str(tsc)


def test_a_net_suite_takes_the_folder_of_any_lane_where_nothing_is_left_to_compile(monkeypatch):
    monkeypatch.setattr(run_tests, "compiles", lambda suite, lane: lane != run_tests.LIGHT)
    with run_tests.output_folder("api", run_tests.GENERAL) as one, run_tests.output_folder("core", run_tests.GENERAL) as two, \
            run_tests.output_folder("core", run_tests.GENERAL) as three, run_tests.output_folder("api", run_tests.GENERAL, wait=False) as none:
        assert (one, two, three, none) == (run_tests.LIGHT, run_tests.GENERAL, f"{run_tests.GENERAL}-2", None)


def test_a_source_saved_during_the_build_is_compiled_by_the_next_one(tmp_path, capfd):
    """MSBuild looks at dates: the DLL came out newer than a file it did not have, and the lane kept the old code."""
    lane, output = run_tests.QUICK, tmp_path / run_tests.DOTNET_OUTPUT / run_tests.QUICK
    api, core = (tmp_path / "backend" / "src" / f"ClipForge.{name}" / "A.cs" for name in ("Api", "Core"))
    shared = tmp_path / "backend" / "tests" / "Shared" / "B.cs"
    dlls = [output / "obj" / name / "debug" / f"{name}.dll" for name in ("ClipForge.Api", "ClipForge.Core", *run_tests.DOTNET_TESTS)]

    def save(path, at, text="class A;"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        os.utime(path, (at, at))

    def build(at):
        """What MSBuild writes: only the DLLs that are missing. Gives the projects compiled again."""
        run_tests.before_the_build(lane, tmp_path)
        again = [dll.stem for dll in dlls if not dll.is_file()]
        for dll in dlls:
            if not dll.is_file():
                save(dll, at)
        return again
    for path in (api, core, shared):
        save(path, 1000)
    assert len(build(1010)) == 4 and build(1020) == []                  # nothing changed, nothing is compiled
    save(api, 1005, "class Outra;")                                     # saved after the compiler read it
    assert run_tests.compiles("api", lane, tmp_path)
    assert build(1030) == ["ClipForge.Api"] and "ClipForge.Api: compilo de novo" in "".join(capfd.readouterr())
    assert build(1040) == []
    save(shared, 500, "class Antiga;")                                  # an old date, as a copied file brings
    assert build(1050) == list(run_tests.DOTNET_TESTS)
    save(core, 2000)                                                    # newer than the DLL: MSBuild sees it by itself
    assert build(1060) == [] and run_tests.outdated_dlls(lane, tmp_path) == {}
    (output / run_tests.SOURCES_SEEN).unlink()                          # a folder of before: once, all of it
    os.utime(core, (1000, 1000))
    assert len(build(1070)) == 4


def test_what_the_other_net_suite_compiled_does_not_count(tmp_path):
    output = tmp_path / run_tests.DOTNET_OUTPUT / run_tests.LIGHT / "bin"
    tests = tmp_path / "backend" / "tests" / "ClipForge.Core.Tests" / "A.cs"
    for path in (tests, output / "ClipForge.Core.Tests" / "debug" / "ClipForge.Core.dll"):
        path.parent.mkdir(parents=True)
        path.write_text("")
    assert not run_tests.compiles("core", run_tests.LIGHT, tmp_path)
    dll = output / "ClipForge.Api.Tests" / "debug" / "ClipForge.Api.dll"
    dll.parent.mkdir(parents=True)
    dll.write_text("")
    os.utime(tests, (time.time() + 60,) * 2)
    assert run_tests.compiles("core", run_tests.LIGHT, tmp_path) and not run_tests.compiles("api", run_tests.LIGHT, tmp_path)
