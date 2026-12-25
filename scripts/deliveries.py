"""Deliveries tested together (docs/index.html#entregas-juntas): of the `--changed --alone` runs that wait, the one whose
turn comes puts the changes of the others over its own copy and runs the suite they share once.

What each one may conclude:
- it passed: it passed for everybody, WITH the changes of the others. That is not the proof that each change works by
  itself, so the answer says so, with the files, and nothing goes to `passed/` under the content of who only waited;
- it failed: it says nothing about anybody. Who ran takes the others out and runs the suite again with its own change,
  and that is its result; the others run in their turn, each one by itself in that suite unless the fault was of who ran.

Each waiting run has a ticket here (jobqueue.enqueue: the system releases it when its process dies) and, beside it:
`.own` it started by itself, `.claim` who is testing it, `.answers` the suites that passed, `.apart` the ones it runs alone.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

for _folder in ("scheduler", "scripts"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / _folder))
import jobqueue as jq  # noqa: E402
from commit_checkout import put  # noqa: E402  (beside this file)

# What decides how the tests run, or was built from before the turn came: such a change is always tested by itself.
ALONE = re.compile(r"scheduler/|animation/|scripts/(?!tests/)|(.*/)?(conftest\.py|pytest\.ini|package(-lock)?\.json)$"
                   r"|(.*/)?[^/]*\.(csproj|props|targets|sln|slnx)$")
# Texts that every task edits. Two versions of one do not keep the runs apart in a suite that does not read them.
TEXT = re.compile(r"docs/|.*\.md$")
SIDE = (".own", ".claim", ".answers", ".apart")


def sha(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def _git(root: Path, *args: str) -> str | None:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, stdin=subprocess.DEVNULL)
    return None if done.returncode else done.stdout.decode("utf-8", "replace")


def changed_between(root: Path, old: str, new: str) -> set[str] | None:
    """The files that differ from `old` to the later commit `new`; None when neither comes from the other."""
    if old == new:
        return set()
    if _git(root, "merge-base", "--is-ancestor", old, new) is None:
        return None
    names = _git(root, "diff", "--name-only", "--no-renames", "-z", old, new)
    return None if names is None else {name for name in names.split("\0") if name}


def join(mine: dict, waiting: list[dict], reads, between) -> tuple[list[dict], str]:
    """(who goes with `mine`, the commit they are tested on). `reads(file)`: whether the suite looks at that file;
    `between(old, new)`: changed_between. A run that does not fit is left for its own turn."""
    team, base = [mine], mine["commit"]
    alone = lambda names: any(ALONE.match(name) for name in names)
    if alone(mine["files"]):
        return [], base
    for other in waiting:
        if alone(other["files"]) or any(
                member["files"][name] != other["files"][name] and (not TEXT.match(name) or reads(name))
                for member in team for name in member["files"].keys() & other["files"].keys()):
            continue
        newest = other["commit"] if between(base, other["commit"]) is not None else base
        moved = [between(member["commit"], newest) for member in (*team, other)]
        # the copy each one made is of whole files: over a commit that changed them too it would undo that commit
        if any(m is None or alone(m) or m & member["files"].keys() for m, member in zip(moved, (*team, other))):
            continue
        team.append(other)
        base = newest
    return team[1:], base


class Delivery:
    """The change this run was asked to test, seen by the others while it waits."""

    def __init__(self, home: Path, root: Path, about: dict, plan: dict[str, list[str]], poll: float = 1.0):
        self.home, self.root, self.poll = home, root, poll
        self.about = {**about, "root": str(root), "plan": plan}
        self.name, self._handle = jq.enqueue(home, json.dumps(self.about), "entregas")

    def close(self) -> None:
        for side in SIDE:
            self._side(self.name, side).unlink(missing_ok=True)
        jq.release(self.home, self.name, self._handle)

    def _side(self, name: str, kind: str) -> Path:
        return self.home / f"{name}{kind}"

    def _read(self, name: str, kind: str, empty):
        try:
            return json.loads(self._side(name, kind).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return empty

    def _write(self, name: str, kind: str, value) -> None:
        path = self._side(name, kind)
        temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        temporary.write_text(json.dumps(value), encoding="utf-8")
        for _ in range(50):
            try:
                os.replace(temporary, path)
                return
            except PermissionError:                     # Windows: somebody is reading it, for microseconds
                time.sleep(0.01)
        temporary.unlink(missing_ok=True)
        raise OSError(f"não consegui gravar {path}")

    @contextmanager
    def _alone(self):
        with open(self.home / "mesa.lock", "a+b") as handle:
            while not jq._try_lock(handle):
                time.sleep(0.02)
            try:
                yield
            finally:
                jq._unlock(handle)

    def _live(self) -> list[str]:
        return [ticket.name for ticket in jq.live_tickets(self.home, "entregas")]

    def _claimed(self, name: str, live: list[str]) -> bool:
        return self._read(name, ".claim", None) in live         # who dies lets go of the others

    def claimed(self) -> bool:
        return self._side(self.name, ".claim").exists() and self._claimed(self.name, self._live())

    def wait(self) -> None:
        while self.claimed():
            time.sleep(self.poll)

    def answers(self) -> dict[str, dict]:
        return self._read(self.name, ".answers", {})

    def start(self) -> bool:
        """This run has its turn: nobody takes it from here on. False when somebody is testing it right now."""
        with self._alone():
            if self._claimed(self.name, self._live()):
                return False
            self._write(self.name, ".own", True)
            return True

    def gather(self, suite: str, args: list[str], reads) -> "Team | None":
        with self._alone():
            live, waiting = self._live(), {}
            for name in live:
                if name == self.name or self._side(name, ".own").exists() or self._claimed(name, live) \
                        or suite in self._read(name, ".apart", []) or suite in self._read(name, ".answers", {}):
                    continue
                try:
                    about = json.loads((self.home / name).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if about["plan"].get(suite) == args and all(about[key] == self.about[key] for key in ("level", "worktree")):
                    waiting[name] = {**about, "name": name}
            if not waiting:
                return None
            others, base = join(self.about, list(waiting.values()), reads, lambda old, new: changed_between(self.root, old, new))
            for other in others:
                self._write(other["name"], ".claim", self.name)
        return Team(self, suite, others, base) if others else None


class Team:
    """The runs one suite is tested for, over the copy of the one that has the turn."""

    def __init__(self, mine: Delivery, suite: str, others: list[dict], base: str):
        self.mine, self.suite, self.others, self.base = mine, suite, others, base

    def files_but(self, name: str) -> list[str]:
        everyone = [{**self.mine.about, "name": self.mine.name}, *self.others]
        return sorted({file for one in everyone if one["name"] != name for file in one["files"]})

    @contextmanager
    def mounted(self):
        """The copy with every change in it; False when a file is not what its owner announced. Always put back."""
        root, about = self.mine.root, self.mine.about
        with tempfile.TemporaryDirectory(prefix="run-tests-entrega-") as saved:
            own = {name: Path(saved) / str(i) for i, name in enumerate(about["files"])}
            for name, place in own.items():
                if (root / name).is_file():
                    shutil.copyfile(root / name, place)
            try:
                if self.base != about["commit"] and _git(root, "checkout", "--quiet", "--force", "--detach", self.base) is None:
                    yield False
                    return
                # the last to take its copy has the newest version of a text they share
                for one in sorted([{**about, "name": self.mine.name}, *self.others], key=lambda one: one["taken"]):
                    for name in one["files"]:
                        put(own[name] if one["name"] == self.mine.name else Path(one["root"]) / name, root / name)
                        if sha(root / name) != one["files"][name]:
                            yield False
                            return
                yield True
            finally:
                for name in {name for one in self.others for name in one["files"]} - own.keys():
                    (root / name).unlink(missing_ok=True)
                if _git(root, "checkout", "--quiet", "--force", "--detach", about["commit"]) is None:
                    raise OSError(f"não consegui voltar a cópia {root} ao que era")
                for name, place in own.items():
                    put(place, root / name)

    def answer(self, record: dict) -> None:
        """It passed: each one hears it, with what else was in the copy."""
        for other in self.others:
            said = self.mine._read(other["name"], ".answers", {})
            self.mine._write(other["name"], ".answers", {**said, self.suite: {**record, "with": self.files_but(other["name"])}})
        self.let_go()

    def let_go(self) -> None:
        for other in self.others:
            self.mine._side(other["name"], ".claim").unlink(missing_ok=True)

    def keep_apart(self) -> None:
        """For good, even when the fault turns out to be mine: with a commit that fails by itself, those left would join
        and fail again each time, 7 runs for 4 deliveries. This way the worst is one run more than separate."""
        for other in self.others:
            if (self.mine.home / other["name"]).exists():
                known = set(self.mine._read(other["name"], ".apart", []))
                self.mine._write(other["name"], ".apart", sorted(known | {self.suite}))
