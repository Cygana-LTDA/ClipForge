"""scripts/commit_paths.py on throwaway repositories: one agent's part of a shared worktree."""
import re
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
    (["-m", "x", "AGENTS.md"], "é de todos os agentes"),
    (["-m", "x", "mine.py", "--take-lines", "mine.py", "a"], "de dois jeitos"),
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


def test_a_hunk_says_which_of_its_lines_the_pattern_does_not_cite(repo, capsys):
    write(repo / "doc.html", *DOC[:4], "alheia 5", "minha 6", *DOC[6:])
    assert commit_paths.main(["-m", "x", "--dry-run", "--take", "doc.html", "minha"]) == 0
    out = capsys.readouterr().out
    assert "ATENÇÃO" in out and "+ alheia 5" in out and "+ minha 6" not in out
    assert commit_paths.main(["-m", "x", "--dry-run", "--take", "doc.html", "minha|alheia"]) == 0
    assert "ATENÇÃO" not in capsys.readouterr().out


def test_only_the_matching_lines_of_neighbours_go_in(repo, capsys):
    write(repo / "doc.html", *DOC[:4], "alheia 5", "minha 6", *DOC[6:8], "minha nova", "alheia nova", *DOC[8:])
    assert commit_paths.main(["-m", "x", "--take-lines", "doc.html", "minha"]) == 0, capsys.readouterr()
    assert "ATENÇÃO" not in capsys.readouterr().out
    assert committed(repo, "doc.html") == [*DOC[:5], "minha 6", *DOC[6:8], "minha nova", *DOC[8:]]
    left = [l for l in git(repo, "diff", "-U0", "doc.html").splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---")]
    assert left == ["-linha 5", "+alheia 5", "+alheia nova"]


def test_lines_with_no_pair_are_refused_instead_of_guessed(repo, capsys):
    write(repo / "doc.html", *DOC[:4], "minha 5", *DOC[6:])
    head = git(repo, "rev-parse", "HEAD")
    assert commit_paths.main(["-m", "x", "--take-lines", "doc.html", "minha"]) == 2
    assert "2 linha(s) viraram 1" in capsys.readouterr().err and git(repo, "rev-parse", "HEAD") == head


def test_a_whole_file_says_how_many_hunks_it_takes(repo, capsys):
    shared_edit(repo)
    assert commit_paths.main(["-m", "x", "--dry-run", "doc.html"]) == 0
    assert "inteiro, com 3 trechos (linhas 2, 5, 9)" in capsys.readouterr().out


def test_a_take_that_matches_nothing_refuses_even_beside_one_that_does(repo, capsys):
    shared_edit(repo)
    head = git(repo, "rev-parse", "HEAD")
    assert commit_paths.main(["-m", "x", "--take", "doc.html", "frase nova", "--take", "doc.html", "não existe"]) == 2
    assert "não existe" in capsys.readouterr().err and git(repo, "rev-parse", "HEAD") == head


def codes(repo: Path, capsys, path: str = "doc.html") -> list[str]:
    capsys.readouterr()
    assert commit_paths.main(["--list", path]) == 0
    return re.findall(r"^\d+\. .*?\[(\w+)\]", capsys.readouterr().out, re.M)


def test_my_lines_that_the_pattern_misses_are_told(repo, capsys):
    """An agent's own `<ul>` stayed out in silence and asked for a second commit (24/12/2026)."""
    write(repo / "doc.html", *DOC[:4], "<ul>", "<li>minha</li>", "</ul>", *DOC[4:])
    assert commit_paths.main(["-m", "x", "--take-lines", "doc.html", "minha"]) == 0
    out = capsys.readouterr().out
    assert "2 linha(s) que o padrão não cita ficam de fora" in out and "+ <ul>" in out and "+ </ul>" in out
    assert committed(repo, "doc.html") == [*DOC[:4], "<li>minha</li>", *DOC[4:]]


def test_what_another_agent_took_out_of_the_hunk_is_told(repo, capsys):
    """Two items that another agent had deleted beside mine went in and nothing said so (24/12/2026)."""
    write(repo / "doc.html", *DOC[:3], "o item novo, que é da minha entrega", *DOC[5:])
    assert commit_paths.main(["-m", "x", "--dry-run", "--take", "doc.html", "item novo"]) == 0
    out = capsys.readouterr().out
    assert "ATENÇÃO: entram também 2 linha(s)" in out and "- linha 4" in out and "- linha 5" in out


def test_lines_that_changed_in_number_are_split_when_nothing_is_guessed(repo, capsys):
    write(repo / "doc.html", *DOC[:4], "linha 5, minha", "outra minha, que é nova", "<alheia>", *DOC[5:])
    assert commit_paths.main(["-m", "x", "--take-lines", "doc.html", "minha"]) == 0, capsys.readouterr()
    assert committed(repo, "doc.html") == [*DOC[:4], "linha 5, minha", "outra minha, que é nova", *DOC[5:]]
    assert "+ <alheia>" in capsys.readouterr().out


def test_the_codes_of_the_list_take_a_hunk_or_some_of_its_lines(repo, capsys):
    write(repo / "doc.html", "nova no alto", *DOC[:3], "o item novo, que é da minha entrega", "<alheia>", *DOC[5:9], "alheia 10")
    top, middle, _ = codes(repo, capsys)
    assert commit_paths.main(["-m", "x", "--pick", "doc.html", f"{top},{middle}.3"]) == 0, capsys.readouterr()
    assert committed(repo, "doc.html") == ["nova no alto", *DOC[:5], "o item novo, que é da minha entrega", *DOC[5:]]
    out = capsys.readouterr().out
    assert "3 linha(s) ficam de fora" in out and "- linha 4" in out and "+ <alheia>" in out


def test_a_code_survives_what_others_do_and_dies_with_its_hunk(repo, capsys):
    shared_edit(repo)
    first, second, third = codes(repo, capsys)
    lines = (repo / "doc.html").read_text(encoding="utf-8").splitlines()
    write(repo / "doc.html", "alheia no alto", *lines)
    assert codes(repo, capsys)[1:] == [first, second, third]
    write(repo / "doc.html", *[line.replace("minha 9", "outra 9") for line in lines])
    assert commit_paths.main(["-m", "x", "--pick", "doc.html", third]) == 2
    assert "mudou desde a lista" in capsys.readouterr().err
    assert commit_paths.main(["-m", "x", "--pick", "doc.html", f"{first}.7"]) == 2
    assert "tem 1 linha(s)" in capsys.readouterr().err
    assert commit_paths.main(["-m", "x", "--pick", "doc.html", first, "--take", "doc.html", "outra"]) == 2
    assert "de dois jeitos" in capsys.readouterr().err


def test_equal_hunks_have_codes_of_their_own(repo, capsys):
    write(repo / "doc.html", *DOC[:2], "igual", *DOC[2:6], "igual", *DOC[6:])
    one, two = codes(repo, capsys)
    assert one != two and commit_paths.main(["-m", "x", "--pick", "doc.html", two]) == 0
    assert committed(repo, "doc.html") == [*DOC[:6], "igual", *DOC[6:]]
