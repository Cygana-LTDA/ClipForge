"""The parts of the test runner (scripts/testrunner): each one can be read and tested without the others while the imports go one
way, and a change in one calls the tests of who uses it (RUNNER_PARTS, in scripts/suite_map.py). Only the text is read."""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
sys.path.insert(0, str(SCRIPTS))
import suite_map  # noqa: E402

PARTS = {path.stem: path for path in (SCRIPTS / "testrunner").glob("*.py") if path.stem != "__init__"}
TESTS = {path.name: path for path in (SCRIPTS / "tests").glob("test_*.py")}
MOST_LINES = 600


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def imported(text: str) -> set[str]:
    """What a file imports, a program that it writes as text for another process too."""
    return set(re.findall(r"\bimport (\w+)", text)) | set(re.findall(r"^\s*from (\w+)", text, re.M))


def parts_of(text: str) -> set[str]:
    named = re.findall(r"^\s*from testrunner import (?:\(([^)]*)\)|([\w, ]+))", text, re.M)
    return {name for found in named for name in re.findall(r"\w+", "".join(found))}


def circle(uses: dict[str, set[str]]) -> set[str]:
    """The parts that nobody can load alone: each one needs another of them."""
    left = dict(uses)
    while ready := [part for part, needs in left.items() if not needs & left.keys()]:
        for part in ready:
            del left[part]
    return set(left)


def needed(part: str, uses: dict[str, set[str]], texts: dict[str, str], programs: dict[str, set[str]]) -> set[str]:
    """The test files that a change in the part has to call: its own, those of the parts that import it, and the ones that name it
    or test a program that does."""
    own = {f"test_runner_{one}.py" for one, needs in uses.items() if one == part or part in needs} & texts.keys()
    return own | {name for name, text in texts.items()
                  if part in parts_of(text) or any(part in programs.get(program, ()) for program in imported(text))}


def test_the_imports_go_one_way_and_nobody_calls_the_runner_back():
    uses = {part: parts_of(read(path)) for part, path in PARTS.items()}
    assert len(uses) > 15 and not circle(uses), circle(uses)
    back = [part for part, path in PARTS.items() if "run_tests" in imported(read(path)) or "from testrunner." in read(path)]
    assert not back, f"{back}: a part imports the others by module (`from testrunner import x`) and never run_tests"
    beside = {name for path in PARTS.values() for name in imported(read(path)) if (SCRIPTS / f"{name}.py").is_file()}
    back = [name for name in beside if {"run_tests", "testrunner"} & imported(read(SCRIPTS / f"{name}.py"))]
    assert "run_log" in beside and not back, f"{back}: a file beside run_tests.py that the parts use does not use them"
    assert circle({"a": {"b"}, "b": {"a"}, "c": {"a"}, "d": set()}) == {"a", "b", "c"}


def test_no_part_grows_into_the_one_file_there_was():
    long = {path.name: lines for path in (*PARTS.values(), SCRIPTS / "run_tests.py") if (lines := read(path).count("\n")) > MOST_LINES}
    assert not long, f"{long}: over {MOST_LINES} lines; give the second subject a part of its own"


def test_a_change_in_a_part_calls_the_tests_of_who_uses_it():
    uses, texts = {part: parts_of(read(path)) for part, path in PARTS.items()}, {name: read(path) for name, path in TESTS.items()}
    programs = {path.stem: parts_of(read(path)) for path in SCRIPTS.glob("*.py") if path.stem != "run_tests"}
    assert suite_map.RUNNER_PARTS.keys() == PARTS.keys()
    missing = []
    for part, listed in suite_map.RUNNER_PARTS.items():
        called = suite_map.plan_changed([f"scripts/testrunner/{part}.py"])[0]["scripts"]
        assert (called == []) == (listed is None), part
        if listed is not None:
            assert "test_run_tests.py" in called and {name.partition("::")[0] for name in called} <= TESTS.keys()
            missing += [f"{part}: falta {name}" for name in sorted(needed(part, uses, texts, programs) - set(called))]
    assert not missing, "\n".join(missing)
    assert needed("b", {"a": {"b"}, "b": set(), "c": {"a"}}, {"test_runner_a.py": "", "test_runner_c.py": "", "test_x.py": "import prog", "test_y.py": ""},
                  {"prog": {"b"}}) == {"test_runner_a.py", "test_x.py"}


def test_two_parts_at_once_call_the_whole_suite_and_a_part_with_its_own_test_does_not():
    """Their files run one after the other: together they took longer than the whole suite, which runs in parts."""
    ask = lambda *paths: suite_map.plan_changed(list(paths))[0]["scripts"]
    assert ask("scripts/testrunner/lanes.py", "scripts/testrunner/builds.py") == ask("scripts\\testrunner\\lanes.py", "scripts/testrunner/builds.py") == []
    alone = ask("scripts/testrunner/lanes.py")
    assert alone and ask("scripts/testrunner/lanes.py", "scripts/testrunner/lanes.py") == alone
    assert set(ask("scripts/testrunner/lanes.py", "scripts/tests/test_runner_lanes.py")) == {*alone, "test_map_reads.py"}


def test_a_file_of_these_tests_calls_itself_and_the_rest_of_scripts_calls_everything():
    ask = lambda path: suite_map.plan_changed([path])[0]["scripts"]
    for name in TESTS:
        assert ask(f"scripts/tests/{name}") == ([name, "test_map_reads.py"] if name.startswith("test_runner_") else []), name
    assert ask("scripts/run_tests.py") == ask("scripts/tests/runner_support.py") == ask("scripts/tests/conftest.py") == ask("scripts/testrunner/novo.py") == []


def test_the_map_in_the_architecture_is_the_one_of_the_imports():
    section = read(REPO / "docs" / "index.html").partition('id="rodador-por-dentro"')[2].partition("</table>")[0]
    rows = re.findall(r"<tr><td><code>(\w+)</code></td><td>.*?</td><td>(.*?)</td></tr>", section)
    written = {part: set(re.findall(r"<code>(\w+)</code>", uses)) for part, uses in rows}
    assert written == {part: parts_of(read(path)) for part, path in PARTS.items()}


def test_the_architecture_says_where_the_tests_of_a_part_without_a_file_are():
    after = read(REPO / "docs" / "index.html").partition('id="rodador-por-dentro"')[2].partition("</table>")[2].partition("</p>")[0]
    elsewhere = dict(re.findall(r"<code>(\w+)</code> em <code>(test_\w+\.py)</code>", after))
    assert elsewhere.keys() == {part for part in PARTS if f"test_runner_{part}.py" not in TESTS}
    assert set(elsewhere.values()) <= TESTS.keys()
