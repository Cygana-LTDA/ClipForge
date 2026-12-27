"""How many parts of a suite fit in the machine now, looked at again while they run (docs/index.html#suites-em-partes)."""
from __future__ import annotations

import os
import time
from collections import deque
from dataclasses import replace

import scheduler
import suite_map
from testrunner import common, execution, reserves

LOOK_S = 2.0                        # between two looks at the machine, like who waits in its queue
WINDOW_S = 6.0                      # what a look remembers, like the scheduler's: the mean of the CPU, the most of the memory
CPU_PATIENCE_S = 30.0               # a CPU that stays full only makes the tests slower: it holds one slot this long at most


class MachineRoom(execution.Room):
    """The slots that fit in the machine, looked at again while the suite runs: it starts with what fits, never less than
    one, and opens the others one at a time. One look at the start used to decide the whole run: with the CPU at 89% for
    half a second, pixelstudio ran in a single process, 512 s instead of 223 (25/12/2026).

    The memory is the limit, since without it the computer stops: the free memory counts even with nobody in the queue,
    because the user's programs are not there, and what this run may still take of what it declared counts as taken. No slot
    opens while a job of the machine queue waits for memory. The CPU only delays a slot, by its mean and for a while.
    A slot never closes: nothing is stopped, and the next part takes the place of the one that ended."""

    def __init__(self, suite: str, ticket: str = "", quick: bool = False, usage=None, clock=time.monotonic):
        super().__init__(1)
        self.suite, self.ticket, self.quick, self.clock = suite, ticket, quick, clock
        self.profile, self.most = scheduler.load_profile(), suite_map.SPLITS[suite].parts
        if usage is None:                           # `sample`: the CPU since the last look, not the highest of three
            usage = (scheduler.usage_reader(self.profile) if os.environ.get(scheduler.USAGE_ENV, "").strip()
                     else scheduler.UsageMonitor(self.profile.gpu_name_hint).sample)
        self.usage = usage
        self.seen: deque[tuple[float, float, float | None, float | None]] = deque()    # when, seconds it covers, CPU, memory of the others
        self.started = self.looked = self.busy_since = None

    def _see(self, mine_mib: float) -> scheduler.Usage:
        usage, now = self.usage(), self.clock()
        covers = now - self.looked if self.looked is not None else 0.5         # the first reading of the CPU takes this long
        others = None if usage.ram_used_mib is None else max(0.0, usage.ram_used_mib - mine_mib)
        self.looked = now
        self.seen.append((now, covers, usage.cpu_percent, others))
        while now - self.seen[0][0] >= WINDOW_S:
            self.seen.popleft()
        return replace(usage, cpu_percent=None, ram_used_mib=max((ram for *_, ram in self.seen if ram is not None), default=None))

    def _no_memory(self, slots: int, usage: scheduler.Usage) -> list[str]:
        """Why this many slots do not fit in the memory, by the rule of the machine queue (scheduler.admission)."""
        counted, arriving = [scheduler.Need(0, False, 0.0, 0.0, 0.0)], 0.0
        for job in scheduler.live_jobs(scheduler.scheduler_dir() / "queue"):
            if job.name == self.ticket:
                continue
            reason = (job.info or {}).get("waitReason")
            if job.state != "waiting" or not reason:
                counted.append(replace(job.need(self.profile), cpu_percent=0.0))
                if job.state != "running":          # it did not say what it lacks and may be starting: not in use yet
                    arriving += counted[-1].ram_mib
            elif "ram" in scheduler.wait_key(reason).split("+"):
                return [f"RAM: «{job.describe()}» já espera por ela na fila da máquina"]
        need = replace(reserves.at_once_need(self.suite, slots, self.profile, self.quick), cpu_percent=0.0)
        used = None if usage.ram_used_mib is None else usage.ram_used_mib + arriving
        return scheduler.admission(need, counted, replace(usage, ram_used_mib=used), self.profile)[1]

    def _no_cpu(self, more: int) -> list[str]:
        read = [(covers, cpu) for _, covers, cpu, _ in self.seen if cpu is not None]
        if not read:
            return []
        mean = sum(covers * cpu for covers, cpu in read) / sum(covers for covers, _ in read)
        if mean + more * suite_map.SPLITS[self.suite].cpu_percent < self.profile.cpu_limit:
            return []
        return [f"CPU: {mean:.0f}% em uso na média de {sum(covers for covers, _ in read):.1f} s".replace(".", ",")]

    def _take(self, slots: int) -> None:
        """The machine hears of it before the parts open."""
        scheduler.redeclare(self.ticket, reserves.at_once_need(self.suite, slots, self.profile, self.quick))
        self.open = slots

    def begin(self, parts: int, grows: bool = True) -> None:
        """`grows` False: a program that divides itself and cannot take one more later. The memory alone decides, since
        the CPU may only delay."""
        self.started, self.most = self.clock(), min(self.most, parts)
        usage, why, slots = self._see(0.0), [], self.most
        while slots > 1 and (lacks := self._no_memory(slots, usage) or (self._no_cpu(slots) if grows else [])):
            why, slots = why or lacks, slots - 1
        self._take(max(1, slots))
        common.say(f"{self.suite}: {self.open} parte(s) ao mesmo tempo, de {self.most} no máximo"
                   + (f" ({'; '.join(why)}{'; abro as outras quando couberem' if grows else ''})" if why else ""))

    def look(self, mine_mib: float = 0.0) -> None:
        now = self.clock()
        if self.open >= self.most or self.looked is not None and now - self.looked < LOOK_S:
            return
        usage, busy = self._see(mine_mib), self._no_cpu(1)
        self.busy_since = (now if self.busy_since is None else self.busy_since) if busy else None
        if busy and now - self.busy_since < CPU_PATIENCE_S or self._no_memory(self.open + 1, usage):
            return
        self.busy_since = None
        self._take(self.open + 1)
        common.say(f"{self.suite}: abri mais uma vaga aos {now - self.started:.0f} s, agora {self.open} de {self.most}"
                   + (f" ({'; '.join(busy)}, e isso só deixa os testes mais lentos)" if busy else ""))
