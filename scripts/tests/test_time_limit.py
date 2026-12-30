"""Tests for the time limit of new tests (scripts/time_limit.py and the runner's limit_new_tests)."""
from __future__ import annotations

import gc
import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from testrunner import common, execution, new_tests, rendering, suite_run  # noqa: E402
import changed_tests  # noqa: E402
import suite_map  # noqa: E402
import time_limit  # noqa: E402
from runner_support import own_root, script  # noqa: E402,F401
from time_limit import Timed, case_mark  # noqa: E402

OLD = {"t/test_a.py": {"test_velho": [], "test_casos": [case_mark("[1]"), case_mark("[2]")], "test_mudou": []},
       "N.Classe": {"Velho": [], "Na_hora": None}, "a/x.test.ts": {"grupo > velho": []}}


@pytest.fixture
def rules(monkeypatch, tmp_path):
    """slow(group, name, seconds or {case: seconds}, exceptions, renamed) -> the tests over the limit."""
    monkeypatch.setattr(time_limit, "existing", lambda: OLD)

    def slow(group, name, cases, written=(), renamed=None, kind=time_limit.LOGIC, slower=1.0):
        monkeypatch.setattr(time_limit, "exceptions", lambda: ({item["test"]: item for item in written}, renamed or {}))
        cases = cases if isinstance(cases, dict) else {"": cases}
        return time_limit.too_slow([Timed(group, name, cases, kind)], tmp_path, None, slower)
    return slow


def test_a_slow_machine_has_more_time_up_to_a_ceiling():
    unit = time_limit.YARDSTICK_S
    assert [time_limit.slowness(before * unit, after * unit) for before, after in ((0.5, 1), (1, 2), (9, 1))] == [1, 2, 4]


def test_only_a_new_test_has_a_limit_and_each_kind_its_own(rules):
    assert not rules("t/test_a.py", "test_velho", 99) and not rules("N.Classe", "Velho", 99) and not rules("a/x.test.ts", "grupo > velho", 99)
    assert rules("t/test_a.py", "test_novo", 1.1) and not rules("t/test_a.py", "test_novo", 0.9)
    assert rules("N.Classe", "Novo", 1.1) and rules("a/x.test.ts", "grupo > novo", 1.1)
    assert not rules("t/test_a.py", "test_novo", 2.9, kind=time_limit.PROCESS) and rules("t/test_a.py", "test_novo", 3.1, kind=time_limit.PROCESS)
    assert not rules("t/test_a.py", "test_novo", 14, kind=time_limit.RENDER) and rules("t/test_a.py", "test_novo", 16, kind=time_limit.RENDER)
    assert not rules("t/test_a.py", "test_novo", 1.5, slower=2)            # a full machine, or a slow one


def test_more_cases_are_not_free_and_other_texts_of_the_old_ones_are_not_new(rules):
    assert not rules("t/test_a.py", "test_casos", {"[1]": 5, "[2]": 5})
    assert not rules("t/test_a.py", "test_casos", {"[um]": 5, "[dois]": 5})                     # the same two, renamed
    assert rules("t/test_a.py", "test_casos", {"[1]": 5, "[2]": 5, "[3]": 5})[0].seconds == 5   # only the one it gained
    assert not rules("t/test_a.py", "test_casos", {"[1]": 5, "[2]": 5, "[3]": 0.1})
    assert not rules("t/test_a.py", "test_casos", {"[a]": 5, "[b]": 5, "[c]": 0.1})             # which is new? the doubt is theirs
    assert rules("t/test_a.py", "test_velho", {"[1]": 5, "[2]": 5})                             # it had one case
    assert rules("t/test_a.py", "test_novo", {f"[{n}]": 0.2 for n in range(6)})                 # a new one answers for all
    assert not rules("N.Classe", "Na_hora", {"(x: 1)": 5, "(x: 2)": 5})


def test_a_test_with_a_case_for_each_piece_answers_for_its_slowest_new_one(rules, monkeypatch, tmp_path):
    monkeypatch.setattr(time_limit, "per_piece", lambda: {"t/test_a.py::test_casos": "um caso por som", "t/test_a.py::test_novo": "um caso por som"})
    assert not rules("t/test_a.py", "test_novo", {f"[{n}]": 0.9 for n in range(70)})            # many new pieces, and none is slow
    found, = rules("t/test_a.py", "test_novo", {"[a]": 0.9, "[b]": 1.2, "[c]": 0.9})
    assert found.seconds == 1.2 and "o limite é 1,0 s, contado por peça do acervo: este é o tempo da mais lenta" in time_limit.advice(found, 1.1)[1]
    assert not rules("t/test_a.py", "test_casos", {"[1]": 5, "[2]": 5, "[3]": 0.9, "[4]": 0.9})
    assert rules("t/test_a.py", "test_casos", {"[1]": 5, "[2]": 5, "[3]": 0.9, "[4]": 1.2})[0].seconds == 1.2
    # The budget of a phase is of them all: whoever brings many pieces hears how long they take together.
    assert time_limit.new_seconds([Timed("t/test_a.py", "test_novo", {"[a]": 20, "[b]": 15})], ["t/test_a.py"], tmp_path) == 35


def test_a_test_that_moved_is_the_same_and_one_with_another_name_needs_the_line(rules, tmp_path):
    (tmp_path / "t").mkdir()
    old = script(tmp_path / "t", "test_a.py", "def test_mudou(): pass")
    assert rules("t/test_b.py", "test_mudou", 9)                            # a copy: the old one is still there
    renamed = {"t/test_a.py::test_outro_nome": "t/test_a.py::test_mudou"}
    assert rules("t/test_a.py", "test_outro_nome", 9, renamed=renamed)      # the same
    old.write_text("def test_outro_nome(): pass", encoding="utf-8")
    assert not rules("t/test_b.py", "test_mudou", 9)
    assert not rules("t/test_a.py", "test_outro_nome", 9, renamed=renamed)
    assert rules("t/test_a.py", "test_outro_nome", 9)
    assert rules("t/test_a.py", "test_outro_nome", 9, renamed={"t/test_a.py::test_outro_nome": "t/test_a.py::test_nunca_houve"})


def test_the_budget_of_a_phase_does_not_count_a_test_that_only_moved(rules, tmp_path):
    """The tests of the runner went to files of their own, and 39 s of old ones were announced as new (27/12/2026)."""
    rules("t/test_a.py", "test_velho", 0)                                   # no exception and no other name
    (tmp_path / "t").mkdir()
    old = script(tmp_path / "t", "test_a.py", "def test_mudou(): pass")
    ran = [Timed("t/test_b.py", "test_mudou", {"": 9}), Timed("t/test_b.py", "test_novo", {"": 2}), Timed("t/test_c.py", "test_alheio", {"": 5})]
    budget = lambda: time_limit.new_seconds(ran, ["t/test_b.py"], tmp_path)
    assert budget() == 11                                                   # a copy: the old one is still there
    old.write_text("", encoding="utf-8")
    assert budget() == 2


def test_an_exception_needs_its_limit_and_its_reason(rules):
    item = {"test": "t/test_a.py::test_novo", "limitS": 5, "reason": "só o arquivo inteiro mostra o corte"}
    ask = lambda seconds, **change: rules("t/test_a.py", "test_novo", seconds, written=[{**item, **change}])
    assert not ask(4.9) and ask(5.1)[0].limit == 5
    assert "sem motivo" in ask(4, reason=" ")[0].problem and "limitS" in ask(4, limitS="5")[0].problem
    text = "\n".join(time_limit.advice(ask(4, reason="")[0], 3.5))
    assert "t/test_a.py::test_novo" in text and "4,0 s na rodada e 3,5 s sozinho; o limite é 1,0 s" in text and "exceptions.json" in text
    assert "somados" not in text
    cases = time_limit.Slow(Timed("t/test_a.py", "test_novo", {"[a]": .6, "[b]": .6}), 1.2, 1)
    assert "o limite é 1,0 s, somados os 2 casos dele" in time_limit.advice(cases, 1.1)[1] and "somados os 2 casos dele" in time_limit.not_yours([cases])[1]


def test_the_versioned_files_hold():
    assert time_limit.sha_of(time_limit.EXISTING) == time_limit.EXISTING_SHA, \
        "existing.json é a lista de 24/12/2026 e não cresce: para dar mais tempo a um teste, escreva a exceção em exceptions.json"
    written, renamed = time_limit.exceptions()
    assert {name: problem for name, item in written.items() if (problem := time_limit.problem_of(item))} == {}
    for test, reason in time_limit.per_piece().items():
        group, name = time_limit.split_name(test)
        assert reason.strip() and time_limit.still_there(group, name, common.ROOT), f"perPiece: {test} não existe ou está sem motivo"
    for new, was in renamed.items():
        group, name = time_limit.split_name(was)
        assert name in time_limit.existing().get(group, {}) and not time_limit.still_there(group, name, common.ROOT), f"{new}: {was}"


def test_the_kind_of_a_dotnet_test_comes_from_its_source(tmp_path):
    folder = tmp_path / "backend/tests/P"
    folder.mkdir(parents=True)
    trait = rendering.RENDER_TRAIT
    script(folder, "A.cs", f"public class Mista\n{{\n    [Fact]\n    {trait}\n    public async Task Desenha()\n    {{ }}\n    [Fact]\n    public void Soma() {{ }}\n}}\n")
    script(folder, "B.cs", f"{trait}\npublic sealed class Toda\n{{\n    [Fact]\n    public void Uma() {{ }}\n}}\npublic class Chama {{ void X() => Process.Start(\"a\"); }}\n")
    kind = lambda owner, name: time_limit.dotnet_kind(Timed(f"N.{owner}", name), tmp_path)
    assert (kind("Mista", "Desenha"), kind("Mista", "Soma"), kind("Toda", "Uma")) == (time_limit.RENDER, time_limit.LOGIC, time_limit.RENDER)
    assert (kind("Chama", "X"), kind("NaoExiste", "X")) == (time_limit.PROCESS, time_limit.LOGIC)


def test_a_partial_class_is_read_in_all_its_files(tmp_path):
    """The mark was in the second file, and a render test was charged as one of logic (24/12/2026)."""
    folder = tmp_path / "backend/tests/P"
    folder.mkdir(parents=True)
    part = lambda body, mark="", space="N": f"namespace {space};\n{mark}public partial class Grande\n{{\n{body}}}\n"
    test = lambda name, mark="": f"    [Fact]\n{mark}    public void {name}() {{ }}\n"
    script(folder, "A.cs", part(test("Soma")))
    script(folder, "B.cs", part(test("Desenha", f"    {rendering.RENDER_TRAIT}\n") + "    // ffmpeg\n" + test("Chama")))
    script(folder, "C.cs", part(test("Soma"), f"{rendering.RENDER_TRAIT}\n", "Outro"))         # another class of that name
    kind = lambda name, space="N": time_limit.dotnet_kind(Timed(f"{space}.Grande", name), tmp_path)
    assert (kind("Desenha"), kind("Chama"), kind("Soma")) == (time_limit.RENDER, time_limit.PROCESS, time_limit.LOGIC)
    assert kind("Soma", "Outro") == time_limit.RENDER
    assert time_limit.still_there("N.Grande", "Chama", tmp_path) and not time_limit.still_there("N.Grande", "Saiu", tmp_path)


def test_an_old_node_test_whose_name_the_code_puts_together_is_still_old(rules, tmp_path, monkeypatch):
    """«desempenho: draft …» is 'desempenho: ' in the list: three old tests failed the run as new ones (24/12/2026)."""
    file = "a/y.test.mjs"
    monkeypatch.setitem(OLD, file, {"desempenho: ": [], "grupo > quadro ${n} de ${total} (GPU)": []})
    (tmp_path / "a").mkdir()
    script(tmp_path / "a", "y.test.mjs", "test('desempenho: ' + p, f); test(`quadro ${n} de ${total} (GPU)`, f); test('desempenho: novo', f);\n")
    assert not rules(file, "desempenho: draft", 99) and not rules(file, "grupo > quadro 3 de 9 (GPU)", 99)
    assert rules(file, "desempenho: novo", 99) and rules(file, "outro: draft", 99) and rules(file, "grupo > quadro 3 de 9 (CPU)", 99)


def test_a_trx_gives_the_cases_of_each_method(tmp_path):
    trx = tmp_path / "r.trx"
    trx.write_text('<TestRun xmlns="x"><Results><UnitTestResult testId="1" testName="N.C.M(x: 1)" duration="00:00:02.5"/>'
                   '<UnitTestResult testId="2" testName="N.C.M(x: 2)" duration="00:00:01"/></Results><TestDefinitions>'
                   + "".join(f'<UnitTest id="{i}"><TestMethod className="N.C" name="M"/></UnitTest>' for i in (1, 2))
                   + "</TestDefinitions></TestRun>", encoding="utf-8")
    (test,) = time_limit.read_trx(trx)
    assert (test.test, test.cases) == ("N.C.M", {"(x: 1)": 2.5, "(x: 2)": 1.0}) and not test.failed and not test.skipped
    text = trx.read_text(encoding="utf-8")
    trx.write_text(text.replace("testName", 'outcome="Failed" testName', 1).replace('testId="2"', 'outcome="NotExecuted" testId="2"'),
                   encoding="utf-8")
    (test,) = time_limit.read_trx(trx)
    assert test.failed and test.skipped == {"(x: 2)"}


def test_the_second_dotnet_measurement_leaves_out_the_cold_start_and_nothing_else(tmp_path):
    """3.4 s by itself, 0.87 s in the whole suite: the first test of the process paid for the database and the JIT."""
    def alone(*seconds, case="(x: 1)"):
        rows = "".join(f'<UnitTestResult testId="1" testName="N.C.M{case}" startTime="2026-12-25T08:00:0{at}" duration="00:00:{took:07.4f}"/>'
                       for at, took in reversed(list(enumerate(seconds))))          # a TRX is in no order
        (tmp_path / "r.trx").write_text(f'<TestRun xmlns="x"><Results>{rows}</Results><TestDefinitions><UnitTest id="1">'
                                        '<TestMethod className="N.C" name="M"/></UnitTest></TestDefinitions></TestRun>', encoding="utf-8")
        (test,) = time_limit.read_trx(tmp_path / "r.trx", twice=True)
        return round(sum(test.cases.values()), 2)
    assert alone(3.4, 0.87) == 0.87
    assert alone(6.0, 5.9) == 5.9                       # slow, cold or warm
    assert alone(9.0, 0.1) == 6.0                       # slow once and kept: only the start of a process is forgiven
    assert alone(3.4) == 3.4                            # an older test project runs it once
    assert time_limit.warm_seconds([("1", "a", 2.0), ("2", "b", 0.5), ("3", "a", 0.4), ("4", "b", 0.5)]) == {"a": 0.4, "b": 0.5}


@pytest.mark.parametrize("code", [0, 1])
def test_a_dotnet_program_that_fails_without_naming_a_test_blames_the_ones_it_ran(tmp_path, monkeypatch, code):
    own_root(tmp_path)
    monkeypatch.setattr(execution, "run_process", lambda cmd, cwd, env, *_: code if env[time_limit.TWICE_ENV] == "1" else 9)
    monkeypatch.setattr(time_limit, "read_trx", lambda _, twice: [Timed("N.C", "M", {"": 0.1})])
    (test,) = new_tests.time_alone(suite_map.Step("dotnet", "a.csproj"), [], [Timed("N.C", "M")], None, 0, {}, tmp_path, "geral")
    assert test.failed == bool(code)


# --- the runner ---------------------------------------------------------------------------------

@pytest.fixture
def sample(tmp_path, monkeypatch):
    """run(kind, file, code, exceptions) -> exit code of a suite of that one file, with a limit of 0.2 s."""
    own_root(tmp_path)
    (tmp_path / "t").mkdir()
    monkeypatch.setattr(time_limit, "existing", lambda: OLD)
    monkeypatch.setattr(time_limit, "LIMITS", dict.fromkeys(time_limit.LIMITS, 0.2))
    monkeypatch.setattr(time_limit, "slowness", lambda *_: 1.0)             # a sleep is not slower on a full machine

    def run(kind, file, code, written=(), parts=0, touched=(), again=False):
        if not again:                       # each process costs half a second: only one test measures twice for real
            monkeypatch.setattr(new_tests, "time_alone", lambda step, args, slow, *_: slow)
        monkeypatch.setattr(time_limit, "exceptions", lambda: ({item["test"]: item for item in written}, {}))
        script(tmp_path / "t", file, code)
        monkeypatch.setitem(suite_map.SUITES, "amostra", (suite_map.Step(kind, "t" if kind == "pytest" else f"t/{file}"),))
        if parts:
            monkeypatch.setitem(suite_map.SPLITS, "amostra", suite_map.Split(parts, 100, 5, ceiling_mib=1024))
        run.peaks = execution.Peaks()
        return suite_run.run_suite("amostra", [], sys.executable, 0, common.child_env(sys.executable), None, root=tmp_path,
                                   peaks=run.peaks, touched=list(touched), at_once=parts or 1)
    return run


SLOW = "import time\ndef test_velho(): time.sleep(.3)\ndef test_rapido(): pass\ndef test_lento(): time.sleep(.3)\n"


def test_a_slow_new_test_fails_the_run(sample, capfd):
    code = SLOW
    assert sample("pytest", "test_a.py", code, touched=["t/test_a.py"]) == common.TOO_SLOW
    out = capfd.readouterr().out
    assert "teste novo lento: t/test_a.py::test_lento" in out and out.count("teste novo lento") == 1
    assert 0.3 <= sample.peaks.new_tests_s < 0.6                            # the budget counts the new ones


def test_a_slow_test_of_somebody_else_is_a_warning_and_is_not_measured_again(sample, monkeypatch, capfd):
    real = suite_run.run_suite
    monkeypatch.setattr(suite_run, "run_suite", lambda *args, **more: real(*args, **more, mine=lambda test: test.name != "test_lento"))
    assert sample("pytest", "test_a.py", SLOW + "def test_meu(): time.sleep(.3)\n") == common.TOO_SLOW
    out = capfd.readouterr().out
    assert "aviso: teste acima do limite" in out and "t/test_a.py::test_lento: 0,3 s, limite de 0,2 s" in out
    assert "1 teste(s) novo(s) acima do limite de tempo; meço de novo, sozinho(s): t/test_a.py::test_meu" in out
    assert "teste novo lento: t/test_a.py::test_meu" in out and "teste novo lento: t/test_a.py::test_lento" not in out


@pytest.mark.parametrize("changed, asked, answers", [
    (False, [], False),                         # it was in main as it is: slow because of the code, or of a merge
    (False, ["t/test_a.py"], False),            # another test of the file changed
    (True, [], True), (None, [], True),         # in doubt it does
    (True, ["t/test_a.py"], True), (True, ["t/test_b.py"], False)])     # of another agent of the same branch
def test_who_answers_for_a_slow_test(monkeypatch, changed, asked, answers):
    monkeypatch.setattr(changed_tests, "changed_here", lambda *_: changed)
    assert new_tests.answers_for(Timed("t/test_a.py", "test_x"), asked) is answers


def test_a_run_stopped_in_the_middle_leaves_no_folder(sample, tmp_path, monkeypatch):
    def stopped(*_):
        assert list(place.iterdir())
        raise KeyboardInterrupt
    (place := tmp_path / "temp").mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(place))
    monkeypatch.setattr(execution, "run_process", stopped)
    with pytest.raises(KeyboardInterrupt) as error:
        sample("pytest", "test_a.py", SLOW)
    error.value.__traceback__ = None            # what still held the run
    del error
    gc.collect()
    assert not list(place.iterdir())


def test_an_exception_lets_it_pass(sample):
    assert sample("pytest", "test_a.py", SLOW, [{"test": "t/test_a.py::test_lento", "limitS": 9, "reason": "motivo"}]) == 0


def test_in_parts_too(sample, capfd):
    assert sample("pytest", "test_a.py", SLOW, parts=2) == common.TOO_SLOW
    assert "teste novo lento: t/test_a.py::test_lento" in capfd.readouterr().out


def test_a_full_machine_does_not_fail_a_test(sample, tmp_path, capfd):
    once = f"import time, pathlib\ndef test_a():\n  p = pathlib.Path({str(tmp_path / 'ja')!r})\n  if not p.exists(): p.touch(); time.sleep(.3)\n"
    assert sample("pytest", "test_b.py", once, again=True) == 0
    assert "dentro do limite" in capfd.readouterr().out


def test_what_breaks_at_once_the_second_time_is_an_error_not_a_quick_test(sample, tmp_path, capfd):
    script(tmp_path / "t", "test_b.py", "import pytest\ndef test_a(): assert False\ndef test_c(): pytest.skip()\n")
    slow = [Timed("t/test_b.py", name, {"": 9}, time_limit.PROCESS) for name in ("test_a", "test_c")]
    step, env = suite_map.Step("pytest", "t"), common.child_env(sys.executable)
    assert new_tests.limit_new_tests("amostra", step, [], slow, sys.executable, 0, env, tmp_path, "geral", execution.Peaks(), []) == 1
    out = capfd.readouterr().out
    for test, said in (("test_a", "falhou"), ("test_c", "foi pulado")):
        assert f"ERRO na segunda medição: t/test_b.py::{test}\n" in out and f"passou na rodada e {said}" in out
    assert "dentro do limite" not in out and "teste novo lento" not in out


def test_only_what_passed_twice_has_a_time():
    ok, bad = Timed("N.C", "M", {"": 5}), Timed("N.C", "M", {"": 0.1}, failed=True)
    partly = Timed("N.C", "M", {"(1)": 0, "(2)": 5}, skipped={"(1)"})
    assert time_limit.broken([ok], [ok]) == {} == time_limit.broken([partly], [partly])      # skipped in the run too
    assert time_limit.broken([ok], [bad]) == {"N.C.M": "falhou"} and time_limit.broken([ok], [partly]) == {"N.C.M": "foi pulado"}
    assert time_limit.broken([ok], []) == {"N.C.M": "não apareceu no resultado"}


def test_a_failure_is_not_tried_again(sample, capfd):
    assert sample("pytest", "test_b.py", "import time\ndef test_a(): time.sleep(.3); assert False\n") == 1
    assert "meço de novo" not in capfd.readouterr().out


def test_what_several_tests_share_is_not_the_time_of_the_first(sample, tmp_path):
    script(tmp_path / "t", "conftest.py", "import pytest, time\n@pytest.fixture(scope='session')\ndef caro(): time.sleep(.3)\n")
    assert sample("pytest", "test_b.py", "def test_a(caro): pass") == 0


def test_what_a_new_file_prepares_is_its_time(sample):
    here = "import pytest, time\n@pytest.fixture(scope='module')\ndef daqui(): time.sleep(.3)\ndef test_novo(daqui): pass\n"
    assert sample("pytest", "test_b.py", here) == common.TOO_SLOW


def test_what_an_old_file_already_prepared_is_not_of_a_new_test(sample):
    here = "import pytest, time\n@pytest.fixture(scope='module')\ndef daqui(): time.sleep(.3)\ndef test_novo(daqui): pass\n"
    assert sample("pytest", "test_a.py", here) == 0


@pytest.mark.skipif(shutil.which("node") is None, reason="sem node")
def test_node_too_with_the_names_above_the_test(sample, capfd):
    code = ("import {{ describe, test }} from 'node:test'; const wait = ms => new Promise(r => setTimeout(r, ms));\n"
            "describe('grupo', () => {{ test('{0}', async () => {{ await wait(300); }}); test('rápido', () => {{}}); }});\n")
    assert sample("node", "x.test.mjs", code.format("lento")) == common.TOO_SLOW
    out = capfd.readouterr().out
    assert "teste novo lento: t/x.test.mjs::grupo > lento" in out and out.count("teste novo lento") == 1


@pytest.fixture
def node_alone(tmp_path):
    """alone({file: code}, tests) -> what the second measurement read, by test, and how many programs it took."""
    if shutil.which("node") is None:
        pytest.skip("sem node")
    own_root(tmp_path)
    (tmp_path / "t").mkdir()

    def alone(files: dict[str, str], *names: str, **env: str):
        for file, code in files.items():
            script(tmp_path / "t", file, "import { describe, test } from 'node:test';\n" + code)
        chosen = [Timed(*time_limit.split_name(name)) for name in names]
        return {test.test: test for test in new_tests.time_alone(suite_map.Step("node", "t/*.mjs"), [], chosen, None, 0,
                                                                 {**common.child_env(sys.executable), **env}, tmp_path, "geral")}
    return alone


BREAKS = "throw new Error('não era para rodar')"


def test_node_runs_only_the_chosen_test_of_each_file(node_alone):
    name = "soma (ação) 1.5x [a|b]? $"
    of = lambda other: f"describe('grupo', () => {{ test('{name}', () => {{}}); test('{other}', () => {{ {BREAKS}; }}); }});\n"
    found = node_alone({"a.mjs": of("outro") + f"test('solto > maior', () => {{}});\ntest('par', () => {{ {BREAKS}; }});",
                        "b.mjs": f"test('par', () => {{}});\ntest('solto > maior', () => {{ {BREAKS}; }});"},
                       f"t/a.mjs::grupo > {name}", "t/a.mjs::solto > maior", "t/b.mjs::par")
    assert set(found) == {f"t/a.mjs::grupo > {name}", "t/a.mjs::solto > maior", "t/b.mjs::par"}
    assert not any(test.failed for test in found.values())


def test_a_test_made_by_another_is_measured_with_the_whole_file(node_alone):
    """node filters the outer one out, ends well and calls the file itself a test that passed."""
    chosen = Timed("t/a.mjs", "pai > filho")
    found = node_alone({"a.mjs": "test('pai', async t => { await t.test('filho', () => {}); });\ntest('vizinho', () => {});"}, chosen.test)
    assert {"t/a.mjs::pai", "t/a.mjs::vizinho"} == set(found)                    # the outer one answers for it
    found = node_alone({"a.mjs": "test('pai', async t => { await t.test('filho', () => {}); });\ntest('vizinho', () => {});"}, "t/a.mjs::pai")
    assert set(found) == {"t/a.mjs::pai"}


def test_each_repetition_of_the_renderer_test_writes_in_a_folder_of_its_own(node_alone, tmp_path):
    """The renderer refuses a work folder that is not empty: 18 tests passed and the second measurement said they failed."""
    first = tmp_path / "saida"
    (first / "draft").mkdir(parents=True)                                       # what the run itself left there
    code = "const {{ mkdirSync }} = await import('node:fs');\ntest('{0}', () => {{ mkdirSync(process.env.%s + '/draft'); }});" % new_tests.RENDER_OUT_ENV
    code = code.replace("mkdirSync(process", "mkdirSync(process.env.%s); mkdirSync(process" % new_tests.RENDER_OUT_ENV)
    found = node_alone({"a.mjs": code.format("a"), "b.mjs": code.format("b")}, "t/a.mjs::a", "t/b.mjs::b", **{new_tests.RENDER_OUT_ENV: str(first)})
    assert not any(test.failed for test in found.values()) and len(found) == 2
    assert sorted(folder.name for folder in tmp_path.glob("saida*")) == ["saida", "saida-2", "saida-3"]


def test_a_node_test_that_breaks_at_once_is_told_as_a_failure(node_alone):
    found = node_alone({"a.mjs": f"test('a', () => {{ {BREAKS}; }});\ntest('b', {{ skip: true }}, () => {{}});"}, "t/a.mjs::a", "t/a.mjs::b")
    assert found["t/a.mjs::a"].failed and found["t/a.mjs::b"].skipped == {""} and not found["t/a.mjs::b"].failed
