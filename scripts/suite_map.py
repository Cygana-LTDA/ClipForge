"""The map of the tests: which suites there are, what each one runs and which of them a changed file calls. Data and the two
functions that read it; scripts/run_tests.py runs them (docs/index.html#fila-recursos, «Suítes de teste»).

A new folder gets a rule in CHANGE_RULES, or a place in NO_SUITE when nothing tests it: test_suite_map.py reads the files
from Git and fails while one has neither.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    kind: str                       # pytest | dotnet | node | npm | script (a test program run by node itself)
    target: str                     # test path, project or npm script, relative to cwd
    cwd: str = "."
    tests: bool = True              # False: build or lint, skipped on a focused run
    filter: str = ""                # dotnet: always applied, joined to the filter of a focused run
    env: tuple[tuple[str, str], ...] = ()


SUITES: dict[str, tuple[Step, ...]] = {
    "scripts": (Step("pytest", "scripts/tests"),),
    "scheduler": (Step("pytest", "scheduler/tests"),),
    "vertical-ad": (Step("pytest", "verticalad/tests"),),
    "scene3d": (Step("pytest", "scene3d"),),
    "media": (Step("pytest", "media/tests"),),
    "carousel": (Step("pytest", "carousel/tests"),),
    "audio": (Step("pytest", "audio/tests"),),
    # the narration is isolated from the rest of the sound: neither suite runs for a change in the other
    "narration": (Step("pytest", "audio/narracao/tests"),),
    "pixelstudio": (Step("pytest", "pixelstudio/tests"),),
    # the build first: the manifest of the animation is not in Git, and an old one is of other code
    "library": (Step("npm", "build", "animation", tests=False), Step("pytest", "library/tests")),
    "worker": (Step("pytest", "worker/tests"),),
    "animation-composer": (Step("pytest", "skills/clipforge-animation-composer/tests"),),
    "motion-composer": (Step("pytest", "skills/clipforge-motion-composer/tests"),),
    "clip-producer": (Step("pytest", "skills/clipforge-clips-from-video/tests"),),
    "animation-benchmarks": (Step("pytest", "skills/clipforge-animation-benchmarks/tests/voice"),
                             Step("node", "skills/clipforge-animation-benchmarks/tests/render/helpers.test.mjs")),
    "core": (Step("dotnet", "backend/tests/ClipForge.Core.Tests/ClipForge.Core.Tests.csproj"),),
    "api": (Step("dotnet", "backend/tests/ClipForge.Api.Tests/ClipForge.Api.Tests.csproj"),),
    "animation": (Step("npm", "build", "animation", tests=False),
                  Step("node", "tests/**/*.test.ts", "animation"),
                  Step("npm", "lint:determinism", "animation", tests=False)),
    "animation-render": (Step("node", "test/unit/*.test.mjs", "animation/render"),),
    "frontend": (Step("node", "tests/**/*.test.ts", "frontend"),       # what its `npm test` runs
                 Step("npm", "build", "frontend", tests=False), Step("npm", "lint", "frontend", tests=False)),
    # RENDER_SUITES. The build comes first where the test reads animation/dist: it is not versioned. The golden
    # programs bundle the sources by themselves
    "animation-golden": (Step("script", "tests/golden/run.ts", "animation"),
                         Step("script", "tests/golden/tilted-text.ts", "animation", tests=False)),
    "animation-transitions": (Step("script", "tests/golden/transitions.ts", "animation"),),
    # tests=False: a focused run gives its files to the first step, and both steps would run them
    "animation-integration": (Step("node", "test/integration/run.mjs", "animation/render"),
                              Step("node", "test/integration/moved-layer/moved-layer.test.mjs", "animation/render", tests=False)),
    "animation-e2e": (Step("npm", "build", "animation", tests=False),
                      Step("dotnet", "backend/tests/ClipForge.Api.Tests/ClipForge.Api.Tests.csproj",
                           filter="FullyQualifiedName~EndToEnd", env=(("CLIPFORGE_ANIMATION_E2E", "1"),))),
}
# The suites whose every test renders with the real browser: the `render` mark of a whole suite. Only --full, or
# their name, runs them.
GPU_SUITES = {"animation-transitions", "animation-integration", "animation-e2e"}
RENDER_SUITES = {"animation-golden", *GPU_SUITES}
# What a change should make its author run by hand (--changed names them; it never runs them).
RENDER_SUITE_RULES: list[tuple[str, tuple[str, ...]]] = [
    (r"animation/render/", ("animation-integration", "animation-golden", "animation-transitions", "animation-e2e")),
    (r"animation/(?!render/|.*\.md$)", ("animation-golden", "animation-transitions", "animation-e2e")),
    (r"backend/src/ClipForge\.Api/Services/Animation/", ("animation-e2e",)),
    (r"backend/tests/ClipForge\.Api\.Tests/[^/]*EndToEnd", ("animation-e2e",)),
]


# --- how a suite is divided and how long it takes ---

@dataclass(frozen=True)
class Split:
    """How many parts of a suite may run at once (its slots), and what each slot after the first adds to the machine. The
    suite's row in job-resources.json is the measure of all the slots together, the first guess until this machine has
    measured that many. The suite is divided in more parts than slots (PIECES_PER_SLOT), and MachineRoom says how many run."""
    parts: int
    ram_mib: int
    cpu_percent: int
    render_mib: int = 0                         # one process that renders for real, when that is more than its slot
    ceiling_mib: int = 0                        # committed memory of one part; 0: one tree, with the ceiling of the run
    together: tuple[tuple[str, ...], ...] = ()  # files that share a preparation: always in the same part
    by_method: tuple[str, ...] = ()             # xUnit classes too long to be one unit (a class never leaves its thread)


SPLITS = {
    "animation-golden": Split(4, 300, 8),     # by itself: tests/golden/run.ts --jobs
    "vertical-ad": Split(3, 1250, 9, ceiling_mib=4096, together=(
        ("verticalad/tests/montagem/test_build_blocks.py", "verticalad/tests/montagem/test_build_plan.py"),)),
    # of 183 focused runs (25 and 26/12/2026) the heaviest render took 2,029 MiB, and 30 went over what they had reserved,
    # most of them requests never seen, which took their slot (1,000) as the first guess
    "api": Split(4, 700, 13, render_mib=2250, ceiling_mib=3072, by_method=("SequenceReviewTests",)),
    # test_sons.py stays one file: its two musics composed whole take most of the memory and never run side by side
    "audio": Split(3, 550, 8, ceiling_mib=4096),
    "pixelstudio": Split(3, 550, 8, ceiling_mib=4096),
    "scripts": Split(3, 100, 5, ceiling_mib=2048),
    "scene3d": Split(3, 400, 11, ceiling_mib=3072),
}

# Seconds of a whole suite in the quick level and in full (desktop, 24/12/2026), until this machine has its own.
SUITE_SECONDS = {
    "scripts": (85, 80), "scheduler": (65, 65), "vertical-ad": (230, 650), "scene3d": (65, 95), "audio": (80, 80), "pixelstudio": (155, 350),
    "library": (5, 8), "narration": (25, 25), "worker": (15, 15), "animation-composer": (10, 10), "motion-composer": (10, 10),
    "media": (5, 5), "carousel": (15, 15), "clip-producer": (5, 5), "animation-benchmarks": (5, 5), "core": (15, 15), "api": (70, 420), "animation": (40, 40),
    "animation-render": (5, 5), "frontend": (5, 5), "animation-golden": (390, 390), "animation-transitions": (35, 35),
    "animation-integration": (140, 140), "animation-e2e": (155, 155),
}


# --- what a change runs ---

SCHEDULER_FILTER = ["--filter", "FullyQualifiedName~MachineScheduler|FullyQualifiedName~JobMemoryTests"]
SCHEDULER_TESTS = ["test_scheduler.py", "test_machine_scheduler.py", "test_job_memory.py"]
# The tests of the studio that go through the sound: the times of the voice and the cut of a take, and ten minutes of picture and sound.
SOUND_USERS_STUDIO = ["test_comandos.py::test_medir_nova_versao", "test_comandos.py::test_cortar_um_bloco", "test_longo.py::test_dez_minutos_em_sincronia"]
# The files of audio/ that few tests of the suite reach: a change there runs those and the one that opens every name of the door. The rest is the
# base of all of it, or goes through the long music, and runs the whole suite. test_suite_map.py follows the imports and fails when a test is missing.
AUDIO_DOOR_TEST = "test_acervo_do_som.py::test_a_porta_abre_tudo_o_que_promete_e_so_isso"
_CLIMATES = ("acervo_do_som", "batida", "climas", "climas_cortes", "climas_proprios", "climas_reajuste")
AUDIO_TESTS: dict[str, list[str]] = {file: [f"test_{name}.py" for name in tests] + [AUDIO_DOOR_TEST] * ("acervo_do_som" not in tests) for file, tests in {
    "__init__": ("acervo_do_som",),
    "acervo/catalogo": ("catalogo", *_CLIMATES), "acervo/geradas": _CLIMATES, "comandos/climas": ("acervo_do_som", "climas", "climas_proprios"),
    "analisar/altura": ("altura",), "analisar/batida": ("catalogo", *_CLIMATES), "analisar/corte_na_fala": ("corte_na_fala",),
    "analisar/folga": ("folga",), "analisar/janelas": ("janelas",), "analisar/sincronia": ("sincronia",), "analisar/voz_de_fundo": ("voz_de_fundo",),
    "base/gravacao": ("folga", "sincronia"), "compor/efeitos_simples": ("efeitos_simples",),
    "editar/mistura_ffmpeg": ("folga",), "editar/virada": ("virada",),
}.items()}
# no other test imports these (three import test_climas.py): a change in one runs only itself
AUDIO_ALONE = sorted({test for tests in AUDIO_TESTS.values() for test in tests if "::" not in test} - {"test_climas.py"})
SCHEDULER_USERS_AD = ["test_build_incremental.py", "test_build_turns.py", "test_scene3d_mattes.py", "test_shared_cache.py", "test_render_flow.py"]

# The vertical ad by subject (verticalad/scripts/<subject>, verticalad/tests/<subject>): what a change there runs, the
# subject itself and every one whose scripts or tests import it. None = the whole suite: everything builds on `comum`,
# and build.py (`montagem`) is imported by all the others. scripts/tests/test_ad_subjects.py reads the imports and
# fails when one of them is not here. One step only: a subject two imports away is left to --full.
AD_SUBJECTS: dict[str, list[str] | None] = {
    "comum": None,
    "montagem": None,
    "legenda": ["legenda", "comum", "montagem", "recorte", "revisao"],
    "trilha": ["trilha"],
    "recorte": ["recorte", "legenda", "material", "montagem"],
    "material": ["material", "comum", "legenda", "montagem", "revisao"],
    "revisao": ["revisao", "comum", "legenda", "montagem", "recorte", "trilha"],
}
# The files of the build (`montagem`) that do not call the whole suite: they call the files of real builds, which go through all of
# it, and every test that imports the file, or a script or test that does. Measured on 27/12/2026, from 1,595 tests to 145-289:
# 55 to 72 s one after the other, and 94 s for ad_sound, in one process of 1.2 GiB; the whole suite took 111 s in parts of 4.6 GiB
# in all, or 233 s with the memory taken. ad_sound is here for that memory and because the sound does not call the tests of the
# picture. The other files gain too little and stay with the whole suite: range_preview took 85 s, and the rest would take more.
# Two of these files changed at once are the whole suite too (plan_changed).
# scripts/tests/test_ad_subjects.py reads the imports and fails when a test is not here. One step only, as above.
AD_REAL_BUILDS = ("build_blocks", "build_compose", "build_incremental", "build_plan", "build_range", "render_flow", "sample_ad", "scene3d_source")
AD_IN_PROCESS_BUILDS = ("build_turns", "edit_variants", "raw_4k60", "shared_cache", "synthetic_words")
# {file: the tests that build an ad and never look at what this file makes}. For the sound, the blocks of the picture (57 of the 181 s
# all its tests took, 28/12/2026) and the captions and the interface: they only copy the mix. The sound itself is checked by the whole ad of
# sample_ad, and by build_incremental, build_plan, build_range and determinism. The test of the table fails when one of these starts to look at it.
AD_ONLY_CARRY = {"ad_sound": ("build_blocks", "capgroups", "caption_face_strict", "overlay_color", "overlay_folder")}
AD_BUILD_FILES: dict[str, list[str]] = {name: [f"test_{test}.py" for test in (*AD_REAL_BUILDS, *tests) if test not in AD_ONLY_CARRY.get(name, ())] for name, tests in {
    "ad_sound": (*AD_IN_PROCESS_BUILDS, "broll_takes", "build_music_endings", "code_in_keys", "determinism", "music", "music_anchor",
                 "music_anchor_cases", "music_stems", "qc", "review_stems_music", "review_video", "safe_write", "voice_sync"),
    "build_stages": AD_IN_PROCESS_BUILDS,
    "compose_stage": (*AD_IN_PROCESS_BUILDS, "code_in_keys", "overlay_color", "overlay_folder"),
    "final_video": ("ad_color", "code_in_keys", "overlay_browser", "overlay_color", "quick_media"),
    "scene3d_source": (*AD_IN_PROCESS_BUILDS, "scene3d_mattes"),
    "site_source": (*AD_IN_PROCESS_BUILDS, "scene3d_mattes", "site_source"),
    "ui_frames": (*AD_IN_PROCESS_BUILDS, "ad_color", "code_in_keys", "overlay_browser", "overlay_color", "overlay_folder", "quick_media"),
}.items()}
AD_BUILD_FILE = re.compile(rf"verticalad/scripts/montagem/({'|'.join(AD_BUILD_FILES)})\.py$")
# {(file, script that imports it): the only functions there that use it}. The tests of the script that name none of them are not
# called: music.py and review.py do much more than mix, and their other tests (captions, colour, the musics made by code) never
# reach the sound of the build.
AD_USED_ONLY_IN = {("ad_sound", "music"): {"cmd_apply", "update_stems"}, ("ad_sound", "review"): {"music_of_delivery"}}
# Tests of `montagem` that no other file imports: a change in one of them, with the file it tests, runs only itself.
AD_BUILD_TESTS = ("ad_color", "build_incremental", "build_music_endings", "build_plan", "build_range", "build_turns", "code_in_keys",
                  "overlay_browser", "overlay_color", "overlay_folder", "scene3d_mattes", "scene3d_source", "site_source", "voice_sync")
# The api tests that read each fixture of the narrative production Skill, by the start of the file name.
SKILL_FIXTURES_API = {"script": "EnglishScriptServiceTests", "google-trends": "OpportunityServiceTests", "research-import": "ResearchDossierServiceTests",
                      "publication": "PublicationArchiveTests"}
# The Cenário 3D tests that go through the ad's own code (verticalad/scripts/montagem/for_scene3d.py), and the subjects it uses.
AD_USERS_SCENE3D = ["test_author.py", "test_boards.py", "test_checks.py", "test_edit.py", "test_feet.py", "test_fit.py",
                    "test_front.py", "test_lint.py", "test_moves.py", "test_person.py", "test_relight.py", "test_stance.py"]
AD_SUBJECTS_SCENE3D = ("comum", "montagem", "legenda", "recorte")
# What only build.py uses inside `montagem`. The room reads the plan of the person (layer_plan.py) and not the program that puts the ad
# together: only the pilot and the colour of the board open it. A new file of `montagem` that is not here runs them all.
AD_ASSEMBLER = ("ad_delivery", "ad_files", "ad_sound", "ad_timing", "base_stage", "build", "build_stages", "buildplan",
                "cached_blocks", "compose_stage", "final_video", "overlay_folder", "pagetext", "plate_filters", "range_preview",
                "scene3d_source", "scene_mask", "sfxfile", "site_source", "speed_ramp", "take_plates", "take_speech",
                "ui_frames", "words_stage")
AD_ASSEMBLER_USERS_SCENE3D = ["test_boards.py", "test_fit.py"]

# What the cut-out of the person loads from media/: PersonCutter.Files (SequencePerson.cs), without the worker's own.
PERSON_FILES = r"media/(__init__|checkout|keys|matte|media_cache|media_tools|safe_write|weights)\.py$"

# {example of the Core: tests of the screen that read the same one}
SCREEN_EXAMPLES = {"caption-contrast": ["captionContrast"], "color-curves": ["sequenceColor"], "gestures": ["gestures", "projectOperations"],
                   "sequence-stage": ["sequenceStage"], "source-framing": ["sequenceFraming"], "word-box": ["sequenceWordBox"]}
# The tests of the ad that open the documents the Core refuses or accepts.
AD_EXAMPLES = ["test_ad_color.py", "test_code_in_keys.py", "test_edit_shared_cases.py", "test_caption_face_checked.py", "test_caption_hide.py", "test_layers.py", "test_picture_takes.py", "test_redact.py"]

# formats/formats.json and its copies in code: a change there has to prove that they still agree, and nothing else.
# A module that starts to draw with the formats adds its own tests: the pixel art studio takes its canvas from here.
FORMAT_USERS = {"scripts": ["test_formats.py"], "pixelstudio": ["test_formato.py"], "animation-composer": ["test_composer.py"]}
FORMAT_PARITY = {**FORMAT_USERS, "core": ["--filter", "FullyQualifiedName~FrameFormat"],
                 "animation": ["tests/frame-formats.test.ts"], "frontend": ["tests/frameFormats.test.ts"]}

# The test runner by part (scripts/testrunner): the test files that a change there runs, the ones of the part itself and of
# every part, program or test that imports it, besides RUNNER_ALWAYS. None = the whole suite: every part uses `common`, and
# the files of `execution` and of `suite_run` take longer one after the other (91 and 76 s) than the whole suite in parts (69 s,
# 27/12/2026). So do those of half the pairs of parts, so a change in two of them is the whole suite too (plan_changed). Not with
# the memory taken: the parts go one at a time then, and the whole suite took 232 s against 143 s of the files of `suite_run`.
# scripts/tests/test_testrunner_parts.py reads the imports and fails when one of them is not here. One step only, as in the
# ad: a part two imports away is left to --full.
RUNNER_PARTS: dict[str, list[str] | None] = {
    "common": None,
    "process_tree": ["runner_execution", "suite_parts", "dev_server"],
    "execution": None,
    "changes": ["runner_changes", "runner_kept_results", "runner_rounds", "suite_map", "commit_checkout"],
    "commands": ["runner_commands", "runner_outputs", "runner_rendering", "runner_reserves", "runner_rounds", "runner_suite_run",
                 "runner_timing", "suite_map", "suite_parts"],
    "rendering": ["runner_rendering", "runner_reporting", "runner_reserves", "runner_rounds", "runner_timing", "suite_map", "time_limit"],
    "builds": ["runner_builds", "runner_outputs", "runner_reserves", "runner_rounds", "runner_suite_run", "runner_timing", "suite_parts"],
    "timing": ["runner_timing", "runner_reserves", "runner_rounds", "runner_suite_run", "suite_parts"],
    "lanes": ["runner_lanes", "runner_outputs", "runner_reserves", "runner_rounds", "deliveries", "full_alone"],
    "reserves": ["runner_reserves", "runner_rendering", "runner_rooms", "runner_rounds", "runner_timing", "suite_parts"],
    "rooms": ["runner_rooms", "runner_rounds", "suite_parts"],
    "machine_turns": ["runner_machine_turns", "runner_rooms", "runner_rounds"],
    "outputs": ["runner_outputs", "runner_kept_results", "runner_rounds", "runner_suite_run", "suite_map"],
    "kept_results": ["runner_kept_results", "runner_outputs", "runner_rounds", "deliveries", "run_log"],
    "reporting": ["runner_reporting", "runner_rounds", "runner_suite_run"],
    "new_tests": ["runner_rounds", "runner_suite_run", "run_log", "time_limit"],
    "suite_run": None,
    "copies": ["commit_checkout", "deliveries"],
    "rounds": ["runner_rounds", "deliveries", "full_alone", "run_log"],
}
RUNNER_PART = re.compile(r"scripts/testrunner/\w+\.py$")
# The entry program, which imports the parts, how they are divided, and the checker of the anchors that their comments cite.
RUNNER_ALWAYS = ["test_run_tests.py", "test_testrunner_parts.py", "test_check_skills.py::test_repository_follows_the_standard"]
RUNNER_TESTS = sorted({name for tests in RUNNER_PARTS.values() for name in tests or () if name.startswith("runner_")} | {"runner_common"})

# Folders of the API that few others use, and the tests a change there can break, by class or by name: the ones that name a type of the folder, or of a file that uses
# it (test_api_folders.py counts them again and fails when one is missing),
# besides the list of the jobs, where the folder says the project of its own, and what its routes say of an empty body. Any other folder runs the whole suite, and --full runs it for all of them.
# What holds for every folder goes with all of them, and only that: how the queue runs a kind, and the tests of the readers themselves (RouteRecord, ModuleBoundary), which no
# folder can break, run with the whole suite.
API_ALWAYS = ("ClipForgeServicesTests", "The_routes_and_the_shape_of_what_they_take", "Every_kind_that_somebody_schedules", "Each_kind_keeps_its_lane",
              "AudioBoundaryTests", "BaseBoundaryTests", "ColorBoundaryTests", "ApiPipelineTests")
# Who reads Fixtures/api-routes.txt, the record of the routes (test_suite_map.py counts them).
API_ROUTES_READERS = ("RouteRecordTests", "RouteListTests", "ApiPipelineTests", "ApiEmptyBodyTests")
API_FOLDERS = {
    "Narration": ("NarrationServiceTests", "NarrationWorkerGpuTests", "MachineSchedulerProtocolTests", "MachineSchedulerHeavyWorkGateTests", "MachineSchedulerJobQueueTests", "TimelineServiceTests",
                  "AnimationAssetTests", "AnimationAudioEndToEndTests", "AnimationAudioMixerTests", "AnimationEndToEndTests", "AnimationExchangeTests", "AnimationLintEndToEndTests",
                  "AnimationNarrationSourceTests", "AnimationProjectFormatTests", "AnimationTrackSourceTests", "HeavyMeasureLockTests", "SequenceGraphicsEndToEndTests", "JobListTests",
                  "ApiEmptyBodyTests.The_narration"),
    "Motion": ("MotionRenderingTests", "MotionStoreTests", "JobListTests", "ApiEmptyBodyTests.The_carousel"),
    "Library": ("LibraryEndpointTests",),
    "Opportunities": ("OpportunityServiceTests", "ApiEmptyBodyTests.The_opportunities"),
    "Radar": ("RadarStoreTests", "DownloadBatchServiceTests", "ApiEmptyBodyTests.The_radar"),
    # the tests of these two are among the others of SequenceReviewTests, a class of 28 files
    "Sources": ("AFileOfTheUserBecomesOneProject", "AReleaseNeverDeletesAFile", "AReleasedOriginalStillRenders", "ACopyOfTheSourceThatWasGivenUp", "TheRetentionMigrationOnlyAdds",
                "TheMontageAndTheReviewSayWhichColour", "OnlyChosenColoursAreMeasured", "ApiEmptyBodyTests.The_source_of_a_project"),
    "Timeline": ("TimelineServiceTests", "NarrativeRendererTests", "NarrativeParityTests", "PublicationArchiveTests", "JobListTests", "ApiEmptyBodyTests.The_timeline"),
    "Publication": ("PublicationArchiveTests", "AccountVariant", "StreamHashParser", "SequencePiecesStoreTests", "AStretchThatFailsEndsTheJob", "AnInterruptedExportDoesOnly",
                    "CancellingOrRunningOutOfDisk", "EveryFrameAndEverySampleOfThePieces", "TheColorsOfAFullRangeOriginal", "TheCoverOfAHorizontalVariant", "ApiEmptyBodyTests.The_publication"),
}

# (path pattern, {suite: None for the whole suite, or the focused args of a contract's other side}).
# Every matching rule applies.
CHANGE_RULES: list[tuple[str, dict[str, list[str] | None]]] = [
    (r"\.claude/settings\.json$", {"scripts": ["test_no_long_sleep.py"]}),
    (r"backend/src/ClipForge\.Core/", {"core": None, "api": None}),
    (rf"backend/src/ClipForge\.Api/(?!Services/({'|'.join(API_FOLDERS)})/)", {"api": None}),
    *((rf"backend/src/ClipForge\.Api/Services/{folder}/", {"api": ["--filter", "|".join(f"FullyQualifiedName~{name}" for name in (*tests, *API_ALWAYS))]})
      for folder, tests in API_FOLDERS.items()),
    # the composer keeps the same origins of a source, list of asset types and pause limit as the API
    (r"backend/src/ClipForge\.Core/Animation/AnimationComposition\.cs$", {"animation-composer": ["test_narrative_file.py"]}),
    (r"backend/src/ClipForge\.Api/Services/Animation/AnimationAssetStore\.cs$", {"animation-composer": ["test_composer.py"]}),
    (r"backend/src/ClipForge\.Api/Services/Scriptwriting/EnglishScriptValidation\.cs$", {"animation-composer": ["test_narrative_file.py"]}),
    (r"backend/tests/ClipForge\.Core\.Tests/", {"core": None}),
    (r"backend/tests/Shared/", {"core": None, "api": None}),
    (r"backend/tests/ClipForge\.Api\.Tests/(?!Fixtures/api-routes\.txt$)", {"api": None}),
    # it changes with every word of a route, and only these read it; the reference cites the addresses of it
    (r"backend/tests/ClipForge\.Api\.Tests/Fixtures/api-routes\.txt$",
     {"api": ["--filter", "|".join(f"FullyQualifiedName~{name}" for name in API_ROUTES_READERS)], "scripts": ["test_docs_index.py"]}),
    (r"(ClipForge\.slnx|Directory\.[^/]*\.props)$", {"core": None, "api": None}),
    (r"frontend/", {"frontend": None}),
    (r"animation/render/", {"animation-render": None}),
    (r"animation/(?!render/)", {"animation": None}),
    # the screen plays the engine's own sources (@clipforge/animation) and the renderer lints with them
    (r"animation/src/", {"frontend": None, "animation-render": None}),
    (r"animation/fixtures/render-input/", {"animation-render": None}),
    (r"animation/fixtures/", {"core": ["--filter", "FullyQualifiedName~Animation"]}),
    (r"scene3d/", {"scene3d": None}),
    (rf"audio/(?!narracao/|.*\.md$|({'|'.join(AUDIO_TESTS)})\.py$|tests/({'|'.join(AUDIO_ALONE)})$)", {"audio": None}),
    *((rf"audio/{file}\.py$", {"audio": tests}) for file, tests in AUDIO_TESTS.items()),
    *((rf"audio/tests/{test}$", {"audio": [test]}) for test in AUDIO_ALONE),
    # the voice benchmark imports the narration from here
    (r"audio/narracao/(?!.*\.md$)", {"narration": None, "animation-benchmarks": None}),
    # the door only says where each name is: one test opens them all, and another finds a name that somebody uses and it does not have. Who takes a name
    # runs when the file it comes from changes. The narration opens this file too, in an environment without numpy
    (r"audio/__init__\.py$", {"scripts": ["test_suite_map.py"], "narration": ["test_porta.py"]}),
    # who uses the sound: the voice commands of the studio and the picture kept in step with it; the sounds and the music of the HD; the
    # list of sounds; the ad that makes one by its name. Not their whole suites: they draw, and the sound does not change a picture
    (r"audio/(base/(erros|ffmpeg|fita|medida|sinal|wav)|analisar/(fala|volume)|editar/(corte|mistura))\.py$", {"pixelstudio": SOUND_USERS_STUDIO}),
    (r"audio/((oficina|base/(medida|sinal|wav)|compor/(?!climas|efeitos_simples).*|editar/pista)\.py|acervo/(__init__|sons/hd|musicas/hd_por_dentro)\.py)$", {"pixelstudio": ["test_hd_por_dentro.py"]}),
    (r"audio/((__main__|comandos/acervo)\.py|acervo/(?!sons/listas/|catalogo|geradas))", {"library": None}),
    (r"audio/(__main__|comandos/sons)\.py$", {"vertical-ad": ["test_sfx_file.py"]}),
    # what the ad, the carousel, the composer and the room take from the door. test_suite_map.py reads who uses each name, follows what its file
    # imports, and fails when one is not called here
    (r"audio/base/(erros|ffmpeg|medida|sinal)\.py$", {"vertical-ad": ["trilha", "test_sync.py", "test_sample_ad.py"], "motion-composer": None}),
    (r"audio/(base/(erros|ffmpeg|sinal)|tratar/(__init__|robo|voz))\.py$", {"scene3d": ["test_pieces.py"]}),
    (r"audio/(base/gravacao|analisar/(nivel|volume)|tratar/(__init__|robo|voz)|compor/efeitos_simples|editar/mistura_ffmpeg)\.py$",
     {"vertical-ad": [*AD_BUILD_FILES["ad_sound"], "test_sfx_file.py"]}),
    (r"audio/(base/(gravacao|processo)|analisar/(nivel|fala|voz_de_fundo|altura|corte_na_fala))\.py$",
     {"vertical-ad": ["material", "test_caption_drop_background.py", "test_capgroups.py", "test_review.py", "test_voice_background.py"]}),
    (r"audio/(base/processo|analisar/(batida|volume)|acervo/(catalogo|geradas)|compor/climas|comandos/climas|editar/mistura_ffmpeg)\.py$",
     {"vertical-ad": ["trilha", "test_build_music_endings.py"]}),
    (r"audio/(analisar/sincronia|base/(gravacao|processo))\.py$", {"vertical-ad": ["test_sync.py"]}),
    (r"audio/editar/mistura_ffmpeg\.py$", {"vertical-ad": ["test_edit_shared_cases.py"]}),
    (r"audio/comandos/climas\.py$", {"scripts": ["test_script_help.py"]}),
    (r"audio/analisar/folga\.py$", {"vertical-ad": ["test_edit_defaults.py", "test_qc.py", "test_review.py"]}),
    (r"audio/(base/processo|analisar/(batida|volume)|compor/climas|editar/virada)\.py$", {"motion-composer": None}),
    (r"audio/analisar/janelas\.py$", {"animation-composer": None}),
    (r"pixelstudio/(?!historias/|.*\.md$)", {"pixelstudio": None}),
    # the approved stories use the studio and nothing uses them
    (r"pixelstudio/historias/", {"pixelstudio": ["test_historias.py"]}),
    (r"library/(?!.*\.md$)", {"library": None}),
    # the catalogues the library reads: a change in their shape breaks its exporter
    (r"scene3d/(library/(library\.json|catalog\.py)|validate/registry\.py|rooms/.*\.json)$", {"library": None}),
    (r"pixelstudio/(estudio|comandos/(acervo|imagens)|acervo/.*)\.py$", {"library": None}),
    (r"animation/scripts/(preview\.ts|lib/preview-.*)$", {"library": None}),
    # a brand has copies in the animation, the ad and the carousel; library/brand_copies.py compares them
    (r"animation/src/brand/.*\.ts$", {"library": None, "motion-composer": None}),
    (r"skills/clipforge-(motion-composer)/scripts/motion_base\.py$", {"library": None}),
    (r"(skills/clipforge-vertical-ad/brands/[^/]+/brand\.json|library/brand_copies\.py)$", {"motion-composer": None}),
    (r"(verticalad/caption-looks\.json|skills/clipforge-vertical-ad/(brands/[^/]+/brand\.json|references/scenes\.md))$", {"library": None}),
    (r"backend/src/ClipForge\.Api/(appsettings\.json|Services/NarrationVoices/NarrationEngines\.cs)$", {"library": None}),
    (r"formats/formats\.json$", FORMAT_PARITY),
    # who draws or checks with the areas of the screen loads the package, which reads the formats when it opens
    (r"formats/(?!zones\.py$).*\.py$", {**FORMAT_USERS, "vertical-ad": ["test_zones.py"], "scene3d": ["test_lint.py"]}),
    # the areas of the screen that each app covers: under the captions, the preview and the review of the ad, the room and the caption of the animation
    (r"formats/zones\.py$", {"scripts": ["test_zones.py", "test_ad_subjects.py"], "vertical-ad": None, "scene3d": AD_USERS_SCENE3D,
                             "animation": ["tests/captions.test.ts"]}),
    (r"media/(?!.*\.md$)", {"media": None}),
    # the tools for video, the cut-out of the person, the face, safe writing and cache, under all the ad: who uses them runs as when they were in verticalad/scripts/comum. The cut-out
    # (PERSON_FILES) and what the API copies are further down. test_suite_map.py reads who imports media/ and fails when a suite is missing
    (r"media/(?!tests/|face_net\.py$|.*\.md$)", {"vertical-ad": None, "scene3d": AD_USERS_SCENE3D, "library": None,
                                   "scripts": ["test_ad_subjects.py", "test_suite_map.py"]}),
    # the browser of the machine: who opens it, the tests that ask if there is one, and the example of the API, which reads the list
    (r"media/browser.*$", {"carousel": None}),
    (r"media/(__init__\.py|browser\.py|browsers\.json)$", {"motion-composer": None}),
    (r"media/(browser\.cjs|browsers\.json)$", {"api": ["--filter", "FullyQualifiedName~MotionRendering"]}),
    (r"(media/browser.*|carousel/[^/]*\.cjs)$", {"scripts": ["test_browser_choice.py"]}),
    # the painter of the carousel: the API draws the video with it, and the screen draws the preview and reads the types of the document
    (r"carousel/(?!.*\.md$)", {"carousel": None}),
    (r"carousel/(?!tests/|.*\.md$)", {"api": ["--filter", "FullyQualifiedName~Motion"]}),
    (r"carousel/canvas\.(mjs|d\.mts)$", {"frontend": None}),
    (r"worker/", {"worker": None}),
    # the real errors of yt-dlp, which Python and C# must read the same way
    (r"worker/(tests/fixtures/ytdlp-errors\.json|youtube/)", {"api": ["--filter", "FullyQualifiedName~YtDlp"]}),
    (r"scheduler/(?!.*\.md$)", {"scheduler": None}),
    # what imports the queue and the locks: a break there shows where they are used, not only in their own tests
    (r"scheduler/[^/]*\.(py|json)$", {"scripts": None, "animation-benchmarks": None, "vertical-ad": SCHEDULER_USERS_AD, "scene3d": ["test_render.py"]}),
    # the renderer, the template, the fixtures and the brand kits (which the Skill holds) serve every subject
    (rf"(verticalad/(?!(scripts|tests)/({'|'.join(AD_SUBJECTS)})/|covers/)|skills/clipforge-vertical-ad/)(?!.*\.md$)",
     {"vertical-ad": None}),
    *((rf"(?!{AD_BUILD_FILE.pattern}|verticalad/tests/montagem/test_({'|'.join(AD_BUILD_TESTS)})\.py$)verticalad/(scripts|tests)/{subject}/",
       {"vertical-ad": runs}) for subject, runs in AD_SUBJECTS.items()),
    *((rf"verticalad/scripts/montagem/{name}\.py$", {"vertical-ad": tests}) for name, tests in AD_BUILD_FILES.items()),
    *((rf"verticalad/tests/montagem/test_{name}\.py$", {"vertical-ad": [f"test_{name}.py"]}) for name in AD_BUILD_TESTS),
    (r"verticalad/covers/", {"vertical-ad": ["recorte"]}),
    # who imports the ad from outside
    (rf"verticalad/scripts/(?!montagem/({'|'.join(AD_ASSEMBLER)})\.py$)({'|'.join(AD_SUBJECTS_SCENE3D)})/", {"scene3d": AD_USERS_SCENE3D}),
    (rf"verticalad/scripts/montagem/({'|'.join(AD_ASSEMBLER)})\.py$", {"scene3d": AD_ASSEMBLER_USERS_SCENE3D}),
    (r"skills/clipforge-(animation-composer)/(?!.*\.md$)", {"animation-composer": None}),
    (r"skills/clipforge-(motion-composer)/(?!.*\.md$)", {"motion-composer": None}),
    (r"skills/clipforge-(clips-from-video)/(?!references/|.*\.md$)", {"clip-producer": None}),
    (r"skills/clipforge-animation-benchmarks/(?!.*\.md$)", {"animation-benchmarks": None}),
    (r"skills/clipforge-(clips-from-video)/references/fixtures/", {"core": None}),
    *((rf"skills/clipforge-narrative-production/fixtures/{name}[.-]", {"api": ["--filter", f"FullyQualifiedName~{tests}"]})
      for name, tests in SKILL_FIXTURES_API.items()),
    (r"skills/clipforge-vertical-ad/brands/", {"scene3d": ["test_registry.py"]}),
    # the texts that name the studio's files
    (r"(pixelstudio/.*\.md|skills/clipforge-story-animation/.*)$", {"pixelstudio": ["test_organizacao.py"]}),
    (r"(audio/.*\.md|pixelstudio/.*\.md|skills/clipforge-story-animation/.*\.md)$", {"audio": ["test_acervo_do_som.py"]}),
    # contracts shared by Python and C#: both sides, even in the quick level
    (r"scheduler/((scheduler|jobqueue|job_memory)\.py|job-resources\.json|tests/fixtures/)",
     {"api": SCHEDULER_FILTER}),
    (r"backend/(src/ClipForge\.Api/Services/Scheduling/|tests/ClipForge\.Api\.Tests/((Machine)?Scheduler|JobMemory))",
     {"scheduler": SCHEDULER_TESTS}),
    (r"verticalad/(scripts/comum/(adlib|ad_grade|ad_limits|capstyle|field_check)\.py|tests/fixtures/(edit-v2|captions|overlay)/)",
     {"core": ["--filter", "FullyQualifiedName~VerticalAdEdit"]}),
    (r"verticalad/tests/fixtures/music-anchor/", {"core": ["--filter", "FullyQualifiedName~VerticalAdDropAnchor"]}),
    (r"backend/src/ClipForge\.Core/.*VerticalAd", {"vertical-ad": ["test_edit_v2.py", "test_edit_shared_cases.py"]}),
    # the colour of the ad is the one of the Core, through a small program
    (r"backend/tools/ClipForge\.Color/", {"core": ["--filter", "FullyQualifiedName~ColorProgram"], "vertical-ad": ["test_ad_color.py"]}),
    (r"backend/src/ClipForge\.Core/Color/", {"vertical-ad": ["test_ad_color.py"]}),
    # the same filters of FFmpeg in C# and in Python, with one example
    (r"backend/(src/ClipForge\.Api/Services/Editing/Color/GradeGraph\.cs|tests/ClipForge\.Api\.Tests/Fixtures/color-filter\.json)$", {"vertical-ad": ["test_ad_color.py"]}),
    *((rf"backend/tests/ClipForge\.Core\.Tests/Fixtures/{example}\.json$", {"frontend": [f"tests/{test}.test.ts" for test in tests]}) for example, tests in SCREEN_EXAMPLES.items()),
    (r"backend/tests/ClipForge\.Core\.Tests/Fixtures/sequence-stage\.json$", {"api": ["--filter", "FullyQualifiedName~SequenceStageLayoutTests"]}),
    # the list of files of the cut-out of the person, which a test in Python compares with what person.py imports
    (r"backend/src/ClipForge\.Api/(Services/Editing/Color/SequencePerson\.cs|ClipForge\.Api\.csproj)$", {"worker": ["test_person_matting.py"]}),
    (PERSON_FILES, {"worker": ["test_person_matting.py"]}),      # one more import there needs a place in the list
    (r"media/face_net\.py$", {"worker": None, "scripts": ["test_ad_subjects.py", "test_suite_map.py"]}),                   # worker/reframing/shots.py
    (r"backend/src/ClipForge\.Core/Animation/AnimationLint\.cs$", {"animation": ["tests/f5-close.test.ts", "tests/lint-pattern.test.ts"]}),
    # who reads or imports a file of another module (scripts/tests/test_map_reads.py finds them)
    (r"backend/tests/ClipForge\.Core\.Tests/Fixtures/vertical-ad/", {"vertical-ad": AD_EXAMPLES}),
    (r"verticalad/scripts/legenda/capcontrast\.py$", {"core": ["--filter", "FullyQualifiedName~CaptionContrast"]}),
    (r"animation/fixtures/curves/", {"pixelstudio": ["test_movimento.py"]}),
    (r"scripts/tests/ffmpeg-versions\.json$", {"api": ["--filter", "FullyQualifiedName~YtDlpHealth"], "scripts": ["test_ffmpeg_version.py"]}),
    (r"animation/fixtures/transcripts/", {"api": ["--filter", "FullyQualifiedName~AnimationNarrationSource"]}),
    (r"animation/src/brand/logos\.data\.ts$", {"pixelstudio": ["test_cygana.py::test_a_forma_guardada_e_a_oficial"]}),
    (r"animation/src/lint/motion\.ts$", {"scene3d": ["test_flash.py"]}),
    (r"animation/examples/assets/placeholder-check\.json$", {"frontend": ["tests/playerAssets.test.ts"]}),
    # the sentences of the screen for each reason of the server
    (r"backend/(src/ClipForge\.Core/Editing/EditRefusal\.cs|tests/Shared/edit-refusals\.json)$", {"frontend": ["tests/sequenceColorWords.test.ts"]}),
    # its tests draw with the fonts and a logo of two brands
    (r"skills/clipforge-vertical-ad/brands/(shiva-labs/(fonts/|logo-vertical-red\.svg$)|irisac/fonts/)", {"carousel": None}),
    (r"scene3d/(fixtures/library/library\.json|pilots/pixel-escritorio/|library/catalog\.py)", {"vertical-ad": ["test_scene3d_source.py"]}),
    # what the ad takes from the door of the room, and every file that opens with it (test_ad_subjects.py opens the door and looks)
    (r"scene3d/((__init__|for_ad)|(validate|lint)/(__init__|\w+)|library/(__init__|catalog|credits|imagesize))\.py$", {"vertical-ad": ["test_scene3d_source.py", "test_scene_move.py"]}),
    (r"scene3d/(for_ad\.py|person/adlink\.py|tests/.*\.py)$", {"scripts": ["test_ad_subjects.py"]}),
    (r"backend/src/ClipForge\.Api/appsettings\.json$", {"scripts": ["test_ffmpeg_version.py"]}),
    # what the library asks the ad to draw with, and its stamp reads
    (r"verticalad/scripts/revisao/library_(page\.py|samples\.js)$", {"library": None}),
    # the ad asks for the card of a sound by the command of the library
    (r"library/(__main__|index|paths|contract|exporters/(__init__|audio))\.py$", {"vertical-ad": ["test_sfx_file.py"]}),
    (r"scheduler/scheduler\.py$", {"audio": ["test_sons.py::test_musica_longa_pede_a_vez_e_cancelada_nao_deixa_nada"]}),
    (r"media/(__init__|face|media_tools)\.py$", {"worker": ["test_reframing_follow.py"]}),
    # a test that starts to read another module needs a rule here
    (r"(?!scripts/).*\btests?/.*\.(py|cs|tsx?|mjs)$", {"scripts": ["test_map_reads.py"]}),
    # it looks for the classes that the rules above name, and for the marks of the tests end to end
    (r"backend/tests/.*\.cs$", {"scripts": ["test_suite_map.py"]}),
    # what the API copies beside its DLL (ClipForge.Api.csproj) and runs
    (r"(worker/reframing/detect|media/(__init__|face|media_tools))\.py$",
     {"api": ["--filter", "FullyQualifiedName~SequenceReframing"]}),
    *((rf"scripts/testrunner/{part}\.py$", {"scripts": tests and [*(f"test_{name}.py" for name in tests), *RUNNER_ALWAYS]})
      for part, tests in RUNNER_PARTS.items()),
    *((rf"scripts/tests/test_{name}\.py$", {"scripts": [f"test_{name}.py", "test_map_reads.py"]}) for name in RUNNER_TESTS),
    # scheduler.py --measure-turn runs its command as the tests run theirs
    (r"scripts/testrunner/(common|execution|process_tree)\.py$", {"scheduler": ["test_measure_turn.py"]}),
    # the Skill checker reads these
    (rf"((\.(claude|agents)/)?skills/|canais/|scripts/(?!testrunner/({'|'.join(RUNNER_PARTS)})\.py$|tests/test_({'|'.join(RUNNER_TESTS)})\.py$)|verticalad/|scheduler/|AGENTS\.md$|docs/(index|modulos)\.html$|pytest\.ini$|conftest\.py$)", {"scripts": None}),
]
# What nothing tests, on purpose: texts for people, data and folders Git only keeps. Every other versioned file has a
# rule above (test_suite_map.py reads the list from Git), so a new folder never passes in silence.
# the packages of the exchange are what the user exported from the screen: the tests of it have their own, in animation/fixtures
NO_SUITE = re.compile(r"(README\.md|docs/(?!(index|modulos)\.html$).*|(carousel|library)/.*\.md|radar/.*|pacotes/.*|data/.*|voices/.*"
                      r"|(.*/)?\.gitignore|\.gitattributes|dotnet-tools\.json"
                      r"|clipforge-animation-package_[^/]+_rev\d+_[^/]+\.json)$")


# Any code may start to use another module (scripts/boundaries.json). Apart from CHANGE_RULES: a rule there says that the
# file has tests, and this one would say it of a new folder that has none. The links of a test are not looked at.
LINKS = re.compile(r"(?!(?:.*/)?tests?/).*\.(py|tsx?|mjs|cjs|js|cs|csproj)$|scripts/boundaries\.json$")
LINK_TESTS: dict[str, list[str]] = {"scripts": ["test_boundaries.py"]}
# What scripts/skills_catalog.py reads to know what the system does: the record of the routes, the screens, the npm commands
# and any file that may be a program. Whoever creates a function finds out there that no Skill teaches it, and not the next
# person who changes a text. The routes come from the record, never from the C# code: RouteRecordTests.cs asks for it first.
# test_suite_map.py keeps this line equal to what the catalogue reads.
TAUGHT = re.compile(r"(?!(?:animation|frontend)/src/|(?:.*/)?(?:tests?|fixtures|examples|_arquivadas)/).*\.(py|ts|mjs|cjs|js|ps1)$"
                    r"|backend/tests/ClipForge\.Api\.Tests/Fixtures/api-routes\.txt$|frontend/src/shared/navigation\.ts$|animation/package\.json$")
TAUGHT_TESTS: dict[str, list[str]] = {"scripts": ["test_check_skills.py::test_repository_follows_the_standard"]}

# The tests that a folder of the API calls (API_FOLDERS) are counted again when either side changes: a new use makes the list old.
API_USES = re.compile(r"backend/(?:src/ClipForge\.Api|tests/ClipForge\.Api\.Tests)/.*\.cs$")
API_USES_TESTS: dict[str, list[str]] = {"scripts": ["test_api_folders.py"]}


def plan_changed(files: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    """({suite: focused args, [] = the whole suite}, files no rule covers)."""
    wanted: dict[str, list[list[str] | None]] = {}
    unmapped = []
    for name in files:
        path = name.replace("\\", "/")
        matched = False
        for pattern, suites in CHANGE_RULES:
            if re.match(pattern, path):
                matched = True
                for suite, args in suites.items():
                    wanted.setdefault(suite, []).append(args)
        if not matched:
            unmapped.append(path)
    for asks, tests_of in ((LINKS, LINK_TESTS), (TAUGHT, TAUGHT_TESTS), (API_USES, API_USES_TESTS)):
        if any(asks.match(name.replace("\\", "/")) for name in files):
            for suite, tests in tests_of.items():
                wanted.setdefault(suite, []).append(tests)
    for one, suite in ((RUNNER_PART, "scripts"), (AD_BUILD_FILE, "vertical-ad")):
        if len({name for name in files if one.match(name.replace("\\", "/"))}) > 1:
            wanted[suite].append(None)
    plan = {}
    for suite in SUITES:                        # the order of SUITES
        if suite not in wanted:
            continue
        focused = wanted[suite]
        if any(args is None for args in focused):
            plan[suite] = []
        elif focused[0][0] == "--filter":       # several contract filters of one dotnet project
            expressions = dict.fromkeys(args[1] for args in focused)
            plan[suite] = ["--filter", "|".join(expressions)]
        else:
            plan[suite] = list(dict.fromkeys(a for args in focused for a in args))
    return plan, unmapped


def render_suites_of(files: list[str]) -> list[str]:
    """The RENDER_SUITES the changed files reach, in the order of SUITES."""
    touched = {suite for name in files for pattern, suites in RENDER_SUITE_RULES
               if re.match(pattern, name.replace("\\", "/")) for suite in suites}
    return [suite for suite in SUITES if suite in touched]
