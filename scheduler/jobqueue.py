"""Common ticket queue of the ClipForge scripts: tickets, order, starvation guard, seats, re-entry and
the single-slot FIFO turn (`fifo_turn`). Moved out of whisper_lock.py in F1.5
(docs/index.html#agendador-regras) so the Whisper queue, the render queue and the machine scheduler
(scheduler.py) share one implementation; whisper_lock.py and render_lock.py are facades with their
old interface.

Queue rules (what must stay true):
- Exclusivity comes only from the OS lock on `<lock-dir>/active.lock`; ticket order only decides
  who may try to take it. A race or a stale view of the queue can change the order, never let
  two jobs run at once.
- Each caller writes a ticket in `<lock-dir>/queue/` and runs only when no live ticket is ahead
  of it and it owns the slot lock. The first lote used a bare msvcrt lock and one takes.py
  waited 46 min while later callers went first.
- Ticket name: `<enqueued_ns:020d>-<pid>-<priority>-<seniority_ns:020d>-<seq>.ticket`. The first
  two fields are the legacy name `<time_ns:020d>-<pid>.ticket`, so older copies of this script
  (other clones and worktrees of the same user share the render queue) still read the enqueue
  time from the prefix, keep their creation grace and order every ticket FIFO by name. Legacy
  tickets are read here as `long` with seniority = enqueue time.
- Order (`order_key`): (group, seniority, name). Group 0 holds the `short` tickets while short
  priority is on, group 1 everything else, so a waiting short job goes before waiting long ones
  when the slot frees; a running job is never preempted. Seniority is when the job first entered
  the queue: a build that takes the slot per stage re-enters with its first ticket's seniority
  and keeps its place among long jobs. Every waiter computes the same order from the file names,
  and every "who is ahead" edge, legacy name order included, strictly lowers this key (seniority
  <= enqueue time), so a mixed old/new queue has no wait cycle: no deadlock.
- Starvation guard: when a short job takes the slot while an older long ticket waits, it leaves
  a mark in `<lock-dir>/bypass/`; a long job taking the slot (or a short one with no older long
  job waiting) clears them. At MAX_SHORT_BYPASS marks (default 3, env
  CLIPFORGE_QUEUE_MAX_SHORT_BYPASS) short priority turns off and the queue is FIFO by seniority
  until a long job runs, so a long job is passed by at most that many short jobs in a row.
- A job that releases the slot between stages may keep a seat: a live ticket it does not wait
  on (render_lock.BuildTurns between two render stages). The seat holds its place, so younger
  long jobs wait as they did when the job kept the slot, while short jobs pass it and run in
  the gap. The next turn takes the seat over (`replaces`) after enqueuing its own ticket.
- A live ticket is one whose owner holds an OS byte-range lock on it (msvcrt on Windows, fcntl
  elsewhere). The OS drops that lock when the owner dies, so a crashed caller never blocks the
  queue: its ticket becomes lockable and is removed by the next waiter. A ticket younger than
  STALE_GRACE_S (by its enqueue prefix) is never removed, because its owner may not have locked
  it yet.
- The ticket stays until the command exits, so "ticket present and locked" means queued or
  running. Killing only a wrapper (not its child) frees the slot while the child keeps
  running; stop the whole process tree.
- The ticket body is the command line (for --status and the waiting messages). The lock sits at
  LOCK_OFFSET, past the text, because Windows byte-range locks are mandatory and would block
  reading it. The holder also writes `<lock-dir>/running.json` (display only: who runs, since
  when); legacy holders do not, so a busy slot without it is shown as held by an older script.
- Re-entry (IRISAC «O desconto das duas», 09/12/2026): a command wrapped by whisper_lock.py runs
  with $CLIPFORGE_WHISPER_LOCK_HELD=<the wrapper's ticket>, and a fifo_turn of the same queue that
  finds that ticket alive goes on inside the parent's turn (`held_turn`). The impasse that is still
  possible (a child of an older copy, or a parent holding the slot without exporting the variable)
  is named in the waiting message and in --status (`impasses`).

The machine scheduler (scheduler.py) reuses the ticket names, the stale rule, the locks and the
messages of this module; the C# client of the API (ClipForge.Api.Services.Scheduling) implements the
same file protocol and must stay in step with both.
"""
from __future__ import annotations

import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

LOCK_OFFSET = 1 << 30
STALE_GRACE_S = 5.0
SHORT, LONG = "short", "long"
MAX_SHORT_BYPASS = 3
REPORT_EVERY_S = 60.0                  # waiting message refresh when nothing in the queue changed
PRIORITY_PT = {SHORT: "curta", LONG: "longa"}

_TICKET_RE = re.compile(r"^(\d+)-(\d+)(?:-(short|long)-(\d+)-(\d+))?\.ticket$")
_seq = itertools.count()               # unique names for several turns of one process

if os.name == "nt":
    import msvcrt

    def _try_lock(fh) -> bool:
        fh.seek(LOCK_OFFSET)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False

    def _unlock(fh) -> None:
        fh.seek(LOCK_OFFSET)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _try_lock(fh) -> bool:
        try:
            fcntl.lockf(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB, 1, LOCK_OFFSET)
            return True
        except OSError:
            return False

    def _unlock(fh) -> None:
        fcntl.lockf(fh.fileno(), fcntl.LOCK_UN, 1, LOCK_OFFSET)


if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    class _Overlapped(ctypes.Structure):
        _fields_ = [("Internal", ctypes.c_size_t), ("InternalHigh", ctypes.c_size_t),
                    ("Offset", wintypes.DWORD), ("OffsetHigh", wintypes.DWORD), ("hEvent", wintypes.HANDLE)]

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.LockFileEx.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                                ctypes.POINTER(_Overlapped)]
    _k32.LockFileEx.restype = wintypes.BOOL
    _k32.UnlockFileEx.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                                  ctypes.POINTER(_Overlapped)]
    _k32.UnlockFileEx.restype = wintypes.BOOL
    _LOCKFILE_FAIL_IMMEDIATELY = 0x1

    def _overlapped() -> _Overlapped:
        ov = _Overlapped()
        ov.Offset, ov.OffsetHigh = LOCK_OFFSET & 0xFFFFFFFF, LOCK_OFFSET >> 32
        return ov

    def try_lock_shared(fh) -> bool:
        """Shared byte-range lock on the same byte the exclusive locks use (LockFileEx without
        LOCKFILE_EXCLUSIVE_LOCK). Several holders may share it; an exclusive msvcrt.locking (LockFile)
        of an older script fails while any shared holder exists, and a shared request fails while an
        exclusive holder exists. This is how machine jobs keep older copies of render_lock out of the
        render slot while several of them run at once (scheduler.py, «Ponte com cópias antigas»)."""
        import msvcrt as _m
        handle = wintypes.HANDLE(_m.get_osfhandle(fh.fileno()))
        return bool(_k32.LockFileEx(handle, _LOCKFILE_FAIL_IMMEDIATELY, 0, 1, 0, ctypes.byref(_overlapped())))

    def unlock_shared(fh) -> None:
        import msvcrt as _m
        handle = wintypes.HANDLE(_m.get_osfhandle(fh.fileno()))
        _k32.UnlockFileEx(handle, 0, 1, 0, ctypes.byref(_overlapped()))
else:
    def try_lock_shared(fh) -> bool:
        """POSIX counterpart of the Windows shared lock (fcntl read lock on the same byte)."""
        try:
            fcntl.lockf(fh.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB, 1, LOCK_OFFSET)
            return True
        except OSError:
            return False

    def unlock_shared(fh) -> None:
        fcntl.lockf(fh.fileno(), fcntl.LOCK_UN, 1, LOCK_OFFSET)


def write_json_atomic(path: Path, data: dict) -> bool:
    """Atomic replace; Windows refuses to replace a file a reader holds open for a moment. False when it never could."""
    tmp = None
    try:
        fd, name = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".", suffix=".tmp")
        tmp = Path(name)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        for _ in range(50):
            try:
                os.replace(tmp, path)
                return True
            except PermissionError:
                time.sleep(0.01)
        return False
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def max_short_bypass() -> int:
    try:
        return max(0, int(os.environ.get("CLIPFORGE_QUEUE_MAX_SHORT_BYPASS", MAX_SHORT_BYPASS)))
    except ValueError:
        return MAX_SHORT_BYPASS


@dataclass(frozen=True)
class Ticket:
    path: Path
    enqueued_ns: int
    pid: str
    priority: str
    seniority_ns: int
    legacy: bool

    @property
    def name(self) -> str:
        return self.path.name


def parse_ticket(path: Path) -> Ticket:
    m = _TICKET_RE.match(path.name)
    if not m:  # unknown name: ordered by its numeric prefix, as the old code does
        ns = _ticket_ns(path.name)
        return Ticket(path, ns, "?", LONG, ns, True)
    ns = int(m.group(1))
    if m.group(3) is None:
        return Ticket(path, ns, m.group(2), LONG, ns, True)
    return Ticket(path, ns, m.group(2), m.group(3), min(int(m.group(4)), ns), False)


def order_key(t: Ticket, shorts_first_now: bool) -> tuple:
    """Queue order (module docstring). It must stay a function of the ticket name and the shared
    bypass count only, so every waiter in every process computes the same order."""
    return (0 if shorts_first_now and t.priority == SHORT else 1, t.seniority_ns, t.name)


def _ticket_ns(name: str) -> int:
    try:
        return int(name.split("-", 1)[0])
    except ValueError:
        return 0


def _is_stale(path: Path, now_ns: int) -> bool:
    """True when nobody holds the ticket's lock and it is past the creation grace."""
    if (now_ns - _ticket_ns(path.name)) / 1e9 < STALE_GRACE_S:
        return False
    try:
        with open(path, "r+") as fh:
            if not _try_lock(fh):
                return False
            _unlock(fh)
            return True
    except OSError:  # vanished, or open/locked by its owner on Windows
        return False


def live_tickets(queue: Path, label: str = "whisper_lock") -> list[Ticket]:
    """Live tickets in name order, removing stale ones on the way."""
    now = time.time_ns()
    live = []
    for p in sorted(queue.glob("*.ticket")):
        if _is_stale(p, now):
            try:
                p.unlink()
                _say(f"[{label}] ticket abandonado removido: {p.name}")
                continue
            except OSError:
                pass
        live.append(parse_ticket(p))
    return live


def _bypass_dir(queue: Path) -> Path:
    return queue.parent / "bypass"


def bypass_count(queue: Path) -> int:
    d = _bypass_dir(queue)
    return len(list(d.glob("*.mark"))) if d.exists() else 0


def shorts_first(queue: Path) -> bool:
    return bypass_count(queue) < max_short_bypass()


def _note_acquired(queue: Path, me: Ticket, live: list[Ticket]) -> None:
    """Starvation guard bookkeeping. Only the slot holder writes marks, so updates never race."""
    try:
        d = _bypass_dir(queue)
        if me.priority == SHORT and any(t.priority == LONG and t.seniority_ns < me.seniority_ns
                                        for t in live if t.name != me.name):
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{me.path.stem}.mark").touch()
        elif d.exists():
            for p in d.glob("*.mark"):
                p.unlink(missing_ok=True)
    except OSError:  # bookkeeping only: a failure must not cost the caller its turn
        pass


def ahead_of(me: Ticket, live: list[Ticket], shorts_first_now: bool) -> list[Ticket]:
    mine = order_key(me, shorts_first_now)
    return sorted((t for t in live if t.name != me.name and order_key(t, shorts_first_now) < mine),
                  key=lambda t: order_key(t, shorts_first_now))


def live_ahead(queue: Path, mine: str, label: str = "whisper_lock") -> list[Path]:
    """Live tickets ahead of `mine` in queue order, removing stale ones on the way."""
    live = live_tickets(queue, label)
    me = next((t for t in live if t.name == mine), None) or parse_ticket(queue / mine)
    return [t.path for t in ahead_of(me, live, shorts_first(queue))]


def enqueue(queue: Path, command: str, label: str = "whisper_lock", priority: str = LONG,
            seniority_ns: int | None = None):
    if priority not in PRIORITY_PT:
        raise ValueError(f"unknown queue priority {priority!r}")
    queue.mkdir(parents=True, exist_ok=True)
    while True:
        now = time.time_ns()
        # Seniority is never newer than the enqueue time: the no-deadlock argument relies on it.
        sen = now if seniority_ns is None else min(seniority_ns, now)
        name = f"{now:020d}-{os.getpid()}-{priority}-{sen:020d}-{next(_seq)}.ticket"
        try:
            fh = open(queue / name, "x+", encoding="utf-8")
            break
        except FileExistsError:
            continue
    fh.write(command)
    fh.flush()
    if not _try_lock(fh):  # brand-new file: only fails if the OS has no byte-range locks
        fh.close()
        raise SystemExit(f"[{label}] não consegui travar o próprio ticket")
    return name, fh


def release(queue: Path, name: str, fh) -> None:
    try:
        _unlock(fh)
    finally:
        fh.close()
        # Windows refuses to delete a file another process has open, and every waiting job opens each ticket when it looks
        # at the queue. A ticket left behind blocks the next in line until it counts as abandoned (STALE_GRACE_S).
        for _ in range(50):
            try:
                (queue / name).unlink(missing_ok=True)
                return
            except OSError:
                time.sleep(0.01)


def _running_path(queue: Path) -> Path:
    return queue.parent / "running.json"


def _write_running(queue: Path, me: Ticket, command: str) -> None:
    """Display data only; failing to write it never costs the turn."""
    tmp = None
    try:
        fd, name = tempfile.mkstemp(dir=queue.parent, prefix=".running.", suffix=".tmp")
        tmp = Path(name)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"ticket": me.name, "description": command[:200], "priority": me.priority,
                       "startedNs": time.time_ns()}, f, ensure_ascii=False)
        # Windows refuses to replace a file that a reader has open; readers hold it for
        # microseconds, so a few retries are enough.
        for _ in range(20):
            try:
                os.replace(tmp, _running_path(queue))
                return
            except PermissionError:
                time.sleep(0.01)
    except OSError:
        pass
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def _clear_running(queue: Path, name: str) -> None:
    path = _running_path(queue)
    try:
        if json.loads(path.read_text(encoding="utf-8")).get("ticket") == name:
            path.unlink()
    except (OSError, ValueError, AttributeError):
        pass


def read_running(queue: Path) -> dict | None:
    try:
        data = json.loads(_running_path(queue).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) and data.get("ticket") else None
    except (OSError, ValueError):
        return None


LOG_ENV = "CLIPFORGE_QUEUE_LOG"


def _say(msg: str, stream=None) -> None:
    """Print a line that may carry another job's description: a character the stream cannot
    encode (a pipe on Windows is cp1252) must not crash the caller while it waits its turn.

    Where the queue progress goes (2026-12-09): Windows PowerShell 5.1 turns every stderr line of a
    native command into a red NativeCommandError, so the queue messages looked like failures. The
    default stays stderr because stdout is data for some callers (build.py's closing `tempos: ...`
    line is matched whole by the queue tests). $CLIPFORGE_QUEUE_LOG (or whisper_lock.py --log, which
    sets it for the wrapped command too) sends it to `stdout` or appends it to a file."""
    if stream is None:
        target = os.environ.get(LOG_ENV, "").strip()
        if target.lower() in ("stdout", "-"):
            stream = sys.stdout
        elif target:
            try:
                # opened per line: the messages are rare and the file stays readable meanwhile
                with open(target, "a", encoding="utf-8") as f:
                    f.write(msg + "\n")
                return
            except OSError:
                pass                      # an unwritable log must not stop the queue
        stream = stream or sys.stderr
    try:
        print(msg, file=stream, flush=True)
    except UnicodeEncodeError:
        enc = getattr(stream, "encoding", None) or "ascii"
        print(msg.encode(enc, "replace").decode(enc), file=stream, flush=True)


def _description(t: Ticket, limit: int = 120) -> str:
    try:
        text = " ".join(t.path.read_text(encoding="utf-8", errors="replace").split())
    except OSError:
        return "?"
    if not text:
        return "?"
    return text[:limit] + ("…" if len(text) > limit else "")


def _priority_label(t: Ticket) -> str:
    return "legado" if t.legacy else PRIORITY_PT[t.priority]


def _who(t: Ticket, running: dict | None, now_ns: int) -> str:
    if running and running.get("ticket") == t.name:
        since = (now_ns - int(running.get("startedNs") or now_ns)) / 1e9
        return f"{_description(t, 80)} (rodando há {since:.0f} s, {_priority_label(t)})"
    return f"{_description(t, 80)} (na fila há {(now_ns - t.enqueued_ns) / 1e9:.0f} s, {_priority_label(t)})"


def queue_view(me: Ticket, live: list[Ticket], running: dict | None, shorts_first_now: bool) -> list[Ticket]:
    """Tickets shown ahead of `me`: the running job first (it is ahead even when its key is not,
    because nobody is preempted), then the waiting tickets that go before me."""
    ahead = ahead_of(me, live, shorts_first_now)
    run_name = running.get("ticket") if running else None
    run = next((t for t in live if t.name == run_name and t.name != me.name), None)
    if run is None:
        return ahead
    return [run, *(t for t in ahead if t.name != run.name)]


HELD_ENV = "CLIPFORGE_WHISPER_LOCK_HELD"


def held_turn(queue: Path) -> Ticket | None:
    """The live ticket of this queue named by $CLIPFORGE_WHISPER_LOCK_HELD (set by main() for the
    wrapped command), or None. A name that is not a ticket of THIS folder, a ticket gone (its
    wrapper exited) or one whose owner died is ignored, and the caller queues as usual."""
    name = os.environ.get(HELD_ENV, "").strip()
    if not name or not _TICKET_RE.match(name):
        return None
    path = queue / name
    if not path.is_file() or _is_stale(path, time.time_ns()):
        return None
    return parse_ticket(path)


def _parent_pids() -> dict[int, int]:
    """{pid: parent pid} of the processes of the machine, {} when it cannot be read. Display only
    (the impasse hint): the queue never depends on it."""
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class Entry(ctypes.Structure):          # PROCESSENTRY32W
                _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                            ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                            ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                            ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                            ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
            k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
            k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            snap = k32.CreateToolhelp32Snapshot(0x2, 0)            # TH32CS_SNAPPROCESS
            if not snap or snap == wintypes.HANDLE(-1).value:
                return {}
            out = {}
            try:
                e = Entry()
                e.dwSize = ctypes.sizeof(Entry)
                ok = k32.Process32FirstW(snap, ctypes.byref(e))
                while ok:
                    out[int(e.th32ProcessID)] = int(e.th32ParentProcessID)
                    ok = k32.Process32NextW(snap, ctypes.byref(e))
            finally:
                k32.CloseHandle(snap)
            return out
        proc = Path("/proc")
        if proc.is_dir():
            out = {}
            for d in proc.iterdir():
                if d.name.isdigit():
                    try:
                        out[int(d.name)] = int((d / "stat").read_text().rsplit(")", 1)[1].split()[1])
                    except (OSError, IndexError, ValueError):
                        pass
            return out
        r = subprocess.run(["ps", "-A", "-o", "pid=", "-o", "ppid="], capture_output=True, text=True, timeout=5)
        return {int(a): int(b) for a, b in (line.split() for line in r.stdout.splitlines() if len(line.split()) == 2)}
    except Exception:
        return {}


def ancestors(pid: int, parents: dict[int, int], limit: int = 64) -> list[int]:
    """Parent, grandparent... of pid (a venv python.exe on Windows is a launcher with the real
    interpreter as its child, so a wrapped command is a grandchild of the wrapper or deeper)."""
    out, seen = [], {pid}
    while len(out) < limit:
        pid = parents.get(pid, 0)
        if pid <= 0 or pid in seen:
            break
        out.append(pid)
        seen.add(pid)
    return out


def _pid(t: Ticket) -> int | None:
    return int(t.pid) if t.pid.isdigit() else None


def impasses(ordered: list[Ticket], parents: dict[int, int]) -> list[tuple[int, int]]:
    """[(i, j)]: positions (0-based, in queue order with the running job first) where ticket i
    waits behind ticket j and j's process is an ancestor of i's. j only ends when its command
    ends, and the command (i) waits for j's slot: nobody moves until someone stops the tree."""
    out = []
    for i, t in enumerate(ordered):
        pt = _pid(t)
        if pt is None or i == 0:
            continue
        up = set(ancestors(pt, parents))
        for j in range(i):
            pj = _pid(ordered[j])
            if pj is not None and pj != pt and pj in up:
                out.append((i, j))
                break
    return out


IMPASSE_HINT = ("pare a árvore inteira e rode o comando de dentro sem o whisper_lock.py, ou atualize a cópia do "
                "script: o ingest.py entra na fila sozinho, e o whisper_lock.py passa a vaga ao comando filho")


def utf8_stdio() -> None:
    """A command line tool writes UTF-8 whatever the console or the pipe says: a Windows pipe is
    cp1252, so Git Bash and the agents read «posição» as mojibake. Call it before the first print."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):  # a detached or closed stream keeps its encoding
                pass


def status(queue: Path, label: str | None = None) -> int:
    utf8_stdio()
    tickets = [parse_ticket(p) for p in sorted(queue.glob("*.ticket"))] if queue.exists() else []
    if label:
        print(f"fila {label}: {queue}")
    if not tickets:
        print("fila vazia")
        return 0
    marks, cap = bypass_count(queue), max_short_bypass()
    first = marks < cap
    print(f"ordem: {'curtas primeiro' if first else 'chegada (limite de curtas em sequência atingido)'}; "
          f"curtas que passaram à frente de longas em sequência: {marks} de {cap}")
    now = time.time_ns()
    running = read_running(queue)
    run_name = running.get("ticket") if running else None
    ordered = sorted(tickets, key=lambda t: (t.name != run_name, order_key(t, first)))
    stale = {t.name for t in ordered if _is_stale(t.path, now)}
    for i, t in enumerate(ordered):
        if t.name in stale:
            state = "abandonado"
        elif t.name == run_name:
            state = "rodando"
        else:
            state = "na fila"
        age = (now - t.enqueued_ns) / 1e9
        # a build re-entering between stages: show how long ago it first entered the queue
        extra = f"  (build na fila desde {(now - t.seniority_ns) / 1e9:.0f} s)" if t.seniority_ns < t.enqueued_ns else ""
        _say(f"{i + 1}. {state:10s} {_priority_label(t):6s} {age:7.0f} s  pid {t.pid}  {_description(t, 160)}{extra}",
             sys.stdout)
    if run_name is None and any(t.legacy for t in tickets):
        print("(sem running.json: quem roda pode ser um processo com a versão anterior do script)")
    live = [i for i, t in enumerate(ordered) if t.name not in stale]
    if len(live) > 1:
        for a, b in impasses([ordered[i] for i in live], _parent_pids()):
            _say(f"impasse: a posição {live[a] + 1} é filha da posição {live[b] + 1}, que só termina quando ela "
                 f"terminar; {IMPASSE_HINT}", sys.stdout)
    return 0


@dataclass
class Turn:
    """What fifo_turn yields: its ticket and the measured times (run_s is set on exit)."""
    ticket: str
    priority: str
    seniority_ns: int
    wait_s: float = 0.0
    run_s: float | None = None
    held: bool = False                  # True: ran inside the parent's turn ($CLIPFORGE_WHISPER_LOCK_HELD)
    # gives the queue to the next one while the block goes on (any thread, once); None inside the parent's turn
    let_go: Callable[[], None] | None = None


class Left(Exception):
    """The caller of fifo_turn no longer needs its turn: it left the queue while it waited."""


@contextmanager
def fifo_turn(queue: Path, command: str, poll: float = 2.0, label: str = "whisper_lock",
              priority: str = LONG, seniority_ns: int | None = None, report_every: float = REPORT_EVERY_S,
              replaces: tuple | None = None, leave: Callable[[], bool] | None = None):
    """Keep the ticket locked throughout the caller's work, even when it raises.

    `priority` is SHORT for jobs of a few minutes at most (range previews), LONG otherwise; the
    default keeps the historical FIFO. `seniority_ns` (an earlier Turn.seniority_ns) re-enters
    the queue with that turn's place, for a job that releases the slot between its stages.
    `replaces` is a (name, fh) seat from enqueue() that this turn takes over: it is released
    only once the new ticket is in the queue, so the job never leaves the queue in between.
    `leave` is asked at each look while the job waits: True takes it out of the queue, with Left.
    Yields a Turn with the queue wait; its run time is filled when the block exits.

    Inside a command wrapped by whisper_lock.py (its live ticket of this queue in
    $CLIPFORGE_WHISPER_LOCK_HELD), the parent already holds the slot: the block runs at once, with
    no ticket of its own, and the Turn says `held` (module docstring, «Re-entry»)."""
    held = held_turn(queue)
    if held is not None:
        if replaces is not None:
            release(queue, *replaces)
        turn = Turn(held.name, held.priority, held.seniority_ns, held=True)
        _say(f"[{label}] vez do comando pai (ticket {held.name}): segue sem pedir outra vaga")
        ran = time.monotonic()
        try:
            yield turn
        finally:
            turn.run_s = time.monotonic() - ran
        return
    try:
        name, fh = enqueue(queue, command, label, priority, seniority_ns)
    finally:
        if replaces is not None:
            release(queue, *replaces)
    me = parse_ticket(queue / name)
    turn = Turn(name, priority, me.seniority_ns)
    guard, gone = threading.Lock(), False

    def drop(active=None) -> None:
        nonlocal gone
        with guard:
            if gone:
                return
            gone = True
            # Out of the queue before the slot is free: who takes the slot next counts the long jobs still in the queue
            # (_note_acquired), and this one, already done, would shorten the starvation guard by one.
            try:
                release(queue, name, fh)
            finally:
                if active is not None:
                    _clear_running(queue, name)
                    _unlock(active)

    try:
        with (queue.parent / "active.lock").open("a+b") as active:
            started = time.monotonic()
            last_view, last_print = None, 0.0
            while True:
                # Ticket order provides fairness. The OS lock guarantees exclusivity even if a
                # process was paused before publishing its ticket, the clock moved backward or
                # an older copy of this script orders the queue differently.
                live = live_tickets(queue, label)
                first = shorts_first(queue)
                if not ahead_of(me, live, first) and _try_lock(active):
                    break
                if leave is not None and leave():
                    raise Left
                running = read_running(queue)
                ahead = queue_view(me, live, running, first)
                waited = time.monotonic() - started
                # Print when the position or the jobs ahead change, else every report_every
                # seconds, so a long wait stays visible without flooding the log.
                view = tuple(t.name for t in ahead)
                if view != last_view or waited - last_print >= report_every:
                    now = time.time_ns()
                    who = "; ".join(_who(t, running, now) for t in ahead) if ahead else \
                        "vaga ocupada por um processo sem registro (versão anterior do script)"
                    _say(f"[{label}] na fila: posição {len(ahead) + 1} de {max(len(live), len(ahead) + 1)} "
                         f"({PRIORITY_PT[priority]}, esperando há {waited:.0f} s). À frente: {who}")
                    if view != last_view:
                        up = set(ancestors(os.getpid(), _parent_pids()))
                        stuck = [t for t in ahead if _pid(t) in up]
                        if stuck:
                            _say(f"[{label}] impasse: quem está à frente (pid {stuck[0].pid}) é um processo pai "
                                 f"deste e só solta a vaga quando ele terminar; {IMPASSE_HINT}")
                    last_view, last_print = view, waited
                time.sleep(poll)
            try:
                turn.wait_s = time.monotonic() - started
                _note_acquired(queue, me, live_tickets(queue, label))      # again: `live` is from before the slot was free
                _write_running(queue, me, command)
                _say(f"[{label}] vez obtida após {turn.wait_s:.0f} s de fila: {_description(me, 80)}")
                ran = time.monotonic()
                turn.let_go = lambda: drop(active)
                try:
                    yield turn
                finally:
                    turn.run_s = time.monotonic() - ran
                    if not gone:
                        _say(f"[{label}] vez liberada após {turn.run_s:.0f} s de execução")
            finally:
                drop(active)
    finally:
        drop()


