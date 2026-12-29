"""What a run says at the end: how it ended, what did not run, and the files of --measure."""
from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import suite_map
from suite_map import Step
from testrunner import common, execution, rendering

SLOWEST = 20


def test_times(report: Path) -> list[tuple[str, float]]:
    """[(test, seconds)] of a junit XML (pytest, node) or a TRX (dotnet)."""
    root = ET.parse(report).getroot()
    if root.tag.endswith("TestRun"):
        out = []
        for result in root.iter():
            if result.tag.endswith("UnitTestResult") and result.get("duration"):
                hours, minutes, seconds = result.get("duration").split(":")
                out.append((result.get("testName", "?"), int(hours) * 3600 + int(minutes) * 60 + float(seconds)))
        return out
    out = []
    for case in root.iter("testcase"):
        name = f"{case.get('classname', '')}::{case.get('name', '?')}".strip(":")
        out.append((name, float(case.get("time") or 0)))
    return out


def ran_tests(report: Path) -> int:
    """How many tests of a TRX ran, without the skipped ones; no file means none."""
    try:
        return sum(1 for item in ET.parse(report).getroot().iter()
                   if item.tag.endswith("UnitTestResult") and item.get("outcome") != "NotExecuted")
    except (OSError, ET.ParseError):
        return 0


def focused_count(step: Step, times: Path) -> tuple[int, int] | None:
    """(tests that ran, tests that skipped themselves) of a focused run of pytest or node, by the lines that the
    plugin and the reporter write; None when there is no file. node calls a file where no test was chosen a test that
    passed, with the name of the file."""
    try:
        lines = times.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    ran = skipped = 0
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if step.kind == "node":
            path = event.get("path") or []
            if len(path) == 1 and Path(path[0]).name == Path(event.get("file") or "").name:
                continue
        elif "ended" not in event:
            continue
        ran, skipped = ran + (not event.get("skipped")), skipped + bool(event.get("skipped"))
    return ran, skipped


def slowest_table(times: list[tuple[str, float]], limit: int = SLOWEST) -> str:
    total = sum(t for _, t in times)
    top = sorted(times, key=lambda item: item[1], reverse=True)[:limit]
    share = 100 * sum(t for _, t in top) / total if total else 0
    lines = [f"{len(times)} teste(s), {total:.1f} s somados; os {len(top)} mais lentos são {share:.0f}% do tempo:"]
    lines += [f"  {i:2d}. {seconds:8.2f} s  {name}" for i, (name, seconds) in enumerate(top, 1)]
    return "\n".join(lines)


def write_measure(directory: Path, suite: str, seconds: float, code: int, peaks: execution.Peaks, reports: list[Path]) -> None:
    times: list[tuple[str, float]] = []
    for report in reports:
        try:
            times += test_times(report)
        except (OSError, ET.ParseError, ValueError) as error:
            common.say(f"sem tempos por teste em {report.name}: {error}")
    images = {name: len(pids) for name, pids in sorted(peaks.images.items())}
    cpu_percent = 100 * peaks.cpu_seconds / seconds / (os.cpu_count() or 1) if seconds else 0
    summary = {"suite": suite, "exitCode": code, "seconds": round(seconds, 1), "treeCpuPercent": round(cpu_percent, 1),
               "peakCommitMiB": round(peaks.commit_mib), "peakWorkingSetMiB": round(peaks.working_set_mib), "peakPrivateMiB": round(peaks.private_mib),
               "peakProcesses": peaks.processes, "totalProcesses": peaks.total_processes, "processesByImage": images,
               "slowest": [{"test": n, "seconds": round(s, 3)} for n, s in
                           sorted(times, key=lambda item: item[1], reverse=True)[:SLOWEST]],
               "tests": len(times), "testSeconds": round(sum(s for _, s in times), 1)}
    (directory / f"{suite}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    common.say(f"medição de {suite}: {seconds:.0f} s de relógio, pico de {peaks.commit_mib:.0f} MiB comprometidos "
               f"({peaks.working_set_mib:.0f} MiB residentes, {peaks.private_mib:.0f} sem o que dividem), {cpu_percent:.0f}% da CPU em média, {peaks.processes} processo(s) juntos, "
               f"{peaks.total_processes} no total: {', '.join(f'{n} ×{c}' for n, c in images.items()) or '-'}")
    if times:
        print(slowest_table(times), flush=True)
    common.say(f"arquivos da medição em {directory}")


def how_it_ended(code: int) -> str:
    """Of a suite that did not end clean. Who reads only this line has to know that no test broke."""
    return f"passou, mas acima do limite de tempo (código {code})" if code == common.TOO_SLOW else f"FALHOU (código {code})"


def summarize(results: dict[str, int], plan: dict[str, list[str]], deselected: int, quick: bool,
              reused: set[str] = frozenset(), left_out: str = "", touched: list[str] = (),
              together: set[str] = frozenset(), nothing_ran: list[str] = ()) -> None:
    """What passed and, above all, what did not run: «ok» of the quick level is not a full validation."""
    failed, slow = ([s for s, code in results.items() if code and (code == common.TOO_SLOW) is late] for late in (False, True))
    common.say(f"{'; '.join(filter(None, ['FALHARAM: ' + ', '.join(failed) if failed else '', 'passaram, mas acima do limite de tempo: ' + ', '.join(slow) if slow else ''])) or 'tudo ok'} "
               f"({', '.join(s + (' [só o contrato]' if plan[s] else '') + (' [reaproveitado]' if s in reused else ' [junto com outra entrega]' if s in together else '') for s in results)})")
    if nothing_ran:
        common.say(f"NADA RODOU em {', '.join(nothing_ran)}: todos os testes se pularam nesta máquina, e isso não é um «ok»")
    if not quick:
        if left_out:
            common.say(f"validação INCOMPLETA: {', '.join(s for s in suite_map.SUITES if s in suite_map.RENDER_SUITES)} não rodaram, falta {left_out}")
        elif nothing_ran:
            common.say("validação INCOMPLETA por causa disso")
        else:
            common.say("validação completa das suítes. Os testes ligados por variável de ambiente (Blender do Cenário 3D, "
                       "narração na GPU, aceites do agendador) continuam à parte")
        return
    marks = sum(rendering.dotnet_render_marks(s) for s in plan)
    common.say(f"validação RÁPIDA, não é a completa. Pulados por serem de render (FFmpeg, navegador ou Blender de "
               f"verdade): {deselected} teste(s) do pytest e {marks} marca(s) «Category=Render» do .NET")
    missing = [s for s in suite_map.SUITES if s not in plan and s not in suite_map.RENDER_SUITES]
    if missing:
        common.say(f"suítes que não rodaram: {', '.join(missing)}. Antes de integrar, quem coordena roda --full")
    render = [s for s in suite_map.SUITES if s in suite_map.RENDER_SUITES]
    if render:
        common.say(f"suítes de render, que só o --full roda: {', '.join(render)}"
                   + (f". O que mudou passa por {', '.join(touched)}: se mexeu no renderer, no runtime ou no visual, rode-as pelo nome"
                      if touched else ""))
