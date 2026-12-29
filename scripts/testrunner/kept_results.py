"""Reuse of a result that passed (docs/index.html#fila-recursos, «Suítes de teste»): what the tests can see of the
checkout and of the machine, in one key, and the small files with what passed."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import changed_tests
import scheduler
import suite_map
import suite_parts
import time_limit
from testrunner import changes, common

# One hash of the whole tree, not one per suite: the suites read far outside their folders (the Skill checker
# reads the docs, xUnit runs the Python scripts, the ad reads the animation), and a dependency forgotten in a
# list would turn into a false «ok».
# The folder and the commit are not in the key: what an agent tested serves who joins the same files in another
# worktree. A suite that asked Git about the project depends on both, and Git itself tells (asked_this_repository).
REUSE_MAX_AGE_S = 24 * 60 * 60      # what the key cannot see (fonts, drivers, system updates) gets a day at most

# the code running, not the files of later
RUNNER_SHA = hashlib.sha256(b"".join(Path(file).read_bytes() for file in (
    Path(__file__).parents[1] / "run_tests.py", *sorted(Path(__file__).parent.glob("*.py")),
    suite_map.__file__, suite_parts.__file__, time_limit.__file__))).hexdigest()

# Variables that change at every run or shell and never what a test does. The RAM ceiling is in the key itself.
NEUTRAL_ENV = {changed_tests.BASE_ENV, common.LOCK_DIR_ENV, common.HELD_ENV, common.RAM_ENV, common.FIRST_ENV, common.DELIVERY_ENV, common.ORIGIN_ENV, "CLIPFORGE_TEST_DESELECTED", suite_parts.RECORD_ENV, scheduler.HELD_ENV, scheduler.MEASURE_HELD_ENV,
               scheduler.LABEL_ENV, scheduler.CLASS_ENV, "CLIPFORGE_LOCK_OWNER"}
ENV_PREFIXES = ("CLIPFORGE_", "PYTHON", "PYTEST_", "NODE_", "NPM_CONFIG_", "DOTNET_", "MSBUILD", "VSTEST", "NUGET_", "ASPNETCORE_")
ENV_NAMES = {"CI", "TZ", "LANG", "LC_ALL", "CHROME_PATH"}
BROWSERS = tuple(f"C:/Program Files{x86}/{app}.exe" for x86 in ("", " (x86)")
                 for app in ("Google/Chrome/Application/chrome", "Microsoft/Edge/Application/msedge"))

# Ignored by Git and either rebuilt from the tree by the suite that uses it or never read by a test.
GENERATED = {"node_modules", "bin", "obj", "__pycache__", ".pytest_cache", "artifacts", ".venv", ".venv-narration",
             ".cache", ".vs", ".vscode", ".idea", "data", "Clips", "videos", "pacotes"}
DIST = "animation/dist"             # ignored, and read by suites that do not build it
REBUILDS_DIST = {"animation", "library"}       # their first step builds it: the old content does not matter

# Written by the `frontend` suite itself and read by no test (test_runner_kept_results.py looks for one): dated in the key, it
# threw away every result that had passed, at each run of that suite.
WRITTEN_ONLY = ("frontend/dist",)


def another_checkout(folder: Path) -> bool:
    """A copy of this repository inside this one, like those of .claude/worktrees. A model that came with its own .git is not one."""
    return (folder / ".git").exists() and (folder / "scripts" / "run_tests.py").is_file()


def ignored_files(root: Path, name: str) -> list[Path]:
    """The files of something that Git ignores and a test may read. What is generated and other copies of the repository are cut
    before going in: eight copies were 131,000 files at each reading, and a change in one threw away the results of this one."""
    def left_out(path: Path) -> bool:
        return path.name in GENERATED or path.relative_to(root).as_posix() in (DIST, *WRITTEN_ONLY) or another_checkout(path)
    top = root / name
    if not top.is_dir():
        return [top] if top.is_file() else []
    if left_out(top):
        return []
    found = []
    for base, folders, files in os.walk(top):
        folders[:] = [folder for folder in folders if not left_out(Path(base, folder))]
        found += [path for file in files if file not in GENERATED and (path := Path(base, file)).is_file()]
    return sorted(found)


@dataclass(frozen=True)
class TreeState:
    """What the tests can see of the checkout. `content` and `dist` go to the key; `stamps` (size and time of every
    file) only tells whether something was written during a run, even if it was put back. `place` is the folder, HEAD and
    the index, for the suites that ask Git; `exact` has the line endings, which `content` leaves out where Git changes them."""
    content: str
    dist: str
    stamps: str
    root: str = ""
    place: str = ""
    exact: str = ""

    @property
    def short(self) -> str:
        """For the log: two runs with the same one saw the same files."""
        return hashlib.sha256(f"{self.content}{self.dist}".encode("utf-8")).hexdigest()[:12]


def rewritten_at_checkout(lines: list[str]) -> bool:
    """Whether Git picks the line ending of this file in each copy (`ls-files --eol`). An agent's tool writes LF and the merge
    brings the same file with CRLF. A fixture marked -text, or a file of mixed endings, is always compared byte by byte."""
    return lines[-1] == "attr/text=auto" and lines[0] in ("i/lf", "i/") and lines[1] in ("w/lf", "w/crlf")


def tree_state(root: Path = common.ROOT) -> TreeState | None:
    """None when it cannot be read whole (not a Git checkout, a file in use): then nothing is reused."""
    content, dist, stamps, place, exact = (hashlib.sha256() for _ in range(5))

    def add(name: str, path: Path, git_changes_the_lines: bool) -> None:
        # the bytes on disk, not `git diff`: that one hides line endings and files marked assume-unchanged
        info, data = path.stat(), path.read_bytes()
        exact.update(f"{name}\0{hashlib.sha256(data).hexdigest()}\n".encode("utf-8"))
        if git_changes_the_lines:
            data = data.replace(b"\r\n", b"\n")
        content.update(f"{name}\0{hashlib.sha256(data).hexdigest()}\n".encode("utf-8"))
        stamps.update(f"{name}\0{info.st_size}\0{info.st_mtime_ns}\n".encode("utf-8"))

    try:
        for part in ([str(root)], changes.git_lines(root, "rev-parse", "HEAD"),
                     changes.git_lines(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")):
            place.update("\0".join(part).encode("utf-8") + b"\n")
        # every file Git has or would take, with how it treats the line endings
        listed = (line.partition("\t") for line in changes.git_lines(
            root, "ls-files", "-z", "--eol", "--cached", "--others", "--exclude-standard"))
        for name, lines in sorted({name: how.split() for how, _, name in listed}.items()):
            path = root / name
            if path.is_file():
                add(name, path, rewritten_at_checkout(lines))
            else:                                           # deleted, or another checkout inside this one
                content.update(f"{name}\0-\n".encode("utf-8"))
        ignored = changes.git_lines(root, "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory")
        for name in sorted(ignored):
            if GENERATED & set(Path(name).parts):
                continue
            # a voice, a model, a recording: too large to read each time, dated instead
            for file in ignored_files(root, name):
                info = file.stat()
                content.update(f"{file.relative_to(root)}\0{info.st_size}\0{info.st_mtime_ns}\n".encode("utf-8"))
        for file in sorted((root / DIST).rglob("*")):
            if file.is_file():
                dist.update(f"{file.relative_to(root)}\0{hashlib.sha256(file.read_bytes()).hexdigest()}\n".encode("utf-8"))
        for lock in sorted(changes.git_lines(root, "ls-files", "-z", "--", "*package-lock.json")):
            installed = (root / lock).parent / "node_modules" / ".package-lock.json"      # what npm really installed
            content.update(f"{lock}\0{hashlib.sha256(installed.read_bytes()).hexdigest() if installed.is_file() else '-'}\n"
                           .encode("utf-8"))
    except (OSError, subprocess.CalledProcessError):
        return None
    return TreeState(content.hexdigest(), dist.hexdigest(), stamps.hexdigest(), str(root), place.hexdigest(), exact.hexdigest())


GIT_TRACE = "GIT_TRACE2_EVENT"      # a folder where every git process, a grandchild too, says which repository it opened


def asked_this_repository(traces: Path) -> bool:
    """Whether a git process of the suite opened anything but a repository made by a test in the temporary folder: then the
    result may depend on the folder, the commit or the index. In doubt, yes."""
    temporary = Path(os.path.realpath(tempfile.gettempdir()))
    try:
        return any(not Path(os.path.realpath(json.loads(line)["worktree"])).is_relative_to(temporary)
                   for file in traces.iterdir() for line in file.read_text(encoding="utf-8").splitlines() if '"def_repo"' in line)
    except (OSError, ValueError, KeyError, TypeError):
        return True


def _file_identity(path: str | Path | None) -> list | None:
    try:
        info = Path(path).stat()
        return [str(path), info.st_size, info.st_mtime_ns]
    except (OSError, TypeError):
        return None


def tools_identity(python: str | None, env: dict[str, str]) -> dict:
    """Everything outside the tree that decides what a test does here: machine, tools and variables."""
    packages = ("import sys, importlib.metadata as m; print(sys.version); "
                "print(sorted({f\"{d.metadata['Name']}=={d.version}\" for d in m.distributions()}))")
    programs = [shutil.which(name) for name in ("node", "npm", "dotnet", "ffmpeg", "ffprobe", "git")]
    shell = Path.home() / ".cache" / "clipforge" / "chrome-headless-shell" / "browser.json"
    # the worktrees of one repository share the results; the main checkout has folders outside Git that they do not see
    common_dir = common.tool_answer("git", "-C", str(common.ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir")
    return {"runner": RUNNER_SHA, "repository": [common_dir, (common.ROOT / ".git").is_dir()], "machine": [platform.node(), platform.platform(), os.cpu_count()],
            "python": [_file_identity(python), common.tool_answer(python, "-c", packages) if python else None],
            "node": common.tool_answer(shutil.which("node") or "node", "--version"),
            "dotnet": common.tool_answer(shutil.which("dotnet") or "dotnet", "--version"),
            "programs": [_file_identity(p) for p in (*programs, *BROWSERS, os.environ.get("CHROME_PATH"), shell)],
            "env": {k: v for k, v in sorted(env.items())
                    if (k.upper().startswith(ENV_PREFIXES) or k.upper() in ENV_NAMES) and k.upper() not in NEUTRAL_ENV}}


def reusable_args(args: list[str]) -> bool:
    """Whether the focused arguments only choose tests of this tree. Anything else (a report to write, `-s` to look
    at the output, `--lf`, which reads the last run, a file outside the tree) always runs."""
    value_next = False
    for arg in args:
        if value_next:
            value_next = False
        elif arg in ("-k", "-m", "--filter"):
            value_next = True
        elif arg.startswith("-"):
            if arg not in ("-q", "-v", "-vv", "-x") and not arg.startswith("--test-name-pattern="):
                return False
        elif Path(arg.partition("::")[0]).is_absolute() or ".." in Path(arg.partition("::")[0]).parts:
            return False
    return True


class Reuse:
    """The results that passed, one small file per key under lock_dir()/passed. Never keeps a value of the
    environment, only the hash of the key."""

    def __init__(self, identity: dict, quick: bool, ram_mib: int, read: bool, write: bool, directory: Path | None = None):
        self.identity, self.quick, self.ram_mib = identity, quick, ram_mib
        self.read, self.write = read, write
        self.directory = directory or common.lock_dir() / "passed"

    def path(self, suite: str, args: list[str], state: TreeState) -> Path:
        key = {"identity": self.identity, "suite": suite, "steps": repr(suite_map.SUITES[suite]), "args": args,
               "level": "quick" if self.quick else "full", "ramMiB": self.ram_mib, "tree": state.content,
               "dist": None if suite in REBUILDS_DIST else state.dist}
        return self.directory / (hashlib.sha256(json.dumps(key, sort_keys=True).encode("utf-8")).hexdigest() + ".json")

    @staticmethod
    def allowed(suite: str, args: list[str]) -> bool:
        # RENDER_SUITES depend on the GPU, its driver and what else the machine draws: they always run
        return suite not in suite_map.RENDER_SUITES and reusable_args(args)

    def find(self, suite: str, args: list[str], state: TreeState | None, answers=None) -> dict | None:
        """`answers(test)`: whether who asks answers for the time of a test. Without it, for all of them, as --full does."""
        if not self.read or state is None or not self.allowed(suite, args):
            return None
        try:
            record = json.loads(self.path(suite, args, state).read_text(encoding="utf-8"))
            age = time.time() - record["finished"]
            same_place = record["place"] in (None, state.place)
            # only between two folders, and never for the whole validation, a line ending that Git picks is let through
            same_lines = record["exact"] == state.exact or (self.quick and record["root"] != state.root)
            fresh = 0 <= age <= REUSE_MAX_AGE_S and record["suite"] == suite
            # it passed with somebody else's slow test in it: its author, and --full, still have to measure it
            not_mine = all(answers and not answers(test) for test in record["warned"])
            return record if fresh and same_place and same_lines and not_mine else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def keep(self, suite: str, args: list[str], before: TreeState | None, after: TreeState | None, code: int,
             seconds: float, deselected: int, asked_git: bool = True, warned: tuple[str, ...] = ()) -> None:
        if not self.write or before is None or not self.allowed(suite, args):
            return
        path = self.path(suite, args, before)
        if code:
            path.unlink(missing_ok=True)            # it passed before and fails now: that pass proves nothing
            return
        if after is None or (before.content, before.exact, before.stamps) != (after.content, after.exact, after.stamps) \
                or (suite not in REBUILDS_DIST and before.dist != after.dist) or (asked_git and before.place != after.place):
            common.say(f"{suite}: a árvore mudou durante a rodada, então este resultado não será reaproveitado")
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        for old in self.directory.iterdir():
            try:
                if time.time() - old.stat().st_mtime > REUSE_MAX_AGE_S:
                    old.unlink()
            except OSError:
                pass                                # another worktree's runner removed it first
        record = {"suite": suite, "finished": time.time(), "seconds": round(seconds, 1), "deselected": deselected,
                  "root": before.root, "place": before.place if asked_git else None, "exact": before.exact, "warned": sorted(warned)}
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(json.dumps(record), encoding="utf-8")
        os.replace(temporary, path)


def say_reused(suite: str, record: dict) -> None:
    minutes = (time.time() - record["finished"]) / 60
    where = f", na pasta {Path(record['root']).name}" if record["root"] not in ("", str(common.ROOT)) else ""
    common.say(f"{suite}: REAPROVEITADO, não rodou agora. Passou em {datetime.fromtimestamp(record['finished']):%d/%m %H:%M} "
               f"(há {minutes:.0f} min, levou {record['seconds']:.0f} s{where}) com os mesmos arquivos, os mesmos argumentos e as mesmas "
               "ferramentas. Para rodar de novo: --no-reuse"
               + (f". Tinha teste lento de outra mudança, que o --full cobra: {common.some(record['warned'], 3)}" if record["warned"] else ""))


def say_together(suite: str, record: dict) -> None:
    common.say(f"{suite}: PASSOU JUNTO com a mudança de outra(s) rodada(s) (há {(time.time() - record['finished']) / 60:.0f} min, levou "
               f"{record['seconds']:.0f} s). Também estavam na cópia: {common.some(record['with']) or 'os mesmos arquivos'}")
    common.say(f"{suite}: isto não prova a sua mudança sozinha. Se esses arquivos não entrarem no commit, rode de novo com --no-reuse")
