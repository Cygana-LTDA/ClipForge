"""Log machine CPU load while voice measurements run (context for RTF).

Run in the CPU bench venv (psutil) in the background next to a measured
chain. Every --interval seconds it appends one JSON line with total CPU %,
available RAM and the five busiest processes, so RTF numbers can be read
against concurrent activity (other agents' builds, renders). Stop it with
Ctrl+C or by deleting the --stop-file.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--interval", type=float, default=10.0)
    parser.add_argument("--stop-file", type=Path, help="Stop when this file disappears")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    psutil.cpu_percent(None)
    processes = {}
    while args.stop_file is None or args.stop_file.exists():
        time.sleep(args.interval)
        total = psutil.cpu_percent(None)
        busy = []
        for process in psutil.process_iter(["pid", "name"]):
            try:
                tracked = processes.setdefault(process.pid, process)
                usage = tracked.cpu_percent(None)
            except psutil.Error:
                continue
            if usage > 0:
                busy.append((usage, process.info["name"], process.pid))
        busy.sort(reverse=True)
        record = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "cpuPercent": total,
                  "availableRamMiB": round(psutil.virtual_memory().available / 2**20),
                  "top": [{"name": name, "pid": pid, "cpuPercent": round(usage, 1)} for usage, name, pid in busy[:5]]}
        with args.output.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
