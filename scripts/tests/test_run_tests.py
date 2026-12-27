"""scripts/run_tests.py: what a wrong or empty request gets, before any queue. The parts have files of their own
(test_runner_*.py)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import changes, commands, common, lanes, rendering  # noqa: E402
import run_tests  # noqa: E402
import suite_map  # noqa: E402
from runner_support import own_rules, sample  # noqa: E402,F401


def test_usage_errors_do_not_start_anything(capsys, monkeypatch):
    monkeypatch.setitem(suite_map.SUITES, "so-build", (suite_map.Step("npm", "build", "frontend", tests=False),))
    assert run_tests.main([]) == 2
    assert run_tests.main(["nada"]) == 2
    assert run_tests.main(["core", "scripts", "--", "--filter", "x"]) == 2      # the .NET suites do take one filter together
    assert run_tests.main(["so-build", "--", "x"]) == 2
    assert run_tests.main(["scripts", "--ram-mib", "-1"]) == 2
    assert "suíte desconhecida: nada" in capsys.readouterr().out


def test_a_file_no_rule_knows_is_not_an_ok(sample, monkeypatch, capfd):
    own_rules(monkeypatch, (r"mudou/", {"amostra": None}))
    monkeypatch.setattr(changes, "named_files", lambda paths: paths)
    monkeypatch.setattr(changes, "uncommitted", lambda: ["mudou/a.py", "de/outro.py"])
    assert run_tests.main(["--changed", "README.md"]) == 0
    assert "nada a testar: README.md" in capfd.readouterr().out
    assert run_tests.main(["--changed", "pasta/nova.py"]) == common.NO_RULE and sample.runs() == 0
    assert run_tests.main(["--changed", "mudou/a.py", "pasta/nova.py"]) == common.NO_RULE and sample.runs() == 1
    out = capfd.readouterr().out
    assert "NADA testou pasta/nova.py" in out.splitlines()[-1] and "de/outro.py" not in out
    sample.fail.touch()
    assert run_tests.main(["--changed", "mudou/a.py", "--no-reuse"]) == 1
    assert "fora dos caminhos que você passou" in (out := capfd.readouterr().out) and "de/outro.py" in out


def test_changed_and_full_do_not_mix_with_other_selections():
    assert run_tests.main(["--changed", "--full"]) == 2
    assert run_tests.main(["--full", "scripts"]) == 2
    assert run_tests.main(["--changed", "--", "-k", "x"]) == 2
    assert run_tests.main(["scripts", "--base", "main"]) == 2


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


def test_a_focused_path_that_is_not_there_is_refused_before_the_queue(capsys, monkeypatch):
    monkeypatch.setattr(lanes, "test_turn", lambda *a, **k: pytest.fail("entrou na fila"))
    assert run_tests.main(["scripts", "--", "nao_existe.py", "-k", "x"]) == 2
    assert "não existe: nao_existe.py" in capsys.readouterr().out
    # a file of the suite's tests folder, written without it, is found; an option's value is not a path
    assert commands.missing_paths({"scene3d": ["test_document.py::test_x", "-s", "-k", "a.py"]}) == []
    assert commands.missing_paths({"scene3d": ["-s", "nada.py"]}) == ["nada.py"]
    assert commands.missing_paths({"animation-benchmarks": ["test_corpus.py"], "api": ["--filter", "A.ts"]}) == []


def test_the_full_level_says_what_it_could_not_run_and_the_name_alone_is_refused(monkeypatch, capsys):
    monkeypatch.setattr(rendering, "missing_for_render", lambda: "o navegador")
    monkeypatch.setattr(suite_map, "SUITES", {"animation-golden": suite_map.SUITES["animation-golden"]})
    monkeypatch.setattr(lanes, "test_turn", lambda *a, **k: pytest.fail("entrou na fila"))
    assert run_tests.main(["animation-golden"]) == 2
    assert "falta o navegador" in capsys.readouterr().out
    assert run_tests.main(["--full"]) == 0
    out = capsys.readouterr().out
    assert "validação INCOMPLETA: animation-golden não rodaram, falta o navegador" in out and "validação completa" not in out
