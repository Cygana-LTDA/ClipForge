"""Machine scheduler: CPU and GPU slots of this computer shared by every ClipForge script and by the API.

usage (from the repository root):
  .venv/Scripts/python.exe scheduler/scheduler.py --status [--json]
  .venv/Scripts/python.exe scheduler/scheduler.py --check-profile [machine.json]
  .venv/Scripts/python.exe scheduler/scheduler.py --check-history [--gpu-only]
  .venv/Scripts/python.exe scheduler/scheduler.py --measure [--hold-s N] -- COMMAND [ARGS...]
      (waits for an empty queue without holding it, then takes the heavy-measure.lock and measures: measure_window.py)
  .venv/Scripts/python.exe scheduler/scheduler.py --measure-turn [--kind KIND] [--estimate-s N] [--class CLASS] -- COMMAND
      (waits its turn like any job and measures only the command's processes, whoever runs beside it: measure_turn.py)

Design: docs/index.html#fila-recursos and #agendador-regras. This docstring is the protocol; the C# client of the
API (backend/src/ClipForge.Api/Services/Scheduling) implements the same files and must stay in step.

Files (machine folder M = $CLIPFORGE_SCHEDULER_DIR, else %LOCALAPPDATA%\\ClipForge\\scheduler):
- `machine.json`: contract `clipforge.machine-profile` v1 (parse_profile). Missing = the safe default
  of rule 1: 1 CPU slot, 1 GPU slot, limits of 85 %. Invalid = a clear error, never repaired.
- `queue/<name>.ticket`: the ticket, same name and lock as jobqueue.py
  (`<enqueued_ns:020d>-<pid>-<short|long>-<seniority_ns:020d>-<seq>.ticket`, lock byte at LOCK_OFFSET,
  body = description). Live = locked by its owner; stale ones are removed with their sidecar.
- `queue/<stem>.job.json`: the sidecar, contract `clipforge.scheduler-ticket` v1: kind, stage,
  description, need (resolved declaration), estimateS (the job's place in the order, see «Order»), the optional
  `remainingS` (the seconds it should take, or null) and `jobClass`, state
  (`waiting`, `running` or `seat`), slots held, pid, source (`python` or `api`), waitReason and, for a
  job in pieces (F3.5, render_lock.BuildTurns), the optional `pieces` {done, left, cessions}, and the
  optional `label` ($CLIPFORGE_JOB_LABEL: whose job it is): display only, never part of the order (the C#
  client ignores them). The optional `reused` is of a command inside the turn (`note_reused`). It is written before the ticket, so a
  live ticket without a readable sidecar is a job being created and counts as a waiting
  whole-machine job. The ticket name must stay readable by older copies, so every new datum goes
  here (docs/index.html#fila-recursos, «Cópias antigas dos scripts»).
- `job-memory.json` (+ `job-memory.lock`): contract `clipforge.job-memory` v1 (job_memory.py), what the last jobs of each kind
  took of the memory. The RAM a job declares comes from there; see «Declarations».
- `cpu-<i>.lock` (i < cpuSlots) and `gpu.lock`: the slots, OS byte-range locks on LOCK_OFFSET. They
  are the only source of exclusivity (rule 3); the OS drops them when the holder dies (rule 4).
- `bypass/<stem>.mark`: starvation guard (below). `history.jsonl` (+ `history.lock`): one line per
  start and end, for the estimates, `--check-history` and `--status`, plus a `hold` line when a job in
  pieces keeps its slots across a boundary (F3.5, below). A start line also keeps why the job waited
  (`waitReason`, the last reason, null when it started at its first look; the C# client writes
  all of this list but what is said to be only here), `waitSecondsBy` (how long it waited for each kind of reason,
  `wait_key`; the sum is the wait) and the resolved `need`. Only here: `waitReasons` (distinct, at most 8), the `label` and
  `beside` (3). The acceptance checks read them. An end line has
  `peakRamMiB`, what the job took, and `reservedRamMiB`, what it had declared when it ended; without them nobody measured
  it. Readers skip events and fields they do not know.

How a job gets its turn (`machine_turn`), checked again at every poll:
1. Heavy measurement: while `heavy-measure.lock` exists and is not stale (3 h, the measure_lock.py
   rule), nothing new starts, unless its holder is this process or an ancestor (the measurement
   itself runs jobs).
2. Older copies of the scripts (bridge, «Ponte com cópias antigas»): every machine job keeps, from
   enqueue to exit, a live ticket with the same name in the render queue R
   ($CLIPFORGE_RENDER_LOCK_DIR, else %LOCALAPPDATA%\\ClipForge\\vertical-ad\\render-lock) plus a marker
   `R/queue/<stem>.machine`, so an older render_lock waits for it as before. A live ticket of R
   without marker belongs to an older copy and blocks this job when it is ahead in that copy's own
   order (old name format: older by name; current format: jobqueue.order_key with R's bypass state).
   While running, a machine job also holds a SHARED lock on the byte of `R/active.lock`: an older copy
   takes that byte exclusively, so it cannot start while any machine job runs, and a machine job
   cannot start while an older copy holds it (jobqueue.try_lock_shared).
3. Order: strict among waiters. No waiting (or seat) ticket of M may be ahead of this one by
   `machine_key`; running tickets are ignored, the slots handle them. One exception (`fits_beside`): a job of
   one CPU slot, without the GPU, that should end within BESIDE_S starts when none of the jobs ahead can start
   now and it can. At 3 in a row nobody else does it until the line moves, so a big job is not starved.
   Only this client does it (scripts and tests); the API's jobs always wait in order. Nobody does it while a preview
   asked for on the screen waits (`Job.on_screen`): what frees up is for the user.
   A job may also declare no CPU slot (`cpuSlots` 0 in its sidecar, never in a table row): the light test runs of
   run_tests.py, one at a time in their own lane. It starts beside any job but one that takes the whole machine,
   and only its RAM has to fit (5): it would otherwise wait minutes for a slot, or for CPU, to run for seconds.
4. Slots, all or nothing: try the declared CPU slots (any free `cpu-<i>`) and `gpu.lock` without
   waiting; if one is missing, release the ones taken and wait. Nobody holds a slot while waiting for
   another one, so there is no impasse.
5. Admission (`admission`): with other jobs of the scheduler running, for CPU, RAM and VRAM
   `max(measured, reserved) + declared < limit`, where reserved is what the running jobs declared, so
   a job that has just started counts by its peak. With nothing of the scheduler running, the job
   starts unless the machine is already over the limit from outside (`measured < limit`): waiting
   could not free anything of ours, and a job whose own peak is above the limit (VoxCPM2 declares
   9.452 MiB of VRAM on an 8 GB card) would otherwise never run. Nothing lowers its quality to fit.
6. Started: sidecar `running` with the slots, a history line, the starvation-guard bookkeeping and, for
   a long render (`render` rows, priority long), the Windows priority «abaixo do normal» for this
   process and the children it starts (CreateProcess gives a child of a BELOW_NORMAL parent its class).
Whoever waits says why (rule 9): the reason goes to the waiting message and to the sidecar
(`waitReason`), which `--status` shows.

Order (`machine_key`): (group, estimateS, seniority, name). Group 0 = previews (`short`), 1 = the rest;
ties by seniority (first entry in the queue) and name.
- Classes. Every client, the C# one and the copies already running included, sorts by `estimateS`, and two clients that
  sorted by different things could wait for each other for ever. So the class goes inside that number: this client writes
  class x CLASS_STEP_S + remaining seconds (`order_seconds`), and the real seconds in the optional `remainingS`.
  1 = short test that lets someone go on (at most SHORT_TEST_S expected, else it is a 2), 2 = delivery (whoever says
  nothing), 3 = long proof video, 4 = research and measurement. Unknown seconds go last in their class. The API writes
  the plain seconds, below any class: a render asked for on the screen is never behind an agent's test.
- Declared by the program (`job_class`) and, above it, by $CLIPFORGE_JOB_CLASS, which the child processes inherit.
- Nobody waits for ever: at each AGING_S of waiting the job goes up one class, and past the first one it goes ahead of
  every class, by order of arrival. Its owner rewrites the sidecar, so all clients see the same.
- «Proteção de 3»: previews and the API's jobs have no class above them, so a start of theirs that passes an older ticket
  leaves a mark in `bypass/`; a job that starts with no older ticket waiting clears them. At MAX_SHORT_BYPASS marks (3, env
  CLIPFORGE_QUEUE_MAX_SHORT_BYPASS) the order is FIFO by seniority until that happens. Who starts beside the first of the
  line (`fits_beside`) has a count of its own, in `beside/`: at the cap nobody does it until the line moves.
- A preview asked for on the screen (`Job.on_screen`: `short`, from the API) goes first even then, and leaves no mark: it
  is seconds of work, one click at a time. No client makes another wait for it and be waited for: it waits only for
  its equals.

Hand-over between pieces (F3.5, docs/index.html#fila-recursos, «Troca de vez entre pedaços»):
a long job in pieces (render_lock.BuildTurns: the vertical ad's build stages, the Cenário 3D's
Blender sessions) takes one turn per piece. At the end of a piece it writes a seat with its remaining
time (pieces left x the time measured per piece in this run) and releases the slots; a job that
waits ahead of the seat by `machine_key` (a preview, or a job that ends sooner) starts in the gap,
and the next piece's turn waits for it. With nobody ahead the next piece starts at its first look,
without polling. A piece is never interrupted and no process is paused (rule 5): the hand-over only
happens at the boundary. A boundary where someone else went first is a hand-over («cessão»): the
MachineTurn says `passed` when its first look did not start it, and `started_since` finds another
job's start line written since the boundary. Three hand-overs in a row (the same cap) and BuildTurns
keeps the slots for the next piece (`hold` line in the history), so a long job gives way at most 3
times in a row and always ends.

Declarations (`resolve_need`): job-resources.json, contract `clipforge.job-resources` v2 (v1 still read),
versioned in Git. A row may carry `stages` (v2): the measured CPU, RAM and VRAM of one stage of the job,
used while a turn of that stage runs (the key is the first word of the turn's stage label); the vertical
ad's build declares base and compose near the whole CPU and frames at 15%, so a preview fits beside its
frames. A job may also bring its own RAM and VRAM peaks (`declare`: the Cenário 3D's Blender, from the
room's budget, scene3d/validate/registry.SCHEDULER_MODEL), which replace only those two values. Then:
a row without its RAM or VRAM peak, or a kind not in the table, counts as the whole machine: every CPU
slot plus the GPU (rule 6). `cpuSlots: "all"` takes every CPU slot. CPU percent defaults to the share
of the slots (100 x slots / cpuSlots). Rule 2: one GPU slot, not configurable. None of this touches
the protective limits of machine.json.
The RAM of the row is only the first guess: a turn measures what its process tree takes (job_memory.Meter) and the next job of
the same key (kind, stage and `memory_label`) reserves the largest of the last 5 peaks and 10%, at most 1.5 times the row and,
until there are 5, never less than the row. A job that brings its own number (`declare` with ramMiB, or `need`) calculated it from its size: that number is corrected by the
largest used / declared of its last 5, within the same limit. Who uses more than it reserved is told so at the end, never
stopped. Work that took ready what is heavy (a cache, a sealed output) says so (`note_reused`), and what it took can only raise
the next reservation. scripts/run_tests.py measures its own trees and keeps its own file of the same contract (`meter=False`).

Threads (rule 7): `job_threads` gives the fixed thread count of a profile (the row's `threads`, else
logical threads / cpuSlots). It never follows the load of the moment.

Re-entry: a job running inside another one's turn (a command wrapped by whisper_lock.py, or a nested
turn in the same thread) uses the parent's slots instead of waiting for them, when they cover its
need ($CLIPFORGE_SCHEDULER_HELD=<parent ticket>, set by whisper_lock.py for its command). Otherwise
it asks only for what is missing.

Measurement: machine_usage.UsageMonitor, unless $CLIPFORGE_SCHEDULER_USAGE is `off` (no measurement:
the tests) or `file:<path>` (a JSON reading, injected by the tests into every process).
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import re
import statistics
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

import job_memory
import jobqueue as jq
from jobqueue import LONG, PRIORITY_PT, SHORT, _say, _try_lock, _unlock
from jobqueue import write_json_atomic as _write_json_atomic
from machine_usage import Usage, UsageMonitor, gpu_seconds

PROFILE_SCHEMA, PROFILE_VERSION = "clipforge.machine-profile", 1
TABLE_SCHEMA, TABLE_VERSION = "clipforge.job-resources", 2
TABLE_VERSIONS = (1, 2)                 # v1 tables (no `stages`) are still read
TICKET_SCHEMA, TICKET_VERSION = "clipforge.scheduler-ticket", 1
DEFAULT_LIMIT = 85
SCHEDULER_ENV = "CLIPFORGE_SCHEDULER_DIR"
RENDER_LOCK_ENV = "CLIPFORGE_RENDER_LOCK_DIR"
USAGE_ENV = "CLIPFORGE_SCHEDULER_USAGE"
HELD_ENV = "CLIPFORGE_SCHEDULER_HELD"
MEASURE_LOCK_ENV = "CLIPFORGE_HEAVY_MEASURE_LOCK"
# pid that holds the lock for the command of --measure: the benchmarks' own lock (measure_lock.py,
# lock.mjs) runs inside it instead of waiting for it
MEASURE_HELD_ENV = "CLIPFORGE_HEAVY_MEASURE_HELD"
# set for the command of --measure-turn: it has a machine slot, so it must not wait for the Whisper queue
MEASURE_TURN_ENV = "CLIPFORGE_MEASURE_TURN"
LABEL_ENV = "CLIPFORGE_JOB_LABEL"         # who owns a job (an agent's session, an acceptance round): display only
CLASS_ENV = "CLIPFORGE_JOB_CLASS"         # the class of every job of this process and its children
CLASSES = {"teste": 1, "entrega": 2, "video": 3, "pesquisa": 4}
CLASS_PT = {1: "teste curto", 2: "entrega", 3: "vídeo longo", 4: "pesquisa ou medição"}
CLASS_STEP_S = 100_000.0        # above any real estimate: one class never mixes with the next
SHORT_TEST_S = 60.0             # what class 1 accepts
# Simulated with the 659 jobs of 24/12/2026 (docs/index.html#fila-classes): with 5 minutes the short tests lose their
# place to whoever has waited, and 15 changes almost nothing but how long the last class may wait.
AGING_S = 10 * 60.0
API_UNKNOWN_S = 40_000.0        # what the API writes when it does not know (MachineScheduler.UnknownEstimateS)
MEASURE_LOCK_STALE_S = 3 * 60 * 60
MEASURE_PID_SLACK_S = 60.0              # a lock older than its owner's process by more than this: pid reused
TABLE_PATH = Path(__file__).with_name("job-resources.json")
HISTORY_KEEP = 20                       # durations used for an estimate
PRIORITY_CLASSES = ("belowNormal", "normal")
_seq = itertools.count()
_local = threading.local()


# --------------------------------------------------------------------------- paths

def _local_state() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")


def scheduler_dir(override: Path | str | None = None) -> Path:
    return Path(override or os.environ.get(SCHEDULER_ENV) or _local_state() / "ClipForge" / "scheduler")


def render_lock_dir(override: Path | str | None = None) -> Path:
    """The folder of the render queue that older copies of render_lock.py read (same rule as
    render_lock.queue_path)."""
    return Path(override or os.environ.get(RENDER_LOCK_ENV) or _local_state() / "ClipForge" / "vertical-ad" / "render-lock")


def measure_lock_path() -> Path:
    return Path(os.environ.get(MEASURE_LOCK_ENV) or Path.home() / ".cache" / "clipforge" / "animation-f0" / "heavy-measure.lock")


# --------------------------------------------------------------------------- machine profile

class ProfileError(ValueError):
    """machine.json exists but breaks the contract: the scheduler refuses to guess."""


@dataclass(frozen=True)
class MachineProfile:
    cpu_slots: int = 1
    cpu_limit: float = DEFAULT_LIMIT
    ram_limit: float = DEFAULT_LIMIT
    vram_limit: float = DEFAULT_LIMIT
    gpu_name_hint: str | None = None
    long_job_priority: str = "belowNormal"
    source: str | None = None            # the machine.json read, None = the safe default

    def describe(self) -> str:
        origin = f"machine.json ({self.source})" if self.source else "padrão seguro (sem machine.json)"
        gpu = f', GPU "{self.gpu_name_hint}"' if self.gpu_name_hint else ""
        return (f"{origin}: {self.cpu_slots} vaga(s) de CPU, 1 de GPU; limites CPU {self.cpu_limit:g}%, "
                f"RAM {self.ram_limit:g}%, VRAM {self.vram_limit:g}%{gpu}; renders longos "
                f"{'abaixo do normal' if self.long_job_priority == 'belowNormal' else 'na prioridade normal'}")


def cpu_slot_ceiling(logical: int | None = None) -> int:
    """Highest cpuSlots accepted: half of the logical threads (6 on the Ryzen 5 7600X), at least 1."""
    return max(1, (logical if logical is not None else (os.cpu_count() or 2)) // 2)


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def parse_profile(data, logical: int | None = None, source: str | None = None) -> MachineProfile:
    """Validate a `clipforge.machine-profile` v1 document. Unknown fields are errors (a typo must not
    silently fall back to the default)."""
    if not isinstance(data, dict):
        raise ProfileError("machine.json: o documento deve ser um objeto JSON")
    if data.get("schema") != PROFILE_SCHEMA:
        raise ProfileError(f"machine.json: schema deve ser {PROFILE_SCHEMA!r}")
    if data.get("version") != PROFILE_VERSION or isinstance(data.get("version"), bool):
        raise ProfileError(f"machine.json: versão {data.get('version')!r} não suportada (esperado {PROFILE_VERSION})")
    unknown = set(data) - {"schema", "version", "cpuSlots", "limits", "gpuNameHint", "longJobPriority"}
    if unknown:
        raise ProfileError(f"machine.json: campo desconhecido {sorted(unknown)[0]!r}")
    ceiling = cpu_slot_ceiling(logical)
    slots = data.get("cpuSlots")
    if not isinstance(slots, int) or isinstance(slots, bool) or not 1 <= slots <= ceiling:
        raise ProfileError(f"machine.json: cpuSlots deve ser um inteiro de 1 a {ceiling} (metade das threads lógicas)")
    limits = data.get("limits", {})
    if not isinstance(limits, dict):
        raise ProfileError("machine.json: limits deve ser um objeto")
    bad = set(limits) - {"cpuPercent", "ramPercent", "vramPercent"}
    if bad:
        raise ProfileError(f"machine.json: limite desconhecido {sorted(bad)[0]!r}")
    values = {}
    for key in ("cpuPercent", "ramPercent", "vramPercent"):
        v = limits.get(key, DEFAULT_LIMIT)
        if not _is_number(v) or not 10 <= v <= 100:
            raise ProfileError(f"machine.json: limits.{key} deve ser um número de 10 a 100")
        values[key] = float(v)
    hint = data.get("gpuNameHint")
    if hint is not None and (not isinstance(hint, str) or not hint.strip() or len(hint) > 128):
        raise ProfileError("machine.json: gpuNameHint deve ser um texto de 1 a 128 caracteres")
    prio = data.get("longJobPriority", "belowNormal")
    if prio not in PRIORITY_CLASSES:
        raise ProfileError(f"machine.json: longJobPriority deve ser um de {list(PRIORITY_CLASSES)}")
    return MachineProfile(slots, values["cpuPercent"], values["ramPercent"], values["vramPercent"],
                          hint.strip() if hint else None, prio, source)


def load_profile(directory: Path | None = None, logical: int | None = None) -> MachineProfile:
    path = scheduler_dir(directory) / "machine.json"
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return MachineProfile()
    except OSError as e:
        raise ProfileError(f"machine.json: não consegui ler {path}: {e}") from e
    try:
        data = json.loads(text)
    except ValueError as e:
        raise ProfileError(f"machine.json: JSON inválido em {path}: {e}") from e
    return parse_profile(data, logical, str(path))


# --------------------------------------------------------------------------- declarations

class TableError(ValueError):
    pass


_ROW_KEYS = {"description", "cpuSlots", "gpu", "ramMiB", "vramMiB", "cpuPercent", "threads", "render", "estimate",
             "source", "todo"}
_STAGE_KEYS = {"cpuPercent", "ramMiB", "vramMiB", "source"}
_NAME_RE = r"[a-z0-9][a-z0-9-]*"


def _check_stages(stages, where: str) -> None:
    """v2 `stages`: {stage: {cpuPercent?, ramMiB?, vramMiB?, source?}}, each a measured number that replaces the
    row's value while that stage runs (the vertical ad's build: base and compose fill the CPU, frames uses 8%)."""
    if not isinstance(stages, dict) or not stages:
        raise TableError(f"{where}: stages deve ser um objeto não vazio")
    for name, decl in stages.items():
        at = f"{where}: stages.{name}"
        if not isinstance(name, str) or not re.fullmatch(_NAME_RE, name) or not isinstance(decl, dict):
            raise TableError(f"{at}: nome ou declaração inválida")
        if set(decl) - _STAGE_KEYS:
            raise TableError(f"{at}: campo desconhecido {sorted(set(decl) - _STAGE_KEYS)[0]!r}")
        if not set(decl) & {"cpuPercent", "ramMiB", "vramMiB"}:
            raise TableError(f"{at}: declare cpuPercent, ramMiB ou vramMiB")
        for key in ("ramMiB", "vramMiB"):
            if key in decl and (not _is_number(decl[key]) or decl[key] < 0):
                raise TableError(f"{at}: {key} deve ser um número >= 0")
        if "cpuPercent" in decl and (not _is_number(decl["cpuPercent"]) or not 0 <= decl["cpuPercent"] <= 100):
            raise TableError(f"{at}: cpuPercent deve ser de 0 a 100")
        if "source" in decl and not isinstance(decl["source"], str):
            raise TableError(f"{at}: source deve ser um texto")


def parse_table(data) -> dict:
    """Validate a `clipforge.job-resources` table (v1, or v2 with the optional per-stage `stages` of a row);
    returns {kind: row}. A v1 table with `stages` is refused like any other unknown field."""
    version = data.get("version") if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get("schema") != TABLE_SCHEMA or isinstance(version, bool) \
            or version not in TABLE_VERSIONS:
        raise TableError(f"tabela de recursos: esperado {TABLE_SCHEMA} v1 ou v{TABLE_VERSION}")
    allowed = _ROW_KEYS | ({"stages"} if version >= 2 else set())
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        raise TableError("tabela de recursos: jobs deve ser um objeto não vazio")
    for kind, row in jobs.items():
        where = f"tabela de recursos: {kind}"
        if not re.fullmatch(_NAME_RE, kind) or not isinstance(row, dict):
            raise TableError(f"{where}: nome ou linha inválida")
        if set(row) - allowed:
            raise TableError(f"{where}: campo desconhecido {sorted(set(row) - allowed)[0]!r}")
        if "stages" in row:
            _check_stages(row["stages"], where)
        slots = row.get("cpuSlots")
        if not (slots == "all" or (isinstance(slots, int) and not isinstance(slots, bool) and slots >= 1)):
            raise TableError(f"{where}: cpuSlots deve ser um inteiro >= 1 ou \"all\"")
        if not isinstance(row.get("gpu"), bool) or not isinstance(row.get("render", False), bool):
            raise TableError(f"{where}: gpu e render devem ser booleanos")
        for key in ("ramMiB", "vramMiB"):
            v = row.get(key)
            if v is not None and (not _is_number(v) or v < 0):
                raise TableError(f"{where}: {key} deve ser um número >= 0 ou null")
        cpu = row.get("cpuPercent")
        if cpu is not None and (not _is_number(cpu) or not 0 <= cpu <= 100):
            raise TableError(f"{where}: cpuPercent deve ser de 0 a 100 ou null")
        threads = row.get("threads")
        if threads is not None and (not isinstance(threads, int) or isinstance(threads, bool) or threads < 1):
            raise TableError(f"{where}: threads deve ser um inteiro >= 1 ou null")
        est = row.get("estimate")
        if est is not None:
            if not isinstance(est, dict) or not est or set(est) - {"seconds", "secondsPerFrame", "secondsPerMediaSecond"} \
                    or not all(_is_number(v) and v >= 0 for v in est.values()):
                raise TableError(f"{where}: estimate inválido")
    return jobs


_table_cache: dict | None = None


def load_table(path: Path | None = None) -> dict:
    global _table_cache
    if path is None and _table_cache is not None:
        return _table_cache
    try:
        table = parse_table(json.loads(Path(path or TABLE_PATH).read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        raise TableError(f"tabela de recursos ilegível: {e}") from e
    if path is None:
        _table_cache = table
    return table


@dataclass(frozen=True)
class Need:
    """What a job declares, resolved against the machine profile."""
    cpu_slots: int
    gpu: bool
    ram_mib: float
    vram_mib: float
    cpu_percent: float
    whole: bool = False                  # no measured peak: every slot (rule 6)
    render: bool = False

    def to_json(self) -> dict:
        return {"cpuSlots": self.cpu_slots, "gpu": self.gpu, "ramMiB": self.ram_mib, "vramMiB": self.vram_mib,
                "cpuPercent": self.cpu_percent, "wholeMachine": self.whole, "render": self.render}

    @staticmethod
    def from_json(data, profile: MachineProfile) -> "Need":
        """A sidecar's need; anything unreadable counts as the whole machine (the safe reading)."""
        try:
            return Need(int(data["cpuSlots"]), bool(data["gpu"]), float(data["ramMiB"]), float(data["vramMiB"]),
                        float(data["cpuPercent"]), bool(data.get("wholeMachine", False)), bool(data.get("render", False)))
        except (KeyError, TypeError, ValueError):
            return whole_machine(profile)


def whole_machine(profile: MachineProfile, render: bool = False) -> Need:
    return Need(profile.cpu_slots, True, 0.0, 0.0, 100.0, True, render)


def stage_key(stage: str | None) -> str | None:
    """The `stages` key of a turn's stage label: its first word. The build labels hooks as "frames [hook h2]"
    and range previews as "range 0-90" (a range renders base, frames and compose in one turn, so it has no
    entry and keeps the row's worst case)."""
    if not stage or not str(stage).split():
        return None
    return str(stage).split()[0]


DECLARE_KEYS = ("ramMiB", "vramMiB")


def check_declare(declare) -> dict | None:
    """A job's own RAM and VRAM peaks given at run time (the Cenário 3D's Blender, from the room's budget:
    scene3d/render/queue.declaration), replacing the table row's ceiling. Invalid values are an error of the
    caller, never repaired."""
    if declare is None:
        return None
    if not isinstance(declare, dict) or not declare or set(declare) - set(DECLARE_KEYS) \
            or not all(_is_number(v) and v >= 0 for v in declare.values()):
        raise ValueError(f"declaração inválida {declare!r}: use ramMiB e vramMiB, números >= 0")
    return {k: float(v) for k, v in declare.items()}


def resolve_need(kind: str, profile: MachineProfile, table: dict | None = None, stage: str | None = None,
                 declare: dict | None = None) -> Need:
    """The row of `kind`, then its `stages` entry for `stage` (v2, stage_key), then `declare` (check_declare);
    each replaces only the values it carries. The rules after that are the same (rule 6: a row without its RAM
    or VRAM peak is the whole machine)."""
    row = (table if table is not None else load_table()).get(kind)
    if row is None:
        return whole_machine(profile)
    over = (row.get("stages") or {}).get(stage_key(stage)) or {}
    row = {**row, **{k: v for k, v in over.items() if k in ("cpuPercent", "ramMiB", "vramMiB")},
           **(check_declare(declare) or {})}
    render = bool(row.get("render", False))
    if row.get("ramMiB") is None or row.get("vramMiB") is None:
        return whole_machine(profile, render)
    slots = profile.cpu_slots if row["cpuSlots"] == "all" else min(int(row["cpuSlots"]), profile.cpu_slots)
    cpu = row.get("cpuPercent")
    cpu = float(cpu) if cpu is not None else 100.0 * slots / profile.cpu_slots
    return Need(slots, bool(row["gpu"]), float(row["ramMiB"]), float(row["vramMiB"]), cpu,
                slots == profile.cpu_slots and row["cpuSlots"] == "all", render)


def job_threads(kind: str, profile: MachineProfile | None = None, logical: int | None = None,
                table: dict | None = None) -> int:
    """Fixed thread count of a profile (rule 7): the row's `threads`, else logical threads / cpuSlots.
    Depends only on the table and machine.json, never on the load; a render whose bytes depend on it
    must put it in its cache key."""
    profile = profile or load_profile()
    row = (table if table is not None else load_table()).get(kind) or {}
    if row.get("threads"):
        return int(row["threads"])
    return max(1, (logical if logical is not None else (os.cpu_count() or 1)) // profile.cpu_slots)


def estimate_seconds(kind: str, work: dict | None = None, table: dict | None = None) -> float | None:
    """The table's estimate for `work` ({"frames": n} or {"mediaSeconds": s}), or None."""
    est = ((table if table is not None else load_table()).get(kind) or {}).get("estimate") or {}
    work = work or {}
    if "secondsPerFrame" in est and "frames" in work:
        return est["secondsPerFrame"] * work["frames"]
    if "secondsPerMediaSecond" in est and "mediaSeconds" in work:
        return est["secondsPerMediaSecond"] * work["mediaSeconds"]
    return est.get("seconds")


# --------------------------------------------------------------------------- admission

def _gb(mib: float) -> str:
    return f"{mib / 1024:.1f}".replace(".", ",") + " GB"


def admission(need: Need, running: list[Need], usage: Usage, profile: MachineProfile) -> tuple[bool, list[str]]:
    """Rule 5 of the module docstring. Returns (fits, reasons in pt-BR). A resource with no data
    (no measurement and nothing reserved) is not checked."""
    alone = not running
    reasons = []
    slotless = need.cpu_slots == 0 and not need.gpu
    if slotless and any(r.whole for r in running):
        return False, ["um trabalho com a máquina inteira em curso não divide a máquina"]
    checks = [
        # a job without a slot waits for memory, never for CPU: it runs below normal priority, for seconds
        ("CPU", 100.0, usage.cpu_percent, sum(r.cpu_percent for r in running), need.cpu_percent, profile.cpu_limit,
         not slotless),
        ("RAM", usage.ram_total_mib, usage.ram_used_mib, sum(r.ram_mib for r in running), need.ram_mib,
         profile.ram_limit, True),
        # VRAM only concerns jobs that touch the card: a CPU job never waits for the browser's VRAM.
        ("VRAM", usage.vram_total_mib, usage.vram_used_mib, sum(r.vram_mib for r in running), need.vram_mib,
         profile.vram_limit, need.gpu or need.vram_mib > 0),
    ]
    for name, total, measured, reserved, declared, pct, applies in checks:
        if not applies or total is None or total <= 0:
            continue
        limit = pct / 100.0 * total
        if alone:
            if measured is None or measured < limit:
                continue
            base = measured
            if name == "CPU":
                reasons.append(f"CPU: {measured:.0f}% em uso por outros programas, acima do limite de {pct:g}%")
            else:
                reasons.append(f"{name}: {_gb(measured)} de {_gb(total)} em uso por outros programas, acima do "
                               f"limite de {pct:g}% ({_gb(limit)})")
            continue
        base = max(measured or 0.0, reserved)
        if base + declared < limit:
            continue
        missing = base + declared - limit
        show = (lambda v: f"{v:.0f}%") if name == "CPU" else _gb
        of = "" if name == "CPU" else f" de {_gb(total)}"
        # the larger of the two counts, and the reason says which: a declaration is not use
        if reserved > (measured or 0.0):
            how = "reservados pelos trabalhos em curso (" + \
                  ("sem medição" if measured is None else f"medidos: {show(measured)}") + ")"
        else:
            how = "em uso"
        lack = f"{missing:.0f} pontos" if name == "CPU" else _gb(missing)
        reasons.append(f"{name}: {show(base)}{of} {how}, faltam {lack} (limite {pct:g}%, "
                       f"este trabalho declara {show(declared)})")
    return not reasons, reasons


# How each reason a job waits for begins, here and in the C# client. The texts carry numbers that change at every look;
# the keys are what the history counts seconds by (tests/fixtures/scheduler/wait-reasons.json).
WAIT_KEYS = (("na fila atrás de", "queue"), ("medição pesada em curso", "measurement"), ("cópia antiga", "old-copy"),
             ("vaga de render ocupada", "old-copy"), ("vagas de CPU:", "cpu-slot"), ("GPU ocupada", "gpu-slot"),
             ("um trabalho com a máquina inteira", "whole-machine"), ("CPU:", "cpu"), ("RAM:", "ram"), ("VRAM:", "vram"))


def wait_key(reason: str) -> str:
    """The kind of a wait reason. A job that lacks two resources waits for both at once: `cpu+ram`, one kind of its own, so
    that the seconds of all the kinds add up to the wait."""
    found = [key for part in reason.split("; ") for text, key in WAIT_KEYS if part.startswith(text)]
    return "+".join(dict.fromkeys(found)) or "other"


# --------------------------------------------------------------------------- tickets of the machine queue

@dataclass(frozen=True)
class Job:
    ticket: jq.Ticket
    info: dict | None

    @property
    def name(self) -> str:
        return self.ticket.name

    @property
    def state(self) -> str:
        s = (self.info or {}).get("state")
        return s if s in ("waiting", "running", "seat") else "waiting"

    @property
    def preview(self) -> bool:
        return self.ticket.priority == SHORT

    @property
    def on_screen(self) -> bool:
        """A preview the user asked for in the app. Nothing of an agent goes ahead of it, in any order of the queue."""
        return self.preview and (self.info or {}).get("source") == "api"

    @property
    def order_s(self) -> float | None:
        """What the order compares: the class and the remaining seconds in one number (order_seconds)."""
        v = (self.info or {}).get("estimateS")
        return float(v) if _is_number(v) and v >= 0 else None

    @property
    def estimate_s(self) -> float | None:
        """The seconds the job should still take. The API and older copies write them in estimateS itself."""
        info = self.info or {}
        v = info["remainingS"] if "remainingS" in info else self.order_s
        return float(v) if _is_number(v) and v >= 0 and ("remainingS" in info or v < API_UNKNOWN_S) else None

    def need(self, profile: MachineProfile) -> Need:
        return Need.from_json((self.info or {}).get("need"), profile)

    def describe(self, limit: int = 80) -> str:
        text = " ".join(str((self.info or {}).get("description") or jq._description(self.ticket, limit)).split())
        return text[:limit] + ("…" if len(text) > limit else "")


def parse_class(value) -> int | None:
    """A class by name or number («teste», «entrega», «video», «pesquisa», 1 to 4); None when empty."""
    text = str(value or "").strip().lower().replace("í", "i")
    if not text:
        return None
    known = CLASSES.get(text) or (int(text) if text in ("1", "2", "3", "4") else None)
    if known is None:
        raise ValueError(f"classe de trabalho desconhecida: {value!r} (use {', '.join(CLASSES)})")
    return known


def class_of(declared: int | None, estimate_s: float | None) -> int:
    """The environment, then what the program declares, then 2. Class 1 is only for what is known to be short."""
    try:
        chosen = parse_class(os.environ.get(CLASS_ENV)) or declared or 2
    except ValueError as error:                 # a typo never stops a job
        _say(f"[agendador] aviso: {CLASS_ENV}: {error}; este trabalho fica na classe entrega")
        chosen = 2
    return 2 if chosen == 1 and (estimate_s is None or estimate_s > SHORT_TEST_S) else chosen


def order_seconds(job_class: int, estimate_s: float | None, waited_s: float = 0.0) -> float:
    """`estimateS` of the sidecar (module docstring, «Order»)."""
    level = job_class - int(waited_s // AGING_S)
    if level < 1:
        return CLASS_STEP_S / 2                 # all equal: by arrival, ahead of the classes and behind the API
    return level * CLASS_STEP_S + min(CLASS_STEP_S - 1 if estimate_s is None else estimate_s, CLASS_STEP_S - 1)


def class_text(job: Job) -> str:
    """The class of a job of this client, and that it went up by waiting; empty for the others."""
    mine = (job.info or {}).get("jobClass")
    if mine not in CLASS_PT:
        return ""
    waiting = job.state == "waiting" and job.order_s is not None and job.order_s < mine * CLASS_STEP_S
    return f"classe {CLASS_PT[mine]}" + (", subiu pela espera" if waiting else "")


def machine_key(job: Job, fifo: bool) -> tuple:
    """Order of the machine queue (module docstring). A function of the shared files only."""
    if fifo:
        return (0 if job.on_screen else 1, 0.0, job.ticket.seniority_ns, job.name)
    est = job.order_s
    return (0 if job.preview else 1, est if est is not None else math.inf, job.ticket.seniority_ns, job.name)


def ahead_waiting(me: Job, jobs: list[Job], fifo: bool) -> list[Job]:
    mine = machine_key(me, fifo)
    return sorted((j for j in jobs if j.name != me.name and j.state != "running" and machine_key(j, fifo) < mine),
                  key=lambda j: machine_key(j, fifo))


# The longest a job may run beside the ones it passes: with the cap of 3 passes, what a waiting job can lose.
BESIDE_S = 60.0


def beside_count(directory: Path) -> int:
    """How many jobs in a row started beside the first of the line."""
    return len(list((directory / "beside").glob("*.mark")))


def fits_beside(me: Job, need: Need, ahead: list[Job], jobs: list[Job], usage: Usage, profile: MachineProfile) -> bool:
    """Step 3 of the module docstring: nobody ahead can start now, and this small job can. A job that has not said
    why it waits may be about to start, and a seat always is. Behind the first of the line only another small
    job of this client can start by itself: the others wait in order, even when they would fit. A guessed time does not
    count (`guess` in the sidecar), but for who takes no slot: it could keep the one the first of the line waits for."""
    def small(job: Job, n: Need) -> bool:
        if (job.info or {}).get("guess") and n.cpu_slots > 0:
            return False
        return job.estimate_s is not None and job.estimate_s <= BESIDE_S and not n.whole and not n.gpu and n.cpu_slots <= 1
    if not small(me, need) or any(j.on_screen for j in ahead):
        return False
    running = [j.need(profile) for j in jobs if j.state == "running" and j.name != me.name]
    free = profile.cpu_slots - sum(n.cpu_slots for n in running)
    gpu_free = not any(n.gpu for n in running)

    def starts(n: Need) -> bool:
        return n.cpu_slots <= free and (gpu_free or not n.gpu) and admission(n, running, usage, profile)[0]

    def may_start(place: int, j: Job) -> bool:
        info = j.info or {}
        if j.state != "waiting" or not info.get("waitReason"):
            return True
        return (place == 0 or info.get("source") != "api" and small(j, j.need(profile))) and starts(j.need(profile))
    return starts(need) and not any(may_start(i, j) for i, j in enumerate(ahead))


def _sidecar(queue: Path, name: str) -> Path:
    return queue / (Path(name).stem + ".job.json")


def read_info(queue: Path, name: str) -> dict | None:
    try:
        data = json.loads(_sidecar(queue, name).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) and data.get("schema") == TICKET_SCHEMA else None
    except (OSError, ValueError):
        return None


def redeclare(ticket: str, need: Need, directory: Path | None = None) -> None:
    """A running job, seeing that more fits now than when it entered the queue, or going on to a piece that takes more, says
    so before it takes it: from here on the others count the larger of the two in each resource. Only for the job's own
    ticket."""
    queue = scheduler_dir(directory) / "queue"
    info = read_info(queue, ticket) if ticket else None
    if info is None or info.get("state") != "running":
        return
    declared = {**info["need"], **{key: max(info["need"].get(key) or 0, value) for key, value in need.to_json().items()
                                   if key in ("ramMiB", "vramMiB", "cpuPercent")}}
    _write_json_atomic(_sidecar(queue, ticket), {**info, "need": declared, "updatedNs": time.time_ns()})


def _try_delete(path: Path, attempts: int = 1) -> bool:
    """Delete a queue file without ever raising (SchedulerFormat.TryDelete in the C# client).

    Windows refuses to delete a file another process has open, and every waiter reads the sidecars and
    tickets on each poll (Python opens without FILE_SHARE_DELETE). Since F3.5 a long job releases a seat
    at every piece boundary, so this race became frequent: an unguarded unlink crashed the long job in
    the middle of its render. Retry briefly; whatever is left is removed later by the stale rule (an
    unlocked ticket) or as an orphan sidecar/marker (live_jobs, old_copy_blockers)."""
    for attempt in range(attempts):
        try:
            path.unlink(missing_ok=True)
            return True
        except PermissionError:
            if attempt + 1 < attempts:
                time.sleep(0.02)
        except OSError:
            return False
    return False


def live_jobs(queue: Path, label: str = "agendador") -> list[Job]:
    """Live tickets of the machine queue with their sidecars; stale tickets and orphan sidecars go."""
    if not queue.exists():
        return []
    jobs = [Job(t, read_info(queue, t.name)) for t in jq.live_tickets(queue, label)]
    names = {Path(j.name).stem for j in jobs}
    now = time.time_ns()
    for side in queue.glob("*.job.json"):
        stem = side.name[: -len(".job.json")]
        if stem not in names and not (queue / (stem + ".ticket")).exists() \
                and (now - jq._ticket_ns(stem)) / 1e9 > jq.STALE_GRACE_S:
            _try_delete(side)
    return jobs


def old_copy_blockers(render_queue: Path, my_name: str, label: str = "agendador") -> list[jq.Ticket]:
    """Live tickets of older copies of render_lock that are ahead of this job's bridge ticket in
    their own order (module docstring, step 2). Orphan markers are removed on the way."""
    if not render_queue.exists():
        return []
    live = jq.live_tickets(render_queue, label)
    names = {t.path.stem for t in live}
    now = time.time_ns()
    markers = set()
    for m in render_queue.glob("*.machine"):
        if m.stem in names:
            markers.add(m.stem)
        elif (now - jq._ticket_ns(m.stem)) / 1e9 > jq.STALE_GRACE_S:
            _try_delete(m)
    me = jq.parse_ticket(render_queue / my_name)
    first = jq.shorts_first(render_queue)
    out = []
    for t in live:
        if t.name == my_name or t.path.stem in markers:
            continue
        ahead = t.name < my_name if t.legacy else jq.order_key(t, first) < jq.order_key(me, first)
        if ahead:
            out.append(t)
    return out


def _read_measure_lock(path: Path | None = None) -> dict | None:
    """The content of heavy-measure.lock, None when absent; unreadable counts as an unknown holder, dated
    by the file so that one left half written by a shutdown goes stale like any other."""
    try:
        text = (path or measure_lock_path()).read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError):
        return _unknown_holder()
    try:
        holder = json.loads(text)
        if not isinstance(holder, dict):
            raise ValueError
    except ValueError:
        return _unknown_holder()
    return holder


def _unknown_holder() -> dict:
    try:
        written = datetime.fromtimestamp(measure_lock_path().stat().st_mtime, timezone.utc)
    except OSError:
        return {"owner": "desconhecido"}
    return {"owner": "desconhecido", "startedAt": written.isoformat(timespec="milliseconds").replace("+00:00", "Z")}


def _own_holder(holder: dict) -> bool:
    pid = holder.get("pid")
    return isinstance(pid, int) and (pid == os.getpid() or pid in jq.ancestors(os.getpid(), jq._parent_pids()))


def _lock_started(holder: dict) -> float | None:
    try:
        stamp = holder.get("startedAt") or holder.get("timestamp")
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _process_state(pid: int) -> tuple[bool, float | None]:
    """(running, when it was created, epoch seconds or None)."""
    return _process_times(pid)[:2]


def _process_times(pid: int) -> tuple[bool, float | None, float | None]:
    """(running, when it was created in epoch seconds, CPU seconds used); None for what cannot be asked
    (another user's process, another system), which counts as running."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = k32.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() != 87, None, None    # ERROR_INVALID_PARAMETER: no such process
        try:
            code = wintypes.DWORD()
            if k32.GetExitCodeProcess(handle, ctypes.byref(code)) and code.value != 259:       # STILL_ACTIVE
                return False, None, None
            times = [wintypes.FILETIME() for _ in range(4)]
            if not k32.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
                return True, None, None
            created, _, kernel, user = ((t.dwHighDateTime << 32 | t.dwLowDateTime) / 1e7 for t in times)
            return True, created - 11644473600, kernel + user
        finally:
            k32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False, None, None
    except OSError:
        pass
    return True, None, None


def _holder_gone(holder: dict) -> bool:
    """The process that wrote the lock is not there any more: no process has its pid, or the one that
    has it was created after the lock was written (a reused pid). Every writer of the lock puts the pid
    of the process that keeps it. In doubt, False: a living owner is never released."""
    pid = holder.get("pid")
    if not isinstance(pid, int) or isinstance(pid, bool) or not 0 < pid <= 0xFFFFFFFF:
        return False
    running, created = _process_state(pid)
    if not running:
        return True
    started = _lock_started(holder)
    return created is not None and started is not None and created > started + MEASURE_PID_SLACK_S


def _standing_holder() -> dict | None:
    """The holder of a lock that still stands: there, not older than 3 h and with its process alive."""
    holder = _read_measure_lock()
    if holder is None:
        return None
    started = _lock_started(holder)
    if started is not None and time.time() - started > MEASURE_LOCK_STALE_S:
        return None                           # stale: reported by measure_lock.py, never deleted here
    return None if _holder_gone(holder) else holder


def measure_lock_holder() -> dict | None:
    """The heavy-measure.lock holder that blocks new jobs, or None (absent, stale, its process gone, or
    held by this process or an ancestor). An unreadable lock still blocks, as in measure_lock.py."""
    holder = _standing_holder()
    return None if holder is None or _own_holder(holder) else holder


def measuring_tree() -> int | None:
    """The pid that holds heavy-measure.lock when this process is it or one of its descendants (the
    command of `--measure`, or of a benchmark around it), else None. Inside it, a job never waits for
    one that is outside: that one only starts when the measurement ends, and they would wait for each
    other for ever. The same goes for the Whisper queue (whisper_lock.py) and the test queue
    (scripts/run_tests.py)."""
    holder = _standing_holder()
    return holder["pid"] if holder is not None and _own_holder(holder) else None


# --------------------------------------------------------------------------- slots

class Slots:
    """Slot lock handles held by one job (released together)."""

    def __init__(self):
        self.handles: list[tuple[str, object]] = []

    @property
    def names(self) -> list[str]:
        return [n for n, _ in self.handles]

    def release(self) -> None:
        handles, self.handles = self.handles, []
        for _, fh in handles:
            try:
                _unlock(fh)
            except OSError:
                pass
            finally:
                fh.close()


def try_slots(directory: Path, need: Need, profile: MachineProfile) -> tuple[Slots | None, str]:
    """All or nothing (rule 4). Returns (slots, "") or (None, why)."""
    got = Slots()
    for i in range(profile.cpu_slots):
        if len(got.handles) == need.cpu_slots:
            break
        fh = open(directory / f"cpu-{i}.lock", "a+b")
        if _try_lock(fh):
            got.handles.append((f"cpu-{i}", fh))
        else:
            fh.close()
    if len(got.handles) < need.cpu_slots:
        free = len(got.handles)
        got.release()
        return None, (f"vagas de CPU: precisa de {need.cpu_slots}, {free} livre(s) de {profile.cpu_slots}")
    if need.gpu:
        fh = open(directory / "gpu.lock", "a+b")
        if not _try_lock(fh):
            fh.close()
            got.release()
            return None, "GPU ocupada por outro trabalho (uma vaga de GPU por máquina)"
        got.handles.append(("gpu", fh))
    return got, ""


def probe_slots(directory: Path, profile: MachineProfile) -> dict[str, bool]:
    """{slot: busy} for --status (a free slot is locked and released at once)."""
    out = {}
    for name in [f"cpu-{i}" for i in range(profile.cpu_slots)] + ["gpu"]:
        path = directory / f"{name}.lock"
        if not path.exists():
            out[name] = False
            continue
        with open(path, "a+b") as fh:
            free = _try_lock(fh)
            if free:
                _unlock(fh)
        out[name] = not free
    return out


# --------------------------------------------------------------------------- usage, history, priority

def usage_reader(profile: MachineProfile):
    """Callable returning a Usage, chosen by $CLIPFORGE_SCHEDULER_USAGE (module docstring)."""
    mode = os.environ.get(USAGE_ENV, "").strip()
    if mode.lower() == "off":
        return lambda: Usage()
    if mode.lower().startswith("file:"):
        path = Path(mode[5:])

        def read_file():
            try:
                return Usage.from_json(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError, AttributeError):
                return Usage()
        return read_file
    return UsageMonitor(profile.gpu_name_hint).read


def _history_append(directory: Path, record: dict) -> None:
    """One JSON line under an exclusive lock (several processes append); history is for estimates
    and display only, so a failure never costs a turn."""
    try:
        with open(directory / "history.lock", "a+b") as lk:
            deadline = time.monotonic() + 1.0
            while not _try_lock(lk):
                if time.monotonic() > deadline:
                    return
                time.sleep(0.01)
            try:
                with open(directory / "history.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
            finally:
                _unlock(lk)
    except OSError:
        pass


def note_history(record: dict, directory: Path | None = None) -> None:
    """Append one line to history.jsonl of the machine folder (display and proof only, like every
    history line; render_lock.BuildTurns writes its `hold` lines through it)."""
    _history_append(scheduler_dir(directory), {"t": time.time_ns(), "pid": os.getpid(), "source": "python", **record})


def read_history(directory: Path | None = None, tail_bytes: int = 512 * 1024) -> list[dict]:
    path = scheduler_dir(directory) / "history.jsonl"
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - tail_bytes))
            data = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    out = []
    for line in data.splitlines()[1 if size > tail_bytes else 0:]:
        try:
            rec = json.loads(line)
            if isinstance(rec, dict):
                out.append(rec)
        except ValueError:
            continue
    return out


def started_since(since_ns: int, mine: str | None = None, directory: Path | None = None) -> list[dict]:
    """`start` lines of OTHER tickets written at or after `since_ns` (time.time_ns, the clock of every
    history line, Python and C#). render_lock.BuildTurns asks this right after its next piece starts:
    any job that started since the boundary went before it, even one that ran entirely while the long
    job was still releasing its seat, which MachineTurn.passed cannot see."""
    return [r for r in read_history(directory)
            if r.get("event") == "start" and r.get("ticket") != mine and isinstance(r.get("t"), int)
            and r["t"] >= since_ns]


def history_estimate(directory: Path, kind: str, stage: str | None = None) -> float | None:
    """Median run time of the last HISTORY_KEEP runs of this kind (and stage, when given)."""
    runs = [r["durationS"] for r in read_history(directory)
            if r.get("event") == "end" and r.get("kind") == kind and (stage is None or r.get("stage") == stage)
            and _is_number(r.get("durationS"))]
    return float(statistics.median(runs[-HISTORY_KEEP:])) if runs else None


def overlaps(history: list[dict], gpu_only: bool = False) -> list[tuple[dict, dict]]:
    """Pairs of runs that overlapped in time (aceite 3: never two GPU jobs; aceite 2: a build and a
    preview together). Runs are matched by ticket from their start and end lines."""
    starts, runs = {}, []
    for r in history:
        if r.get("event") == "start":
            starts[r.get("ticket")] = r
        elif r.get("event") == "end" and r.get("ticket") in starts:
            s = starts.pop(r["ticket"])
            runs.append({**s, "endNs": r.get("t")})
    if gpu_only:
        runs = [r for r in runs if "gpu" in (r.get("slots") or [])]
    out = []
    for a, b in itertools.combinations(sorted(runs, key=lambda r: r.get("t") or 0), 2):
        if (a.get("t") or 0) < (b.get("endNs") or 0) and (b.get("t") or 0) < (a.get("endNs") or 0):
            out.append((a, b))
    return out


def _set_priority_below_normal() -> int | None:
    """Lower this process to BELOW_NORMAL_PRIORITY_CLASS (0x4000); returns the class to restore.
    The children it starts inherit it (CreateProcess, Microsoft Learn). Windows only."""
    if os.name != "nt":
        return None
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.GetPriorityClass.argtypes = [ctypes.c_void_p]
    k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    me = k32.GetCurrentProcess()
    before = k32.GetPriorityClass(me)
    if not before or before == 0x4000 or before == 0x40:        # already below normal or idle
        return None
    return before if k32.SetPriorityClass(me, 0x4000) else None


def _restore_priority(before: int | None) -> None:
    if before is None or os.name != "nt":
        return
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.SetPriorityClass(k32.GetCurrentProcess(), before)


def virtualized_copy(directory: Path) -> Path | None:
    """When this process runs inside an MSIX package (the Claude desktop app), a folder it creates
    under %LOCALAPPDATA% goes to the package's private copy and the user's terminal never sees it
    (checked on 16/12/2026; files created inside a folder that already exists are not redirected).
    Returns that private copy when it exists, for --status to warn."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    length = wintypes.UINT(0)
    if k32.GetCurrentPackageFamilyName(ctypes.byref(length), None) == 15700:     # APPMODEL_ERROR_NO_PACKAGE
        return None
    buf = ctypes.create_unicode_buffer(length.value or 256)
    if k32.GetCurrentPackageFamilyName(ctypes.byref(length), buf) != 0:
        return None
    try:
        rel = Path(directory).resolve().relative_to(_local_state().resolve())
    except ValueError:
        return None
    copy = _local_state() / "Packages" / buf.value / "LocalCache" / "Local" / rel
    return copy if copy.exists() else None


# --------------------------------------------------------------------------- the turn

@dataclass
class MachineTurn(jq.Turn):
    """What machine_turn yields: jobqueue.Turn plus the slots and the declaration."""
    kind: str = ""
    slots: list = field(default_factory=list)
    need: Need | None = None
    # F3.5: True when the turn did not start at its first look at the queue (a job ahead, a slot held
    # by someone else, a measurement, an older copy, or a machine already over its limits).
    # render_lock.BuildTurns counts these at piece boundaries as hand-overs («cessões») for its cap of
    # 3 in a row; counting a wait for the machine too only makes the cap come sooner.
    passed: bool = False
    # A command that ran in the turn can fail without an exception here: whoever reads its exit code says so, because a run
    # that stopped early must not teach that the job needs little memory.
    failed: bool = False
    # What is heavy in this work was already made (`note_reused`): what it took says nothing of the next one, which may
    # have to make it. A cached narration must not leave 130 MiB reserved for one that opens the model.
    reused: bool = False
    peak_mib: float | None = None       # what the job took of the RAM (note_peak, or the turn's own meter when it ends)
    account: job_memory.Account | None = field(default=None, repr=False)
    # render_lock.BuildTurns, when it keeps this turn for its next piece: what was measured so far is of the one that ended
    next_piece: Callable[[str], None] = field(default=lambda stage: None, repr=False)


@dataclass
class Seat:
    """A place kept in the machine queue between two turns (render_lock.BuildTurns)."""
    name: str
    ticket_fh: object
    bridge_fh: object
    directory: Path
    render_dir: Path


def note_peak(mib: float) -> None:
    """The peak of who measures its own processes (`meter=False`), for the end line of the turn this thread holds."""
    for turn in _held_stack()[-1:]:
        turn.peak_mib = max(turn.peak_mib or 0.0, mib)


def note_reused() -> None:
    """Said by the work that found its heavy part already made: what this turn takes can only raise the next reservation
    (job_memory.counts). A command that runs inside the turn of another process (whisper_lock.py) says it in the ticket of
    that turn. Outside a turn there is nobody to tell."""
    if stack := _held_stack():
        stack[-1].reused = True
        return
    queue = scheduler_dir() / "queue"
    held = _held_from_env(queue)
    if held is not None and (info := read_info(queue, held.ticket)) is not None:
        _write_json_atomic(_sidecar(queue, held.ticket), {**info, "reused": True})


def reserved_mib(ticket: str, directory: Path | None = None) -> float:
    """The RAM a running job declares now (`redeclare` may have raised it); 0 when it cannot be read."""
    value = ((read_info(scheduler_dir(directory) / "queue", ticket) or {}).get("need") or {}).get("ramMiB")
    return float(value) if _is_number(value) else 0.0


def _turns_apart(queue: Path, pids: set[int]) -> set[int]:
    """Those of `pids` with a running turn of their own: they asked for more than the turn around them held (_remainder)."""
    names = [name for name in os.listdir(queue) if name.endswith(".ticket") and name.split("-")[1].isdigit()
             and int(name.split("-")[1]) in pids]
    return {int(name.split("-")[1]) for name in names if (read_info(queue, name) or {}).get("state") == "running"}


def _held_stack() -> list:
    if not hasattr(_local, "stack"):
        _local.stack = []
    return _local.stack


def _held_from_env(queue: Path) -> MachineTurn | None:
    name = os.environ.get(HELD_ENV, "").strip()
    if not name or not jq._TICKET_RE.match(name):
        return None
    path = queue / name
    if not path.is_file() or jq._is_stale(path, time.time_ns()):
        return None
    info = read_info(queue, name) or {}
    if info.get("state") != "running":
        return None
    t = jq.parse_ticket(path)
    return MachineTurn(name, t.priority, t.seniority_ns, held=True, kind=str(info.get("kind", "")),
                       slots=list(info.get("slots") or []))


def _verified_ancestors(pid: int) -> set[int]:
    """Parent, grandparent... of `pid`, each one created before its child: a parent pid the system
    gave to a newer process (or one that cannot be asked) ends the chain."""
    parents, out = jq._parent_pids(), set()
    born = _process_times(pid)[1]
    while born is not None:
        parent = parents.get(pid, 0)
        if parent <= 0 or parent in out:
            break
        running, parent_born, _ = _process_times(parent)
        if not running or parent_born is None or parent_born > born:
            break
        out.add(parent)
        pid, born = parent, parent_born
    return out


def _held_from_ancestor(queue: Path) -> MachineTurn | None:
    """The running turn of a script this process descends from, when HELD_ENV did not reach it (a test
    that cleans the environment, then runs a real render). Queueing behind it would wait for ever: the
    ancestor waits for this process. A turn of the API does not count: the API is the parent of many
    independent jobs."""
    up, now = None, time.time_ns()
    for path in sorted(queue.glob("*.ticket")) if queue.is_dir() else []:
        t = jq.parse_ticket(path)
        info = read_info(queue, path.name) or {}
        if info.get("state") != "running" or info.get("source") != "python" or not t.pid.isdigit():
            continue
        up = _verified_ancestors(os.getpid()) if up is None else up
        if int(t.pid) in up and not jq._is_stale(path, now):
            return MachineTurn(path.name, t.priority, t.seniority_ns, held=True, kind=str(info.get("kind", "")),
                               slots=list(info.get("slots") or []))
    return None


def _current_turn(queue: Path) -> MachineTurn | None:
    """The turn this code already runs inside: of this thread, told by HELD_ENV, or of an ancestor."""
    stack = _held_stack()
    return stack[-1] if stack else _held_from_env(queue) or _held_from_ancestor(queue)


def holds_whole_machine(directory: Path | None = None) -> bool:
    """Whether the turn around this code holds every slot: then nothing else heavy can be running, and
    whoever is ahead in an outer queue (Whisper) is waiting for this very turn to end."""
    d = scheduler_dir(directory)
    held = _current_turn(d / "queue")
    if held is None:
        return False
    cpus = sum(1 for s in held.slots if s.startswith("cpu-"))
    return "gpu" in held.slots and cpus >= load_profile(d).cpu_slots


def holding_turn(directory: Path | None = None) -> bool:
    """Whether this thread, or the command around this process (HELD_ENV), already has a turn of the
    machine. A job that declares more than that turn holds must not ask from inside it: it would wait
    for that very turn to end (build.py, the matte made before a room)."""
    return _current_turn(scheduler_dir(directory) / "queue") is not None


def _remainder(need: Need, held: MachineTurn) -> Need | None:
    """What the job still needs beyond the parent's slots, or None when they cover it."""
    cpu_held = sum(1 for s in held.slots if s.startswith("cpu-"))
    gpu_held = "gpu" in held.slots
    cpu = max(0, need.cpu_slots - cpu_held)
    gpu = need.gpu and not gpu_held
    if cpu == 0 and not gpu:
        return None
    return replace(need, cpu_slots=cpu, gpu=gpu)


def _new_name(priority: str, seniority_ns: int | None) -> tuple[str, int]:
    now = time.time_ns()
    sen = now if seniority_ns is None else min(seniority_ns, now)
    return f"{now:020d}-{os.getpid()}-{priority}-{sen:020d}-{next(_seq)}.ticket", sen


def _create_locked(path: Path, body: str):
    fh = open(path, "x+", encoding="utf-8")
    fh.write(body)
    fh.flush()
    if not _try_lock(fh):
        fh.close()
        path.unlink(missing_ok=True)
        raise SystemExit(f"[agendador] não consegui travar o próprio ticket {path.name}")
    return fh


def _enqueue(directory: Path, render_dir: Path, info: dict, priority: str, seniority_ns: int | None):
    """Sidecar, machine ticket, bridge marker and bridge ticket, in this order (module docstring)."""
    queue, rqueue = directory / "queue", render_dir / "queue"
    queue.mkdir(parents=True, exist_ok=True)
    rqueue.mkdir(parents=True, exist_ok=True)
    while True:
        name, sen = _new_name(priority, seniority_ns)
        if (queue / name).exists() or (rqueue / name).exists():
            continue
        _write_json_atomic(_sidecar(queue, name), {**info, "seniorityNs": sen})
        try:
            ticket = _create_locked(queue / name, info.get("description", ""))
        except FileExistsError:
            continue
        try:
            (rqueue / (Path(name).stem + ".machine")).write_text(str(directory), encoding="utf-8")
            bridge = _create_locked(rqueue / name, info.get("description", ""))
        except BaseException:
            _drop(queue, rqueue, name, ticket, None)
            raise
        return name, ticket, bridge


def _drop(queue: Path, rqueue: Path, name: str, ticket, bridge) -> None:
    """Remove a job's files: bridge ticket before its marker (a marker-less live bridge would look
    like an older copy for a moment), machine ticket before its sidecar. Deletes retry briefly and
    never raise (_try_delete), as Drop in the C# client: this runs in the finally of every turn and
    at every seat release, where an exception would abort the job's own work."""
    for fh, path in ((bridge, rqueue / name), (ticket, queue / name)):
        if fh is not None:
            try:
                _unlock(fh)
            except OSError:
                pass
            fh.close()
        _try_delete(path, attempts=50)
        if path.parent == rqueue:
            _try_delete(rqueue / (Path(name).stem + ".machine"), attempts=50)
    _try_delete(_sidecar(queue, name), attempts=50)


def job_label() -> str | None:
    """$CLIPFORGE_JOB_LABEL, cleaned: one line of at most 80 printable characters, or None. It tells whose job
    a ticket is (several agents run «scene3d N3 scene» at once); display only, never part of the order."""
    text = " ".join("".join(c for c in os.environ.get(LABEL_ENV, "") if c.isprintable()).split())
    return text[:80] or None


def _info(kind: str, stage: str | None, description: str, need: Need, estimate_s: float | None,
          state: str = "waiting", pieces: dict | None = None, job_class: int = 2, guess: bool = False) -> dict:
    info = {"schema": TICKET_SCHEMA, "version": TICKET_VERSION, "kind": kind, "stage": stage,
            "description": description[:300], "need": need.to_json(),
            "estimateS": order_seconds(job_class, estimate_s), "remainingS": estimate_s, "jobClass": job_class,
            "state": state, "slots": [], "pid": os.getpid(), "source": "python",
            "waitReason": None, "startedNs": None, "updatedNs": time.time_ns()}
    if guess:
        info["guess"] = True            # optional and additive, as below: nobody measured `remainingS`
    if pieces is not None:
        # optional and additive (F3.5): only jobs in pieces write it, older readers never see it
        info["pieces"] = pieces
    label = job_label()
    if label is not None:
        # optional and additive like `pieces`: display only (--status, history), the C# client ignores it
        info["label"] = label
    return info


def enqueue_seat(kind: str, description: str, priority: str, seniority_ns: int | None,
                 estimate_s: float | None = None, directory: Path | None = None,
                 render_dir: Path | None = None, pieces: dict | None = None, declare: dict | None = None) -> Seat:
    """A live ticket this process does not wait on (jobqueue «seat»): younger long jobs keep waiting
    behind it, previews pass it. The next machine_turn(replaces=seat) takes it over. `estimate_s` is
    the job's remaining time, its place among the long jobs (F3.5: a job that ends sooner passes it)."""
    d, r = scheduler_dir(directory), render_lock_dir(render_dir)
    profile = load_profile(d)
    need = resolve_need(kind, profile, declare=declare)          # display only: a seat is never admitted
    job_class = class_of(None, estimate_s)
    name, ticket, bridge = _enqueue(d, r, _info(kind, None, description, need, estimate_s, "seat", pieces, job_class),
                                    LONG if job_class > 2 else priority, seniority_ns)
    return Seat(name, ticket, bridge, d, r)


def release_seat(seat: Seat | None) -> None:
    if seat is not None:
        _drop(seat.directory / "queue", seat.render_dir / "queue", seat.name, seat.ticket_fh, seat.bridge_fh)


def _note_acquired(directory: Path, me: Job, jobs: list[Job], beside: bool = False) -> None:
    """Starvation guard («proteção de 3», module docstring). Only a job that just took its slots writes, right after
    taking them; a lost mark only shortens the guard by one. `beside`: it passed a job ahead of it. A long job that
    passes an older one leaves no mark: the order between them is the class, and the older one goes up by waiting."""
    older = any(j.name != me.name and j.state != "running" and j.ticket.seniority_ns < me.ticket.seniority_ns for j in jobs)
    try:
        for folder, passed, clears in ((directory / "beside", beside, not beside),
                                       (directory / "bypass", me.preview and older, not older)):
            if passed:
                folder.mkdir(parents=True, exist_ok=True)
                (folder / f"{Path(me.name).stem}.mark").touch()
            elif clears and folder.exists():
                for p in folder.glob("*.mark"):
                    p.unlink(missing_ok=True)
    except OSError:
        pass


@contextmanager
def machine_turn(kind: str, description: str, priority: str = LONG, seniority_ns: int | None = None,
                 poll: float = 2.0, label: str = "agendador", replaces: Seat | None = None, stage: str | None = None,
                 estimate_s: float | None = None, nested: bool = False, report_every: float = jq.REPORT_EVERY_S,
                 directory: Path | None = None, render_dir: Path | None = None, need: Need | None = None,
                 pieces: dict | None = None, declare: dict | None = None, job_class: int | None = None, guess: bool = False,
                 memory_label: str | None = None, meter: bool = True, least_mib: float = 0.0):
    """Wait for the machine slots of `kind` (module docstring) and hold them for the block.

    `priority` SHORT marks a preview (group 0). `seniority_ns` re-enters with an earlier place;
    `replaces` is a Seat released once this ticket is in the queue. `nested=True` is the machine part
    of another queue's turn (whisper_lock.fifo_turn): its messages say «vagas da máquina» and it is
    silent when it does not wait. `pieces` goes to the sidecar and the history (F3.5, display only).
    The declaration is the table row of `kind`, with its `stages` entry for `stage` and the job's own
    `declare` peaks (resolve_need), unless `need` is given. `job_class`: 1 to 4 (module docstring, «Order»),
    unless $CLIPFORGE_JOB_CLASS says another. `guess`: nobody measured `estimate_s`, so it passes nobody by it.
    The RAM follows what the last jobs of the same key took (module docstring, «Declarations»). `memory_label` tells apart
    works that share a row and a stage and take different memory. `meter=False`: the caller measures what it starts, says
    it with `note_peak` and declares by its own records. `least_mib`: what this work cannot do without; a turn that took less
    did something else, and never lowers what the next one reserves.
    Yields a MachineTurn; `run_s` is set when the block exits and `passed` tells whether the first look
    at the queue started it."""
    if priority not in PRIORITY_PT:
        raise ValueError(f"unknown queue priority {priority!r}")
    d, r = scheduler_dir(directory), render_lock_dir(render_dir)
    queue, rqueue = d / "queue", r / "queue"
    if not d.exists() and os.name == "nt":
        d.mkdir(parents=True, exist_ok=True)
        if virtualized_copy(d) is not None:
            _say(f"[{label}] aviso: {d} foi criada dentro do pacote do app e o terminal não a vê; crie-a pelo "
                 "terminal (README, «Agendador da máquina»)")
    profile = load_profile(d)
    calculated = need is not None or "ramMiB" in (declare or {})       # by the job, from its own size: not a row
    given, memory = need, job_memory.Store(d / job_memory.FILE)

    def reserve(piece: str | None) -> tuple[Need, float]:
        """(what this job reserves for a stage, the RAM of its row or calculation)."""
        asked = given or resolve_need(kind, profile, stage=piece, declare=declare)
        if not meter:
            return asked, asked.ram_mib
        learnt = memory.measures(job_memory.job_key(kind, piece, memory_label), calculated)
        return replace(asked, ram_mib=job_memory.reservation(asked.ram_mib, learnt, calculated)), asked.ram_mib

    need, base_mib = reserve(stage)

    held = _current_turn(queue)
    if held is not None:
        rest = _remainder(need, held)
        if rest is None:
            if replaces is not None:
                release_seat(replaces)
            turn = MachineTurn(held.ticket, held.priority, held.seniority_ns, held=True, kind=kind,
                               slots=list(held.slots), need=need)
            ran = time.monotonic()
            try:
                yield turn
            finally:
                turn.run_s = time.monotonic() - ran
            return
        need = rest

    if estimate_s is None:
        estimate_s = history_estimate(d, kind, stage)
    job_class = class_of(job_class, estimate_s)
    if job_class > 2:
        priority = LONG                     # a research preview is no preview: the group of the ticket is above any class
    try:
        name, ticket_fh, bridge_fh = _enqueue(d, r, _info(kind, stage, description, need, estimate_s, pieces=pieces,
                                                          job_class=job_class, guess=guess), priority, seniority_ns)
    finally:
        release_seat(replaces)
    me_t = jq.parse_ticket(queue / name)
    turn = MachineTurn(name, priority, me_t.seniority_ns, kind=kind, need=need)
    read_usage = usage_reader(profile)
    slots: Slots | None = None
    shared = None
    prio_before = None
    acquired = False
    ran = 0.0
    info = read_info(queue, name) or _info(kind, stage, description, need, estimate_s, pieces=pieces, job_class=job_class)
    try:
        started = time.monotonic()
        last_view, last_print, last_reason = None, -1e9, None
        reasons_seen: list[str] = []          # distinct wait reasons, in order (history `waitReasons`)
        seconds_by: dict[str, float] = {}     # the time between two looks goes to the reason the first one found
        looks, looked = 0, started
        beside = False                        # this job passes the ones ahead, none of which can start (step 3)
        while True:
            looks += 1
            now = time.monotonic()
            if last_reason:
                seconds_by[wait_key(last_reason)] = seconds_by.get(wait_key(last_reason), 0.0) + now - looked
            looked = now
            order = order_seconds(job_class, estimate_s, time.monotonic() - started)
            if order < info["estimateS"]:           # it waited long enough to go up a class
                info = {**info, "estimateS": order, "updatedNs": time.time_ns()}
                _write_json_atomic(_sidecar(queue, name), info)
            jobs = live_jobs(queue, label)
            me = next((j for j in jobs if j.name == name), Job(me_t, info))
            raw = _read_measure_lock()
            if raw is not None and _holder_gone(raw):   # left by a killed process or a shutdown
                reclaim_lock(measure_lock_path(), raw)
            root = measuring_tree()
            if root is not None:            # measured: whoever waits outside the measurement cannot go first
                parents = jq._parent_pids()
                jobs = [j for j in jobs if j.name == name or j.state == "running"
                        or j.ticket.pid == str(root) or (j.ticket.pid.isdigit()
                                                         and root in jq.ancestors(int(j.ticket.pid), parents))]
            fifo = not jq.shorts_first(queue)
            reason, ahead = None, []
            holder = measure_lock_holder()
            old = [] if holder else old_copy_blockers(rqueue, name, label)
            if holder:
                reason = (f"medição pesada em curso ({holder.get('owner', '?')}, desde "
                          f"{holder.get('startedAt') or holder.get('timestamp') or '?'}): nenhum trabalho novo começa")
            elif old:
                reason = f"cópia antiga do script na fila à frente: {jq._description(old[0], 80)} (pid {old[0].pid})"
            else:
                ahead = ahead_waiting(me, jobs, fifo)
                behind = f"na fila atrás de {len(ahead)} trabalho(s)"
                beside = bool(ahead) and not fifo and beside_count(d) < jq.max_short_bypass() and fits_beside(me, need, ahead, jobs, read_usage(), profile)
                if ahead and not beside:
                    reason = behind
                else:
                    shared = open(r / "active.lock", "a+b")
                    if not jq.try_lock_shared(shared):
                        shared.close()
                        shared = None
                        reason = "vaga de render ocupada por um processo sem registro (versão anterior do script)"
                    else:
                        slots, why = try_slots(d, need, profile)
                        if slots is None:
                            reason = why
                        else:
                            running = [j.need(profile) for j in jobs if j.state == "running" and j.name != name]
                            fits, reasons = admission(need, running, read_usage(), profile)
                            if fits:
                                acquired = True
                                break
                            reason = "; ".join(reasons)
                    if beside and not acquired:
                        reason = behind
                    if not acquired:
                        if slots is not None:
                            slots.release()
                            slots = None
                        if shared is not None:
                            jq.unlock_shared(shared)
                            shared.close()
                            shared = None
            waited = time.monotonic() - started
            if reason != last_reason:
                info = {**info, "waitReason": reason, "updatedNs": time.time_ns()}
                _write_json_atomic(_sidecar(queue, name), info)
            now_ns = time.time_ns()
            state_word = lambda j: ("na fila" if j.state != "running" else
                                    f"rodando, atrasado: estimativa ~{j.estimate_s:.0f} s" if _is_late(j, now_ns) else "rodando")
            view = (tuple(j.name for j in ahead), reason, tuple(j.name for j in jobs if _is_late(j, now_ns)))
            if view != last_view or waited - last_print >= report_every:
                running_jobs = [j for j in jobs if j.state == "running" and j.name != name]
                who = "; ".join(f"{j.describe()} ({state_word(j)})" for j in [*running_jobs, *ahead]) or "ninguém da fila"
                if nested:
                    _say(f"[{label}] vagas da máquina: esperando há {waited:.0f} s ({reason}). À frente: {who}")
                elif ahead:
                    _say(f"[{label}] na fila: posição {len(ahead) + 1} de {len(jobs)} "
                         f"({PRIORITY_PT[priority]}, esperando há {waited:.0f} s). À frente: {who}")
                else:
                    _say(f"[{label}] esperando há {waited:.0f} s ({PRIORITY_PT[priority]}): {reason}. "
                         f"Rodando: {who}")
                last_view, last_print = view, waited
            last_reason = reason
            if reason and reason not in reasons_seen and len(reasons_seen) < 8:
                reasons_seen.append(reason)
            time.sleep(poll)

        turn.wait_s = time.monotonic() - started
        if last_reason:                         # the look that started it
            seconds_by[wait_key(last_reason)] = seconds_by.get(wait_key(last_reason), 0.0) + time.monotonic() - looked
        turn.passed = looks > 1
        turn.slots = slots.names
        info = {**info, "state": "running", "slots": slots.names, "waitReason": None, "startedNs": time.time_ns(),
                "updatedNs": time.time_ns()}
        _write_json_atomic(_sidecar(queue, name), info)
        _note_acquired(d, Job(me_t, info), jobs, beside)
        start = {"event": "start", "ticket": name, "kind": kind, "stage": stage, "pid": os.getpid(),
                 "source": "python", "slots": slots.names, "t": time.time_ns(), "waitS": round(turn.wait_s, 3),
                 "description": description[:120], "priority": priority, "seniorityNs": me_t.seniority_ns,
                 "estimateS": estimate_s, "jobClass": job_class, "passed": turn.passed, "need": need.to_json(),
                 # why it waited (rule 9), kept for the acceptance checks: the last reason before the start
                 # and the distinct ones (at most 8); None and [] when it started at its first look
                 "waitReason": last_reason, "waitReasons": reasons_seen,
                 "waitSecondsBy": {key: round(seconds, 3) for key, seconds in seconds_by.items()}}
        if beside:
            start["beside"] = True
        if pieces is not None:
            start["pieces"] = pieces
        if info.get("label"):
            start["label"] = info["label"]
        _history_append(d, start)
        if priority == LONG and need.render and profile.long_job_priority == "belowNormal":
            prio_before = _set_priority_below_normal()
        if not nested:
            _say(f"[{label}] vez obtida após {turn.wait_s:.0f} s de fila: {description[:80]}")
        elif turn.wait_s >= 1:
            _say(f"[{label}] vagas da máquina obtidas após {turn.wait_s:.0f} s ({', '.join(slots.names)})")
        stack = _held_stack()
        # this one asked for more than the turn around it holds: two turns, one process, and each counts what is its own
        around = next((outer.account for outer in reversed(stack) if outer.account is not None), None)
        if around is not None:
            around.meter.pause(1)
        if meter and os.environ.get(USAGE_ENV, "").strip().lower() != "off":
            turn.account = job_memory.Account(memory, job_memory.job_key(kind, stage, memory_label), base_mib, calculated,
                                              job_memory.Meter(lambda pids: _turns_apart(queue, pids)).start(), least_mib)

        def settle(failed: bool) -> None:
            reused = turn.reused or bool((read_info(queue, name) or {}).get("reused"))      # said here, or by a command inside
            turn.reused = False                 # of the piece that ended, not of the next one
            said = turn.account.settle(reserved_mib(name, d), not (failed or reused), f"«{description[:80]}»")
            if said:
                _say(f"[{label}] {said}")

        def next_piece(piece: str) -> None:
            if turn.account is not None:
                settle(False)
            turn.need, base = reserve(piece)
            redeclare(name, turn.need, d)       # the others must count what this piece takes, not what the last one did
            if turn.account is not None:
                turn.account.key, turn.account.base_mib = job_memory.job_key(kind, piece, memory_label), base
        turn.next_piece = next_piece
        stack.append(turn)
        late = _late_warning(label, description, estimate_s)
        ran = time.monotonic()
        try:
            yield turn
        except BaseException as error:
            turn.failed = turn.failed or not (isinstance(error, SystemExit) and error.code in (None, 0))
            raise
        finally:
            late.cancel()
            stack.pop()
            turn.run_s = time.monotonic() - ran
            if turn.account is not None:
                turn.account.meter.stop()
                settle(turn.failed)
                turn.peak_mib = turn.account.peak_mib
            if around is not None:
                around.meter.pause(-1)
            end = {"event": "end", "ticket": name, "kind": kind, "stage": stage, "pid": os.getpid(),
                   "source": "python", "slots": turn.slots, "t": time.time_ns(), "durationS": round(turn.run_s, 3)}
            if turn.peak_mib:
                end |= {"peakRamMiB": round(turn.peak_mib), "reservedRamMiB": round(reserved_mib(name, d))}
            if info.get("label"):
                end["label"] = info["label"]
            _history_append(d, end)
            if not nested:
                _say(f"[{label}] vez liberada após {turn.run_s:.0f} s de execução")
    finally:
        _restore_priority(prio_before)
        if slots is not None:
            slots.release()
        if shared is not None:
            try:
                jq.unlock_shared(shared)
            except OSError:
                pass
            shared.close()
        _drop(queue, rqueue, name, ticket_fh, bridge_fh)


# --------------------------------------------------------------------------- status

# A running job far past its estimate is told apart by sign of life, so nobody stops one that is working.
LATE_FACTOR, LATE_MARGIN_S = 2.0, 60.0
ALIVE_CPU_SHARE = 0.05          # of one core, over the sample window, in the job's process tree
ALIVE_GPU_SHARE = 0.01          # of one GPU engine: a job that only uses the card spends almost no CPU


def _late_warning(label: str, description: str, estimate_s: float | None) -> threading.Timer:
    """Say it once, in the job's own output, when it becomes late (_is_late). Nothing is ever stopped for it."""
    after = max(LATE_FACTOR * (estimate_s or 0), (estimate_s or 0) + LATE_MARGIN_S)
    timer = threading.Timer(after, lambda: _say(
        f"[{label}] aviso: passou da estimativa (~{estimate_s:.0f} s, já são {after:.0f} s): {description[:80]}. Segue "
        "rodando; scheduler.py --status diz se há sinal de CPU ou de GPU"))
    timer.daemon = True
    if estimate_s is not None:
        timer.start()
    return timer


def _is_late(job: Job, now_ns: int) -> bool:
    started = (job.info or {}).get("startedNs")
    if job.state != "running" or job.estimate_s is None or not _is_number(started):
        return False
    elapsed = (now_ns - started) / 1e9
    return elapsed > LATE_FACTOR * job.estimate_s and elapsed - job.estimate_s > LATE_MARGIN_S


def _tree_cpu(pid: int) -> dict[int, float]:
    """{pid: CPU seconds} of a process and its descendants, those that can be asked."""
    parents = jq._parent_pids()
    tree = [pid] + [p for p in parents if pid in jq.ancestors(p, parents)]
    return {p: cpu for p in tree for running, _, cpu in [_process_times(p)] if running and cpu is not None}


def _signs_of_life(jobs: list[Job], window: float = 1.0) -> dict[str, bool | None]:
    """{job name: its tree used CPU or the GPU, or started a process, during the window}; None when nothing could
    be read."""
    pids = {j.name: int(j.ticket.pid) for j in jobs if j.ticket.pid.isdigit()}
    gpu_before = gpu_seconds()
    before = {name: _tree_cpu(pid) for name, pid in pids.items()}
    time.sleep(window)
    gpu_after = gpu_seconds()
    out: dict[str, bool | None] = {}
    for name, pid in pids.items():
        after = _tree_cpu(pid)
        out[name] = None if not after else any(
            p not in before[name] or cpu - before[name][p] >= ALIVE_CPU_SHARE * window
            or gpu_after.get(p, 0.0) - gpu_before.get(p, 0.0) >= ALIVE_GPU_SHARE * window for p, cpu in after.items())
    return out


def status(directory: Path | None = None, render_dir: Path | None = None, out=None, sample: bool = True) -> int:
    if out is None:                    # a command line (this one, or render_lock.py --status)
        jq.utf8_stdio()
        out = sys.stdout
    d, r = scheduler_dir(directory), render_lock_dir(render_dir)

    def say(msg):
        _say(msg, out)
    say(f"agendador da máquina: {d}")
    copy = virtualized_copy(d)
    if copy is not None:
        say(f"aviso: existe uma cópia desta pasta dentro do pacote do app ({copy}); o terminal não a vê")
    try:
        profile = load_profile(d)
    except ProfileError as e:
        say(f"configuração inválida: {e}")
        return 2
    say(f"configuração: {profile.describe()}")
    slots = probe_slots(d, profile) if d.exists() else {}
    jobs = live_jobs(d / "queue")
    holders = {s: j for j in jobs if j.state == "running" for s in (j.info or {}).get("slots") or []}
    parts = []
    for slot, busy in slots.items():
        who = holders.get(slot)
        parts.append(f"{slot} {'ocupada' if busy else 'livre'}" + (f" ({who.describe(50)})" if who and busy else ""))
    say("vagas: " + ("; ".join(parts) if parts else "nenhuma em uso (pasta ainda não criada)"))
    if sample:
        u = usage_reader(profile)()
        bits = [f"CPU {u.cpu_percent:.0f}%" if u.cpu_percent is not None else "CPU sem medição"]
        bits.append(f"RAM {_gb(u.ram_used_mib)} de {_gb(u.ram_total_mib)}" if u.ram_used_mib is not None else "RAM sem medição")
        bits.append(f"VRAM {_gb(u.vram_used_mib)} de {_gb(u.vram_total_mib)} ({u.gpu_name})"
                    if u.vram_used_mib is not None and u.vram_total_mib else "VRAM sem medição")
        say("uso medido: " + " · ".join(bits))
    holder = measure_lock_holder()
    say("trava de medição: " + (f"ocupada por {holder.get('owner', '?')} desde "
                                f"{holder.get('startedAt') or holder.get('timestamp') or '?'}" if holder else "livre"))
    fifo = not jq.shorts_first(d / "queue")
    marks, cap = jq.bypass_count(d / "queue"), jq.max_short_bypass()
    say(f"ordem: {'chegada (proteção de 3 ativa)' if fifo else 'prévias, render pedido pela tela, classe, menor tempo restante, chegada'}; "
        f"passadas em sequência: {marks} de {cap}")
    if not jobs:
        say("fila vazia")
    now = time.time_ns()
    ordered = sorted(jobs, key=lambda j: (j.state != "running", machine_key(j, fifo)))
    late = [j for j in ordered if _is_late(j, now)]
    alive = _signs_of_life(late) if late else {}
    for i, j in enumerate(ordered):
        info = j.info or {}
        state = {"running": "rodando", "seat": "assento", "waiting": "na fila"}[j.state]
        est = f", restam ~{j.estimate_s:.0f} s" if j.estimate_s is not None else ""
        if j.name in alive:
            est = f", atrasado (estimativa ~{j.estimate_s:.0f} s)" + {
                True: ", avançando", False: ", sem sinal de CPU nem de GPU: confira antes de encerrar", None: ""}[alive[j.name]]
        pcs = info.get("pieces") if isinstance(info.get("pieces"), dict) else None
        if pcs:
            est += (f", {pcs.get('done', 0)} de {(pcs.get('done') or 0) + (pcs.get('left') or 0)} pedaço(s) prontos, "
                    f"cedeu a vez {pcs.get('cessions', 0)} vez(es) seguidas")
        since = (now - int(info.get("startedNs") or j.ticket.enqueued_ns)) / 1e9
        src = "API" if info.get("source") == "api" else "script"
        if isinstance(info.get("label"), str) and info["label"]:
            src += f", {info['label']}"
        if text := class_text(j):
            est = f", {text}{est}"
        say(f"{i + 1}. {state:8s} {PRIORITY_PT[j.ticket.priority]:5s} {info.get('kind', '?')} ({src}, pid {j.ticket.pid}) "
            f"há {since:.0f} s{est}: {j.describe(100)}"
            + (f" [{', '.join(info.get('slots') or [])}]" if j.state == "running" else "")
            + (f" — espera: {info['waitReason']}" if info.get("waitReason") and j.state != "running" else ""))
    rq = r / "queue"
    old = [t for t in (jq.live_tickets(rq) if rq.exists() else []) if not (rq / (t.path.stem + ".machine")).exists()]
    if old:
        say(f"cópias antigas na fila de render ({rq}):")
        for t in old:
            say(f"   {jq._priority_label(t)} pid {t.pid}: {jq._description(t, 100)}")
    return 0


def status_data(directory: Path | None = None, render_dir: Path | None = None, sample: bool = True) -> dict:
    """What --status shows, as data (--status --json): for the acceptance harnesses and other tools, which
    read the text output through a cp1252 pipe and got mojibake. Field names follow the sidecar
    (`clipforge.scheduler-ticket`); display only, nothing here is a contract the scheduler reads back."""
    d, r = scheduler_dir(directory), render_lock_dir(render_dir)
    out: dict = {"directory": str(d), "profile": None, "profileError": None, "slots": {}, "usage": None,
                 "measureLock": None, "order": None, "jobs": [], "oldCopies": []}
    try:
        profile = load_profile(d)
    except ProfileError as e:
        out["profileError"] = str(e)
        return out
    out["profile"] = {"source": profile.source, "cpuSlots": profile.cpu_slots, "cpuPercent": profile.cpu_limit,
                      "ramPercent": profile.ram_limit, "vramPercent": profile.vram_limit,
                      "gpuNameHint": profile.gpu_name_hint, "longJobPriority": profile.long_job_priority}
    out["slots"] = probe_slots(d, profile) if d.exists() else {}
    if sample:
        u = usage_reader(profile)()
        out["usage"] = {"cpuPercent": u.cpu_percent, "ramUsedMiB": u.ram_used_mib, "ramTotalMiB": u.ram_total_mib,
                        "vramUsedMiB": u.vram_used_mib, "vramTotalMiB": u.vram_total_mib, "gpuName": u.gpu_name}
    out["measureLock"] = measure_lock_holder()
    fifo = not jq.shorts_first(d / "queue")
    out["order"] = {"fifo": fifo, "passedInARow": jq.bypass_count(d / "queue"), "cap": jq.max_short_bypass()}
    now = time.time_ns()
    jobs = live_jobs(d / "queue")
    for j in sorted(jobs, key=lambda j: (j.state != "running", machine_key(j, fifo))):
        info = j.info or {}
        out["jobs"].append({"ticket": j.name, "state": j.state, "priority": j.ticket.priority,
                            "kind": info.get("kind"), "stage": info.get("stage"), "source": info.get("source"),
                            "pid": j.ticket.pid, "label": info.get("label"), "description": j.describe(300),
                            "sinceS": round((now - int(info.get("startedNs") or j.ticket.enqueued_ns)) / 1e9, 1),
                            "estimateS": j.estimate_s, "jobClass": info.get("jobClass"), "need": j.need(profile).to_json(),
                            "slots": list(info.get("slots") or []), "waitReason": info.get("waitReason"),
                            "pieces": info.get("pieces") if isinstance(info.get("pieces"), dict) else None})
    rq = r / "queue"
    out["oldCopies"] = [{"ticket": t.name, "pid": t.pid, "description": jq._description(t, 100)}
                        for t in (jq.live_tickets(rq) if rq.exists() else [])
                        if not (rq / (t.path.stem + ".machine")).exists()]
    return out


# --------------------------------------------------------------------------- measure

MEASURE_OWNER = "scheduler-measure"


def reclaim_lock(path: Path, holder: dict) -> bool:
    """Remove the lock of a holder that is gone. One reclaimer at a time (an OS lock beside it) and only
    while the file is still that holder's, so a lock someone just took is never removed."""
    with open(path.with_name(path.name + ".reclaim"), "a+b") as guard:      # closing releases it
        if not jq._try_lock(guard) or _read_measure_lock(path) != holder or not _holder_gone(holder):
            return False
        _try_delete(path, attempts=50)
        return True


def running_now(directory: Path | None = None, render_dir: Path | None = None) -> list[str]:
    """What is using the machine through the scheduler right now (running jobs, held slots, older
    copies of the scripts). Empty means a measurement is alone. A job this process runs inside
    (HELD_ENV) is not counted: it cannot end before the measurement does."""
    d, r = scheduler_dir(directory), render_lock_dir(render_dir)
    mine = os.environ.get(HELD_ENV, "").strip()
    jobs = live_jobs(d / "queue")
    out = [j.describe() for j in jobs if j.state == "running" and j.name != mine]
    if not out and not any(j.name == mine for j in jobs) and d.exists():
        busy = [name for name, taken in probe_slots(d, load_profile(d)).items() if taken]
        if busy:
            out.append(f"vagas ocupadas: {', '.join(busy)}")
    rq = r / "queue"
    out += [jq._description(t, 80) for t in (jq.live_tickets(rq, "medição") if rq.exists() else [])
            if not (rq / (t.path.stem + ".machine")).exists()]
    return out


def wait_quiet(poll: float = 2.0, limit: float | None = None) -> bool:
    """Wait for two looks in a row with nothing running: a job that passed the lock check just
    before the lock was taken shows up in the second one. Nothing new starts meanwhile.
    False when `limit` seconds were not enough."""
    quiet, last = 0, None
    deadline = None if limit is None else time.monotonic() + limit
    while quiet < 2:
        busy = running_now()
        quiet = 0 if busy else quiet + 1
        if busy and busy != last:
            _say(f"[medição] esperando a máquina ficar quieta: {'; '.join(busy)}")
        last = busy
        if quiet < 2:
            if deadline is not None and time.monotonic() >= deadline:
                return False
            time.sleep(poll)
    return True


def _measure(cmd: list[str], every: float, out, holder: int | None, hold_s: float | None = None, let_go=None) -> int:
    """Run `cmd` and print the peaks a table row needs: RAM of the process tree, machine CPU, VRAM of the RX above the
    level before the start, and the load that was already there, to tell a quiet machine from a busy one. The command's
    own scheduler turns start, because the lock is held by their ancestor. After `hold_s` seconds the lock goes back
    (`let_go`), the command goes on and the row says for how long it was alone (`aloneS`)."""
    out = out or sys.stdout
    alone_s = None
    profile = load_profile()
    mon = UsageMonitor(profile.gpu_name_hint)
    mon.sample()
    time.sleep(every)                   # the CPU percent is a difference between two readings
    base = mon.sample()
    started = time.monotonic()
    proc = subprocess.Popen(cmd, env={**os.environ, MEASURE_HELD_ENV: str(holder)})
    ram = cpu_sum = 0.0
    cpu_peak = vram_peak = 0.0
    n = 0
    from machine_usage import process_tree_peak_mib
    while proc.poll() is None:
        time.sleep(every)
        if hold_s is not None and alone_s is None and time.monotonic() - started >= hold_s:
            let_go()
            alone_s = round(time.monotonic() - started, 1)
            _say(f"[medição] passou de {hold_s:.0f} s com a máquina só para ela: devolvi a máquina à fila e o comando segue. "
                 "O que vier agora não é medida limpa; --hold-s pede mais tempo")
        u = mon.sample()
        tree = process_tree_peak_mib(proc.pid)
        ram = max(ram, tree or 0.0)
        if u.cpu_percent is not None:
            cpu_peak, cpu_sum, n = max(cpu_peak, u.cpu_percent), cpu_sum + u.cpu_percent, n + 1
        if u.vram_used_mib is not None and base.vram_used_mib is not None:
            vram_peak = max(vram_peak, u.vram_used_mib - base.vram_used_mib)
    row = {"ramMiB": round(ram), "vramMiB": round(vram_peak), "cpuPercent": round(cpu_sum / n) if n else None,
           "cpuPeakPercent": round(cpu_peak), "seconds": round(time.monotonic() - started, 1), "exitCode": proc.returncode,
           "baselineCpuPercent": None if base.cpu_percent is None else round(base.cpu_percent),
           "baselineRamMiB": None if base.ram_used_mib is None else round(base.ram_used_mib)}
    if alone_s is not None:
        row["aloneS"] = alone_s
    _say(json.dumps(row, ensure_ascii=False), out)
    return proc.returncode


def declare_class(ap: argparse.ArgumentParser, value: str | None) -> None:
    """`--class` of a command line: it goes to the environment, so the jobs of the child processes have it too."""
    try:
        if parse_class(value) is not None:
            os.environ[CLASS_ENV] = value
    except ValueError as error:
        ap.error(str(error))


def main(argv: list[str] | None = None) -> int:
    jq.utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--status", action="store_true", help="slots, measured use, queue and the reason of each wait")
    ap.add_argument("--json", action="store_true",
                    help="with --status (or alone): the same as JSON, ASCII only (readable through any code page)")
    ap.add_argument("--check-profile", nargs="?", const="", metavar="MACHINE_JSON", help="validate machine.json")
    ap.add_argument("--check-history", action="store_true", help="list runs that overlapped in history.jsonl")
    ap.add_argument("--gpu-only", action="store_true", help="with --check-history: only runs holding the GPU")
    ap.add_argument("--measure", action="store_true",
                    help="run the command after -- alone and print its peaks; it waits for an empty queue, holding nobody")
    ap.add_argument("--hold-s", type=float, help="with --measure: how long the machine may be only its own (default 300)")
    ap.add_argument("--class", dest="job_class", metavar="CLASSE",
                    help=f"with --measure-turn: {', '.join(CLASSES)} (default pesquisa); the same as ${CLASS_ENV}")
    ap.add_argument("--measure-turn", action="store_true",
                    help="run the command after -- in its turn of the queue and print what only its processes used, "
                         "with the jobs that ran beside it")
    ap.add_argument("--kind", help="with --measure-turn: the job-resources.json row it declares (default: the whole "
                                   "machine, as every job without a measure)")
    ap.add_argument("--estimate-s", type=float, help="with --measure-turn: seconds it should take, for its place")
    ap.add_argument("command", nargs=argparse.REMAINDER,
                    help="o comando que o --measure ou o --measure-turn roda, depois de --")
    args = ap.parse_args(argv)
    if not args.measure_turn and (args.kind is not None or args.estimate_s is not None):
        ap.error("--kind e --estimate-s valem só com --measure-turn")
    if args.hold_s is not None and not (args.measure and 0 < args.hold_s < math.inf):
        ap.error("--hold-s é um número de segundos e vale só com --measure")
    declare_class(ap, args.job_class)
    if args.check_profile is not None:
        try:
            if args.check_profile:
                profile = parse_profile(json.loads(Path(args.check_profile).read_text(encoding="utf-8-sig")),
                                        source=args.check_profile)
            else:
                profile = load_profile()
        except (ProfileError, OSError, ValueError) as e:
            print(f"inválido: {e}")
            return 2
        print(profile.describe())
        return 0
    if args.check_history:
        pairs = overlaps(read_history(), args.gpu_only)
        for a, b in pairs:
            print(f"juntos: {a.get('kind')} ({a.get('description', '')}) e {b.get('kind')} ({b.get('description', '')})")
        print(f"{len(pairs)} par(es) de trabalhos{' de GPU' if args.gpu_only else ''} rodaram ao mesmo tempo")
        return 1 if args.gpu_only and pairs else 0
    if args.measure_turn:
        import measure_turn
        cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
        try:
            return measure_turn.measure(cmd, args.kind, args.estimate_s)
        except ValueError as error:
            ap.error(str(error))
        except KeyboardInterrupt:
            return 130
    if args.measure:
        cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
        if not cmd:
            ap.error("informe o comando depois de --")
        import measure_window
        try:
            return measure_window.measure(cmd, hold_s=args.hold_s or measure_window.HOLD_S)
        except KeyboardInterrupt:
            return 130
    if args.json:
        data = status_data()
        print(json.dumps(data, ensure_ascii=True))
        return 2 if data["profileError"] else 0
    return status()


if __name__ == "__main__":
    sys.exit(main())
