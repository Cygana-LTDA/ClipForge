"""testrunner/kept_results.py: what the key of a result sees. When a run reuses one is in test_runner_rounds.py."""
import os
import subprocess
import sys
from dataclasses import replace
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
    seen, places = {base.content}, {base.place}

    def changed(what: str) -> None:
        state = kept_results.tree_state(repo)
        assert state.content not in seen, what
        seen.add(state.content)

    def another_place(what: str) -> None:
        """Only who asks Git sees the difference."""
        state = kept_results.tree_state(repo)
        assert state.content in seen and state.place not in places, what
        places.add(state.place)

    (repo / "a.py").write_bytes(b"1\n")                     # `git diff` shows nothing here
    changed("fim de linha")                                 # and no .gitattributes says that Git picks the ending
    (repo / "a.py").write_bytes(b"2\r\n")
    changed("diff")
    (repo / "nova pasta").mkdir()
    (repo / "nova pasta" / "é.py").write_text("x", encoding="utf-8")
    changed("arquivo novo")
    places.add(kept_results.tree_state(repo).place)
    git(repo, "add", ".")
    another_place("índice")
    git(repo, "commit", "-m", "y")
    another_place("HEAD")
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


def test_two_folders_with_the_same_files_are_equal_but_for_the_place(tmp_path):
    """Only the line ending that Git itself picks is let through; a fixture marked -text is compared byte by byte."""
    states = []
    for name, end in (("a", b"\r\n"), ("b", b"\n")):
        repo = tmp_path / name
        repo.mkdir()
        git(repo, "init", "-b", "main")
        (repo / ".gitattributes").write_bytes(b"* text=auto" + end + b"*.json -text" + end)
        (repo / "x.py").write_bytes(b"1" + end + b"2" + end)
        (repo / "x.json").write_bytes(b"{}\n")
        git(repo, "add", ".")
        git(repo, "commit", "-m", name)
        states.append(kept_results.tree_state(repo))
    one, other = states
    assert (one.content, one.dist) == (other.content, other.dist)
    assert one.place != other.place and one.exact != other.exact and one.root != other.root
    for file, data in (("x.json", b"{}\r\n"), ("x.py", b"1\r\n2\n")):          # mixed endings: Git never writes that
        before = (repo / file).read_bytes()
        (repo / file).write_bytes(data)
        assert kept_results.tree_state(repo).content != one.content, file
        (repo / file).write_bytes(before)
        assert kept_results.tree_state(repo).content == one.content


def test_git_itself_tells_who_asked_about_the_project(tmp_path, monkeypatch):
    own, traces = tmp_path / "repo", tmp_path / "rastro"
    own.mkdir()
    traces.mkdir()
    git(own, "init")
    monkeypatch.setenv(kept_results.GIT_TRACE, str(traces))
    git(own, "status")
    subprocess.run(["git", "--version"], cwd=common.ROOT, check=True, capture_output=True)
    assert len(list(traces.iterdir())) >= 2 and not kept_results.asked_this_repository(traces)
    # a grandchild, asking from inside the project
    subprocess.run([sys.executable, "-c", "import subprocess; subprocess.run(['git', 'rev-parse', 'HEAD'])"], cwd=common.ROOT / "scripts",
                   check=True, capture_output=True)
    assert kept_results.asked_this_repository(traces)
    assert kept_results.asked_this_repository(tmp_path / "nada")
    broken = tmp_path / "cortado"
    broken.mkdir()
    (broken / "x").write_text('{"event":"def_repo","worktr', encoding="utf-8")
    assert kept_results.asked_this_repository(broken)


def test_a_result_serves_another_folder_unless_the_suite_asked_git_about_the_project(tmp_path, capsys):
    def reuse(quick: bool) -> kept_results.Reuse:
        return kept_results.Reuse({}, quick, 1000, read=True, write=True, directory=tmp_path)

    def found(state: kept_results.TreeState, quick: bool = True) -> bool:
        return reuse(quick).find("scripts", [], state) is not None

    agent = kept_results.TreeState("a", "d", "s", "C:/agente", "ramo", "crlf")
    joined = replace(agent, root="C:/juntada", place="merge")
    for quick in (True, False):
        reuse(quick).keep("scripts", [], agent, agent, 0, 1.0, 0, asked_git=False)
        assert found(agent, quick) and found(joined, quick)
        assert not found(replace(joined, content="b"), quick) and not found(replace(joined, dist="e"), quick)
        # the line ending Git picked in the other copy passes in the quick level only; in one folder, somebody changed it
        assert found(replace(joined, exact="lf"), quick) is quick and not found(replace(agent, exact="lf"), quick)
    kept_results.say_reused("scripts", reuse(True).find("scripts", [], joined))
    assert "na pasta agente" in capsys.readouterr().out

    reuse(True).keep("scripts", [], agent, agent, 0, 1.0, 0, asked_git=True)
    assert found(agent) and not found(joined) and not found(replace(agent, place="outro commit"))
    # a failure in one folder takes the pass of the other
    reuse(True).keep("scripts", [], agent, agent, 0, 1.0, 0, asked_git=False)
    reuse(True).keep("scripts", [], joined, joined, 1, 1.0, 0, asked_git=False)
    assert not found(agent)
    # with a slow test in it, it serves who does not answer for that test, and never --full, which answers for all
    reuse(True).keep("scripts", [], agent, agent, 0, 1.0, 0, asked_git=False, warned=("a.py::lento", "b.py::outro"))
    for answers, kept in ((None, False), (lambda test: test == "b.py::outro", False), (lambda test: False, True)):
        assert (reuse(True).find("scripts", [], agent, answers) is not None) is kept
    # a commit in the middle of the run matters only to who asks Git
    for asked, kept in ((True, False), (False, True)):
        reuse(True).keep("scripts", [], agent, replace(agent, place="outro commit"), 0, 1.0, 0, asked_git=asked)
        assert found(agent) is kept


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
