"""Test runner that keeps this computer usable (docs/index.html#fila-recursos, «Suítes de teste»). Here are the
arguments, the choice of the suites and the order of the steps; each step is a part of scripts/testrunner/.

usage (from anywhere; the standard library is enough, any Python can start it):
  python scripts/run_tests.py SUITE [SUITE ...]        the whole suite(s), one at a time
  python scripts/run_tests.py SUITE -- ARGS...         focused: paths, -k, --filter... for that suite (one, or
                                                       the .NET ones together: api core -- --filter X)
  python scripts/run_tests.py --changed [PATH ...]     quick: the suites of what changed (files, or folders
                                                       with changes inside), without the render tests
                                                       (every agent's default)
  python scripts/run_tests.py --full                   every suite, render tests too (whoever
                                                       coordinates, once, before integrating)
  python scripts/run_tests.py --list                   suites and what each one runs
  python scripts/run_tests.py --commit REF ...         any of the above on a temporary copy of a commit, deleted
                                                       at the end: does it work without what is not committed?
  python scripts/run_tests.py --changed --alone PATH ... the same on a copy of HEAD plus only these paths: another
                                                       agent's unfinished file cannot fail it
  ... --alone PATH --take docs/index.html REGEX        of a file others edit too, only your hunks: --take,
                                                       --take-lines, --pick and --patch, as in commit_paths.py
  python scripts/run_tests.py --status                 who is testing now and who waits
  python scripts/run_tests.py --measure SUITE          per-test times, peak RAM and processes
                                                       (every suite in a row: measure_suites.py)
  --no-reuse                                           run again what already passed with this same tree

What it guarantees (the agents used to make the computer unusable by testing together):
- three lanes on the machine, shared by every worktree, that let one run in at a time (testrunner/lanes.py): the
  light one takes a focused run of seconds that is known to be small and runs beside anything; the quick one
  what renders nothing for real and is expected to end within QUICK_LANE_S; the general one the rest. Each lane is
  a queue with an OS lock, released by the system when its runner dies. Inside a lane the shorter runs pass ahead of
  the longer ones, at most jobqueue.MAX_SHORT_BYPASS in a row. A run that waits long for the machine, takes longer than
  its lane is for or, in the general one, got its place in the machine lets the next one in, one at a time (lanes.lane_for_who_waits);
- a --full has no other test run beside it (full_alone.py): who arrives waits outside the lanes until it ends;
- a place in the machine scheduler (kind `test-suite`, long priority), so a run and a render never
  fight for RAM, and the lanes only run together when they fit; the lane comes first, the machine second;
- priority below normal for the whole process tree;
- the tree runs inside a Windows Job Object with a RAM ceiling (--ram-mib, $CLIPFORGE_TEST_RAM_MIB,
  default DEFAULT_RAM_MIB, 0 = no ceiling). The ceiling is committed memory of all processes: an
  allocation above it fails inside the tests, and the runner says so;
- no Docker: on Windows it spends RAM on a virtual machine, gives no reliable access to the AMD GPU, and
  the tests check Windows paths;
- nothing outlives the run: Ctrl+C, the end of a step or the death of the runner kill the whole tree
  (kill-on-job-close), including build servers, browsers and FFmpeg left behind by a test.

Two levels of validation. --changed looks at `git status` (plus `git diff REF...HEAD` with --base,
or the branch against main when nothing is uncommitted; or the PATHs given) and runs the suites of
those files (CHANGE_RULES, in suite_map.py), with both sides of a shared contract, leaving out the tests marked
`render` (pytest) or [Trait("Category", "Render")] (xUnit): the files that start FFmpeg, a browser or
Blender for real and take more than 10 s on their own (pytest.ini). It ends saying how many it left out and which suites did not run.
A file no rule knows ends the run with code NO_RULE, unless NO_SUITE says that nothing tests it. A focused
run where no test ran fails too, in every tool: `dotnet test` and node alone would call it a pass. A short name of a file
(`captions`) is found (commands.short_names); one that finds none, or more than one, is refused before the queue.

The suites of RENDER_SUITES (golden frames, transitions, renderer integration, animation end to end) drive a real
browser: only --full or their own name runs them, never --changed, which says so. They run after the others. Those of
GPU_SUITES take the whole machine and the heavy-measure lock in a turn of their own (machine_turns.heavy_place); the golden frames
are drawn by software and take one CPU slot, like any other suite.

A new test over its time limit fails the run of who made or changed it with code TOO_SLOW, once it was measured again by
itself (time_limit.py, docs/index.html#tempo-dos-testes-novos); it is a warning for the others and fails --full. The tests there were on 24/12/2026 have no limit.

A suite that passed is not run again while nothing it could see changed (testrunner/kept_results.py): the runner says that it
reused the result, when and in which folder it ran and how to run it again (--no-reuse). The files count, not the folder nor the
commit, unless the suite asked Git about the project. Failures, interrupted runs, runs whose tree
changed meanwhile and RENDER_SUITES are never reused.

Python: $CLIPFORGE_TEST_PYTHON, else the .venv of this checkout, else the .venv of the main checkout
(a worktree has none of its own).
"""
from __future__ import annotations

import argparse
import os
import re
import signal
import subprocess
import sys
from contextlib import suppress
from datetime import datetime
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:        # imported from another folder
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from testrunner import changes, commands, common, copies, lanes, rendering, rounds  # noqa: E402  (first: it finds the folders of the others)
import commit_paths  # noqa: E402
import scheduler  # noqa: E402  (the machine's job queue, shared with renders and Whisper)
import suite_map  # noqa: E402


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Roda uma suíte por vez, em prioridade baixa e com teto de RAM.",
                                 epilog="O que vier depois de «--» vai para o pytest, o dotnet test ou o node --test da suíte.")
    ap.add_argument("suites", nargs="*", metavar="SUITE",
                    help=f"uma ou mais de: {', '.join(suite_map.SUITES)} (com --changed: caminhos mexidos)")
    ap.add_argument("--changed", action="store_true",
                    help="validação rápida: as suítes do que mudou (git), sem os testes marcados render")
    ap.add_argument("--base", metavar="REF", help="com --changed: inclui o que os commits desde REF mudaram")
    ap.add_argument("--full", action="store_true", help="validação completa: todas as suítes, com os testes de render")
    ap.add_argument("--commit", metavar="REF",
                    help="roda o pedido numa cópia temporária desse commit, sem o que está mexido na worktree; com "
                         "--changed sem caminhos, vale o que o commit mudou")
    ap.add_argument("--alone", action="store_true",
                    help="com --changed e caminhos: testa numa cópia do último commit com só esses arquivos por cima, sem "
                         "o que outros agentes têm pela metade. De um arquivo que outros também mexem, --take, "
                         "--take-lines, --pick e --patch levam só os seus trechos, como no commit_paths.py")
    commit_paths.add_part_options(ap)
    ap.add_argument("--no-reuse", action="store_true",
                    help="roda de novo mesmo o que já passou com esta mesma árvore, argumentos e ferramentas")
    ap.add_argument("--list", action="store_true", help="mostra as suítes e o que cada uma roda")
    ap.add_argument("--status", action="store_true", help="mostra quem está testando e quem espera")
    ap.add_argument("--ram-mib", type=int, metavar="MIB",
                    help=f"teto de memória comprometida da árvore (padrão {common.DEFAULT_RAM_MIB} ou {common.RAM_ENV}; 0 = sem teto)")
    ap.add_argument("--measure", action="store_true",
                    help="guarda tempo por teste, pico de RAM e de processos e mostra os 20 mais lentos")
    ap.add_argument("--report", type=Path, metavar="PASTA",
                    help="com --measure: onde gravar (padrão artifacts/test-runs/<data>-<hora>)")
    ap.add_argument("--class", dest="job_class", metavar="CLASSE",
                    help=f"lugar na fila da máquina: {', '.join(scheduler.CLASSES)} (o mesmo que {scheduler.CLASS_ENV}). Sem "
                         "ela: teste focado e curto na frente, o resto como entrega, --measure por último")
    return ap


def read_options(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    """(the options of the runner, what goes to the tool of the suite). The switches of the runner are understood after «--»
    too, where pytest or dotnet would refuse them with a message of their own; the other mistakes are told where they go."""
    ap, args = parser(), []
    if "--" in argv:
        cut = argv.index("--")
        argv, args = argv[:cut], argv[cut + 1:]
    known = {name: action for action in ap._actions for name in action.option_strings if name.startswith("--") and name != "--help"}
    moved = [arg for arg in args if arg in ("--no-reuse", "--measure")]
    args = [arg for arg in args if arg not in moved]
    if wrong := next((arg for arg in args if arg.partition("=")[0] in known), None):
        raise common.UsageError(f"{wrong} é uma opção do rodador e vai antes do «--»: run_tests.py SUITE {wrong} -- ...")
    options, unknown = ap.parse_known_intermixed_args([*argv, *moved])
    if unknown:
        raise common.UsageError(f"o rodador não tem a opção {unknown[0]}. O que é do pytest, do dotnet test ou do node --test vai "
                                f"depois de «--»: run_tests.py SUITE -- {' '.join(unknown)}")
    return options, args


def chosen_by_change(options: argparse.Namespace) -> rounds.Request | int:
    """The suites that --changed calls, or the exit code when there is nothing to run."""
    others: list[str] = []
    if options.suites:
        files, origin = changes.named_files(options.suites), "caminhos informados"
        try:
            others = [f for f in changes.uncommitted() if f not in files]
        except (OSError, subprocess.CalledProcessError):
            pass                                # only for a hint after a failure
    else:
        files, origin = changes.changed_files(options.base)
    plan, unmapped = suite_map.plan_changed(files)
    no_rule = [f for f in unmapped if not suite_map.NO_SUITE.match(f)]
    common.say(f"{len(files)} arquivo(s) ({origin}): "
               + (", ".join(f"{s}{' (só o contrato)' if a else ''}" for s, a in plan.items()) or "nenhuma suíte"))
    if texts := [f for f in unmapped if f not in no_rule]:
        common.say(f"nada a testar: {common.some(texts)}")
    if no_rule:
        rounds.say_no_rule(no_rule)
    if not plan:
        return common.NO_RULE if no_rule else 0
    if left := {s for s in plan if s in suite_map.RENDER_SUITES}:
        raise common.UsageError(f"CHANGE_RULES não pode escolher suíte de render: {', '.join(left)}")
    return rounds.Request(options, [], plan, files, suite_map.render_suites_of(files), no_rule, others)


def chosen_by_name(options: argparse.Namespace, args: list[str]) -> rounds.Request:
    unknown = [s for s in options.suites if s not in suite_map.SUITES]
    if unknown or not options.suites:
        if unknown and len(unknown) < len(options.suites) and re.search(r"[./\\:]", unknown[0]):
            raise common.UsageError(f"{unknown[0]} não é uma suíte. Um arquivo de teste vai depois de «--»: "
                                    f"run_tests.py {options.suites[0]} -- {unknown[0]}")
        raise common.UsageError((f"suíte desconhecida: {unknown[0]}. " if unknown else "diga a suíte. ")
                                + f"Suítes: {', '.join(suite_map.SUITES)}")
    if args and len(options.suites) > 1 and any(
            step.tests and step.kind != "dotnet" for s in options.suites for step in suite_map.SUITES[s]):
        raise common.UsageError("argumentos depois de «--» valem para uma suíte só, ou para as de .NET juntas (api core)")
    if args and not any(step.tests for step in suite_map.SUITES[options.suites[0]]):
        raise common.UsageError(f"a suíte {options.suites[0]} não tem testes para focar")
    args = commands.one_spelling(args)
    plan = {name: args for name in options.suites}
    if lost := commands.missing_paths(plan):
        alike = commands.maybe(commands.alike_files(lost[0].partition('::')[0], commands.suite_files(options.suites[0])))
        raise common.UsageError(f"não existe: {', '.join(lost)} (caminho a partir da raiz, da pasta da suíte ou "
                                f"da pasta de testes dela){alike}")
    for name in options.suites if args else ():
        plan[name], notes = commands.short_names(name, args)
        for note in notes:
            common.say(note)
    return rounds.Request(options, plan[options.suites[0]], plan)


def read_request(options: argparse.Namespace, args: list[str]) -> rounds.Request | int:
    """What to run, checked before any queue; or the exit code when there is nothing to run."""
    if options.changed and options.full:
        raise common.UsageError("escolha --changed ou --full")
    if options.base and not options.changed:
        raise common.UsageError("--base só vale com --changed")
    if (options.changed or options.full) and args:
        raise common.UsageError("«--» não vale com --changed nem com --full")
    if options.full and options.suites:
        raise common.UsageError("--full roda todas as suítes: não diga quais")
    if options.changed:
        request = chosen_by_change(options)
        if isinstance(request, int):
            return request
    elif options.full:
        request = rounds.Request(options, [], {name: [] for name in suite_map.SUITES})
    else:
        request = chosen_by_name(options, args)
    plan = request.plan
    if any(name in suite_map.RENDER_SUITES for name in plan) and (lacks := rendering.missing_for_render()):
        if not options.full:
            raise common.UsageError(f"falta {lacks}: {', '.join(s for s in plan if s in suite_map.RENDER_SUITES)} não pode rodar aqui")
        request.left_out = lacks
        request.plan = {name: args for name, args in plan.items() if name not in suite_map.RENDER_SUITES}
    if any(step.kind == "pytest" for s in request.plan for step in suite_map.SUITES[s]):
        request.python = request.python_for_env = common.find_python()
    else:
        with suppress(common.UsageError):
            request.python_for_env = common.find_python()
    if options.measure or options.report:
        request.report_dir = (options.report or common.ROOT / "artifacts" / "test-runs" /
                              datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
        request.report_dir.mkdir(parents=True, exist_ok=True)
    return request


def ctrl_break_is_ctrl_c() -> None:
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")     # a pipe on Windows is cp1252
        except (AttributeError, ValueError):
            pass
    try:
        options, args = read_options(list(sys.argv[1:] if argv is None else argv))
    except common.UsageError as error:
        common.say(str(error))
        return 2
    scheduler.declare_class(parser(), options.job_class)
    if (options.take or options.take_lines or options.pick or options.patch) and not options.alone:
        common.say("--take, --take-lines, --pick e --patch só valem com --changed --alone")
        return 2
    if options.commit or options.alone:
        ctrl_break_is_ctrl_c()
        try:
            return copies.run_on_commit(options, args)
        except common.UsageError as error:
            common.say(str(error))
            return 2
        except KeyboardInterrupt:
            common.say("interrompido: a árvore de processos foi encerrada e a cópia do commit, apagada")
            return 130
    if options.list:
        for name, steps in suite_map.SUITES.items():
            print(f"{name:22s} " + "; ".join(f"{s.kind} {s.target}" + (f" (em {s.cwd})" if s.cwd != "." else "")
                                             for s in steps))
        return 0
    if options.status:
        try:
            for lane in common.LANES:
                lanes.lane_status(lane)
        except OSError:                                         # `--status | head` closed the pipe
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
        return 0
    try:
        request = read_request(options, args)
        if isinstance(request, int):
            return request
        ctrl_break_is_ctrl_c()
        this_round = rounds.Round(request)
    except common.UsageError as error:
        common.say(str(error))
        return 2
    return this_round.run()


if __name__ == "__main__":
    sys.exit(main())
