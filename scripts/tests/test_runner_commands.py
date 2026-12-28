"""testrunner/commands.py: from the names and filters asked for to the command line of each tool."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import commands, common  # noqa: E402
import suite_map  # noqa: E402


def test_a_focused_path_replaces_the_default_target_from_any_starting_folder():
    step = suite_map.SUITES["scripts"][0]
    for written in ("test_run_tests.py", "scripts/tests/test_run_tests.py", "tests/test_run_tests.py"):
        root_relative = written if written != "tests/test_run_tests.py" else "scripts/tests/test_run_tests.py"
        cmd = commands.command_for(step, [root_relative, "-q"], "py")
        assert cmd == ["py", "-m", "pytest", "scripts/tests/test_run_tests.py", "-q"]
    node_id = commands.command_for(step, ["test_run_tests.py::test_x"], "py")
    assert node_id[-1] == "scripts/tests/test_run_tests.py::test_x"


def test_a_filter_keeps_the_default_target_and_option_values_are_not_paths():
    step = suite_map.SUITES["scripts"][0]
    assert commands.command_for(step, ["-k", "tests"], "py")[3:] == ["scripts/tests", "-k", "tests"]
    ignored = commands.command_for(step, ["--ignore", "scripts/tests/test_run_tests.py"], "py")
    assert ignored[3:] == ["scripts/tests", "--ignore", "scripts/tests/test_run_tests.py"]
    dotnet = commands.command_for(suite_map.SUITES["core"][0], ["--filter", "Name~X"], None)
    assert dotnet[:2] == ["dotnet", "test"] and dotnet[-2:] == ["--filter", "Name~X"]


def test_a_dotnet_test_without_end_has_a_limit_of_its_own():
    """It held the queue until somebody saw it: `dotnet test` waits for ever."""
    limit = lambda args: (cmd := commands.command_for(suite_map.SUITES["core"][0], args, None))[cmd.index("--blame-hang-timeout") + 1]
    assert (limit([]), limit(commands.quick_args(suite_map.SUITES["core"][0], []))) == ("1800s", "600s")
    assert commands.command_for(suite_map.SUITES["core"][0], ["--blame-hang-timeout", "5s"], None).count("--blame-hang-timeout") == 1


def test_node_options_go_before_the_files():
    step = suite_map.SUITES["animation"][1]
    cmd = commands.command_for(step, [], None)
    assert cmd[1:] == ["--test", "tests/**/*.test.ts"]
    focused = commands.command_for(step, ["animation/tests/nothing.test.ts", "--test-name-pattern=a"], None)
    assert focused[1:3] == ["--test", "--test-name-pattern=a"]


def test_measure_asks_each_runner_for_per_test_times(tmp_path):
    assert any(a.startswith("--junitxml=") for a in commands.command_for(
        suite_map.SUITES["scripts"][0], [], "py", tmp_path / "r.xml"))
    assert "trx;LogFileName=r.trx" in commands.command_for(suite_map.SUITES["core"][0], [], None, tmp_path / "r.trx")


def test_the_quick_level_leaves_the_render_tests_out_of_both_runners():
    pytest_step, dotnet_step = suite_map.SUITES["scripts"][0], suite_map.SUITES["api"][0]
    assert commands.quick_args(pytest_step, ["a.py"]) == ["a.py", "-m", "not render"]
    assert commands.quick_args(dotnet_step, []) == ["--filter", "Category!=Render"]
    assert commands.quick_args(dotnet_step, ["--filter", "A|B"]) == ["--filter", "(A|B)&Category!=Render"]


@pytest.fixture
def node_suite(tmp_path, monkeypatch):
    """A repository of its own with a node suite and a pytest one."""
    for name in ("web/tests/captions.test.ts", "web/tests/caption-look.test.ts", "web/tests/sub/time.test.ts", "web/tests/helpers/tool.ts",
                 "py/tests/test_fit.py", "py/tests/shapes/test_round.py", "captions/other.txt", "shapes/other.txt"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("test('one thing', () => {});\n" if name.endswith(".ts") else "def test_one_thing(): pass\n", encoding="utf-8")
    monkeypatch.setattr(suite_map, "SUITES", {"web": (suite_map.Step("node", "tests/**/*.test.ts", "web"),),
                                              "py": (suite_map.Step("pytest", "py/tests"),),
                                              "both": (suite_map.Step("pytest", "py/tests"), suite_map.Step("node", "tests/captions.test.ts", "web")),
                                              "quadros": (suite_map.Step("script", "run.ts", "web"),)})
    return lambda suite, *args: commands.short_names(suite, list(args), tmp_path)[0]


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
    with pytest.raises(common.UsageError, match=re.escape(says)):
        node_suite(suite, *args)


def test_each_tool_of_a_suite_gets_only_its_own_files(node_suite, monkeypatch):
    pytest_step, node_step = suite_map.SUITES["both"]
    assert [commands.meant_for(step, ["test_fit.py", "-q"]) for step in (pytest_step, node_step)] == [True, False]
    assert [commands.meant_for(step, ["captions.test.ts"]) for step in (pytest_step, node_step)] == [False, True]
    assert commands.meant_for(pytest_step, ["-q"]) and commands.meant_for(node_step, ["-q"])


def test_every_spelling_of_a_filter_is_the_same_filter():
    assert commands.one_spelling(["--filter=A=b", "-q", "--test-name-pattern", "x y"]) == ["--filter", "A=b", "-q", "--test-name-pattern=x y"]
    with pytest.raises(common.UsageError, match="sem valor"):
        commands.one_spelling(["--test-name-pattern"])


def test_a_filter_that_finds_nothing_suggests_names():
    step = suite_map.SUITES["scripts"][0]
    asked = ["test_runner_commands.py", "-k", "every_spelling_of_the_filter"]
    assert "test_every_spelling_of_a_filter_is_the_same_filter" in commands.alike_tests("scripts", step, asked)
