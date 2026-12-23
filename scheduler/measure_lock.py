"""Exclusive lock for heavy F0 measurements, shared with the render half.

Same contract as `scripts/render/lib/lock.mjs`: the lock is a file created
with exclusive create (atomic on NTFS) holding JSON `{owner, pid, startedAt}`.
A lock older than three hours is reported as stale but never deleted
automatically: the other agent may still be inside a long measurement, so only
a person breaks it. The lock of a process that no longer exists (shutdown, kill) does not
block and is removed. Release removes the file only when this owner and PID
still hold it, so a cleanup path cannot delete the render agent's lock.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

DEFAULT_LOCK = Path.home() / ".cache" / "clipforge" / "animation-f0" / "heavy-measure.lock"
STALE_SECONDS = 3 * 60 * 60
OWNER = "voice"
# Set by `scheduler.py --measure` for the command it runs: the pid that holds the lock for it.
HELD_ENV = "CLIPFORGE_HEAVY_MEASURE_HELD"


def _iso(epoch: float) -> str:
    # Millisecond precision matches JavaScript's toISOString(), which lock.mjs parses.
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def try_acquire(path: Path, owner: str = OWNER, pid: int | None = None, now: float | None = None) -> tuple[bool, dict | None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"owner": owner, "pid": os.getpid() if pid is None else pid, "startedAt": _iso(time.time() if now is None else now)}
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    except FileExistsError:
        return False, read_holder(path)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(record) + "\n")
    return True, record


def read_holder(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        # A half-written or foreign lock still blocks; it is dated by the file, so it is reported as stale in time.
        unknown = {"owner": "unknown", "unreadable": True}
        try:
            return {**unknown, "startedAt": _iso(path.stat().st_mtime)}
        except OSError:
            return unknown


def is_stale(holder: dict | None, now: float | None = None, stale_seconds: float = STALE_SECONDS) -> bool:
    if not holder or "startedAt" not in holder:
        return False
    try:
        started = datetime.fromisoformat(str(holder["startedAt"]).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return False
    return (time.time() if now is None else now) - started > stale_seconds


def held_by_caller(holder: dict | None) -> bool:
    """The measurement this process runs inside holds the lock: waiting for it would never end."""
    value = os.environ.get(HELD_ENV, "")
    return bool(holder) and value.isdigit() and holder.get("pid") == int(value)


def scheduler_rules():
    """The machine scheduler, for its rule about a lock whose owner is gone (one implementation: it reads
    the process times of Windows and reclaims one at a time)."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.append(here)             # last: nothing here is shadowed
    import scheduler
    return scheduler


def release(path: Path, owner: str = OWNER, pid: int | None = None) -> bool:
    holder = read_holder(path)
    if not holder or holder.get("owner") != owner or holder.get("pid") != (os.getpid() if pid is None else pid):
        return False
    path.unlink(missing_ok=True)
    return True


class InsideTurn(RuntimeError):
    """Asked for the lock from inside a turn of the machine while somebody else has it."""


def acquire(path: Path = DEFAULT_LOCK, owner: str = OWNER, poll_seconds: float = 30.0, timeout_seconds: float = float("inf"),
            sleep: Callable[[float], None] = time.sleep, log: Callable[[dict], None] = lambda event: None,
            now: Callable[[], float] = time.time) -> dict:
    """Wait until the lock is free and take it. Raises TimeoutError on timeout, and InsideTurn instead of waiting
    from inside a scheduler turn: who has the lock waits for the machine to be quiet, that is, for that turn."""
    deadline = now() + timeout_seconds
    reported_stale = False
    while True:
        acquired, holder = try_acquire(path, owner, now=now())
        if acquired:
            log({"event": "acquired", "holder": holder})
            return holder
        if held_by_caller(holder):              # release() leaves it: owner and pid are not ours
            log({"event": "covered", "holder": holder})
            return holder
        if holder and scheduler_rules().reclaim_lock(path, holder):
            log({"event": "reclaimed", "holder": holder})
            continue
        if scheduler_rules().holding_turn():
            raise InsideTurn(f"a trava de medição está com {(holder or {}).get('owner', '?')} (pid {(holder or {}).get('pid', '?')}) e "
                             "este processo já tem uma vez da máquina: os dois esperariam um pelo outro. Pegue a trava antes "
                             "da vez, ou rode por scheduler.py --measure -- <comando>")
        if is_stale(holder, now()) and not reported_stale:
            reported_stale = True
            log({"event": "stale", "holder": holder})
        else:
            log({"event": "waiting", "holder": holder})
        if now() >= deadline:
            raise TimeoutError(f"Measurement lock is busy: {holder}")
        sleep(poll_seconds)


class MeasurementLock:
    """Context manager: holds the lock for one measured chunk, releases on any exit."""

    def __init__(self, path: Path = DEFAULT_LOCK, owner: str = OWNER, log: Callable[[dict], None] = print, **options) -> None:
        self.path, self.owner, self.log, self.options = path, owner, log, options

    def __enter__(self) -> dict:
        return acquire(self.path, self.owner, log=self.log, **self.options)

    def __exit__(self, *_: object) -> None:
        released = release(self.path, self.owner)
        self.log({"event": "released" if released else "release-skipped"})
