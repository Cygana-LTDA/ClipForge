"""testrunner/outputs.py: two runs never write in one folder, and what does not compile is said before the queue."""
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import builds, commands, common, execution, kept_results, lanes, outputs  # noqa: E402
import run_tests  # noqa: E402
import scheduler  # noqa: E402
import suite_map  # noqa: E402


def test_two_runs_of_one_lane_never_write_in_the_same_folder(monkeypatch):
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: True)     # not what this checkout has compiled
    quick, second = common.QUICK, f"{common.QUICK}-2"
    with outputs.output_folder("api", quick) as api, outputs.output_folder("core", quick) as core, \
            outputs.output_folder("vertical-ad", quick) as ad:
        assert (api, core, ad) == (quick, second, quick)                # the .NET suites build the same projects
    with outputs.output_folder("core", quick) as core:
        assert core == quick
    entered = threading.Event()

    def golden():
        with outputs.output_folder("animation-golden", quick, poll=0.02):
            entered.set()
    with outputs.output_folder("animation-golden", quick):            # a program that writes where it wants: alone
        (other := threading.Thread(target=golden)).start()
        assert not entered.wait(0.2)
    other.join(5)
    assert entered.is_set()


def test_each_lane_compiles_dotnet_into_its_own_folder():
    step = suite_map.SUITES["core"][0]
    output = lambda lane, *args: (lambda cmd: cmd[cmd.index("--artifacts-path") + 1])(
        commands.command_for(step, list(args), None, lane=lane))
    assert output(common.QUICK) != output(common.GENERAL)
    assert Path(output(common.QUICK)).is_relative_to(common.ROOT)       # tests find the root above the DLL
    assert output(common.QUICK, "--artifacts-path", "minha") == "minha"
    assert "artifacts" in kept_results.GENERATED


def test_a_build_waits_for_who_reads_its_folder_and_readers_do_not_wait_for_each_other(monkeypatch):
    build, read = suite_map.SUITES["animation"][0], suite_map.SUITES["library"][1]
    waited = []

    class Waited(Exception):
        pass

    def sleep(seconds):
        waited.append(seconds)
        raise Waited

    monkeypatch.setattr(time, "sleep", sleep)
    with outputs.shared_output("library", read), outputs.shared_output("animation-e2e", suite_map.SUITES["animation-e2e"][1]):
        with outputs.shared_output("frontend", suite_map.SUITES["frontend"][1]), \
                outputs.shared_output("scripts", suite_map.SUITES["scripts"][0]):
            assert not waited
        with pytest.raises(Waited):
            with outputs.shared_output("animation", build):
                pytest.fail("recompilou o que a biblioteca está lendo")
    with outputs.shared_output("animation", build):
        assert len(waited) == 1


@pytest.fixture
def compiler(monkeypatch):
    """The commands of the builds, with nothing compiled yet and a compiler that only answers `code`."""
    ran = SimpleNamespace(code=0, commands=[], stale={"api", "core"})
    monkeypatch.setattr(builds, "compiles", lambda suite, lane, *a: suite in ran.stale)
    monkeypatch.setattr(execution, "run_process", lambda cmd, *a, **k: ran.commands.append(cmd) or ran.code)
    return ran


def test_what_does_not_compile_never_enters_the_queue(compiler, monkeypatch, capfd):
    """Three agents waited for the whole queue to read an error of C# (24/12/2026)."""
    compiler.code = 1
    monkeypatch.setattr(lanes, "test_turn", lambda *a, **k: pytest.fail("entrou na fila"))
    assert run_tests.main(["core", "--no-reuse", "--", "--filter", "FullyQualifiedName~X"]) == 1
    assert [cmd[:2] for cmd in compiler.commands] == [["dotnet", "build"]]
    assert "não compila. Parei antes da fila" in capfd.readouterr().out


def test_the_build_ahead_of_the_queue_goes_where_the_tests_look_and_only_when_needed(compiler):
    ahead = lambda plan: outputs.compile_first(plan, common.QUICK, {}, 0)
    assert ahead({"scripts": [], "api": []}) == {} and len(compiler.commands) == 1
    cmd = compiler.commands.pop()
    assert "-m:2" in cmd and cmd[-1] == str(common.ROOT / common.DOTNET_OUTPUT / common.QUICK)
    compiler.stale.clear()
    assert ahead({"api": []}) == {} == ahead({"core": []}) and not compiler.commands


def test_no_build_goes_ahead_beside_a_measurement_or_another_build(compiler, monkeypatch):
    ahead = lambda: outputs.compile_first({"api": []}, common.QUICK, {}, 0)
    with monkeypatch.context() as patch:
        patch.setattr(scheduler, "measure_lock_holder", lambda: {"pid": 1})
        assert ahead() == {} and not compiler.commands
    monkeypatch.setattr(outputs, "BUILD_WAIT_S", 0.1)
    with outputs.only_compiler() as first:
        assert first and ahead() == {} and not compiler.commands
    assert ahead() == {} and compiler.commands


def test_the_types_are_checked_ahead_only_for_the_whole_suite(compiler, tmp_path):
    tsc = tmp_path / "animation" / "node_modules" / "typescript" / "bin" / "tsc"
    ahead = lambda args: outputs.compile_first({"animation": args}, common.QUICK, {}, 0, tmp_path)
    compiler.code = 2
    assert ahead([]) == {}                                              # no packages here: its build will say so
    tsc.parent.mkdir(parents=True)
    tsc.write_text("")
    assert ahead(["tests/a.test.ts"]) == {} and not compiler.commands   # node runs them without the types
    assert ahead([]) == {"animation": 2} and compiler.commands[0][1] == str(tsc)


def test_a_net_suite_takes_the_folder_of_any_lane_where_nothing_is_left_to_compile(monkeypatch):
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: lane != common.LIGHT)
    with outputs.output_folder("api", common.GENERAL) as one, outputs.output_folder("core", common.GENERAL) as two, \
            outputs.output_folder("core", common.GENERAL) as three, outputs.output_folder("api", common.GENERAL, wait=False) as none:
        assert (one, two, three, none) == (common.LIGHT, common.GENERAL, f"{common.GENERAL}-2", None)
