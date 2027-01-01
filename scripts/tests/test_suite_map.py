"""The map of the tests (scripts/suite_map.py): what each suite runs and which ones a changed file calls."""
import ast
import json
import re
import subprocess
import sys
from functools import cache
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import changes, commands, common, outputs, rendering  # noqa: E402
import run_tests  # noqa: E402
import scheduler  # noqa: E402
import skills_catalog  # noqa: E402
import suite_map  # noqa: E402

TAUGHT_TEST = "test_check_skills.py::test_repository_follows_the_standard"
MEDIA_USERS = {"media": [], "vertical-ad": [], "scene3d": suite_map.AD_USERS_SCENE3D, "library": [], "scripts": ["test_ad_subjects.py", "test_suite_map.py"]}


def test_every_suite_points_at_something_that_exists():
    for name, steps in suite_map.SUITES.items():
        for step in steps:
            base = common.ROOT / step.cwd
            if step.kind == "npm":
                assert f'"{step.target}"' in (base / "package.json").read_text(encoding="utf-8"), name
            else:
                assert (base / step.target.split("*", 1)[0]).exists(), f"{name}: {step.target}"


def test_both_dotnet_projects_cap_xunit_at_two_threads():
    for project in ("ClipForge.Core.Tests", "ClipForge.Api.Tests"):
        folder = common.ROOT / "backend" / "tests" / project
        assert '"maxParallelThreads": 2' in (folder / "xunit.runner.json").read_text(encoding="utf-8")
        assert 'Update="xunit.runner.json" CopyToOutputDirectory="PreserveNewest"' in \
            (folder / f"{project}.csproj").read_text(encoding="utf-8-sig")


def test_the_frontend_suite_runs_its_tests_before_the_build():
    steps = suite_map.SUITES["frontend"]
    assert [(s.kind, s.target, s.tests) for s in steps] == [
        ("node", "tests/**/*.test.ts", True), ("npm", "build", False), ("npm", "lint", False)]
    scripts = json.loads((common.ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))["scripts"]
    assert scripts["test"] == f'node --test "{steps[0].target}"'          # the two stay the same command


def test_who_reads_the_build_of_the_animation_makes_it_first():
    """It is not in Git: the library failed in a folder opened by hand until somebody ran the animation (26/12/2026)."""
    for suite in outputs.SHARED_OUTPUT["animation"]:
        first = suite_map.SUITES[suite][0]
        assert (first.kind, first.target, first.cwd, first.tests) == ("npm", "build", "animation", False), suite


def test_every_suite_has_a_first_guess_of_its_time():
    assert set(suite_map.SUITE_SECONDS) == set(suite_map.SUITES)


@pytest.mark.parametrize("files, expected", [
    (["backend/src/ClipForge.Core/Editing/X.cs"], {"core": [], "api": []}),
    (["animation/render/lib/a.mjs"], {"animation-render": []}),
    (["animation/src/a.ts"], {"animation": [], "animation-render": [], "frontend": []}),
    (["animation/scripts/new-template.ts"], {"animation": []}),
    (["verticalad/scripts/comum/module_home.py"], {"scripts": [], "vertical-ad": [], "scene3d": suite_map.AD_USERS_SCENE3D}),
    # the tools of media/ call who uses them, by import or by the copy beside the API
    (["media/tests/test_media_tools.py"], {"media": [], "scripts": ["test_map_reads.py"]}),
    (["media/media_cache.py"], {**MEDIA_USERS, "worker": ["test_person_matting.py"]}),
    (["media/matte.py"], {**MEDIA_USERS, "worker": ["test_person_matting.py"]}),
    (["media/face_net.py"], {"media": [], "worker": [], "scripts": MEDIA_USERS["scripts"]}),
    (["media/media_tools.py"], {**MEDIA_USERS, "worker": ["test_person_matting.py", "test_reframing_follow.py"], "api": ["--filter", "FullyQualifiedName~SequenceReframing"]}),
    (["media/face.py"], {**MEDIA_USERS, "worker": ["test_reframing_follow.py"], "api": ["--filter", "FullyQualifiedName~SequenceReframing"]}),
    (["media/browser.cjs"], {**MEDIA_USERS, "carousel": [], "api": ["--filter", "FullyQualifiedName~MotionRendering"], "scripts": [*MEDIA_USERS["scripts"], "test_browser_choice.py"]}),
    (["media/browser.py"], {**MEDIA_USERS, "motion-composer": [], "carousel": [], "scripts": [*MEDIA_USERS["scripts"], "test_browser_choice.py"]}),
    (["carousel/motion.cjs"], {"carousel": [], "api": ["--filter", "FullyQualifiedName~Motion"], "scripts": ["test_browser_choice.py"]}),
    (["carousel/canvas.mjs"], {"carousel": [], "api": ["--filter", "FullyQualifiedName~Motion"], "frontend": []}),
    (["carousel/tests/test_motion_carousel.py"], {"carousel": [], "scripts": ["test_map_reads.py"]}),
    (["animation/fixtures/x.json"], {"core": ["--filter", "FullyQualifiedName~Animation"], "animation": []}),
    (["scripts/check_skills.py"], {"scripts": []}),
    (["docs/index.html", "skills/clipforge-vertical-ad/SKILL.md"], {"scripts": []}),
    # a contract shared by Python and C# runs on both sides
    (["scheduler/job-resources.json"],
     {"scripts": [], "scheduler": [], "vertical-ad": suite_map.SCHEDULER_USERS_AD, "animation-benchmarks": [], "scene3d": ["test_render.py"],
      "api": suite_map.SCHEDULER_FILTER}),
    (["backend/src/ClipForge.Api/Services/Scheduling/JobResourceTable.cs"],
     {"scheduler": suite_map.SCHEDULER_TESTS, "api": []}),
    (["backend/tests/ClipForge.Api.Tests/JobMemoryTests.cs"], {"scheduler": suite_map.SCHEDULER_TESTS, "api": [], "scripts": ["test_map_reads.py", "test_suite_map.py"]}),
    # a word of a route changes the record, and only who reads it runs; the other files of the folder still call them all
    (["backend/tests/ClipForge.Api.Tests/Fixtures/api-routes.txt"],
     {"api": ["--filter", "FullyQualifiedName~RouteRecordTests|FullyQualifiedName~RouteListTests|FullyQualifiedName~ApiPipelineTests|FullyQualifiedName~ApiEmptyBodyTests"], "scripts": ["test_docs_index.py"]}),
    (["backend/tests/ClipForge.Api.Tests/RouteRecord.cs"], {"api": [], "scripts": ["test_map_reads.py", "test_suite_map.py"]}),
    (["backend/tests/ClipForge.Api.Tests/Fixtures/outro.txt"], {"api": []}),
    # what a test of another module reads
    (["backend/tests/ClipForge.Core.Tests/Fixtures/word-box.json"], {"core": [], "frontend": ["tests/sequenceWordBox.test.ts"]}),
    (["animation/src/lint/motion.ts"], {"animation": [], "animation-render": [], "frontend": [], "scene3d": ["test_flash.py"]}),
    (["library/index.py"], {"library": [], "vertical-ad": ["test_sfx_file.py"]}),
    (["library/__main__.py"], {"library": [], "vertical-ad": ["test_sfx_file.py"]}),
    # the vertical ad runs the subject that changed and the ones that import it
    (["verticalad/scripts/trilha/music.py"], {"scripts": [], "vertical-ad": ["trilha"]}),
    (["verticalad/tests/material/test_sync.py"], {"scripts": [], "vertical-ad": ["material", "comum", "legenda", "montagem", "revisao"]}),
    (["canais/lotus.md"], {"scripts": []}),
    (["skills/clipforge-story-animation/SKILL.md"], {"scripts": [], "audio": ["test_acervo_do_som.py"], "pixelstudio": ["test_organizacao.py"]}),
    (["pixelstudio/README.md"], {"audio": ["test_acervo_do_som.py"], "pixelstudio": ["test_organizacao.py"]}),
    (["pixelstudio/historias/shiva-plantao/video.py"], {"pixelstudio": ["test_historias.py"]}),
    (["pixelstudio/historias/shiva-plantao/LEIA.md"], {"audio": ["test_acervo_do_som.py"], "pixelstudio": ["test_historias.py", "test_organizacao.py"]}),
    (["skills/clipforge-narrative-production/fixtures/publication-manifest.example.json"],
     {"scripts": [], "api": ["--filter", "FullyQualifiedName~PublicationArchiveTests"]}),
    (["backend/tools/ClipForge.Color/ColorTables.cs"], {"core": ["--filter", "FullyQualifiedName~ColorProgram"], "vertical-ad": ["test_ad_color.py"]}),
    (["backend/src/ClipForge.Core/Color/Grading.cs"], {"core": [], "api": [], "vertical-ad": ["test_ad_color.py"]}),
    (["backend/src/ClipForge.Api/Services/Editing/Color/GradeGraph.cs"], {"api": [], "vertical-ad": ["test_ad_color.py"]}),
    (["backend/tests/ClipForge.Api.Tests/Fixtures/color-filter.json"], {"api": [], "vertical-ad": ["test_ad_color.py"]}),
    (["backend/tests/ClipForge.Core.Tests/Fixtures/color-curves.json"], {"core": [], "frontend": ["tests/sequenceColor.test.ts"]}),
    (["backend/src/ClipForge.Api/Services/Editing/Color/SequencePerson.cs"], {"api": [], "worker": ["test_person_matting.py"]}),
    (["backend/src/ClipForge.Api/ClipForge.Api.csproj"], {"api": [], "worker": ["test_person_matting.py"]}),
    (["backend/src/ClipForge.Core/Animation/AnimationLint.cs"], {"core": [], "api": [], "animation": ["tests/f5-close.test.ts", "tests/lint-pattern.test.ts"]}),
    (["backend/tests/ClipForge.Core.Tests/Fixtures/sequence-stage.json"],
     {"core": [], "api": ["--filter", "FullyQualifiedName~SequenceStageLayoutTests"], "frontend": ["tests/sequenceStage.test.ts"]}),
    (["backend/tests/ClipForge.Core.Tests/Fixtures/source-framing.json"], {"core": [], "frontend": ["tests/sequenceFraming.test.ts"]}),
    # the narration is apart from the rest of the sound, and the voice benchmark imports it
    (["audio/narracao/narrate.py"], {"narration": [], "animation-benchmarks": []}),
    (["worker/reframing/detect.py"], {"worker": [], "api": ["--filter", "FullyQualifiedName~SequenceReframing"]}),
    # the room opens build.py in two files only, and the plan of the person in all of them
    (["verticalad/scripts/montagem/build.py"], {"scripts": [], "vertical-ad": [], "scene3d": ["test_boards.py", "test_fit.py"]}),
    (["verticalad/scripts/montagem/layer_plan.py"], {"scripts": [], "vertical-ad": [], "scene3d": suite_map.AD_USERS_SCENE3D}),
    (["verticalad/scripts/montagem/scene_move.py"], {"scripts": [], "vertical-ad": [], "scene3d": suite_map.AD_USERS_SCENE3D}),
    (["verticalad/covers/cover.js"], {"scripts": [], "vertical-ad": ["recorte"]}),
    (["verticalad/renderer/frames.js"], {"scripts": [], "vertical-ad": []}),
    (["skills/clipforge-vertical-ad/brands/pixel/brand.json"],
     {"scripts": [], "library": [], "vertical-ad": [], "scene3d": ["test_registry.py"], "motion-composer": []}),
    (["animation/src/brand/lotus.guide.ts"], {"animation": [], "animation-render": [], "frontend": [], "library": [], "motion-composer": []}),
    (["library/brand_copies.py"], {"library": [], "motion-composer": []}),
    ([f"skills/clipforge-{'motion-composer'}/scripts/motion_base.py"],     # in parts: naming it is not using it (check_skills.py)
     {"scripts": [], "library": [], "motion-composer": []}),
    (["pixelstudio/estudio.py"], {"pixelstudio": [], "library": []}),
    # the sound calls its own suite, and of the others only the tests that go through it
    (["audio/compor/comum.py"], {"audio": [], "pixelstudio": ["test_hd_por_dentro.py"]}),
    (["audio/editar/corte.py"], {"audio": [], "pixelstudio": suite_map.SOUND_USERS_STUDIO}),
    (["audio/acervo/sons/clima.py"], {"audio": [], "library": []}),
    (["audio/comandos/sons.py"], {"audio": [], "vertical-ad": ["test_sfx_file.py"]}),
    (["audio/tratar/lugar.py", "audio/README.md"], {"audio": []}),
    # the ad, the carousel, the composer and the room take it from the door
    (["audio/analisar/sincronia.py"], {"audio": suite_map.AUDIO_TESTS["analisar/sincronia"], "vertical-ad": ["test_sync.py"]}),
    (["audio/tests/test_sincronia.py"], {"audio": ["test_sincronia.py"], "scripts": ["test_map_reads.py"]}),
    (["audio/editar/virada.py"], {"audio": suite_map.AUDIO_TESTS["editar/virada"], "motion-composer": []}),
    (["audio/analisar/janelas.py"], {"audio": suite_map.AUDIO_TESTS["analisar/janelas"], "animation-composer": []}),
    (["audio/comandos/climas.py"], {"audio": suite_map.AUDIO_TESTS["comandos/climas"], "scripts": ["test_script_help.py"], "vertical-ad": ["trilha", "test_build_music_endings.py"]}),
    (["pixelstudio/comandos/imagens.py"], {"pixelstudio": [], "library": []}),
    (["animation/scripts/lib/preview-plan.ts"], {"animation": [], "library": []}),
    (["animation/scripts/preview.ts"], {"animation": [], "library": []}),
    (["skills/clipforge-clips-from-video/tests/test_produce_clips.py"], {"scripts": [], "clip-producer": []}),
    (["verticalad/README.md"], {"scripts": []}),
    # the shared video formats: only the tests that compare the copies, never a whole suite
    (["formats/formats.json"], suite_map.FORMAT_PARITY),
    (["formats/__init__.py"], {"scripts": ["test_formats.py"], "pixelstudio": ["test_formato.py"], "animation-composer": ["test_composer.py"],
                               "vertical-ad": ["test_zones.py"], "scene3d": ["test_lint.py"]}),
    # the areas of the screen: everything of the ad, and who else draws with them
    (["formats/zones.py"], {"scripts": ["test_zones.py", "test_ad_subjects.py"], "vertical-ad": [], "scene3d": suite_map.AD_USERS_SCENE3D, "animation": ["tests/captions.test.ts"]}),
    (["formats/formats.json", "pixelstudio/motor/motor.py"], {**suite_map.FORMAT_PARITY, "pixelstudio": []}),
    (["README.md"], {}),
])
def test_changed_files_choose_their_suites(files, expected):
    plan, unmapped = suite_map.plan_changed(files)
    # code also asks for the links between the modules, and what may be a function of the system, for the Skill that teaches it
    for asks, tests in ((suite_map.LINKS, ["test_boundaries.py"]), (suite_map.TAUGHT, [TAUGHT_TEST]), (suite_map.API_USES, ["test_api_folders.py"])):
        if any(asks.match(f) for f in files):
            focused = expected.get("scripts")
            expected = {**expected, "scripts": [] if focused == [] else [*(focused or []), *tests]}
    assert plan == expected
    assert unmapped == (files if not expected else [])


@pytest.mark.parametrize("name, asks", [
    (skills_catalog.ROUTES, True), (skills_catalog.NAVIGATION, True), *((name, True) for name in skills_catalog.NPM), ("audio/__main__.py", True), ("animation/render/tools/dxgi-adapters.ps1", True),
    ("frontend/src/shared/api.ts", False), ("animation/src/runtime.ts", False), ("audio/tests/test_mistura.py", False), ("README.md", False)])
def test_whoever_creates_a_function_runs_the_check_of_the_skills(name, asks):
    """Only the test that reads the tree, never the whole suite because of it."""
    chosen = suite_map.plan_changed([name])[0].get("scripts", [])
    assert (TAUGHT_TEST in chosen) is asks


def test_the_check_of_the_skills_is_called_by_all_that_the_catalogue_reads():
    files = changes.git_lines(common.ROOT, "ls-files", "-z")
    read = [f for f in files if f.endswith(skills_catalog.PROGRAM_SUFFIXES) and not skills_catalog.NOT_A_PROGRAM.search(f)]
    assert len(read) > 100 and [f for f in read if not suite_map.TAUGHT.match(f)] == []


def test_a_new_folder_with_code_still_asks_for_a_rule():
    plan, unmapped = suite_map.plan_changed(["pasta_nova/a.py"])
    assert plan == {"scripts": ["test_boundaries.py", TAUGHT_TEST]} and unmapped == ["pasta_nova/a.py"]


def test_every_versioned_file_has_a_rule_or_is_on_the_list_of_what_nothing_tests():
    # the new ones too: whoever creates a file finds out before the commit
    files = changes.git_lines(common.ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    _, unmapped = suite_map.plan_changed(files)
    lost = [f for f in unmapped if not suite_map.NO_SUITE.match(f)]
    assert not lost, f"dê uma regra em CHANGE_RULES, no scripts/suite_map.py (ou NO_SUITE, se for só texto) a: {lost[:10]}"
    # and the focused side of every rule points at a test that is there
    for _, suites in suite_map.CHANGE_RULES:
        for suite, args in suites.items():
            assert not commands.missing_paths({suite: args or []}), suite
            for name in "|".join(args[1:]).split("|") if args and args[0] == "--filter" else []:
                word = name.partition("~")[2]
                if any(word in one for one in (*suite_map.API_ALWAYS, *sum(suite_map.API_FOLDERS.values(), ()))):
                    continue                    # a class or a test inside a file of another name: test_api_folders.py finds each one
                tests = [f for f in files if f.startswith("backend/tests/") and word in Path(f).stem]
                assert tests, f"nenhum arquivo de teste de .NET lembra {word}"


@pytest.mark.parametrize("name, free", [
    ("clipforge-animation-package_meu-video_rev2_pt-BR.json", True), ("clipforge-animation-package.json", False), ("outro.json", False),
    ("animation/clipforge-animation-package_a_rev1_en.json", False)])
def test_only_the_exported_packages_at_the_root_need_no_suite(name, free):
    assert bool(suite_map.NO_SUITE.match(name)) is free


def test_two_contract_filters_of_one_project_are_joined():
    plan, _ = suite_map.plan_changed(["animation/fixtures/a.json", "verticalad/scripts/comum/adlib.py"])
    assert plan["core"] == ["--filter", "FullyQualifiedName~Animation|FullyQualifiedName~VerticalAdEdit"]


def test_the_record_of_the_routes_calls_every_class_that_reads_it():
    tests = common.ROOT / "backend" / "tests" / "ClipForge.Api.Tests"
    readers = {path.stem for path in tests.glob("**/*.cs") if {"bin", "obj"}.isdisjoint(path.parts)
               and re.search(r"api-routes\.txt|ApiPipelineTests\.Routes\b", path.read_text(encoding="utf-8-sig"))}
    assert readers == set(suite_map.API_ROUTES_READERS)


def test_the_contract_runs_every_class_that_reads_its_fixtures():
    tests = Path(run_tests.__file__).parents[1] / "backend" / "tests" / "ClipForge.Api.Tests"
    readers = {path.stem for path in tests.glob("*.cs") if "SchedulerRepository.Fixtures" in path.read_text(encoding="utf-8")}
    named = [part.removeprefix("FullyQualifiedName~") for part in suite_map.SCHEDULER_FILTER[1].split("|")]
    assert "JobMemoryTests" in readers and all(any(name in reader for name in named) for reader in readers)
    folder = Path(scheduler.__file__).parent / "tests"
    assert {path.name for path in folder.glob("test_*.py") if '/ "fixtures" / "scheduler"' in path.read_text(encoding="utf-8")} \
        <= set(suite_map.SCHEDULER_TESTS)


def test_the_contract_filters_of_the_quick_level_still_name_something():
    """`--changed` runs them beside whole suites, so one that finds nothing would not be seen there."""
    backend = "".join(path.read_text(encoding="utf-8-sig") for path in (common.ROOT / "backend" / "tests").glob("*/**/*.cs"))
    declared = set(re.findall(r"\b(?:class|namespace|void|Task) (\w+)", backend))
    files_of = cache(commands.suite_files)                  # a hundred rules, nine suites: each folder is read once
    for _, suites in suite_map.CHANGE_RULES:
        for suite, args in suites.items():
            if args and args[0] == "--filter":
                assert all(any(word in name for name in declared) for word in re.findall(r"~(\w+)", args[1])), args
            elif args:
                files = files_of(suite)
                for name, _, test in (arg.partition("::") for arg in args):
                    found = [file for file in files if f"/{name}" in f"/{file}"]
                    assert found and (not test or f"def {test}(" in (common.ROOT / found[0]).read_text(encoding="utf-8")), (suite, args)


def test_every_file_the_application_loads_from_another_module_calls_the_test_that_checks_the_list():
    root = common.ROOT
    editing = root / "backend/src/ClipForge.Api/Services/Editing"
    names = lambda file, field: re.findall(r'"([\w./-]+\.(?:py|json))"', (editing / file).read_text(encoding="utf-8").split(f"string[] {field} =")[1].split(";")[0])
    person, detector = names("Color/SequencePerson.cs", "Files"), names("SequenceReframingRenderer.cs", "DetectorFiles")
    assert len(person) > 5 and len(detector) > 2
    for path in person:
        assert "worker" in suite_map.plan_changed([path])[0], path
    for name in detector:
        assert (root / name).is_file() and "FullyQualifiedName~SequenceReframing" in suite_map.plan_changed([name])[0]["api"][1], name


def test_the_end_to_end_suite_turns_its_switch_on_and_keeps_its_filter():
    step = suite_map.SUITES["animation-e2e"][1]
    assert dict(step.env) == {"CLIPFORGE_ANIMATION_E2E": "1"}
    assert commands.command_for(step, [], None)[-2:] == ["--filter", "FullyQualifiedName~EndToEnd"]
    assert commands.command_for(step, ["--filter", "A|B"], None)[-2:] == ["--filter", "(FullyQualifiedName~EndToEnd)&(A|B)"]


def test_every_animation_end_to_end_test_is_in_its_suite_and_marked_render():
    """A filter that matches nothing passes: a renamed class would leave the suite without a word."""
    tests = common.ROOT / "backend" / "tests" / "ClipForge.Api.Tests"
    found = 0
    for source in tests.glob("*.cs"):
        lines = source.read_text(encoding="utf-8-sig").splitlines()
        for number, line in enumerate(lines):
            if line.strip().startswith("[AnimationEndToEndFact]"):
                found += 1
                assert "EndToEnd" in source.stem and f"class {source.stem}" in "\n".join(lines), source.name
                assert rendering.RENDER_TRAIT in "\n".join(lines[number - 1:number + 2]), f"{source.name}:{number + 1}"
    assert found >= 4


def test_a_catalogue_the_library_reads_also_runs_the_library():
    own = {"scene3d/library/library.json": "scene3d", "pixelstudio/acervo/objetos/casa.py": "pixelstudio",
           "verticalad/caption-looks.json": "vertical-ad", "verticalad/scripts/revisao/library_page.py": "vertical-ad", "verticalad/scripts/revisao/library_samples.js": "vertical-ad", "skills/clipforge-vertical-ad/references/scenes.md": "scripts",
           "skills/clipforge-vertical-ad/brands/pixel/brand.json": "vertical-ad",
           "backend/src/ClipForge.Api/Services/NarrationVoices/NarrationEngines.cs": "api"}
    for path, suite in own.items():
        assert (common.ROOT / path).parent.is_dir(), path
        plan, _ = suite_map.plan_changed([path])
        assert plan["library"] == [] and suite in plan, path
    assert "library" not in suite_map.plan_changed(["scene3d/render/run.py", "pixelstudio/gente/gente.py", "library/README.md"])[0]


# The suites of who takes sound from the door of audio/. The studio is not here: it calls a few tests, chosen by hand (SOUND_USERS_STUDIO).
SOUND_USERS = ("vertical-ad", "motion-composer", "animation-composer", "scene3d")


def taken_from_the_door(source: str) -> set[str]:
    """The names a file takes from `audio`: `import audio [as x]` and x.name, or `from audio import name`."""
    if "import audio" not in source and "from audio import" not in source:      # reading the tree of every program takes a second
        return set()
    tree = ast.parse(source)
    called = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names if a.name == "audio"}
    return {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in called} \
        | {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "audio" and not n.level for a in n.names}


@cache
def sound_imports(file: str) -> set[str]:
    """The files of audio/ that one of them imports, also inside a function."""
    said = {m for n in ast.walk(ast.parse((common.ROOT / file).read_text(encoding="utf-8-sig")))
            for m in ([n.module, *(f"{n.module}.{a.name}" for a in n.names)] if isinstance(n, ast.ImportFrom) and n.module and not n.level
                      else [a.name for a in n.names] if isinstance(n, ast.Import) else ())}
    return {path for m in said if m.startswith("audio.") for path in (f"{m.replace('.', '/')}.py", f"{m.replace('.', '/')}/__init__.py")
            if (common.ROOT / path).is_file()}


def reached_in_the_sound(file: str) -> set[str]:
    seen, left = set(), [file]
    while left:
        if (one := left.pop()) not in seen:
            seen.add(one)
            left += sound_imports(one)
    return seen


def test_the_focused_tests_of_the_sound_are_all_that_reach_the_file():
    tests = {path.name: reached_in_the_sound(f"audio/tests/{path.name}") for path in (common.ROOT / "audio/tests").glob("test_*.py")}
    assert len(tests) > 15 and "audio/analisar/sincronia.py" in tests["test_sincronia.py"], "the reader of the imports stopped finding them"
    for file, called in suite_map.AUDIO_TESTS.items():
        missing = {name for name, reached in tests.items() if f"audio/{file}.py" in reached} - {test.split("::")[0] for test in called}
        assert (common.ROOT / f"audio/{file}.py").is_file() and not missing, f"{file}: atualize AUDIO_TESTS no scripts/suite_map.py com {missing}"
    imported = {f"{name}.py" for test in tests for name in re.findall(r"^\s*(?:from|import) (test_\w+)", (common.ROOT / "audio/tests" / test).read_text(encoding="utf-8"), re.M)}
    assert "test_climas.py" in imported and not imported & set(suite_map.AUDIO_ALONE)


def test_a_piece_of_the_sound_calls_the_suite_of_who_takes_it_from_the_door():
    """Also the pieces that it imports: the ad takes `analyze_track`, which goes down to audio/base."""
    door = next(ast.literal_eval(n.value) for n in ast.parse((common.ROOT / "audio/__init__.py").read_text(encoding="utf-8")).body
                if isinstance(n, ast.Assign) and n.targets[0].id == "_PORTA")
    programs = [path for name in subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "*.py"], cwd=common.ROOT, capture_output=True, text=True,
                                                encoding="utf-8", check=True).stdout.splitlines()
                if not name.startswith("audio/") and "tests" not in name.split("/") and (path := common.ROOT / name).is_file()]
    used = {path: names for path in programs if (names := taken_from_the_door(path.read_text(encoding="utf-8-sig")))}
    unknown = {f"{path.name}: audio.{name}" for path, names in used.items() for name in names - door.keys() if not name.startswith("__")}
    assert unknown <= {f"{path.name}: audio.oficina" for path in used}, "a porta (audio/__init__.py) não tem esse nome"
    taken = {(name, suite) for suite in SOUND_USERS for path, names in used.items()
             if path.is_relative_to(common.ROOT / suite_map.SUITES[suite][0].target.removesuffix("/tests")) for name in names}
    assert len(taken) > 40 and {suite for _, suite in taken} == set(SOUND_USERS), "the reader of the door stopped finding who uses it"
    files = {name: reached_in_the_sound(f"audio/{door[name].split(':')[0].replace('.', '/')}.py") for name, _ in taken}
    calls = {file: suite_map.plan_changed([file])[0] for file in set().union(*files.values())}
    late = {f"{name}: {file} não chama {suite}" for name, suite in taken for file in files[name] if suite not in calls[file]}
    assert not late, "ponha a regra em CHANGE_RULES, no scripts/suite_map.py"


def media_imports(source: str) -> set[str]:
    """The files of media/ that a program imports, also inside a function."""
    if "media" not in source:
        return set()
    said = {m for n in ast.walk(ast.parse(source)) for m in ([n.module, *(f"{n.module}.{a.name}" for a in n.names)] if isinstance(n, ast.ImportFrom) and n.module and not n.level
                                                             else [a.name for a in n.names] if isinstance(n, ast.Import) else ())}
    return {path for m in said if m.split(".")[0] == "media" for path in (f"{m.replace('.', '/')}.py", f"{m.replace('.', '/')}/__init__.py") if (common.ROOT / path).is_file()}


def module_of(path: str) -> str:
    """The first folder; each Skill is a module of its own, as in scripts/boundaries.py."""
    return "/".join(path.split("/")[:2 if path.startswith("skills/") else 1])


def test_a_tool_of_media_calls_the_suite_of_every_module_that_imports_it():
    """Also through another tool: the plates take media_cache, which takes safe_write and checkout."""
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "*.py"], cwd=common.ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.splitlines()
    text = {name: (common.ROOT / name).read_text(encoding="utf-8-sig") for name in listed if "tests" not in name.split("/") and (common.ROOT / name).is_file()}
    own = {name: media_imports(source) for name, source in text.items() if name.startswith("media/")}
    suite_of = {module_of(step.target): suite for suite, (*_, step) in suite_map.SUITES.items() if step.kind == "pytest"}
    users = {(module_of(name), file) for name, source in text.items() if module_of(name) not in ("media", "scripts") for file in media_imports(source)}
    assert {"verticalad", "scene3d", "library", "skills/clipforge-motion-composer"} <= {module for module, _ in users} and len(own) > 5, "the reader of the imports stopped finding them"
    late = set()
    for module, file in users:
        seen, left = set(), [file]
        while left:
            if (one := left.pop()) not in seen:
                seen.add(one)
                left += own[one]
        late |= {f"{one} não chama {suite_of.get(module, module)}" for one in seen if suite_of.get(module) not in suite_map.plan_changed([one])[0]}
    assert not late, "ponha a regra em CHANGE_RULES, no scripts/suite_map.py"


def test_the_door_of_the_sound_calls_the_two_tests_that_open_it():
    """Not everyone who comes in by it: every new function passes there, and what makes a name work is the file it comes from."""
    chosen, _ = suite_map.plan_changed(["audio/__init__.py"])
    assert chosen == {"scripts": ["test_suite_map.py", "test_boundaries.py", TAUGHT_TEST], "audio": ["test_acervo_do_som.py"], "narration": ["test_porta.py"]}
