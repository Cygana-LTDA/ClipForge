"""Measure one command inside its own turn of the machine queue (`scheduler.py --measure-turn`).

`scheduler.py --measure` waits until nothing of the scheduler runs, which does not happen with several agents at
work. This one waits its turn like any job and counts only the command's own process tree, so other jobs may run
beside it. The two are not the same measure: beside others the command shares the CPU, so it takes longer and uses
a smaller share of the machine. The result says who ran beside it; for a clean number, use `--measure`.

The tree is the test runner's (scripts/testrunner/execution.py, run_process and Peaks: a Windows Job Object, so a child
that ended between two samples still counts). It runs below the normal priority, as the tests and the long renders do.
That module is imported only here and only when measuring: the queue itself depends on nothing outside this folder.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import jobqueue as jq
import machine_usage
import scheduler

KIND = "measure-turn"                    # not a table row: without --kind the job declares the whole machine
BESIDE_EVERY_S = 1.0                     # the queue folder is read from disk: not at every sample


def runner():
    """scripts/testrunner/execution.py, for its process tree."""
    folder = str(Path(__file__).resolve().parents[1] / "scripts")
    if folder not in sys.path:
        sys.path.append(folder)
    from testrunner import execution
    return execution


def beside(directory: Path, mine: str, pids) -> list[str]:
    """Jobs of the scheduler running now, but this one and the turns its own command took."""
    own = {str(pid) for pid in pids}
    return [f"{(job.info or {}).get('kind', '?')}: {job.describe()}" for job in scheduler.live_jobs(directory / "queue", "medição")
            if job.state == "running" and job.name != mine and job.ticket.pid not in own]


@dataclass
class Watch:
    """What the samples of one run add to the runner's peaks: video memory of the tree and who ran beside it."""
    directory: Path
    ticket: str
    vram: machine_usage.ProcessVram
    vram_mib: float | None = None
    neighbours: list[str] = field(default_factory=list)
    _looked: float = -math.inf

    def look(self, pids: list[int]) -> None:
        used = self.vram.read_mib(pids)
        if used is not None:
            self.vram_mib = max(self.vram_mib or 0.0, used)
        now = time.monotonic()
        if now - self._looked >= BESIDE_EVERY_S:
            self._looked = now
            self.neighbours += [n for n in beside(self.directory, self.ticket, pids) if n not in self.neighbours]


def result(code: int, seconds: float, waited: float, kind: str, peaks, watch: Watch, machine_cpu: float | None) -> dict:
    cpu = 100 * peaks.cpu_seconds / seconds / (os.cpu_count() or 1) if seconds else 0.0
    return {"measure": "turn", "kind": kind, "exitCode": code, "seconds": round(seconds, 1), "waitS": round(waited, 1),
            "ramMiB": round(peaks.working_set_mib), "commitMiB": round(peaks.commit_mib),
            "vramMiB": None if watch.vram_mib is None else round(watch.vram_mib),
            "cpuPercent": round(cpu), "cpuSeconds": round(peaks.cpu_seconds, 1), "processes": peaks.total_processes,
            "machineCpuPercent": None if machine_cpu is None else round(machine_cpu), "beside": watch.neighbours}


def explain(row: dict) -> str:
    who = (f"com {len(row['beside'])} vizinho(s) da fila: " + "; ".join(row["beside"]) if row["beside"]
           else "sem vizinho da fila, mas sem garantir a máquina quieta")
    return (f"[medição na vez] só deste comando e dos filhos, {who}. O tempo e a parte da CPU mudam com a máquina ocupada: "
            "a medida limpa é a do --measure")


def measure(cmd: list[str], kind: str | None = None, estimate_s: float | None = None, out=None, poll: float = 2.0) -> int:
    """Wait for the turn, run `cmd` in it and print one JSON line on stdout; the explanation goes with the queue's
    messages. Returns the exit code of the command. ValueError: the request is wrong and nothing was queued."""
    if not cmd:
        raise ValueError("informe o comando depois de --")
    if kind is not None and kind not in scheduler.load_table():
        raise ValueError(f"--kind {kind}: não há essa linha em job-resources.json")
    if estimate_s is not None and not 0 <= estimate_s < math.inf:
        raise ValueError("--estimate-s deve ser um número de segundos")
    if any(Path(part).name == "run_tests.py" for part in cmd):
        # its lane comes before the machine: from inside a slot it would wait for who waits for that slot
        raise ValueError("o run_tests.py tem fila e medição próprias: run_tests.py --measure <suíte>")
    # CreateProcess does not resolve a relative path written with "/"
    cmd = [str(Path(cmd[0]).resolve()) if Path(cmd[0]).exists() else (shutil.which(cmd[0]) or cmd[0]), *cmd[1:]]
    tests, directory = runner(), scheduler.scheduler_dir()
    vram = machine_usage.ProcessVram(scheduler.load_profile(directory).gpu_name_hint)

    try:
        with scheduler.machine_turn(kind or KIND, f"medição: {subprocess.list2cmdline(cmd)}", poll=poll, label="medição na vez",
                                    estimate_s=estimate_s, job_class=4,
                                    # any command can borrow a row to be measured: it teaches the jobs of that row nothing
                                    meter=False) as turn:
            watch = Watch(directory, turn.ticket, vram)

            class Peaks(tests.Peaks):
                def sample(self, *trees):
                    super().sample(*trees)
                    watch.look([pid for tree in trees for pid in tree.pids()])

            peaks = Peaks()
            env = {**os.environ, scheduler.HELD_ENV: turn.ticket, scheduler.MEASURE_TURN_ENV: "1"}
            before, started = machine_usage._system_times(), time.monotonic()
            code = tests.run_process(cmd, Path.cwd(), env, 0, peaks)
            scheduler.note_peak(peaks.private_mib)
            seconds, after = time.monotonic() - started, machine_usage._system_times()
    finally:
        vram.close()
    machine_cpu = machine_usage.cpu_busy(before, after) if before and after else None
    row = result(code, seconds, turn.wait_s, kind or KIND, peaks, watch, machine_cpu)
    jq._say(explain(row))
    jq._say(json.dumps(row, ensure_ascii=False), out or sys.stdout)
    return code
