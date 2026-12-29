"""suite_map.API_FOLDERS: a change in one of these folders of the API runs only some of its tests, so the list has to have
every one that can break. It is counted here again, from the types that each file declares and names."""
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
import boundaries  # noqa: E402
import suite_map  # noqa: E402

API, TESTS = REPO / "backend/src/ClipForge.Api", REPO / "backend/tests/ClipForge.Api.Tests"
NAME = re.compile(r"\b[A-Z]\w+")
WIRING = {"ClipForgeServices.cs", "Program.cs"}                 # they name every service; API_ALWAYS has their tests


def sources(folder: Path) -> dict[str, tuple[set[str], set[str]]]:
    """{file: (types it declares, names it uses)}"""
    out = {}
    for path in folder.rglob("*.cs"):
        if not {"bin", "obj", "Migrations"} & set(path.relative_to(folder).parts):
            text = boundaries.cs_code(path.read_text(encoding="utf-8-sig"))
            out[path.relative_to(folder).as_posix()] = set(boundaries.CS_TYPE.findall(text)), set(NAME.findall(text))
    return out


def reached(folder: str, api: dict, tests: dict) -> set[str]:
    """The test files that name a type of the folder, or of a file that uses it."""
    mine = {name for file, (own, _) in api.items() if file.startswith(f"Services/{folder}/") for name in own}
    types = mine | {name for file, (own, used) in api.items() if used & mine and Path(file).name not in WIRING for name in own}
    return {file for file, (_, used) in tests.items() if used & types}


@pytest.fixture(scope="module")
def code():
    return sources(API), sources(TESTS)


def facts(file: str) -> list[str]:
    """Class.Method of each test. A class can be in many files, as SequenceReviewTests is: there each test counts by itself."""
    found, of = [], ""
    for line in re.finditer(r"^(?:public|internal) [\w ]*class (\w+)|\[\w*(?:Fact|Theory)\b[\s\S]*?\bpublic (?:async )?(?:Task|void) (\w+)", (TESTS / file).read_text(encoding="utf-8-sig"), re.M):
        of = line[1] or of
        found += [f"{of}.{line[2]}"] if line[2] else []
    return found


@pytest.mark.parametrize("folder", suite_map.API_FOLDERS)
def test_every_test_that_a_folder_reaches_is_called(code, folder):
    listed = {*suite_map.API_FOLDERS[folder], *suite_map.API_ALWAYS}
    missing = {test for file in reached(folder, *code) for test in facts(file) if not any(name in test for name in listed)}
    assert not missing, f"acrescente em suite_map.API_FOLDERS[{folder!r}]"


def test_every_listed_class_exists(code):
    declared = {test for file in code[1] for test in facts(file)}
    listed = {*suite_map.API_ALWAYS, *(name for names in suite_map.API_FOLDERS.values() for name in names)}
    assert not {name for name in listed if not any(name in one for one in declared)}
    assert all((API / "Services" / folder).is_dir() for folder in suite_map.API_FOLDERS)


def test_a_test_of_who_uses_the_folder_is_reached():
    api = {"Services/Som/Onda.cs": ({"Onda"}, set()), "Services/Video/Corte.cs": ({"Corte"}, {"Onda"}), "Services/ClipForgeServices.cs": ({"Wiring"}, {"Onda"})}
    tests = {"OndaTests.cs": (set(), {"Onda"}), "CorteTests.cs": (set(), {"Corte"}), "WiringTests.cs": (set(), {"Wiring"}), "CorTests.cs": (set(), {"Cor"})}
    assert reached("Som", api, tests) == {"OndaTests.cs", "CorteTests.cs"}
    assert suite_map.plan_changed(["backend/src/ClipForge.Api/Services/Editing/X.cs"])[0]["api"] == []               # the other folders run it all
