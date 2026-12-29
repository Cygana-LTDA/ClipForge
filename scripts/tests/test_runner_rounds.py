"""testrunner/rounds.py: a whole run, from the queues to the log, and when a result that passed is reused."""
import json
import os
import subprocess
import sys
import textwrap
import time
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import builds, changes, common, execution, kept_results, lanes, reserves, suite_run  # noqa: E402
import jobqueue as jq  # noqa: E402
import run_tests  # noqa: E402
import scheduler  # noqa: E402
import suite_map  # noqa: E402
import suite_parts  # noqa: E402
from runner_support import SCRIPTS, machine, own_root, own_rules, sample, script, somebody_with_the_machine, wait_for  # noqa: E402,F401


def test_a_light_run_goes_beside_a_whole_suite_with_every_slot_taken(tmp_path, monkeypatch, capfd):
    """What an agent asks for all day: seconds of test that waited 8 minutes behind a suite (24/12/2026)."""
    own_root(tmp_path)
    machine(monkeypatch, tmp_path, ramUsedMiB=11000, cpuPercent=99)
    case = script(tmp_path, "test_sample.py", "def test_ok(): pass\n")
    monkeypatch.setattr(suite_map, "SUITES", {"amostra": (suite_map.Step("pytest", str(case)),)})
    monkeypatch.setenv(common.PYTHON_ENV, sys.executable)
    reserves.keep_seconds("amostra", [str(case)], False, 5, 0, 300, 200)
    with lanes.test_turn("suíte inteira", False), lanes.test_turn("outra", False, common.QUICK), \
            somebody_with_the_machine(scheduler.load_profile().cpu_slots, 3000):
        started = time.monotonic()
        assert run_tests.main(["amostra", "--", str(case)]) == 0, capfd.readouterr()
        assert time.monotonic() - started < 15


LANE_RUN = """
    import sys; sys.path.insert(0, sys.argv[1]); import run_tests as r
    from testrunner import common, lanes, reserves, timing
    from functools import partial
    lanes.WAITS_S = 0.3
    lanes.test_turn, r.scheduler.machine_turn = partial(lanes.test_turn, poll=0.1), partial(r.scheduler.machine_turn, poll=0.1)
    r.suite_map.SUITES = {sys.argv[4]: (r.suite_map.Step("pytest", sys.argv[2]),)}
    reserves.lane_of = lambda *a: (common.QUICK, True)
    timing.expected_seconds = lambda *a: 5.0
    reserves.light_ram_mib = lambda *a: None
    reserves.machine_need = lambda *a: {"need": r.scheduler.Need(1, False, float(sys.argv[3]), 0.0, 5.0)}
    sys.exit(r.main([sys.argv[4], "--no-reuse"]))
"""


def test_a_run_that_finds_no_room_in_the_machine_gives_its_lane_to_the_next(tmp_path, monkeypatch):
    """47 s of test that needed 1.8 GB held the lane for 6 minutes, with one that fitted behind it (24/12/2026)."""
    own_root(tmp_path)
    ran = tmp_path / "ordem.txt"
    monkeypatch.setenv(common.PYTHON_ENV, sys.executable)
    machine(monkeypatch, tmp_path, ramUsedMiB=11000)                    # the limit is 13175
    folder = Path(os.environ["CLIPFORGE_SCHEDULER_DIR"])
    folder.mkdir()
    (folder / "machine.json").write_text(json.dumps({"schema": "clipforge.machine-profile", "version": 1, "cpuSlots": 2}))

    def ask(name: str, ram: int) -> subprocess.Popen:
        case = script(tmp_path, f"test_{name}.py", f"def test_ok(): open({str(ran)!r}, 'a').write('{name} ')\n")
        return subprocess.Popen([sys.executable, "-c", textwrap.dedent(LANE_RUN), str(SCRIPTS), str(case), str(ram), name],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")

    queue = lanes.lane_queue(common.QUICK)
    with somebody_with_the_machine(1, 100):
        big = ask("grande", 4000)
        try:
            wait_for(lambda: jq.read_running(queue), "a rodada grande com a faixa")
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


def test_the_runner_runs_a_suite_end_to_end_and_measures_it(tmp_path, monkeypatch, capfd):
    own_root(tmp_path)
    case = script(tmp_path, "test_sample.py", """
        import os
        def test_env():
            assert os.environ["PYTHONUTF8"] == "1" and os.environ["CLIPFORGE_TEST_LOCK_HELD"]
    """)
    monkeypatch.setitem(suite_map.SUITES, "amostra", (suite_map.Step("pytest", str(case)),))
    monkeypatch.setenv(common.PYTHON_ENV, sys.executable)
    report = tmp_path / "medida"
    assert run_tests.main(["amostra", "--measure", "--report", str(report)]) == 0
    out = capfd.readouterr().out
    assert "amostra: ok" in out and "teste(s)" in out
    assert (report / "amostra.json").is_file() and (report / "amostra-0.xml").is_file()


def test_a_filter_that_finds_nothing_is_not_an_ok(monkeypatch, capfd):
    trx = '<TestRun><Results>{}</Results></TestRun>'
    found = {"core": 0, "api": 0}

    def run_process(cmd, *args, **kwargs):
        suite = "core" if "Core.Tests" in cmd[2] else "api"
        folder = Path(cmd[cmd.index("--results-directory") + 1])
        name = next(a for a in cmd if a.startswith("trx;")).partition("=")[2]
        (folder / name).write_text(trx.format('<UnitTestResult testName="x"/>' * found[suite]), encoding="utf-8")
        return 0

    monkeypatch.setattr(builds, "compiles", lambda *a: False)            # no build ahead of the queue
    monkeypatch.setattr(execution, "run_process", run_process)
    ask = ["core", "api", "--no-reuse", "--", "--filter", "FullyQualifiedName~X"]
    assert run_tests.main(ask) == common.NO_TEST_FOUND
    assert "nenhum teste rodou" in capfd.readouterr().out
    found["api"] = 2                                        # one of the two suites is enough, and the other is named
    assert run_tests.main(ask) == 0
    assert "core: o filtro não achou NENHUM teste" in capfd.readouterr().out


@pytest.mark.parametrize("skipped, ran", [((True, True), False), ((True, False), True)])
def test_a_suite_that_skipped_itself_whole_is_not_an_ok_nor_reused(sample, monkeypatch, capfd, skipped, ran):
    """The carousel without its package installed said «ok» with nine tests skipped (29/12/2026)."""
    def run_process(cmd, cwd, env, *args):
        Path(env[suite_parts.RECORD_ENV]).write_text("".join(json.dumps({"ended": str(n), "seconds": 0, "skipped": one}) + "\n" for n, one in enumerate(skipped)), encoding="utf-8")
        return 0

    monkeypatch.setattr(execution, "run_process", run_process)
    for again in (False, True):
        assert run_tests.main(["amostra"]) == (0 if ran else common.NO_TEST_FOUND)
        out = capfd.readouterr().out
        assert ("amostra: NADA RODOU" in out and "os 2 se pularam" in out) is not ran
        assert ("REAPROVEITADO" in out) is (ran and again)


def test_a_quick_run_of_chosen_files_that_all_skip_is_not_an_ok(sample, monkeypatch, capfd):
    def run_process(cmd, cwd, env, *args):
        Path(env[suite_parts.RECORD_ENV]).write_text(json.dumps({"ended": "a", "seconds": 0, "skipped": True}) + "\n", encoding="utf-8")
        return 0

    monkeypatch.setattr(execution, "run_process", run_process)
    own_rules(monkeypatch, (r"mudou/", {"amostra": ["test_sample.py"]}))
    monkeypatch.setattr(changes, "named_files", lambda paths: paths)
    assert run_tests.main(["--changed", "mudou/a.py"]) == common.NO_TEST_FOUND
    assert "amostra: NADA RODOU" in capfd.readouterr().out


@pytest.mark.parametrize("events, code", [([], 5), ([{"ended": "a", "seconds": 0, "skipped": True}], 5), ([{"ended": "a", "seconds": 0}], 0)])
def test_a_focused_run_where_nothing_ran_is_not_an_ok_nor_reused(sample, monkeypatch, capfd, events, code):
    def run_process(cmd, cwd, env, *args):
        Path(env[suite_parts.RECORD_ENV]).write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
        return 0

    monkeypatch.setattr(execution, "run_process", run_process)
    assert run_tests.main(["amostra", "--", "-q"]) == code
    out = capfd.readouterr().out
    assert ("NADA RODOU" in out and "NENHUM teste rodou" in out) == bool(code)
    assert run_tests.main(["amostra", "--", "-q"]) == code
    assert ("REAPROVEITADO" in capfd.readouterr().out) == (not code)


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
    monkeypatch.setattr(suite_map, "SUITES", {"amostra": (suite_map.Step("pytest", str(case)),),
                                              "outra": (suite_map.Step("pytest", str(case)),)})
    own_rules(monkeypatch, (r"mudou/", {"amostra": None}))
    monkeypatch.setattr(changes, "named_files", lambda paths: paths)
    monkeypatch.setenv(common.PYTHON_ENV, sys.executable)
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
    monkeypatch.setattr(suite_map, "SUITES", {"amostra": (suite_map.Step("pytest", str(case)),)})
    monkeypatch.setenv(common.PYTHON_ENV, sys.executable)
    assert run_tests.main(["amostra"]) == 0, capfd.readouterr()
    assert not list((Path(os.environ["CLIPFORGE_SCHEDULER_DIR"]) / "queue").glob("*.ticket"))


def test_a_run_says_when_it_took_more_than_it_declared_and_an_interrupted_one_still_teaches(tmp_path, monkeypatch, capsys):
    own_root(tmp_path)
    case = script(tmp_path, "test_sample.py", "def test_ok(): pass\n")
    monkeypatch.setattr(suite_map, "SUITES", {"amostra": (suite_map.Step("pytest", str(case)),)})
    monkeypatch.setenv(common.PYTHON_ENV, sys.executable)
    monkeypatch.setattr(kept_results, "tools_identity", lambda *a: {})
    monkeypatch.setattr(kept_results, "tree_state", lambda: kept_results.TreeState("a", "d", "s"))     # reading the whole repository takes most of the test

    def takes(mib, code):
        def run_process(cmd, cwd, env, ram_mib, peaks, *_):
            peaks.private_mib = mib
            if code is None:
                raise KeyboardInterrupt
            return code
        monkeypatch.setattr(execution, "run_process", run_process)
        run_tests.main(["amostra", "--no-reuse"])
        return capsys.readouterr().out
    row = scheduler.load_table()[common.MACHINE_KIND]["ramMiB"]
    reserves.keep_peak("amostra", [], False, 100, whole=True)
    said = takes(300.0, None)
    assert "aviso" in said
    assert "interrompido" in said and reserves.request_peaks("amostra", [], False) == [100, 300]
    assert f"usou {row * 2:.0f} MiB de RAM e tinha reservado 330" in (said := takes(row * 2.0, 0)) and "precisa de revisão" in said
    ends = [line for line in scheduler.read_history() if line["event"] == "end"]
    assert [(end["peakRamMiB"], end["reservedRamMiB"]) for end in ends] == [(300, 110), (row * 2, 330)]


def test_a_result_that_passed_is_reused_and_said_so(sample, monkeypatch, capfd):
    assert run_tests.main(["amostra"]) == 0 and sample.runs() == 1
    assert "REAPROVEITADO" not in capfd.readouterr().out
    with monkeypatch.context() as m:
        m.setattr(lanes, "test_turn", lambda *a, **k: pytest.fail("entrou na fila"))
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
    monkeypatch.setattr(changes, "named_files", lambda paths: paths)
    ran("--changed", "x")
    sample.state = kept_results.TreeState("b", "d", "s")
    ran("amostra")
    sample.state = kept_results.TreeState("b", "e", "s")
    ran("amostra")
    monkeypatch.setenv("CLIPFORGE_FFMPEG", "outro")
    ran("amostra")
    monkeypatch.setattr(common, "tool_answer", lambda *a: "outra versão")
    ran("amostra")
    ran("amostra", "--", "--tb=short")                      # an argument that is not only a choice of tests
    ran("amostra", "--", "--tb=short")
    monkeypatch.setattr(time, "time", lambda now=time.time: now() + kept_results.REUSE_MAX_AGE_S + 60)
    ran("amostra")


def test_a_suite_that_asks_git_is_tied_to_its_folder_by_the_runner(sample, monkeypatch):
    """The whole way: the git process of a test, its trace, and the record."""
    kept = []
    monkeypatch.setattr(kept_results.Reuse, "keep", lambda self, *a: kept.append(a[-1]))
    case = Path(suite_map.SUITES["amostra"][0].target)
    assert run_tests.main(["amostra"]) == 0
    case.write_text(f"import subprocess\ndef test_x(): subprocess.run(['git', '-C', {str(common.ROOT)!r}, 'rev-parse', 'HEAD'], check=True)\n",
                    encoding="utf-8")
    assert run_tests.main(["amostra"]) == 0
    assert kept == [False, True]


def test_a_failure_is_never_reused_and_takes_the_old_pass_with_it(sample):
    sample.fail.touch()
    assert run_tests.main(["amostra"]) == 1 and run_tests.main(["amostra"]) == 1 and sample.runs() == 2
    sample.fail.unlink()
    assert run_tests.main(["amostra"]) == 0 and sample.runs() == 3
    sample.fail.touch()
    assert run_tests.main(["amostra", "--no-reuse"]) == 1
    assert run_tests.main(["amostra"]) == 1 and sample.runs() == 5


def test_a_tree_that_changed_during_the_run_or_an_interrupted_run_is_not_reused(sample, monkeypatch, capfd):
    real = suite_run.run_suite

    def touches(*args, **kwargs):
        code = real(*args, **kwargs)
        sample.state = kept_results.TreeState("a", "d", "outra hora")     # edited and put back
        return code

    monkeypatch.setattr(suite_run, "run_suite", touches)
    assert run_tests.main(["amostra"]) == 0
    assert "a árvore mudou durante a rodada" in capfd.readouterr().out

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(suite_run, "run_suite", interrupted)
    assert run_tests.main(["amostra"]) == 130
    monkeypatch.setattr(suite_run, "run_suite", real)
    assert run_tests.main(["amostra"]) == 0 and sample.runs() == 2
    sample.state = None                                     # a tree that could not be read
    assert run_tests.main(["amostra"]) == 0 and sample.runs() == 3


def test_who_waited_in_the_queue_looks_again_when_its_turn_comes(sample, monkeypatch, capfd):
    real = lanes.test_turn

    @contextmanager
    def after_an_equal_run(*args, **kwargs):
        monkeypatch.setattr(lanes, "test_turn", real)
        assert run_tests.main(["amostra"]) == 0             # the run it was waiting for
        with real(*args, **kwargs) as ticket:
            yield ticket

    monkeypatch.setattr(lanes, "test_turn", after_an_equal_run)
    assert run_tests.main(["amostra"]) == 0
    assert sample.runs() == 1 and "REAPROVEITADO" in capfd.readouterr().out


def test_what_renders_with_the_gpu_and_what_is_measured_always_runs(sample, monkeypatch, tmp_path):
    assert not any(kept_results.Reuse.allowed(suite, []) for suite in suite_map.RENDER_SUITES)
    assert run_tests.main(["amostra"]) == 0
    assert run_tests.main(["amostra", "--measure", "--report", str(tmp_path / "m")]) == 0 and sample.runs() == 2
    monkeypatch.setenv("CLIPFORGE_SCENE3D_E2E", "1")
    assert run_tests.main(["amostra"]) == 0 and run_tests.main(["amostra"]) == 0 and sample.runs() == 4
