"""testrunner/timing.py: how long a request should take."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import builds, common, reserves, timing  # noqa: E402
import suite_map  # noqa: E402
import time_limit  # noqa: E402


def test_golden_sets_are_expected_to_take_what_each_one_took():
    expected = lambda *args: timing.expected_seconds({"animation-golden": list(args)}, False)
    reserves.keep_seconds("animation-golden", ["--suite", "story"], False, 15, 0)
    assert expected("--suite", "nova") == timing.GOLDEN_SET_S
    assert expected("--suite", "story,nova,story", "--update") == 15 + timing.GOLDEN_SET_S
    assert expected("--suite", "story,nova", "--jobs", "2") == 15               # never less than the longest one
    assert expected("--suite", "nova", "--frames", ",".join("1" * 100)) == 100 * timing.GOLDEN_FRAME_S
    assert expected("--jobs", "2") == expected() == suite_map.SUITE_SECONDS["animation-golden"][1]


def timed(group: str, **tests: float) -> list:
    return [time_limit.Timed(group, name.removesuffix("_render"), {"": seconds}, "render" if name.endswith("_render") else "logic")
            for name, seconds in tests.items()]


def foresee(suite: str, *args: str) -> tuple[float, bool]:
    seconds, guess = timing.foresee(suite, list(args), False)
    return seconds - (timing.START_S[suite_map.SUITES[suite][-1 if suite != "animation" else 1].kind]), guess


def test_a_dotnet_filter_is_expected_to_take_the_tests_it_chooses(monkeypatch):
    """404 s of `Sequence|Editing|Montage` went in as 30 (24/12/2026)."""
    monkeypatch.setattr(builds, "compiles", lambda *a: False)
    timing.keep_test_seconds("api", [*timed("N.SequenceMontageTests", Um=300, Dois_render=60), *timed("N.EditingTests", Tres=40), *timed("N.Outra", Quatro=9)], True)
    ask = lambda expression: foresee("api", "--filter", expression)
    assert ask("FullyQualifiedName~Sequence|FullyQualifiedName~Editing") == (360, False)    # two classes at a time, never less than one
    assert ask("FullyQualifiedName~Sequence&Category!=Render") == (300, False)
    assert ask("(FullyQualifiedName~Editing|ClassName=N.Outra)&FullyQualifiedName!~Quatro") == (40, False)
    assert ask("Name=Tres") == ask("editingtests") == (40, False)
    assert ask("FullyQualifiedName~Editing|FullyQualifiedName~Nova")[1]             # one of the two was never timed
    assert ask("FullyQualifiedName~(")[1] and ask("Name=")[1]                       # nor is what does not parse


def test_a_class_counts_by_the_last_run_in_parts_until_its_tests_are_timed(monkeypatch):
    monkeypatch.setattr(builds, "compiles", lambda *a: False)
    monkeypatch.setattr(timing, "part_seconds", lambda suite, quick: {"N.EditingTests": 70.0, "N.Outra": 50.0})
    timing.keep_test_seconds("api", timed("N.Outra", Quatro=9), False)
    assert foresee("api", "--filter", "FullyQualifiedName~Editing") == (70, False)
    assert foresee("api", "--filter", "FullyQualifiedName~Outra") == (9, False)


def test_a_file_of_pytest_or_of_node_is_expected_to_take_its_tests():
    file = "scripts/tests/test_run_tests.py"
    timing.keep_test_seconds("scripts", [*timed(file, test_a=20, test_b=5, test_c_render=70), *timed("scripts/tests/test_deliveries.py", test_a=3)], True)
    assert foresee("scripts", "test_run_tests.py") == (95, False)
    assert foresee("scripts", f"{file}::test_a") == (20, False)
    assert foresee("scripts", "test_run_tests.py", "-k", "test_a or test_c", "-m", "not render") == (20, False)
    assert foresee("scripts", "-k", "not test_c") == (28, False)
    assert foresee("scripts", "test_run_tests.py", "test_commit_paths.py")[1]
    node = sorted((common.ROOT / "animation" / "tests").glob("*.test.ts"))[0].relative_to(common.ROOT).as_posix()
    timing.keep_test_seconds("animation", [*timed(node, um=2), *timed(node, **{"grupo > dois": 4})], True)
    assert foresee("animation", node) == (6, False) and foresee("animation", node, "--test-name-pattern=^grupo dois$") == (4, False)


def test_what_nobody_timed_is_a_guess_as_long_as_the_long_runs_of_its_suite():
    assert timing.foresee("scripts", ["test_run_tests.py"], False) == (timing.UNKNOWN_FOCUS_S, True)
    for index, seconds in enumerate((5, 10, 50, 70)):
        reserves.keep_seconds("scripts", [f"test_{index}.py"], False, seconds, 0)
    assert timing.foresee("scripts", ["test_run_tests.py"], False) == (70, True)
    assert timing.foresee("scripts", ["test_1.py"], False) == (10, False)        # this same request, the last time
    assert not timing.only_a_guess({"scripts": []}, False) and timing.only_a_guess({"scripts": [], "core": ["x"]}, False)


def test_the_time_of_each_test_is_kept_from_the_ones_that_passed():
    timing.keep_test_seconds("scripts", timed("a.py", test_a=1, test_b=2), True)
    failed, skipped = timed("a.py", test_a=9, test_b=9)
    failed.failed, skipped.skipped = True, True
    timing.keep_test_seconds("scripts", [failed, skipped, *timed("b.py", test_c=3)], False)
    assert {test: took[0] for test, took in timing.known_tests("scripts").items()} == {"a.py::test_a": 1, "a.py::test_b": 2, "b.py::test_c": 3}
    timing.keep_test_seconds("scripts", timed("b.py", test_c=4), True)           # the whole suite: the others are gone
    assert list(timing.known_tests("scripts")) == ["b.py::test_c"]
