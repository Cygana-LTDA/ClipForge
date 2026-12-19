"""Run one command and record its process-tree peak RSS without overlapping heavy jobs."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import psutil


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command and args.command[0] == "--" else args.command
    if not command:
        raise ValueError("A command is required after --")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    stdout_path = args.output.with_suffix(".stdout.log")
    stderr_path = args.output.with_suffix(".stderr.log")
    started = time.perf_counter()
    with stdout_path.open("w", encoding="utf-8") as stdout, stderr_path.open("w", encoding="utf-8") as stderr:
        process = subprocess.Popen(command, stdout=stdout, stderr=stderr, text=True)
        root = psutil.Process(process.pid)
        peak = 0
        while process.poll() is None:
            try:
                processes = [root, *root.children(recursive=True)]
                peak = max(peak, sum(item.memory_info().rss for item in processes if item.is_running()))
            except psutil.Error:
                pass
            time.sleep(0.05)
        exit_code = process.wait()
    report = {"command": command, "exitCode": exit_code, "wallSeconds": round(time.perf_counter() - started, 3), "peakProcessTreeRssMiB": round(peak / 1024 / 1024, 2), "stdout": str(stdout_path.resolve()), "stderr": str(stderr_path.resolve())}
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
