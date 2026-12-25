"""How long the jobs of a period waited for the machine: always the same table, to compare one day with another.

    python scripts/queue_waits.py 2026-12-24T12:38 2026-12-24T20:38     # from, to (local time; without "to", until now)

Reads the history of the machine scheduler (docs/index.html#agendador-regras) and changes nothing. A job belongs to the
period in which it started, and one that ran inside the turn of another did not wait and is left out.
"""
from __future__ import annotations

import datetime
import json
import os
import statistics
import sys
from pathlib import Path

SHORT_S = 60                             # up to here a job of a script counts as short, and a wait as nothing to explain


def read(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:               # a line cut by a power loss or by a process that was killed
            continue
    return rows


def table(rows: list[dict], start: float, end: float) -> list[str]:
    ran = {row["ticket"]: row.get("durationS") or 0 for row in rows if row.get("event") == "end"}
    jobs = [row for row in rows if row.get("event") == "start" and start <= row["t"] / 1e9 < end and not row.get("held")]
    seconds = {id(job): ran.get(job["ticket"], 0) for job in jobs}
    hours = (end - start) / 3600
    script = [job for job in jobs if job["source"] == "python"]
    lines = [f"{len(jobs)} trabalhos em {hours:.1f} h; {sum(seconds.values()) / 3600 / hours:.2f} rodando ao mesmo tempo, em média"]
    for name, chosen in (("todos", jobs), (f"curtos (até {SHORT_S} s)", [job for job in script if 0 < seconds[id(job)] <= SHORT_S]),
                         ("mais longos", [job for job in script if seconds[id(job)] > SHORT_S]),
                         ("pedidos na tela", [job for job in jobs if job["source"] == "api"])):
        waits = sorted(job["waitS"] for job in chosen)
        if waits:
            lines.append(f"  {name:20s} {len(waits):4d}   média {statistics.mean(waits):5.0f} s   mediana {statistics.median(waits):5.0f} s   "
                         f"9 em 10 até {waits[int(.9 * (len(waits) - 1))]:5.0f} s   pior {waits[-1]:5.0f} s")
    # The whole reason: «CPU: ... (medidos: 41%)» is not a wait for a measurement, and has the first letters of one.
    late = [job.get("waitReasons") or [] for job in jobs if job["waitS"] > SHORT_S]
    count = {name: sum(any(text in reason for reason in reasons) for reasons in late)
             for name, text in (("memória", "RAM:"), ("CPU", "CPU:"), ("medição", "medição pesada em curso"))}
    lines.append(f"  esperaram mais de {SHORT_S} s: {len(late)}; entre os motivos, " + ", ".join(f"{name} em {n}" for name, n in count.items()))
    return lines


def main(arguments: list[str]) -> int:
    if len(arguments) not in (1, 2) or arguments[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if arguments and arguments[0] in ("-h", "--help") else 2
    start = datetime.datetime.fromisoformat(arguments[0]).timestamp()
    end = datetime.datetime.fromisoformat(arguments[1]).timestamp() if len(arguments) == 2 else datetime.datetime.now().timestamp()
    if end <= start:
        print("o fim do período vem antes do começo", file=sys.stderr)
        return 2
    folder = os.environ.get("CLIPFORGE_SCHEDULER_DIR") or Path(os.environ["LOCALAPPDATA"], "ClipForge", "scheduler")
    print("\n".join(table(read(Path(folder, "history.jsonl")), start, end)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
