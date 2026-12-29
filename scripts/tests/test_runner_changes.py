"""testrunner/changes.py: what changed, as Git tells it."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import changes, common  # noqa: E402
from runner_support import git  # noqa: E402


def test_changed_reads_git_status_and_falls_back_to_the_branch(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    (repo / "a.py").write_text("1\n", encoding="utf-8")
    (repo / "b.py").write_text("1\n" * 20, encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "x")
    git(repo, "checkout", "-b", "work")
    (repo / "a.py").write_text("2\n", encoding="utf-8")
    git(repo, "mv", "b.py", "c.py")
    (repo / "pasta nova").mkdir()
    (repo / "pasta nova" / "d.py").write_text("x", encoding="utf-8")
    files, origin = changes.changed_files(None, repo)
    assert files == ["a.py", "b.py", "c.py", "pasta nova/d.py"] and origin == "arquivos não commitados"
    git(repo, "add", ".")
    git(repo, "commit", "-m", "y")
    files, origin = changes.changed_files(None, repo)
    assert files == ["a.py", "b.py", "c.py", "pasta nova/d.py"] and "desde o main" in origin


def test_a_folder_means_what_changed_inside_it_and_a_wrong_path_is_refused(tmp_path):
    repo = tmp_path / "repo"
    (repo / "a" / "b").mkdir(parents=True)
    git(repo, "init", "-b", "main")
    for name in ("a/x.py", "a/b/y.py", "ab.py"):
        (repo / name).write_text("1", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "x")
    git(repo, "checkout", "-b", "work")
    with pytest.raises(common.UsageError, match="nada mudou em a"):
        changes.named_files(["a"], repo)
    (repo / "a" / "b" / "y.py").write_text("2", encoding="utf-8")
    (repo / "ab.py").unlink()
    git(repo, "commit", "-am", "y")
    assert changes.named_files(["a"], repo) == ["a/b/y.py"]               # from the commits of the branch
    (repo / "a" / "novo.py").write_text("x", encoding="utf-8")
    assert changes.named_files(["a/", str(repo / "a" / "x.py")], repo) == ["a/novo.py", "a/x.py"]
    assert changes.named_files(["ab.py"], repo) == ["ab.py"]              # deleted, and git knows it
    git(repo, "checkout", "main")
    git(repo, "merge", "work")
    git(repo, "mv", "a/b", "a/c")
    git(repo, "commit", "-m", "z")                                          # now main has it all: no difference left
    assert changes.named_files(["ab.py", "a/b/y.py"], repo) == ["ab.py", "a/b/y.py"]
    git(repo, "mv", "a/c", "d")
    assert changes.named_files(["a/c"], repo) == ["a/c/y.py"]             # a folder that was moved, not committed
    for wrong in ("a/nada.py", "../fora.py"):
        with pytest.raises(common.UsageError):
            changes.named_files([wrong], repo)
