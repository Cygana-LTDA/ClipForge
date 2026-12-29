"""The log of the runs says why each one did not end clean (scripts/run_log.py). Every cause is provoked for real, in a
temporary folder, and read back."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_tests  # noqa: E402
from testrunner import common, kept_results, new_tests, suite_run  # noqa: E402
import changed_tests  # noqa: E402
import run_log  # noqa: E402
import suite_map  # noqa: E402
import time_limit  # noqa: E402
from runner_support import git, own_root, script, wait_for, windows  # noqa: E402,F401
from time_limit import Timed  # noqa: E402


@pytest.fixture
def ask(tmp_path, monkeypatch):
    """ask(code of a test file, *options) -> the line of that run, as read back."""
    own_root(tmp_path)
    monkeypatch.setenv(common.PYTHON_ENV, sys.executable)
    monkeypatch.setattr(kept_results, "tools_identity", lambda *_: {})
    monkeypatch.setattr(kept_results, "tree_state", lambda: ask.state)
    monkeypatch.setattr(run_log, "where", lambda *_: {"folder": "x"})

    def ask(code: str, *options: str) -> dict:
        case = script(tmp_path, "test_x.py", code)
        monkeypatch.setattr(suite_map, "SUITES", {"amostra": (suite_map.Step("pytest", str(case)),)})
        ask.code = run_tests.main(["amostra", *options])
        ask.line = run_log.read(common.lock_dir())[-1]
        return (ask.line.get("why") or {}).get("amostra")
    ask.state = kept_results.TreeState("a", "d", "s")
    return ask


def test_a_test_that_fails_gives_its_name_and_the_first_line_of_the_error(ask, tmp_path, capfd):
    why = ask(f"def test_a(): raise ValueError({str(tmp_path)!r} + ' sumiu\\noutra linha')\ndef test_b(): pass\n")
    assert (why["cause"], why["code"], ask.code) == ("teste", 1, 1)
    ((name, error),) = [(test["name"], test["error"]) for test in why["tests"]]
    assert name.endswith("test_x.py::test_a") and error.startswith("ValueError: ") and error.endswith(" sumiu")
    assert str(Path.home()) not in json.dumps(ask.line, ensure_ascii=False) and ask.line["cause"] == "teste"
    output = common.lock_dir() / why["output"]
    assert "outra linha" in output.read_text(encoding="utf-8") and "outra linha" in capfd.readouterr().out     # both have it all
    assert {"freeMiB", "beside"} <= set(ask.line["machine"]) and ask.line["where"] == {"folder": "x"}


def test_a_clean_run_has_no_cause_and_leaves_no_output(ask, capfd):
    assert ask("def test_a(): pass\n") is None and "cause" not in ask.line and ask.line["exit"] == 0
    # the two measures by name: one alone, against what the queue reserves by the other, looked like a wrong reserve
    assert re.search(r"pico de \d+ MiB comprometidos e \d+ MiB só dele na RAM, a medida da reserva", capfd.readouterr().out)
    assert not list((common.lock_dir() / run_log.OUTPUTS).iterdir()) and not list((common.lock_dir() / run_log.OPEN).iterdir())


def test_a_test_that_never_ends_ends_the_run_and_says_where_it_was(ask):
    """A loop whose `sleep` was taken away held the machine for two hours (27/12/2026). A test that renders has a longer limit."""
    why = ask("""
        import time
        import pytest
        import pytest_suite_part
        pytest_suite_part.HANGS_S = 0.3
        @pytest.mark.render
        def test_desenha(): time.sleep(0.5)
        def test_gira(monkeypatch):
            monkeypatch.setattr(time, "sleep", lambda _: None)
            while True: time.sleep(1)
        """)
    assert (why["cause"], why["code"]) == ("prazo", 1) and why["error"].startswith("test_gira não acabou")
    assert "in test_gira" in (common.lock_dir() / why["output"]).read_text(encoding="utf-8")


def test_a_test_that_renders_has_an_end_too(ask):
    why = ask("""
        import time
        import pytest
        import pytest_suite_part
        pytest_suite_part.RENDER_HANGS_S = 0.3
        @pytest.mark.render
        def test_desenha(): time.sleep(60)
        """)
    assert why["cause"] == "prazo" and why["error"].startswith("test_desenha não acabou")


def test_a_node_test_without_end_ends_the_step(ask, tmp_path, monkeypatch, capfd):
    """node counts the time of a test inside the process that turns: its own limit never comes (28/12/2026)."""
    monkeypatch.setattr(time_limit, "HANGS_S", 0.5)
    case = tmp_path / "gira.test.mjs"
    case.write_text("import test from 'node:test';\ntest('gira', () => { while (true); });\n", encoding="utf-8")
    monkeypatch.setattr(suite_map, "SUITES", {"amostra": (suite_map.Step("node", str(case)),)})
    assert run_tests.main(["amostra"]) == 1
    why = run_log.read(common.lock_dir())[-1]["why"]["amostra"]
    assert why["cause"] == "prazo" and "um deles não tem fim" in why["error"]


@pytest.mark.parametrize("said", ["Coletor de dados 'Blame' mensagem: O tempo de inatividade especificado de 5 segundos foi decorrido.",
                                  "Data collector 'Blame' message: The specified inactivity time of 5 seconds has elapsed."])
def test_a_dotnet_test_without_end_is_named(tmp_path, said):
    """As `dotnet test` wrote it on 28/12/2026, after one that turned for ever."""
    output = tmp_path / "saida.txt"
    output.write_text(f"A execução foi anulada.\n{said} Coletando.\nAprovado! - ClipForge.Core.Tests.dll (net10.0)\nO teste em execução:\n"
                      "ClipForge.Core.Tests.ZzHang.Gira\nEsse teste pode ser a origem.\n", encoding="utf-8")
    why = run_log.Case(tmp_path, output).why(1)
    assert why == {"cause": "prazo", "code": 1, "error": "Gira não acabou no prazo, e a rodada foi encerrada"}


def test_the_time_limit_is_a_cause_of_its_own(ask, monkeypatch):
    monkeypatch.setattr(time_limit, "LIMITS", dict.fromkeys(time_limit.LIMITS, 0.1))
    monkeypatch.setattr(time_limit, "slowness", lambda *_: 1.0)
    monkeypatch.setattr(new_tests, "time_alone", lambda step, args, slow, *_: slow)
    why = ask("import time\ndef test_a(): time.sleep(.2)\n")
    assert (why["cause"], why["code"]) == ("tempo", common.TOO_SLOW) and "o limite é 0.1 s" in why["tests"][0]["error"]


def test_a_file_that_does_not_load(ask):
    why = ask("import nao_existe\ndef test_a(): pass\n")
    assert why["cause"] == "compilacao" and why["tests"][0]["error"] == "ModuleNotFoundError: No module named 'nao_existe'"


@windows
def test_the_ram_ceiling(ask):
    why = ask("def test_a(): bytearray(600 * 1024 * 1024)\n", "--ram-mib", "300")
    assert why["cause"] == "memoria" and "MemoryError" in why["error"]


def test_a_test_whose_time_ran_out(ask):
    why = ask("import subprocess, sys\ndef test_a(): subprocess.run([sys.executable, '-c', 'import time; time.sleep(9)'], timeout=.05)\n")
    assert why["cause"] == "prazo" and "timed out" in why["tests"][0]["error"]


def test_a_filter_that_finds_nothing(ask):
    why = ask("def test_a(): pass\n", "--", "-k", "nada")
    assert (why["cause"], ask.code) == ("nada-rodou", common.NO_TEST_FOUND)


def test_what_dies_without_a_word_is_never_guessed(ask):
    why = ask("import os\ndef test_a(): print('ultima palavra', flush=True); os._exit(3)\n", "--", "-s")
    assert (why["cause"], why["code"]) == ("nao-identificada", 3) and why["error"].endswith("ultima palavra")


def test_an_error_of_the_runner_and_a_cancelled_run(ask, monkeypatch):
    def breaks(error):
        def run_suite(*_, **__):
            raise error
        monkeypatch.setattr(suite_run, "run_suite", run_suite)
    breaks(RuntimeError("quebrou"))
    with pytest.raises(RuntimeError):
        ask("")
    line = run_log.read(common.lock_dir())[-1]
    assert (line["cause"], line["error"]) == ("rodador", "RuntimeError: quebrou")
    breaks(KeyboardInterrupt())
    assert ask("")["cause"] == "cancelado" and (ask.code, ask.line["suites"]) == (130, {"amostra": 130})


def test_a_runner_that_was_killed_is_told_by_the_next_one(tmp_path):
    code = """
        import sys, time; sys.path.insert(0, sys.argv[1])
        import run_log
        from pathlib import Path
        log = run_log.Log(Path(sys.argv[2]), Path.cwd(), {"asked": time.time(), "what": "x", "suites": {"core": 0}})
        log.case("api").add("meio do caminho")
        print("pronto", flush=True); time.sleep(60)
    """
    folder = tmp_path / "registro"
    dead = subprocess.Popen([sys.executable, str(script(tmp_path, "d.py", code)), str(Path(run_log.__file__).parent), str(folder)], stdout=subprocess.PIPE)
    try:
        assert dead.stdout.readline().strip() == b"pronto"
        beside = run_log.Log(folder, tmp_path, {"asked": 1.0, "what": "y"})
        assert run_log.read(folder) == []                               # alive: nothing to tell
    finally:
        dead.kill()
        dead.wait()
    after = []                          # the python.exe of a .venv is a launcher: the real one lets go of the lock 1 ms after it
    wait_for(lambda: after.append(run_log.Log(folder, tmp_path, {"asked": 2.0, "what": "z"})) or run_log.read(folder), "a trava do processo morto")
    (line,) = run_log.read(folder)
    assert (line["cause"], line["exit"], line["suites"]) == ("cancelado", 130, {"core": 0, "api": 130})
    assert (folder / line["why"]["api"]["output"]).read_text(encoding="utf-8") == "meio do caminho"
    for log in (beside, *after):
        log.end(0, suites={})
    assert [line["what"] for line in run_log.read(folder)] == ["x", "y", *("z" for _ in after)]        # told once


def test_who_watches_knows_of_a_failure_while_the_run_goes_on(tmp_path, capsys):
    log = run_log.Log(tmp_path, tmp_path, {"asked": time.time(), "what": "--full", "suites": {}, "where": {"folder": "minha"}})
    other = run_log.Log(tmp_path, tmp_path, {"asked": time.time(), "what": "de outra pasta", "where": {"folder": "outra"}})
    log.case("scripts").took([Timed("a.py", "test_a", failed=True, error="AssertionError: falta a regra")])
    said = []

    def next_step(_seconds: float) -> None:
        said.append(capsys.readouterr().out)
        if len(said) == 1:
            log.ended("scripts", 1)
            log.case("api")                                              # the next suite does not hide it
        elif len(said) == 4:
            log.end(1, suites={"scripts": 1, "api": 0})
    assert run_log.watch(tmp_path, "minha", next_step) == 1
    assert said[0] == "" and said[2:] == ["", ""]                         # once, and at the next look
    assert "FALHOU scripts, e a rodada continua" in said[1] and "falta a regra" in said[1]
    end = capsys.readouterr().out
    assert end.startswith("ACABOU, com falha") and "outra pasta" not in end
    other.end(0, suites={})


def test_the_watcher_tells_a_clean_end_a_dead_runner_and_that_there_is_nothing_to_watch(tmp_path, capsys):
    clean, dead = (run_log.Log(tmp_path, tmp_path, {"asked": time.time(), "what": what, "suites": {}, "where": {"folder": "x"}}) for what in ("a", "b"))

    def next_step(_seconds: float) -> None:
        if clean.handle.closed:
            dead.handle.close()                                          # killed: the lock goes away and no line is written
        else:
            clean.end(0, suites={"core": 0})
    assert run_log.watch(tmp_path, "x", next_step) == 1
    assert capsys.readouterr().out.splitlines() == ["ACABOU, tudo passou: a", "ACABOU SEM RESULTADO, o rodador morreu: b"]
    assert run_log.watch(tmp_path, "vazia", lambda _seconds: None) == 1
    assert "nada a vigiar" in capsys.readouterr().out


def test_a_failure_that_does_not_come_back_over_the_same_tree_is_told_apart(ask, tmp_path):
    comes_and_goes = f"from pathlib import Path\ndef test_a():\n  p = Path({str(tmp_path / 'ja')!r})\n  if not p.exists(): p.touch(); assert False\ndef test_b(): pass\n"
    assert ask(comes_and_goes)["cause"] == "teste"
    assert ask(comes_and_goes, "--", "-k", "test_a") is None            # only what failed, as the rules say
    first, second = run_log.read(common.lock_dir())
    assert first["why"]["amostra"]["wentAway"] == second["id"]


def test_a_failure_that_was_repaired_did_not_go_away(tmp_path):
    for tree, code in (("a", 1), ("b", 0), ("a", 1), ("a", 0)):             # b: repaired, another tree
        log = run_log.Log(tmp_path, tmp_path, {"asked": 1.0, "what": "x"})
        case = log.case("api")
        case.tree = tree
        case.took([Timed("N.C", "M", failed=bool(code))])
        log.end(code, suites={"api": code})
        if tree == "b":
            assert "wentAway" not in run_log.read(tmp_path)[0]["why"]["api"]
    assert run_log.read(tmp_path)[2]["why"]["api"]["wentAway"]


@pytest.mark.parametrize("kind, target, output, cause, says", [
    ("dotnet", "a.csproj", "A.cs(3,1): error CS1002: ; expected [a.csproj]\nBuild FAILED", "compilacao", "error CS1002: ; expected [a.csproj]"),
    ("npm", "build", "src/a.ts(1,1): error TS2304: Cannot find name 'x'.\nELIFECYCLE", "compilacao", "error TS2304: Cannot find name 'x'."),
    ("npm", "lint:determinism", "a.ts: Math.random\n", "teste", None),
    ("script", "run.ts", "golden a: ok (3 quadros)\ngolden b: FALHA golden: quadro 3\n", "teste", None),
    ("dotnet", "a.csproj", "The active test run was aborted.", "nao-identificada", "The active test run was aborted."),
])
def test_what_the_output_of_each_tool_proves(tmp_path, kind, target, output, cause, says):
    case = run_log.Case(tmp_path, tmp_path / "saida.txt")
    case.add(output)
    case.step_failed(kind, target)
    why = case.why(1)
    assert (why["cause"], why.get("error")) == (cause, says) and bool(why.get("tests")) is (cause == "teste")


# The outputs of 26/12/2026 at 19:20, in a folder without node_modules, shortened. cmd.exe wrote in the code page of the console.
TSC = "> tsc -p tsconfig.json\n\n'tsc' não é reconhecido como um comando interno\nou externo, um programa operável ou um arquivo em lotes.\n".encode("cp850")
PUPPETEER = "Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'puppeteer-core' imported from C:\\x\\animation\\render\\lib\\browser.mjs\n✖ failing tests:\n  'test failed'\n".encode()
D3 = PUPPETEER.replace(b"puppeteer-core", b"d3-geo")


@pytest.mark.parametrize("kind, target, folder, output, said, missing", [
    ("npm", "build", "animation", TSC, "", "o programa tsc"), ("npm", "lint", "frontend", TSC, "", "o programa tsc"),
    ("node", "test/unit/*.test.mjs", "animation/render", PUPPETEER, "test failed", "o pacote puppeteer-core"),
    ("node", "tests/**/*.test.ts", "frontend", D3, "test failed", "o pacote d3-geo")])
def test_a_missing_package_is_told_by_name_with_the_way_out(tmp_path, kind, target, folder, output, said, missing):
    def why() -> dict:
        case = run_log.Case(tmp_path, tmp_path / "saida.txt")
        case.output.write_bytes("começo\n".encode() + output)
        case.failed = {"a.test.mjs::a": said} if said else {}
        case.step_failed(kind, target, folder)
        return case.why(1)
    assert (why()["cause"], why()["error"]) == ("falta-pacote", f"falta {missing}: {folder} está sem node_modules. "
                                                "Rode com --commit HEAD ou --changed --alone, que usam os da pasta principal")
    (tmp_path / folder / "node_modules").mkdir(parents=True)
    assert why()["error"] == f"falta {missing}"                         # then that is not the reason: only what is known


def test_a_build_that_was_not_made_is_not_a_test_that_broke(tmp_path):
    """library, 26/12/2026 at 19:22, as pytest wrote it."""
    case = run_log.Case(tmp_path, failed={"library/tests/test_exporters.py::test_every_icon": "FileNotFoundError: [Errno 2] No such file or directory: "
                                          "'C:\\\\x\\\\cor-entrada\\\\animation\\\\dist\\\\animation.manifest.json'"})
    assert case.why(1)["cause"] == "falta-pacote" and case.why(1)["error"].startswith("falta animation/dist, que não é versionada: rode «npm run build»")
    case.failed["outro"] = "assert 1 == 2"
    assert case.why(1)["cause"] == "teste"


def test_an_error_that_says_nothing_is_read_from_the_output_and_a_real_one_is_never_replaced(tmp_path):
    case = run_log.Case(tmp_path, tmp_path / "saida.txt")
    case.output.write_bytes(D3)
    case.failed = {"a": "test failed", "b": "1 !== 2"}
    assert case.why(1)["cause"] == "teste"
    case.failed = {"a": "test failed"}
    case.output.write_bytes("SyntaxError: Unexpected token\nfim".encode())
    assert (case.why(1)["cause"], case.why(1)["error"]) == ("compilacao", "SyntaxError: Unexpected token")
    case.output.write_bytes("adeus: operável\n".encode("cp850"))
    assert (case.why(1)["cause"], case.why(1)["error"]) == ("nao-identificada", "adeus: operável")


def test_an_older_line_only_tells_time_from_the_rest_and_a_cut_one_is_left_out(tmp_path):
    old = {"asked": 1.0, "suites": {"api": 7}}
    (tmp_path / run_log.OLD_FILE).write_text("\n".join(json.dumps(line) for line in (
        old, {**old, "suites": {"api": 1}}, {**old, "suites": {"api": 0}}, {**old, "suites": {"api": 0}, "nothingRan": ["api"]})) + '\n{"asked": 2, "su', encoding="utf-8")
    assert [line.get("cause") for line in run_log.read(tmp_path)] == ["tempo", "nao-identificada", None, "nada-rodou"]
    assert run_log.read(tmp_path, since=1.5) == []
    before = (tmp_path / run_log.OLD_FILE).read_bytes()
    run_log.Log(tmp_path, tmp_path, {"asked": 3.0, "what": "nova", "suites": {}}).end(0)
    assert run_log.read(tmp_path)[-1]["what"] == "nova" and len(run_log.read(tmp_path)) == 5
    assert (tmp_path / run_log.OLD_FILE).read_bytes() == before         # the older copies cut it: nothing of ours goes there


def test_the_log_and_the_outputs_have_a_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(run_log, "FILE_BYTES", 300)
    monkeypatch.setattr(run_log, "OUTPUT_BYTES", 1000)
    monkeypatch.setattr(run_log, "OUTPUTS_BYTES", 2500)
    for number in range(4):
        log = run_log.Log(tmp_path, tmp_path, {"asked": float(number), "what": "x" * 200, "suites": {}})
        log.case("api").add("começo" + "." * 5000 + "fim")
        os.utime(log.cases["api"].output, (number, time.time() + number)) if number else None
        log.end(1, suites={"api": 1})
    assert [line["asked"] for line in run_log.read(tmp_path)][-1] == 3.0 and (tmp_path / "rodadas-2.old.jsonl").exists()
    left = sorted((tmp_path / run_log.OUTPUTS).iterdir())
    assert len(left) == 2 and all(1000 <= path.stat().st_size < 1100 for path in left)
    assert left[-1].read_text(encoding="utf-8").startswith("começo") and left[-1].read_text(encoding="utf-8").endswith("fim")


def test_a_pass_with_the_slow_test_of_somebody_else_is_told_and_never_reused(ask, monkeypatch, capfd):
    """Its author, over the same tree, would take that «ok» for theirs, and so would --full."""
    monkeypatch.setattr(time_limit, "LIMITS", dict.fromkeys(time_limit.LIMITS, 0.1))
    monkeypatch.setattr(new_tests, "answers_for", lambda *_: False)
    monkeypatch.setattr(new_tests, "time_alone", lambda step, args, slow, *_: slow)
    code = "import time\ndef test_a(): time.sleep(.2)\n"
    assert ask(code) is None and ask.code == 0 and len(ask.line["slowOfOthers"]["amostra"]) == 1
    assert "reprovam o --full" in capfd.readouterr().out
    ask.code = run_tests.main(["--full"])
    assert ask.code == common.TOO_SLOW


# --- whose test it is ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def branch(tmp_path_factory):
    """A branch over a main that has old tests of each language."""
    repo = tmp_path_factory.mktemp("ramo")
    files = {"t/test_a.py": "def test_velho():\n    pass\n\n\n@mark\ndef test_mudado():\n    assert 1\n",
             "t/a.test.ts": "test('velho', () => {\n  um();\n});\ntest('mudado', () => {\n  um();\n});\n",
             "backend/tests/P/A.cs": "namespace N;\npublic class C\n{\n    [Fact]\n    public void Velho()\n    {\n        Um();\n    }\n\n    [Fact]\n    public void Mudado()\n    {\n        Um();\n    }\n}\n"}
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text, encoding="utf-8")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "x")
    git(repo, "checkout", "-qb", "ramo")
    (repo / "t/test_a.py").write_text(files["t/test_a.py"].replace("assert 1", "assert 2") + "\n\ndef test_novo():\n    pass\n", encoding="utf-8")
    (repo / "t/a.test.ts").write_text(files["t/a.test.ts"][::-1].replace(";)(mu", ";)(siod", 1)[::-1], encoding="utf-8")
    (repo / "backend/tests/P/A.cs").write_text(files["backend/tests/P/A.cs"].replace("[Fact]\n    public void Mudado", "[Theory]\n    public void Mudado"), encoding="utf-8")
    git(repo, "commit", "-qam", "y")
    (repo / "t/test_b.py").write_text("def test_velho(): pass\n", encoding="utf-8")       # not even added
    return repo


def test_a_branch_answers_against_the_one_it_was_born_from(tmp_path, monkeypatch):
    """The branch of an agent, born from one of integration that is ahead of main."""
    monkeypatch.delenv(changed_tests.BASE_ENV, raising=False)

    def write(*tests: str) -> None:
        (tmp_path / "test_a.py").write_text("\n\n".join(f"def {test}():\n    pass\n" for test in tests), encoding="utf-8")
        git(tmp_path, "commit", "-qam", tests[-1])

    def head() -> str:
        return changed_tests._git(tmp_path, "rev-parse", "HEAD").strip()

    def mine(*tests: str) -> list[bool | None]:
        changed_tests.branch_base.cache_clear()
        return [changed_tests.changed_here(Timed("test_a.py", test), tmp_path) for test in tests]
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "test_a.py").touch()
    git(tmp_path, "add", ".")
    write("test_main")
    git(tmp_path, "checkout", "-qb", "antigo")
    git(tmp_path, "checkout", "-qb", "integracao")
    write("test_main", "test_pai")
    born = head()
    git(tmp_path, "checkout", "-qb", "agente")
    assert mine("test_main", "test_pai") == [False, False]              # born now, nothing of its own
    write("test_main", "test_pai", "test_meu")
    last = head()
    git(tmp_path, "branch", "irmao", "integracao")
    assert mine("test_main", "test_pai", "test_meu") == [False, False, True]
    git(tmp_path, "checkout", "-q", "integracao")                       # asked from another folder, by the commit
    changed_tests.branch_base.cache_clear()
    assert changed_tests.branch_base(tmp_path, last) == born
    git(tmp_path, "merge", "-q", "agente")
    git(tmp_path, "checkout", "-q", "agente")
    assert mine("test_meu") == [False]                                  # delivered
    write("test_main", "test_pai", "test_meu", "test_novo")
    assert mine("test_meu", "test_novo") == [False, True]
    changed_tests.branch_base.cache_clear()


def test_with_main_alone_only_what_is_not_committed_is_new_and_a_copy_is_told_its_base(tmp_path, monkeypatch):
    monkeypatch.delenv(changed_tests.BASE_ENV, raising=False)
    changed_tests.branch_base.cache_clear()
    code = "def test_main():\n    pass\n"
    (tmp_path / "test_a.py").write_text(code, encoding="utf-8")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "x")
    (tmp_path / "test_a.py").write_text(code + "\n\ndef test_novo():\n    pass\n", encoding="utf-8")
    assert [changed_tests.changed_here(Timed("test_a.py", test), tmp_path) for test in ("test_main", "test_novo")] == [False, True]
    monkeypatch.setenv(changed_tests.BASE_ENV, "a-base-da-pasta-de-origem")
    changed_tests.branch_base.cache_clear()
    assert changed_tests.branch_base(tmp_path) == "a-base-da-pasta-de-origem"
    changed_tests.branch_base.cache_clear()


@pytest.mark.parametrize("group, name, changed", [
    ("t/test_a.py", "test_velho", False), ("t/test_a.py", "test_mudado", True), ("t/test_a.py", "test_novo", True), ("t/test_b.py", "test_velho", True),
    ("t/a.test.ts", "velho", False), ("t/a.test.ts", "mudado", True), ("N.C", "Velho", False), ("N.C", "Mudado", True), ("N.C", "Sumido", None)])
def test_only_the_test_that_the_branch_made_or_changed_is_of_the_branch(branch, group, name, changed):
    assert changed_tests.changed_here(Timed(group, name), branch) is changed
