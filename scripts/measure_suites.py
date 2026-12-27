#!/usr/bin/env python3
"""Fase G: measure every test suite, one after the other, and write the table.

usage:
  python scripts/measure_suites.py --plano            what would run, nothing is started
  python scripts/measure_suites.py                    every suite not measured yet
  python scripts/measure_suites.py core api           only these
  python scripts/measure_suites.py --refazer core     measure again

Each suite runs as `scheduler.py --measure --hold-s 900 -- run_tests.py --measure <suite>`, so it waits for an empty
queue by itself, without holding it, and nothing of the queue starts beside it. Run it only when the machine is idle: other
programs are not held back and end up in the numbers (the table shows the CPU and RAM already in use).

The folder (default artifacts/test-runs/fase-g) gets one subfolder per suite (log, per-test times,
peaks) and `medicoes.md`, rewritten after each suite, so an interrupted run keeps what it measured and
the next one goes on from there.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from testrunner import common  # noqa: E402
import jobqueue as jq  # noqa: E402
import suite_map  # noqa: E402

ROOT = common.ROOT
SCHEDULER = ROOT / "scheduler" / "scheduler.py"
DEFAULT_OUT = ROOT / "artifacts" / "test-runs" / "fase-g"
MACHINE_FILE = "maquina.json"       # written only when a suite ran to its end: what marks it as measured


def command(python: str, suite: str, folder: Path, ram_mib: int | None) -> list[str]:
    cmd = [python, str(SCHEDULER), "--measure", "--hold-s", "900", "--", python, str(ROOT / "scripts" / "run_tests.py"), "--measure",
           "--report", str(folder)]
    if ram_mib is not None:
        cmd += ["--ram-mib", str(ram_mib)]
    return cmd + [suite]


def execute(cmd: list[str], log: Path) -> tuple[int, dict | None]:
    """Run one measurement, echoing and keeping its output. (exit code, the peaks line of the scheduler)."""
    row = None
    with log.open("w", encoding="utf-8") as out:
        proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"})
        try:
            for line in proc.stdout:
                print(line, end="", flush=True)
                out.write(line)
                if line.startswith('{"ramMiB"'):
                    row = json.loads(line)
        finally:
            if proc.poll() is None:
                proc.wait()
    return proc.wait(), row


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def table(out: Path, suites: list[str]) -> str:
    """medicoes.md, from the files of each suite folder."""
    lines = [f"# Medição das suítes (fase G) — {datetime.now():%d/%m/%Y %H:%M}", "",
             "Memória em MiB. «Comprometida» é o que o teto do rodador limita; «RAM», «CPU» e «VRAM» são a linha da",
             "tabela do agendador; «antes» é o que já estava em uso quando a medição começou.", "",
             "| Suíte | Saída | Relógio (s) | Testes | Comprometida | Residente | Processos juntos / total | "
             "RAM | CPU % | VRAM | CPU antes % |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    details = []
    for suite in suites:
        folder = out / suite
        machine, summary = _read(folder / MACHINE_FILE), _read(folder / f"{suite}.json")
        if machine is None:
            lines.append(f"| `{suite}` | não medida | | | | | | | | | |")
            continue
        s = summary or {}
        cells = [f"`{suite}`", machine.get("exitCode"), s.get("seconds", machine.get("seconds")), s.get("tests"),
                 s.get("peakCommitMiB"), s.get("peakWorkingSetMiB"),
                 None if not s else f"{s.get('peakProcesses')} / {s.get('totalProcesses')}", machine.get("ramMiB"),
                 machine.get("cpuPercent"), machine.get("vramMiB"), machine.get("baselineCpuPercent")]
        lines.append("| " + " | ".join("—" if c is None else str(c) for c in cells) + " |")
        if s.get("slowest"):
            total = s.get("testSeconds") or 0
            details += ["", f"## {suite}: {len(s['slowest'])} testes mais lentos (de {total} s somados)", "",
                        "| s | teste |", "|---|---|"]
            details += [f"| {t['seconds']:.2f} | `{t['test'].replace('|', '/')}` |" for t in s["slowest"]]
        if s.get("processesByImage"):
            details += ["", "Processos: " + ", ".join(f"{n} ×{c}" for n, c in s["processesByImage"].items())]
    return "\n".join(lines + details) + "\n"


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Mede todas as suítes em sequência (fase G) e grava a tabela.")
    ap.add_argument("suites", nargs="*", metavar="SUITE", help=f"só estas (padrão: {', '.join(suite_map.SUITES)})")
    ap.add_argument("--saida", type=Path, default=DEFAULT_OUT, help="pasta dos resultados (retoma o que já mediu)")
    ap.add_argument("--refazer", action="store_true", help="mede de novo as suítes pedidas, já medidas ou não")
    ap.add_argument("--plano", action="store_true", help="mostra os comandos e não roda nada")
    ap.add_argument("--ram-mib", type=int, metavar="MIB", help="teto de memória passado ao rodador")
    return ap


def main(argv: list[str] | None = None) -> int:
    jq.utf8_stdio()
    options = parser().parse_args(argv)
    unknown = [s for s in options.suites if s not in suite_map.SUITES]
    if unknown:
        print(f"suíte desconhecida: {', '.join(unknown)}")
        return 2
    out = options.saida.resolve()
    chosen = options.suites or list(suite_map.SUITES)
    todo = [s for s in chosen if options.refazer or not (out / s / MACHINE_FILE).is_file()]
    python = common.find_python()
    if options.plano:
        for suite in chosen:
            print(subprocess.list2cmdline(command(python, suite, out / suite, options.ram_mib))
                  if suite in todo else f"{suite}: já medida em {out / suite}")
        return 0
    failed = []
    for index, suite in enumerate(todo, 1):
        folder = out / suite
        folder.mkdir(parents=True, exist_ok=True)
        (folder / MACHINE_FILE).unlink(missing_ok=True)
        (folder / f"{suite}.json").unlink(missing_ok=True)
        print(f"[fase G] {index}/{len(todo)}: {suite}", flush=True)
        code, row = execute(command(python, suite, folder, options.ram_mib), folder / "saida.log")
        if code == 130:
            print("[fase G] interrompido")
            return 130
        if row is not None:             # no peaks line: the measurement itself did not happen
            (folder / MACHINE_FILE).write_text(json.dumps(row, indent=2), encoding="utf-8")
        if code or row is None:
            failed.append(suite)
        out.mkdir(parents=True, exist_ok=True)
        (out / "medicoes.md").write_text(table(out, list(suite_map.SUITES)), encoding="utf-8")
    print(f"[fase G] {'falharam: ' + ', '.join(failed) if failed else 'fim'}; tabela em {out / 'medicoes.md'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
