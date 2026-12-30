"""The time limit of new tests (docs/index.html#tempo-dos-testes-novos): scripts/run_tests.py asks this file which of the
tests that just ran are new and took too long. It starts no process and reads no clock but `slowness`.

New = not in `test-time/existing.json`, the tests there were when the limit began (24/12/2026). The list is versioned, so
a session, a branch or a machine changes nothing, and sealed (EXISTING_SHA): who wants more time for a test writes an
exception with the reason, never a line in that list.

What it knows of a test:
- its parameters are not part of its name: a new test answers for the sum of its cases. A test of the list answers only
  for the cases it gained, so more cases of a slow test are not free, and renamed cases are not new;
- a test of the list that only changed file (or class) is still the same, as long as it is not in the old place any more;
- a test with a case for each piece of the library (`perPiece`, test-time/exceptions.json) answers for its slowest new case and
  not for the sum: a new piece is not a slower test (the user, 30/12/2026). The budget of a phase still counts them all;
- a test of the list with another name is told so in `renamed` (test-time/exceptions.json): a machine cannot tell it from
  a new one, and only a slow one needs the line.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).resolve().parent / "test-time"
EXISTING, EXCEPTIONS = FOLDER / "existing.json", FOLDER / "exceptions.json"
EXISTING_SHA = "50ceb07363b50bc76d0f50f392ebb811ef3e0434842f248b146d714edaada9a6"
LOGIC, PROCESS, RENDER = "lógica", "processo externo", "render"
# Seconds of one test, all its cases (desktop, 24/12/2026): 95% of the tests of logic took less than 1 s, 90% of the ones
# that start a process less than 3 s, and 90% of the ones with the `render` mark less than 15 s.
LIMITS = {LOGIC: 1.0, PROCESS: 3.0, RENDER: 15.0}
# Seconds after which one test, with its preparation, is taken for one without end: hundreds of times what it should take. A loop
# held the machine for two hours (27/12/2026), because the runner only waited for the process. Who may render gets three times that.
HANGS_S, RENDER_HANGS_S = 600, 1800
PHASE_BUDGET_S = 30
# seconds of `yardstick` on the machine the limits were measured on, with nothing else running
YARDSTICK_S = 0.05
STARTS_PROCESS = re.compile(r"child_process|ProcessStartInfo|Process\.Start\(|ProcessRunner|ffmpeg|puppeteer|playwright", re.I)


def is_file(group: str) -> bool:
    """Whether a group is a test file, or a class of .NET."""
    return group.endswith((".py", ".ts", ".mjs"))


@dataclass
class Timed:
    """One test of a run, its cases together. `group` is the file (pytest, node) or the class with its namespace (.NET)."""
    group: str
    name: str
    cases: dict[str, float] = field(default_factory=dict)
    kind: str = LOGIC
    skipped: set[str] = field(default_factory=set)      # cases
    failed: bool = False
    error: str = ""                                     # what it said when it failed, whole

    @property
    def test(self) -> str:
        return f"{self.group}{'::' if is_file(self.group) else '.'}{self.name}"


@dataclass
class Slow:
    test: Timed
    seconds: float
    limit: float
    problem: str = ""               # what is wrong with its exception
    one_piece: bool = False         # the time is of its slowest case


def case_mark(case: str) -> str:
    return hashlib.sha256(case.encode("utf-8")).hexdigest()[:6] if case else ""


def sha_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


@lru_cache(maxsize=4)
def existing(path: Path = EXISTING) -> dict[str, dict[str, list[str] | None]]:
    """{group: {test: marks of its cases}}; null for a test whose cases only appear when it runs (.NET)."""
    return json.loads(path.read_text(encoding="utf-8"))


def per_piece(path: Path = EXCEPTIONS) -> dict[str, str]:
    """{test: why each of its cases is a piece of the library}."""
    return {item["test"]: item["reason"] for item in json.loads(path.read_text(encoding="utf-8"))["perPiece"]}


def exceptions(path: Path = EXCEPTIONS) -> tuple[dict[str, dict], dict[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {item["test"]: item for item in data["exceptions"]}, {item["test"]: item["was"] for item in data["renamed"]}


def split_name(test: str) -> tuple[str, str]:
    """The group and the name of a test written as the messages write it."""
    if "::" in test:
        group, _, name = test.partition("::")
    else:
        group, _, name = test.rpartition(".")
    return group, name


def problem_of(item: dict) -> str:
    """Why an exception does not count, in pt-BR; empty when it does."""
    if not str(item.get("reason") or "").strip():
        return "a exceção dele está sem motivo"
    limit = item.get("limitS")
    if isinstance(limit, bool) or not isinstance(limit, (int, float)) or limit <= 0:
        return "a exceção dele está sem limitS, o limite próprio em segundos"
    return ""


def still_there(group: str, name: str, root: Path) -> bool:
    """Whether a test of the list is still in the code. In doubt it is."""
    try:
        if is_file(group):
            text = (root / group).read_text(encoding="utf-8-sig")
            leaf = name.rpartition("::" if group.endswith(".py") else " > ")[2]
            return bool(re.search(rf"def {re.escape(leaf)}\b", text)) if group.endswith(".py") else leaf in text
        return any(re.search(rf"\b{re.escape(name)}\s*\(", source) for source in dotnet_sources(group, root))
    except OSError:
        return False


def made_by(listed: str, name: str, source: str) -> bool:
    """Whether a listed test of node, whose name the code puts together, is the one that ran as `name`. The list has what
    the code says: `quadro ${n}`, or only the 'desempenho: ' of 'desempenho: ' + profile."""
    if name in source:
        return False                        # written whole: it is another test
    if "${" in listed:
        return re.fullmatch(".*".join(map(re.escape, re.split(r"\$\{[^{}]*\}", listed))), name) is not None
    leaf = re.escape(listed.rpartition(" > ")[2])
    return bool(leaf) and name.startswith(listed) and re.search(rf"""(['"`]){leaf}\1\s*\+""", source) is not None


def listed_as(group: str, name: str, root: Path, renamed: dict[str, str], known: dict) -> tuple[str, str] | None:
    """Where the list has this test: here, under the old name that `renamed` gives, or in the place it came from."""
    if name in known.get(group, {}):
        return group, name
    was = renamed.get(Timed(group, name).test)
    if was is not None:
        place = split_name(was)
        return place if place[1] in known.get(place[0], {}) and not still_there(*place, root) else None
    if group.endswith((".ts", ".mjs")) and (root / group).is_file():
        source = (root / group).read_text(encoding="utf-8")
        if (old := next((old for old in known.get(group, {}) if made_by(old, name, source)), None)) is not None:
            return group, old
    runner = lambda g: g.rpartition(".")[2] if is_file(g) else "cs"
    for old, tests in known.items():
        if name in tests and runner(old) == runner(group) and not still_there(old, name, root):
            return old, name
    return None


def charged_seconds(timed: Timed, cases: list[str] | None | bool, together=sum) -> float:
    """What a test answers for. `cases`: what the list has of it, False for a new one. `together`: how its cases count, sum or max."""
    if cases is False:
        return together(timed.cases.values())
    if cases is None:
        return 0.0
    gained = len(timed.cases) - max(1, len(cases))
    if gained <= 0:
        return 0.0
    unknown = sorted(seconds for case, seconds in timed.cases.items() if case_mark(case) not in cases)
    return together(unknown[:gained])            # some may be old ones with another text: the slow ones get the doubt


def new_part(test: Timed, root: Path, renamed: dict[str, str], known: dict, together=sum) -> float:
    """The seconds of a test that are new, wherever the list has it."""
    place = listed_as(test.group, test.name, root, renamed, known)
    return charged_seconds(test, known[place[0]][place[1]] if place else False, together)


def too_slow(timed: list[Timed], root: Path, kind_of=None, slower: float = 1.0) -> list[Slow]:
    """The new tests over their limit. `kind_of(Timed)` is only asked about a test over the smallest one; `slower` is how
    many times slower than the desktop this machine is now."""
    known, found = existing(), []
    written = None
    for test in timed:
        cases = known.get(test.group, {}).get(test.name, False)
        if cases is not False and charged_seconds(test, cases) <= LIMITS[LOGIC] or sum(test.cases.values()) <= LIMITS[LOGIC]:
            continue
        written = written or exceptions()
        one_piece = test.test in per_piece()
        seconds = new_part(test, root, written[1], known, max if one_piece else sum)
        limit = LIMITS[kind_of(test) if kind_of else test.kind]
        item = written[0].get(test.test)
        problem = problem_of(item) if item else ""
        if item and not problem:
            limit = max(limit, item["limitS"])
        if seconds > limit * slower:
            found.append(Slow(test, seconds, limit, problem, one_piece))
    return found


def new_seconds(timed: list[Timed], touched: list[str], root: Path) -> float:
    """Of the files this run was asked about, how long the new tests take together: the budget of a phase."""
    known, stems = existing(), {Path(name).stem for name in touched}
    mine = lambda group: group in touched or not is_file(group) and group.rpartition(".")[2] in stems
    renamed = exceptions()[1]
    return sum(new_part(test, root, renamed, known) for test in timed if mine(test.group))


def broken(slow: list[Timed], alone: list[Timed]) -> dict[str, str]:
    """{test: what happened} of the second measurement, for what passed in the run and not there. The seconds of such a
    test say nothing: one that breaks at once would look quick. A case that was skipped in the run too is no news."""
    found = {test.test: "falhou" for test in alone if test.failed}
    second = {test.test: test for test in alone}
    for test in slow:
        if test.test not in second:
            found[test.test] = "não apareceu no resultado"
        elif test.test not in found and second[test.test].skipped - test.skipped:
            found[test.test] = "foi pulado"
    return found


def of_cases(slow: Slow) -> str:
    """What a time is made of: whoever sees each case of a [Theory] or of a parametrize pass quickly looks for another cause."""
    if len(slow.test.cases) < 2:
        return ""
    return ", contado por peça do acervo: este é o tempo da mais lenta" if slow.one_piece else f", somados os {len(slow.test.cases)} casos dele"


def broken_advice(test: str, what: str) -> list[str]:
    return [f"teste com ERRO na segunda medição: {test}",
            f"  passou na rodada e {what} quando rodou de novo sozinho. Isto é erro, não lentidão, e o tempo dele não vale",
            "  o que olhar: se ele depende de outro teste, da ordem ou do que a rodada anterior deixou. A saída está acima"]


def advice(slow: Slow, alone: float) -> list[str]:
    n = lambda s: f"{s:.1f}".replace(".", ",")
    return [f"teste novo lento: {slow.test.test}",
            f"  levou {n(slow.seconds)} s na rodada e {n(alone)} s sozinho; o limite é {n(slow.limit)} s{of_cases(slow)}"
            + (f"; {slow.problem}" if slow.problem else ""),
            "  o que fazer: menos dados, uma preparação só para o arquivo, nenhuma espera por tempo, ou testar a regra sem abrir o processo.",
            "  se ele pega algo que nada mais barato pega, escreva a exceção com o motivo em scripts/test-time/exceptions.json;",
            "  se é um teste antigo com outro nome, a linha é em «renamed», no mesmo arquivo (docs/index.html#tempo-dos-testes-novos)"]


def not_yours(slow: list[Slow]) -> list[str]:
    """What a run says of the slow tests it does not answer for."""
    n = lambda s: f"{s:.1f}".replace(".", ",")
    return ["aviso: teste acima do limite de tempo que esta mudança não criou nem mudou. Não reprova aqui, reprova no --full:",
            *(f"  {one.test.test}: {n(one.seconds)} s, limite de {n(one.limit)} s{of_cases(one)}" for one in slow),
            "  não medi de novo: pode ser a máquina cheia. Se foi o seu código que o deixou lento, conserte antes de entregar"]


def yardstick() -> float:
    """A fixed amount of work, to tell a full machine or a slow notebook from a slow test."""
    started = time.perf_counter()
    total = 0
    for number in range(600_000):
        total += number * number % 7
    return time.perf_counter() - started


def slowness(before: float, after: float) -> float:
    return min(4.0, max(1.0, max(before, after) / YARDSTICK_S))


# --- pytest -------------------------------------------------------------------------------------

def read_pytest(path: Path) -> list[Timed]:
    """What pytest_suite_part.py wrote. A preparation that several tests share is not the time of the one that ran
    first, unless it is of a file that is all new."""
    found: dict[tuple[str, str], Timed] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue                        # the line a killed process was writing
        if "ended" not in event:
            continue
        group, _, name = event["ended"].partition("::")
        name, bracket, case = name.partition("[")
        test = found.setdefault((group, name), Timed(group, name))
        shared = event.get("shared", 0.0) + (event.get("sharedHere", 0.0) if group in existing() else 0.0)
        test.cases[bracket + case] = test.cases.get(bracket + case, 0.0) + max(0.0, event["seconds"] - shared)
        test.failed |= bool(event.get("failed"))
        test.error = test.error or event.get("error", "")
        if event.get("skipped"):
            test.skipped.add(bracket + case)
        test.kind = RENDER if event.get("render") else PROCESS if event.get("process") or test.kind == PROCESS else test.kind
    return list(found.values())


# --- .NET ---------------------------------------------------------------------------------------

TWICE_ENV = "CLIPFORGE_TESTS_TWICE"     # backend/tests/Shared/MeasuredTwice.cs
# What the first test of a .NET process may pay for the others (JIT, database, libraries). Measured on 25/12/2026: the same
# tests took 1.1 to 1.9 s less in the second pass, and one took 3.4 s by itself against 0.87 s in the whole suite.
COLD_START_S = 3.0


def warm_seconds(passes: list[tuple[str, str, float]]) -> dict[str, float]:
    """[(start, case, seconds)] of a test that ran twice in one process -> its cases as in the second pass. Of what the
    first one took more, only COLD_START_S is forgiven: a test that keeps its slow work for the second pass is slow."""
    by_case: dict[str, list[float]] = {}
    for _, case, seconds in sorted(passes):
        by_case.setdefault(case, []).append(seconds)
    half = {case: len(took) // 2 for case, took in by_case.items()}         # 0 where the project has no second pass
    warm = {case: sum(took[half[case]:]) for case, took in by_case.items()}
    if any(half.values()):
        first = min(passes)[1]
        cold = sum(sum(took[:half[case]] or took) for case, took in by_case.items())
        warm[first] += max(0.0, cold - COLD_START_S - sum(warm.values()))
    return warm


def read_trx(path: Path, twice: bool = False) -> list[Timed]:
    found: dict[str, Timed] = {}
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return []
    for item in root.iter():
        if item.tag.endswith("}UnitTest"):
            method = next(child for child in item if child.tag.endswith("}TestMethod"))
            found[item.get("id")] = Timed(method.get("className"), method.get("name"))
    tests: dict[str, Timed] = {}
    passes: dict[str, list[tuple[str, str, float]]] = {}
    for item in root.iter():
        if item.tag.endswith("}UnitTestResult"):
            one = found[item.get("testId")]
            test = tests.setdefault(one.test, one)
            hours, minutes, rest = (item.get("duration") or "0:0:0").split(":")
            case = item.get("testName", "").removeprefix(one.test)
            seconds = int(hours) * 3600 + int(minutes) * 60 + float(rest)
            test.cases[case] = test.cases.get(case, 0.0) + seconds
            passes.setdefault(one.test, []).append((item.get("startTime", ""), case, seconds))
            if item.get("outcome") == "NotExecuted":
                test.skipped.add(case)
            if item.get("outcome", "Passed") not in ("Passed", "NotExecuted"):
                test.failed = True
                test.error = test.error or next((said.text or "" for said in item.iter() if said.tag.endswith("}Message")), "")
    for name, test in tests.items() if twice else ():
        test.cases = warm_seconds(passes[name])
    return list(tests.values())



@lru_cache(maxsize=4)
def _dotnet_files(root: Path) -> tuple[str, ...]:
    return tuple(path.read_text(encoding="utf-8-sig") for path in sorted((root / "backend" / "tests").glob("*/**/*.cs"))
                 if not {"bin", "obj"} & set(path.parts))


def dotnet_sources(group: str, root: Path) -> list[str]:
    """Every file that has a piece of the class: a `partial` one is in several, and the mark may be in any of them. Those of
    another class with the same name are left out when the namespace tells them apart."""
    space, _, owner = group.rpartition(".")
    found = [text for text in _dotnet_files(root) if re.search(rf"\bclass {re.escape(owner)}\b", text)]
    return [text for text in found if re.search(rf"^\s*namespace {re.escape(space)}\s*[;{{\r\n]", text, re.M)] or found[:1]


def dotnet_kind(test: Timed, root: Path) -> str:
    """A TRX does not say the category, so the source does: the attributes right before the method or its class."""
    owner = test.group.rpartition(".")[2]
    sources = dotnet_sources(test.group, root)
    marks = "".join(found[1] for source in sources for found in re.finditer(
        rf"((?:^[ \t]*\[.*\][ \t]*\r?\n)+)^[^\n]*(?:\bclass {re.escape(owner)}\b|\b{re.escape(test.name)}[ \t]*\()", source, re.M))
    # a process in another file of the class gives no time to this test
    its_own = [source for source in sources if re.search(rf"\b{re.escape(test.name)}[ \t]*\(", source)] or sources
    return RENDER if '"Render"' in marks else PROCESS if any(map(STARTS_PROCESS.search, its_own)) else LOGIC


# --- node ---------------------------------------------------------------------------------------

def node_kind(test: Timed, root: Path) -> str:
    try:
        source = (root / test.group).read_text(encoding="utf-8")
    except OSError:
        return LOGIC
    return PROCESS if STARTS_PROCESS.search(source) else LOGIC


def node_pattern(name: str) -> str:
    """The option that makes node run only this test: the names above it and its own, with spaces between. It finds nothing
    for a test that another one creates (`t.test`): the outer one is filtered out."""
    escaped = re.sub(r"[\\^$.*+?()\[\]{}|/]", r"\\\g<0>", name)
    return f"--test-name-pattern=^{escaped.replace(' > ', '(?: >)? ')}$"      # « > » is ours, or part of a name


def read_node(path: Path, root: Path) -> list[Timed]:
    """What node-reporter.mjs wrote. A test with tests inside answers for them: they are left out."""
    found: dict[tuple[str, str], Timed] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            event = json.loads(line)
            group = Path(event["file"]).resolve().relative_to(root.resolve()).as_posix()
        except (ValueError, KeyError, TypeError):
            continue                        # half written, or a file outside the repository
        # the same name twice in a file: the list has it once, both count
        test = found.setdefault((group, " > ".join(event["path"])), Timed(group, " > ".join(event["path"])))
        test.cases[""] = test.cases.get("", 0.0) + event["seconds"]
        test.failed |= bool(event.get("failed"))
        test.error = test.error or event.get("error", "")
        if event.get("skipped"):
            test.skipped.add("")
    inside = {key for key in found if any((key[0], " > ".join(key[1].split(" > ")[:n])) in found for n in range(1, key[1].count(" > ") + 1))}
    for group, name in inside:              # the outer one only says that one inside failed
        outer = next(found[key] for n in range(1, name.count(" > ") + 1) if (key := (group, " > ".join(name.split(" > ")[:n]))) in found)
        if (said := found[group, name].error) and re.match(r"\d+ subtests? failed", outer.error):
            outer.error = f"{name.removeprefix(outer.name + ' > ')}: {said}"
    return [test for key, test in found.items() if key not in inside]


NODE_REPORTER = (FOLDER / "node-reporter.mjs").as_uri()
