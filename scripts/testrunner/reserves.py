"""What a run asks for, from what the same request took before: memory, CPU, its class in the machine queue and its
lane (docs/index.html#reserva-de-memoria)."""
from __future__ import annotations

import json
import os
import time
from contextlib import suppress
from dataclasses import replace
from pathlib import Path

import job_memory
import scheduler
import suite_map
from testrunner import builds, commands, common, lanes, rendering, timing


def at_once_need(suite: str, parts: int, profile, quick: bool | None = None) -> scheduler.Need:
    """The row of the suite, less the parts that will not run at the same time. With the level (`quick`), the memory is what
    the last runs of the whole suite with this many parts took: one part says nothing of the size of three."""
    row, split = scheduler.resolve_need(common.MACHINE_KIND, profile, stage=suite), suite_map.SPLITS[suite]
    less = split.parts - parts
    need = replace(row, ram_mib=max(0.0, row.ram_mib - less * split.ram_mib),
                   cpu_percent=max(0.0, row.cpu_percent - less * split.cpu_percent))
    if quick is None:
        return need
    return replace(need, ram_mib=job_memory.reservation(need.ram_mib, declared_peaks(suite, [], quick, parts), repeats=True))


# The rule and the file are the scheduler's (job_memory.py): the largest of the last 5 peaks and 10%, at most 1.5 times the
# row, and below it from the first measure on, since a request is always the same work (`repeats`). The file is the
# runner's own, because it has one key per request. The records of `times/` keep only the last run and are written by
# older copies of this runner too, so they only count while a request has no peak here.
def request_memory() -> job_memory.Store:
    return job_memory.Store(common.lock_dir() / job_memory.FILE, timing.TIMES_KEEP_S)


def memory_key(suite: str, args: list[str], quick: bool, parts: int = 1) -> str:
    """One per request and, for a suite in parts, per number of slots open, which may change along the run. With an
    end-to-end switch on, the same words run other tests."""
    return job_memory.job_key(common.MACHINE_KIND, suite, timing.times_path(suite, args, quick).stem.removeprefix(f"{suite}-")
                              + (f"-partes-{parts}" if commands.splits(suite, args) else "") + ("-e2e" if rendering.e2e_switch_on() else ""))


def record_ram_mib(suite: str, record: dict) -> float | None:
    """The memory of a recorded run; None when it is not there. An older runner kept only what was committed, which is not
    memory in use: one such record of 2,718 MiB made every new request of the ad declare 2,990 to use 414 (25/12/2026)."""
    if suite in builds.DOTNET_BUILD_MIB and record.get("compiled", True):
        return None
    return float(record.get("ramMiB") or 0) or None


def request_peaks(suite: str, args: list[str], quick: bool, parts: int = 1) -> list[float]:
    """What the last runs of this same request took, up to 5; empty when it never ran here."""
    if peaks := request_memory().measures(memory_key(suite, args, quick, parts)):
        return peaks
    if commands.splits(suite, args):
        return []                                   # the record does not say how many parts it is of
    try:
        record = json.loads(timing.times_path(suite, args, quick).read_text(encoding="utf-8"))
        # without a code: of an older runner, which also kept the runs that died at the first line
        used = record_ram_mib(suite, record) if record.get("code") == 0 else None
        return [used] if used else []
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def declared_peaks(suite: str, args: list[str], quick: bool, parts: int = 1) -> list[float]:
    """request_peaks or, when a .NET run has something to compile, the larger of them and of the compiler. Alone in the list:
    one more measure would push the oldest out of the last 5, and it may be the largest."""
    peaks = request_peaks(suite, args, quick, parts)
    return [max(*peaks, builds.DOTNET_BUILD_MIB[suite])] if peaks and builds.compiles(suite, common.QUICK) else peaks


def keep_peak(suite: str, args: list[str], quick: bool, ram_mib: float, whole: bool, compiled: bool = False, parts: int = 1) -> None:
    """`whole`: every test ran and passed. A failure or an interruption only counts when it took more than all that is known.
    What a .NET run took while it compiled is the compiler's, not the tests'."""
    if ram_mib and not (compiled and suite in builds.DOTNET_BUILD_MIB):
        request_memory().note(memory_key(suite, args, quick, parts), ram_mib, request_row(suite, args, scheduler.load_profile(), parts).ram_mib,
                              whole=whole, suite=suite, args=args)


def warn_over(suite: str, args: list[str], parts: int, ram_mib: float, ticket: str) -> None:
    row = request_row(suite, args, scheduler.load_profile(), parts)
    if text := job_memory.warning(ram_mib, scheduler.reserved_mib(ticket), row.ram_mib, suite):
        common.say(text)


def focused_ram_mib(suite: str, args: list[str], lane: str) -> float | None:
    """The memory a focused run takes: the most this same request took the last times, else the most that one of the
    suite that renders nothing did, and never less than the compiler when there is something to compile. None when
    nothing is known. A focused run that declared its whole suite waited minutes for 1.6 GB and then used 0.4, and one
    of 4 s that declared the largest of the others waited just the same (23 and 24/12/2026)."""
    same = request_peaks(suite, args, False)
    # for .NET, before any measure: a guess, so never above the row
    guess = min(builds.DOTNET_TEST_MIB, asked_row(suite, args, scheduler.load_profile()).ram_mib / job_memory.MARGIN)
    seen = same or [guess] * (suite in builds.DOTNET_BUILD_MIB)
    if not same:
        prefix = job_memory.job_key(common.MACHINE_KIND, suite) + "/inteira-"
        others = [entry for key, entry in request_memory().jobs().items()
                  if key.startswith(prefix) and not key.endswith("-e2e")]
        for path in (common.lock_dir() / "times").glob(f"{suite}-inteira-*.json"):
            with suppress(OSError, ValueError):     # half written
                others.append(json.loads(path.read_text(encoding="utf-8")))
        known = []
        for entry in others:
            with suppress(KeyError, TypeError, ValueError, AttributeError):     # of an older runner
                used = max(entry["peaks"]) if "peaks" in entry else record_ram_mib(suite, entry)
                if used and entry["args"] and used > max(known, default=0) and not rendering.may_render({suite: entry["args"]}):
                    known.append(used)
        seen = known or seen
    used = max(seen, default=None)
    return max(used or 0, builds.DOTNET_BUILD_MIB[suite]) if builds.compiles(suite, lane) else used


CPU_FLOOR = 10.0                        # beside other work a run gets less CPU than it would take alone


def focused_cpu_percent(suite: str, args: list[str], renders: bool) -> float | None:
    """The share of the CPU a focused run declares: what this same request used the last time, else, when it renders
    nothing, the most that one of the suite that renders nothing used, with a margin. None when nothing is known. The row
    has the whole suite, parts side by side: two runs of 30 s declared its 52% each and waited 18 minutes with a slot free
    and the CPU at 18%, because the running one had already declared 50% (24/12/2026)."""
    same, seen = None, []
    for path in (common.lock_dir() / "times").glob(f"{suite}-inteira-*.json"):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            if record["args"] and (used := float(record.get("cpuPercent") or 0)):
                if record["args"] == args:
                    same = used
                elif not renders and not rendering.may_render({suite: record["args"]}):
                    seen.append(used)
        except (OSError, ValueError, KeyError, TypeError):
            pass                                    # half written, or of an older runner
    used = same or max(seen, default=None)
    return None if used is None else max(CPU_FLOOR, used * 1.25)


def asked_row(suite: str, args: list[str], profile) -> scheduler.Need:
    """The row of the suite; for a focused run of a suite in parts, what one process takes of it (the golden frames open
    their own), more when it renders (Split.render_mib)."""
    if not args or suite not in suite_map.SPLITS:
        return scheduler.resolve_need(common.MACHINE_KIND, profile, stage=suite)
    row = at_once_need(suite, min(commands.golden_jobs(args), suite_map.SPLITS[suite].parts) if suite == "animation-golden" else 1, profile)
    least = suite_map.SPLITS[suite].render_mib
    return replace(row, ram_mib=max(row.ram_mib, least)) if least and (rendering.renders_for_real({suite: args}) or rendering.names_a_render(suite, args)) else row


def request_row(suite: str, args: list[str], profile, parts: int = 1) -> scheduler.Need:
    """What the table says of a request, the first guess and the measure of its limit: of the whole suite, with that many
    parts together, or of a focused run."""
    if suite == "animation-integration" and rendering.one_browser({suite: args}):
        return ONE_BROWSER_NEED
    return at_once_need(suite, parts, profile) if commands.splits(suite, args) else asked_row(suite, args, profile)


def render_need(suite: str, args: list[str], profile) -> scheduler.Need:
    """What a focused run that renders for real declares: one part of the suite, since it is one process after the other,
    until this same request went to the end here. Another request says nothing: the next file may render something larger.
    A run of 30 s waited 332 for the memory of the whole suite (24/12/2026)."""
    row = asked_row(suite, args, profile)
    return replace(row, ram_mib=job_memory.reservation(row.ram_mib, declared_peaks(suite, args, False), repeats=True))


def keep_seconds(suite: str, args: list[str], quick: bool, seconds: float, code: int, commit_mib: float = 0.0,
                 ram_mib: float = 0.0, compiled: bool = False, cpu_percent: float = 0.0, parts: int = 1,
                 slots: dict[int, tuple[float, bool]] | None = None) -> None:
    """How long this same request took, and the memory (keep_peak has its own rule for a failure), of a suite in parts by
    the slots that were open (Peaks.by_slots). The time of a failure only counts when it is longer than what is known or,
    before that, than the first guess: one that stops at the first line says nothing. Only the queue uses it, so a write
    that fails is no error."""
    for at_once, (used, throughout) in (slots or {parts: (ram_mib, True)}).items():
        keep_peak(suite, args, quick, used, throughout and not code, compiled, at_once)
    if code and seconds < (timing.known_seconds(suite, args, quick) or timing.expected_seconds({suite: args}, quick)):
        return
    path = timing.times_path(suite, args, quick)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        for old in path.parent.iterdir():
            if time.time() - old.stat().st_mtime > timing.TIMES_KEEP_S:
                old.unlink(missing_ok=True)
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(json.dumps({"seconds": round(seconds, 1), "args": args, "commitMiB": round(commit_mib),
                                         "ramMiB": round(ram_mib), "compiled": compiled, "code": code,
                                         "cpuPercent": round(cpu_percent, 1)}), encoding="utf-8")
        os.replace(temporary, path)
    except OSError:
        pass


def light_ram_mib(plan: dict[str, list[str]], seconds: float, root: Path = common.ROOT) -> float | None:
    """What a light run declares, or None when the run is not light: a focused one, of seconds, that renders nothing
    and is known to be small. What was never seen counts as the largest of its suite."""
    if seconds > lanes.LIGHT_S or not all(plan.values()) or rendering.may_render(plan, root):
        return None
    stages, profile = scheduler.load_table()[common.MACHINE_KIND]["stages"], scheduler.load_profile()
    used = [focused_ram_mib(suite, args, common.LIGHT) or (asked_row(suite, args, profile).ram_mib if suite in stages else lanes.LIGHT_RAM_MIB)
            for suite, args in plan.items()]
    declared = round(max(used, default=0) * job_memory.MARGIN)
    return declared if declared <= lanes.LIGHT_RAM_MIB else None


def lane_of(plan: dict[str, list[str]], seconds: float, root: Path = common.ROOT) -> tuple[str, bool]:
    """(lane, whether the run passes ahead of the longer ones in it)."""
    if light_ram_mib(plan, seconds, root) is not None:
        return common.LIGHT, seconds <= lanes.LIGHT_S / 2
    # tests asked by name are a few, even of a file marked `render`: 3 of seconds waited 20 minutes behind whole suites
    few = all(commands.names_one_test(args) for args in plan.values()) and not suite_map.RENDER_SUITES & set(plan) and not rendering.end_to_end(plan, root)
    if seconds <= lanes.QUICK_LANE_S and (few or not rendering.renders_for_real(plan, root)):
        return common.QUICK, seconds <= lanes.QUICK_FIRST_S
    return common.GENERAL, seconds <= lanes.GENERAL_FIRST_S


ONE_BROWSER_NEED = scheduler.Need(1, True, 1200.0, 700.0, 25.0)


def suite_need(suite: str, args: list[str], quick: bool, profile) -> scheduler.Need:
    """What one suite declares: its row until this machine measured the same request (request_peaks), then what it took. A
    focused run that renders nothing and was never seen declares the most that such runs of the suite took."""
    row = scheduler.resolve_need(common.MACHINE_KIND, profile, stage=suite)
    if row.whole:
        return row
    renders = bool(args) and rendering.renders_for_real({suite: args})        # a class known only by name keeps the CPU of the others
    cpu = focused_cpu_percent(suite, args, renders) if args else None
    need = replace(row, cpu_percent=row.cpu_percent if cpu is None else min(cpu, row.cpu_percent))
    if quick and args:              # the level leaves the renders out, whatever class the filter names
        args = commands.quick_args(suite_map.SUITES[suite][0], args)
    if renders or args and rendering.names_a_render(suite, args):
        return replace(need, ram_mib=render_need(suite, args, profile).ram_mib)
    known = [focused_ram_mib(suite, args, common.QUICK)] if args else declared_peaks(suite, args, quick)
    # nothing is known of a focused run: the memory of one process, never of the parts together
    return replace(need, ram_mib=job_memory.reservation(asked_row(suite, args, profile).ram_mib, known, repeats=True))


def machine_need(plan: dict[str, list[str]], e2e: bool, parts: dict[str, int] | None = None, quick: bool = False) -> dict:
    """What the machine turn declares beyond the row of its stage: nothing when it is the row (suite_need). Several suites
    run one after the other: the largest peaks among what each would declare alone, CPU too, or two lanes of small suites
    would never fit together. Two focused suites that declared their whole rows, 4.2 GB, waited 18 and 21 minutes to use
    less than 1.2 (25/12/2026).
    End to end: the whole machine, GPU included. `parts` says with how many slots a suite in parts starts."""
    parts = parts or {}
    if e2e and rendering.one_browser(plan):
        return {"need": replace(ONE_BROWSER_NEED, ram_mib=job_memory.reservation(
            ONE_BROWSER_NEED.ram_mib, request_peaks("animation-integration", plan["animation-integration"], False), repeats=True))}
    if e2e:
        return {"need": scheduler.whole_machine(scheduler.load_profile(), True)}
    profile = scheduler.load_profile()
    needs = [at_once_need(suite, parts[suite], profile, quick) if suite in parts else suite_need(suite, args, quick, profile)
             for suite, args in plan.items()]
    if len(plan) == 1 and not parts:
        (suite,), (need,) = plan, needs
        row = scheduler.resolve_need(common.MACHINE_KIND, profile, stage=suite)
        if need == row:
            return {}
        if need == replace(row, ram_mib=need.ram_mib) and not rendering.renders_for_real(plan):
            return {"declare": {"ramMiB": need.ram_mib}}
        return {"need": need}
    peaks = {key: max(getattr(need, key) for need in needs) for key in ("ram_mib", "vram_mib", "cpu_percent")}
    return {"need": replace(needs[0], **peaks)}


def job_class(plan: dict[str, list[str]], expected: float, quick: bool, measure: bool) -> int | None:
    """The class of the run in the machine queue (scheduler.py, «Order»), unless $CLIPFORGE_JOB_CLASS says another: a
    measurement goes last, and a focused run, which somebody waits for to go on, first, when it is known to be short:
    a guess of 30 s would pass everybody and then take minutes."""
    if measure:
        return 4
    short = not quick and all(plan.values()) and expected <= scheduler.SHORT_TEST_S
    return 1 if short and not timing.only_a_guess(plan, quick) else None
