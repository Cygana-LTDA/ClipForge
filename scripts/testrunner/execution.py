"""Running the programs of the tests to their end: one step (run_process) or the parts of a suite side by side (run_parts),
with what they used (Peaks). It does not know what a suite is."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path

import run_log
from testrunner import common, process_tree

CTRL_C_GRACE_S = 5.0
LEFTOVER_GRACE_S = 2.0


class Room:
    """How many parts of a suite run at once. This one never changes."""

    def __init__(self, slots: int):
        self.open = slots

    def begin(self, parts: int, grows: bool = True) -> None:
        """The suite starts, with this many parts to run."""

    def look(self, mine_mib: float = 0.0) -> None:
        """Open one more slot if it fits. `mine_mib`: the memory the open parts have now."""


@dataclass
class Peaks:
    """What a suite used: the peaks a ceiling and a table row need."""
    commit_mib: float = 0.0             # committed memory of the tree (what the ceiling limits)
    working_set_mib: float = 0.0        # physical memory of the tree, sampled
    private_mib: float = 0.0            # the same without the pages processes share: what the machine really loses
    processes: int = 0                  # processes alive together, sampled
    total_processes: int = 0
    tests: int | None = None            # tests a focused run really ran, None when nobody counted
    new_tests_s: float = 0.0            # what the new tests of the changed files took (the budget of a phase)
    cpu_seconds: float = 0.0            # CPU time of the tree: its share of the machine even beside other work
    images: dict[str, set] = field(default_factory=dict)    # image name -> pids seen
    slots_mib: dict[int, float] = field(default_factory=dict)       # suite in parts: private_mib while this many slots were open
    settled: int = 0                    # the slots open when its first part ended
    case: run_log.Case | None = None    # what the log will say of the suite, and the file with all it prints

    def by_slots(self, at_once: int) -> dict[int, tuple[float, bool]]:
        """{slots: (memory, whether every part of the suite ran with this many open)}. A number of slots that lasted only a
        piece of the run may show that more memory is needed, never that less is enough."""
        if not self.slots_mib:
            return {at_once: (self.private_mib, True)}
        return {slots: (mib, slots == self.settled == max(self.slots_mib)) for slots, mib in self.slots_mib.items()}

    def sample(self, *trees: process_tree.ProcessTree) -> float:
        """The private memory of the trees now."""
        total = private = 0.0
        alive = 0
        for pid in (pid for tree in trees for pid in tree.pids()):
            info = process_tree.process_info(pid)
            if info is None:
                continue
            alive += 1
            total += info[1]
            private += info[2]
            self.images.setdefault(info[0], set()).add(pid)
        self.working_set_mib = max(self.working_set_mib, total)
        self.private_mib = max(self.private_mib, private)
        self.processes = max(self.processes, alive)
        return private


@contextmanager
def both_outputs(path: Path | None):
    """(where the step writes, None for this terminal; what to call now and then to bring the news to the terminal). The step
    writes to the file by itself, so what it printed is there even if this program dies, and nothing it leaves behind can hold
    a pipe open."""
    if path is None:
        yield None, lambda: None
        return
    with open(path, "ab") as log, open(path, "rb") as news:
        news.seek(0, os.SEEK_END)

        def show() -> None:
            if data := news.read():
                try:
                    sys.stdout.flush()
                    sys.stdout.buffer.write(data)
                    sys.stdout.flush()
                except OSError:                     # the reader closed the pipe, as in `say`
                    sys.stdout = open(os.devnull, "w", encoding="utf-8")
        try:
            yield log, show
        finally:
            show()


def run_process(cmd: list[str], cwd: Path, env: dict[str, str], ram_mib: int, peaks: Peaks, watch: tuple[Path, float] | None = None) -> int:
    """Run one step to its end inside its own tree. Ctrl+C gives the children a moment to print their
    summary (they got it too) and then kills the tree. `watch`: (file that gets a line at the end of each test, how many seconds
    it may stay the same); after that the step is ended. It is for node, whose own time limit does not stop a loop."""
    with both_outputs(peaks.case.output if peaks.case else None) as (log, show):
        return _run_process(cmd, cwd, env, ram_mib, peaks, log, show, watch)


def _run_process(cmd: list[str], cwd: Path, env: dict[str, str], ram_mib: int, peaks: Peaks, log, show, watch) -> int:
    tree = process_tree.ProcessTree(ram_mib)
    written, since = 0, time.monotonic()
    try:
        proc = tree.start(cmd, cwd, env, log)
        try:
            while proc.poll() is None:
                peaks.sample(tree)
                show()
                if watch and (now := size_of(watch[0])) != written:
                    written, since = now, time.monotonic()
                elif watch and time.monotonic() - since > watch[1]:
                    hung = f"nenhum teste acabou em {watch[1] / 60:.0f} min: um deles não tem fim, e encerrei a rodada"
                    common.say(hung)
                    if peaks.case:
                        peaks.case.hung = hung
                    tree.kill(1)
                time.sleep(0.25)
        except KeyboardInterrupt:
            try:
                proc.wait(timeout=CTRL_C_GRACE_S)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                pass
            tree.kill(130)
            raise
        end_tree(tree, peaks)
        return proc.returncode
    finally:
        if tree.proc is not None and tree.proc.poll() is None:
            tree.kill()
        tree.close()


def size_of(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:                     # before the first test ends
        return 0


def end_tree(tree: process_tree.ProcessTree, peaks: Peaks, who: str = "o passo") -> None:
    """The first process of the tree ended: end what it left behind and add what the tree used to `peaks`."""
    deadline = time.monotonic() + LEFTOVER_GRACE_S
    while tree.accounting()[1] and time.monotonic() < deadline:
        time.sleep(0.1)
    leftovers = [info[0] for info in map(process_tree.process_info, tree.pids()) if info]
    if leftovers:
        common.say(f"encerrando {len(leftovers)} processo(s) que {who} deixou para trás: "
                   f"{', '.join(sorted(set(leftovers)))}")
    tree.kill(0 if tree.proc.returncode == 0 else 1)
    peak = tree.peak_commit_mib() or 0.0
    if tree.ceiling_hit():
        if peaks.case:
            peaks.case.ceiling = True
        common.say(f"o teto de RAM de {tree.ram_mib} MiB recusou uma alocação: falhas de memória neste passo vêm dele. "
                   f"Se o uso for legítimo, suba com --ram-mib (ou {common.RAM_ENV}) e anote o pico")
        peak = min(peak, tree.ram_mib)      # Windows counts the refused request in the job's peak
    peaks.commit_mib = max(peaks.commit_mib, peak)
    peaks.total_processes += tree.accounting()[0]
    peaks.cpu_seconds += tree.cpu_seconds()


@dataclass
class Part:
    """One process of a suite that runs in parts."""
    name: str
    cmd: list[str]
    log: Path
    env: dict[str, str]
    quiet: bool = False                 # its log only matters when it fails


def run_parts(suite: str, parts: list[Part], at_once: Room | int, cwd: Path, ram_mib: int, peaks: Peaks) -> dict[str, int]:
    """{part: exit code}. The parts start in the order given, as many at once as the room has slots. Each one has a tree, a
    ceiling and a log of its own, printed whole when it ends; a part that fails does not stop the others, so one run shows
    every failure. A quiet one (the listing: small and short) runs beside them and never opens the room for one more.
    Whatever ends this function ends them all."""
    waiting, live, codes = list(parts), [], {}
    room = at_once if isinstance(at_once, Room) else Room(at_once)
    room.begin(sum(not part.quiet for part in parts))

    def ended(part: Part, code: int, seconds: float, used: Peaks) -> None:
        codes[part.name] = code
        if part.quiet and not code:
            return
        common.say(f"{suite}, {part.name}: {'ok' if not code else f'FALHOU (código {code})'} em {seconds:.0f} s, "
                   f"pico de {used.commit_mib:.0f} MiB. O registro dela:")
        try:
            print(text := part.log.read_text(encoding="utf-8", errors="replace"), flush=True)
            if peaks.case:
                peaks.case.add(f"--- {part.name}\n{text}\n")
        except OSError as error:
            common.say(f"sem registro: {error}")

    try:
        while waiting or live:
            while waiting and (waiting[0].quiet or sum(not part.quiet for part, *_ in live) < room.open):
                part = waiting.pop(0)
                tree, log = process_tree.ProcessTree(ram_mib), None
                try:
                    log = open(part.log, "wb")
                    tree.start(part.cmd, cwd, part.env, log)
                except OSError as error:
                    if log is not None:
                        log.close()
                    tree.close()
                    common.say(f"{suite}, {part.name}: NÃO COMEÇOU: {error}")
                    if peaks.case:
                        peaks.case.broken = f"{part.name} não começou: {error}"
                    codes[part.name] = 1
                    continue
                live.append((part, tree, log, time.monotonic()))
            mine = peaks.sample(*(tree for _, tree, _, _ in live))
            peaks.slots_mib[room.open] = max(peaks.slots_mib.get(room.open, 0.0), mine)
            peaks.commit_mib = max(peaks.commit_mib, sum(tree.peak_commit_mib() or 0.0 for _, tree, _, _ in live))
            for item in [item for item in live if item[1].proc.poll() is not None]:
                part, tree, log, started = item
                seconds, used = time.monotonic() - started, Peaks(case=peaks.case)
                end_tree(tree, used, part.name)
                live.remove(item)
                tree.close()
                log.close()
                peaks.total_processes += used.total_processes
                peaks.cpu_seconds += used.cpu_seconds
                peaks.settled = peaks.settled or (0 if part.quiet else room.open)
                ended(part, tree.proc.returncode, seconds, used)
            if waiting:
                with suppress(OSError):             # a look that fails opens nothing, and the parts go on
                    room.look(mine)
            if live:
                time.sleep(0.25)
    except KeyboardInterrupt:
        deadline = time.monotonic() + CTRL_C_GRACE_S            # they got it too: a moment to stop by themselves
        while time.monotonic() < deadline and any(tree.proc.poll() is None for _, tree, _, _ in live):
            time.sleep(0.1)
        raise
    finally:
        for _, tree, log, _ in live:
            tree.kill(130)
            tree.close()
            log.close()
    return codes
