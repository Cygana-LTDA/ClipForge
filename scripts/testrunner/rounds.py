"""One run from the queue to the last line it prints: what passed already, who else waits for the same suites, the lane, the
turn in the machine and the suites one after the other. The request comes ready from run_tests.py; the rules of each step
are in the parts it calls (docs/index.html#fila-recursos, «Suítes de teste»)."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
import time
from contextlib import ExitStack, suppress
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import changed_tests
import deliveries
import full_alone
import jobqueue as jq
import run_log
import scheduler
import suite_map
import time_limit
from testrunner import (builds, commands, common, execution, kept_results, lanes, machine_turns, new_tests, outputs, rendering, reporting, reserves, rooms,
                        suite_run, timing)

WATCH_FROM_S = 120          # a run foreseen to be this long tells how to know of a failure before its end


@dataclass
class Request:
    """What was asked for, already checked."""
    options: argparse.Namespace
    args: list[str]                                         # what goes to the tool of the suite
    plan: dict[str, list[str]]                              # {suite: its arguments}
    files: list[str] = field(default_factory=list)          # --changed: what changed
    touched: list[str] = field(default_factory=list)        # --changed: the render suites that it leaves for --full
    no_rule: list[str] = field(default_factory=list)        # --changed: files that no rule knows
    others: list[str] = field(default_factory=list)         # --changed with paths: what else is not committed
    left_out: str = ""                                      # --full: what this machine lacks for the render suites
    python: str | None = None                               # of the pytest steps; None when there is none
    python_for_env: str | None = None                       # of the C# tests that call the real scripts
    report_dir: Path | None = None                          # --measure


def say_no_rule(files: list[str]) -> None:
    common.say(f"NADA testou {common.some(files)}: nenhuma regra conhece esse caminho. Rode a suíte dele pelo nome e peça a regra a quem "
               "cuida de scripts/suite_map.py (CHANGE_RULES, ou NO_SUITE se for só texto)")


def inside_another() -> bool:
    """Whether this run is inside the turn of another one, or measured."""
    return bool(os.environ.get(common.HELD_ENV, "").strip()) or scheduler.measuring_tree() is not None


@dataclass
class Phase:
    """The suites that share one turn in the machine."""
    plan: dict[str, list[str]]
    e2e: bool
    ram_mib: int
    reuse: kept_results.Reuse


@dataclass
class Turn:
    """What a phase got from the queues, for each suite that runs in it."""
    phase: Phase
    lane: str
    parts: dict[str, int]           # the suites that run in parts, with the slots that they declare
    env: dict[str, str]
    counter: Path                   # where the tests write how many --changed left out
    state: kept_results.TreeState | None        # the checkout as the next suite will see it; None when nothing is kept


class Round:
    def __init__(self, request: Request):
        """Raises UsageError; from here on every run leaves its line in the log."""
        self.request, self.options, self.plan = request, request.options, request.plan
        options, plan = self.options, self.plan
        what = "--changed: " if options.changed else "--full: " if options.full else ""
        origin = os.environ.get(common.ORIGIN_ENV, "")
        self.description = (f"{what}{' '.join(plan)}{' -- ' + ' '.join(request.args) if request.args else ''} "
                            f"({common.ROOT.name if not origin else f'{Path(origin).name}, em cópia'})")
        self.env = common.child_env(request.python_for_env)
        self.first = self.env.pop(common.FIRST_ENV, "") == "1"       # of this run, not of the ones its tests start
        for name in (common.ORIGIN_ENV, changed_tests.BASE_ENV):
            self.env.pop(name, None)
        if self.first:
            self.description = f"{common.FIRST_LABEL} {self.description}"
        self.about = self.env.pop(common.DELIVERY_ENV, "")
        # the suites that render run last, in a machine turn of their own: the others keep fitting beside a render
        groups = (set(suite_map.SUITES) - suite_map.RENDER_SUITES, suite_map.RENDER_SUITES - suite_map.GPU_SUITES, suite_map.GPU_SUITES)
        shares = [(part, rendering.end_to_end(part)) for part in ({s: a for s, a in plan.items() if s in group} for group in groups) if part]
        ceilings = [common.ram_ceiling(options.ram_mib, e2e) for _, e2e in shares]
        self.mode = "focada" if request.args else "completa" if options.full else "rapida" if options.changed else ""
        self.results: dict[str, int] = {}
        self.counts: list[int | None] = []
        self.reused: set[str] = set()
        self.together: set[str] = set()
        self.deselected = 0
        self.new_tests_s = 0.0
        self.asked_ns = time.time_ns()
        self.ran_at: list[float] = []
        self.nothing_ran: list[str] = []
        # a measurement wants the run itself; an end-to-end switch depends on the GPU and on files outside the tree
        may_reuse = not rendering.e2e_switch_on() and any(kept_results.Reuse.allowed(s, a) for s, a in plan.items())
        identity = kept_results.tools_identity(request.python_for_env, self.env) if may_reuse else {}
        self.phases = [Phase(part, e2e, ram, kept_results.Reuse(
            identity, options.changed, ram, read=may_reuse and not options.no_reuse and request.report_dir is None and not e2e,
            write=may_reuse and not e2e)) for (part, e2e), ram in zip(shares, ceilings)]
        self.delivery: deliveries.Delivery | None = None
        self.said_expected = False
        foreseen = {"expected": round(timing.expected_seconds(plan, options.changed), 1), "guess": timing.only_a_guess(plan, options.changed)}
        self.log = run_log.Log(common.lock_dir(), common.ROOT, {
            "asked": round(self.asked_ns / 1e9, 1), "ran": None, "ended": None, "lane": reserves.lane_of(plan, foreseen["expected"])[0],
            "first": self.first, **foreseen, "what": self.description[:200], "suites": {}, "together": [], "reused": [],
            "where": run_log.where(common.ROOT, origin)})

    # --- what already has an answer -------------------------------------------------------------

    def waiting(self) -> dict[str, list[str]]:
        return {name: focused for name, focused in self.plan.items() if name not in self.results}

    def exit_code(self) -> int:
        if code := next((code for code in self.results.values() if code), 0):
            return code
        if self.counts and not any(count is None or count for count in self.counts) and not self.reused:
            return common.NO_TEST_FOUND
        return common.NO_RULE if self.request.no_rule else 0

    def take_answers(self) -> None:
        for name, record in self.delivery.answers().items():
            if name in self.plan and name not in self.results:
                kept_results.say_together(name, record)
                self.results[name] = 0
                self.together.add(name)
                self.deselected += record["deselected"]

    def called(self) -> bool:
        """Whether there is something better than waiting for the turn: somebody tests my change, or has."""
        return self.delivery.claimed() or bool(self.delivery.answers().keys() - self.results.keys())

    def take_what_passed(self) -> None:
        state = kept_results.tree_state() if any(phase.reuse.read for phase in self.phases) else None
        answers = None if self.options.full else lambda test: new_tests.answers_for(new_tests.by_name(test), self.asked_files())
        for phase in self.phases:
            for name, focused in phase.plan.items():
                if name not in self.results and (record := phase.reuse.find(name, focused, state, answers)):
                    kept_results.say_reused(name, record)
                    self.results[name] = 0
                    self.reused.add(name)
                    self.deselected += int(record.get("deselected") or 0)

    # --- the queues -----------------------------------------------------------------------------

    def run(self) -> int:
        """The exit code. Whatever ends the run, its line goes to the log."""
        stopped_by, problem, company = "", "", ExitStack()
        try:
            self.take_what_passed()
            if len(self.results) < len(self.plan) and not inside_another():
                if waited := company.enter_context(full_alone.door(common.lock_dir(), self.options.full, common.say)):
                    self.log.line["fullS"] = round(waited, 1)
                    self.take_what_passed()
            if broken := self.compile_ahead():
                return broken
            if self.about and self.options.changed and len(self.results) < len(self.plan):
                self.delivery = deliveries.Delivery(
                    common.lock_dir() / "entregas", common.ROOT,
                    {**json.loads(Path(self.about).read_text(encoding="utf-8")), "level": f"rapida {self.phases[0].ram_mib}"}, self.waiting())
            while waiting := self.waiting():
                if self.delivery is not None:
                    if self.delivery.claimed():
                        common.say("outra rodada está testando a minha mudança junto com a dela: espero a resposta fora da fila")
                        self.delivery.wait()
                    known = len(self.results)
                    self.take_answers()
                    if len(self.results) != known:
                        continue
                self.take_the_lane(waiting)
        except KeyboardInterrupt:
            common.say("interrompido: a árvore de processos foi encerrada")
            stopped_by = run_log.STOPPED
            return 130
        except Exception as error:
            stopped_by, problem = run_log.RUNNER, run_log.first_line(f"{type(error).__name__}: {error}", common.ROOT)
            raise
        finally:
            company.close()
            if self.delivery is not None:
                self.delivery.close()
            self.write_the_log(stopped_by, problem)
        return self.say_the_end()

    def compile_ahead(self) -> int:
        """The exit code of a build that failed before the queue, or 0. Inside the turn of another run, or measured, it
        compiles where it always did."""
        waiting = self.waiting()
        if self.request.report_dir is not None or not waiting or inside_another():
            return 0
        lane = reserves.lane_of(waiting, timing.expected_seconds(waiting, self.options.changed))[0]
        broken = outputs.compile_first(waiting, lane, self.env, self.phases[0].ram_mib, log=self.log)
        if not broken:
            return 0
        self.results |= broken
        common.say(f"{', '.join(broken)}: não compila. Parei antes da fila e nenhum teste rodou")
        return next(iter(broken.values()))

    def take_the_lane(self, waiting: dict[str, list[str]]) -> None:
        """One turn in the lane, with the phases that still have something to run. It leaves without running when somebody
        else is testing the same change."""
        changed = self.options.changed
        expected = timing.expected_seconds(waiting, changed)
        lane, short = reserves.lane_of(waiting, expected)
        guess = timing.only_a_guess(waiting, changed)
        if not self.said_expected and any(waiting.values()):
            common.say(f"tempo previsto: {expected:.0f} s" + (", só um palpite, porque há teste pedido que nunca rodou aqui: não passa à frente de quem espera" if guess else ""))
            if expected >= WATCH_FROM_S:
                common.say("para saber de uma falha na hora, ligue o vigia: python scripts/run_log.py --watch")
            self.said_expected = True
        short = short and not guess             # what nobody timed does not pass ahead as a short run
        light = reserves.light_ram_mib(waiting, expected) if lane == common.LIGHT else None
        with suppress(jq.Left), lanes.test_turn(self.description, short, lane, first=self.first, asked_ns=self.asked_ns,
                                                leave=self.called if self.delivery is not None else None) as ticket, \
                lanes.lane_for_who_waits(ticket, lane, self.description) as machine_given:
            if self.delivery is not None:
                self.take_answers()
            self.take_what_passed()             # the run this one waited for may have been the same
            for phase in self.phases:
                todo = {name: focused for name, focused in phase.plan.items() if name not in self.results}
                if todo and not self.take_the_machine(phase, todo, lane, light, ticket, machine_given):
                    break                       # who got the machine first is testing my change: its answer comes sooner

    def take_the_machine(self, phase: Phase, todo: dict[str, list[str]], lane: str, light: int | None, ticket: str, machine_given) -> bool:
        """Runs the phase in one turn of the machine. False when it left for somebody who is testing the same change."""
        changed = self.options.changed
        # the first word is the suite (its row in the table); the whole label keys the history
        stage = f"{next(iter(todo)) if len(todo) == 1 else '+'.join(todo)} {self.mode}".strip()
        heavy = rendering.takes_heavy_lock(todo)
        place = machine_turns.heavy_place if heavy else machine_turns.machine_place
        # it enters the queue with one slot, and declares each other one when it opens (rooms.MachineRoom)
        parts = {name: 1 for name, focused in todo.items() if commands.splits(name, focused)}
        seconds = timing.expected_seconds(todo, changed)
        with place(self.description, stage, estimate_s=seconds,
                   job_class=reserves.job_class(todo, seconds, changed, self.options.measure),
                   guess=timing.only_a_guess(todo, changed),
                   **({"need": scheduler.Need(0, False, light, 0.0, 0.0)} if light is not None
                      else reserves.machine_need(todo, phase.e2e, parts, changed))) as granted, \
                tempfile.TemporaryDirectory(prefix="run-tests-") as scratch:
            if self.delivery is not None:
                if not self.delivery.start():
                    return False
                self.take_answers()
                todo = {name: focused for name, focused in todo.items() if name not in self.results}
            machine_given(True)
            ticket_env = {common.HELD_ENV: ticket}
            if heavy:
                ticket_env |= {scheduler.HELD_ENV: granted[0], scheduler.MEASURE_HELD_ENV: str(granted[1])}
                # the integration test would write into the main checkout of a worktree
                self.env.setdefault(new_tests.RENDER_OUT_ENV, str(
                    common.ROOT / "artifacts" / "test-runs" / f"{datetime.now():%Y%m%d-%H%M%S}-animation-integration"))
            else:
                ticket_env[scheduler.HELD_ENV] = granted
            counter = Path(scratch) / "deselected"
            if changed:
                ticket_env[common.DESELECTED_ENV] = str(counter)
                ticket_env["PYTHONPATH"] = os.pathsep.join(
                    p for p in [str(common.ROOT / "scripts"), os.environ.get("PYTHONPATH", "")] if p)
            self.ran_at.append(time.time())
            self.log.line.setdefault("machine", machine_turns.machine_now(ticket_env[scheduler.HELD_ENV]))
            turn = Turn(phase, lane, parts, ticket_env, counter, kept_results.tree_state() if phase.reuse.write else None)
            for name, focused in todo.items():
                record = self.run_together(turn, name, focused) or self.run_one(turn, name, focused)
                self.results[name] = record["code"]
                self.log.ended(name, record["code"])
                self.counts.append(record["tests"])
                self.new_tests_s += record["newTestsS"]
                self.deselected += record["deselected"]
        machine_given(False)
        return True

    # --- one suite ------------------------------------------------------------------------------

    def asked_files(self) -> list[str]:
        return self.request.files if self.options.changed and self.options.suites else []

    def run_one(self, turn: Turn, name: str, focused: list[str], of_all: list[str] | None = None) -> dict:
        """The suite over the copy as it is now; its result goes to who runs and to `passed/`. `of_all`: the
        files of all the deliveries that are together in the copy."""
        changed, files, reuse, before = self.options.changed, self.request.files, turn.phase.reuse, turn.state
        asked = of_all or self.asked_files()
        turn.counter.unlink(missing_ok=True)
        traces = turn.counter.with_name(f"git-{name}")
        traces.mkdir(exist_ok=True)
        started = time.monotonic()
        peaks = execution.Peaks(case=self.log.case(name))
        peaks.case.tree = before.short if before else ""
        ticket = turn.env[scheduler.HELD_ENV]
        room = rooms.MachineRoom(name, ticket, changed) if name in turn.parts else execution.Room(1)
        with outputs.output_folder(name, turn.lane) as folder:
            compiled = builds.compiles(name, folder)
            try:
                code = suite_run.run_suite(name, focused, self.request.python, turn.phase.ram_mib,
                                           {**self.env, **turn.env, kept_results.GIT_TRACE: str(traces)}, self.request.report_dir,
                                           quick=changed, lane=folder, peaks=peaks, at_once=room, touched=files,
                                           mine=None if self.options.full else lambda test: new_tests.answers_for(test, asked))
            except KeyboardInterrupt:       # it still may have shown that more is needed
                peaks.case.stopped, self.results[name] = True, 130
                for slots, (used, _) in peaks.by_slots(room.open).items():
                    reserves.keep_peak(name, focused, changed, used, False, compiled, slots)
                raise
            finally:
                scheduler.note_peak(peaks.private_mib)
                reserves.warn_over(name, focused, room.open, peaks.private_mib, ticket)
        seconds = time.monotonic() - started
        if peaks.tests == 0:
            self.nothing_ran.append(name)
        else:                               # a filter that found nothing took no time
            reserves.keep_seconds(name, focused, changed, seconds, code, peaks.commit_mib, peaks.private_mib, compiled,
                                  100 * peaks.cpu_seconds / seconds / (os.cpu_count() or 1) if seconds else 0.0,
                                  slots=peaks.by_slots(room.open))
        skipped = sum(int(n) for n in turn.counter.read_text().split()) if turn.counter.exists() else 0
        after = kept_results.tree_state() if reuse.write else None
        # nothing ran: there is nothing to reuse
        if peaks.tests != 0 or code:
            reuse.keep(name, focused, before, after, code, seconds, skipped, kept_results.asked_this_repository(traces), tuple(peaks.case.warned))
        turn.state = after
        return {"code": code, "tests": peaks.tests, "newTestsS": peaks.new_tests_s, "seconds": round(seconds, 1),
                "deselected": skipped, "finished": time.time()}

    def run_together(self, turn: Turn, name: str, focused: list[str]) -> dict | None:
        """The same suite for who else waits for it (deliveries.py); None when it proved nothing."""
        look = lambda: kept_results.tree_state() if turn.phase.reuse.write else None
        team = self.delivery and self.delivery.gather(name, focused, lambda file: name in suite_map.plan_changed([file])[0])
        if not team:
            return None
        mine, record = self.delivery.name, None
        try:
            with team.mounted() as ready:
                if ready:
                    common.say(f"{name}: {len(team.others) + 1} entregas numa rodada só. Junto com a minha: {common.some(team.files_but(mine))}")
                    turn.state = look()
                    record = self.run_one(turn, name, focused, team.files_but(""))
            if record and not record["code"]:
                team.answer(record)
                self.together.add(name)
                kept_results.say_together(name, {**record, "with": team.files_but(mine)})
                return record
            common.say(f"{name}: " + ("falhou com as entregas juntas, o que não diz de quem é: rodo de novo só com a minha"
                                      if record else "as entregas não couberam numa cópia só: rodo a minha sozinha"))
            team.keep_apart()
            team.let_go()                   # they need not wait for the second run
            turn.state = look()
            return self.run_one(turn, name, focused)
        finally:
            team.let_go()
            turn.state = look()             # what the next suite will see

    # --- the end --------------------------------------------------------------------------------

    def write_the_log(self, stopped_by: str, problem: str) -> None:
        code = {run_log.STOPPED: 130, run_log.RUNNER: 1}.get(stopped_by) or self.exit_code()
        late = {name: sorted(case.warned) for name, case in self.log.cases.items() if case.warned}
        why = self.log.end(code, stopped_by or (run_log.NO_RULE if code == common.NO_RULE else ""), new_tests.changed_in_this_branch,
                           ran=round(self.ran_at[0], 1) if self.ran_at else None,
                           ended=round(time.time(), 1), suites=self.results, together=sorted(self.together), reused=sorted(self.reused),
                           **({"nothingRan": self.nothing_ran} if self.nothing_ran else {}),
                           **({"slowOfOthers": late} if late else {}), **({"error": problem} if problem else {}))
        for name, found in why.items():
            common.say(f"{name}: {run_log.CAUSES[found['cause']]}" + (f". A saída inteira fica por 7 dias em {common.lock_dir() / found['output']}" if "output" in found else ""))

    def say_the_end(self) -> int:
        request, options = self.request, self.options
        self.results = {name: self.results[name] for name in self.plan}
        if options.changed or options.full:
            reporting.summarize(self.results, self.plan, self.deselected, options.changed, self.reused, request.left_out, request.touched, self.together, self.nothing_ran)
        if late := [test for case in self.log.cases.values() for test in case.warned]:
            common.say(f"aviso: {len(late)} teste(s) de outra mudança acima do limite de tempo, que não reprovam esta rodada e reprovam o --full: {common.some(late)}")
        if self.new_tests_s > time_limit.PHASE_BUDGET_S:
            common.say(f"aviso: os testes novos destes arquivos somam {self.new_tests_s:.0f} s; o orçamento de uma fase é "
                       f"{time_limit.PHASE_BUDGET_S} s (docs/index.html#tempo-dos-testes-novos). Não reprova")
        code = self.exit_code()
        if any(self.results.values()) and request.others:
            common.say(f"há {len(request.others)} arquivo(s) mexido(s) fora dos caminhos que você passou, que podem ser a causa: {common.some(request.others)}")
        if code == common.NO_TEST_FOUND and not any(self.results.values()):
            common.say("nenhum teste rodou. Isto não é um «ok»")
        elif request.no_rule:
            say_no_rule(request.no_rule)
        return code
