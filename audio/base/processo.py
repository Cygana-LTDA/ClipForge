"""Rodar o FFmpeg podendo parar no meio. Quem troca a trilha de um vídeo pronto cancela pelo aplicativo, e o programa tem de morrer antes de o
arquivo pela metade ser apagado. Serve também a quem só mede."""
from __future__ import annotations

import json
import signal
import subprocess
from pathlib import Path


class Cancelled(Exception):
    pass


def run(cmd: list[str], binary: bool = False) -> subprocess.CompletedProcess:
    """Runs a program and gives back what it said. It keeps a handle on the child so a cancellation kills FFmpeg before the
    partial output is removed (otherwise FFmpeg could keep the file open/locked on Windows)."""
    child = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = child.communicate()
    except BaseException:
        child.kill(); child.wait()
        raise
    rc = child.returncode
    if not binary:
        out = out.decode("utf-8", "replace")
    err = err.decode("utf-8", "replace")
    if rc != 0:
        raise RuntimeError(f"command failed ({rc}): {' '.join(cmd[:6])} ...\n{err[-2000:]}")
    return subprocess.CompletedProcess(cmd, rc, out, err)


def _raise_cancel(signum, frame):
    raise Cancelled(f"signal {signum}")


def install_signal_handlers() -> None:
    for name in ("SIGTERM", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), _raise_cancel)


def probe_duration(path: Path) -> float:
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)])
    d = float(json.loads(r.stdout)["format"]["duration"])
    if not (0 < d < 24 * 3600):
        raise RuntimeError(f"ffprobe returned an implausible duration for {path}: {d}")
    return d


def log(*a) -> None:
    print(*a, flush=True)
