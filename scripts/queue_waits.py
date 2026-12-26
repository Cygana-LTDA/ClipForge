"""How long the jobs of a period waited for the machine: always the same table, to compare one day with another.

    python scripts/queue_waits.py 2026-12-24T12:38 2026-12-24T20:38     # from, to (local time; without "to", until now)

Reads the history of the machine scheduler (docs/index.html#agendador-regras) and changes nothing. A job belongs to the
period in which it started, and one that ran inside the turn of another did not wait and is left out.

After the waits come the minutes lost to each reason and, per kind of job, the memory it declared and the memory it took. Older
lines, and those of older copies of the scripts, have neither: the table says how many it left out.
"""
from __future__ import annotations

import datetime
import json
import os
import statistics
import sys
from pathlib import Path

REASONS = {"queue": "atrás de outro na fila", "cpu-slot": "vaga de CPU", "gpu-slot": "vaga da placa", "cpu": "CPU", "ram": "memória",
           "vram": "memória de vídeo", "measurement": "medição pesada", "old-copy": "cópia antiga do script",
           "whole-machine": "trabalho com a máquina inteira", "other": "outro"}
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
    return lines + reasons(jobs) + memory(jobs, {row["ticket"]: row for row in rows if row.get("event") == "end"})


def reasons(jobs: list[dict]) -> list[str]:
    """Minutes per kind of reason (scheduler.wait_key). Who lacked two things at once is a line of its own: they add up."""
    total: dict[str, float] = {}
    for job in jobs:
        for key, seconds in (job.get("waitSecondsBy") or {}).items():
            total[key] = total.get(key, 0) + seconds
    unknown = sum(job["waitS"] >= 1 and not job.get("waitSecondsBy") for job in jobs)
    lines = [f"  minutos de espera por motivo ({sum(total.values()) / 60:.0f} no total)" + (f"; {unknown} trabalhos sem esse registro" if unknown else "")]
    return lines + [f"    {' e '.join(REASONS.get(one, one) for one in key.split('+')):40s} {seconds / 60:7.1f} min"
                    for key, seconds in sorted(total.items(), key=lambda item: -item[1])]


def memory(jobs: list[dict], ends: dict[str, dict]) -> list[str]:
    """What each kind of job declared and took. A test suite is told by its first word, as in the table of resources."""
    kinds: dict[str, list[tuple[float, float]]] = {}
    for job in jobs:
        end = ends.get(job["ticket"], {})
        if end.get("peakRamMiB"):
            name = " ".join([job["kind"], *str(job.get("stage") or "").split()[:1]])
            kinds.setdefault(name, []).append((end.get("reservedRamMiB") or 0, end["peakRamMiB"]))
    measured = sum(map(len, kinds.values()))
    lines = [f"  memória: {measured} de {len(jobs)} trabalhos medidos (MiB; pediu e usou são o valor do meio)"]
    for name, pairs in sorted(kinds.items(), key=lambda item: -len(item[1])):
        # without a number declared, the job took the whole machine: there is nothing to go over
        asked, above = [a for a, _ in pairs if a], sum(used > a > 0 for a, used in pairs)
        lines.append(f"    {name[:40]:40s} {len(pairs):4d}   pediu {statistics.median(asked) if asked else 0:6.0f}   "
                     f"usou {statistics.median(used for _, used in pairs):6.0f}   maior {max(used for _, used in pairs):6.0f}   "
                     f"passaram do pedido {above}")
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
