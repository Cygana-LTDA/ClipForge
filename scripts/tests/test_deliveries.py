"""Tests for the deliveries tested together (scripts/deliveries.py): who may go with whom, and what each one hears."""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from functools import partial
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import deliveries  # noqa: E402
import run_tests  # noqa: E402
from testrunner import common, kept_results, lanes, suite_run  # noqa: E402
import run_log  # noqa: E402
import suite_map  # noqa: E402
from test_run_tests import own_rules  # noqa: E402,F401


# --- who goes with whom -------------------------------------------------------------------------

def one(commit: str = "c1", **files: str) -> dict:
    return {"commit": commit, "files": {name.replace("__", "/").replace("_", "."): sha for name, sha in files.items()}}


def fits(mine: dict, *waiting: dict, reads=(), moved=()) -> tuple[list[int], str]:
    """History c1 -> c2 -> c3; `moved` is what every commit changed. x1 is of another branch."""
    def between(old, new):
        return set() if old == new else set(moved) if old[0] == new[0] and old < new else None
    team, base = deliveries.join(mine, list(waiting), lambda name: name in reads, between)
    return [next(i for i, w in enumerate(waiting) if w is t) for t in team], base


def test_different_files_go_together_and_two_versions_of_one_do_not():
    assert fits(one(a_py="1"), one(b_py="1"), one(a_py="1", c_py="1"), one(a_py="2"), one(b_py="2")) == ([0, 1], "c1")
    # the text that every task edits, unless the suite reads it
    doc = {"docs__index_html": "1"}, {"docs__index_html": "2"}
    assert fits(one(a_py="1", **doc[0]), one(b_py="1", **doc[1])) == ([0], "c1")
    assert fits(one(a_py="1", **doc[0]), one(b_py="1", **doc[1]), reads=("docs/index.html",)) == ([], "c1")


def test_what_changes_how_the_tests_run_is_tested_by_itself():
    for name in ("scripts/run_tests.py", "scheduler/jobqueue.py", "animation/src/a.ts", "conftest.py", "frontend/package.json", "backend/A.csproj"):
        only = {"commit": "c1", "files": {name: "1"}}
        assert fits(one(a_py="1"), only) == ([], "c1") == fits(only, one(a_py="1")), name
    assert fits(one(a_py="1"), {"commit": "c1", "files": {"scripts/tests/test_x.py": "1"}}) == ([0], "c1")


def test_another_commit_only_when_it_changed_nothing_of_theirs():
    assert fits(one("c1", a_py="1"), one("c3", b_py="1"), one("c2", c_py="1"), moved=("z.py",)) == ([0, 1], "c3")
    assert fits(one("c3", a_py="1"), one("c1", b_py="1"), moved=("z.py",)) == ([0], "c3")
    assert fits(one("c1", a_py="1"), one("c2", b_py="1"), moved=("a.py",)) == ([], "c1")        # mine would undo that commit
    assert fits(one("c2", a_py="1"), one("c1", b_py="1"), moved=("b.py",)) == ([], "c2")
    assert fits(one("c1", a_py="1"), one("c2", b_py="1"), moved=("scheduler/x.py",)) == ([], "c1")
    assert fits(one("c1", a_py="1"), one("x1", b_py="1")) == ([], "c1")


# --- the runs, with a repository of three files -------------------------------------------------

def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """A copy where my change is, as `--alone` leaves it, and other(name, files) -> a run that waits with its own."""
    mine = tmp_path / "minha"
    mine.mkdir()
    for name in ("a.txt", "b.txt"):
        (mine / name).write_text("1")
    git(mine, "init", "-q")
    git(mine, "config", "core.autocrlf", "false")
    git(mine, "add", ".")
    git(mine, "commit", "-qm", "x")
    commit = git(mine, "rev-parse", "HEAD")
    parts = [run_tests, *(part for name, part in sys.modules.items() if name.startswith("testrunner."))]
    for function in [f for part in parts for f in vars(part).values() if common.ROOT in (getattr(f, "__defaults__", None) or ())]:
        monkeypatch.setattr(function, "__defaults__", tuple(mine if d == common.ROOT else d for d in function.__defaults__))
    monkeypatch.setattr(common, "ROOT", mine)
    monkeypatch.setattr(suite_map, "SUITES", {"amostra": (suite_map.Step("npm", "test"),)})
    own_rules(monkeypatch, (r".*\.txt$", {"amostra": None}))
    monkeypatch.setattr(kept_results, "tools_identity", lambda *_: {})
    # as run_tests.tree_state sees this folder, without its dozen Git processes
    monkeypatch.setattr(kept_results, "tree_state", lambda: kept_results.TreeState(
        repr([(p.name, p.read_text()) for p in sorted(mine.glob("*.txt"))]), "", ""))
    # the suite: it fails when the numbers of the copy add up to 10
    monkeypatch.setattr(suite_run, "run_suite", lambda *_, **__: print("rodou") or int(
        sum(int((mine / name).read_text()) for name in ("a.txt", "b.txt")) >= 10))
    waiting = []

    def about(root: Path, files: dict[str, str]) -> dict:
        root.mkdir(exist_ok=True)
        for name, text in files.items():
            (root / name).write_text(text)
        return {"commit": commit, "worktree": "w", "taken": time.time(), "files": {name: deliveries.sha(root / name) for name in files}}

    def other(name: str, **files: str) -> deliveries.Delivery:
        said = about(tmp_path / name, {f"{key}.txt": text for key, text in files.items()})
        waiting.append(deliveries.Delivery(common.lock_dir() / "entregas", tmp_path / name,
                                           {**said, "level": f"rapida {common.ram_ceiling(None, False)}"}, {"amostra": []}, poll=0.05))
        return waiting[-1]

    def run(**files: str) -> int:
        texts = {f"{key}.txt": text for key, text in files.items()}
        paper = tmp_path / "entrega.json"
        paper.write_text(json.dumps(about(mine, texts)))
        monkeypatch.setenv(common.DELIVERY_ENV, str(paper))
        return run_tests.main(["--changed", *texts])
    yield run, other, mine
    for left in waiting:
        left.close()


def test_what_passes_together_answers_everybody_and_says_with_what(desk, capfd):
    run, other, mine = desk
    beta = other("beta", b="2", c="7")
    assert run(a="3") == 0
    out = capfd.readouterr().out
    assert out.count("rodou") == 1 and "PASSOU JUNTO" in out and "b.txt, c.txt" in out and "não prova a sua mudança sozinha" in out
    answer = beta.answers()["amostra"]
    assert answer["with"] == ["a.txt"] and answer["code"] == 0 and not beta.claimed()
    # my copy is mine again, and what is kept is only what was in the copy that ran
    assert ((mine / "a.txt").read_text(), (mine / "b.txt").read_text(), (mine / "c.txt").exists()) == ("3", "1", False)
    assert run(a="3") == 0 and "REAPROVEITADO" not in capfd.readouterr().out


def test_a_failure_together_is_of_nobody_until_each_one_runs_alone(desk, capfd):
    run, other, mine = desk
    guilty = other("beta", b="50")
    assert run(a="3") == 0
    out = capfd.readouterr().out
    assert out.count("rodou") == 2 and "não diz de quem é" in out and "PASSOU JUNTO" not in out
    assert guilty.answers() == {} and not guilty.claimed() and guilty.start()
    assert (mine / "b.txt").read_text() == "1"


def test_nobody_fails_together_twice(desk, capfd):
    run, other, _ = desk
    innocent = other("beta", b="2")
    assert run(a="50") == 1 and capfd.readouterr().out.count("rodou") == 2
    assert innocent.answers() == {} and not innocent.claimed()
    assert run(a="60") == 1 and capfd.readouterr().out.count("rodou") == 1     # the other one runs alone from here on


def test_who_is_being_tested_waits_out_of_the_queue_and_is_free_when_the_other_dies(tmp_path):
    level = {"level": "x", "worktree": "w", "taken": 0}
    first, second = (deliveries.Delivery(tmp_path, tmp_path, {**level, **one(**{f"{n}_py": "1"})}, {"s": []}) for n in "ab")
    assert first.start()
    team = first.gather("s", [], lambda name: False)
    assert [o["name"] for o in team.others] == [second.name] and second.claimed() and not second.start()
    assert second.gather("s", [], lambda name: False) is None               # nobody is taken twice
    first.close()                                                           # as when its process dies
    assert not second.claimed() and second.start()
    second.close()
    assert not list(tmp_path.glob("*.ticket*"))


def test_who_waits_leaves_the_queue_with_the_answer(desk, monkeypatch, capfd):
    run, other, _ = desk
    monkeypatch.setattr(lanes, "test_turn", partial(turn := lanes.test_turn, poll=0.05))
    monkeypatch.setattr(deliveries.Delivery.__init__, "__defaults__", (0.05,))
    leader = other("lider", b="2")
    assert leader.start()

    def test_mine_too() -> None:
        while (team := leader.gather("amostra", [], lambda name: False)) is None:
            time.sleep(0.02)
        time.sleep(0.2)                                                     # its suite runs
        team.answer({"code": 0, "seconds": 9, "deselected": 0, "finished": time.time()})
    with turn("a rodada do líder", False):                                  # the lane is not free before I have my answer
        (thread := threading.Thread(target=test_mine_too)).start()
        assert run(a="3") == 0
    thread.join()
    out = capfd.readouterr().out
    assert "rodou" not in out and "espero a resposta fora da fila" in out and "Também estavam na cópia: b.txt" in out
    assert json.loads((common.lock_dir() / run_log.FILE).read_text(encoding="utf-8"))["together"] == ["amostra"]
