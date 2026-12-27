"""How long a run should take: the last time of the same request, else the sum of the tests it chooses, else a guess.
The records are in lock_dir()/times; only the queue and the balance of the parts use them, so a write that fails is no
error."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path

import jobqueue as jq
import suite_map
import time_limit
from suite_map import Step
from testrunner import builds, commands, common, rendering

UNKNOWN_FOCUS_S = 30            # a focused run never seen: one file, one class. Its second run knows better
UNKNOWN_SUITE_S = 600           # a suite nobody timed yet
TIMES_KEEP_S = 30 * 24 * 60 * 60


def times_path(suite: str, args: list[str], quick: bool) -> Path:
    key = hashlib.sha256(json.dumps(args).encode("utf-8")).hexdigest()[:16]
    return common.lock_dir() / "times" / f"{suite}-{'rapida' if quick else 'inteira'}-{key}.json"


def known_seconds(suite: str, args: list[str], quick: bool) -> float | None:
    try:
        return float(json.loads(times_path(suite, args, quick).read_text(encoding="utf-8"))["seconds"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def part_seconds_path(suite: str, quick: bool) -> Path:
    return common.lock_dir() / "times" / f"partes-{suite}-{'rapida' if quick else 'inteira'}.json"


def part_seconds(suite: str, quick: bool) -> dict[str, float]:
    """What each file or class of a suite in parts took the last time it passed here."""
    try:
        return {str(unit): float(s) for unit, s in json.loads(part_seconds_path(suite, quick).read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def keep_part_seconds(suite: str, quick: bool, seconds: dict[str, float]) -> None:
    """Only the balance uses it, so a write that fails is no error."""
    path = part_seconds_path(suite, quick)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(json.dumps({unit: round(s, 2) for unit, s in seconds.items()}), encoding="utf-8")
        os.replace(temporary, path)
    except OSError:
        pass


# One set of golden frames nobody timed here, and one frame of a review with --frames (desktop, 24/12/2026: the sets
# took from 3 to 23 s, and 0.5 to 0.6 s a frame). The table has the 390 s of all of them, for any request that was new.
GOLDEN_SET_S = 12
GOLDEN_FRAME_S = 0.6


def golden_seconds(args: list[str]) -> float | None:
    """The sum of the sets of --suite, each by what it took alone; None when the request is of all of them."""
    names = list(dict.fromkeys(commands.option_values(args, "--suite")))
    if frames := commands.option_values(args, "--frames"):
        return max(3.0, len(frames) * GOLDEN_FRAME_S) if names else None
    alone = [known_seconds("animation-golden", ["--suite", name], False) or GOLDEN_SET_S for name in names]
    return max(sum(alone) / commands.golden_jobs(args), max(alone)) if alone else None


# A request nobody timed is the sum of what its tests took: one of 404 s went in as one of 30 (24/12/2026), when every
# request that was new counted the same.
START_S = {"dotnet": 8, "pytest": 2, "node": 1}         # the program itself, before the first test and after the last
AT_ONCE = {"dotnet": 2, "node": max(1, (os.cpu_count() or 2) - 1)}      # classes (xunit.runner.json) and files run together


def tests_path(suite: str) -> Path:
    return common.lock_dir() / "times" / f"testes-{suite}.json"


def known_tests(suite: str, quick: bool = False) -> dict[str, tuple[float, bool, str]]:
    """{test: (seconds, whether it has the `render` mark, its file or class)}. Of a file or class with no test timed by
    itself yet, what it took as a whole in the last run in parts."""
    try:
        found = {str(test): (float(took[0]), bool(took[1]), time_limit.split_name(test)[0]) for test, took in json.loads(tests_path(suite).read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, AttributeError, TypeError, IndexError):
        found = {}
    timed, by_method = {group for *_, group in found.values()}, suite_map.SPLITS[suite].by_method if suite in suite_map.SPLITS else ()
    for level in (quick, not quick):
        for unit, seconds in part_seconds(suite, level).items():
            owner = unit.rpartition(".")[0]
            group = owner if not time_limit.is_file(unit) and owner.rpartition(".")[2] in by_method else unit
            if group not in timed:
                found.setdefault(unit, (seconds, False, group))
    return found


def keep_test_seconds(suite: str, timed: list[time_limit.Timed], whole: bool) -> None:
    """What each test that passed took, for the next request that chooses it. The whole suite forgets the tests that are
    gone. Only the queue uses it, so a write that fails is no error."""
    now = {test.test: [round(sum(test.cases.values()), 3), test.kind == time_limit.RENDER]
           for test in timed if not test.failed and not test.skipped}
    if not now:
        return
    path = tests_path(suite)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(common.lock_dir() / "testes.lock", "a+b") as handle:             # two lanes may end together
            for _ in range(100):
                if jq._try_lock(handle):
                    break
                time.sleep(0.02)
            else:
                return
            try:
                try:
                    before = {} if whole else json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    before = {}
                temporary = path.with_suffix(f".{os.getpid()}.tmp")
                temporary.write_text(json.dumps({**before, **now}, ensure_ascii=False), encoding="utf-8")
                os.replace(temporary, path)
            finally:
                jq._unlock(handle)
    except OSError:
        pass


def choice(expression: str, words: str, leaf):
    """(test -> whether the expression chooses it, its positive conditions) of a filter of `dotnet test` or a `-k` of
    pytest. `words` splits it; `leaf(text)` gives (test -> bool, whether it is positive). None when it does not parse."""
    leaves, python, negated = [], [], False
    for token in re.findall(words, expression):
        token = token.strip()
        if token in ("(", ")", "and", "or", "not", "|", "&"):
            python.append({"|": "or", "&": "and"}.get(token, token))
            negated = token == "not"
        elif token:
            holds, positive = leaf(token)
            python.append(f"v[{len(leaves)}]")
            leaves.append((holds, positive and not negated))
            negated = False
    try:
        rule = compile(" ".join(python), "filtro", "eval")      # only our own words: v[n], and, or, not, parentheses
    except (SyntaxError, ValueError):
        return None
    return (lambda test: bool(eval(rule, {"__builtins__": {}}, {"v": [holds(test) for holds, _ in leaves]})),
            [holds for holds, positive in leaves if positive])


def dotnet_choice(expression: str, known: dict, root: Path):
    def leaf(text: str):
        said = re.match(r"(\w+)\s*(!=|!~|=|~)(.*)", text)
        name, how, value = said.groups() if said else ("FullyQualifiedName", "~", text)
        value, positive = value.strip().lower(), not how.startswith("!")
        if name == "Category":
            render = lambda test: known[test][1] or time_limit.dotnet_kind(time_limit.Timed(*time_limit.split_name(test)), root) == time_limit.RENDER
            return (lambda test: (value == "render" and render(test)) == positive), False
        part = {"Name": lambda test: test.rpartition(".")[2], "ClassName": lambda test: test.rpartition(".")[0]}.get(name, lambda test: test)
        same = (lambda text_: text_ == value) if how.endswith("=") else (lambda text_: value in text_)
        return (lambda test: same(part(test).lower()) == positive), positive
    return choice(expression, r"[()|&]|[^()|&]+", leaf)


def chosen_tests(step: Step, args: list[str], known: dict[str, tuple[float, bool, str]], root: Path) -> tuple[set[str], bool]:
    """(the known tests that a focused run of this step chooses, whether every condition of it is known)."""
    tests, sure = set(known), True

    def only(found) -> None:
        nonlocal tests, sure
        if found is None:
            tests, sure = set(), False
            return
        holds, positive = found
        sure = sure and all(any(one(test) for test in known) for one in positive)
        tests = {test for test in tests if holds(test)}

    if step.kind == "dotnet":
        at = args.index("--filter") + 1 if "--filter" in args[:-1] else 0
        if at:
            only(dotnet_choice(args[at], known, root))
        if step.filter:
            only(dotnet_choice(step.filter, known, root))
        return tests, sure and bool(tests)
    args, _ = commands.focus(step, args, root)
    places, value_of = [], ""
    for arg in args:
        option, _, value = arg.partition("=")
        if value_of == "-k":
            only(choice(arg, r"[()]|[^\s()]+", lambda word: ((lambda test: word.lower() in test.lower()), True)))
        elif value_of == "-m":
            only(choice(arg, r"[()]|[^\s()]+", lambda word: ((lambda test: word == "render" and known[test][1]), False)))
        elif option == "--test-name-pattern" and value:
            try:
                pattern = re.compile(value)
                only((lambda test: bool(pattern.search(time_limit.split_name(test)[1].replace(" > ", " "))), []))
            except re.error:
                sure = False
        elif not value_of and not arg.startswith("-"):
            places.append(re.sub(r"\[.*", "", ("" if step.cwd == "." else step.cwd + "/") + arg).rstrip("/"))
        value_of = arg if arg in commands.VALUE_OPTIONS and arg != "-s" else ""
    if places:
        inside = lambda place, test: test == place or test.startswith((place + "::", place + "/"))
        sure = sure and all(any(inside(place, test) for test in known) for place in places)
        tests = {test for test in tests if any(inside(place, test) for place in places)}
    return tests, sure and bool(tests)


def seconds_by_test(suite: str, args: list[str], quick: bool, root: Path = common.ROOT) -> tuple[float, bool]:
    """(what the tests that a focused run chooses take, whether all of them are known)."""
    known, total, sure = known_tests(suite, quick), 0.0, False
    for step in suite_map.SUITES.get(suite, ()):
        if not step.tests or step.kind not in START_S or not commands.meant_for(step, args, root):
            continue
        tests, all_known = chosen_tests(step, args, known, root)
        groups: dict[str, float] = {}
        for test in tests:
            seconds, _, group = known[test]
            groups[group] = groups.get(group, 0.0) + seconds
        # classes of xUnit and files of node run side by side, never faster than the longest one
        together = max(sum(groups.values()) / AT_ONCE.get(step.kind, 1), max(groups.values(), default=0.0))
        total, sure = total + START_S[step.kind] + together, sure or all_known
    return total, sure


def guess_seconds(suite: str) -> float:
    """A focused run of tests nobody timed: as long as the longer quarter of the focused runs of its suite,
    when there are some to tell, and never less than a file."""
    took = []
    for path in (common.lock_dir() / "times").glob(f"{suite}-inteira-*.json"):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            took += [float(record["seconds"])] if record["args"] else []
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return max(UNKNOWN_FOCUS_S, sorted(took)[len(took) * 3 // 4] if len(took) > 3 else 0.0)


def foresee(suite: str, args: list[str], quick: bool, root: Path = common.ROOT) -> tuple[float, bool]:
    """(how long the run should take, whether that is only a guess): the last time of the same request, else the sum of the
    tests it chooses, else what is known of the suite."""
    known = known_seconds(suite, args, quick)
    building = builds.DOTNET_BUILD_S if suite in builds.DOTNET_BUILD_MIB and all(builds.compiles(suite, folder) for folder in common.LANES) else 0
    whole = suite_map.SUITE_SECONDS.get(suite, (UNKNOWN_SUITE_S,) * 2)[0 if quick else 1]
    if known is not None:
        return known, False
    if suite == "animation-golden" and (golden := golden_seconds(args)) is not None:
        return golden, False
    if not args:
        return whole, False
    seconds, sure = seconds_by_test(suite, args, quick, root)
    if sure:
        return seconds + building, False
    if rendering.renders_for_real({suite: args}, root) and not commands.names_one_test(args):
        return whole, True
    return max(min(guess_seconds(suite), whole), seconds + building), True


def expected_seconds(plan: dict[str, list[str]], quick: bool, root: Path = common.ROOT) -> float:
    return sum(foresee(suite, args, quick, root)[0] for suite, args in plan.items())


def only_a_guess(plan: dict[str, list[str]], quick: bool, root: Path = common.ROOT) -> bool:
    return any(foresee(suite, args, quick, root)[1] for suite, args in plan.items())
