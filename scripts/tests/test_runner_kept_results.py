"""testrunner/kept_results.py: what the key of a result sees. When a run reuses one is in test_runner_rounds.py."""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import suite_map  # noqa: E402
from testrunner import common, kept_results, outputs  # noqa: E402
from runner_support import git  # noqa: E402


def test_who_builds_the_animation_first_is_in_the_two_lists_about_that_build():
    """Out of the first, its result is thrown away when the build changes the folder; out of the second, a type error waits for the queue."""
    builds = {name for name, steps in suite_map.SUITES.items() if steps[0] == suite_map.SUITES["animation"][0]}
    assert builds - set(suite_map.RENDER_SUITES) == kept_results.REBUILDS_DIST and "library" in builds
    assert builds == {name for name, (folder, _) in outputs.TYPES_FIRST.items() if folder == "animation"}


def test_the_tree_hash_sees_everything_a_test_can_see(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "core.autocrlf", "true")
    (repo / ".gitignore").write_text("dist/\nnode_modules/\n*.wav\nartifacts/\n", encoding="utf-8")
    (repo / "a.py").write_bytes(b"1\r\n")
    (repo / "package-lock.json").write_text("{}", encoding="utf-8")
    dist = repo / "animation" / "dist"
    dist.mkdir(parents=True)
    (dist / "runtime.js").write_text("1", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "x")
    base = kept_results.tree_state(repo)
    assert base == kept_results.tree_state(repo)
    seen = {base.content}

    def changed(what: str) -> None:
        state = kept_results.tree_state(repo)
        assert state.content not in seen, what
        seen.add(state.content)

    (repo / "a.py").write_bytes(b"1\n")                     # `git diff` shows nothing here
    changed("fim de linha")
    (repo / "a.py").write_bytes(b"2\r\n")
    changed("diff")
    (repo / "nova pasta").mkdir()
    (repo / "nova pasta" / "é.py").write_text("x", encoding="utf-8")
    changed("arquivo novo")
    git(repo, "add", ".")
    changed("índice")
    git(repo, "commit", "-m", "y")
    changed("HEAD")
    (repo / "voz.wav").write_bytes(b"1")
    changed("ignorado que um teste pode ler")
    (repo / "node_modules").mkdir()
    (repo / "node_modules" / ".package-lock.json").write_text("{}", encoding="utf-8")
    changed("pacotes instalados")
    (repo / "a.py").unlink()
    changed("arquivo apagado")

    before = kept_results.tree_state(repo)
    (dist / "runtime.js").write_text("2", encoding="utf-8")
    after = kept_results.tree_state(repo)
    assert after.content == before.content and after.dist != before.dist
    (repo / "artifacts").mkdir()
    (repo / "artifacts" / "log.txt").write_text("x", encoding="utf-8")
    assert kept_results.tree_state(repo) == after              # what the tests only write

    # what the frontend's build writes is not a reason to run anything again; its sources are
    built = repo / "frontend" / "dist"
    built.mkdir(parents=True)
    (built / "index.html").write_text("1", encoding="utf-8")
    assert kept_results.tree_state(repo) == after
    (repo / "frontend" / "app.ts").write_text("1", encoding="utf-8")
    changed("fonte do frontend")
    after = kept_results.tree_state(repo)

    lock = repo / "package-lock.json"                       # edited and put back during a run: same content, other time
    os.utime(lock, ns=(1, 1))
    back = kept_results.tree_state(repo)
    assert back.content == after.content and back.stamps != after.stamps
    assert kept_results.tree_state(tmp_path / "nada") is None


def test_the_tree_hash_does_not_go_into_another_copy_of_the_repository(tmp_path, monkeypatch):
    git(tmp_path, "init", "-b", "main")
    (tmp_path / ".gitignore").write_text(".claude/\nmodelos/\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "x")
    copy, model = tmp_path / ".claude" / "worktrees" / "copia", tmp_path / "modelos" / "voz"
    for file in (copy / "scripts" / "run_tests.py", copy / "docs" / "a.md", model / ".git" / "HEAD", model / "pesos.bin",
                 tmp_path / "modelos" / "node_modules" / "x.js", tmp_path / ".claude" / "settings.local.json"):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("1", encoding="utf-8")
    (copy / ".git").write_text("gitdir: x", encoding="utf-8")
    seen, scandir = [], os.scandir
    monkeypatch.setattr(os, "scandir", lambda path=".": seen.append(Path(path)) or scandir(path))
    base = kept_results.tree_state(tmp_path)
    assert model in seen and not [path for path in seen if path.is_relative_to(copy) or "node_modules" in path.parts]

    (copy / "docs" / "a.md").write_text("outro", encoding="utf-8")
    (copy / "novo.py").write_text("x", encoding="utf-8")
    (tmp_path / "modelos" / "node_modules" / "x.js").write_text("outro", encoding="utf-8")
    assert kept_results.tree_state(tmp_path) == base
    for file in (model / "pesos.bin", tmp_path / ".claude" / "settings.local.json"):         # one that came with a .git is still a model
        file.write_text("outro", encoding="utf-8")
        after = kept_results.tree_state(tmp_path)
        assert after.content != base.content, file
        base = after


def test_nothing_reads_the_folder_the_tree_hash_leaves_out():
    """A test that starts to read frontend/dist has to take it out of WRITTEN_ONLY: its result depends on it."""
    assert kept_results.WRITTEN_ONLY == ("frontend/dist",)
    found = subprocess.run(["git", "-C", str(common.ROOT), "grep", "-l", "-i", "-E", "--untracked", r"""frontend[]/\\"', )(]+dist""",
                            "--", "*.py", "*.cs", "*.ts", "*.tsx", "*.mjs", "*.js", "*.cjs", "*.json", "*.ps1", "*.csproj"],
                           capture_output=True, text=True).stdout.split()
    assert "scripts/testrunner/kept_results.py" in found, "a busca não acha nem o que está lá"
    assert set(found) <= {"scripts/testrunner/kept_results.py", "scripts/testrunner/outputs.py", "scripts/tests/test_runner_kept_results.py"}, found
    inside = [p for p in (common.ROOT / "frontend" / "tests").rglob("*.ts") if "/dist" in p.read_text(encoding="utf-8")]
    assert not inside, inside


def test_only_arguments_that_choose_tests_of_the_tree_allow_reuse(tmp_path):
    for fine in ([], ["a.py::test_x", "-k", "--lf", "-q"], ["--filter", "A|B"], ["--test-name-pattern=a"]):
        assert kept_results.reusable_args(fine), fine
    for unsafe in (["--lf"], ["-s"], ["--junitxml=x.xml"], [str(tmp_path / "fora.py")], ["../fora.py"], ["-p", "x"]):
        assert not kept_results.reusable_args(unsafe), unsafe
