"""The log of the test runs: how each one ended and, when it did not end clean, why.

    python scripts/run_log.py                    the runs of the last 24 h that did not end clean, and how many of each cause
    python scripts/run_log.py --hours 6 --json   every run of the period, one JSON per line, for another program
    python scripts/run_log.py --watch            one line when a suite of this folder fails, and one when the run ends

From Python: `run_log.read(folder, since)`. scripts/run_tests.py writes it, in <its folder>/rodadas-2.jsonl
(docs/index.html#registro-das-rodadas). The cause comes only from what the run left behind; without proof it is UNKNOWN.

Older copies of the runner write OLD_FILE, without a cause, and cut it at 1 MB: it is only read.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import subprocess
import sys
import time
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scheduler"))
import jobqueue as jq  # noqa: E402

FILE = "rodadas-2.jsonl"
# Stop reading it when no worktree has a runner from before 26/12/2026 (`git grep RUNS_LOG_BYTES <branch> -- scripts/run_tests.py` finds
# nothing in any local branch) and its last line is older than what anybody still asks about.
OLD_FILE = "rodadas.jsonl"
FILE_BYTES = 10_000_000         # and the one before it: two weeks at least, at the 600 runs of 26/12/2026 (0.6 MB a day)
OUTPUTS, OPEN = "saidas", "abertas"
OUTPUT_BYTES = 3_000_000        # of one suite: the beginning and, above all, the end
OUTPUTS_BYTES, OUTPUTS_KEEP_S = 300_000_000, 7 * 24 * 60 * 60
TESTS, ERROR_CHARS = 10, 200    # kept of each suite
_NUMBER = itertools.count(1)
WATCH_WAIT_S = 60               # for a run to appear: who starts one and the watcher together must not lose it
RECENT_BYTES = 2_000_000        # how far back a run looks for the failure that it did not repeat

TEST, SLOW, BUILD, MISSING, MEMORY, TIMEOUT, STOPPED, NOTHING, NO_RULE, RUNNER, UNKNOWN = (
    "teste", "tempo", "compilacao", "falta-pacote", "memoria", "prazo", "cancelado", "nada-rodou", "sem-regra", "rodador", "nao-identificada")
CAUSES = {TEST: "teste reprovou", SLOW: "passou, mas acima do limite de tempo", BUILD: "não compilou ou não carregou", MISSING: "falta um pacote ou programa",
          MEMORY: "faltou memória", TIMEOUT: "prazo estourado ou travou", STOPPED: "cancelado antes do fim",
          NOTHING: "nenhum teste rodou", NO_RULE: "arquivo que nenhuma regra conhece", RUNNER: "erro do próprio rodador", UNKNOWN: "causa não identificada"}

_TIMED_OUT = re.compile(r"TimeoutExpired|TimeoutError|TimeoutException|timed out|test timed out|execution timed out", re.I)
# of pytest_suite_part.py, with the lines each thread was in; after the name of the file when it was its first test
_HUNG = re.compile(r"\bTimeout \([\d:.]+\)!$", re.M)
# what `dotnet test --blame-hang-timeout` says, in any language: its collector gives the time, and later comes the name of the test
_HUNG_DOTNET = re.compile(r"'Blame'[^\n]*\b\d+\b")
_NO_MEMORY = re.compile(r"MemoryError|OutOfMemory|out of memory|std::bad_alloc|Cannot allocate memory", re.I)
_BUILD = re.compile(r"\berror (?:CS|MSB|NETSDK|NU|TS)\d+\b.*")
_NOT_LOADED = re.compile(r"SyntaxError.*|ERR_MODULE_NOT_FOUND.*|Cannot find module.*")
# what Node and the shells say of a package or a command that is not installed
_NO_PACKAGE = re.compile(r"Cannot find package '([^']+)'")
_NO_COMMAND = re.compile(r"^'([^']+)' (?:não é reconhecido como um comando|is not recognized as an internal)|\b([\w.-]+): (?:command )?not found$", re.M)
# the build of the animation is not versioned, and tests of other suites read it
_NOT_BUILT = re.compile(r"(?:No such file|ENOENT|FileNotFound|DirectoryNotFound|Could not find).*animation[\\/]+dist\b", re.I | re.S)
_SAYS_NOTHING = re.compile(r"test failed|test code failure|", re.I)      # what Node says of a file that died before its first test
_SAID_FAILED = re.compile(r"^.*\bFALH(?:A|OU)\b.*$", re.M)         # the programs of kind `script`


def shown(text: str, root: Path) -> str:
    """Without the folders of this person: the checkout is «.» and the home, «~»."""
    for folder, mark in ((str(root), "."), (str(Path.home()), "~")):
        for spelling in {folder, folder.replace("\\", "/"), folder.replace("\\", "\\\\")}:
            text = re.sub(re.escape(spelling), mark, text, flags=re.I)
    return text


def first_line(text: str, root: Path) -> str:
    """The first line of an error; the next two as well when it only announces them («Assert.Equal() Failure», «...:»)."""
    lines = [" ".join(line.split()) for line in re.sub(r"\x1b\[[0-9;]*m", "", text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    line = " | ".join(lines[:3]) if lines[0].endswith(":") or lines[0].startswith("Assert.") else lines[0]
    line = shown(line, root)
    return line if len(line) <= ERROR_CHARS else line[:ERROR_CHARS - 1] + "…"


def decoded(data: bytes) -> str:
    """The output of a suite, a line at a time: ours is UTF-8 and cmd.exe writes in the code page of the console."""
    def line(raw: bytes) -> str:
        for encoding in ("utf-8", "oem" if os.name == "nt" else "cp850"):
            with suppress(UnicodeDecodeError):
                return raw.decode(encoding)
        return raw.decode("utf-8", "replace")
    return "\n".join(map(line, data.replace(b"\r\n", b"\n").split(b"\n")))


@dataclass
class Case:
    """What one suite of a run left behind."""
    root: Path
    output: Path | None = None
    failed: dict[str, str] = field(default_factory=dict)        # test: the error
    not_loaded: dict[str, str] = field(default_factory=dict)    # test file: the error
    slow: dict[str, str] = field(default_factory=dict)          # test: what it took and its limit
    passed: set[str] = field(default_factory=set)
    warned: dict[str, float] = field(default_factory=dict)      # slow tests of somebody else: the run is clean
    build: bool = False                 # a step that only compiles failed
    ceiling: bool = False               # the RAM ceiling refused an allocation
    nothing: bool = False               # a focused run chose no test
    stopped: bool = False
    folder: str = "."                   # where the step that failed ran, from the root
    hung: str = ""                      # the runner ended a step in which no test ended any more
    broken: str = ""                    # what went wrong in the runner itself
    tree: str = ""

    def add(self, text: str) -> None:
        if self.output is not None:
            with suppress(OSError), open(self.output, "a", encoding="utf-8") as stream:
                stream.write(text)

    def text(self) -> str:
        try:
            return decoded(self.output.read_bytes()) if self.output else ""
        except OSError:
            return ""

    def took(self, timed) -> None:
        """The tests that ended (time_limit.Timed)."""
        for test in timed:
            if test.failed:
                self.failed[test.test] = test.error
            elif not test.skipped:
                self.passed.add(test.test)

    def missing(self, output: str) -> str:
        """The package or the command that is not installed, by the output, and what to do; empty when it says no such thing."""
        found = _NO_PACKAGE.search(output) or _NO_COMMAND.search(output)
        if not found:
            return ""
        what = f"falta o {'pacote' if found.re is _NO_PACKAGE else 'programa'} {next(filter(None, found.groups()))}"
        if self.folder != "." and not (self.root / self.folder / "node_modules").is_dir():
            what += f": {self.folder} está sem node_modules. Rode com --commit HEAD ou --changed --alone, que usam os da pasta principal"
        return what

    def step_failed(self, kind: str, target: str, folder: str = ".") -> None:
        """A step ended badly: what its output proves, besides the tests that said they failed."""
        self.folder = folder
        text = "" if self.failed else self.text()
        if kind == "npm" and target == "build" or kind == "dotnet" and _BUILD.search(text):
            self.build = True
        elif kind == "npm" and not self.missing(text):          # a check, like the lint
            self.failed[f"npm run {target}"] = last_line(text)
        elif kind == "script":
            for line in _SAID_FAILED.findall(text):
                self.failed.setdefault(line.strip().partition(": ")[0][:120], line)

    def why(self, code: int) -> dict | None:
        """The part of the log about this suite; None when it ended clean."""
        if not code and not (self.nothing or self.stopped or self.broken):
            return None
        errors, output = [*self.failed.values(), *self.not_loaded.values()], self.text()
        named, error = self.failed, ""
        errors = [text for text in errors if not _SAYS_NOTHING.fullmatch(text.strip())]
        if self.stopped:
            cause = STOPPED
        elif self.broken:
            cause, error = RUNNER, self.broken
        elif self.hung:
            cause, error = TIMEOUT, self.hung
        elif found := _HUNG_DOTNET.search(output):
            test = re.search(r"^[\w.]+\.(\w+)(?:\(.*\))?\s*$", output[found.end():], re.M)
            cause, error, named = TIMEOUT, f"{test[1] if test else 'um teste'} não acabou no prazo, e a rodada foi encerrada", {}
        elif not errors and (missing := self.missing(output)):
            cause, error = MISSING, missing
        elif errors and all(map(_NOT_BUILT.search, errors)):
            cause = MISSING
            error = "falta animation/dist, que não é versionada: rode «npm run build» em animation, ou com --commit HEAD ou --changed --alone"
        elif self.build:
            found = _BUILD.search(output)
            cause, error = BUILD, found[0] if found else last_line(output)
        elif self.ceiling or any(map(_NO_MEMORY.search, errors)) or not errors and _NO_MEMORY.search(output):
            cause = MEMORY
            error = next(filter(_NO_MEMORY.search, errors), "") or "o teto de RAM da rodada recusou uma alocação" * self.ceiling
        elif self.not_loaded or errors and all(map(_NOT_LOADED.search, errors)):
            cause, named = BUILD, self.not_loaded or self.failed
        elif self.failed and not errors:                        # the output is all there is to know
            found = _NOT_LOADED.search(output)
            cause, error = (BUILD, found[0]) if found else (UNKNOWN, last_line(output))
        elif self.failed:
            cause = TIMEOUT if all(map(_TIMED_OUT.search, errors)) else TEST
        elif self.slow:
            cause, named = SLOW, self.slow
        elif self.nothing:
            cause = NOTHING
        elif hung := _HUNG.search(output):
            test = re.search(r"\bin (test_\w+)", output[hung.end():])
            cause, error = TIMEOUT, f"{test[1] if test else 'um teste'} não acabou no prazo, e a rodada foi encerrada"
        else:
            cause, error = UNKNOWN, last_line(output)
        found = {"cause": cause, "code": code}
        if error:
            found["error"] = first_line(error, self.root)
        if named:
            found["tests"] = [{"name": shown(test, self.root), "error": first_line(text, self.root)} for test, text in list(named.items())[:TESTS]]
            if len(named) > TESTS:
                found["moreTests"] = len(named) - TESTS
        return found


def last_line(text: str) -> str:
    return next((line for line in reversed(text.splitlines()) if line.strip()), "")


def where(root: Path, origin: str = "") -> dict:
    """The folder, by name only, the branch, the commit and whether something was not committed. `origin`: the worktree a copy
    of --commit or --alone was made from, whose names say more than those of the copy."""
    def git(folder: Path) -> list[str]:
        done = subprocess.run(["git", "-C", str(folder), "status", "--porcelain=v2", "--branch", "--untracked-files=normal"],
                              capture_output=True, stdin=subprocess.DEVNULL)
        return done.stdout.decode("utf-8", "replace").splitlines()

    said = lambda lines, name: next((line.partition(f"# branch.{name} ")[2] for line in lines if line.startswith(f"# branch.{name} ")), "")
    try:
        here = git(root)
        there = git(Path(origin)) if origin else here
    except OSError:
        return {"folder": Path(origin or root).name}
    return {"folder": Path(origin or root).name, "branch": said(there, "head"), "commit": said(here, "oid")[:12],
            "dirty": any(not line.startswith("#") for line in here), **({"copy": True} if origin else {})}


class Log:
    """The line of one run, written when it ends. Until then the run is a file in OPEN, held by an OS lock: who is killed
    leaves it there without the lock, and the next run writes its line."""

    def __init__(self, folder: Path, root: Path, line: dict):
        self.folder, self.root, self.line = folder, root, {"id": f"{time.time_ns()}-{os.getpid()}-{next(_NUMBER)}", **line}      # the clock of Windows repeats
        self.cases: dict[str, Case] = {}
        self.failing: dict[str, dict] = {}
        self.marker = folder / OPEN / f"{self.line['id']}.json"
        self.handle = None
        with suppress(OSError):                         # only for measuring: a log that fails never fails a run
            self.marker.parent.mkdir(parents=True, exist_ok=True)
            self._sweep()
            self.handle = open(self.marker, "a+b")
            for _ in range(100):                        # a run that looks for the dead may have it for an instant
                if jq.try_lock(self.handle):
                    break
                time.sleep(0.01)
            self._mark()

    def _mark(self, **more) -> None:
        with suppress(OSError, ValueError):
            self.handle.seek(0)
            self.handle.truncate()
            failing = {"failing": self.failing} if self.failing else {}
            self.handle.write(json.dumps({**self.line, **failing, **more}, ensure_ascii=False).encode("utf-8"))
            self.handle.flush()

    def case(self, suite: str) -> Case:
        """The suite that starts now, with a file for all it prints."""
        case = self.cases[suite] = Case(self.root, self.folder / OUTPUTS / f"{self.line['id']}-{suite}.txt")
        try:
            case.output.parent.mkdir(parents=True, exist_ok=True)
            case.output.write_bytes(b"")
        except OSError:
            case.output = None
        if self.handle:
            self._mark(running=suite)
        return case

    def ended(self, suite: str, code: int) -> None:
        """A suite ended and the run goes on: whoever watches it knows now, and not when everything ends."""
        why = self.cases[suite].why(code) if suite in self.cases else {"cause": UNKNOWN} if code else None
        if why and self.handle:
            self.failing[suite] = why
            self._mark()

    def _sweep(self) -> None:
        """The runs that died without a word: killed from outside, or the computer went off."""
        for path in self.marker.parent.glob("*.json"):
            try:
                with open(path, "r+b") as handle:
                    if not jq.try_lock(handle):
                        continue                        # alive
                    try:
                        handle.seek(0)
                        line = json.loads(handle.read() or b"{}")
                        handle.truncate(0)              # an empty one was written already
                    finally:
                        jq.unlock(handle)
                last = path.stat().st_mtime
                path.unlink(missing_ok=True)
            except (OSError, ValueError):
                continue
            if not line:
                continue
            suite, why = line.pop("running", None), line.pop("failing", {})
            if suite:
                output = self.folder / OUTPUTS / f"{line['id']}-{suite}.txt"
                with suppress(OSError):
                    last = max(last, output.stat().st_mtime)        # the last thing it printed
                why[suite] = {"cause": STOPPED, "code": 130, "error": "o rodador morreu no meio", "output": f"{OUTPUTS}/{output.name}"}
                line["suites"] = {**line.get("suites", {}), suite: 130}
            self._append({**line, "ended": round(last, 1), "exit": 130, "cause": STOPPED, **({"why": why} if why else {})})

    def _append(self, line: dict) -> None:
        path = self.folder / FILE
        with suppress(OSError):
            if path.exists() and path.stat().st_size > FILE_BYTES:
                os.replace(path, path.with_suffix(".old.jsonl"))
            with open(path, "a", encoding="utf-8") as stream:
                stream.write(json.dumps(line, ensure_ascii=False) + "\n")

    def _cleared(self) -> list[dict]:
        """The failures of before that this run, over the very same tree, did not repeat: they come and go."""
        ran = {name: case for name, case in self.cases.items() if case.tree and (case.passed or not self.line["suites"].get(name, 1))}
        found = []
        for line in _lines(self.folder / FILE, RECENT_BYTES) if ran else ():
            for suite, why in (line.get("why") or {}).items():
                if suite not in ran or why.get("tree") != ran[suite].tree or why["cause"] in (STOPPED, NOTHING):
                    continue
                gone = [test["name"] for test in why.get("tests", []) if test["name"] in ran[suite].passed]
                if gone or not why.get("tests") and line.get("what") == self.line["what"] and not self.line["suites"][suite]:
                    found.append({"id": line["id"], "suite": suite, "tests": gone})
        return found

    def end(self, code: int, cause: str = "", changed=None, **line) -> dict:
        """Write the line. `cause`: of the run itself, when it is not of a suite. `changed(test)`: whether this branch made or
        changed a test that failed."""
        self.line.update(line)
        self.line["ended"] = self.line.get("ended") or round(time.time(), 1)         # read() puts them in this order
        why = {}
        for suite, case in self.cases.items():
            if found := case.why(self.line["suites"].get(suite, 0)):
                for test in found.get("tests", []) if changed else ():
                    with suppress(OSError):
                        if (mine := changed(test["name"])) is not None:
                            test["changedHere"] = mine
                why[suite] = {**found, **({"tree": case.tree} if case.tree else {}), **({"output": f"{OUTPUTS}/{case.output.name}"} if case.output else {})}
                _shorten(case.output)
            elif case.output:
                with suppress(OSError):
                    case.output.unlink(missing_ok=True)
        cause = cause or next((found["cause"] for found in why.values()), "")
        self.line |= {"exit": code, **({"cause": cause} if cause else {}), **({"why": why} if why else {})}
        if cleared := self._cleared():
            self.line["cleared"] = cleared
        self._append(self.line)
        if self.handle:
            with suppress(OSError, ValueError):
                self.handle.seek(0)
                self.handle.truncate()                  # written: whoever finds the file here writes nothing
                jq.unlock(self.handle)
            self.handle.close()
            with suppress(OSError):
                self.marker.unlink(missing_ok=True)
        _keep_outputs(self.folder / OUTPUTS)
        return why


def _shorten(path: Path | None) -> None:
    with suppress(OSError):
        if path and path.stat().st_size > OUTPUT_BYTES:
            data, head = path.read_bytes(), OUTPUT_BYTES // 10
            path.write_bytes(data[:head] + "\n[... cortado ...]\n".encode() + data[head - OUTPUT_BYTES:])


def _keep_outputs(folder: Path) -> None:
    """The newest ones, up to the limits of age and of disk."""
    total, now = 0, time.time()
    with suppress(OSError):
        files = [(path.stat().st_mtime, path.stat().st_size, path) for path in folder.glob("*.txt")]
        for when, size, path in sorted(files, reverse=True):
            total += size
            if total > OUTPUTS_BYTES or now - when > OUTPUTS_KEEP_S:
                with suppress(OSError):                 # a run of now has it open
                    path.unlink(missing_ok=True)


def _lines(path: Path, last_bytes: int | None = None) -> list[dict]:
    try:
        with open(path, "rb") as stream:
            if last_bytes and path.stat().st_size > last_bytes:
                stream.seek(-last_bytes, os.SEEK_END)
            data = stream.read()
    except OSError:
        return []
    found = []
    for line in data.decode("utf-8", "replace").splitlines():
        with suppress(ValueError):                      # cut, or half written
            found.append(json.loads(line))
    return [line for line in found if isinstance(line, dict)]


def alive(folder: Path) -> list[dict]:
    """The runs of now: asked for and not ended. One that has not begun a suite (`running`) waits."""
    found = []
    for path in (folder / OPEN).glob("*.json"):
        with suppress(OSError, ValueError), open(path, "r+b") as handle:
            if jq.try_lock(handle):                    # its runner died
                jq.unlock(handle)
            else:
                handle.seek(0)
                found.append(json.loads(handle.read()))
    return found


def read(folder: Path, since: float = 0.0) -> list[dict]:
    """The runs asked for since then, in the order they ended, as they were written, plus:
    - `cause` in every one that did not end clean: a line of an older runner only tells SLOW from the others, so UNKNOWN;
    - `wentAway` in each `why` whose failure a later run did not repeat over the same tree (the id of that run)."""
    names = [name for file in (OLD_FILE, FILE) for name in (f"{Path(file).stem}.old.jsonl", file)]
    runs = [line for name in names for line in _lines(folder / name) if line.get("asked", 0) >= since]
    runs.sort(key=lambda line: line.get("ended") or line.get("asked", 0))
    known = {line["id"]: line for line in runs if "id" in line}
    for line in runs:
        codes = [code for code in line.get("suites", {}).values() if code]
        if "cause" not in line and (codes or line.get("nothingRan")):
            line["cause"] = NOTHING if not codes else SLOW if set(codes) == {7} else UNKNOWN
        for one in line.get("cleared", []):
            if why := (known.get(one["id"], {}).get("why") or {}).get(one["suite"]):
                why["wentAway"] = line["id"]
    return runs


def _told(why: dict) -> str:
    named = [test["name"] + (f": {test['error']}" if test["error"] else "") for test in why.get("tests", [])]
    return CAUSES.get(why["cause"], why["cause"]) + "".join(f" | {text}" for text in ([why["error"]] if why.get("error") else []) + named)


def watch(folder: Path, name: str, pause=time.sleep) -> int:
    """Follows the runs of the folder of this name until they end: each failure at once, and how each run ended. A run that was
    killed writes nothing, and is told too. 0 only when all of them ended clean."""
    since, told, followed, code, seen = time.time() - 24 * 3600, set(), {}, 0, False
    say = lambda text: print(text, flush=True)
    for turn in itertools.count():
        now = {run["id"]: run for run in alive(folder) if run.get("where", {}).get("folder") == name}
        for gone in followed.keys() - now.keys():
            run = next((run for run in read(folder, since) if run.get("id") == gone), None)
            what = followed.pop(gone).get("what", "")
            code = code or int(not run or bool(run.get("exit")))
            if not run:
                say(f"ACABOU SEM RESULTADO, o rodador morreu: {what}")
                continue
            for suite, why in (run.get("why") or {}).items():
                if (gone, suite) not in told:
                    say(f"FALHOU {suite}: {_told(why)}")
            say(f"ACABOU, {'tudo passou' if not run.get('exit') else 'com falha: ' + CAUSES.get(run.get('cause'), 'código ' + str(run['exit']))}: {what}")
        followed |= now
        seen = seen or bool(now)
        for run in now.values():
            for suite, why in run.get("failing", {}).items():
                if (run["id"], suite) not in told:
                    told.add((run["id"], suite))
                    say(f"FALHOU {suite}, e a rodada continua: {_told(why)}")
        if seen and not followed:
            return code
        if not seen and turn >= WATCH_WAIT_S:
            say(f"Nenhuma rodada de testes aberta em {name} há {WATCH_WAIT_S} s: nada a vigiar")
            return 1
        pause(1)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="O registro das rodadas de teste: como cada uma acabou e por quê.")
    ap.add_argument("--hours", type=float, default=24, metavar="N", help="as últimas N horas (padrão: 24)")
    ap.add_argument("--cause", choices=CAUSES, help="só esta causa")
    ap.add_argument("--json", action="store_true", help="todas as rodadas do período, uma por linha, para outro programa ler")
    ap.add_argument("--watch", action="store_true", help="segue as rodadas desta pasta e avisa na hora em que uma suíte falha; termina junto com elas")
    options = ap.parse_args(argv)
    jq.utf8_stdio()
    folder = Path(os.environ.get("CLIPFORGE_TEST_LOCK_DIR") or Path.home() / ".cache" / "clipforge" / "run-tests")
    if options.watch:
        return watch(folder, Path(__file__).resolve().parents[1].name)
    runs = [run for run in read(folder, time.time() - options.hours * 3600) if not options.cause or run.get("cause") == options.cause]
    if options.json:
        for run in runs:
            print(json.dumps(run, ensure_ascii=False))
        return 0
    bad = [run for run in runs if run.get("cause")]
    for run in bad:
        print(f"{time.strftime('%d/%m %H:%M', time.localtime(run['asked']))}  {CAUSES.get(run['cause'], run['cause'])}: {run.get('what', '')}")
        for suite, why in (run.get("why") or {}).items():
            print(f"    {suite}: {CAUSES.get(why['cause'], why['cause'])}{'; ao repetir sem mudar nada, passou' if 'wentAway' in why else ''}{': ' + why['error'] if why.get('error') else ''}")
            for test in why.get("tests", []):
                print(f"      {test['name']}{': ' + test['error'] if test['error'] else ''}")
            if why.get("output") and (folder / why["output"]).is_file():
                print(f"      saída inteira: {folder / why['output']}")
    count = {cause: sum(run["cause"] == cause for run in bad) for cause in CAUSES}
    print(f"{len(runs)} rodada(s), {len(runs) - len(bad)} limpa(s); " + ", ".join(f"{text}: {count[cause]}" for cause, text in CAUSES.items() if count[cause]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
