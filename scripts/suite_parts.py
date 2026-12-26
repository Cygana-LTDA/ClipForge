"""How a suite is divided in parts that run together, and the proof that the parts are the suite
(docs/index.html#fila-recursos, «Suítes em partes»). scripts/run_tests.py starts the processes.

Nobody writes which test goes where. The files (pytest) or the classes (.NET) are read at each run and spread by what
each one took the last time. Then the tests that ran are compared, one by one, with a list the test tool itself made
of the whole suite: a test in no part, in two, or outside the list fails the run.
"""
from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path


RECORD_ENV = "CLIPFORGE_TEST_PART_RECORD"      # where pytest_suite_part.py writes


@dataclass
class Record:
    """What one part did: tests that ended, tests left out by the level (`-m "not render"`), seconds per test."""
    ended: list[str] = field(default_factory=list)
    deselected: list[str] = field(default_factory=list)
    seconds: dict[str, float] = field(default_factory=dict)


Weighed = list[tuple[float, list[str]]]         # (seconds, units that go together)


def weigh(units: list[str], seconds: dict[str, float], together: tuple[tuple[str, ...], ...] = ()) -> Weighed:
    """The units with their time, the longest first. A unit nobody timed counts as the average one.
    Units of a group of `together` share a preparation and stay in the same list."""
    known = [seconds[unit] for unit in units if unit in seconds]
    guess = sum(known) / len(known) if known else 1.0
    groups = [[unit for unit in group if unit in units] for group in together]
    taken = {unit for group in groups for unit in group}
    groups = [group for group in groups if group] + [[unit] for unit in units if unit not in taken]
    # a floor: units of 0 s would all fall on the first list
    weight = lambda group: sum(max(seconds.get(unit, guess), 0.01) for unit in group)
    return sorted(((weight(group), group) for group in groups), key=lambda item: item[0], reverse=True)


def spread(weighed: Weighed, parts: int) -> Weighed:
    """The same units in `parts` lists of similar time."""
    lists: list[list[str]] = [[] for _ in range(parts)]
    loads = [0.0] * parts
    for weight, group in weighed:
        lightest = loads.index(min(loads))
        lists[lightest] += group
        loads[lightest] += weight
    return [(load, sorted(part)) for load, part in zip(loads, lists) if part]


def balance(units: list[str], seconds: dict[str, float], parts: int, together: tuple[tuple[str, ...], ...] = ()) -> list[list[str]]:
    return [part for _, part in spread(weigh(units, seconds, together), parts)]


def pieces(units: list[str], seconds: dict[str, float], slots: int, per_slot: int, floor_s: float,
           together: tuple[tuple[str, ...], ...] = ()) -> list[list[str]]:
    """The units in pieces that wait in line for a slot, the longest first, so that the end of the suite is made of short
    ones. The usual piece is 1/`per_slot` of what falls to each slot and never under `floor_s`, because each one costs the
    start of a process; a suite too short for that is one piece per slot. A unit longer than a piece is one by itself."""
    weighed = weigh(units, seconds, together)
    total = sum(weight for weight, _ in weighed)
    size = min(max(total / (slots * per_slot), floor_s), total / slots)
    long = [item for item in weighed if item[0] >= size]
    short = weighed[len(long):]
    if short:
        long += spread(short, max(1, math.floor(sum(weight for weight, _ in short) / size + 0.5)))
    return [sorted(part) for _, part in sorted(long, key=lambda item: item[0], reverse=True)]


def differences(listed: list[str], records: dict[str, Record]) -> list[str]:
    """Why the parts are not the suite, in pt-BR; empty when each listed test is in one part, once."""
    seen = Counter(test for record in records.values() for test in (*record.ended, *record.deselected))
    problems = []
    for what, tests in (("não rodaram em nenhuma parte", [t for t in dict.fromkeys(listed) if not seen[t]]),
                        ("rodaram mais de uma vez", [t for t, times in seen.items() if times > 1]),
                        ("rodaram e não estão na lista da suíte", sorted(set(seen) - set(listed)))):
        if tests:
            problems.append(f"{len(tests)} teste(s) {what}: {', '.join(tests[:5])}{'…' if len(tests) > 5 else ''}")
    if not listed:
        problems.append("a lista da suíte veio vazia")
    return problems


# --- pytest -------------------------------------------------------------------------------------

def test_files(folder: Path, root: Path) -> list[str]:
    """The test files of the folder, by the names pytest looks for."""
    found = {path for pattern in ("test_*.py", "*_test.py") for path in folder.rglob(pattern)}
    return sorted(path.relative_to(root).as_posix() for path in found)


def read_pytest(path: Path) -> tuple[list[str], Record]:
    """(tests collected, what happened to them) of a file of pytest_suite_part.py. No file: nothing happened."""
    collected, record = [], Record()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return collected, record
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue                        # the line a killed part was writing
        collected += event.get("collected", [])
        record.deselected += event.get("deselected", [])
        if "ended" in event:
            record.ended.append(event["ended"])
            record.seconds[event["ended"]] = event["seconds"]
    return collected, record


def read_not_loaded(path: Path) -> dict[str, str]:
    """{test file that pytest could not load: the error}."""
    found = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return found
    for line in lines:
        if '"notLoaded"' in line:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if "notLoaded" in event:
                found[event["notLoaded"]] = event.get("error", "")
    return found


def file_seconds(record: Record) -> dict[str, float]:
    total: Counter = Counter()
    for test, seconds in record.seconds.items():
        total[test.partition("::")[0]] += seconds
    return dict(total)


# --- .NET ---------------------------------------------------------------------------------------

def dotnet_unit(test: str, by_method: tuple[str, ...]) -> str:
    """What is moved as a whole: the class or, in a class of `by_method`, the method (all its cases)."""
    owner = test.rpartition(".")[0]
    return test if owner.rpartition(".")[2] in by_method else owner


def dotnet_filters(tests: list[str], seconds: dict[str, float], parts: int, by_method: tuple[str, ...]) -> list[str]:
    """One vstest filter per part. xUnit runs a class in one thread and the others beside it, so the methods of the
    long classes and the other classes are spread apart. The last filter is «none of the others», not a list: a test
    the list does not have still runs."""
    units = list(dict.fromkeys(dotnet_unit(test, by_method) for test in tests))
    is_method = {test: dotnet_unit(test, by_method) == test for test in tests}
    methods = [unit for unit in units if is_method.get(unit)]
    spread = [balance(kind, seconds, parts) for kind in (methods, [unit for unit in units if unit not in methods])]
    # a class ends in a dot: `Scheduler` must not bring `SchedulerPlan` along
    clauses = [[("FullyQualifiedName", "=" if unit in methods else "~", unit if unit in methods else unit + ".")
                for kind in spread if part < len(kind) for unit in kind[part]] for part in range(parts)]
    clauses = [part for part in clauses if part]
    chosen = ["|".join("".join(clause) for clause in part) for part in clauses[:-1]]
    rest = "&".join(f"{field}!{how}{value}" for part in clauses[:-1] for field, how, value in part)
    return [*chosen, rest]


def read_dotnet_list(path: Path) -> list[str]:
    try:
        return [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    except OSError:
        return []


def read_trx(path: Path) -> Record:
    """The methods a TRX has a result for, each once whatever its cases: the list names methods. No file, or a cut
    one (the part died): nothing ran."""
    record = Record()
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return record
    methods, seconds = {}, Counter()
    for item in root.iter():
        if item.tag.endswith("}UnitTest"):
            method = next(child for child in item if child.tag.endswith("}TestMethod"))
            methods[item.get("id")] = f"{method.get('className')}.{method.get('name')}"
    for item in root.iter():
        if item.tag.endswith("}UnitTestResult"):
            hours, minutes, rest = (item.get("duration") or "0:0:0").split(":")
            seconds[methods[item.get("testId")]] += int(hours) * 3600 + int(minutes) * 60 + float(rest)
    record.ended, record.seconds = list(seconds), {test: round(s, 3) for test, s in seconds.items()}
    return record
