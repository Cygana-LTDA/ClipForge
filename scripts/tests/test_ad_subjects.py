"""The quick level runs only the subject of the vertical ad that changed and who imports it (suite_map.AD_SUBJECTS).
That is safe while the table follows the imports: this file reads them and fails when a subject starts to import another
one that the table does not know."""
import ast
import functools
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
import suite_map  # noqa: E402

AD = REPO / "verticalad"
SUBJECTS = list(suite_map.AD_SUBJECTS)
DOOR = {name: home.partition(":")[0] for name, home in ast.literal_eval(re.search(
    r"^_DOOR = (\{.*?^\})", (AD / "scripts" / "montagem" / "for_scene3d.py").read_text(encoding="utf-8"), re.M | re.S)[1]).items()}      # name -> file of the ad
OF_THE_ASSEMBLER = {"take_speech", "plate_filters"}
ASSEMBLER = re.compile(rf"\bad(?:\(\))?\.({'|'.join(name for name, home in DOOR.items() if home in OF_THE_ASSEMBLER)})\b")
OWN_FILE = re.compile(r"(?:[\w-]+/)*([\w-]+)\.py")


def modules(kind: str) -> dict[str, str]:
    """{module name: subject} of verticalad/scripts or verticalad/tests."""
    return {p.stem: p.parent.name for s in SUBJECTS for p in (AD / kind / s).glob("*.py")}


@functools.lru_cache(maxsize=None)              # one reading a file, for all the tests here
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
                  if (runs := suite_map.AD_SUBJECTS[used]) is not None and user not in runs)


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


def sources() -> dict[str, str]:
    """{module name: text} of the scripts and of the tests, with the helpers at the root of the tests. conftest.py serves them all."""
    files = [p for kind in ("scripts", "tests") for s in SUBJECTS for p in (AD / kind / s).glob("*.py")] + list((AD / "tests").glob("*.py"))
    return {p.stem: p.read_text(encoding="utf-8-sig") for p in files if p.stem != "conftest"}


def called_for(used: str, texts: dict[str, str], only_in: dict[tuple[str, str], set[str]]) -> set[str]:
    """The test files that a change in this file of the build has to call: the ones that import it, or a script or test that does.
    Of a script that uses it in a few functions (only_in), the ones that name them."""
    import_it = lambda module: {name for name, text in texts.items() if module in text and module in imported(text)}
    users = import_it(used)
    wanted = {name for name in users if name.startswith("test_")}
    for user in users:
        some = only_in.get((used, user))
        wanted |= {name for name in import_it(user) if name.startswith("test_")
                   and (some is None or re.search(rf"\b({'|'.join(some)})\b", texts[name]))}
    return {f"{name}.py" for name in wanted}


def where_used(used: str, text: str) -> set[str]:
    """The functions of a script that use a module or a name taken from it; "" is the body of the file."""
    tree, mine = ast.parse(text), {used}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == used or isinstance(n, ast.Import):
            mine |= {a.asname or a.name for a in n.names if isinstance(n, ast.ImportFrom) or a.name == used}
    return {getattr(n, "name", "") for n in tree.body if not isinstance(n, (ast.Import, ast.ImportFrom))
            if any(isinstance(x, ast.Name) and x.id in mine for x in ast.walk(n))}


def test_a_file_of_the_build_calls_the_tests_that_go_through_it():
    texts = sources()
    carry = {used: {f"test_{name}.py" for name in names} for used, names in suite_map.AD_ONLY_CARRY.items()}
    late = [f"{used}: falta {name}" for used, runs in suite_map.AD_BUILD_FILES.items()
            for name in sorted(called_for(used, texts, suite_map.AD_USED_ONLY_IN) - set(runs) - carry.get(used, set()))]
    assert not late, "atualize AD_BUILD_FILES no scripts/suite_map.py:\n" + "\n".join(late)
    assert {name.removesuffix(".py") for runs in suite_map.AD_BUILD_FILES.values() for name in runs} <= texts.keys()
    for (used, user), functions in suite_map.AD_USED_ONLY_IN.items():
        assert where_used(used, texts[user]) == functions, f"{user}.py: outra função usa o {used}.py; reveja AD_USED_ONLY_IN"
    small = {"test_a": "import sound", "mix": "from sound import cut\ndef apply(): cut()\ndef scan(): pass", "test_b": "import mix\nmix.apply()",
             "test_c": "import mix\nmix.scan()", "test_d": "import test_a", "test_e": ""}
    assert where_used("sound", small["mix"]) == {"apply"} and where_used("sound", "import sound\nX = sound.X") == {""}
    assert called_for("sound", small, {}) == {"test_a.py", "test_b.py", "test_c.py", "test_d.py"}
    assert called_for("sound", small, {("sound", "mix"): {"apply"}}) == {"test_a.py", "test_b.py", "test_d.py"}


SOUND = re.compile(r"\bad_sound\b|\.wav\b|\bstage_audio\b|\bstage_music\b|loudn|\bmusic\b")


def test_what_is_left_out_of_the_sound_never_looks_at_it():
    """They go through build.py and only carry the mix. One that opens it, or changes the music, has to run with the sound."""
    texts, left = sources(), suite_map.AD_ONLY_CARRY
    assert left.keys() == {"ad_sound"}
    looks = {name: SOUND.findall(texts[f"test_{name}"]) for name in left["ad_sound"]}
    assert not {name: words for name, words in looks.items() if words}, "este teste olha o som: tire-o de AD_ONLY_CARRY"
    assert SOUND.search(texts["test_sample_ad"]) and SOUND.search(texts["test_determinism"])
    kept = set(suite_map.AD_BUILD_FILES["ad_sound"])
    assert {"test_sample_ad.py", "test_build_incremental.py", "test_build_plan.py", "test_build_range.py", "test_determinism.py"} <= kept
    assert not kept & {f"test_{name}.py" for name in left["ad_sound"]}


def test_a_change_in_the_sound_leaves_the_picture_alone_and_two_files_call_everything():
    ask = lambda *names: suite_map.plan_changed([f"verticalad/{name}.py" for name in names])[0]["vertical-ad"]
    sound = ask("scripts/montagem/ad_sound")
    assert "test_voice_sync.py" in sound and not {"test_layers.py", "test_ad_color.py", "test_caption_style.py", "test_generate_track.py"} & set(sound)
    assert ask("scripts/montagem/ad_sound", "tests/montagem/test_voice_sync") == sound
    assert ask("scripts/montagem/ad_sound", "scripts/montagem/ui_frames") == ask("scripts/montagem/take_plates") == ask("scripts/montagem/novo") == []
    alone, texts = [f"test_{name}" for name in suite_map.AD_BUILD_TESTS], sources().values()
    shared = [name for name in alone for text in texts if name in text and name in imported(text)]
    assert not shared, "outro teste importa este: ele não pode chamar só a si"


def test_every_file_of_the_ad_has_a_subject_and_a_name_of_its_own():
    assert sorted(p.name for p in (AD / "scripts").iterdir() if p.is_dir() and p.name != "__pycache__") == sorted(SUBJECTS)
    assert [p.name for p in (AD / "scripts").glob("*.py")] == ["adpaths.py"]
    assert [p.name for p in (AD / "tests").glob("test_*.py")] == []            # outside a subject no rule would pick it
    files = [p for kind in ("scripts", "tests") for s in SUBJECTS for p in (AD / kind / s).glob("*.py")]
    assert len({p.stem for p in files}) == len(files)                          # they are imported by name
    for s, runs in suite_map.AD_SUBJECTS.items():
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
        # the folder of the ad is alone on sys.path when one of its files is the command: audio/, formats/ and media/ are at the root of the repository
        other = [line for m, line in lines.items() if m in queue or m and m.split(".")[0] in ("audio", "formats", "media", "scene3d") or known.get(m, subject) != subject]
        if other and not lines.get("adpaths", 10 ** 9) < min(other):
            wrong.append(name)
    assert wrong == []


def test_the_room_and_the_plan_of_the_person_do_not_load_the_assembler():
    """The room needs where the person stands (layer_plan.py), not build.py. The pilot makes a whole ad."""
    users = {p.name for p in (REPO / "scene3d").rglob("*.py") if "tests" not in p.parts and ASSEMBLER.search(p.read_text(encoding="utf-8"))}
    assert users == {"pilot.py"}
    seen = loaded_with({"layer_plan"})
    assert "adlib" in seen and "build" not in seen


def test_the_door_of_the_room_hands_over_what_the_ad_uses_and_calls_its_tests():
    """scene3d/for_ad.py: a name that nobody asks for only widens the door, and one that it does not have fails while the ad is built."""
    sys.path.insert(0, str(REPO))
    from scene3d import for_ad
    asked = {name for p in (AD / "scripts").rglob("*.py") for name in re.findall(r"\bfor_ad\.(?!py\b)(\w+)", p.read_text(encoding="utf-8"))}
    assert asked == set(for_ad.__all__) and all(callable(getattr(for_ad, name)) for name in asked)
    with pytest.raises(AttributeError, match="a porta tem"):
        for_ad.resolve_scene
    code = "import sys; from scene3d import for_ad; [getattr(for_ad, n) for n in for_ad.__all__]; print(*(m.__file__ for n, m in sys.modules.items() if n.startswith('scene3d')), sep='\\n')"
    opened = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, check=True).stdout.split("\n")
    files = {Path(f).relative_to(REPO).as_posix() for f in opened if f}
    assert len(files) > 20
    late = {f for f in files if not {"test_scene3d_source.py", "test_scene_move.py"} <= set(suite_map.plan_changed([f])[0]["vertical-ad"])}
    assert not late, "ponha a regra em CHANGE_RULES, no scripts/suite_map.py"


def test_the_tools_do_not_load_the_rules_of_the_ad():
    """A rule of edit.json that changes reaches only who reads an edit: the command of the cut-out and these tools open without them. The cut-out
    and the face themselves, which the application copies, are in media/, and it uses nothing of the ad (boundaries.json)."""
    rules = {"adlib", "ad_grade", "ad_limits", "capstyle", "field_check"}
    assert loaded_with({"adlib"}) >= rules
    assert not loaded_with({"matte", "speech", "module_home", "build_cache"}) & rules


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
    room = loaded_with({"for_scene3d", *DOOR.values()} - OF_THE_ASSEMBLER)
    assembled = {name for name, subject in modules("scripts").items() if subject == "montagem"} - room
    assert set(suite_map.AD_ASSEMBLER) == assembled and {"layer_plan", "contact_shadow", "scene_light", "scene_move"} <= room
    opens = re.compile(ASSEMBLER.pattern + r"|\bimport [^\n]*\bpilot\b")
    users = {p.name for p in (scene / "tests").glob("test_*.py") if "e2e" not in p.name and opens.search(p.read_text(encoding="utf-8"))}
    assert users == set(suite_map.AD_ASSEMBLER_USERS_SCENE3D)


def test_the_scene_tests_that_use_the_ad_are_in_the_rule():
    """Cenário 3D reaches the ad through scene3d/person/adlink.py. The e2e files start Blender: only by name."""
    uses = re.compile(r"\b(adlink|adlib|capface)\b")
    found = {p.name for p in (REPO / "scene3d" / "tests").glob("test_*.py")
             if "e2e" not in p.name and uses.search(p.read_text(encoding="utf-8"))}
    assert found <= set(suite_map.AD_USERS_SCENE3D)
    assert {modules("scripts")[home] for home in DOOR.values()} <= set(suite_map.AD_SUBJECTS_SCENE3D)


def test_the_door_of_the_ad_hands_over_what_the_room_uses_and_opens_nothing_before():
    """verticalad/scripts/montagem/for_scene3d.py: a name that nobody asks for only widens the door, and one that it does not have fails in the render."""
    asked = {name for p in (REPO / "scene3d").rglob("*.py") for name in re.findall(r"\bad(?:\(\))?\.(\w+)", p.read_text(encoding="utf-8"))}
    assert asked == set(DOOR)
    code = ("import sys; from scene3d.person import adlink; door = adlink.ad(); print(sorted({'adlib', 'capface', 'numpy'} & set(sys.modules)));"
            "[getattr(door, name) for name in door.__all__]")
    opened = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True)
    assert (opened.returncode, opened.stdout.strip()) == (0, "[]"), opened.stderr
