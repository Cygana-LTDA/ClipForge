"""The second measurement of a slow new test, and who answers for it (docs/index.html#tempo-dos-testes-novos). The
rules are in time_limit.py."""
from __future__ import annotations

import itertools
import os
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

import changed_tests
import run_log
import suite_map
import suite_parts
import time_limit
from suite_map import Step
from testrunner import commands, common, execution


def by_name(test: str) -> time_limit.Timed:
    return time_limit.Timed(*time_limit.split_name(test.partition("[")[0]))


def changed_in_this_branch(test: str) -> bool | None:
    return changed_tests.changed_here(by_name(test), common.ROOT) if "::" in test or test.count(".") > 1 else None


READ_TIMES = {"pytest": lambda path, root: time_limit.read_pytest(path), "dotnet": lambda path, root: time_limit.read_trx(path),
              "node": time_limit.read_node}


def answers_for(test: time_limit.Timed, asked: list[str]) -> bool:
    """Whether a delivery answers for the time of this test: its branch made or changed it and, when the run was given paths
    (the way to work in a branch that several agents share), it is in one of them. In doubt it does. A test nobody touched
    that got slow with the code is a warning for everyone, its author too: only --full, which charges all, fails by it."""
    if changed_tests.changed_here(test, common.ROOT) is False:
        return False
    file = changed_tests.file_of(test, common.ROOT)
    return not asked or file is None or file in asked


def read_times(step: Step, files, root: Path) -> list[time_limit.Timed]:
    return [test for file in files for test in READ_TIMES[step.kind](file, root)]


def tell_case(case: run_log.Case | None, step: Step, code: int, took: list[time_limit.Timed], files) -> None:
    """What this step says to the log (run_log.py)."""
    if case is None:
        return
    case.took(took)
    if step.kind == "pytest":
        for file in files:
            case.not_loaded |= suite_parts.read_not_loaded(file)
    if code:
        case.step_failed(step.kind, step.target, step.cwd)


def pytest_times(times: Path, env: dict[str, str]) -> dict[str, str]:
    """The environment that makes pytest_suite_part.py write there."""
    return {suite_parts.RECORD_ENV: str(times),
            "PYTHONPATH": os.pathsep.join(p for p in (str(common.ROOT / "scripts"), env.get("PYTHONPATH") or os.environ.get("PYTHONPATH", "")) if p)}


def limit_new_tests(name: str, step: Step, args: list[str], timed: list[time_limit.Timed], python: str | None, ram_mib: int,
                    env: dict[str, str], root: Path, lane: str, peaks: execution.Peaks, touched: list[str], mine=None) -> int:
    """TOO_SLOW when a new test is over its limit here and again by itself: its time is measured twice, because the machine
    may be full. Only the time of a test that passed counts: one that fails or skips itself in the second measurement
    fails the run (1), as an error and not as slowness. `mine(test)`: whether this run answers for it (answers_for); for a
    test of somebody else it only warns, and measures nothing again."""
    peaks.new_tests_s += time_limit.new_seconds(timed, touched, root) if touched else 0.0
    kind_of = {"dotnet": lambda test: time_limit.dotnet_kind(test, root), "node": lambda test: time_limit.node_kind(test, root)}.get(step.kind)
    if name in suite_map.RENDER_SUITES:
        kind_of = lambda test: time_limit.RENDER
    slow = time_limit.too_slow(timed, root, kind_of)
    if others := [s for s in slow if mine and not mine(s.test)]:
        slow = [s for s in slow if s not in others]
        if peaks.case:
            peaks.case.warned = {s.test.test: s.seconds for s in others}
        for line in time_limit.not_yours(others):
            common.say(f"{name}: {line}")
    if not slow:
        return 0
    common.say(f"{name}: {len(slow)} teste(s) novo(s) acima do limite de tempo; meço de novo, sozinho(s): {common.some([s.test.test for s in slow])}")
    before = time_limit.yardstick()
    alone = {test.test: test for test in time_alone(step, args, [s.test for s in slow], python, ram_mib, env, root, lane)}
    broken = time_limit.broken([s.test for s in slow], list(alone.values()))
    if peaks.case:
        for test, what in broken.items():
            peaks.case.passed.discard(test)
            peaks.case.failed[test] = f"passou na rodada e {what} na segunda medição" + (f": {alone[test].error}" if test in alone and alone[test].error else "")
    for test, what in broken.items():
        for line in time_limit.broken_advice(test, what):
            common.say(line)
    slower = time_limit.slowness(before, time_limit.yardstick())
    again = {s.test.test: s for s in time_limit.too_slow(list(alone.values()), root, kind_of, slower)}
    guilty = [s for s in slow if s.test.test in again and s.test.test not in broken]
    for one in guilty:
        if peaks.case:
            peaks.case.passed.discard(one.test.test)
            peaks.case.slow[one.test.test] = f"{one.seconds:.1f} s na rodada, {again[one.test.test].seconds:.1f} s sozinho; o limite é {one.limit:.1f} s{time_limit.of_cases(one.test)}"
        for line in time_limit.advice(one, again[one.test.test].seconds):
            common.say(line)
    if not guilty and not broken:
        common.say(f"{name}: sozinho(s), dentro do limite" + (f" (a máquina está {slower:.1f} vezes mais lenta que o normal)" if slower > 1.2 else ""))
    return 1 if broken else common.TOO_SLOW if guilty else 0


# Where the integration test of the animation renderer writes (animation/render/test/integration/run.mjs). One name for the
# whole run, and the renderer refuses a work folder that is not empty: each repetition gets its own.
RENDER_OUT_ENV = "CLIPFORGE_F1_RENDER_OUT"


def time_alone(step: Step, args: list[str], slow: list[time_limit.Timed], python: str | None, ram_mib: int, env: dict[str, str],
               root: Path, lane: str) -> list[time_limit.Timed]:
    """The same tests with nothing else of ours running. When the program fails and no test says so, those it ran for did."""
    folder = Path(tempfile.mkdtemp(prefix="run-tests-times-"))
    env, times, trx = {**env, **dict(step.env)}, folder / "times.jsonl", None
    render_out, turns = env.get(RENDER_OUT_ENV), itertools.count(2)

    def measure(cmd: list[str], chosen: list[time_limit.Timed]) -> list[time_limit.Timed]:
        times.unlink(missing_ok=True)
        if render_out:
            env[RENDER_OUT_ENV] = f"{render_out}-{next(turns)}"
        code = execution.run_process(cmd, root / step.cwd, env, ram_mib, execution.Peaks(),
                                     (times, time_limit.RENDER_HANGS_S) if step.kind == "node" else None)
        found = time_limit.read_trx(trx, twice=True) if trx else read_times(step, [times], root)
        if code and not any(test.failed for test in found):
            common.say(f"a segunda medição terminou com o código {code}")
            for test in found:
                test.failed = test.test in {one.test for one in chosen}
        return found

    def measure_node(file: str) -> list[time_limit.Timed]:
        """One file at a time, so a name that is in two of them is not mixed. Only the chosen tests, or the whole file when
        node does not find one of them."""
        chosen = [test for test in slow if test.group == file]
        for options in ([time_limit.node_pattern(test.name) for test in chosen], []):
            cmd = commands.command_for(replace(step, target=""), options, None, None, root, None, times)[:-1]
            found = measure([*cmd, str(root / file)], chosen)
            if {test.test for test in chosen} <= {test.test for test in found}:
                break
        return found

    if step.kind == "pytest":
        cmd = [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "pytest_suite_part", *(test.test for test in slow)]
        env |= pytest_times(times, env)
    elif step.kind == "dotnet":
        trx, chosen = folder / "times.trx", "|".join(f"FullyQualifiedName={test.test}" for test in slow)
        if "--filter" in args:
            at = args.index("--filter")
            args = [*args[:at], *args[at + 2:]]
        cmd = [*commands.command_for(step, [*args, "--filter", chosen], None, trx, root, lane), "--no-build"]
        env[time_limit.TWICE_ENV] = "1"         # by itself, a test would pay for the start of the process
    try:
        if step.kind == "node":
            return [test for file in sorted({test.group for test in slow}) for test in measure_node(file)]
        return measure(cmd, slow)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
