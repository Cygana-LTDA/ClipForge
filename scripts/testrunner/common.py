"""What every part of the test runner uses: where the repository is, the names of the variables, lanes and exit codes, how it
speaks, and the Python, the environment and the ceiling of the steps. It imports no other part."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MACHINE_KIND = "test-suite"         # job-resources.json row

LOCK_DIR_ENV = "CLIPFORGE_TEST_LOCK_DIR"
HELD_ENV = "CLIPFORGE_TEST_LOCK_HELD"
PYTHON_ENV = "CLIPFORGE_TEST_PYTHON"
RAM_ENV = "CLIPFORGE_TEST_RAM_MIB"
DESELECTED_ENV = "CLIPFORGE_TEST_DESELECTED"
FIRST_ENV = "CLIPFORGE_RUN_TESTS_FIRST"     # 1: for who is repairing the tests, by the user's order and while it lasts
FIRST_LABEL = "[com prioridade]"
ORIGIN_ENV = "CLIPFORGE_TEST_ORIGIN"        # the worktree that a copy (--commit, --alone) was made from
DELIVERY_ENV = "CLIPFORGE_TEST_DELIVERY"    # the file where --alone tells the runner of the copy what it put there

# exit codes besides 0, 1 and 2 (a request that is wrong)
NO_RULE = 3                         # a changed file no rule knows
NO_TEST_FOUND = 5                   # no test ran in a focused run (pytest's own number for it)
PARTS_DIFFER = 6                    # every part passed, but together they are not the suite
TOO_SLOW = 7                        # every test passed, and a new one is over its limit

GENERAL, QUICK, LIGHT = "geral", "rapida", "leve"
LANES = {GENERAL: "faixa geral", QUICK: "faixa rápida", LIGHT: "faixa leve"}

# Committed memory, measured on 22/12/2026 (artifacts/test-runs/fase-g): the heaviest suites commit under
# 3 GiB (vertical-ad, animation). The ceiling leaves twice that and only has to stop a runaway test.
DEFAULT_RAM_MIB = 6 * 1024
E2E_RAM_MIB = 10 * 1024             # end-to-end runs (Blender, browsers on the GPU): not measured

# MSBuild and Roslyn keep servers alive for the next build. Inside the job they would be killed at the
# end of the step while another agent's build talks to them, and outside it they escape the ceiling.
# Each lane compiles .NET into a folder of its own: two builds never write the same obj/, and neither touches the
# default bin/, which an open API keeps locked. Inside the checkout, because tests look for the root above the DLL.
DOTNET_OUTPUT = "artifacts/dotnet"
DOTNET_ENV = {"DOTNET_CLI_USE_MSBUILD_SERVER": "0", "MSBUILDDISABLENODEREUSE": "1", "UseSharedCompilation": "false"}


class UsageError(Exception):
    pass


def say(message: str) -> None:
    try:
        print(f"[run_tests] {message}", flush=True)
    except OSError:                         # the reader closed the pipe (`| head`): the run goes on without it
        sys.stdout = open(os.devnull, "w", encoding="utf-8")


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


def lock_dir() -> Path:
    # outside %LOCALAPPDATA%: a folder an MSIX app creates there is private to the app
    return Path(os.environ.get(LOCK_DIR_ENV) or Path.home() / ".cache" / "clipforge" / "run-tests")


def tool_answer(*cmd: str) -> str:
    """The exit code of a program and what it said, or why it did not answer."""
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"sem resposta: {type(error).__name__}"
    return f"{done.returncode} {done.stdout.decode('utf-8', 'replace').strip()}"


def some(names: list[str], limit: int = 8) -> str:
    return ", ".join(names[:limit]) + (f" e mais {len(names) - limit}" if len(names) > limit else "")
