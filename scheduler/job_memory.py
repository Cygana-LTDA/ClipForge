"""What each kind of job really took of the memory, and how much the next one reserves.

Contract `clipforge.job-memory` v1 (docs/index.html#reserva-de-memoria): `job-memory.json` in the machine folder of the
scheduler, read and written by the scripts and by the API. The cases of tests/fixtures/scheduler/job-memory.json are the
rule for both.

    {"schema": "clipforge.job-memory", "version": 1,
     "jobs": {"<kind>[/<stage>[/<label>]]": {"peaks": [1187, 1053], "factors": [0.82], "updatedNs": 1798247547950540100}}}

- `peaks`: MiB the last jobs of this key took, the oldest first, at most KEEP. For a job that reserves a table row.
- `factors`: used / declared of the last ones, for a job that calculates what it declares from its own size (the room of
  the Cenário 3D, a sequence of Edição). A peak of a long one would say nothing of a short one, so only the factor is kept.
- A field nobody here knows stays as it was. A broken or missing file is a file with no measure yet, and the next write
  makes it whole again. One of another version is never written: a newer copy of the code runs beside this one.
- Read without a lock (the file is replaced at once); read, changed and written under the lock of `job-memory.lock`.

Nothing here may cost a job its work: what fails to be measured, read or written is one measure less.
"""
from __future__ import annotations

import json
import math
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import jobqueue as jq
import machine_usage

SCHEMA, VERSION = "clipforge.job-memory", 1
FILE = "job-memory.json"
KEEP = 5                        # the reservation goes down only when the high peak has left the last ones
MARGIN = 1.10
LIMIT = 1.5                     # times the row, or what the job calculated: above it, somebody has to look at the row
MIN_S = 1.0                     # a turn shorter than this had nothing to do, or ended between two samples
EVERY_S = 0.5                   # a sample beside a real FFmpeg takes about 4 ms of CPU (25/12/2026): under 1% of one core
LOCK_S = 1.0                    # for the lock of the file; after it, the measure is lost and the job goes on


# --- the rule (pure: tests/fixtures/scheduler/job-memory.json) ------------------------------------

def job_key(kind: str, stage: str | None = None, label: str | None = None) -> str:
    """Only the first word of the stage counts, as in the `stages` of the table («frames [hook h2]» is `frames`)."""
    word = (str(stage or "").split() or [""])[0]
    return "/".join((kind, word, label or "")).rstrip("/")


def _valid(values) -> list[float]:
    good = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0] \
        if isinstance(values, list) else []
    return good[-KEEP:]


def reservation(base_mib: float, measures: list[float], calculated: bool = False, repeats: bool = False) -> float:
    """What a job reserves: the largest of its last measures and a margin, at most LIMIT times `base_mib` (its row, or what
    it calculated); `base_mib` while nothing was measured. `measures` are peaks or, when `calculated`, factors.
    Two jobs of one key can have very different sizes, so it goes above `base_mib` from the first measure on and below it
    only with KEEP of them: one short video must not make the long one after it reserve too little. `repeats`: the key is
    of one request that is always the same work (a test suite and its arguments), and one measure is enough."""
    last = _valid(measures)
    if not last or base_mib <= 0:
        return base_mib
    needed = max(last) * (base_mib if calculated else 1.0) * MARGIN
    reserve = float(math.floor(min(needed, base_mib * LIMIT) + 0.5))
    return reserve if repeats or len(last) == KEEP else max(reserve, base_mib)


def counts(measure: float, measures: list[float], base: float, whole: bool) -> bool:
    """Whether a new measure enters the last ones. That of a job that did not do all its work (`whole` False: it failed, was
    cancelled, lasted less than MIN_S or found the heavy part already made) only does when it is above all that is known: it
    may show that more is needed, never that less is enough. `base`: the row or, for factors, 1."""
    return measure > 0 and (whole or measure > max(_valid(measures), default=base))


def over(used_mib: float, reserved_mib: float) -> bool:
    return used_mib > reserved_mib > 0


def needs_review(used_mib: float, base_mib: float) -> bool:
    """The rule cannot follow this job: with its margin it is above the limit, so its row is wrong."""
    return used_mib * MARGIN > base_mib * LIMIT


def warning(used_mib: float, reserved_mib: float, base_mib: float, what: str) -> str | None:
    """What to say when a job used more than it reserved (never stopped for it), or None."""
    if not over(used_mib, reserved_mib):
        return None
    text = f"aviso: {what} usou {used_mib:.0f} MiB de RAM e tinha reservado {reserved_mib:.0f}"
    if needs_review(used_mib, base_mib):
        text += (f". A reserva só sobe sozinha até {base_mib * LIMIT:.0f} MiB (1,5 vez {base_mib:.0f}, a linha dele em "
                 "scheduler/job-resources.json ou a conta que ele faz), e esse número precisa de revisão")
    return text


# --- the file --------------------------------------------------------------------------------------

class Store:
    """One file of the contract. `keep_s`: a key nobody wrote for this long goes away (the test runner has one per
    request; the kinds of job are few and stay)."""

    def __init__(self, path: Path, keep_s: float | None = None):
        self.path, self.keep_s = Path(path), keep_s

    def _load(self) -> dict | None:
        """The document, a new one when there is none to use, None when it may not be written over."""
        for last in (False, False, True):
            try:
                text = self.path.read_text(encoding="utf-8-sig")
                break
            except FileNotFoundError:
                text = ""
                break
            except UnicodeDecodeError:
                text = ""
                break
            except OSError:                     # another process is replacing it
                if last:
                    return None
                time.sleep(0.02)
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict) and data.get("schema") == SCHEMA:
            if data.get("version") != VERSION:
                return None
            if isinstance(data.get("jobs"), dict):
                return data
        return {"schema": SCHEMA, "version": VERSION, "jobs": {}}

    def jobs(self) -> dict[str, dict]:
        return {key: entry for key, entry in ((self._load() or {}).get("jobs") or {}).items() if isinstance(entry, dict)}

    def measures(self, key: str, calculated: bool = False) -> list[float]:
        return _valid(self.jobs().get(key, {}).get("factors" if calculated else "peaks"))

    def note(self, key: str, used_mib: float, base_mib: float, calculated: bool = False, whole: bool = True, **extra) -> bool:
        """Keep one measure (`counts` says when); `extra` goes into the entry as it is. False: not kept."""
        name = "factors" if calculated else "peaks"
        if calculated and base_mib <= 0:
            return False
        measure = round(used_mib / base_mib, 4) if calculated else math.floor(used_mib + 0.5)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path.with_suffix(".lock"), "a+b") as lock:
                deadline = time.monotonic() + LOCK_S
                while not jq._try_lock(lock):
                    if time.monotonic() > deadline:
                        return False
                    time.sleep(0.01)
                try:
                    data = self._load()
                    if data is None:
                        return False
                    known = data["jobs"].get(key)
                    entry = dict(known) if isinstance(known, dict) else {}
                    last = _valid(entry.get(name))
                    if not counts(measure, last, 1.0 if calculated else base_mib, whole):
                        return False
                    now = time.time_ns()
                    data["jobs"][key] = {**entry, **extra, name: [*last, measure][-KEEP:], "updatedNs": now}
                    if self.keep_s is not None:
                        data["jobs"] = {k: e for k, e in data["jobs"].items() if isinstance(e, dict)
                                        and now - (e.get("updatedNs") or 0) <= self.keep_s * 1e9}
                    return jq.write_json_atomic(self.path, data)
                finally:
                    jq._unlock(lock)
        except (OSError, TypeError, ValueError):
            return False


# --- measuring ------------------------------------------------------------------------------------

def tree(table: dict[int, tuple[int, int, float]], roots: dict[int, int]) -> dict[int, int]:
    """{pid: when it was created} of the `roots` still alive and of all who descend from them. A parent id the system gave
    to a newer process does not count: nobody is older than its parent."""
    found = {pid: born for pid, born in roots.items() if pid in table and table[pid][1] == born}
    children: dict[int, list[int]] = {}
    for pid, (parent, _, _) in table.items():
        children.setdefault(parent, []).append(pid)
    line = list(found)
    while line:
        parent = line.pop()
        for pid in children.get(parent, ()):
            if pid not in found and table[pid][1] >= found[parent]:
                found[pid] = table[pid][1]
                line.append(pid)
    return found


class Meter:
    """Samples, in a thread, the memory this process and all it started take from the machine: the part of their working set
    they share with nobody, the same number as the test runner's. It measures the job when the work runs right here and
    when it runs in children, and one whose parent ended in the middle is still counted. `apart(pids)` says which of
    them have a turn of their own in the queue: those reserve, and are measured, by themselves."""

    def __init__(self, apart: Callable[[set[int]], set[int]] = lambda pids: set(), every: float = EVERY_S):
        self.apart, self.every = apart, every
        self._seen: dict[int, int] = {}
        self._peak, self._since, self._paused = 0.0, time.monotonic(), 0
        self._lock, self._stop = threading.Lock(), threading.Event()
        self._thread = threading.Thread(target=self._run, name="memoria-do-trabalho", daemon=True)

    def start(self) -> "Meter":
        self.sample()
        self._thread.start()
        return self

    def _run(self) -> None:
        while not self._stop.wait(self.every):
            self.sample()

    def sample(self) -> None:
        try:
            with self._lock:
                if self._paused:
                    return
                table = machine_usage.processes()
                me = os.getpid()
                if me not in table:
                    return
                mine = tree(table, {**self._seen, me: table[me][1]})
                others = tree(table, {pid: mine[pid] for pid in self.apart(set(mine) - {me}) if pid in mine})
                mine = {pid: born for pid, born in mine.items() if pid not in others}
                self._seen = mine
                self._peak = max(self._peak, sum(table[pid][2] for pid in mine))
        except Exception:                       # a measure less, never a job less
            pass

    def lap(self) -> tuple[float, float]:
        """(peak in MiB, 0 when nothing could be read; seconds) since the last lap."""
        self.sample()
        with self._lock:
            peak, since = self._peak, self._since
            self._peak, self._since = 0.0, time.monotonic()
        return peak, self._since - since

    def pause(self, more: int) -> None:
        """1 and then -1 around a turn of this same process with a place of its own: what it takes is not this one's."""
        with self._lock:
            self._paused += more

    def stop(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=2)


@dataclass
class Account:
    """What one turn of the queue reserved and what it takes, piece by piece."""
    store: Store
    key: str
    base_mib: float                     # the row, or what the job calculated; 0: nobody knows (the whole machine)
    calculated: bool
    meter: Meter
    least_mib: float = 0.0              # a piece that took less than this did not do the work of the key (it waited for somebody)
    peak_mib: float | None = None       # of the whole turn
    warned: bool = field(default=False, repr=False)

    def settle(self, reserved_mib: float, whole: bool, what: str) -> str | None:
        """The piece that ran until now ended: keep what it took (`whole`: as in `counts`). Returns what there is to say about
        it, once a turn."""
        peak, seconds = self.meter.lap()
        if not peak:
            return None
        self.peak_mib = max(self.peak_mib or 0.0, peak)
        if self.base_mib <= 0:
            return None
        self.store.note(self.key, peak, self.base_mib, self.calculated, whole=whole and seconds >= MIN_S and peak >= self.least_mib)
        text = None if self.warned else warning(peak, reserved_mib, self.base_mib, what)
        self.warned = self.warned or text is not None
        return text
