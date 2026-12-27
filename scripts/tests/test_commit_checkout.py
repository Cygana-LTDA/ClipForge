"""scripts/commit_checkout.py and `run_tests.py --commit`: the tests of a commit, without what is only in the worktree."""
import json
import os
import re
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import commit_checkout as cc  # noqa: E402
import commit_paths  # noqa: E402
import deliveries  # noqa: E402
import run_tests  # noqa: E402
from testrunner import changes, common, execution  # noqa: E402
import jobqueue as jq  # noqa: E402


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


def kept(repo: Path, home: Path, ref: str = "HEAD"):
    return cc.kept_checkout(repo, ref, home, jq._try_lock, jq._unlock, [repo])


def test_a_kept_copy_is_brought_to_the_next_commit_with_nothing_of_the_last_run(repo, tmp_path):
    home, module = tmp_path / "home", repo / "animation" / "node_modules" / "pkg" / "index.js"
    outside = tmp_path / "fora"
    outside.mkdir()
    (outside / "guardar.txt").write_text("x", encoding="utf-8")
    with kept(repo, home) as (copy, commit, missing):
        assert not missing and (copy / "animation" / "node_modules" / "pkg" / "index.js").samefile(module)
        untouched = (copy / "animation" / "package-lock.json").stat().st_mtime_ns
        (copy / "a.py").write_text("o de outro\n", encoding="utf-8")            # what --alone and the tests leave
        (copy / "novo.py").write_text("n\n", encoding="utf-8")
        (copy / "sobra" / "funda").mkdir(parents=True)
        (copy / "sobra" / "funda" / "x.txt").write_text("x", encoding="utf-8")
        built = copy / "artifacts" / "dotnet" / "geral" / "a.dll"
        built.parent.mkdir(parents=True)
        built.write_bytes(b"dll")
        (copy / "artifacts" / "partes.log").write_text("x", encoding="utf-8")
        (copy / ".git" / "index.lock").write_bytes(b"")                         # a run killed inside git
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(copy / "junta"), str(outside)], check=True, capture_output=True)
    (repo / "b.py").write_text("b\n", encoding="utf-8")
    git(repo, "add", "b.py")
    git(repo, "commit", "-m", "outro")
    with kept(repo, home) as (again, commit, missing):
        assert again == copy and commit == git(repo, "rev-parse", "HEAD") == git(again, "rev-parse", "main") and not missing
        assert (again / "a.py").read_text(encoding="utf-8") == "a = 1\n" and (again / "b.py").is_file()
        assert sorted(p.name for p in again.iterdir()) == [".git", ".gitignore", "a.py", "animation", "artifacts", "b.py"]
        assert built.is_file() and not (again / "artifacts" / "partes.log").exists()
        assert (again / "animation" / "package-lock.json").stat().st_mtime_ns == untouched      # nothing to compile again
        with kept(repo, home) as (other, *_):
            assert other != again and (again / "a.py").is_file()                # in use: the next run has its own
    assert module.read_text(encoding="utf-8") == "1" and (outside / "guardar.txt").is_file()


def test_new_content_is_newer_than_what_the_build_copied_before(repo, tmp_path):
    """MSBuild's PreserveNewest keeps the file of the last date: good tests failed with the fixture of another run."""
    home, fixture = tmp_path / "copias", tmp_path / "a.py"
    fixture.write_text("a = 2\n", encoding="utf-8")
    os.utime(fixture, (1000, 1000))                                             # edited long before the last build
    with kept(repo, home) as (copy, *_):
        built = copy / "artifacts" / "dotnet" / "a.py"
        built.parent.mkdir(parents=True)
        shutil.copy2(copy / "a.py", built)
        cc.put(fixture, copy / "a.py")
        written = (copy / "a.py").stat().st_mtime_ns
        assert (copy / "a.py").read_text(encoding="utf-8") == "a = 2\n" and written >= built.stat().st_mtime_ns
        os.utime(copy / "a.py", ns=(1, 1))
        cc.put(fixture, copy / "a.py")
        assert (copy / "a.py").stat().st_mtime_ns < written                     # the same bytes: nothing to compile again
        cc.put(tmp_path / "apagado.py", copy / "a.py")
        assert not (copy / "a.py").exists()
    with kept(repo, home) as (copy, *_):
        assert built.is_file()
    (copy.parent / cc.DATED).unlink()                                           # a copy from before this care
    with kept(repo, home) as (copy, *_):
        assert not built.exists()


def test_a_kept_copy_links_the_modules_again_when_the_lock_changes_and_starts_over_when_it_is_broken(repo, tmp_path):
    home = tmp_path / "home"
    with kept(repo, home) as (copy, _, missing):
        assert not missing
    (repo / "animation" / "package-lock.json").write_text('{"b": 1}\n', encoding="utf-8")
    git(repo, "commit", "-am", "pacotes")
    (repo / "animation" / "package-lock.json").write_text("{}\n", encoding="utf-8")
    with kept(repo, home) as (copy, _, missing):
        assert missing == ["animation"] and not (copy / "animation" / "node_modules").exists()
    (copy / ".git" / "HEAD").write_text("lixo", encoding="utf-8")
    with kept(repo, home) as (copy, commit, _):
        assert git(copy, "rev-parse", "HEAD") == commit and git(copy, "status", "--porcelain") == ""


def test_with_every_kept_copy_busy_the_next_is_temporary_and_an_old_one_is_forgotten(repo, tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setattr(cc, "KEPT", 1)
    with kept(repo, home) as (first, *_), kept(repo, home) as (second, *_):
        assert second.is_dir() and second.is_relative_to(home / "temporarias")
    assert first.is_dir() and not second.exists()
    old = home / "outra-1"
    old.mkdir()
    (old / cc.OWNER).write_bytes(b"")
    os.utime(old / cc.OWNER, (1000, 1000))
    with kept(repo, home) as (copy, *_):
        assert copy == first and not old.exists()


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
        yield tmp_path, git(common.ROOT, "rev-parse", ref), []

    monkeypatch.setattr(cc, "kept_checkout", fake)
    monkeypatch.setattr(execution, "run_process", lambda cmd, cwd, env, *a: ran.append((cmd, cwd, env)) or 7)
    assert run_tests.main(["--commit", "HEAD", "core", "--no-reuse", "--", "--filter", "X"]) == 7
    cmd, cwd, env = ran[-1]
    assert cmd[1:] == [str(tmp_path / "scripts" / "run_tests.py"), "core", "--no-reuse", "--", "--filter", "X"] and cwd == tmp_path
    assert env[common.PYTHON_ENV] == cmd[0]
    # --alone: only the paths that were named go over the last commit
    (tmp_path / "scripts").mkdir()
    assert run_tests.main(["--changed", "--alone", "scripts/run_tests.py"]) == 7
    assert (tmp_path / "scripts" / "run_tests.py").read_bytes() == Path(run_tests.__file__).read_bytes()
    assert ran[-1][0][2:] == ["--changed", "scripts/run_tests.py"] and len(list(tmp_path.rglob("*.*"))) == 1
    assert run_tests.main(["--alone", "core"]) == 2
    # --changed without paths: what the commit itself changed
    assert run_tests.main(["--commit", "HEAD", "--changed"]) == 7
    assert ran[-1][0][2:] == ["--changed", "--base", git(common.ROOT, "rev-parse", "HEAD~1")]

# --- only my hunks of a file that others edit ----------------------------------------------------

@pytest.fixture
def shared(tmp_path, monkeypatch):
    """A page two agents edit, and alone(*options) -> (exit code, what the copy got, its paths, what was announced)."""
    repo = tmp_path / "repo"                    # few Git processes: they are most of the time of these tests
    (repo / "docs").mkdir(parents=True)
    git(repo, "init", "-b", "main")
    with open(repo / ".git" / "config", "a", encoding="utf-8") as config:
        config.write("[user]\nname = t\nemail = t@t\n")
    (repo / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
    (repo / "a.py").write_text("a = 1\n", encoding="utf-8")
    for name in ("docs/index.html", "b.py"):
        (repo / name).write_text("".join(f"linha {n}\n" for n in range(1, 8)), encoding="utf-8", newline="\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "página")
    for name in ("docs/index.html", "b.py"):
        (repo / name).write_text('linha 1\nminha 2\nalheia 3\nlinha 4\nlinha 5\nlinha 6\n<h2 id="nova">alheia</h2>\nlinha 7\n',
                                 encoding="utf-8", newline="\n")
    (repo / "a.py").write_text("a = 2\n", encoding="utf-8")
    seen = []

    def child(cmd, cwd, *_):
        paths = cmd[cmd.index("--changed") + 1:]
        seen.append(({name: (cwd / name).read_bytes() for name in paths if (cwd / name).is_file()}, paths,
                     json.loads((cwd.parent / "entrega.json").read_text(encoding="utf-8"))["files"]))
        return 0

    monkeypatch.setattr(common, "ROOT", repo)
    monkeypatch.setattr(changes.named_files, "__defaults__", (repo,))
    monkeypatch.setattr(common, "find_python", lambda: sys.executable)
    monkeypatch.setattr(common, "lock_dir", lambda: tmp_path / "home")
    monkeypatch.setattr(execution, "run_process", child)
    monkeypatch.setattr(common, "main_checkout", lambda: None)
    monkeypatch.chdir(repo)

    def alone(*options: str):
        code = run_tests.main(["--changed", "--alone", *options])
        return (code, *(seen.pop() if seen else ({}, [], {})))
    return repo, alone


# What these options take: my file whole and my line of the page. The copy and the commit are compared with the same text, each in its own test,
# because the two together are 46 Git processes.
ASKED = ["a.py", "--take-lines", "docs/index.html", "minha"]
TAKEN = ["a = 2", "linha 1", "minha 2", *(f"linha {n}" for n in range(3, 8))]


def test_the_copy_gets_what_the_commit_with_the_same_options_takes(shared, capfd):
    _, alone = shared
    code, copied, paths, announced = alone(*ASKED)
    assert code == 0 and paths == ["a.py", "docs/index.html"] == list(announced), capfd.readouterr()
    assert b"".join(copied[name] for name in paths).decode("utf-8").splitlines() == TAKEN


def test_the_commit_takes_what_the_copy_with_the_same_options_got(shared):
    repo, _ = shared
    assert commit_paths.main(["-m", "x", *ASKED]) == 0
    assert git(repo, "show", "--format=", "--name-only", "HEAD").split() == ["a.py", "docs/index.html"]
    assert git(repo, "show", "HEAD:a.py", "HEAD:docs/index.html").splitlines() == TAKEN


def test_the_copy_takes_the_lines_chosen_by_the_codes_of_the_list(shared, capfd):
    _, alone = shared
    assert commit_paths.main(["--list", "docs/index.html"]) == 0
    code = re.search(r"\[(\w+)\]", capfd.readouterr().out)[1]
    copied = alone("--pick", "docs/index.html", f"{code}.1")[1]
    assert b"minha 2" in copied["docs/index.html"] and b"alheia" not in copied["docs/index.html"]


def test_a_patch_goes_over_the_whole_files_and_may_delete_one(shared, tmp_path):
    _, alone = shared
    patch = tmp_path / "meu.patch"
    patch.write_bytes(b"--- a/a.py\n+++ b/a.py\n@@ -1 +1,2 @@\n a = 2\n+b = 3\n"
                      b"--- a/.gitignore\n+++ /dev/null\n@@ -1 +0,0 @@\n-node_modules/\n")
    code, copied, paths, announced = alone("a.py", "--patch", str(patch))
    assert code == 0 and copied["a.py"].split() == b"a = 2 b = 3".split()
    assert set(paths) == {"a.py", ".gitignore"} and announced[".gitignore"] is None


def test_without_the_options_a_shared_file_goes_whole_and_what_matches_nothing_is_refused(shared, capfd):
    repo, alone = shared
    code, copied, paths, _ = alone("docs/index.html")
    assert code == 0 and paths == ["docs/index.html"] and copied == {paths[0]: (repo / paths[0]).read_bytes()}
    for options, message in ((("a.py", "--take", "docs/index.html", "não existe"), "nenhum trecho"),
                             (("a.py", "--take", "a.py", "a"), "de dois jeitos"), ((), "--alone vale com")):
        assert alone(*options) == (2, {}, [], {}) and message in capfd.readouterr().out
    assert run_tests.main(["--changed", "--take", "docs/index.html", "minha"]) == 2
    assert "só valem com" in capfd.readouterr().out


def test_other_hunks_of_the_same_file_are_another_change(shared):
    """The announced hash keeps two choices apart in deliveries.join; the bytes on disk do it for the reuse (tree_state)."""
    _, alone = shared
    mine, theirs = ({"commit": "c", "files": alone("--take-lines", "b.py", word)[3]} for word in ("minha", "alheia 3"))
    assert mine["files"].keys() == theirs["files"].keys() == {"b.py"}
    assert deliveries.join(mine, [theirs], lambda _: False, lambda *_: set()) == ([], "c")
    assert deliveries.join(mine, [mine], lambda _: False, lambda *_: set())[0] == [mine]


def test_an_anchor_that_stayed_in_the_worktree_is_named_with_the_way_to_take_it(shared, capfd):
    repo, alone = shared
    page = "docs/" + "index.html"               # apart, or check_skills.py reads these as citations of ours
    (repo / "a.py").write_text(f"# {page}#nova e {page}#inventada\n", encoding="utf-8")
    assert alone("a.py", "--take", "docs/index.html", "minha")[0] == 0
    warned = [line for line in capfd.readouterr().out.splitlines() if "âncora" in line]
    assert len(warned) == 1 and "#nova (em a.py)" in warned[0] and "inventada" not in warned[0]
    assert warned[0].endswith('--take docs/index.html "id=.(nova)."')
    assert alone("a.py", "--take", "docs/index.html", "id=.(nova).")[0] == 0        # what it tells to do
    assert "âncora" not in capfd.readouterr().out
