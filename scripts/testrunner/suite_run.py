"""One suite from its first step to its last, whole or in parts, inside a turn that somebody else took."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import run_log
import suite_map
import suite_parts
import time_limit
from suite_map import Step
from testrunner import builds, commands, common, execution, new_tests, outputs, reporting, timing

PARTS_FOLDER = "artifacts/test-runs/partes"         # the log of each part, until the next run of the suite in the same lane

# Parts for each slot, and the shortest part of pytest worth a process of its own, in seconds of test. With one per slot,
# a slot that opens in the middle finds nothing to do. Measured on 25/12/2026: a pytest process costs 1 to 2 s besides its
# tests; one of the api, 7 to 8 (the start, the database and the JIT). With room for 3 of its 4 slots the api took 162 s in
# 4 parts and 138 in 8; with room for the 4 (not measured) it is one more start for each slot.
PIECES_PER_SLOT = {"pytest": 3, "dotnet": 2}
PIECE_S = 20


def run_suite(name: str, args: list[str], python: str | None, ram_mib: int, env: dict[str, str],
              report_dir: Path | None, root: Path = common.ROOT, quick: bool = False, lane: str = common.GENERAL,
              peaks: execution.Peaks | None = None, at_once: execution.Room | int = 1, touched: list[str] = (), mine=None) -> int:
    """`at_once`: how many parts of a suite of SPLITS run at the same time. `touched`: the files this run was asked about.
    `mine`: see limit_new_tests; without it every slow new test fails the run."""
    peaks = peaks or execution.Peaks()
    reports: list[Path] = []
    started = time.monotonic()
    code = 0
    whole = (0, 0)                      # of a suite that nobody narrowed: tests that ran, tests that skipped themselves
    for index, step in enumerate(suite_map.SUITES[name]):
        if step.kind in ("pytest", "dotnet") and commands.splits(name, args):
            in_parts = run_pytest_parts if step.kind == "pytest" else run_dotnet_parts
            with outputs.shared_output(name, step):
                step_code = in_parts(name, index, step, python, ram_mib, env, report_dir, root, quick, lane, peaks, at_once, reports)
            folder = root / PARTS_FOLDER / f"{name}-{lane}"
            files = [*(folder.glob("parte-*.jsonl") if step.kind == "pytest" else (report_dir or folder).glob(f"{name}-{index}-p*.trx"))]
            took = new_tests.read_times(step, files, root)
            new_tests.tell_case(peaks.case, step, step_code, took, files)
            if not step_code:
                timing.keep_test_seconds(name, took, not quick)
                step_code = new_tests.limit_new_tests(name, step, [], took, python, ram_mib, env, root, lane, peaks, touched, mine)
            code = code or step_code
            continue
        if args and not step.tests:
            common.say(f"{name}: execução focada, pulei «{step.kind} {step.target}»")
            continue
        if args and not commands.meant_for(step, args, root):
            continue
        report = report_dir / commands.report_name(name, index, step) if report_dir and step.kind not in ("npm", "script") else None
        step_args = args if step.tests else []
        if step.kind == "dotnet" and not {"--artifacts-path", "--no-build"} & set(step_args):
            builds.before_the_build(lane, root)
        if quick and step.tests:
            step_args = commands.quick_args(step, step_args)
        if step.kind == "script" and step.tests and commands.splits(name, args):
            room = at_once if isinstance(at_once, execution.Room) else execution.Room(at_once)
            room.begin(suite_map.SPLITS[name].parts, grows=False)
            step_args = ["--jobs", str(room.open)]
        # the seconds of each test, for the limit of the new ones. A reporter the caller asked for stays alone
        timed = step.kind in new_tests.READ_TIMES and not any(a.startswith("--test-reporter") for a in step_args)
        # not `with`: when the run is stopped in the middle, the object deletes its folder as it goes, or as Python ends
        scratch_folder = tempfile.TemporaryDirectory(prefix="run-tests-times-", ignore_cleanup_errors=True) if timed else None
        scratch = Path(scratch_folder.name) if timed else None
        times = scratch / "times.jsonl" if timed else None
        trx = (report or scratch / commands.report_name(name, index, step)) if step.kind == "dotnet" else None
        cmd = commands.command_for(step, step_args, python, report or trx, root, lane, times if step.kind == "node" else None)
        step_env = {**env, **dict(step.env)}
        if step.kind == "pytest":
            cmd += ["-p", "pytest_suite_part"]
            step_env |= new_tests.pytest_times(times, step_env)
        if quick and step.kind == "pytest":
            cmd += ["-p", "pytest_render_count"]       # scripts/pytest_render_count.py
        common.say(f"{name}: {subprocess.list2cmdline([Path(cmd[0]).name, *cmd[1:]])} (em {step.cwd})")
        with outputs.shared_output(name, step):
            watch = (times, time_limit.RENDER_HANGS_S if name in suite_map.RENDER_SUITES else time_limit.HANGS_S) if step.kind == "node" and times else None
            step_code = execution.run_process(cmd, root / step.cwd, step_env, ram_mib, peaks, watch)
        if quick and step.kind == "pytest" and step_code == 5:
            common.say(f"{name}: nenhum teste rápido nesta seleção")
            step_code = 0
        took = new_tests.read_times(step, [trx or times], root) if timed else []
        new_tests.tell_case(peaks.case, step, step_code, took, [times] if timed else [])
        if step.kind == "dotnet" and "--filter" in args:        # `dotnet test` passes when the filter finds nothing
            peaks.tests = (peaks.tests or 0) + reporting.ran_tests(trx)
            if not peaks.tests and not step_code:
                common.say(f"{name}: o filtro não achou NENHUM teste nesta suíte (ele procura o nome da classe, que pode não ser o do arquivo)"
                           + commands.maybe(commands.alike_tests(name, step, args, root)))
        # in the quick level the render tests are out on purpose, and nothing may be left
        if args and not quick and step.kind in ("pytest", "node") and not {"--collect-only", "--co"} & set(args):
            count = reporting.focused_count(step, times) if timed else None
            if count is not None:
                peaks.tests = (peaks.tests or 0) + count[0]
            elif not timed and not step_code:
                common.say(f"{name}: com --test-reporter eu não conto os testes: confira na saída se algum rodou")
            # pytest: 4 is a name it did not find, 5 a selection that left nothing
            if step.kind == "pytest" and step_code in (4, 5) or not step_code and count is not None and not count[0]:
                common.say(f"{name}: NENHUM teste rodou: " + (f"os {count[1]} escolhidos se pularam" if count and count[1] else
                    f"«{subprocess.list2cmdline(step_args)}» não achou nenhum{commands.maybe(commands.alike_tests(name, step, args, root))}"))
        if (not args or quick) and timed and step.kind in ("pytest", "node") and not step_code and (count := reporting.focused_count(step, times)):
            whole = (whole[0] + count[0], whole[1] + count[1])
        if report is not None and report.exists():
            reports.append(report)
        if timed:
            timing.keep_test_seconds(name, took, not args and not quick and len([s for s in suite_map.SUITES[name] if s.tests]) == 1)
            if not step_code:
                step_code = new_tests.limit_new_tests(name, step, step_args, took, python, ram_mib, env, root,
                                                      lane, peaks, touched, mine)
            scratch_folder.cleanup()
        code = code or step_code
        if step_code not in (0, common.TOO_SLOW) and step.kind != "script":
            break                       # a failed build makes the next steps meaningless; test programs are independent
    seconds = time.monotonic() - started
    if not code and whole[1] and not whole[0] and all(step.kind in ("pytest", "node") for step in suite_map.SUITES[name] if step.tests):
        # each test said why it cannot run here (a package that was not installed, a tool that is missing): that proves nothing about the change
        peaks.tests = 0
        common.say(f"{name}: NENHUM teste rodou: os {whole[1]} se pularam. O motivo de cada um: python scripts/run_tests.py {name} -- -rs")
    if peaks.case:
        peaks.case.nothing = peaks.tests == 0 and code in (0, 4, common.NO_TEST_FOUND)      # another code: it died before the first one ended
    if report_dir is not None:
        reporting.write_measure(report_dir, name, seconds, code, peaks, reports)
    common.say(f"{name}: {reporting.how_it_ended(code) if code else 'NADA RODOU' if peaks.tests == 0 else 'ok'} em {seconds:.0f} s, "
               f"pico de {peaks.commit_mib:.0f} MiB comprometidos e {peaks.private_mib:.0f} MiB só dele na RAM, a medida da reserva")
    return code


def parts_folder(suite: str, lane: str, root: Path) -> Path:
    folder = root / PARTS_FOLDER / f"{suite}-{lane}"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def part_ceiling(suite: str, ram_mib: int, parts: int) -> int:
    """A ceiling of its own for each part, of `parts`, unless the user asked for another one. A single part is the whole suite."""
    return suite_map.SPLITS[suite].ceiling_mib if parts > 1 and ram_mib in (common.DEFAULT_RAM_MIB, common.E2E_RAM_MIB) else ram_mib


def judge_parts(suite: str, codes: dict[str, int], listed: list[str], records: dict[str, suite_parts.Record], folder: Path,
                case: run_log.Case | None = None) -> int:
    """The exit code of a suite that ran in parts: the first failure, else whether the parts were the suite."""
    failed = [part for part, code in codes.items() if code]
    problems = suite_parts.differences(listed, records)
    for problem in problems:
        common.say(f"{suite}: as partes não são a suíte: {problem}")
    if failed:
        common.say(f"{suite}: FALHARAM {', '.join(failed)}. O registro de cada uma está acima e em {folder}")
        return codes[failed[0]]
    if problems:
        if case:
            case.broken = f"as partes não são a suíte: {problems[0]}"
        return common.PARTS_DIFFER
    common.say(f"{suite}: os {len(set(listed))} testes da lista rodaram uma vez cada, em {len(records)} partes")
    return 0


def run_pytest_parts(name: str, index: int, step: Step, python: str, ram_mib: int, env: dict[str, str], report_dir: Path | None,
                     root: Path, quick: bool, lane: str, peaks: execution.Peaks, at_once: execution.Room | int, reports: list[Path]) -> int:
    split, folder = suite_map.SPLITS[name], parts_folder(name, lane, root)
    units = suite_parts.test_files(root / step.cwd / step.target, root / step.cwd)
    spread = suite_parts.pieces(units, timing.part_seconds(name, quick), split.parts, PIECES_PER_SLOT["pytest"], PIECE_S, split.together)
    env = {**env, **dict(step.env), "PYTHONPATH": os.pathsep.join(p for p in (str(common.ROOT / "scripts"), env.get("PYTHONPATH", "")) if p)}
    base = [python, "-m", "pytest", "-p", "no:cacheprovider", "-p", "pytest_suite_part"]
    # pytest itself says what the suite is; it reads the files once more, beside the parts
    parts = [execution.Part("lista", [*base, "--collect-only", "-q", step.target], folder / "lista.log", {**env, suite_parts.RECORD_ENV: str(folder / "lista.jsonl")}, quiet=True)]
    for number, files in enumerate(spread, 1):
        part = f"parte {number} de {len(spread)}"
        cmd = [*base, *files, *(["-m", "not render", "-p", "pytest_render_count"] if quick else [])]
        if report_dir is not None:
            reports.append(report_dir / f"{name}-{index}-p{number}.xml")
            cmd.append(f"--junitxml={reports[-1]}")
        parts.append(execution.Part(part, cmd, folder / f"parte-{number}.log",
                                    {**env, suite_parts.RECORD_ENV: str(folder / f"parte-{number}.jsonl"),
                                     **({common.DESELECTED_ENV: str(folder / f"parte-{number}.fora")} if quick else {})}))
        common.say(f"{name}, {part}: {len(files)} arquivo(s), registro em {parts[-1].log}")
    codes = execution.run_parts(name, parts, at_once, root / step.cwd, part_ceiling(name, ram_mib, len(spread)), peaks)
    records = {part.name: suite_parts.read_pytest(part.log.with_suffix(".jsonl"))[1] for part in parts[1:]}
    if quick:
        codes = {part: 0 if code == 5 else code for part, code in codes.items()}        # a part of render tests only
        if common.DESELECTED_ENV in env:                                   # one file each: two processes never write the same one
            with open(env[common.DESELECTED_ENV], "a", encoding="utf-8") as total:
                total.writelines(file.read_text(encoding="utf-8") for file in sorted(folder.glob("*.fora")))
    code = judge_parts(name, codes, suite_parts.read_pytest(folder / "lista.jsonl")[0], records, folder, peaks.case)
    if not code:
        seconds: dict[str, float] = {}
        for record in records.values():
            seconds |= suite_parts.file_seconds(record)
        timing.keep_part_seconds(name, quick, seconds)
    return code


def run_dotnet_parts(name: str, index: int, step: Step, python: str | None, ram_mib: int, env: dict[str, str], report_dir: Path | None,
                     root: Path, quick: bool, lane: str, peaks: execution.Peaks, at_once: execution.Room | int, reports: list[Path]) -> int:
    """Compiled once; then each part is a test process over the same DLL, with its own filter."""
    split, folder, env = suite_map.SPLITS[name], parts_folder(name, lane, root), {**env, **dict(step.env)}
    output, project = root / common.DOTNET_OUTPUT / lane, Path(step.target).stem
    builds.before_the_build(lane, root)
    code = execution.run_process(["dotnet", "build", step.target, "-m:2", "--artifacts-path", str(output)], root / step.cwd, env, ram_mib, peaks)
    if code:
        return code
    dll, listing = output / "bin" / project / "debug" / f"{project}.dll", folder / "lista.txt"
    level = [f"--TestCaseFilter:{commands.NOT_RENDER_DOTNET}"] if quick else []
    code = execution.run_process(["dotnet", "vstest", str(dll), "--ListFullyQualifiedTests", f"--ListTestsTargetPath:{listing}", *level],
                                 root / step.cwd, env, ram_mib, peaks)
    listed = suite_parts.read_dotnet_list(listing)
    if code or not listed:
        common.say(f"{name}: não consegui a lista de testes, então não há como saber se as partes são a suíte")
        return code or common.PARTS_DIFFER
    filters = suite_parts.dotnet_filters(listed, timing.part_seconds(name, quick), split.parts * PIECES_PER_SLOT["dotnet"], split.by_method)
    parts, results = [], report_dir or folder
    for number, expression in enumerate(filters, 1):
        trx = f"{name}-{index}-p{number}.trx"
        if quick:
            expression = f"({expression})&{commands.NOT_RENDER_DOTNET}" if expression else commands.NOT_RENDER_DOTNET
        parts.append(execution.Part(f"parte {number} de {len(filters)}",
                                    ["dotnet", "test", str(dll), *commands.dotnet_hangs(quick), *(["--filter", expression] if expression else []),
                                     "--logger", f"trx;LogFileName={trx}", "--results-directory", str(results)],
                                    folder / f"parte-{number}.log", env))
        common.say(f"{name}, {parts[-1].name}: registro em {parts[-1].log}")
        if report_dir is not None:
            reports.append(results / trx)
    codes = execution.run_parts(name, parts, at_once, root / step.cwd, part_ceiling(name, ram_mib, len(filters)), peaks)
    records = {part.name: suite_parts.read_trx(results / f"{name}-{index}-p{number}.trx") for number, part in enumerate(parts, 1)}
    code = judge_parts(name, codes, listed, records, folder, peaks.case)
    if not code:
        seconds: dict[str, float] = {}
        for record in records.values():
            for test, took in record.seconds.items():
                unit = suite_parts.dotnet_unit(test, split.by_method)
                seconds[unit] = seconds.get(unit, 0.0) + took
        timing.keep_part_seconds(name, quick, seconds)
    return code
