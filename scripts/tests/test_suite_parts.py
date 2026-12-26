"""Tests for the suites that run in parts (scripts/suite_parts.py, run_tests.py run_parts): every test in one part,
once, and a part that fails, dies, does not start or hides a test makes the run fail with its name."""
from __future__ import annotations

import re
import signal
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import run_tests  # noqa: E402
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
    profile = run_tests.scheduler.MachineProfile(cpu_slots=2)
    for suite, split in run_tests.SPLITS.items():
        one = run_tests.at_once_need(suite, 1, profile)
        assert one.ram_mib >= split.ram_mib / 2 and one.cpu_percent > 0, f"{suite}: a linha é das {split.parts} partes juntas"
        assert run_tests.splits(suite, []) and not run_tests.splits(suite, ["x"])
        steps = [step for step in run_tests.SUITES[suite] if step.tests]
        if steps[0].kind == "pytest":
            files = suite_parts.test_files(run_tests.ROOT / steps[0].target, run_tests.ROOT)
            assert {file for group in split.together for file in group} <= set(files), suite
        for name in split.by_method:
            assert any(f"class {name}" in f.read_text(encoding="utf-8-sig") for f in (run_tests.ROOT / steps[0].target).parent.glob("*.cs")), name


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
    monkeypatch.setitem(run_tests.SUITES, "amostra", (run_tests.Step("pytest", "testes"),))
    monkeypatch.setitem(run_tests.SPLITS, "amostra", run_tests.Split(3, 100, 5, ceiling_mib=1024))
    env = run_tests.child_env(sys.executable)
    return lambda quick=False, args=(), at_once=3: run_tests.run_suite("amostra", list(args), sys.executable, run_tests.DEFAULT_RAM_MIB, env, None,
                                                            root=tmp_path, quick=quick, at_once=at_once)


def test_the_parts_are_the_suite_or_the_run_fails(suite, tmp_path, monkeypatch, capfd):
    assert suite() == 0
    out = capfd.readouterr().out
    assert "os 3 testes da lista rodaram uma vez cada, em 3 partes" in out
    assert set(run_tests.part_seconds("amostra", False)) == {f"testes/test_{x}.py" for x in "abc"}      # the next balance
    # a file that no part received
    with monkeypatch.context() as m:
        m.setattr(suite_parts, "test_files", lambda *a: ["testes/test_a.py", "testes/test_b.py"])
        assert suite() == run_tests.PARTS_DIFFER
    assert "não rodaram em nenhuma parte: testes/test_c.py::test_test_c" in capfd.readouterr().out
    # one fails, one ends in the middle saying that all is well: the names, and the log of each
    script(tmp_path / "testes", "test_a.py", "def test_a(): assert 1 == 2")
    script(tmp_path / "testes", "test_b.py", "import os\ndef test_um(): pass\ndef test_dois(): os._exit(0)")
    assert suite() == 1
    out = capfd.readouterr().out
    assert "assert 1 == 2" in out and re.search(r"FALHARAM parte \d de 3\. O registro", out)
    assert "1 teste(s) não rodaram em nenhuma parte: testes/test_b.py::test_dois" in out


@pytest.mark.parametrize("at_once", [1, 2])
def test_the_suite_is_divided_by_the_parts_that_run_together(suite, monkeypatch, at_once):
    """One more than fits would wait for a place and be a second wave: 3 of the 4 parts of the api, 301 s (25/12/2026)."""
    opened = []

    def run_parts(name, parts, together, cwd, ram_mib, peaks):
        opened.append((len([part for part in parts if not part.quiet]), together, ram_mib))
        return real(name, parts, together, cwd, ram_mib, peaks)

    real = run_tests.run_parts
    monkeypatch.setattr(run_tests, "run_parts", run_parts)
    assert suite(at_once=at_once) == 0
    # a single part is the whole suite, under the ceiling of the run
    assert opened == [(at_once, at_once, 1024 if at_once > 1 else run_tests.DEFAULT_RAM_MIB)]


@pytest.mark.parametrize("at_once", [1, 3])
def test_the_dotnet_suite_too(tmp_path, monkeypatch, at_once):
    tests, opened = [f"N.C{n}.T" for n in range(6)], []

    def run_process(cmd, *_):
        for path in [arg.partition(":")[2] for arg in cmd if arg.startswith("--ListTestsTargetPath:")]:
            Path(path).write_text("\n".join(tests), encoding="utf-8")
        return 0

    def run_parts(name, parts, together, *_):
        opened.append((len(parts), together, sum("--filter" in part.cmd for part in parts)))
        return {part.name: 1 for part in parts}

    monkeypatch.setattr(run_tests, "run_process", run_process)
    monkeypatch.setattr(run_tests, "run_parts", run_parts)
    monkeypatch.setattr(run_tests, "before_the_build", lambda *_: None)
    assert run_tests.run_suite("api", [], None, 0, {}, None, root=tmp_path, at_once=at_once) == 1
    assert opened == [(at_once, at_once, at_once if at_once > 1 else 0)]


def test_a_focused_run_opens_no_parts(suite, monkeypatch):
    monkeypatch.setattr(run_tests, "run_parts", lambda *a, **k: pytest.fail("abriu partes"))
    assert suite(args=["testes/test_a.py::test_test_a"]) == 0


def test_the_quick_level_of_a_suite_in_parts(suite, tmp_path, monkeypatch, capfd):
    script(tmp_path / "testes", "test_b.py", "import pytest\n@pytest.mark.render\ndef test_x(): assert False\n@pytest.mark.render\ndef test_y(): assert False")
    env = run_tests.child_env(sys.executable) | {run_tests.DESELECTED_ENV: str(tmp_path / "fora")}
    assert run_tests.run_suite("amostra", [], sys.executable, 0, env, None, root=tmp_path, quick=True, at_once=3) == 0
    assert (tmp_path / "fora").read_text().split() == ["2"]
    assert "os 4 testes da lista" in capfd.readouterr().out


def test_never_more_parts_together_than_what_fits_even_after_the_listing_ends(tmp_path):
    """The listing is one more process, not one more place: a second part once started when it ended (24/12/2026)."""
    log = tmp_path / "quando.txt"
    code = f"import time; f=open({str(log)!r}, 'a'); f.write('+'); f.flush(); time.sleep(0.6); f.write('-')"
    parts = [run_tests.Part("lista", [sys.executable, "-c", "pass"], tmp_path / "lista.log", dict(os.environ), quiet=True)]
    parts += [run_tests.Part(f"p{n}", [sys.executable, "-c", code], tmp_path / f"p{n}.log", dict(os.environ)) for n in range(3)]
    assert set(run_tests.run_parts("amostra", parts, 1, tmp_path, 0, run_tests.Peaks()).values()) == {0}
    assert log.read_text() == "+-" * 3


def test_a_part_that_does_not_start_fails_and_the_others_go_on(tmp_path, capfd):
    ok = run_tests.Part("parte 2 de 2", [sys.executable, "-c", "print('rodei')"], tmp_path / "2.log", run_tests.child_env())
    lost = run_tests.Part("parte 1 de 2", [str(tmp_path / "nada.exe")], tmp_path / "1.log", run_tests.child_env())
    assert run_tests.run_parts("amostra", [lost, ok], 1, tmp_path, 0, run_tests.Peaks()) == {"parte 1 de 2": 1, "parte 2 de 2": 0}
    out = capfd.readouterr().out
    assert "parte 1 de 2: NÃO COMEÇOU" in out and "rodei" in out


RUNNER = """
    import signal, sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    import run_tests
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    here = Path(sys.argv[3])
    parts = [run_tests.Part(f"parte {n}", [sys.executable, sys.argv[2], str(here / f"pids{n}"), "120"], here / f"{n}.log",
                            run_tests.child_env()) for n in (1, 2)]
    try:
        run_tests.run_parts("amostra", parts, 2, here, 0, run_tests.Peaks())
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
