"""Test runner that keeps this computer usable (docs/index.html#fila-recursos, «Suítes de teste»).

usage (from anywhere; the standard library is enough, any Python can start it):
  python scripts/run_tests.py SUITE [SUITE ...]        the whole suite(s), one at a time
  python scripts/run_tests.py SUITE -- ARGS...         focused: paths, -k, --filter... for that suite
  python scripts/run_tests.py --changed [PATH ...]     quick: the suites of what changed, without
                                                       the render tests (every agent's default)
  python scripts/run_tests.py --full                   every suite, render tests too (whoever
                                                       coordinates, once, before integrating)
  python scripts/run_tests.py --list                   suites and what each one runs
  python scripts/run_tests.py --status                 who is testing now and who waits
  python scripts/run_tests.py --measure SUITE          per-test times, peak RAM and processes
                                                       (every suite in a row: measure_suites.py)

What it guarantees (the agents used to make the computer unusable by testing together):
- one run at a time on the machine: a FIFO queue with an OS lock, shared by every worktree; the lock
  of a runner that dies is released by the system. Focused runs go before whole-suite runs that wait,
  except those that render for real (end-to-end switch on, e2e or render file): they queue as long;
- a place in the machine scheduler (kind `test-suite`, long priority), so a run and a render never
  fight for RAM; the test queue comes first, the machine second;
- priority below normal for the whole process tree;
- the tree runs inside a Windows Job Object with a RAM ceiling (--ram-mib, $CLIPFORGE_TEST_RAM_MIB,
  default DEFAULT_RAM_MIB, 0 = no ceiling). The ceiling is committed memory of all processes: an
  allocation above it fails inside the tests, and the runner says so;
- no Docker: on Windows it spends RAM on a virtual machine, gives no reliable access to the AMD GPU, and
  the tests check Windows paths;
- nothing outlives the run: Ctrl+C, the end of a step or the death of the runner kill the whole tree
  (kill-on-job-close), including build servers, browsers and FFmpeg left behind by a test.

Two levels of validation. --changed looks at `git status` (plus `git diff REF...HEAD` with --base,
or the branch against main when nothing is uncommitted; or the PATHs given) and runs the suites of
those files (CHANGE_RULES), with both sides of a shared contract, leaving out the tests marked
`render` (pytest) or [Trait("Category", "Render")] (xUnit): the files that start FFmpeg, a browser or
Blender for real and take more than 10 s on their own (pytest.ini). It ends saying how many it left out and which suites did not run.

Python: $CLIPFORGE_TEST_PYTHON, else the .venv of this checkout, else the .venv of the main checkout
(a worktree has none of its own).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEDULER_SCRIPTS = ROOT / "skills" / "clipforge-vertical-ad" / "scripts"
if str(SCHEDULER_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCHEDULER_SCRIPTS))

import jobqueue as jq  # noqa: E402  (ticket queue and OS locks shared with the machine scheduler)
import scheduler  # noqa: E402  (the machine's job queue, shared with renders and Whisper)

MACHINE_KIND = "test-suite"         # job-resources.json row

LOCK_DIR_ENV = "CLIPFORGE_TEST_LOCK_DIR"
HELD_ENV = "CLIPFORGE_TEST_LOCK_HELD"
PYTHON_ENV = "CLIPFORGE_TEST_PYTHON"
RAM_ENV = "CLIPFORGE_TEST_RAM_MIB"
# Committed memory, measured on 22/12/2026 (artifacts/test-runs/fase-g): the heaviest suites commit under
# 3 GiB (vertical-ad, animation). The ceiling leaves twice that and only has to stop a runaway test.
DEFAULT_RAM_MIB = 6 * 1024
E2E_RAM_MIB = 10 * 1024             # end-to-end runs (Blender, browsers on the GPU): not measured
CTRL_C_GRACE_S = 5.0
LEFTOVER_GRACE_S = 2.0
SLOWEST = 20
# MSBuild and Roslyn keep servers alive for the next build. Inside the job they would be killed at the
# end of the step while another agent's build talks to them, and outside it they escape the ceiling.
DOTNET_ENV = {"DOTNET_CLI_USE_MSBUILD_SERVER": "0", "MSBUILDDISABLENODEREUSE": "1", "UseSharedCompilation": "false"}


@dataclass(frozen=True)
class Step:
    kind: str                       # pytest | dotnet | node | npm
    target: str                     # test path, project or npm script, relative to cwd
    cwd: str = "."
    tests: bool = True              # False: build or lint, skipped on a focused run


SUITES: dict[str, tuple[Step, ...]] = {
    "scripts": (Step("pytest", "scripts/tests"),),
    "vertical-ad": (Step("pytest", "skills/clipforge-vertical-ad/tests"),),
    "scene3d": (Step("pytest", "scene3d"),),
    "pixelstudio": (Step("pytest", "pixelstudio/tests"),),
    "worker": (Step("pytest", "worker/tests"),),
    "animation-composer": (Step("pytest", "skills/clipforge-animation-composer/tests"),),
    "motion-composer": (Step("pytest", "skills/clipforge-motion-composer/tests"),),
    "animation-benchmarks": (Step("pytest", "skills/clipforge-animation-benchmarks/tests/voice"),
                             Step("node", "skills/clipforge-animation-benchmarks/tests/render/helpers.test.mjs")),
    "core": (Step("dotnet", "backend/tests/ClipForge.Core.Tests/ClipForge.Core.Tests.csproj"),),
    "api": (Step("dotnet", "backend/tests/ClipForge.Api.Tests/ClipForge.Api.Tests.csproj"),),
    "animation": (Step("npm", "build", "animation", tests=False),
                  Step("node", "tests/**/*.test.ts", "animation"),
                  Step("npm", "lint:determinism", "animation", tests=False)),
    "animation-render": (Step("node", "test/unit/*.test.mjs", "animation/render"),),
    "frontend": (Step("node", "tests/**/*.test.ts", "frontend"),       # what its `npm test` runs
                 Step("npm", "build", "frontend", tests=False), Step("npm", "lint", "frontend", tests=False)),
}


# --- two levels (docs/index.html#fila-recursos, «Suítes de teste») ------------------------------

RENDER_TRAIT = '[Trait("Category", "Render")]'
NOT_RENDER_DOTNET = "Category!=Render"
DESELECTED_ENV = "CLIPFORGE_TEST_DESELECTED"
SCHEDULER_FILTER = ["--filter", "FullyQualifiedName~MachineScheduler"]
SCHEDULER_TESTS = ["test_scheduler.py", "test_machine_scheduler.py"]

# (path pattern, {suite: None for the whole suite, or the focused args of a contract's other side}).
# Every matching rule applies.
CHANGE_RULES: list[tuple[str, dict[str, list[str] | None]]] = [
    (r"backend/src/ClipForge\.Core/", {"core": None, "api": None}),
    (r"backend/src/ClipForge\.Api/", {"api": None}),
    (r"backend/tests/ClipForge\.Core\.Tests/", {"core": None}),
    (r"backend/tests/ClipForge\.Api\.Tests/", {"api": None}),
    (r"(ClipForge\.slnx|Directory\.[^/]*\.props)$", {"core": None, "api": None}),
    (r"frontend/", {"frontend": None}),
    (r"animation/render/", {"animation-render": None}),
    (r"animation/(?!render/)", {"animation": None}),
    (r"animation/fixtures/", {"core": ["--filter", "FullyQualifiedName~Animation"]}),
    (r"scene3d/", {"scene3d": None}),
    (r"pixelstudio/(?!.*\.md$)", {"pixelstudio": None}),
    (r"worker/", {"worker": None}),
    (r"skills/clipforge-vertical-ad/(?!.*\.md$)", {"vertical-ad": None}),
    (r"skills/clipforge-(animation-composer)/(?!.*\.md$)", {"animation-composer": None}),
    (r"skills/clipforge-(motion-composer)/(?!.*\.md$)", {"motion-composer": None}),
    (r"skills/clipforge-animation-benchmarks/(?!.*\.md$)", {"animation-benchmarks": None}),
    (r"skills/clipforge-editorial-selection/references/fixtures/", {"core": None}),
    # contracts shared by Python and C#: both sides, even in the quick level
    (r"skills/clipforge-vertical-ad/(scripts/(scheduler|jobqueue)\.py|scripts/job-resources\.json|tests/fixtures/scheduler/)",
     {"api": SCHEDULER_FILTER}),
    (r"backend/(src/ClipForge\.Api/Services/Scheduling/|tests/ClipForge\.Api\.Tests/(Machine)?Scheduler)",
     {"vertical-ad": SCHEDULER_TESTS}),
    (r"skills/clipforge-vertical-ad/(scripts/adlib\.py|tests/fixtures/edit-v2/)",
     {"core": ["--filter", "FullyQualifiedName~VerticalAdEdit"]}),
    (r"backend/src/ClipForge\.Core/.*VerticalAd", {"vertical-ad": ["test_edit_v2.py"]}),
    # the Skill checker reads these
    (r"(skills/|scripts/|AGENTS\.md$|docs/index\.html$|pytest\.ini$)", {"scripts": None}),
]


def plan_changed(files: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    """({suite: focused args, [] = the whole suite}, files no rule covers)."""
    wanted: dict[str, list[list[str] | None]] = {}
    unmapped = []
    for name in files:
        path = name.replace("\\", "/")
        matched = False
        for pattern, suites in CHANGE_RULES:
            if re.match(pattern, path):
                matched = True
                for suite, args in suites.items():
                    wanted.setdefault(suite, []).append(args)
        if not matched:
            unmapped.append(path)
    plan = {}
    for suite in SUITES:                        # the order of SUITES
        if suite not in wanted:
            continue
        focused = wanted[suite]
        if any(args is None for args in focused):
            plan[suite] = []
        elif focused[0][0] == "--filter":       # several contract filters of one dotnet project
            expressions = dict.fromkeys(args[1] for args in focused)
            plan[suite] = ["--filter", "|".join(expressions)]
        else:
            plan[suite] = list(dict.fromkeys(a for args in focused for a in args))
    return plan, unmapped


def git_lines(root: Path, *args: str) -> list[str]:
    out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True).stdout
    return [part for part in out.decode("utf-8", "replace").split("\0") if part]


def changed_files(base: str | None, root: Path = ROOT) -> tuple[list[str], str]:
    """(files, where they came from): what is not committed; with `base`, also what the commits since
    it changed; with nothing uncommitted and no base, what the branch changed against main."""
    try:
        files, entries = [], iter(git_lines(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"))
        for entry in entries:
            files.append(entry[3:])
            if entry[0] in "RC":
                files.append(next(entries))             # the old name of a rename
        origin = "arquivos não commitados"
        if base is None and not files:
            base = git_lines(root, "merge-base", "main", "HEAD")[0].strip()
            origin = "commits do ramo desde o main"
        elif base is not None:
            origin += f" e commits desde {base}"
        if base is not None:
            files += git_lines(root, "diff", "--name-only", "-z", f"{base}...HEAD")
    except (OSError, subprocess.CalledProcessError, IndexError) as error:
        raise UsageError(f"não consegui ler o que mudou pelo git ({error}): diga os caminhos depois de --changed") from error
    return sorted(set(files)), origin


def quick_args(step: Step, args: list[str]) -> list[str]:
    """The step's arguments without the render tests."""
    if step.kind == "pytest":
        return [*args, "-m", "not render"]
    if step.kind == "dotnet":
        if "--filter" in args:
            at = args.index("--filter") + 1
            return [*args[:at], f"({args[at]})&{NOT_RENDER_DOTNET}", *args[at + 1:]]
        return [*args, "--filter", NOT_RENDER_DOTNET]
    return args


def dotnet_render_marks(suite: str, root: Path = ROOT) -> int:
    total = 0
    for step in SUITES[suite]:
        if step.kind == "dotnet":
            folder = (root / step.target).parent
            total += sum(f.read_text(encoding="utf-8-sig", errors="replace").count(RENDER_TRAIT)
                         for f in folder.rglob("*.cs") if not {"bin", "obj"} & set(f.relative_to(folder).parts))
    return total


class UsageError(Exception):
    pass


def say(message: str) -> None:
    print(f"[run_tests] {message}", flush=True)


# --------------------------------------------------------------------------- environment

def main_checkout(root: Path = ROOT) -> Path | None:
    """The main checkout of a worktree (parent of the common .git folder), None outside Git."""
    try:
        out = subprocess.run(["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return Path(out).parent if out else None


def find_python(root: Path = ROOT) -> str:
    override = os.environ.get(PYTHON_ENV, "").strip()
    if override:
        if not Path(override).is_file():
            raise UsageError(f"{PYTHON_ENV} aponta para um arquivo que não existe: {override}")
        return override
    relative = Path(".venv", "Scripts", "python.exe") if os.name == "nt" else Path(".venv", "bin", "python")
    candidates = [root / relative]
    main = main_checkout(root)
    if main is not None:
        candidates.append(main / relative)
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise UsageError(f"não achei o .venv (procurei em {', '.join(str(c) for c in candidates)}): "
                     f"crie-o (README) ou aponte {PYTHON_ENV}")


def child_env(python: str | None = None) -> dict[str, str]:
    env = {**os.environ, "PYTHONUTF8": "1", **DOTNET_ENV}
    if python:
        env.setdefault(PYTHON_ENV, python)
    return env


def ram_ceiling(option: int | None, e2e: bool = False) -> int:
    if option is None:
        raw = os.environ.get(RAM_ENV, "").strip()
        if not raw:
            return E2E_RAM_MIB if e2e else DEFAULT_RAM_MIB
        try:
            option = int(raw)
        except ValueError as error:
            raise UsageError(f"{RAM_ENV} deve ser um inteiro de MiB (0 = sem teto): {raw!r}") from error
    if option < 0:
        raise UsageError("o teto de RAM deve ser >= 0 MiB (0 = sem teto)")
    return option


# --------------------------------------------------------------------------- commands

# Options whose value is the next argument: that value is never read as the focused test path.
_VALUE_OPTIONS = {"-k", "-m", "-c", "-p", "-o", "--ignore", "--deselect", "--rootdir", "--confcutdir",
                  "--filter", "--artifacts-path", "--results-directory", "--logger", "-s", "--settings"}


def focus(step: Step, args: list[str], root: Path = ROOT) -> tuple[list[str], bool]:
    """(args with test paths made relative to the step's folder, whether a path replaces the default
    target). A path may be written from the repository root, the step's folder or the suite's folder."""
    base = root / step.cwd
    bases = [root, base]
    if step.kind == "pytest":
        bases += [base / step.target, base / step.target / "tests"]
    elif step.kind == "node":
        bases.append(base / step.target.split("*", 1)[0])
    out, targeted, value_next = [], False, False
    for arg in args:
        head, sep, tail = arg.partition("::")
        if not value_next and head and not head.startswith("-"):
            found = next((b / head for b in bases if (b / head).exists()), None)
            if found is not None:
                arg = os.path.relpath(found, base).replace("\\", "/") + sep + tail
                targeted = True
        value_next = arg in _VALUE_OPTIONS and (step.kind == "dotnet" or arg != "-s")   # -s is a flag there
        out.append(arg)
    return out, targeted


def missing_paths(plan: dict[str, list[str]], root: Path = ROOT) -> list[str]:
    """Focused arguments that name a test file that is not there: said before waiting for the queue."""
    missing = []
    for suite, args in plan.items():
        steps = [s for s in SUITES[suite] if s.tests and s.kind in ("pytest", "node")]
        value_next = False
        for arg in args if steps else []:
            head = arg.partition("::")[0]
            is_path = (not value_next and not head.startswith("-") and not any(c in head for c in "*?[")
                       and (head.endswith((".py", ".ts", ".mjs", ".js")) or "::" in arg))
            value_next = arg in _VALUE_OPTIONS and arg != "-s"
            if is_path and not any(focus(step, [arg], root)[1] for step in steps):
                missing.append(arg)
    return missing


def command_for(step: Step, args: list[str], python: str | None, report: Path | None = None,
                root: Path = ROOT) -> list[str]:
    """The command line of a step. `report` (--measure) is the file for the per-test times."""
    if step.kind == "npm":
        npm = shutil.which("npm") or "npm"
        return [npm, "run", step.target]
    if step.kind == "dotnet":
        cmd = ["dotnet", "test", step.target, "-m:2"]
        if report is not None:
            cmd += ["--logger", f"trx;LogFileName={report.name}", "--results-directory", str(report.parent)]
        return cmd + args
    args, targeted = focus(step, args, root)
    if step.kind == "pytest":
        cmd = [python, "-m", "pytest", *([] if targeted else [step.target]), *args]
        if report is not None:
            cmd += ["--durations=0", f"--junitxml={report}"]
        return cmd
    # node: every option must come before the files, or the test file receives it
    options = [a for a in args if a.startswith("-")]
    files = [a for a in args if not a.startswith("-")]
    cmd = [shutil.which("node") or "node", "--test", *options]
    if report is not None:
        cmd += ["--test-reporter=spec", "--test-reporter-destination=stdout",
                "--test-reporter=junit", f"--test-reporter-destination={report}"]
    return cmd + (files if targeted else [step.target, *files])


def report_name(suite: str, index: int, step: Step) -> str:
    return f"{suite}-{index}.{'trx' if step.kind == 'dotnet' else 'xml'}"


# --------------------------------------------------------------------------- Windows Job Object

if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _ntdll = ctypes.WinDLL("ntdll")
    _psapi = ctypes.WinDLL("psapi", use_last_error=True)

    class _BasicLimit(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class _ExtendedLimit(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", _BasicLimit), ("IoInfo", ctypes.c_uint64 * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    class _Accounting(ctypes.Structure):
        _fields_ = [("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                    ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                    ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
                    ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]

    class _CompletionPort(ctypes.Structure):
        _fields_ = [("CompletionKey", ctypes.c_void_p), ("CompletionPort", wintypes.HANDLE)]

    class _MemoryCounters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                           "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                           "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                               ctypes.c_void_p]
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _k32.CreateIoCompletionPort.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.c_size_t, wintypes.DWORD]
    _k32.CreateIoCompletionPort.restype = wintypes.HANDLE
    _k32.GetQueuedCompletionStatus.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
                                               ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_void_p),
                                               wintypes.DWORD]
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]
    _psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MemoryCounters), wintypes.DWORD]
    _ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]

    _CREATE_SUSPENDED = 0x4
    _JOB_MEMORY, _KILL_ON_CLOSE = 0x200, 0x2000
    _BASIC_ACCOUNTING, _PID_LIST, _COMPLETION_PORT, _EXTENDED = 1, 3, 7, 9
    _MSG_JOB_MEMORY_LIMIT = 10
    _INVALID_HANDLE = wintypes.HANDLE(-1)


class ProcessTree:
    """One step's process tree. On Windows a Job Object holds it (RAM ceiling, kill on close), so a
    grandchild cannot escape and nothing survives the runner. Elsewhere a process group, without ceiling."""

    def __init__(self, ram_mib: int):
        self.ram_mib = ram_mib
        self.job = self.port = None
        self.proc: subprocess.Popen | None = None
        self._ceiling_hit = False
        if os.name != "nt":
            return
        self.job = _k32.CreateJobObjectW(None, None)
        if not self.job:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = _ExtendedLimit()
        limits.BasicLimitInformation.LimitFlags = _KILL_ON_CLOSE
        if ram_mib:
            limits.BasicLimitInformation.LimitFlags |= _JOB_MEMORY
            limits.JobMemoryLimit = ram_mib * 1024 * 1024
        if not _k32.SetInformationJobObject(self.job, _EXTENDED, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise ctypes.WinError(ctypes.get_last_error())
        # the port only tells whether an allocation was refused by the ceiling
        self.port = _k32.CreateIoCompletionPort(_INVALID_HANDLE, None, 0, 1)
        if self.port:
            info = _CompletionPort(None, self.port)
            _k32.SetInformationJobObject(self.job, _COMPLETION_PORT, ctypes.byref(info), ctypes.sizeof(info))

    def start(self, cmd: list[str], cwd: Path, env: dict[str, str]) -> subprocess.Popen:
        if os.name != "nt":
            self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, start_new_session=True,
                                         preexec_fn=lambda: os.nice(10))
            return self.proc
        # suspended until it is inside the job: a child started before that would escape it
        flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS | _CREATE_SUSPENDED
        self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, creationflags=flags)
        handle = int(self.proc._handle)  # type: ignore[attr-defined]
        if not _k32.AssignProcessToJobObject(self.job, handle):
            error = ctypes.get_last_error()
            self.proc.kill()
            raise ctypes.WinError(error)
        _ntdll.NtResumeProcess(handle)
        return self.proc

    def pids(self) -> list[int]:
        if os.name != "nt" or not self.job:
            return []
        size = 4096

        class _Pids(ctypes.Structure):
            _fields_ = [("assigned", wintypes.DWORD), ("listed", wintypes.DWORD), ("ids", ctypes.c_size_t * size)]

        info = _Pids()
        if not _k32.QueryInformationJobObject(self.job, _PID_LIST, ctypes.byref(info), ctypes.sizeof(info), None):
            return []
        return [int(info.ids[i]) for i in range(min(info.listed, size))]

    def accounting(self) -> tuple[int, int]:
        """(processes ever in the job, processes alive now)."""
        if os.name != "nt" or not self.job:
            return 0, 0
        info = _Accounting()
        if not _k32.QueryInformationJobObject(self.job, _BASIC_ACCOUNTING, ctypes.byref(info), ctypes.sizeof(info), None):
            return 0, 0
        return info.TotalProcesses, info.ActiveProcesses

    def peak_commit_mib(self) -> float | None:
        if os.name != "nt" or not self.job:
            return None
        info = _ExtendedLimit()
        if not _k32.QueryInformationJobObject(self.job, _EXTENDED, ctypes.byref(info), ctypes.sizeof(info), None):
            return None
        return info.PeakJobMemoryUsed / (1024 * 1024)

    def ceiling_hit(self) -> bool:
        if os.name != "nt" or not self.port:
            return False
        code, key, overlapped = wintypes.DWORD(), ctypes.c_size_t(), ctypes.c_void_p()
        while _k32.GetQueuedCompletionStatus(self.port, ctypes.byref(code), ctypes.byref(key),
                                             ctypes.byref(overlapped), 0):
            if code.value == _MSG_JOB_MEMORY_LIMIT:
                self._ceiling_hit = True
        return self._ceiling_hit

    def kill(self, code: int = 1) -> None:
        if os.name == "nt":
            if self.job:
                _k32.TerminateJobObject(self.job, code)
        elif self.proc is not None:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except (OSError, AttributeError):
                pass

    def close(self) -> None:
        for name in ("job", "port"):
            handle = getattr(self, name)
            if handle:
                setattr(self, name, None)
                _k32.CloseHandle(handle)


def process_info(pid: int) -> tuple[str, float] | None:
    """(image name, working set MiB) of a live process, None when it cannot be read. Windows only."""
    if os.name != "nt":
        return None
    handle = _k32.OpenProcess(0x1000 | 0x0010, False, pid)     # QUERY_LIMITED_INFORMATION | VM_READ
    if not handle:
        return None
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        length = wintypes.DWORD(len(buffer))
        if not _k32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(length)):
            return None
        counters = _MemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        ok = _psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
        return Path(buffer.value).name.lower(), counters.WorkingSetSize / (1024 * 1024) if ok else 0.0
    finally:
        _k32.CloseHandle(handle)


# --------------------------------------------------------------------------- running

@dataclass
class Peaks:
    """What a suite used: the peaks a ceiling and a table row need."""
    commit_mib: float = 0.0             # committed memory of the tree (what the ceiling limits)
    working_set_mib: float = 0.0        # physical memory of the tree, sampled (--measure)
    processes: int = 0                  # processes alive together, sampled (--measure)
    total_processes: int = 0
    images: dict[str, set] = field(default_factory=dict)    # image name -> pids seen (--measure)

    def sample(self, tree: ProcessTree) -> None:
        total = 0.0
        alive = 0
        for pid in tree.pids():
            info = process_info(pid)
            if info is None:
                continue
            alive += 1
            total += info[1]
            self.images.setdefault(info[0], set()).add(pid)
        self.working_set_mib = max(self.working_set_mib, total)
        self.processes = max(self.processes, alive)


def run_process(cmd: list[str], cwd: Path, env: dict[str, str], ram_mib: int, peaks: Peaks,
                sample: bool = False) -> int:
    """Run one step to its end inside its own tree. Ctrl+C gives the children a moment to print their
    summary (they got it too) and then kills the tree."""
    tree = ProcessTree(ram_mib)
    try:
        proc = tree.start(cmd, cwd, env)
        try:
            while proc.poll() is None:
                if sample:
                    peaks.sample(tree)
                time.sleep(0.5 if sample else 0.2)
        except KeyboardInterrupt:
            try:
                proc.wait(timeout=CTRL_C_GRACE_S)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                pass
            tree.kill(130)
            raise
        deadline = time.monotonic() + LEFTOVER_GRACE_S
        while tree.accounting()[1] and time.monotonic() < deadline:
            time.sleep(0.1)
        leftovers = [info[0] for info in map(process_info, tree.pids()) if info]
        if leftovers:
            say(f"encerrando {len(leftovers)} processo(s) que o passo deixou para trás: "
                f"{', '.join(sorted(set(leftovers)))}")
        tree.kill(0 if proc.returncode == 0 else 1)
        peak = tree.peak_commit_mib() or 0.0
        if tree.ceiling_hit():
            say(f"o teto de RAM de {ram_mib} MiB recusou uma alocação: falhas de memória neste passo vêm dele. "
                f"Se o uso for legítimo, suba com --ram-mib (ou {RAM_ENV}) e anote o pico")
            peak = min(peak, ram_mib)       # Windows counts the refused request in the job's peak
        peaks.commit_mib = max(peaks.commit_mib, peak)
        peaks.total_processes += tree.accounting()[0]
        return proc.returncode
    finally:
        if tree.proc is not None and tree.proc.poll() is None:
            tree.kill()
        tree.close()


# --------------------------------------------------------------------------- measurement report

def test_times(report: Path) -> list[tuple[str, float]]:
    """[(test, seconds)] of a junit XML (pytest, node) or a TRX (dotnet)."""
    root = ET.parse(report).getroot()
    if root.tag.endswith("TestRun"):
        out = []
        for result in root.iter():
            if result.tag.endswith("UnitTestResult") and result.get("duration"):
                hours, minutes, seconds = result.get("duration").split(":")
                out.append((result.get("testName", "?"), int(hours) * 3600 + int(minutes) * 60 + float(seconds)))
        return out
    out = []
    for case in root.iter("testcase"):
        name = f"{case.get('classname', '')}::{case.get('name', '?')}".strip(":")
        out.append((name, float(case.get("time") or 0)))
    return out


def slowest_table(times: list[tuple[str, float]], limit: int = SLOWEST) -> str:
    total = sum(t for _, t in times)
    top = sorted(times, key=lambda item: item[1], reverse=True)[:limit]
    share = 100 * sum(t for _, t in top) / total if total else 0
    lines = [f"{len(times)} teste(s), {total:.1f} s somados; os {len(top)} mais lentos são {share:.0f}% do tempo:"]
    lines += [f"  {i:2d}. {seconds:8.2f} s  {name}" for i, (name, seconds) in enumerate(top, 1)]
    return "\n".join(lines)


def write_measure(directory: Path, suite: str, seconds: float, code: int, peaks: Peaks, reports: list[Path]) -> None:
    times: list[tuple[str, float]] = []
    for report in reports:
        try:
            times += test_times(report)
        except (OSError, ET.ParseError, ValueError) as error:
            say(f"sem tempos por teste em {report.name}: {error}")
    images = {name: len(pids) for name, pids in sorted(peaks.images.items())}
    summary = {"suite": suite, "exitCode": code, "seconds": round(seconds, 1),
               "peakCommitMiB": round(peaks.commit_mib), "peakWorkingSetMiB": round(peaks.working_set_mib),
               "peakProcesses": peaks.processes, "totalProcesses": peaks.total_processes, "processesByImage": images,
               "slowest": [{"test": n, "seconds": round(s, 3)} for n, s in
                           sorted(times, key=lambda item: item[1], reverse=True)[:SLOWEST]],
               "tests": len(times), "testSeconds": round(sum(s for _, s in times), 1)}
    (directory / f"{suite}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    say(f"medição de {suite}: {seconds:.0f} s de relógio, pico de {peaks.commit_mib:.0f} MiB comprometidos "
        f"({peaks.working_set_mib:.0f} MiB residentes), {peaks.processes} processo(s) juntos, "
        f"{peaks.total_processes} no total: {', '.join(f'{n} ×{c}' for n, c in images.items()) or '-'}")
    if times:
        print(slowest_table(times), flush=True)
    say(f"arquivos da medição em {directory}")


# --------------------------------------------------------------------------- machine lock

def lock_dir() -> Path:
    # outside %LOCALAPPDATA%: a folder an MSIX app creates there is private to the app
    return Path(os.environ.get(LOCK_DIR_ENV) or Path.home() / ".cache" / "clipforge" / "run-tests")


@contextmanager
def machine_place(description: str, stage: str | None = None, **need):
    """The machine scheduler's turn of the run (docs/index.html#fila-recursos). Always a long job: a
    test never passes ahead of a preview the user is waiting for. The ticket goes to the children
    (HELD_ENV), so a test that asks this same scheduler runs inside it instead of waiting for it. `stage`
    starts with the suite, which picks its row of `stages` in the table and keys its history; `need` is
    machine_need's."""
    with scheduler.machine_turn(MACHINE_KIND, description, priority=jq.LONG, label="run_tests: máquina",
                                stage=stage, **need) as turn:
        yield turn.ticket


@contextmanager
def test_turn(description: str, focused: bool, directory: Path | None = None, poll: float = 2.0):
    """One test run at a time on the machine. A run started by a test of a run that holds the turn
    goes on inside it (it would wait for its own parent for ever)."""
    queue = (directory or lock_dir()) / "queue"
    if scheduler.measuring_tree() is not None:
        # measured (scheduler.py --measure): a run that holds this queue may be waiting for the machine,
        # that is, for this measurement to end
        yield ""
        return
    held = os.environ.get(HELD_ENV, "").strip()
    if held and jq._TICKET_RE.match(held) and (queue / held).is_file() and not jq._is_stale(queue / held, time.time_ns()):
        yield held
        return
    with jq.fifo_turn(queue, description, poll=poll, label="run_tests",
                      priority=jq.SHORT if focused else jq.LONG) as turn:
        yield turn.ticket


def run_suite(name: str, args: list[str], python: str | None, ram_mib: int, env: dict[str, str],
              report_dir: Path | None, root: Path = ROOT, quick: bool = False) -> int:
    peaks = Peaks()
    reports: list[Path] = []
    started = time.monotonic()
    code = 0
    for index, step in enumerate(SUITES[name]):
        if args and not step.tests:
            say(f"{name}: execução focada, pulei «{step.kind} {step.target}»")
            continue
        report = report_dir / report_name(name, index, step) if report_dir and step.kind != "npm" else None
        step_args = args if step.tests else []
        if quick and step.tests:
            step_args = quick_args(step, step_args)
        cmd = command_for(step, step_args, python, report, root)
        if quick and step.kind == "pytest":
            cmd += ["-p", "pytest_render_count"]       # scripts/pytest_render_count.py
        say(f"{name}: {subprocess.list2cmdline([Path(cmd[0]).name, *cmd[1:]])} (em {step.cwd})")
        code = run_process(cmd, root / step.cwd, env, ram_mib, peaks, sample=report_dir is not None)
        if quick and step.kind == "pytest" and code == 5:
            say(f"{name}: nenhum teste rápido nesta seleção")
            code = 0
        if report is not None and report.exists():
            reports.append(report)
        if code:
            break                       # a failed build makes the next steps meaningless
    seconds = time.monotonic() - started
    if report_dir is not None:
        write_measure(report_dir, name, seconds, code, peaks, reports)
    say(f"{name}: {'ok' if code == 0 else f'FALHOU (código {code})'} em {seconds:.0f} s, "
        f"pico de {peaks.commit_mib:.0f} MiB")
    return code


E2E_SWITCH = re.compile(r"CLIPFORGE_[A-Z0-9_]*E2E")        # the variables that turn end-to-end tests on


def focused_files(plan: dict[str, list[str]], root: Path = ROOT) -> list[Path]:
    """The pytest files named by the arguments of the plan."""
    paths = [root / step.cwd / arg.partition("::")[0] for suite, args in plan.items() for step in SUITES[suite]
             if step.kind == "pytest" for arg in focus(step, args, root)[0]]
    return [p for p in paths if p.suffix == ".py" and p.is_file()]


def dotnet_args(plan: dict[str, list[str]]) -> list[str]:
    return [arg for suite, args in plan.items() if any(s.kind == "dotnet" for s in SUITES[suite]) for arg in args]


def end_to_end(plan: dict[str, list[str]], root: Path = ROOT) -> bool:
    """Whether the run starts Blender, the GPU or a browser chain for real: an end-to-end switch on, an e2e
    file or an end-to-end filter. Such a run takes the whole machine and the wider RAM ceiling."""
    return any(v == "1" and E2E_SWITCH.fullmatch(k) for k, v in os.environ.items()) \
        or any("e2e" in p.name for p in focused_files(plan, root)) \
        or any(word in arg for arg in dotnet_args(plan) for word in ("E2E", "EndToEnd"))


def renders_for_real(plan: dict[str, list[str]], root: Path = ROOT) -> bool:
    """Whether a focused run will take minutes (end to end, a file or filter of render tests). It then
    queues as long, so the short runs pass ahead of it."""
    return end_to_end(plan, root) \
        or any("Category=Render" in arg for arg in dotnet_args(plan)) \
        or any("pytest.mark.render" in p.read_text(encoding="utf-8", errors="replace") for p in focused_files(plan, root))


def machine_need(plan: dict[str, list[str]], e2e: bool) -> dict:
    """What the machine turn declares beyond the row of its stage. One suite: nothing, the row has it. Several
    run one after the other: the largest peaks among them. End to end: the whole machine, GPU included."""
    if e2e:
        return {"need": scheduler.whole_machine(scheduler.load_profile(), True)}
    if len(plan) == 1:
        return {}
    row = scheduler.load_table()[MACHINE_KIND]
    rows = [{**row, **(row.get("stages") or {}).get(suite, {})} for suite in plan]
    return {"declare": {key: max(r[key] for r in rows) for key in scheduler.DECLARE_KEYS}}


def summarize(results: dict[str, int], plan: dict[str, list[str]], deselected: int, quick: bool) -> None:
    """What passed and, above all, what did not run: «ok» of the quick level is not a full validation."""
    failed = [s for s, code in results.items() if code]
    say(f"{'FALHARAM: ' + ', '.join(failed) if failed else 'tudo ok'} "
        f"({', '.join(s + (' [só o contrato]' if plan[s] else '') for s in results)})")
    if not quick:
        say("validação completa das suítes. Os testes ligados por variável de ambiente (E2E com navegador, "
            "Blender ou GPU) continuam à parte")
        return
    marks = sum(dotnet_render_marks(s) for s in plan)
    say(f"validação RÁPIDA, não é a completa. Pulados por serem de render (FFmpeg, navegador ou Blender de "
        f"verdade): {deselected} teste(s) do pytest e {marks} marca(s) «Category=Render» do .NET")
    missing = [s for s in SUITES if s not in plan]
    if missing:
        say(f"suítes que não rodaram: {', '.join(missing)}. Antes de integrar, quem coordena roda --full")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Roda uma suíte por vez, em prioridade baixa e com teto de RAM.",
                                 epilog="O que vier depois de «--» vai para o pytest, o dotnet test ou o node --test da suíte.")
    ap.add_argument("suites", nargs="*", metavar="SUITE",
                    help=f"uma ou mais de: {', '.join(SUITES)} (com --changed: caminhos mexidos)")
    ap.add_argument("--changed", action="store_true",
                    help="validação rápida: as suítes do que mudou (git), sem os testes marcados render")
    ap.add_argument("--base", metavar="REF", help="com --changed: inclui o que os commits desde REF mudaram")
    ap.add_argument("--full", action="store_true", help="validação completa: todas as suítes, com os testes de render")
    ap.add_argument("--list", action="store_true", help="mostra as suítes e o que cada uma roda")
    ap.add_argument("--status", action="store_true", help="mostra quem está testando e quem espera")
    ap.add_argument("--ram-mib", type=int, metavar="MIB",
                    help=f"teto de memória comprometida da árvore (padrão {DEFAULT_RAM_MIB} ou {RAM_ENV}; 0 = sem teto)")
    ap.add_argument("--measure", action="store_true",
                    help="guarda tempo por teste, pico de RAM e de processos e mostra os 20 mais lentos")
    ap.add_argument("--report", type=Path, metavar="PASTA",
                    help="com --measure: onde gravar (padrão artifacts/test-runs/<data>-<hora>)")
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")     # a pipe on Windows is cp1252
        except (AttributeError, ValueError):
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    args: list[str] = []
    if "--" in argv:
        cut = argv.index("--")
        argv, args = argv[:cut], argv[cut + 1:]
    options = parser().parse_args(argv)
    if options.list:
        for name, steps in SUITES.items():
            print(f"{name:22s} " + "; ".join(f"{s.kind} {s.target}" + (f" (em {s.cwd})" if s.cwd != "." else "")
                                             for s in steps))
        return 0
    if options.status:
        code = jq.status(lock_dir() / "queue", "suítes de teste")
        say("quem tem a vez ainda pode estar esperando a máquina: scheduler.py --status mostra o trabalho test-suite")
        return code
    try:
        if options.changed and options.full:
            raise UsageError("escolha --changed ou --full")
        if options.base and not options.changed:
            raise UsageError("--base só vale com --changed")
        if (options.changed or options.full) and args:
            raise UsageError("«--» não vale com --changed nem com --full")
        if options.full and options.suites:
            raise UsageError("--full roda todas as suítes: não diga quais")
        if options.changed:
            if options.suites:
                files, origin = [p.replace("\\", "/") for p in options.suites], "caminhos informados"
            else:
                files, origin = changed_files(options.base)
            plan, unmapped = plan_changed(files)
            say(f"{len(files)} arquivo(s) ({origin}): "
                + (", ".join(f"{s}{' (só o contrato)' if a else ''}" for s, a in plan.items()) or "nenhuma suíte"))
            if unmapped:
                say(f"sem suíte: {', '.join(unmapped[:8])}{f' e mais {len(unmapped) - 8}' if len(unmapped) > 8 else ''}")
            if not plan:
                return 0
        elif options.full:
            plan = {name: [] for name in SUITES}
        else:
            unknown = [s for s in options.suites if s not in SUITES]
            if unknown or not options.suites:
                raise UsageError((f"suíte desconhecida: {unknown[0]}. " if unknown else "diga a suíte. ")
                                 + f"Suítes: {', '.join(SUITES)}")
            if args and len(options.suites) > 1:
                raise UsageError("argumentos depois de «--» valem para uma suíte só")
            if args and not any(step.tests for step in SUITES[options.suites[0]]):
                raise UsageError(f"a suíte {options.suites[0]} não tem testes para focar")
            plan = {name: args for name in options.suites}
            if lost := missing_paths(plan):
                raise UsageError(f"não existe: {', '.join(lost)} (caminho a partir da raiz, da pasta da suíte ou "
                                 "da pasta de testes dela)")
        e2e = end_to_end(plan)
        ram_mib = ram_ceiling(options.ram_mib, e2e)
        kinds = {step.kind for s in plan for step in SUITES[s]}
        python = find_python() if "pytest" in kinds else None
        if python is None:
            try:
                python_for_env = find_python()          # C# tests that call the real scripts
            except UsageError:
                python_for_env = None
        else:
            python_for_env = python
        report_dir = None
        if options.measure or options.report:
            report_dir = (options.report or ROOT / "artifacts" / "test-runs" /
                          datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
            report_dir.mkdir(parents=True, exist_ok=True)
    except UsageError as error:
        say(str(error))
        return 2
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    what = "--changed: " if options.changed else "--full: " if options.full else ""
    description = f"{what}{' '.join(plan)}{' -- ' + ' '.join(args) if args else ''} ({ROOT.name})"
    # the first word is the suite (its row in the table); the whole label keys the history
    mode = "focada" if args else "completa" if options.full else "rapida" if options.changed else ""
    stage = f"{next(iter(plan)) if len(plan) == 1 else '+'.join(plan)} {mode}".strip()
    failed, results, deselected = 0, {}, 0
    try:
        short = (bool(args) or options.changed) and not renders_for_real(plan)
        with test_turn(description, focused=short) as ticket, \
                machine_place(description, stage, **machine_need(plan, e2e)) as place:
            env = {**child_env(python_for_env), HELD_ENV: ticket, scheduler.HELD_ENV: place}
            with tempfile.TemporaryDirectory(prefix="run-tests-") as scratch:
                counter = Path(scratch) / "deselected"
                if options.changed:
                    env[DESELECTED_ENV] = str(counter)
                    env["PYTHONPATH"] = os.pathsep.join(
                        p for p in [str(ROOT / "scripts"), os.environ.get("PYTHONPATH", "")] if p)
                for name, focused in plan.items():
                    results[name] = run_suite(name, focused, python, ram_mib, env, report_dir, quick=options.changed)
                    failed = failed or results[name]
                if counter.exists():
                    deselected = sum(int(line) for line in counter.read_text().split())
    except KeyboardInterrupt:
        say("interrompido: a árvore de processos foi encerrada")
        return 130
    if options.changed or options.full:
        summarize(results, plan, deselected, quick=options.changed)
    return failed


if __name__ == "__main__":
    sys.exit(main())
