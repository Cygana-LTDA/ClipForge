"""A test that reads or imports a file of another module is called when that file changes (scripts/suite_map.py): what the
map does not know only fails in --full, in front of somebody who changed neither (26/12/2026).

Only the text is read: paths written with `/`, `Path(…, …)`, `joinpath`, `os.path.join`, Path.Combine, PathOf, `join` and `resolve` of node
or a relative string, whole or by a variable of the same file, and the imports of Python. A path put together in another way passes unseen."""
import ast
import posixpath
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
import suite_map  # noqa: E402

# Tests that write the paths of the repository without reading what is there, and the ones of the map, which read all of it.
ONLY_NAMED = {
    "test_suite_map.py": "asks the map about paths, and reads the tests of every suite: it would run at each change",
    "test_runner_kept_results.py": "looks for one folder in every file, and makes repositories of its own",
    "test_runner_builds.py": "makes a repository of its own", "test_runner_rendering.py": "makes a repository of its own",
    "test_runner_timing.py": "asks for the name of a test of the animation",
    "person_piece.py": "a helper, and test_fit.py, which uses it, is called by the rule of media/",
    "test_commit_checkout.py": "makes a repository of its own", "test_agent_folder.py": "makes a repository of its own",
    "AnimationLintQueueTests.cs": "deletes the renderer of a sandbox", "AnimationTestSupport.cs": "a brand guide with the name of its source"}
BY_NAME = re.compile(r"e2e|EndToEnd|/(golden|integration)/")       # need Blender or a browser: RENDER_SUITE_RULES or their name
RENDERS = re.compile(r"^pytestmark = .*\bmark\.render\b", re.M)      # nor does --changed run a whole file with the mark


def code_of_suites(files: set[str]):
    """(suite, file) of the code of every suite, helpers too."""
    for suite, steps in suite_map.SUITES.items():
        for step in steps if suite not in suite_map.RENDER_SUITES else ():
            folder = posixpath.normpath(posixpath.join(step.cwd, re.split(r"\*|[^/]*$", step.target)[0])) if step.kind != "pytest" else step.target
            kinds = {"pytest": ".py", "dotnet": ".cs", "node": (".ts", ".tsx", ".mjs")}.get(step.kind)
            for name in files if kinds else ():
                if name.startswith(folder + "/") and name.endswith(kinds) and (kinds != ".py" or "test" in name.removeprefix(folder.partition("/")[0])) \
                        and not BY_NAME.search(name) and Path(name).name not in ONLY_NAMED:
                    yield suite, name


def python_reads(source: str) -> set[str]:
    """Paths joined with `/`, from the root (what comes before the first text is taken for it), «folder/*» for one with a
    part only known when it runs or for a glob, and the modules it imports, as «a/b.py»."""
    tree, known, out = ast.parse(source), {}, set()

    def pieces(node) -> list:
        """A path as its first piece and the ones after it, whatever way they are joined; one piece when it is not a path."""
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return [node.left, node.right]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("join", "joinpath"):
            return [*([node.func.value] if node.func.attr == "joinpath" else []), *node.args]
        return list(node.args) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Path" else [node]

    def path(node) -> str:
        first, *more = pieces(node) or [node]
        if not more:
            return known.get(node.id, "") if isinstance(node, ast.Name) else path(first) if first is not node else ""
        found = path(first)
        for piece in more:
            text = piece.value if isinstance(piece, ast.Constant) and isinstance(piece.value, str) else known.get(piece.id) if isinstance(piece, ast.Name) else None
            found = found if found.endswith("*") else f"{found}/{text or '*'}".strip("/")
        return found

    nodes = [node for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.BinOp, ast.Call, ast.Import, ast.ImportFrom))]      # a tenth of them
    for node in nodes:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and len(pieces(node.value)) > 1:
            known[node.targets[0].id] = path(node.value)
    begun = {id(pieces(node)[0]) for node in nodes if len(pieces(node)) > 1}
    for node in nodes:
        if len(pieces(node)) > 1 and id(node) not in begun:
            out.add(path(node))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("glob", "rglob", "iterdir"):
            which = node.args[0].value if node.args and isinstance(node.args[0], ast.Constant) else ""
            out.add(f"{path(node.func.value)}/*{posixpath.splitext(which)[1]}")
        elif isinstance(node, ast.Import):
            out |= {f"{name.name.replace('.', '/')}.py" for name in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            out |= {f"{'/'.join([node.module.replace('.', '/'), *more])}.py" for more in ([], *([name.name] for name in node.names))}
    return out


def reads(name: str, source: str) -> set[str]:
    if name.endswith(".py"):
        return python_reads(source)
    if name.endswith(".cs"):
        return {"/".join(re.findall(r'"([^"\n]*)"', found)) for found in re.findall(r'(?:Combine|PathOf|Fixture)\([^"\n]*("[^"\n]*"(?:\s*,\s*"[^"\n]*")*)', source)}
    joined = ["/".join(re.findall(r"""['"]([^'"\n]*)['"]""", found)) for found in re.findall(r"""\b(?:join|resolve)\(\s*\w+((?:\s*,\s*(?:'[^'\n]*'|"[^"\n]*"))+)""", source)]
    here = [*re.findall(r"""['"`](\.\.?/[^'"`\n]*)['"`]""", source), *(path for path in joined if path.startswith(".."))]
    return {posixpath.normpath(posixpath.join(posixpath.dirname(name), found)) for found in here} | set(joined)       # from the root when it is one


@lru_cache(maxsize=None)
def called(changed: str) -> dict[str, list[str]]:
    return suite_map.plan_changed([changed])[0]


def missing(suite: str, name: str, source: str, files: set[str], by_module: dict[str, str]) -> set[str]:
    """What this test reads of another module and would change without calling it."""
    found = set()
    for path in reads(name, source):
        folder, some, kind = path.partition("*")
        there = [path] if path in files and "/" in path else [by_module[path]] if path in by_module and name.endswith(".py") else \
            [file for file in files if file.startswith(folder) and file.endswith(kind)] if some and folder.count("/") > 1 else []
        found |= {path for file in there if file.split("/")[0] != name.split("/")[0] and not calls(file, suite, name)}
    return found


def calls(changed: str, suite: str, name: str) -> bool:
    args = called(changed).get(suite)
    if not args:
        return args is not None                                     # not in the plan, or the whole suite
    if args[0] == "--filter":                                       # by class; a helper serves the classes that are there
        return not name.endswith("Tests.cs") or any(term.partition("~")[2] in Path(name).stem for term in args[1].split("|"))
    return any(Path(name).stem.split(".")[0] in arg or f"/{arg}/" in name for arg in args)


def everything() -> tuple[set[str], dict[str, str]]:
    """The versioned files, and {"module.py": path} of the folders the tests put in sys.path."""
    listed = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], capture_output=True, check=True)
    files = {name for name in listed.stdout.decode("utf-8").split("\0") if name and (REPO / name).is_file()}
    return files, {Path(name).name: name for name in files if re.match(r"(scheduler|worker|verticalad/scripts)/(?!.*tests/).*\.py$|audio/narracao/[^/]+\.py$", name)}


def test_a_test_is_called_by_the_files_of_other_modules_that_it_reads():
    files, by_module = everything()
    ours = list(code_of_suites(files))
    assert len(ours) > 300, "the reader of the suites stopped finding them"
    gone = sorted(f"{path} é lido por {name}: a suíte {suite} não roda quando ele muda" for suite, name in ours
                  if not RENDERS.search(source := (REPO / name).read_text(encoding="utf-8-sig")) for path in missing(suite, name, source, files, by_module))
    assert not gone, "\n".join([
        "acrescente a regra em CHANGE_RULES (scripts/suite_map.py), só com o arquivo de teste que lê; sem ela, a quebra só aparece",
        "no --full, para outra pessoa. Se o teste só escreve o caminho sem ler: ONLY_NAMED, neste arquivo, com o motivo.", *gone])


def test_the_ways_of_reading_that_are_seen():
    python = 'import scheduler\nfrom scene3d.library import catalog\nBASE = ROOT / "a" / "b"\nx = BASE / "c.json"\ny = BASE / f"{n}.json"\nz = (ROOT / "d/e").glob("*.py")\n'
    assert {"scheduler.py", "scene3d/library.py", "scene3d/library/catalog.py", "a/b/c.json", "a/b/*", "d/e/*.py"} <= reads("t.py", python)
    assert reads("x/t.cs", 'File.ReadAllText(Path.Combine(root, "a", "b.json"));') == {"a/b.json"}
    assert reads("x/tests/t.ts", "readFileSync(new URL('../../a/b.json', import.meta.url))") == {"a/b.json"}
    # joined in the other ways of the same languages, whole or by a variable
    python = 'x = Path(ROOT, "a", "b.json")\nBASE = os.path.join(ROOT, "c")\ny = os.path.join(BASE, "d.json")\nz = ROOT.joinpath("e", "f.json").read_text()\nw = "/".join(names)\n'
    assert {"a/b.json", "c/d.json", "e/f.json"} <= reads("t.py", python)
    node = "readFileSync(join(repoRoot, 'a', 'b.json'));\nresolve(here, '..', '..', 'c', 'd.json');"
    assert {"a/b.json", "c/d.json"} <= reads("x/tests/t.ts", node)
    files = {"animation/src/lint/motion.ts", "docs/x.html"}
    outside = missing("worker", "worker/tests/test_x.py", 'ROOT / "docs" / "x.html"', files, {})
    assert outside == {"docs/x.html"} and missing("frontend", "frontend/tests/x.test.ts", "'../../animation/src/lint/motion.ts'", files, {}) == set()
