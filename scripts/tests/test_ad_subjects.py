"""The quick level runs only the subject of the vertical ad that changed and who imports it (suite_map.AD_SUBJECTS).
That is safe while the table follows the imports: this file reads them and fails when a subject starts to import another
one that the table does not know."""
import ast
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
import run_tests  # noqa: E402
import suite_map  # noqa: E402

AD = REPO / "verticalad"
SUBJECTS = list(run_tests.AD_SUBJECTS)
OWN_FILE = re.compile(r"(?:[\w-]+/)*([\w-]+)\.py")


def modules(kind: str) -> dict[str, str]:
    """{module name: subject} of verticalad/scripts or verticalad/tests."""
    return {p.stem: p.parent.name for s in SUBJECTS for p in (AD / kind / s).glob("*.py")}


def imported(source: str) -> set[str]:
    """Names a file imports, at the top or inside a function, and the scripts it names as "x.py" to read or run them."""
    tree, out = ast.parse(source), set()
    prose = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.add(n.module.split(".")[0])
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in prose and (m := OWN_FILE.fullmatch(n.value)):
            out.add(m.group(1))
    return out


def edges(root: Path = AD) -> set[tuple[str, str, str]]:
    """(subject imported, subject that imports it, "file -> module")."""
    known = {**modules("scripts"), **modules("tests")}
    return {(known[name], s, f"{kind}/{s}/{p.name} -> {name}")
            for kind in ("scripts", "tests") for s in SUBJECTS for p in (root / kind / s).glob("*.py")
            for name in imported(p.read_text(encoding="utf-8-sig")) if name in known and known[name] != s}


def missing(found: set[tuple[str, str, str]]) -> list[str]:
    return sorted(f"{used}: falta {user} ({why})" for used, user, why in found
                  if (runs := run_tests.AD_SUBJECTS[used]) is not None and user not in runs)


def test_the_rule_knows_every_subject_that_imports_another():
    found = edges()
    assert len(found) > 100, "the reader of imports stopped finding them"
    assert missing(found) == [], "atualize AD_SUBJECTS no scripts/suite_map.py"


def test_an_import_the_rule_does_not_know_is_reported():
    assert missing({("trilha", "recorte", "scripts/recorte/matte.py -> music")}) == [
        "trilha: falta recorte (scripts/recorte/matte.py -> music)"]
    assert imported('def f():\n    import music\n') == {"music"}
    assert imported('run([py, str(SCRIPTS / "trilha/music.py")])') == {"music"}
    assert imported('"""music.py is another file."""') == set()


def test_every_file_of_the_ad_has_a_subject_and_a_name_of_its_own():
    assert sorted(p.name for p in (AD / "scripts").iterdir() if p.is_dir() and p.name != "__pycache__") == sorted(SUBJECTS)
    assert [p.name for p in (AD / "scripts").glob("*.py")] == ["adpaths.py"]
    assert [p.name for p in (AD / "tests").glob("test_*.py")] == []            # outside a subject no rule would pick it
    files = [p for kind in ("scripts", "tests") for s in SUBJECTS for p in (AD / kind / s).glob("*.py")]
    assert len({p.stem for p in files}) == len(files)                          # they are imported by name
    for s, runs in run_tests.AD_SUBJECTS.items():
        assert runs is None or (runs[0] == s and set(runs) <= set(SUBJECTS))
    text = (AD / "scripts" / "adpaths.py").read_text(encoding="utf-8")
    assert all(f'"{s}"' in text for s in SUBJECTS)


def test_a_script_that_imports_another_folder_calls_adpaths_first():
    known, queue = modules("scripts"), {p.stem for p in (REPO / "scheduler").glob("*.py")}
    wrong = []
    for name, subject in known.items():
        source = (AD / "scripts" / subject / f"{name}.py").read_text(encoding="utf-8-sig")
        lines = {m: n.lineno for n in ast.walk(ast.parse(source)) if isinstance(n, (ast.Import, ast.ImportFrom))
                 for m in ([a.name for a in n.names] if isinstance(n, ast.Import) else [n.module])}
        other = [line for m, line in lines.items() if m in queue or known.get(m, subject) != subject]
        if other and not lines.get("adpaths", 10 ** 9) < min(other):
            wrong.append(name)
    assert wrong == []


def test_the_room_and_the_plan_of_the_person_do_not_load_the_assembler():
    """The room needs where the person stands (layer_plan.py), not build.py. The pilot makes a whole ad."""
    users = {p.name for p in (REPO / "scene3d").rglob("*.py") if "tests" not in p.parts and "adlink.build()" in p.read_text(encoding="utf-8")}
    assert users == {"pilot.py"}
    seen = loaded_with({"layer_plan"})
    assert "adlib" in seen and "build" not in seen


def loaded_with(names: set[str]) -> set[str]:
    """The scripts of the ad in memory once these are imported."""
    known, seen, left = modules("scripts"), set(), list(names)
    while left:
        name = left.pop()
        seen.add(name)
        tree = ast.parse((AD / "scripts" / known[name] / f"{name}.py").read_text(encoding="utf-8-sig"))
        loaded = ast.Module([n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))], [])        # inside a function it loads later
        left += [m for m in imported(ast.unparse(loaded)) if m in known and m not in seen]
    return seen


def test_only_the_scene_tests_that_open_the_assembler_run_for_it():
    """A change in build.py runs two files of the Cenário 3D. The rest of what the room reads of `montagem` still runs them all."""
    scene = REPO / "scene3d"
    named = set(re.findall(r"^    import (\w+) as m$", (scene / "person" / "adlink.py").read_text(encoding="utf-8"), re.M))
    room = loaded_with(named - {"build"})
    assembled = {name for name, subject in modules("scripts").items() if subject == "montagem"} - room
    assert set(suite_map.AD_ASSEMBLER) == assembled and {"layer_plan", "contact_shadow", "scene_light", "scene_move"} <= room
    opens = re.compile(r"adlink\.build\(\)|\bimport [^\n]*\bpilot\b")
    users = {p.name for p in (scene / "tests").glob("test_*.py") if "e2e" not in p.name and opens.search(p.read_text(encoding="utf-8"))}
    assert users == set(suite_map.AD_ASSEMBLER_USERS_SCENE3D)


def test_the_scene_tests_that_use_the_ad_are_in_the_rule():
    """Cenário 3D reaches the ad through scene3d/person/adlink.py. The e2e files start Blender: only by name."""
    uses = re.compile(r"\b(adlink|adlib|capface)\b")
    found = {p.name for p in (REPO / "scene3d" / "tests").glob("test_*.py")
             if "e2e" not in p.name and uses.search(p.read_text(encoding="utf-8"))}
    assert found <= set(run_tests.AD_USERS_SCENE3D)
    named = set(re.findall(r"^    import (\w+) as m$", (REPO / "scene3d" / "person" / "adlink.py").read_text(encoding="utf-8"), re.M))
    assert named and {modules("scripts")[m] for m in named} <= set(run_tests.AD_SUBJECTS_SCENE3D)
