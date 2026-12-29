"""scripts/agent_folder.py: when it says «do not open», what two folders are changing, and the folder it makes."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent_folder as af  # noqa: E402
import jobqueue as jq  # noqa: E402
import run_log  # noqa: E402
import scheduler  # noqa: E402


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True, text=True).stdout.strip()


def runs(count: int, waited: int = 0, **line) -> list[dict]:
    """`count` runs, of which the first `waited` stood five minutes in the queue; `line` goes to those too."""
    return [{"asked": 1000.0, "ran": 1300.0 if n < waited else 1001.0, "ended": 1400.0, **(line if n < waited else {})} for n in range(count)]


@pytest.mark.parametrize("log, waiting, at_work, room, words", [
    (runs(100, 5), [], ["a"], 5000, None),                              # the calm of 26/12/2026
    (runs(100, 6), [], ["a"], 5000, "6 de 100 (6%)"),
    (runs(3, 1), [], ["a"], 5000, None),                                # one run says nothing
    (runs(100, 60, fullS=299), [], ["a"], 5000, None),                  # they waited for a complete validation, as they should
    (runs(100, 11, cause="tempo", ran=1001.0), [], ["a"], 5000, "passaram do tempo"),
    (runs(100, 11, cause="teste", ran=1001.0), [], ["a"], 5000, None),     # a test somebody is still writing
    ([], ["api"], ["a"], 5000, "na fila"),
    ([], [], ["a", "b"], 5000, "escrevendo agora: 2"),
    ([], [], [], 900, "900 MiB"),
    ([], [], [], None, None)])
def test_the_signal(log, waiting, at_work, room, words):
    why, account = af.signal(log, waiting, at_work, room)
    assert len(account) == 5 and (words in why[0] if words else why == [])


def test_with_nobody_writing_the_last_hour_only_warns_and_what_happens_now_still_stops():
    log = runs(84, 7) + runs(20, 12, cause="tempo", ran=1001.0)                              # 7 of 84 waited, the red of the first day of use
    why, account = af.signal(log, [], [], 5000)
    assert why == [] and [("só aviso: ninguém está escrevendo" in line) for line in account] == [False, False, True, True, False]
    assert len(af.signal(log, [], ["a"], 5000)[0]) == 2
    assert [line.split(":")[0] for line in af.signal(log, ["api"], [], 900)[0]] == ["na fila há mais de 60 s", "memória livre até o limite da fila"]


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repository with the integration branch checked out in a folder, as a coordinator has it."""
    path = tmp_path / "repo"
    (path / "frontend" / "node_modules" / "pkg").mkdir(parents=True)
    for name, text in ((".gitignore", "node_modules/\n.claude/\ndata/\n"), ("frontend/package-lock.json", "{}"), ("a.md", "a\n"), ("b.md", "b\n"),
                       ("frontend/node_modules/pkg/index.js", "1")):
        (path / name).write_text(text, encoding="utf-8")
    git(path, "init", "-qb", "main")
    git(path, "add", ".")
    git(path, "commit", "-qm", "base")
    git(path, "worktree", "add", "-qb", "junta", str(path / ".claude/worktrees/junta"))
    monkeypatch.setattr(af, "ROOT", path)
    monkeypatch.setattr(af, "room", lambda: 5000)
    monkeypatch.setenv("CLIPFORGE_TEST_LOCK_DIR", str(tmp_path / "log"))
    monkeypatch.setenv("CLIPFORGE_SCHEDULER_DIR", str(tmp_path / "fila"))
    return path


def test_the_folder_is_born_with_what_git_ignores_and_without_the_files_of_the_user(repo, tmp_path, capsys):
    (repo / "data").mkdir()
    (repo / "data" / "x.db").write_text("x", encoding="utf-8")
    (repo / "rascunho.txt").write_text("x", encoding="utf-8")
    assert af.main(["--base", "junta"]) == 0 and not (repo / ".claude/worktrees/um").exists()
    assert af.main(["um", "--base", "junta"]) == 0
    new = repo / ".claude/worktrees/um"
    assert sorted(p.relative_to(new).as_posix() for p in new.rglob("*") if p.is_file()) == [
        ".git", ".gitignore", "a.md", "b.md", "frontend/node_modules/pkg/index.js", "frontend/package-lock.json"]
    assert git(new, "branch", "--show-current") == "um" and "pronta" in capsys.readouterr().out


def test_a_folder_just_opened_counts_and_who_insists_leaves_the_reason(repo, tmp_path, capsys):
    for name in ("um", "dois"):
        git(repo, "worktree", "add", "-qb", name, str(repo / ".claude/worktrees" / name), "junta")
    for name in ("um", "junta"):                                                             # the integration never counts
        (repo / ".claude/worktrees" / name / "a.md").write_text("x\n", encoding="utf-8")
    assert af.main(["--base", "junta"]) == 0
    (tmp_path / "log").mkdir()
    (tmp_path / "log" / af.OPENED).write_text(json.dumps({"folder": "dois", "at": time.time(), "commit": git(repo, "rev-parse", "HEAD")}) + "\n", encoding="utf-8")
    assert af.main(["tres", "--base", "junta"]) == af.RED and not (repo / ".claude/worktrees/tres").exists()
    assert "NÃO ABRA: escrevendo agora: 2" in capsys.readouterr().out
    assert af.main(["tres", "--base", "junta", "--anyway", "só lê"]) == 0
    line = af.opened_here(tmp_path / "log")[-1]
    assert (line["folder"], line["anyway"]) == ("tres", "só lê") and line["against"][0].startswith("escrevendo agora: 2")


def test_a_folder_that_ends_without_a_package_says_so(repo, capsys):
    (repo / "frontend/package-lock.json").write_text('{"outro": 1}', encoding="utf-8")       # what is installed is of another lock file
    assert af.main(["um", "--base", "junta"]) == 1 and "FALTA frontend/node_modules" in capsys.readouterr().out


def test_two_folders_in_the_same_file(repo, capsys):
    for name in ("um", "dois"):
        git(repo, "worktree", "add", "-qb", name, str(repo / ".claude/worktrees" / name), "junta")
    one, two = (repo / ".claude/worktrees" / name for name in ("um", "dois"))
    (one / "a.md").write_text("um\n", encoding="utf-8")
    git(one, "commit", "-qam", "um")
    (two / "a.md").write_text("dois\n", encoding="utf-8")                                    # not committed
    (two / "ação.md").write_text("n\n", encoding="utf-8")
    assert af.shared(af.folders(repo, "junta")) == {"a.md": ["dois", "um"]}
    assert af.main(["--base", "junta", "--files", "ação.md"]) == af.RED
    said = capsys.readouterr().out
    assert "atenção: a.md está mudando em dois e um" in said and "ação.md já está mudando em dois" in said
    git(repo / ".claude/worktrees/junta", "merge", "-q", "um")
    found = {folder.branch: folder.files for folder in af.folders(repo, "junta")}
    assert found == {"main": set(), "um": set(), "dois": {"a.md", "ação.md"}}                # delivered: only the other one is left


def test_who_waits_now_is_read_from_the_open_runs(tmp_path):
    log = run_log.Log(tmp_path, tmp_path, {"asked": time.time() - 90, "what": "api (um)", "suites": {}})
    assert af.in_line(tmp_path, time.time()) == ["api (um)"]
    log.case("api")
    assert run_log.alive(tmp_path)[0]["running"] == "api" and af.in_line(tmp_path, time.time()) == []
    log.end(0)
    assert run_log.alive(tmp_path) == []


def test_who_waits_for_the_machine_is_in_line_too_and_counts_once(tmp_path):
    log, queue, now, held = tmp_path / "log", scheduler.scheduler_dir() / "queue", time.time(), []

    def job(what: str, waited_s: float, state: str = "waiting") -> None:
        name, handle = jq.enqueue(queue, what, seniority_ns=int((now - waited_s) * 1e9))
        held.append((name, handle))
        (queue / name).with_suffix(".job.json").write_text(json.dumps({"schema": scheduler.TICKET_SCHEMA, "state": state, "description": what}), encoding="utf-8")

    run = run_log.Log(log, tmp_path, {"asked": now - 90, "what": "scripts (dois)", "suites": {}})
    try:
        job("chegou agora", 5)
        job("render que roda", 300, "running")
        assert af.in_line(log, now) == ["scripts (dois)"]
        job("render que espera", 300)
        job("scripts (dois)", 90)                       # the same run, in the queue of the tests and in the one of the machine
        assert af.in_line(log, now) == ["scripts (dois)", "render que espera"]
    finally:
        run.end(0)
        for name, handle in held:
            jq.release(queue, name, handle)


def test_a_branch_with_the_name_of_a_folder(repo):
    """28/12/2026: the branch `audio`, once the folder audio/ was born in it, stopped the program."""
    git(repo, "worktree", "add", "-qb", "som", str(repo / ".claude/worktrees/som"))
    git(repo, "worktree", "add", "-qb", "um", str(repo / ".claude/worktrees/um"), "som")
    (repo / ".claude/worktrees/um/som").mkdir()
    (repo / ".claude/worktrees/um/som/a.py").write_text("", encoding="utf-8")
    assert {f.branch: f.files for f in af.folders(repo, "som")}["um"] == {"som/a.py"}
