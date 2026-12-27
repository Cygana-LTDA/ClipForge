"""testrunner/suite_run.py: the steps of one suite."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import execution, suite_run  # noqa: E402


def test_the_golden_frames_run_several_suites_at_a_time_and_a_focused_run_does_not(monkeypatch):
    ran = []
    monkeypatch.setattr(execution, "run_process", lambda cmd, *args, **kwargs: ran.append(cmd[1:]) or 0)
    suite_run.run_suite("animation-golden", [], None, 0, {}, None, at_once=3)
    suite_run.run_suite("animation-golden", ["--suite", "story"], None, 0, {}, None, at_once=3)
    assert ran == [["tests/golden/run.ts", "--jobs", "3"], ["tests/golden/tilted-text.ts"], ["tests/golden/run.ts", "--suite", "story"]]


def test_a_golden_that_fails_does_not_hide_the_next_program_but_a_failed_build_stops(monkeypatch):
    codes, ran = {}, []

    def run_process(cmd, *args, **kwargs):
        ran.append(cmd[2] if cmd[1] == "run" else cmd[1])
        return codes.get(ran[-1], 0)

    monkeypatch.setattr(execution, "run_process", run_process)
    run = lambda suite: suite_run.run_suite(suite, [], None, 0, {}, None)
    codes["tests/golden/run.ts"] = 1
    assert run("animation-golden") == 1 and ran == ["tests/golden/run.ts", "tests/golden/tilted-text.ts"]
    codes["build"] = 2
    ran.clear()
    assert run("animation-e2e") == 2 and ran == ["build"]
