"""scripts/commit_checkout.py and `run_tests.py --commit`: the tests of a commit, without what is only in the worktree."""
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import commit_checkout as cc  # noqa: E402
import run_tests  # noqa: E402

jq = run_tests.jq


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    (path / "animation").mkdir(parents=True)
    git(path, "init", "-b", "main")
    git(path, "config", "user.name", "t")
    git(path, "config", "user.email", "t@t")
    (path / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
    (path / "a.py").write_text("a = 1\n", encoding="utf-8")
    (path / "animation" / "package-lock.json").write_text("{}\n", encoding="utf-8")
    git(path, "add", ".")
    git(path, "commit", "-m", "base")
    package = path / "animation" / "node_modules" / "pkg"
    package.mkdir(parents=True)
    (package / "index.js").write_text("1", encoding="utf-8")
    return path


def checkout(repo: Path, home: Path, ref: str = "HEAD"):
    return cc.checkout_of(repo, ref, home, jq._try_lock, jq._unlock, [repo])


def test_the_copy_has_the_commit_and_deleting_it_leaves_the_real_folders_alone(repo, tmp_path):
    (repo / "a.py").write_text("a = 2\n", encoding="utf-8")          # another agent's edit
    (repo / "novo.py").write_text("n\n", encoding="utf-8")
    module = repo / "animation" / "node_modules" / "pkg" / "index.js"
    outside = tmp_path / "fora"
    outside.mkdir()
    (outside / "guardar.txt").write_text("x", encoding="utf-8")
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(module.parents[1] / "junta"), str(outside)], check=True,
                       capture_output=True)
    before = git(repo, "status", "--porcelain"), git(repo, "worktree", "list"), git(repo, "branch", "-a")
    with checkout(repo, tmp_path / "home") as (copy, commit, missing):
        assert commit == git(repo, "rev-parse", "HEAD") == git(copy, "rev-parse", "HEAD") == git(copy, "rev-parse", "main")
        assert (copy / "a.py").read_text(encoding="utf-8") == "a = 1\n" and not (copy / "novo.py").exists()
        assert git(copy, "status", "--porcelain") == "" and not missing
        linked = copy / "animation" / "node_modules" / "pkg" / "index.js"
        assert linked.samefile(module) and not (copy / "animation" / "node_modules" / "junta").exists()
        # what a test may leave in the copy
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(copy / "junta"), str(outside)], check=True, capture_output=True)
    assert not list((tmp_path / "home").iterdir())
    assert module.read_text(encoding="utf-8") == "1" and (outside / "guardar.txt").is_file()
    assert before == (git(repo, "status", "--porcelain"), git(repo, "worktree", "list"), git(repo, "branch", "-a"))


def test_another_lock_file_brings_no_modules(repo, tmp_path):
    (repo / "animation" / "package-lock.json").write_text('{"b": 1}\n', encoding="utf-8")
    with checkout(repo, tmp_path / "home") as (copy, _, missing):
        assert missing == ["animation"] and not (copy / "animation" / "node_modules").exists()


def test_the_next_copy_deletes_what_a_killed_run_left_and_spares_the_one_in_use(repo, tmp_path):
    home = tmp_path / "home"
    left = home / "morta"
    (left / "x").mkdir(parents=True)
    (left / cc.OWNER).write_bytes(b"")
    with checkout(repo, home) as (first, *_):
        assert not left.exists()
        with checkout(repo, home) as (second, *_):
            assert first.is_dir() and second != first
        assert (first / "a.py").is_file()


def test_an_unknown_commit_is_refused(repo, tmp_path, capfd):
    for ref in ("nada", "--upload-pack=x"):
        with pytest.raises(cc.CheckoutError):
            with checkout(repo, tmp_path / "home", ref):
                pass
    assert run_tests.main(["--commit", "nao-existe-esse", "core"]) == 2
    assert "nao-existe-esse" in capfd.readouterr().out


def test_the_request_goes_to_the_runner_of_the_commit(monkeypatch, tmp_path):
    ran = []

    @contextmanager
    def fake(root, ref, *_):
        yield tmp_path, git(run_tests.ROOT, "rev-parse", ref), []

    monkeypatch.setattr(cc, "checkout_of", fake)
    monkeypatch.setattr(run_tests, "run_process", lambda cmd, cwd, env, *a: ran.append((cmd, cwd, env)) or 7)
    assert run_tests.main(["--commit", "HEAD", "core", "--no-reuse", "--", "--filter", "X"]) == 7
    cmd, cwd, env = ran[-1]
    assert cmd[1:] == [str(tmp_path / "scripts" / "run_tests.py"), "core", "--no-reuse", "--", "--filter", "X"] and cwd == tmp_path
    assert env[run_tests.PYTHON_ENV] == cmd[0]
    # --alone: only the paths that were named go over the last commit
    (tmp_path / "scripts").mkdir()
    assert run_tests.main(["--changed", "--alone", "scripts/run_tests.py"]) == 7
    assert (tmp_path / "scripts" / "run_tests.py").read_bytes() == Path(run_tests.__file__).read_bytes()
    assert ran[-1][0][2:] == ["--changed", "scripts/run_tests.py"] and len(list(tmp_path.rglob("*.*"))) == 1
    assert run_tests.main(["--alone", "core"]) == 2
    # --changed without paths: what the commit itself changed
    assert run_tests.main(["--commit", "HEAD", "--changed"]) == 7
    assert ran[-1][0][2:] == ["--changed", "--base", git(run_tests.ROOT, "rev-parse", "HEAD~1")]
