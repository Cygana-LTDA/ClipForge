"""Run a command while holding the machine-wide Whisper queue: at most one transcription at a time.

Why: in a batch (one agent per video, all in parallel) several Whisper `medium` runs at once
saturate the CPU, while one video at a time takes a whole day. The approved batch method
(lote "Originais", 2026-12-01) is "parallel videos, one transcription at a time". Everything
that loads Whisper (adlib.transcribe) goes through this wrapper:

  speakers.py, takes.py, review.py (unless --no-transcribe) and build.py when --stages
  includes `words` (or is omitted) without --no-whisper. Run build in two calls: `--stages words`
  through the queue, the remaining stages outside it.

usage (from the repository root):
  .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/whisper_lock.py -- \
      .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/speakers.py RAW --work DIR ...
  .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/whisper_lock.py --status

Queue rules (what must stay true):
- FIFO: each caller writes a ticket `<time_ns>-<pid>.ticket` in `<lock-dir>/queue/` and runs
  only when no older live ticket exists and it owns the slot lock. The first lote used a bare msvcrt lock and one
  takes.py waited 46 min while later callers went first.
- A live ticket is one whose owner holds an OS byte-range lock on it (msvcrt on Windows, fcntl
  elsewhere). The OS drops that lock when the owner dies, so a crashed caller never blocks the
  queue: its ticket becomes lockable and is removed by the next waiter. A ticket younger than
  STALE_GRACE_S is never removed, because its owner may not have locked it yet.
- The ticket stays until the command exits, so "ticket present and locked" means queued or
  running. Killing only this wrapper (not its child) frees the slot while the child keeps
  running; stop the whole process tree.
- The ticket body is the command line (for --status). The lock sits at LOCK_OFFSET, past the
  text, because Windows byte-range locks are mandatory and would block reading it.

Lock dir: --lock-dir, else $CLIPFORGE_WHISPER_LOCK_DIR, else `artifacts/vertical-ad/_whisper-lock`
in the repository (git-ignored). Every caller on the machine must use the same directory.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DEFAULT_DIR = REPO / "artifacts" / "vertical-ad" / "_whisper-lock"
LOCK_OFFSET = 1 << 30
STALE_GRACE_S = 5.0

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


def lock_dir(arg: str | None) -> Path:
    return Path(arg or os.environ.get("CLIPFORGE_WHISPER_LOCK_DIR") or DEFAULT_DIR)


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


def live_ahead(queue: Path, mine: str, label: str = "whisper_lock") -> list[Path]:
    """Older live tickets than `mine`, removing stale ones on the way."""
    now = time.time_ns()
    ahead = []
    for p in sorted(queue.glob("*.ticket")):
        if p.name >= mine:
            break
        if _is_stale(p, now):
            try:
                p.unlink()
                print(f"[{label}] ticket abandonado removido: {p.name}", file=sys.stderr, flush=True)
                continue
            except OSError:
                pass
        ahead.append(p)
    return ahead


def enqueue(queue: Path, command: str, label: str = "whisper_lock"):
    queue.mkdir(parents=True, exist_ok=True)
    name = f"{time.time_ns():020d}-{os.getpid()}.ticket"
    fh = open(queue / name, "w+", encoding="utf-8")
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
        try:
            (queue / name).unlink()
        except OSError:
            pass


def status(queue: Path) -> int:
    tickets = sorted(queue.glob("*.ticket")) if queue.exists() else []
    if not tickets:
        print("fila vazia")
        return 0
    now = time.time_ns()
    for i, p in enumerate(tickets):
        try:
            cmd = p.read_text(encoding="utf-8", errors="replace")[:160]
        except OSError:
            cmd = "?"
        age = (now - _ticket_ns(p.name)) / 1e9
        state = "abandonado" if _is_stale(p, now) else ("rodando" if i == 0 else "na fila")
        print(f"{i + 1}. {state:10s} {age:7.0f} s  pid {p.stem.split('-', 1)[-1]}  {cmd}")
    return 0


@contextmanager
def fifo_turn(queue: Path, command: str, poll: float = 2.0, label: str = "whisper_lock"):
    """Keep the ticket locked throughout the caller's work, even when it raises."""
    name, fh = enqueue(queue, command, label)
    try:
        with (queue.parent / "active.lock").open("a+b") as active:
            started = time.monotonic()
            announced = False
            # Ticket order provides fairness. The OS lock guarantees exclusivity even if a
            # process was paused before publishing its ticket or the clock moved backward.
            while live_ahead(queue, name, label) or not _try_lock(active):
                if not announced:
                    print(f"[{label}] fila ocupada; aguardando...", file=sys.stderr, flush=True)
                    announced = True
                time.sleep(poll)
            try:
                if announced:
                    print(f"[{label}] vez obtida após {time.monotonic() - started:.0f} s", file=sys.stderr, flush=True)
                yield
            finally:
                _unlock(active)
    finally:
        release(queue, name, fh)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lock-dir", help="shared lock folder (default: artifacts/vertical-ad/_whisper-lock)")
    ap.add_argument("--poll", type=float, default=2.0, help="seconds between queue checks")
    ap.add_argument("--status", action="store_true", help="list the queue and exit")
    ap.add_argument("command", nargs=argparse.REMAINDER, help="-- command [args...]")
    args = ap.parse_args(argv)
    queue = lock_dir(args.lock_dir) / "queue"
    if args.status:
        return status(queue)

    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not cmd:
        ap.error("informe o comando depois de --")
    # CreateProcess does not resolve a relative path written with "/" (.venv/Scripts/python.exe).
    cmd[0] = str(Path(cmd[0]).resolve()) if Path(cmd[0]).exists() else (shutil.which(cmd[0]) or cmd[0])

    try:
        with fifo_turn(queue, subprocess.list2cmdline(cmd), args.poll):
            return subprocess.call(cmd)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
