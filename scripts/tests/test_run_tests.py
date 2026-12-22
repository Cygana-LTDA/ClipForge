"""Tests for scripts/run_tests.py: one run at a time, below normal priority, a process tree that leaves
nothing behind and a RAM ceiling. The process tests start small Python children only."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path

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
    assert run_tests.main(["core", "api", "--", "--filter", "x"]) == 2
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
    with run_tests.test_turn("holder", focused=False, poll=0.05):
        open(sys.argv[2], "w").write("ok")
        time.sleep(120)
"""


def test_a_second_run_waits_and_the_lock_of_a_dead_runner_is_released(tmp_path, capfd):
    ready = tmp_path / "ready"
    holder = subprocess.Popen([sys.executable, str(script(tmp_path, "holder.py", HOLDER)), str(SCRIPTS), str(ready)])
    waiter = None
    try:
        wait_for(ready.exists, "o primeiro rodador")
        waited = tmp_path / "second"
        waiter = subprocess.Popen([sys.executable, str(tmp_path / "holder.py"), str(SCRIPTS), str(waited)])
        time.sleep(1.5)
        assert not waited.exists(), "dois rodadores ao mesmo tempo"
        holder.kill()                               # dies without releasing anything
        holder.wait()
        wait_for(waited.exists, "o segundo rodador depois que o primeiro morreu")
    finally:
        for proc in (holder, waiter):
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.wait()


def test_a_run_started_by_a_running_test_goes_on_inside_its_turn(monkeypatch):
    with run_tests.test_turn("fora", focused=False) as outer:
        monkeypatch.setenv(run_tests.HELD_ENV, outer)
        with run_tests.test_turn("dentro", focused=False, poll=0.05) as inner:
            assert inner == outer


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
    (["animation/src/a.ts"], {"animation": []}),
    (["animation/fixtures/x.json"], {"core": ["--filter", "FullyQualifiedName~Animation"], "animation": []}),
    (["scripts/check_skills.py"], {"scripts": []}),
    (["docs/index.html", "skills/clipforge-vertical-ad/SKILL.md"], {"scripts": []}),
    # a contract shared by Python and C# runs on both sides
    (["skills/clipforge-vertical-ad/scripts/job-resources.json"],
     {"scripts": [], "vertical-ad": [], "api": run_tests.SCHEDULER_FILTER}),
    (["backend/src/ClipForge.Api/Services/Scheduling/JobResourceTable.cs"],
     {"vertical-ad": run_tests.SCHEDULER_TESTS, "api": []}),
    (["README.md"], {}),
])
def test_changed_files_choose_their_suites(files, expected):
    plan, unmapped = run_tests.plan_changed(files)
    assert plan == expected
    assert unmapped == (files if not expected else [])


def test_two_contract_filters_of_one_project_are_joined():
    plan, _ = run_tests.plan_changed(["animation/fixtures/a.json", "skills/clipforge-vertical-ad/scripts/adlib.py"])
    assert plan["core"] == ["--filter", "FullyQualifiedName~Animation|FullyQualifiedName~VerticalAdEdit"]


def test_the_quick_level_leaves_the_render_tests_out_of_both_runners():
    pytest_step, dotnet_step = run_tests.SUITES["scripts"][0], run_tests.SUITES["api"][0]
    assert run_tests.quick_args(pytest_step, ["a.py"]) == ["a.py", "-m", "not render"]
    assert run_tests.quick_args(dotnet_step, []) == ["--filter", "Category!=Render"]
    assert run_tests.quick_args(dotnet_step, ["--filter", "A|B"]) == ["--filter", "(A|B)&Category!=Render"]


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True,
                   capture_output=True)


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
    monkeypatch.setattr(run_tests, "CHANGE_RULES", [(r"mudou/", {"amostra": None})])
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
        with run_tests.test_turn("medida", focused=True, poll=0.01) as ticket:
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
    long_run = lambda suite, *args: run_tests.renders_for_real({suite: list(args)}, tmp_path)
    assert not long_run("scene3d", "test_plan.py", "-k", "x")
    assert long_run("scene3d", "test_plan.py", "scene3d/tests/test_e2e_room.py::test_x")
    assert long_run("scene3d", "tests/test_plate.py")
    assert long_run("api", "--filter", "FullyQualifiedName~AnimationLintEndToEnd")
    assert not long_run("api", "--filter", "Category!=Render&FullyQualifiedName~Scheduler")
    monkeypatch.setenv("CLIPFORGE_SCENE3D_E2E", "1")
    assert long_run("scene3d", "test_plan.py")


def test_a_focused_path_that_is_not_there_is_refused_before_the_queue(capsys, monkeypatch):
    monkeypatch.setattr(run_tests, "test_turn", lambda *a, **k: pytest.fail("entrou na fila"))
    assert run_tests.main(["scripts", "--", "nao_existe.py", "-k", "x"]) == 2
    assert "não existe: nao_existe.py" in capsys.readouterr().out
    # a file of the suite's tests folder, written without it, is found; an option's value is not a path
    assert run_tests.missing_paths({"scene3d": ["test_document.py::test_x", "-s", "-k", "a.py"]}) == []
    assert run_tests.missing_paths({"scene3d": ["-s", "nada.py"]}) == ["nada.py"]
    assert run_tests.missing_paths({"animation-benchmarks": ["test_measure_lock.py"], "api": ["--filter", "A.ts"]}) == []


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


def test_one_suite_declares_its_row_and_several_the_largest_peaks(monkeypatch):
    row = {"ramMiB": 900, "vramMiB": 90, "stages": {"core": {"ramMiB": 400, "vramMiB": 0},
                                                    "scripts": {"ramMiB": 200, "vramMiB": 5}}}
    monkeypatch.setattr(run_tests.scheduler, "load_table", lambda: {run_tests.MACHINE_KIND: row})
    assert run_tests.machine_need({"core": []}, False) == {}
    assert run_tests.machine_need({"core": [], "scripts": []}, False) == {"declare": {"ramMiB": 400, "vramMiB": 5}}
    assert run_tests.machine_need({"core": [], "api": []}, False) == {"declare": {"ramMiB": 900, "vramMiB": 90}}
