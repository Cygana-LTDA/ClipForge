"""scripts/commit_paths.py on throwaway repositories: one agent's part of a shared worktree."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import commit_paths  # noqa: E402


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    return done.stdout.decode("utf-8")


def write(path: Path, *lines: str, newline: str = "\n") -> None:
    path.write_bytes("".join(line + newline for line in lines).encode("utf-8"))


def committed(repo: Path, path: str) -> list[str]:
    return git(repo, "show", f"HEAD:{path}").splitlines()


DOC = [f"linha {n}" for n in range(1, 11)]


@pytest.fixture
def repo(tmp_path, monkeypatch):
    path = tmp_path / "repo"
    path.mkdir()
    git(path, "init", "-b", "main")
    for key, value in (("user.name", "t"), ("user.email", "t@t"), ("core.autocrlf", "true")):
        git(path, "config", key, value)
    write(path / "doc.html", *DOC)
    write(path / "mine.py", "a = 1")
    write(path / "theirs.py", "b = 1")
    write(path / "gone.py", "c = 1")
    git(path, "add", ".")
    git(path, "commit", "-m", "base")
    monkeypatch.chdir(path)
    return path


def shared_edit(repo: Path) -> list[str]:
    """Two agents edit the document: one adds after line 2 and changes line 9, the other changes line 5."""
    lines = [*DOC[:2], "minha frase nova", *DOC[2:4], "alheia 5", *DOC[5:8], "minha 9 ção", DOC[9]]
    write(repo / "doc.html", *lines, newline="\r\n")            # a CRLF worktree copy, LF in git
    return lines


def test_only_my_files_and_hunks_go_in_and_nothing_else_is_touched(repo, capsys):
    lines = shared_edit(repo)
    write(repo / "mine.py", "a = 2")
    write(repo / "theirs.py", "b = 2")
    git(repo, "add", "theirs.py")                               # another agent's staged file
    (repo / "gone.py").unlink()
    write(repo / "new.py", "n = 1")
    worktree = (repo / "doc.html").read_bytes()

    assert commit_paths.main(["-m", "minha fase\n\ncorpo", "mine.py", "new.py", "gone.py",
                              "--take", "doc.html", "minha"]) == 0, capsys.readouterr()

    assert committed(repo, "doc.html") == [*DOC[:2], "minha frase nova", *DOC[2:8], "minha 9 ção", DOC[9]]
    assert committed(repo, "mine.py") == ["a = 2"] and committed(repo, "theirs.py") == ["b = 1"]
    assert committed(repo, "new.py") == ["n = 1"]
    assert "gone.py" not in git(repo, "ls-tree", "--name-only", "HEAD")
    assert git(repo, "log", "-1", "--format=%B").strip() == "minha fase\n\ncorpo"
    assert (repo / "doc.html").read_bytes() == worktree
    # the other agent's part is exactly what is left: theirs.py still staged, their line unstaged
    assert git(repo, "diff", "--cached", "--name-only").split() == ["theirs.py"]
    assert git(repo, "diff", "--name-only").split() == ["doc.html"]
    assert [l for l in git(repo, "diff", "-U0", "doc.html").splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---")
            ] == ["-linha 5", "+alheia 5"]
    assert lines  # the fixture really mixed both


def test_a_commit_that_lands_meanwhile_is_kept(repo, monkeypatch, capsys):
    write(repo / "mine.py", "a = 2")
    real = commit_paths.git
    landed = []

    def racing(root, *args, **kw):
        if args[0] == "update-ref" and not landed:              # someone commits just before HEAD moves
            landed.append(True)
            write(repo / "theirs.py", "b = 3")
            git(repo, "commit", "-m", "alheio", "--", "theirs.py")
        return real(root, *args, **kw)

    monkeypatch.setattr(commit_paths, "git", racing)
    assert commit_paths.main(["-m", "meu", "mine.py"]) == 0
    assert git(repo, "log", "--format=%s").split() == ["meu", "alheio", "base"]
    assert committed(repo, "theirs.py") == ["b = 3"] and committed(repo, "mine.py") == ["a = 2"]
    assert "refazendo" in capsys.readouterr().out
    assert git(repo, "status", "--porcelain") == ""


def test_a_patch_and_a_dry_run(repo, tmp_path, capsys):
    patch = tmp_path / "mine.patch"
    patch.write_bytes(b"--- a/theirs.py\n+++ b/theirs.py\n@@ -1 +1 @@\n-b = 1\n+b = 9\n")
    head = git(repo, "rev-parse", "HEAD")
    assert commit_paths.main(["-m", "x", "--patch", str(patch), "--dry-run"]) == 0
    assert "theirs.py" in capsys.readouterr().out and git(repo, "rev-parse", "HEAD") == head
    assert commit_paths.main(["-m", "x", "--patch", str(patch)]) == 0
    assert committed(repo, "theirs.py") == ["b = 9"]


def test_a_file_without_a_final_newline_stays_so(repo):
    (repo / "mine.py").write_bytes(b"a = 2\nz = 0")
    assert commit_paths.main(["-m", "x", "--take", "mine.py", "z = 0"]) == 0
    assert git(repo, "show", "HEAD:mine.py") == "a = 2\nz = 0"


@pytest.mark.parametrize("argv, message", [
    (["-m", "x"], "diga o que entra"),
    (["-m", "x", "."], "é uma pasta"),
    (["-m", "x", "mine.py"], "nada para commitar"),
    (["mine.py"], "falta a mensagem"),
    (["-m", "x", "--take", "doc.html", "não existe"], "nenhum trecho"),
])
def test_refusals_move_nothing(repo, capsys, argv, message):
    head = git(repo, "rev-parse", "HEAD")
    assert commit_paths.main(argv) == 2
    assert message in capsys.readouterr().err and git(repo, "rev-parse", "HEAD") == head


def test_list_numbers_the_hunks(repo, capsys):
    shared_edit(repo)
    assert commit_paths.main(["--list", "doc.html"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 3 and out[0].startswith("1. ") and "minha frase nova" in out[0]


def test_two_takes_of_one_file_add_up(repo, capsys):
    shared_edit(repo)
    assert commit_paths.main(["-m", "x", "--take", "doc.html", "frase nova", "--take", "doc.html", "minha 9"]) == 0, \
        capsys.readouterr()
    assert committed(repo, "doc.html") == [*DOC[:2], "minha frase nova", *DOC[2:8], "minha 9 ção", DOC[9]]
    assert "2 trecho(s) entram, 1 ficam de fora" in capsys.readouterr().out


def test_a_take_that_matches_nothing_refuses_even_beside_one_that_does(repo, capsys):
    shared_edit(repo)
    head = git(repo, "rev-parse", "HEAD")
    assert commit_paths.main(["-m", "x", "--take", "doc.html", "frase nova", "--take", "doc.html", "não existe"]) == 2
    assert "não existe" in capsys.readouterr().err and git(repo, "rev-parse", "HEAD") == head
