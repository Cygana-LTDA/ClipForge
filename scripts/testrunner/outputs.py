"""The folders that two runs of the same checkout would write at once, and the build that goes ahead of the queue."""
from __future__ import annotations

import hashlib
import shutil
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path

import jobqueue as jq
import run_log
import scheduler
import suite_map
from suite_map import Step
from testrunner import builds, common, execution

# What two lanes would write or read at once in the same checkout: (suite step that writes it, suites that read it).
SHARED_OUTPUT = {"animation": {"animation", "animation-e2e", "library"}, "frontend": set()}


@contextmanager
def shared_output(suite: str, step: Step, poll: float = 0.5):
    """The build of animation/dist and of frontend/dist is alone; who reads the folder shares it. The other lane
    already runs, with its own place in the machine, so this wait always ends."""
    writes = step.kind == "npm" and step.target == "build" and step.cwd in SHARED_OUTPUT
    names = [step.cwd] if writes else [name for name, readers in SHARED_OUTPUT.items() if suite in readers]
    if not names:
        yield
        return
    folder = common.lock_dir() / "outputs"
    folder.mkdir(parents=True, exist_ok=True)
    checkout = hashlib.sha256(str(common.ROOT).lower().encode("utf-8")).hexdigest()[:16]
    with open(folder / f"{checkout}-{names[0]}.lock", "a+b") as handle:
        said = False
        while not (jq._try_lock(handle) if writes else jq.try_lock_shared(handle)):
            if not said:
                common.say(f"{suite}: esperando a outra rodada largar {names[0]}/dist")
                said = True
            time.sleep(poll)
        try:
            yield
        finally:
            (jq._unlock if writes else jq.unlock_shared)(handle)


@contextmanager
def output_folder(suite: str, lane: str, poll: float = 0.5, wait: bool = True):
    """The name of the folder this suite writes in: the lane's, or a second one while a run that left the lane still
    uses it. A build never writes over DLLs that a test process has open. The .NET suites share one, and take first the
    folder, of any lane, where there is nothing to compile. None when all are taken and it is not to `wait`."""
    group = "dotnet" if any(step.kind == "dotnet" for step in suite_map.SUITES[suite]) else suite
    # a program of kind `script` writes where it wants: never two of them in one checkout
    names = (lane,) if any(step.kind == "script" for step in suite_map.SUITES[suite]) else (lane, f"{lane}-2")
    if suite in builds.DOTNET_BUILD_MIB:
        ready = {name: not builds.compiles(suite, name) for other in (lane, *common.LANES) for name in (other, f"{other}-2")}
        names = sorted((name for name in ready if ready[name] or name in names), key=lambda name: not ready[name])
    folder = common.lock_dir() / "outputs"
    folder.mkdir(parents=True, exist_ok=True)
    checkout = hashlib.sha256(str(common.ROOT).lower().encode("utf-8")).hexdigest()[:16]
    while True:
        for name in names:
            with open(folder / f"{checkout}-{group}-{name}.lock", "a+b") as handle:
                if jq._try_lock(handle):
                    try:
                        yield name
                    finally:
                        jq._unlock(handle)
                    return
        if not wait:
            yield None
            return
        time.sleep(poll)


BUILD_WAIT_S = 120              # for the compiler of another run; after this, it compiles in its turn, as before

# suite: (folder, what tsc is asked). The type check that starts its build (about 1 s), so only for the whole suite
TYPES_FIRST = {"animation": ("animation", ["-p", "tsconfig.json"]), "animation-e2e": ("animation", ["-p", "tsconfig.json"]),
               "frontend": ("frontend", ["-b", "--noEmit"])}


def may_compile_now(ram_mib: float) -> bool:
    """Never beside a measurement, nor when the memory of the compiler would not fit in the machine."""
    if scheduler.measure_lock_holder() is not None:
        return False
    profile = scheduler.load_profile()
    running = [job.need(profile) for job in scheduler.live_jobs(scheduler.scheduler_dir() / "queue") if job.state == "running"]
    nobody = scheduler.Need(0, False, 0.0, 0.0, 0.0)
    return scheduler.admission(scheduler.Need(0, False, ram_mib, 0.0, 0.0), running or [nobody], scheduler.usage_reader(profile)(), profile)[0]


@contextmanager
def only_compiler():
    """One run at a time compiles ahead of the queue, in the whole machine. Gives False when it waited too long."""
    common.lock_dir().mkdir(parents=True, exist_ok=True)
    limit, told = time.monotonic() + BUILD_WAIT_S, False
    with open(common.lock_dir() / "compila.lock", "a+b") as handle:
        while not (got := jq._try_lock(handle)) and time.monotonic() < limit:
            if not told:
                common.say("espero a compilação de outra rodada, antes de entrar na fila")
                told = True
            time.sleep(0.5)
        try:
            yield got
        finally:
            if got:
                jq._unlock(handle)


def compile_first(plan: dict[str, list[str]], lane: str, env: dict[str, str], ram_mib: int, root: Path = common.ROOT, log: run_log.Log | None = None) -> dict[str, int]:
    """{suite: code} of the suite that does not compile, found out before the run asks for its turn: an error of C# used to
    come after the whole queue (24/12/2026). At the low priority of every step, with two processes. What it compiles stays
    in the folder where the tests will look for it, so nothing is compiled twice."""
    def built(name: str, cmd: list[str], cwd: Path) -> int:
        case = log.case(name) if log else None
        code = execution.run_process(cmd, cwd, env, ram_mib, execution.Peaks(case=case))
        if case:
            case.build = bool(code)
        return code

    for name, args in plan.items():
        if name in TYPES_FIRST and not args:
            folder, options = TYPES_FIRST[name]
            tsc = root / folder / "node_modules" / "typescript" / "bin" / "tsc"
            if tsc.is_file() and (code := built(name, [shutil.which("node") or "node", str(tsc), *options], root / folder)):
                return {name: code}
    for name, args in plan.items():
        if name not in builds.DOTNET_BUILD_MIB or "--artifacts-path" in args or "--no-build" in args:
            continue
        with only_compiler() as alone, output_folder(name, lane, wait=False) if alone else nullcontext() as folder:
            if folder is None or not builds.compiles(name, folder) or not may_compile_now(builds.DOTNET_BUILD_MIB[name]):
                continue
            common.say(f"{name}: compilo antes de entrar na fila")
            builds.before_the_build(folder, root)
            code = built(name, ["dotnet", "build", suite_map.SUITES[name][0].target, "-m:2", "-v:q", "--nologo", "--artifacts-path", str(root / common.DOTNET_OUTPUT / folder)], root)
            if code:
                return {name: code}
    return {}
