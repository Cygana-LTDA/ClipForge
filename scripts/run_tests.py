"""Test runner that keeps this computer usable (docs/index.html#fila-recursos, «Suítes de teste»).

usage (from anywhere; the standard library is enough, any Python can start it):
  python scripts/run_tests.py SUITE [SUITE ...]        the whole suite(s), one at a time
  python scripts/run_tests.py SUITE -- ARGS...         focused: paths, -k, --filter... for that suite (one, or
                                                       the .NET ones together: api core -- --filter X)
  python scripts/run_tests.py --changed [PATH ...]     quick: the suites of what changed (files, or folders
                                                       with changes inside), without the render tests
                                                       (every agent's default)
  python scripts/run_tests.py --full                   every suite, render tests too (whoever
                                                       coordinates, once, before integrating)
  python scripts/run_tests.py --list                   suites and what each one runs
  python scripts/run_tests.py --commit REF ...         any of the above on a temporary copy of a commit, deleted
                                                       at the end: does it work without what is not committed?
  python scripts/run_tests.py --changed --alone PATH ... the same on a copy of HEAD plus only these paths: another
                                                       agent's unfinished file cannot fail it
  ... --alone PATH --take docs/index.html REGEX        of a file others edit too, only your hunks: --take,
                                                       --take-lines, --pick and --patch, as in commit_paths.py
  python scripts/run_tests.py --status                 who is testing now and who waits
  python scripts/run_tests.py --measure SUITE          per-test times, peak RAM and processes
                                                       (every suite in a row: measure_suites.py)
  --no-reuse                                           run again what already passed with this same tree

What it guarantees (the agents used to make the computer unusable by testing together):
- three lanes on the machine, shared by every worktree, that let one run in at a time (section «lanes»): the
  light one takes a focused run of seconds that is known to be small and runs beside anything; the quick one
  what renders nothing for real and is expected to end within QUICK_LANE_S; the general one the rest. Each lane is
  a queue with an OS lock, released by the system when its runner dies. Inside a lane the shorter runs pass ahead of
  the longer ones, at most jobqueue.MAX_SHORT_BYPASS in a row. A run that waits long for the machine, takes longer than
  its lane is for or, in the general one, got its place in the machine lets the next one in, one at a time (lane_for_who_waits);
- a place in the machine scheduler (kind `test-suite`, long priority), so a run and a render never
  fight for RAM, and the lanes only run together when they fit; the lane comes first, the machine second;
- priority below normal for the whole process tree;
- the tree runs inside a Windows Job Object with a RAM ceiling (--ram-mib, $CLIPFORGE_TEST_RAM_MIB,
  default DEFAULT_RAM_MIB, 0 = no ceiling). The ceiling is committed memory of all processes: an
  allocation above it fails inside the tests, and the runner says so;
- no Docker: on Windows it spends RAM on a virtual machine, gives no reliable access to the AMD GPU, and
  the tests check Windows paths;
- nothing outlives the run: Ctrl+C, the end of a step or the death of the runner kill the whole tree
  (kill-on-job-close), including build servers, browsers and FFmpeg left behind by a test.

Two levels of validation. --changed looks at `git status` (plus `git diff REF...HEAD` with --base,
or the branch against main when nothing is uncommitted; or the PATHs given) and runs the suites of
those files (CHANGE_RULES), with both sides of a shared contract, leaving out the tests marked
`render` (pytest) or [Trait("Category", "Render")] (xUnit): the files that start FFmpeg, a browser or
Blender for real and take more than 10 s on their own (pytest.ini). It ends saying how many it left out and which suites did not run.
A file no rule knows ends the run with code NO_RULE, unless NO_SUITE says that nothing tests it. A focused
run where no test ran fails too, in every tool: `dotnet test` and node alone would call it a pass. A short name of a file
(`captions`) is found (short_names); one that finds none, or more than one, is refused before the queue.

The suites of RENDER_SUITES (golden frames, transitions, renderer integration, animation end to end) drive a real
browser: only --full or their own name runs them, never --changed, which says so. They run after the others. Those of
GPU_SUITES take the whole machine and the heavy-measure lock in a turn of their own (heavy_place); the golden frames
are drawn by software and take one CPU slot, like any other suite.

A new test over its time limit fails the run with code TOO_SLOW, once it was measured again by itself (time_limit.py,
docs/index.html#tempo-dos-testes-novos). The tests there were on 24/12/2026 have no limit.

A suite that passed is not run again while nothing it could see changed (section «reuse»): the runner says that it
reused the result, when it ran and how to run it again (--no-reuse). Failures, interrupted runs, runs whose tree
changed meanwhile and RENDER_SUITES are never reused.

Python: $CLIPFORGE_TEST_PYTHON, else the .venv of this checkout, else the .venv of the main checkout
(a worktree has none of its own).
"""
from __future__ import annotations

import argparse
import ast
import difflib
import hashlib
import itertools
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from collections import deque
from contextlib import contextmanager, nullcontext, suppress
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEDULER_SCRIPTS = ROOT / "scheduler"
for _folder in (SCHEDULER_SCRIPTS, ROOT / "scripts"):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

import job_memory  # noqa: E402  (what each request took of the memory, and the rule of what the next one declares)
import jobqueue as jq  # noqa: E402  (ticket queue and OS locks shared with the machine scheduler)
import scheduler  # noqa: E402  (the machine's job queue, shared with renders and Whisper)
import commit_paths  # noqa: E402  (beside this file)
import deliveries  # noqa: E402
import suite_parts  # noqa: E402
import time_limit  # noqa: E402

MACHINE_KIND = "test-suite"         # job-resources.json row

LOCK_DIR_ENV = "CLIPFORGE_TEST_LOCK_DIR"
HELD_ENV = "CLIPFORGE_TEST_LOCK_HELD"
PYTHON_ENV = "CLIPFORGE_TEST_PYTHON"
RAM_ENV = "CLIPFORGE_TEST_RAM_MIB"
# Committed memory, measured on 22/12/2026 (artifacts/test-runs/fase-g): the heaviest suites commit under
# 3 GiB (vertical-ad, animation). The ceiling leaves twice that and only has to stop a runaway test.
DEFAULT_RAM_MIB = 6 * 1024
E2E_RAM_MIB = 10 * 1024             # end-to-end runs (Blender, browsers on the GPU): not measured
CTRL_C_GRACE_S = 5.0
LEFTOVER_GRACE_S = 2.0
SLOWEST = 20
# MSBuild and Roslyn keep servers alive for the next build. Inside the job they would be killed at the
# end of the step while another agent's build talks to them, and outside it they escape the ceiling.
# Each lane compiles .NET into a folder of its own: two builds never write the same obj/, and neither touches the
# default bin/, which an open API keeps locked. Inside the checkout, because tests look for the root above the DLL.
DOTNET_OUTPUT = "artifacts/dotnet"
DOTNET_ENV = {"DOTNET_CLI_USE_MSBUILD_SERVER": "0", "MSBUILDDISABLENODEREUSE": "1", "UseSharedCompilation": "false"}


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
    "pixelstudio": (Step("pytest", "pixelstudio/tests"),),
    "library": (Step("pytest", "library/tests"),),
    "worker": (Step("pytest", "worker/tests"),),
    "animation-composer": (Step("pytest", "skills/clipforge-animation-composer/tests"),),
    "motion-composer": (Step("pytest", "skills/clipforge-motion-composer/tests"),),
    "clip-producer": (Step("pytest", "skills/clipforge-clip-producer/tests"),),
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


# --- two levels (docs/index.html#fila-recursos, «Suítes de teste») ------------------------------

RENDER_TRAIT = '[Trait("Category", "Render")]'
NOT_RENDER_DOTNET = "Category!=Render"
DESELECTED_ENV = "CLIPFORGE_TEST_DESELECTED"
SCHEDULER_FILTER = ["--filter", "FullyQualifiedName~MachineScheduler|FullyQualifiedName~JobMemoryTests"]
SCHEDULER_TESTS = ["test_scheduler.py", "test_machine_scheduler.py", "test_job_memory.py"]
SCHEDULER_USERS_AD = ["test_build_turns.py", "test_scene3d_mattes.py", "test_shared_cache.py", "test_render_flow.py"]

# The vertical ad by subject (verticalad/scripts/<subject>, verticalad/tests/<subject>): what a change there runs, the
# subject itself and every one whose scripts or tests import it. None = the whole suite: everything builds on `comum`,
# and build.py (`montagem`) is imported by all the others. scripts/tests/test_ad_subjects.py reads the imports and
# fails when one of them is not here. One step only: a subject two imports away is left to --full.
AD_SUBJECTS: dict[str, list[str] | None] = {
    "comum": None,
    "montagem": None,
    "legenda": ["legenda", "comum", "montagem", "recorte", "revisao"],
    "trilha": ["trilha", "material", "montagem"],
    "recorte": ["recorte", "legenda", "material", "montagem"],
    "material": ["material", "comum", "legenda", "montagem", "revisao"],
    "revisao": ["revisao", "comum", "legenda", "montagem", "recorte", "trilha"],
}
# The api tests that read the fixtures of a production Skill.
SKILL_FIXTURES_API = {"english-scriptwriter": "EnglishScriptServiceTests", "opportunity-researcher": "OpportunityServiceTests",
                      "publication-packager": "PublicationArchiveTests"}
# The Cenário 3D tests that go through the ad's own code (scene3d/person/adlink.py), and the subjects it uses.
AD_USERS_SCENE3D = ["test_author.py", "test_boards.py", "test_checks.py", "test_edit.py", "test_feet.py", "test_fit.py",
                    "test_front.py", "test_lint.py", "test_moves.py", "test_person.py", "test_relight.py", "test_stance.py"]
AD_SUBJECTS_SCENE3D = ("comum", "montagem", "legenda", "recorte")

# formats/formats.json and its copies in code: a change there has to prove that they still agree, and nothing else.
# A module that starts to draw with the formats adds its own tests: the pixel art studio takes its canvas from here.
FORMAT_USERS = {"scripts": ["test_formats.py"], "pixelstudio": ["test_formato.py"], "animation-composer": ["test_composer.py"]}
FORMAT_PARITY = {**FORMAT_USERS, "core": ["--filter", "FullyQualifiedName~FrameFormat"],
                 "animation": ["tests/frame-formats.test.ts"], "frontend": ["tests/frameFormats.test.ts"]}

# (path pattern, {suite: None for the whole suite, or the focused args of a contract's other side}).
# Every matching rule applies.
CHANGE_RULES: list[tuple[str, dict[str, list[str] | None]]] = [
    (r"backend/src/ClipForge\.Core/", {"core": None, "api": None}),
    (r"backend/src/ClipForge\.Api/", {"api": None}),
    (r"backend/tests/ClipForge\.Core\.Tests/", {"core": None}),
    (r"backend/tests/Shared/", {"core": None, "api": None}),
    (r"backend/tests/ClipForge\.Api\.Tests/", {"api": None}),
    (r"(ClipForge\.slnx|Directory\.[^/]*\.props)$", {"core": None, "api": None}),
    (r"frontend/", {"frontend": None}),
    (r"animation/render/", {"animation-render": None}),
    (r"animation/(?!render/)", {"animation": None}),
    (r"animation/fixtures/", {"core": ["--filter", "FullyQualifiedName~Animation"]}),
    (r"scene3d/", {"scene3d": None}),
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
    (r"backend/src/ClipForge\.Api/(appsettings\.json|Services/Narration/NarrationEngines\.cs)$", {"library": None}),
    (r"formats/formats\.json$", FORMAT_PARITY),
    (r"formats/.*\.py$", FORMAT_USERS),
    (r"animation/src/frame-formats\.ts$", {"frontend": ["tests/frameFormats.test.ts"]}),       # which reads that table
    # the voice benchmark imports the narration from here
    (r"worker/", {"worker": None, "animation-benchmarks": None}),
    # the real errors of yt-dlp, which Python and C# must read the same way
    (r"worker/(tests/fixtures/ytdlp-errors\.json|youtube/)", {"api": ["--filter", "FullyQualifiedName~YtDlp"]}),
    (r"scheduler/(?!.*\.md$)", {"scheduler": None}),
    # what imports the queue and the locks: a break there shows where they are used, not only in their own tests
    (r"scheduler/[^/]*\.(py|json)$", {"scripts": None, "animation-benchmarks": None, "vertical-ad": SCHEDULER_USERS_AD, "scene3d": ["test_render.py"]}),
    # the renderer, the template, the fixtures and the brand kits (which the Skill holds) serve every subject
    (rf"(verticalad/(?!(scripts|tests)/({'|'.join(AD_SUBJECTS)})/|covers/)|skills/clipforge-vertical-ad/)(?!.*\.md$)",
     {"vertical-ad": None}),
    *((rf"verticalad/(scripts|tests)/{subject}/", {"vertical-ad": runs}) for subject, runs in AD_SUBJECTS.items()),
    (r"verticalad/covers/", {"vertical-ad": ["recorte"]}),
    # who imports the ad from outside
    (rf"verticalad/scripts/({'|'.join(AD_SUBJECTS_SCENE3D)})/", {"scene3d": AD_USERS_SCENE3D}),
    (r"verticalad/scripts/trilha/", {"motion-composer": None}),
    (r"verticalad/scripts/comum/zones\.py$", {"animation": ["tests/captions.test.ts"]}),
    (r"verticalad/renderer/(motion|svg)\.cjs$", {"api": ["--filter", "FullyQualifiedName~Motion"]}),
    (r"skills/clipforge-(animation-composer)/(?!.*\.md$)", {"animation-composer": None}),
    (r"skills/clipforge-(motion-composer)/(?!.*\.md$)", {"motion-composer": None}),
    (r"skills/clipforge-(clip-producer)/(?!.*\.md$)", {"clip-producer": None}),
    (r"skills/clipforge-animation-benchmarks/(?!.*\.md$)", {"animation-benchmarks": None}),
    (r"skills/clipforge-editorial-selection/references/fixtures/", {"core": None}),
    *((rf"skills/clipforge-{skill}/fixtures/", {"api": ["--filter", f"FullyQualifiedName~{tests}"]})
      for skill, tests in SKILL_FIXTURES_API.items()),
    (r"skills/clipforge-vertical-ad/brands/", {"scene3d": ["test_registry.py"]}),
    # the texts that name the studio's files
    (r"(pixelstudio/.*\.md|skills/clipforge-story-animation/.*)$", {"pixelstudio": ["test_organizacao.py"]}),
    # contracts shared by Python and C#: both sides, even in the quick level
    (r"scheduler/((scheduler|jobqueue|job_memory)\.py|job-resources\.json|tests/fixtures/)",
     {"api": SCHEDULER_FILTER}),
    (r"backend/(src/ClipForge\.Api/Services/Scheduling/|tests/ClipForge\.Api\.Tests/((Machine)?Scheduler|JobMemory))",
     {"scheduler": SCHEDULER_TESTS}),
    (r"verticalad/(scripts/comum/adlib\.py|tests/fixtures/(edit-v2|captions|overlay)/)",
     {"core": ["--filter", "FullyQualifiedName~VerticalAdEdit"]}),
    (r"verticalad/tests/fixtures/music-anchor/", {"core": ["--filter", "FullyQualifiedName~VerticalAdDropAnchor"]}),
    (r"backend/src/ClipForge\.Core/.*VerticalAd", {"vertical-ad": ["test_edit_v2.py"]}),
    # the colour of the ad is the one of the Core, through a small program
    (r"backend/tools/ClipForge\.Color/", {"core": ["--filter", "FullyQualifiedName~ColorProgram"], "vertical-ad": ["test_ad_color.py"]}),
    (r"backend/src/ClipForge\.Core/Color/", {"vertical-ad": ["test_ad_color.py"]}),
    # the same filters of FFmpeg in C# and in Python, with one example
    (r"backend/(src/ClipForge\.Api/Services/Editing/Color/GradeGraph\.cs|tests/ClipForge\.Api\.Tests/Fixtures/color-filter\.json)$", {"vertical-ad": ["test_ad_color.py"]}),
    (r"backend/tests/ClipForge\.Core\.Tests/Fixtures/color-curves\.json$", {"frontend": ["tests/sequenceColor.test.ts"]}),
    # the list of files of the cut-out of the person, which a test in Python compares with what person.py imports
    (r"backend/src/ClipForge\.Api/(Services/Editing/Color/SequencePerson\.cs|ClipForge\.Api\.csproj)$", {"worker": ["test_person_matting.py"]}),
    (r"backend/src/ClipForge\.Core/Animation/AnimationLint\.cs$", {"animation": ["tests/f5-close.test.ts"]}),
    (r"backend/tests/ClipForge\.Core\.Tests/Fixtures/source-framing\.json$", {"frontend": ["tests/sequenceFraming.test.ts"]}),
    # what the API copies beside its DLL (ClipForge.Api.csproj) and runs
    (r"(worker/reframing/detect|verticalad/scripts/comum/(face|adlib|capstyle))\.py$",
     {"api": ["--filter", "FullyQualifiedName~SequenceReframing"]}),
    # the Skill checker reads these
    (r"(skills/|canais/|scripts/|verticalad/|scheduler/|AGENTS\.md$|docs/index\.html$|pytest\.ini$|conftest\.py$)", {"scripts": None}),
]
# What nothing tests, on purpose: texts for people, data and folders Git only keeps. Every other versioned file has a
# rule above (test_run_tests.py reads the list from Git), so a new folder never passes in silence.
NO_SUITE = re.compile(r"(README\.md|docs/(?!index\.html$).*|library/.*\.md|radar/.*|pacotes/.*|data/.*|voices/.*"
                      r"|(.*/)?\.gitignore|\.gitattributes|dotnet-tools\.json)$")
NO_RULE = 3                         # exit code: a changed file no rule knows
NO_TEST_FOUND = 5                   # exit code: no test ran in a focused run (pytest's own number for it)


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


def named_files(paths: list[str], root: Path = ROOT) -> list[str]:
    """The files of the paths given to --changed. A folder means what changed inside it: not committed or, with
    nothing uncommitted there, in the commits of the branch. A path nobody knows is an error, not a pass."""
    git_view: list[list[str]] = []

    def changed_in(test) -> list[str]:
        if not git_view:
            git_view.extend([uncommitted(root), []])
            try:
                base = git_lines(root, "merge-base", "main", "HEAD")[0].strip()
                git_view[1] = git_lines(root, "diff", "--name-only", "--no-renames", "-z", f"{base}...HEAD")
            except (OSError, subprocess.CalledProcessError, IndexError):
                pass                                    # no main here: only what is not committed
        return next((hit for view in git_view if (hit := [f for f in view if test(f)])), [])

    out = []
    for name in paths:
        full = Path(os.path.normpath(root / name))
        try:
            path = full.relative_to(root).as_posix()
        except ValueError:
            raise UsageError(f"{name} está fora do repositório") from None
        if full.is_dir():
            inside = changed_in(lambda f: path == "." or f.startswith(path + "/"))
            if not inside:
                raise UsageError(f"nada mudou em {name}: nem sem commit, nem nos commits do ramo")
            out += inside
        elif full.is_file() or changed_in(lambda f: f == path):
            out.append(path)
        else:
            raise UsageError(f"não existe: {name}")
    return list(dict.fromkeys(out))


def uncommitted(root: Path = ROOT) -> list[str]:
    files, entries = [], iter(git_lines(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"))
    for entry in entries:
        files.append(entry[3:])
        if entry[0] in "RC":
            files.append(next(entries))                 # the old name of a rename
    return files


def git_lines(root: Path, *args: str) -> list[str]:
    out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True).stdout
    return [part for part in out.decode("utf-8", "replace").split("\0") if part]


def changed_files(base: str | None, root: Path = ROOT) -> tuple[list[str], str]:
    """(files, where they came from): what is not committed; with `base`, also what the commits since
    it changed; with nothing uncommitted and no base, what the branch changed against main."""
    try:
        files = uncommitted(root)
        origin = "arquivos não commitados"
        if base is None and not files:
            base = git_lines(root, "merge-base", "main", "HEAD")[0].strip()
            origin = "commits do ramo desde o main"
        elif base is not None:
            origin += f" e commits desde {base}"
        if base is not None:
            files += git_lines(root, "diff", "--name-only", "-z", f"{base}...HEAD")
    except (OSError, subprocess.CalledProcessError, IndexError) as error:
        raise UsageError(f"não consegui ler o que mudou pelo git ({error}): diga os caminhos depois de --changed") from error
    return sorted(set(files)), origin


def quick_args(step: Step, args: list[str]) -> list[str]:
    """The step's arguments without the render tests."""
    if step.kind == "pytest":
        return [*args, "-m", "not render"]
    if step.kind == "dotnet":
        if "--filter" in args:
            at = args.index("--filter") + 1
            return [*args[:at], f"({args[at]})&{NOT_RENDER_DOTNET}", *args[at + 1:]]
        return [*args, "--filter", NOT_RENDER_DOTNET]
    return args


def dotnet_render_marks(suite: str, root: Path = ROOT) -> int:
    total = 0
    for step in SUITES[suite]:
        if step.kind == "dotnet":
            folder = (root / step.target).parent
            total += sum(f.read_text(encoding="utf-8-sig", errors="replace").count(RENDER_TRAIT)
                         for f in folder.rglob("*.cs") if not {"bin", "obj"} & set(f.relative_to(folder).parts))
    return total


class UsageError(Exception):
    pass


def say(message: str) -> None:
    try:
        print(f"[run_tests] {message}", flush=True)
    except OSError:                         # the reader closed the pipe (`| head`): the run goes on without it
        sys.stdout = open(os.devnull, "w", encoding="utf-8")


# --------------------------------------------------------------------------- environment

def main_checkout(root: Path = ROOT) -> Path | None:
    """The main checkout of a worktree (parent of the common .git folder), None outside Git."""
    try:
        out = subprocess.run(["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return Path(out).parent if out else None


def find_python(root: Path = ROOT) -> str:
    override = os.environ.get(PYTHON_ENV, "").strip()
    if override:
        if not Path(override).is_file():
            raise UsageError(f"{PYTHON_ENV} aponta para um arquivo que não existe: {override}")
        return override
    relative = Path(".venv", "Scripts", "python.exe") if os.name == "nt" else Path(".venv", "bin", "python")
    candidates = [root / relative]
    main = main_checkout(root)
    if main is not None:
        candidates.append(main / relative)
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise UsageError(f"não achei o .venv (procurei em {', '.join(str(c) for c in candidates)}): "
                     f"crie-o (README) ou aponte {PYTHON_ENV}")


def child_env(python: str | None = None) -> dict[str, str]:
    env = {**os.environ, "PYTHONUTF8": "1", **DOTNET_ENV}
    if python:
        env.setdefault(PYTHON_ENV, python)
    return env


def ram_ceiling(option: int | None, e2e: bool = False) -> int:
    if option is None:
        raw = os.environ.get(RAM_ENV, "").strip()
        if not raw:
            return E2E_RAM_MIB if e2e else DEFAULT_RAM_MIB
        try:
            option = int(raw)
        except ValueError as error:
            raise UsageError(f"{RAM_ENV} deve ser um inteiro de MiB (0 = sem teto): {raw!r}") from error
    if option < 0:
        raise UsageError("o teto de RAM deve ser >= 0 MiB (0 = sem teto)")
    return option


# --- suites that run in parts (docs/index.html#fila-recursos, «Suítes em partes») -----------------

@dataclass(frozen=True)
class Split:
    """How many parts of a suite may run at once (its slots), and what each slot after the first adds to the machine. The
    suite's row in job-resources.json is the measure of all the slots together, the first guess until this machine has
    measured that many. The suite is divided in more parts than slots (PIECES_PER_SLOT), and MachineRoom says how many run."""
    parts: int
    ram_mib: int
    cpu_percent: int
    ceiling_mib: int = 0                        # committed memory of one part; 0: one tree, with the ceiling of the run
    together: tuple[tuple[str, ...], ...] = ()  # files that share a preparation: always in the same part
    by_method: tuple[str, ...] = ()             # xUnit classes too long to be one unit (a class never leaves its thread)


SPLITS = {
    "animation-golden": Split(4, 300, 8),     # by itself: tests/golden/run.ts --jobs
    "vertical-ad": Split(3, 1250, 9, ceiling_mib=4096, together=(
        ("verticalad/tests/montagem/test_build_blocks.py", "verticalad/tests/montagem/test_build_plan.py"),)),
    "api": Split(4, 700, 13, ceiling_mib=3072, by_method=("SequenceReviewTests",)),
    # test_sons.py stays one file: its two musics composed whole take most of the memory and never run side by side
    "pixelstudio": Split(3, 550, 8, ceiling_mib=4096),
    "scripts": Split(3, 100, 5, ceiling_mib=2048),
    "scene3d": Split(3, 400, 11, ceiling_mib=3072),
}
PARTS_FOLDER = "artifacts/test-runs/partes"         # the log of each part, until the next run of the suite in the same lane
# Parts for each slot, and the shortest part of pytest worth a process of its own, in seconds of test. With one per slot,
# a slot that opens in the middle finds nothing to do. Measured on 25/12/2026: a pytest process costs 1 to 2 s besides its
# tests; one of the api, 7 to 8 (the start, the database and the JIT). With room for 3 of its 4 slots the api took 162 s in
# 4 parts and 138 in 8; with room for the 4 (not measured) it is one more start for each slot.
PIECES_PER_SLOT = {"pytest": 3, "dotnet": 2}
PIECE_S = 20
PARTS_DIFFER = 6                    # exit code: every part passed, but together they are not the suite


def splits(suite: str, args: list[str]) -> bool:
    """Only the whole suite runs in parts: a focused run is one process, as it was."""
    return suite in SPLITS and not args


def at_once_need(suite: str, parts: int, profile, quick: bool | None = None) -> scheduler.Need:
    """The row of the suite, less the parts that will not run at the same time. With the level (`quick`), the memory is what
    the last runs of the whole suite with this many parts took: one part says nothing of the size of three."""
    row, split = scheduler.resolve_need(MACHINE_KIND, profile, stage=suite), SPLITS[suite]
    less = split.parts - parts
    need = replace(row, ram_mib=max(0.0, row.ram_mib - less * split.ram_mib),
                   cpu_percent=max(0.0, row.cpu_percent - less * split.cpu_percent))
    if quick is None:
        return need
    return replace(need, ram_mib=job_memory.reservation(need.ram_mib, declared_peaks(suite, [], quick, parts), repeats=True))


LOOK_S = 2.0                        # between two looks at the machine, like who waits in its queue
WINDOW_S = 6.0                      # what a look remembers, like the scheduler's: the mean of the CPU, the most of the memory
CPU_PATIENCE_S = 30.0               # a CPU that stays full only makes the tests slower: it holds one slot this long at most


class Room:
    """How many parts of a suite run at once. This one never changes."""

    def __init__(self, slots: int):
        self.open = slots

    def begin(self, parts: int, grows: bool = True) -> None:
        """The suite starts, with this many parts to run."""

    def look(self, mine_mib: float = 0.0) -> None:
        """Open one more slot if it fits. `mine_mib`: the memory the open parts have now."""


class MachineRoom(Room):
    """The slots that fit in the machine, looked at again while the suite runs: it starts with what fits, never less than
    one, and opens the others one at a time. One look at the start used to decide the whole run: with the CPU at 89% for
    half a second, pixelstudio ran in a single process, 512 s instead of 223 (25/12/2026).

    The memory is the limit, since without it the computer stops: the free memory counts even with nobody in the queue,
    because the user's programs are not there, and what this run may still take of what it declared counts as taken. No slot
    opens while a job of the machine queue waits for memory. The CPU only delays a slot, by its mean and for a while.
    A slot never closes: nothing is stopped, and the next part takes the place of the one that ended."""

    def __init__(self, suite: str, ticket: str = "", quick: bool = False, usage=None, clock=time.monotonic):
        super().__init__(1)
        self.suite, self.ticket, self.quick, self.clock = suite, ticket, quick, clock
        self.profile, self.most = scheduler.load_profile(), SPLITS[suite].parts
        if usage is None:                           # `sample`: the CPU since the last look, not the highest of three
            usage = (scheduler.usage_reader(self.profile) if os.environ.get(scheduler.USAGE_ENV, "").strip()
                     else scheduler.UsageMonitor(self.profile.gpu_name_hint).sample)
        self.usage = usage
        self.seen: deque[tuple[float, float, float | None, float | None]] = deque()    # when, seconds it covers, CPU, memory of the others
        self.started = self.looked = self.busy_since = None

    def _see(self, mine_mib: float) -> scheduler.Usage:
        usage, now = self.usage(), self.clock()
        covers = now - self.looked if self.looked is not None else 0.5         # the first reading of the CPU takes this long
        others = None if usage.ram_used_mib is None else max(0.0, usage.ram_used_mib - mine_mib)
        self.looked = now
        self.seen.append((now, covers, usage.cpu_percent, others))
        while now - self.seen[0][0] >= WINDOW_S:
            self.seen.popleft()
        return replace(usage, cpu_percent=None, ram_used_mib=max((ram for *_, ram in self.seen if ram is not None), default=None))

    def _no_memory(self, slots: int, usage: scheduler.Usage) -> list[str]:
        """Why this many slots do not fit in the memory, by the rule of the machine queue (scheduler.admission)."""
        counted, arriving = [scheduler.Need(0, False, 0.0, 0.0, 0.0)], 0.0
        for job in scheduler.live_jobs(scheduler.scheduler_dir() / "queue"):
            if job.name == self.ticket:
                continue
            reason = (job.info or {}).get("waitReason")
            if job.state != "waiting" or not reason:
                counted.append(replace(job.need(self.profile), cpu_percent=0.0))
                if job.state != "running":          # it did not say what it lacks and may be starting: not in use yet
                    arriving += counted[-1].ram_mib
            elif "ram" in scheduler.wait_key(reason).split("+"):
                return [f"RAM: «{job.describe()}» já espera por ela na fila da máquina"]
        need = replace(at_once_need(self.suite, slots, self.profile, self.quick), cpu_percent=0.0)
        used = None if usage.ram_used_mib is None else usage.ram_used_mib + arriving
        return scheduler.admission(need, counted, replace(usage, ram_used_mib=used), self.profile)[1]

    def _no_cpu(self, more: int) -> list[str]:
        read = [(covers, cpu) for _, covers, cpu, _ in self.seen if cpu is not None]
        if not read:
            return []
        mean = sum(covers * cpu for covers, cpu in read) / sum(covers for covers, _ in read)
        if mean + more * SPLITS[self.suite].cpu_percent < self.profile.cpu_limit:
            return []
        return [f"CPU: {mean:.0f}% em uso na média de {sum(covers for covers, _ in read):.1f} s".replace(".", ",")]

    def _take(self, slots: int) -> None:
        """The machine hears of it before the parts open."""
        scheduler.redeclare(self.ticket, at_once_need(self.suite, slots, self.profile, self.quick))
        self.open = slots

    def begin(self, parts: int, grows: bool = True) -> None:
        """`grows` False: a program that divides itself and cannot take one more later. The memory alone decides, since
        the CPU may only delay."""
        self.started, self.most = self.clock(), min(self.most, parts)
        usage, why, slots = self._see(0.0), [], self.most
        while slots > 1 and (lacks := self._no_memory(slots, usage) or (self._no_cpu(slots) if grows else [])):
            why, slots = why or lacks, slots - 1
        self._take(max(1, slots))
        say(f"{self.suite}: {self.open} parte(s) ao mesmo tempo, de {self.most} no máximo"
            + (f" ({'; '.join(why)}{'; abro as outras quando couberem' if grows else ''})" if why else ""))

    def look(self, mine_mib: float = 0.0) -> None:
        now = self.clock()
        if self.open >= self.most or self.looked is not None and now - self.looked < LOOK_S:
            return
        usage, busy = self._see(mine_mib), self._no_cpu(1)
        self.busy_since = (now if self.busy_since is None else self.busy_since) if busy else None
        if busy and now - self.busy_since < CPU_PATIENCE_S or self._no_memory(self.open + 1, usage):
            return
        self.busy_since = None
        self._take(self.open + 1)
        say(f"{self.suite}: abri mais uma vaga aos {now - self.started:.0f} s, agora {self.open} de {self.most}"
            + (f" ({'; '.join(busy)}, e isso só deixa os testes mais lentos)" if busy else ""))


# --------------------------------------------------------------------------- commands

# Options whose value is the next argument: that value is never read as the focused test path.
_VALUE_OPTIONS = {"-k", "-m", "-c", "-p", "-o", "--ignore", "--deselect", "--rootdir", "--confcutdir",
                  "--filter", "--artifacts-path", "--results-directory", "--logger", "-s", "--settings"}


def focus(step: Step, args: list[str], root: Path = ROOT) -> tuple[list[str], bool]:
    """(args with test paths made relative to the step's folder, whether a path replaces the default
    target). A path may be written from the repository root, the step's folder or the suite's folder."""
    base = root / step.cwd
    bases = [root, base]
    if step.kind == "pytest":
        bases += [base / step.target, base / step.target / "tests"]
    elif step.kind == "node":
        bases.append(base / step.target.split("*", 1)[0])
    out, targeted, value_next = [], False, False
    for arg in args:
        head, sep, tail = arg.partition("::")
        if not value_next and head and not head.startswith("-"):
            found = next((b / head for b in bases if (b / head).exists()), None)
            if found is None and step.kind == "pytest" and head.endswith(".py"):       # tests split by subject
                found = next((p / head for p in sorted((base / step.target).glob("*/")) if (p / head).is_file()), None)
            if found is not None:
                arg = os.path.relpath(found, base).replace("\\", "/") + sep + tail
                targeted = True
        value_next = arg in _VALUE_OPTIONS and (step.kind == "dotnet" or arg != "-s")   # -s is a flag there
        out.append(arg)
    return out, targeted


def missing_paths(plan: dict[str, list[str]], root: Path = ROOT) -> list[str]:
    """Focused arguments that name a test file that is not there: said before waiting for the queue."""
    missing = []
    for suite, args in plan.items():
        steps = [s for s in SUITES[suite] if s.tests and s.kind in ("pytest", "node")]
        value_next = False
        for arg in args if steps else []:
            head = arg.partition("::")[0]
            is_path = (not value_next and not head.startswith("-") and not any(c in head for c in "*?[")
                       and (head.endswith((".py", ".ts", ".mjs", ".js")) or "::" in arg))
            value_next = arg in _VALUE_OPTIONS and arg != "-s"
            if is_path and not any(focus(step, [arg], root)[1] for step in steps):
                missing.append(arg)
    return missing


# node reads the value of these from the next argument too, where it would look like the name of a file
_NODE_VALUES = {"--test-name-pattern", "--test-skip-pattern", "--test-reporter", "--test-reporter-destination",
                "--test-timeout", "--test-concurrency"}


def one_spelling(args: list[str]) -> list[str]:
    """`--filter=X` as two arguments and the options of node as one: the rest of this file reads only these."""
    out: list[str] = []
    rest = iter(args)
    for arg in rest:
        if arg.startswith(("--filter=", "--filter:")):
            out += ["--filter", arg[len("--filter="):]]
        elif arg in _NODE_VALUES:
            value = next(rest, None)
            if value is None:
                raise UsageError(f"{arg} está sem valor")
            out.append(f"{arg}={value}")
        else:
            out.append(arg)
    return out


def suite_files(suite: str, root: Path = ROOT) -> list[str]:
    """The test files of the pytest and node steps of a suite, from the root of the repository."""
    found: set[str] = set()
    for step in SUITES[suite]:
        base = root / step.cwd
        if step.kind == "node":
            found |= {os.path.relpath(path, root) for path in base.glob(step.target) if "node_modules" not in path.parts}
        elif step.kind == "pytest" and (base / step.target).is_dir():
            found |= {os.path.relpath(base / name, root) for name in suite_parts.test_files(base / step.target, base)}
        elif step.kind == "pytest":
            found.add(step.target)
    return sorted(name.replace("\\", "/") for name in found)


def file_stem(name: str) -> str:
    """What people call a test file: `captions` for captions.test.ts, `fit` for test_fit.py."""
    stem = re.sub(r"(\.test)?\.(py|ts|mjs|js)$", "", name.rpartition("/")[2].lower()).replace("-", "_")
    return stem.removeprefix("test_").removesuffix("_test")


def alike(word: str, names, limit: int = 5) -> list[str]:
    """The names that contain the word, or are written almost like it."""
    known = {name.lower(): name for name in names}
    inside = sorted((name for name in known if word.lower() in name), key=len)
    close = difflib.get_close_matches(word.lower(), known, limit, 0.6)
    return [known[name] for name in dict.fromkeys(inside + close)][:limit]


def maybe(names: list[str]) -> str:
    return f". Parecidos: {', '.join(names)}" if names else ""


def alike_files(name: str, files: list[str]) -> list[str]:
    stems: dict[str, list[str]] = {}
    for file in files:
        stems.setdefault(file_stem(file), []).append(file)
    return [file for stem in alike(file_stem(name.replace("\\", "/")), stems) for file in stems[stem]][:5]


def short_names(suite: str, args: list[str], root: Path = ROOT) -> tuple[list[str], list[str]]:
    """(args with every name of a test file or folder written whole, what to say about it). node ignores a name it does
    not find when another one is there, and without one the whole suite ran in its place: both ended in «ok»
    (24/12/2026). So a name that is not of one file is an error here, and node only gets files."""
    steps = [step for step in SUITES[suite] if step.tests and step.kind in ("pytest", "node")]
    if not steps:
        if args and not args[0].startswith("-") and any(step.kind == "script" for step in SUITES[suite]):
            raise UsageError(f"{suite} não recebe nome solto: {args[0]}. O conjunto vai em --suite")
        return args, []
    out, notes, value_next, files = [], [], False, None
    for arg in args:
        head, sep, tail = arg.partition("::")
        if value_next or head.startswith("-") or not head:
            value_next = not value_next and arg in _VALUE_OPTIONS and arg != "-s"
            out.append(arg)
            continue
        files = suite_files(suite, root) if files is None else files
        found = {name for step in steps for name in [focus(step, [head], root)[0][0]] if focus(step, [head], root)[1]
                 for name in [os.path.relpath(root / step.cwd / name, root).replace("\\", "/")]}
        whole = next((name for name in sorted(found) if (root / name).is_file()), None)
        if whole is not None:
            if whole.endswith((".ts", ".mjs", ".js")):
                if sep:
                    raise UsageError(f"o node não escolhe teste com «::»: use {head} --test-name-pattern={tail or 'NOME'}")
                if whole not in files and ".test." not in whole:
                    raise UsageError(f"{arg} não é um arquivo de teste{maybe(alike_files(head, files))}")
            out.append(arg)
            continue
        if any(char in head for char in "*?["):
            chosen = [file for file in files if any(Path(file).match(pattern) for pattern in (head, f"**/{head}"))]
        else:
            # a folder only counts with tests of this suite inside: every suite sees the folders of the repository
            folders = [folder for folder in dict.fromkeys([*sorted(found), *(f"{Path(step.cwd, step.target.split('*', 1)[0]).as_posix()}/{head}" for step in steps)])
                       if any(file.startswith(folder.rstrip("/") + "/") for file in files)]
            if folders:
                folder = folders[0].rstrip("/")
                inside = [file for file in files if file.startswith(folder + "/")]
                out += inside if inside[0].endswith((".ts", ".mjs", ".js")) else [folder]
                continue
            stem = file_stem(head.replace("\\", "/"))
            chosen = [file for file in files if file_stem(file) == stem] or [file for file in files if stem in file_stem(file)]
            if len(chosen) > 1:
                raise UsageError(f"«{arg}» serve para {len(chosen)} arquivos de teste de {suite}: {some(chosen)}. Escreva o nome de um, ou de cada um")
        if not chosen:
            raise UsageError(f"«{arg}» não é nenhum arquivo de teste de {suite}{maybe(alike_files(head, files))}")
        out += [file + sep + tail for file in chosen] if not chosen[0].endswith((".ts", ".mjs", ".js")) or not sep else chosen
        notes.append(f"«{arg}» é {some(chosen)}")
    return out, notes


def meant_for(step: Step, args: list[str], root: Path = ROOT) -> bool:
    """Whether the files named are of this step's tool: a suite may have pytest and node."""
    files = [arg.partition("::")[0] for arg in focus(step, args, root)[0] if not arg.startswith("-")]
    kinds = {"py" if name.endswith(".py") else "js" for name in files if name.endswith((".py", ".ts", ".mjs", ".js"))}
    return step.kind not in ("pytest", "node") or not kinds or ("py" if step.kind == "pytest" else "js") in kinds


def command_for(step: Step, args: list[str], python: str | None, report: Path | None = None,
                root: Path = ROOT, lane: str | None = None, times: Path | None = None) -> list[str]:
    """The command line of a step. `report` (--measure) is the file for the per-test times; `lane` picks the
    output folder of a .NET build; `times` is where node writes what the time limit of new tests reads."""
    if step.kind == "npm":
        npm = shutil.which("npm") or "npm"
        return [npm, "run", step.target]
    if step.kind == "script":
        return [shutil.which("node") or "node", step.target, *args]
    if step.kind == "dotnet":
        if step.filter:
            at = args.index("--filter") + 1 if "--filter" in args else 0
            args = [*args[:at], f"({step.filter})&({args[at]})", *args[at + 1:]] if at else [*args, "--filter", step.filter]
        cmd = ["dotnet", "test", step.target, "-m:2"]
        if report is not None:
            cmd += ["--logger", f"trx;LogFileName={report.name}", "--results-directory", str(report.parent)]
        if lane is not None and "--artifacts-path" not in args:
            cmd += ["--artifacts-path", str(root / DOTNET_OUTPUT / lane)]
        return cmd + args
    args, targeted = focus(step, args, root)
    if step.kind == "pytest":
        cmd = [python, "-m", "pytest", *([] if targeted else [step.target]), *args]
        if report is not None:
            cmd += ["--durations=0", f"--junitxml={report}"]
        return cmd
    # node: every option must come before the files, or the test file receives it
    options = [a for a in args if a.startswith("-")]
    files = [a for a in args if not a.startswith("-")]
    cmd = [shutil.which("node") or "node", "--test", *options]
    if report is not None or times is not None:
        cmd += ["--test-reporter=spec", "--test-reporter-destination=stdout"]
    if report is not None:
        cmd += ["--test-reporter=junit", f"--test-reporter-destination={report}"]
    if times is not None:
        cmd += [f"--test-reporter={time_limit.NODE_REPORTER}", f"--test-reporter-destination={times}"]
    return cmd + (files if targeted else [step.target, *files])


def report_name(suite: str, index: int, step: Step) -> str:
    return f"{suite}-{index}.{'trx' if step.kind == 'dotnet' else 'xml'}"


# --------------------------------------------------------------------------- Windows Job Object

if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _ntdll = ctypes.WinDLL("ntdll")
    _psapi = ctypes.WinDLL("psapi", use_last_error=True)

    class _BasicLimit(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class _ExtendedLimit(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", _BasicLimit), ("IoInfo", ctypes.c_uint64 * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    class _Accounting(ctypes.Structure):
        _fields_ = [("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                    ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                    ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
                    ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]

    class _CompletionPort(ctypes.Structure):
        _fields_ = [("CompletionKey", ctypes.c_void_p), ("CompletionPort", wintypes.HANDLE)]

    class _MemoryCounters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                           "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                           "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage", "PrivateUsage",
                                                           "PrivateWorkingSetSize", "SharedCommitUsage")]

    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                               ctypes.c_void_p]
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _k32.CreateIoCompletionPort.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.c_size_t, wintypes.DWORD]
    _k32.CreateIoCompletionPort.restype = wintypes.HANDLE
    _k32.GetQueuedCompletionStatus.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
                                               ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_void_p),
                                               wintypes.DWORD]
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]
    _psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MemoryCounters), wintypes.DWORD]
    _ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]

    _CREATE_SUSPENDED = 0x4
    _JOB_MEMORY, _KILL_ON_CLOSE = 0x200, 0x2000
    _BASIC_ACCOUNTING, _PID_LIST, _COMPLETION_PORT, _EXTENDED = 1, 3, 7, 9
    _MSG_JOB_MEMORY_LIMIT = 10
    _INVALID_HANDLE = wintypes.HANDLE(-1)


class ProcessTree:
    """One step's process tree. On Windows a Job Object holds it (RAM ceiling, kill on close), so a
    grandchild cannot escape and nothing survives the runner. Elsewhere a process group, without ceiling."""

    def __init__(self, ram_mib: int):
        self.ram_mib = ram_mib
        self.job = self.port = None
        self.proc: subprocess.Popen | None = None
        self._ceiling_hit = False
        if os.name != "nt":
            return
        self.job = _k32.CreateJobObjectW(None, None)
        if not self.job:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = _ExtendedLimit()
        limits.BasicLimitInformation.LimitFlags = _KILL_ON_CLOSE
        if ram_mib:
            limits.BasicLimitInformation.LimitFlags |= _JOB_MEMORY
            limits.JobMemoryLimit = ram_mib * 1024 * 1024
        if not _k32.SetInformationJobObject(self.job, _EXTENDED, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise ctypes.WinError(ctypes.get_last_error())
        # the port only tells whether an allocation was refused by the ceiling
        self.port = _k32.CreateIoCompletionPort(_INVALID_HANDLE, None, 0, 1)
        if self.port:
            info = _CompletionPort(None, self.port)
            _k32.SetInformationJobObject(self.job, _COMPLETION_PORT, ctypes.byref(info), ctypes.sizeof(info))

    def start(self, cmd: list[str], cwd: Path, env: dict[str, str], log=None) -> subprocess.Popen:
        """`log`: an open file for everything the tree prints; None is this terminal."""
        output = {} if log is None else {"stdin": subprocess.DEVNULL, "stdout": log, "stderr": subprocess.STDOUT}
        if os.name != "nt":
            self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, start_new_session=True,
                                         preexec_fn=lambda: os.nice(10), **output)
            return self.proc
        # suspended until it is inside the job: a child started before that would escape it
        flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS | _CREATE_SUSPENDED
        self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, creationflags=flags, **output)
        handle = int(self.proc._handle)  # type: ignore[attr-defined]
        if not _k32.AssignProcessToJobObject(self.job, handle):
            error = ctypes.get_last_error()
            self.proc.kill()
            raise ctypes.WinError(error)
        _ntdll.NtResumeProcess(handle)
        return self.proc

    def pids(self) -> list[int]:
        if os.name != "nt" or not self.job:
            return []
        size = 4096

        class _Pids(ctypes.Structure):
            _fields_ = [("assigned", wintypes.DWORD), ("listed", wintypes.DWORD), ("ids", ctypes.c_size_t * size)]

        info = _Pids()
        if not _k32.QueryInformationJobObject(self.job, _PID_LIST, ctypes.byref(info), ctypes.sizeof(info), None):
            return []
        return [int(info.ids[i]) for i in range(min(info.listed, size))]

    def accounting(self) -> tuple[int, int]:
        """(processes ever in the job, processes alive now)."""
        if os.name != "nt" or not self.job:
            return 0, 0
        info = _Accounting()
        if not _k32.QueryInformationJobObject(self.job, _BASIC_ACCOUNTING, ctypes.byref(info), ctypes.sizeof(info), None):
            return 0, 0
        return info.TotalProcesses, info.ActiveProcesses

    def cpu_seconds(self) -> float:
        """CPU time of every process that was ever in the tree."""
        if os.name != "nt" or not self.job:
            return 0.0
        info = _Accounting()
        if not _k32.QueryInformationJobObject(self.job, _BASIC_ACCOUNTING, ctypes.byref(info), ctypes.sizeof(info), None):
            return 0.0
        return (info.TotalUserTime + info.TotalKernelTime) / 1e7

    def peak_commit_mib(self) -> float | None:
        if os.name != "nt" or not self.job:
            return None
        info = _ExtendedLimit()
        if not _k32.QueryInformationJobObject(self.job, _EXTENDED, ctypes.byref(info), ctypes.sizeof(info), None):
            return None
        return info.PeakJobMemoryUsed / (1024 * 1024)

    def ceiling_hit(self) -> bool:
        if os.name != "nt" or not self.port:
            return False
        code, key, overlapped = wintypes.DWORD(), ctypes.c_size_t(), ctypes.c_void_p()
        while _k32.GetQueuedCompletionStatus(self.port, ctypes.byref(code), ctypes.byref(key),
                                             ctypes.byref(overlapped), 0):
            if code.value == _MSG_JOB_MEMORY_LIMIT:
                self._ceiling_hit = True
        return self._ceiling_hit

    def kill(self, code: int = 1) -> None:
        if os.name == "nt":
            if self.job:
                _k32.TerminateJobObject(self.job, code)
        elif self.proc is not None:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except (OSError, AttributeError):
                pass

    def close(self) -> None:
        for name in ("job", "port"):
            handle = getattr(self, name)
            if handle:
                setattr(self, name, None)
                _k32.CloseHandle(handle)


def process_info(pid: int) -> tuple[str, float, float] | None:
    """(image name, working set MiB, its part no other process shares) of a live process, None when it cannot be
    read. Windows only; the private part needs Windows 10 22H2 and is the whole working set before it."""
    if os.name != "nt":
        return None
    handle = _k32.OpenProcess(0x1000 | 0x0010, False, pid)     # QUERY_LIMITED_INFORMATION | VM_READ
    if not handle:
        return None
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        length = wintypes.DWORD(len(buffer))
        if not _k32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(length)):
            return None
        counters = _MemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        ok = _psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
        if not ok:
            counters.cb = _MemoryCounters.PrivateUsage.offset
            ok = _psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
            counters.PrivateWorkingSetSize = counters.WorkingSetSize
        name, mib = Path(buffer.value).name.lower(), 1024 * 1024
        return (name, counters.WorkingSetSize / mib, counters.PrivateWorkingSetSize / mib) if ok else (name, 0.0, 0.0)
    finally:
        _k32.CloseHandle(handle)


# --------------------------------------------------------------------------- running

@dataclass
class Peaks:
    """What a suite used: the peaks a ceiling and a table row need."""
    commit_mib: float = 0.0             # committed memory of the tree (what the ceiling limits)
    working_set_mib: float = 0.0        # physical memory of the tree, sampled
    private_mib: float = 0.0            # the same without the pages processes share: what the machine really loses
    processes: int = 0                  # processes alive together, sampled
    total_processes: int = 0
    tests: int | None = None            # tests a focused run really ran, None when nobody counted
    new_tests_s: float = 0.0            # what the new tests of the changed files took (the budget of a phase)
    cpu_seconds: float = 0.0            # CPU time of the tree: its share of the machine even beside other work
    images: dict[str, set] = field(default_factory=dict)    # image name -> pids seen
    slots_mib: dict[int, float] = field(default_factory=dict)       # suite in parts: private_mib while this many slots were open
    settled: int = 0                    # the slots open when its first part ended

    def by_slots(self, at_once: int) -> dict[int, tuple[float, bool]]:
        """{slots: (memory, whether every part of the suite ran with this many open)}. A number of slots that lasted only a
        piece of the run may show that more memory is needed, never that less is enough."""
        if not self.slots_mib:
            return {at_once: (self.private_mib, True)}
        return {slots: (mib, slots == self.settled == max(self.slots_mib)) for slots, mib in self.slots_mib.items()}

    def sample(self, *trees: ProcessTree) -> float:
        """The private memory of the trees now."""
        total = private = 0.0
        alive = 0
        for pid in (pid for tree in trees for pid in tree.pids()):
            info = process_info(pid)
            if info is None:
                continue
            alive += 1
            total += info[1]
            private += info[2]
            self.images.setdefault(info[0], set()).add(pid)
        self.working_set_mib = max(self.working_set_mib, total)
        self.private_mib = max(self.private_mib, private)
        self.processes = max(self.processes, alive)
        return private


def run_process(cmd: list[str], cwd: Path, env: dict[str, str], ram_mib: int, peaks: Peaks) -> int:
    """Run one step to its end inside its own tree. Ctrl+C gives the children a moment to print their
    summary (they got it too) and then kills the tree."""
    tree = ProcessTree(ram_mib)
    try:
        proc = tree.start(cmd, cwd, env)
        try:
            while proc.poll() is None:
                peaks.sample(tree)
                time.sleep(0.25)
        except KeyboardInterrupt:
            try:
                proc.wait(timeout=CTRL_C_GRACE_S)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                pass
            tree.kill(130)
            raise
        end_tree(tree, peaks)
        return proc.returncode
    finally:
        if tree.proc is not None and tree.proc.poll() is None:
            tree.kill()
        tree.close()


def end_tree(tree: ProcessTree, peaks: Peaks, who: str = "o passo") -> None:
    """The first process of the tree ended: end what it left behind and add what the tree used to `peaks`."""
    deadline = time.monotonic() + LEFTOVER_GRACE_S
    while tree.accounting()[1] and time.monotonic() < deadline:
        time.sleep(0.1)
    leftovers = [info[0] for info in map(process_info, tree.pids()) if info]
    if leftovers:
        say(f"encerrando {len(leftovers)} processo(s) que {who} deixou para trás: "
            f"{', '.join(sorted(set(leftovers)))}")
    tree.kill(0 if tree.proc.returncode == 0 else 1)
    peak = tree.peak_commit_mib() or 0.0
    if tree.ceiling_hit():
        say(f"o teto de RAM de {tree.ram_mib} MiB recusou uma alocação: falhas de memória neste passo vêm dele. "
            f"Se o uso for legítimo, suba com --ram-mib (ou {RAM_ENV}) e anote o pico")
        peak = min(peak, tree.ram_mib)      # Windows counts the refused request in the job's peak
    peaks.commit_mib = max(peaks.commit_mib, peak)
    peaks.total_processes += tree.accounting()[0]
    peaks.cpu_seconds += tree.cpu_seconds()


@dataclass
class Part:
    """One process of a suite that runs in parts."""
    name: str
    cmd: list[str]
    log: Path
    env: dict[str, str]
    quiet: bool = False                 # its log only matters when it fails


def run_parts(suite: str, parts: list[Part], at_once: Room | int, cwd: Path, ram_mib: int, peaks: Peaks) -> dict[str, int]:
    """{part: exit code}. The parts start in the order given, as many at once as the room has slots. Each one has a tree, a
    ceiling and a log of its own, printed whole when it ends; a part that fails does not stop the others, so one run shows
    every failure. A quiet one (the listing: small and short) runs beside them and never opens the room for one more.
    Whatever ends this function ends them all."""
    waiting, live, codes = list(parts), [], {}
    room = at_once if isinstance(at_once, Room) else Room(at_once)
    room.begin(sum(not part.quiet for part in parts))

    def ended(part: Part, code: int, seconds: float, used: Peaks) -> None:
        codes[part.name] = code
        if part.quiet and not code:
            return
        say(f"{suite}, {part.name}: {'ok' if not code else f'FALHOU (código {code})'} em {seconds:.0f} s, "
            f"pico de {used.commit_mib:.0f} MiB. O registro dela:")
        try:
            print(part.log.read_text(encoding="utf-8", errors="replace"), flush=True)
        except OSError as error:
            say(f"sem registro: {error}")

    try:
        while waiting or live:
            while waiting and (waiting[0].quiet or sum(not part.quiet for part, *_ in live) < room.open):
                part = waiting.pop(0)
                tree, log = ProcessTree(ram_mib), None
                try:
                    log = open(part.log, "wb")
                    tree.start(part.cmd, cwd, part.env, log)
                except OSError as error:
                    if log is not None:
                        log.close()
                    tree.close()
                    say(f"{suite}, {part.name}: NÃO COMEÇOU: {error}")
                    codes[part.name] = 1
                    continue
                live.append((part, tree, log, time.monotonic()))
            mine = peaks.sample(*(tree for _, tree, _, _ in live))
            peaks.slots_mib[room.open] = max(peaks.slots_mib.get(room.open, 0.0), mine)
            peaks.commit_mib = max(peaks.commit_mib, sum(tree.peak_commit_mib() or 0.0 for _, tree, _, _ in live))
            for item in [item for item in live if item[1].proc.poll() is not None]:
                part, tree, log, started = item
                seconds, used = time.monotonic() - started, Peaks()
                end_tree(tree, used, part.name)
                live.remove(item)
                tree.close()
                log.close()
                peaks.total_processes += used.total_processes
                peaks.cpu_seconds += used.cpu_seconds
                peaks.settled = peaks.settled or (0 if part.quiet else room.open)
                ended(part, tree.proc.returncode, seconds, used)
            if waiting:
                with suppress(OSError):             # a look that fails opens nothing, and the parts go on
                    room.look(mine)
            if live:
                time.sleep(0.25)
    except KeyboardInterrupt:
        deadline = time.monotonic() + CTRL_C_GRACE_S            # they got it too: a moment to stop by themselves
        while time.monotonic() < deadline and any(tree.proc.poll() is None for _, tree, _, _ in live):
            time.sleep(0.1)
        raise
    finally:
        for _, tree, log, _ in live:
            tree.kill(130)
            tree.close()
            log.close()
    return codes


# --------------------------------------------------------------------------- measurement report

def test_times(report: Path) -> list[tuple[str, float]]:
    """[(test, seconds)] of a junit XML (pytest, node) or a TRX (dotnet)."""
    root = ET.parse(report).getroot()
    if root.tag.endswith("TestRun"):
        out = []
        for result in root.iter():
            if result.tag.endswith("UnitTestResult") and result.get("duration"):
                hours, minutes, seconds = result.get("duration").split(":")
                out.append((result.get("testName", "?"), int(hours) * 3600 + int(minutes) * 60 + float(seconds)))
        return out
    out = []
    for case in root.iter("testcase"):
        name = f"{case.get('classname', '')}::{case.get('name', '?')}".strip(":")
        out.append((name, float(case.get("time") or 0)))
    return out


def ran_tests(report: Path) -> int:
    """How many tests of a TRX ran, without the skipped ones; no file means none."""
    try:
        return sum(1 for item in ET.parse(report).getroot().iter()
                   if item.tag.endswith("UnitTestResult") and item.get("outcome") != "NotExecuted")
    except (OSError, ET.ParseError):
        return 0


def focused_count(step: Step, times: Path) -> tuple[int, int] | None:
    """(tests that ran, tests that skipped themselves) of a focused run of pytest or node, by the lines that the
    plugin and the reporter write; None when there is no file. node calls a file where no test was chosen a test that
    passed, with the name of the file."""
    try:
        lines = times.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    ran = skipped = 0
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if step.kind == "node":
            path = event.get("path") or []
            if len(path) == 1 and Path(path[0]).name == Path(event.get("file") or "").name:
                continue
        elif "ended" not in event:
            continue
        ran, skipped = ran + (not event.get("skipped")), skipped + bool(event.get("skipped"))
    return ran, skipped


_FILTER_WORDS = {"and", "or", "not", "FullyQualifiedName", "Name", "DisplayName", "ClassName", "Category", "Render"}


def alike_tests(suite: str, step: Step, args: list[str], root: Path = ROOT) -> list[str]:
    """Names of tests written almost like the ones that the filter of a focused run asks for."""
    asked = [arg.partition("=")[2] for arg in args if arg.startswith("--test-name-pattern=")]
    asked += [args[i + 1] for i, arg in enumerate(args[:-1]) if arg in ("-k", "--filter")]
    asked += [arg.rpartition("::")[2] for arg in args if "::" in arg and not arg.startswith("-")]
    if step.kind == "node":
        words = asked
    else:
        words = [part for text in asked for word in re.findall(r"[\w.]+", text) for part in [word.rpartition(".")[2]] if part and part not in _FILTER_WORDS]
    if step.kind == "dotnet":
        files, named = (root / step.target).parent.rglob("*.cs"), r"\bclass (\w+)|\b(?:void|Task) (\w+)\("
    else:
        chosen = [root / step.cwd / arg.partition("::")[0] for arg in focus(step, args, root)[0]]
        files = [path for path in chosen if path.is_file()] or [root / name for name in suite_files(suite, root)]
        named = r"^\s*(?:async )?def (test_\w+)" if step.kind == "pytest" else r"""\b(?:test|it|describe)\(\s*['"`](.+?)['"`],"""
    names: set[str] = set()
    for path in files if words else ():
        if not {"bin", "obj"} & set(path.parts):
            names |= {name for found in re.finditer(named, path.read_text(encoding="utf-8-sig", errors="replace"), re.M)
                      for name in found.groups() if name}
    return list(dict.fromkeys(name for word in words for name in alike(word, names)))[:5]


def slowest_table(times: list[tuple[str, float]], limit: int = SLOWEST) -> str:
    total = sum(t for _, t in times)
    top = sorted(times, key=lambda item: item[1], reverse=True)[:limit]
    share = 100 * sum(t for _, t in top) / total if total else 0
    lines = [f"{len(times)} teste(s), {total:.1f} s somados; os {len(top)} mais lentos são {share:.0f}% do tempo:"]
    lines += [f"  {i:2d}. {seconds:8.2f} s  {name}" for i, (name, seconds) in enumerate(top, 1)]
    return "\n".join(lines)


def write_measure(directory: Path, suite: str, seconds: float, code: int, peaks: Peaks, reports: list[Path]) -> None:
    times: list[tuple[str, float]] = []
    for report in reports:
        try:
            times += test_times(report)
        except (OSError, ET.ParseError, ValueError) as error:
            say(f"sem tempos por teste em {report.name}: {error}")
    images = {name: len(pids) for name, pids in sorted(peaks.images.items())}
    cpu_percent = 100 * peaks.cpu_seconds / seconds / (os.cpu_count() or 1) if seconds else 0
    summary = {"suite": suite, "exitCode": code, "seconds": round(seconds, 1), "treeCpuPercent": round(cpu_percent, 1),
               "peakCommitMiB": round(peaks.commit_mib), "peakWorkingSetMiB": round(peaks.working_set_mib), "peakPrivateMiB": round(peaks.private_mib),
               "peakProcesses": peaks.processes, "totalProcesses": peaks.total_processes, "processesByImage": images,
               "slowest": [{"test": n, "seconds": round(s, 3)} for n, s in
                           sorted(times, key=lambda item: item[1], reverse=True)[:SLOWEST]],
               "tests": len(times), "testSeconds": round(sum(s for _, s in times), 1)}
    (directory / f"{suite}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    say(f"medição de {suite}: {seconds:.0f} s de relógio, pico de {peaks.commit_mib:.0f} MiB comprometidos "
        f"({peaks.working_set_mib:.0f} MiB residentes, {peaks.private_mib:.0f} sem o que dividem), {cpu_percent:.0f}% da CPU em média, {peaks.processes} processo(s) juntos, "
        f"{peaks.total_processes} no total: {', '.join(f'{n} ×{c}' for n, c in images.items()) or '-'}")
    if times:
        print(slowest_table(times), flush=True)
    say(f"arquivos da medição em {directory}")


# --------------------------------------------------------------------------- machine lock

def lock_dir() -> Path:
    # outside %LOCALAPPDATA%: a folder an MSIX app creates there is private to the app
    return Path(os.environ.get(LOCK_DIR_ENV) or Path.home() / ".cache" / "clipforge" / "run-tests")


@contextmanager
def machine_place(description: str, stage: str | None = None, **need):
    """The machine scheduler's turn of the run (docs/index.html#fila-recursos). Always a long job: a
    test never passes ahead of a preview the user is waiting for. The ticket goes to the children
    (HELD_ENV), so a test that asks this same scheduler runs inside it instead of waiting for it. `stage`
    starts with the suite, which picks its row of `stages` in the table and keys its history; `need` is
    machine_need's, with the seconds this run is expected to take (`estimate_s`)."""
    with scheduler.machine_turn(MACHINE_KIND, description, priority=jq.LONG, label="run_tests: máquina",
                                stage=stage, meter=False, **need) as turn:
        yield turn.ticket


# --- lanes (docs/index.html#fila-recursos, «Suítes de teste») -------------------------------------
#
# A run of seconds used to wait 6 to 14 minutes behind the whole suites of the other agents. The general lane keeps
# the folder of the single queue there was before, so a runner of an older copy is still one at a time with it.

GENERAL, QUICK, LIGHT = "geral", "rapida", "leve"
LANES = {GENERAL: "faixa geral", QUICK: "faixa rápida", LIGHT: "faixa leve"}
LIGHT_S = 60                    # the light lane: this long at most, this much memory, and nothing that renders. It
LIGHT_RAM_MIB = 1000            # takes no slot of the machine, so its size is what keeps it from being a third heavy job
QUICK_LANE_S = 120              # what the quick lane accepts; a run behind it waits about this much per run ahead
QUICK_FIRST_S = 45              # inside the quick lane, these pass ahead
GENERAL_FIRST_S = 300           # inside the general lane, these pass ahead
UNKNOWN_FOCUS_S = 30            # a focused run never seen: one file, one class. Its second run knows better
UNKNOWN_SUITE_S = 600           # a suite nobody timed yet
TIMES_KEEP_S = 30 * 24 * 60 * 60
WAITS_S = 20                    # who waits this long for the machine lets the next of its lane in, and so does
# Who runs longer than its lane is for; in the general lane, who runs at all. So two whole suites run together at the
# most there, and only when the scheduler finds room for the second (its limits are not looser for this).
OVERRUNS_S = {QUICK: QUICK_LANE_S, LIGHT: 2 * LIGHT_S, GENERAL: 0}
# Seconds of a whole suite in the quick level and in full (desktop, 24/12/2026), until this machine has its own.
SUITE_SECONDS = {
    "scripts": (85, 80), "scheduler": (65, 65), "vertical-ad": (230, 650), "scene3d": (65, 95), "pixelstudio": (155, 350),
    "library": (5, 8), "worker": (25, 25), "animation-composer": (10, 10), "motion-composer": (10, 10),
    "clip-producer": (5, 5), "animation-benchmarks": (5, 5), "core": (15, 15), "api": (70, 420), "animation": (40, 40),
    "animation-render": (5, 5), "frontend": (5, 5), "animation-golden": (390, 390), "animation-transitions": (35, 35),
    "animation-integration": (140, 140), "animation-e2e": (155, 155),
}


def times_path(suite: str, args: list[str], quick: bool) -> Path:
    key = hashlib.sha256(json.dumps(args).encode("utf-8")).hexdigest()[:16]
    return lock_dir() / "times" / f"{suite}-{'rapida' if quick else 'inteira'}-{key}.json"


def known_seconds(suite: str, args: list[str], quick: bool) -> float | None:
    try:
        return float(json.loads(times_path(suite, args, quick).read_text(encoding="utf-8"))["seconds"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


# Physical memory of a .NET build from nothing (measured, 24/12/2026), and of a focused run that compiles nothing before
# this machine has its own numbers. Compiling is most of what such a run uses, so it is told apart.
DOTNET_BUILD_MIB = {"api": 860, "core": 330}
DOTNET_TEST_MIB = 450
DOTNET_BUILD_S = 15             # after a change of some files; it is what best fits the focused runs of 24/12/2026


# --- the DLL of a lane is of the C# there is now ---
#
# MSBuild compiles again only when a source is newer than the DLL. Another agent may save a file while the compiler, which
# has already read it, still works: the DLL comes out newer than the file it does not have, and the folder keeps the old
# code until somebody touches the file (a focused test failed twice with an error already repaired, 24/12/2026). The same
# happens to a file that comes with an old date. So each folder keeps what the sources were when its last build began.

SOURCES_SEEN = "fontes.json"
DOTNET_TESTS = ("ClipForge.Api.Tests", "ClipForge.Core.Tests")


def dotnet_sources(root: Path) -> dict[str, list[int]]:
    """{file of backend/: [date, size]} of what MSBuild compiles."""
    found = {}
    for base, folders, files in os.walk(root / "backend"):
        folders[:] = [f for f in folders if f not in ("bin", "obj")]
        for name in files:
            if name.endswith((".cs", ".csproj", ".props")):
                path = Path(base, name)
                with suppress(OSError):                 # it went away while we looked
                    info = path.stat()
                    found[path.relative_to(root).as_posix()] = [info.st_mtime_ns, info.st_size]
    return found


def outdated_dlls(lane: str, root: Path = ROOT, sources: dict[str, list[int]] | None = None) -> dict[str, Path]:
    """{project: its DLL in obj/} of those MSBuild would take for good and that may not have the C# of now."""
    output = root / DOTNET_OUTPUT / lane
    try:
        seen = json.loads((output / SOURCES_SEEN).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}                                       # a folder of before this file, or half written: all of it again
    old = {}
    for name, now in (dotnet_sources(root) if sources is None else sources).items():
        project = (name.split("/") + [""])[2]           # backend/src|tests/<project>/…; Shared is compiled in both
        for one in DOTNET_TESTS if project == "Shared" else (project,):
            dll = output / "obj" / one / "debug" / f"{one}.dll"
            if one not in old and seen.get(name) != now and dll.is_file() and dll.stat().st_mtime_ns >= now[0]:
                old[one] = dll
    return old


def before_the_build(lane: str, root: Path = ROOT) -> None:
    """Right before MSBuild, by who holds the folder: takes away the DLLs it would wrongly keep, and writes down the sources
    it is going to read. Taken before it reads them, so what is saved from here on is seen as new by the next build."""
    sources = dotnet_sources(root)
    if old := outdated_dlls(lane, root, sources):
        say(f"{', '.join(sorted(old))}: compilo de novo, porque um arquivo mudou durante a última compilação ou veio com data antiga (ou a pasta é de antes desta conferência)")
        for dll in old.values():
            dll.unlink(missing_ok=True)
    stamp = root / DOTNET_OUTPUT / lane / SOURCES_SEEN
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.with_suffix(".tmp").write_text(json.dumps(sources), encoding="utf-8")
    os.replace(stamp.with_suffix(".tmp"), stamp)


def compiles(suite: str, lane: str, root: Path = ROOT) -> bool:
    """Whether a .NET suite has C# newer than what this lane compiled last. The tests of the other suite do not count, and
    neither does what only the other one compiled: each has a copy of every DLL it uses beside its own."""
    if suite not in DOTNET_BUILD_MIB:
        return False
    own, *others = sorted((Path(SUITES[s][0].target).stem for s in DOTNET_BUILD_MIB), key=lambda name: name != Path(SUITES[suite][0].target).stem)
    built = max((p.stat().st_mtime for p in (root / DOTNET_OUTPUT / lane / "bin" / own / "debug").glob("ClipForge.*.dll")), default=0.0)
    for base, folders, files in os.walk(root / "backend"):
        folders[:] = [f for f in folders if f not in ("bin", "obj", *others)]
        for name in files:
            try:
                if name.endswith((".cs", ".csproj", ".props")) and os.stat(os.path.join(base, name)).st_mtime > built:
                    return True
            except OSError:
                return True                         # it went away while we looked
    return any(project not in others for project in outdated_dlls(lane, root))


# --- the memory a request declares (docs/index.html#reserva-de-memoria) ---
#
# The rule and the file are the scheduler's (job_memory.py): the largest of the last 5 peaks and 10%, at most 1.5 times the
# row, and below it from the first measure on, since a request is always the same work (`repeats`). The file is the runner's own, because it has one key per request. The records of `times/` keep only the last run and
# are written by older copies of this runner too, so they only count while a request has no peak here.

def request_memory() -> job_memory.Store:
    return job_memory.Store(lock_dir() / job_memory.FILE, TIMES_KEEP_S)


def memory_key(suite: str, args: list[str], quick: bool, parts: int = 1) -> str:
    """One per request and, for a suite in parts, per number of slots open, which may change along the run. With an
    end-to-end switch on, the same words run other tests."""
    return job_memory.job_key(MACHINE_KIND, suite, times_path(suite, args, quick).stem.removeprefix(f"{suite}-")
                              + (f"-partes-{parts}" if splits(suite, args) else "") + ("-e2e" if e2e_switch_on() else ""))


def record_ram_mib(suite: str, record: dict) -> float | None:
    """The memory of a recorded run; None when it is not there. An older runner kept only what was committed, which is not
    memory in use: one such record of 2,718 MiB made every new request of the ad declare 2,990 to use 414 (25/12/2026)."""
    if suite in DOTNET_BUILD_MIB and record.get("compiled", True):
        return None
    return float(record.get("ramMiB") or 0) or None


def request_peaks(suite: str, args: list[str], quick: bool, parts: int = 1) -> list[float]:
    """What the last runs of this same request took, up to 5; empty when it never ran here."""
    if peaks := request_memory().measures(memory_key(suite, args, quick, parts)):
        return peaks
    if splits(suite, args):
        return []                                   # the record does not say how many parts it is of
    try:
        record = json.loads(times_path(suite, args, quick).read_text(encoding="utf-8"))
        # without a code: of an older runner, which also kept the runs that died at the first line
        used = record_ram_mib(suite, record) if record.get("code") == 0 else None
        return [used] if used else []
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def declared_peaks(suite: str, args: list[str], quick: bool, parts: int = 1) -> list[float]:
    """request_peaks or, when a .NET run has something to compile, the larger of them and of the compiler. Alone in the list:
    one more measure would push the oldest out of the last 5, and it may be the largest."""
    peaks = request_peaks(suite, args, quick, parts)
    return [max(*peaks, DOTNET_BUILD_MIB[suite])] if peaks and compiles(suite, QUICK) else peaks


def keep_peak(suite: str, args: list[str], quick: bool, ram_mib: float, whole: bool, compiled: bool = False, parts: int = 1) -> None:
    """`whole`: every test ran and passed. A failure or an interruption only counts when it took more than all that is known.
    What a .NET run took while it compiled is the compiler's, not the tests'."""
    if ram_mib and not (compiled and suite in DOTNET_BUILD_MIB):
        request_memory().note(memory_key(suite, args, quick, parts), ram_mib, request_row(suite, args, scheduler.load_profile(), parts).ram_mib,
                              whole=whole, suite=suite, args=args)


def warn_over(suite: str, args: list[str], parts: int, ram_mib: float, ticket: str) -> None:
    row = request_row(suite, args, scheduler.load_profile(), parts)
    if text := job_memory.warning(ram_mib, scheduler.reserved_mib(ticket), row.ram_mib, suite):
        say(text)


def focused_ram_mib(suite: str, args: list[str], lane: str) -> float | None:
    """The memory a focused run takes: the most this same request took the last times, else the most that one of the
    suite that renders nothing did, and never less than the compiler when there is something to compile. None when
    nothing is known. A focused run that declared its whole suite waited minutes for 1.6 GB and then used 0.4, and one
    of 4 s that declared the largest of the others waited just the same (23 and 24/12/2026)."""
    same = request_peaks(suite, args, False)
    # for .NET, before any measure: a guess, so never above the row
    guess = min(DOTNET_TEST_MIB, asked_row(suite, args, scheduler.load_profile()).ram_mib / job_memory.MARGIN)
    seen = same or [guess] * (suite in DOTNET_BUILD_MIB)
    if not same:
        prefix = job_memory.job_key(MACHINE_KIND, suite) + "/inteira-"
        others = [entry for key, entry in request_memory().jobs().items()
                  if key.startswith(prefix) and not key.endswith("-e2e")]
        for path in (lock_dir() / "times").glob(f"{suite}-inteira-*.json"):
            with suppress(OSError, ValueError):     # half written
                others.append(json.loads(path.read_text(encoding="utf-8")))
        known = []
        for entry in others:
            with suppress(KeyError, TypeError, ValueError, AttributeError):     # of an older runner
                used = max(entry["peaks"]) if "peaks" in entry else record_ram_mib(suite, entry)
                if used and entry["args"] and used > max(known, default=0) and not may_render({suite: entry["args"]}):
                    known.append(used)
        seen = known or seen
    used = max(seen, default=None)
    return max(used or 0, DOTNET_BUILD_MIB[suite]) if compiles(suite, lane) else used


CPU_FLOOR = 10.0                        # beside other work a run gets less CPU than it would take alone


def focused_cpu_percent(suite: str, args: list[str], renders: bool) -> float | None:
    """The share of the CPU a focused run declares: what this same request used the last time, else, when it renders
    nothing, the most that one of the suite that renders nothing used, with a margin. None when nothing is known. The row
    has the whole suite, parts side by side: two runs of 30 s declared its 52% each and waited 18 minutes with a slot free
    and the CPU at 18%, because the running one had already declared 50% (24/12/2026)."""
    same, seen = None, []
    for path in (lock_dir() / "times").glob(f"{suite}-inteira-*.json"):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            if record["args"] and (used := float(record.get("cpuPercent") or 0)):
                if record["args"] == args:
                    same = used
                elif not renders and not may_render({suite: record["args"]}):
                    seen.append(used)
        except (OSError, ValueError, KeyError, TypeError):
            pass                                    # half written, or of an older runner
    used = same or max(seen, default=None)
    return None if used is None else max(CPU_FLOOR, used * 1.25)


def asked_row(suite: str, args: list[str], profile) -> scheduler.Need:
    """The row of the suite; for a focused run of a suite in parts, what one process takes of it (the golden frames open
    their own)."""
    if not args or suite not in SPLITS:
        return scheduler.resolve_need(MACHINE_KIND, profile, stage=suite)
    return at_once_need(suite, min(golden_jobs(args), SPLITS[suite].parts) if suite == "animation-golden" else 1, profile)


def request_row(suite: str, args: list[str], profile, parts: int = 1) -> scheduler.Need:
    """What the table says of a request, the first guess and the measure of its limit: of the whole suite, with that many
    parts together, or of a focused run."""
    if suite == "animation-integration" and one_browser({suite: args}):
        return ONE_BROWSER_NEED
    return at_once_need(suite, parts, profile) if splits(suite, args) else asked_row(suite, args, profile)


def render_need(suite: str, args: list[str], profile) -> scheduler.Need:
    """What a focused run that renders for real declares: one part of the suite, since it is one process after the other,
    until this same request went to the end here. Another request says nothing: the next file may render something larger.
    A run of 30 s waited 332 for the memory of the whole suite (24/12/2026)."""
    row = asked_row(suite, args, profile)
    return replace(row, ram_mib=job_memory.reservation(row.ram_mib, declared_peaks(suite, args, False), repeats=True))


def keep_seconds(suite: str, args: list[str], quick: bool, seconds: float, code: int, commit_mib: float = 0.0,
                 ram_mib: float = 0.0, compiled: bool = False, cpu_percent: float = 0.0, parts: int = 1,
                 slots: dict[int, tuple[float, bool]] | None = None) -> None:
    """How long this same request took, and the memory (keep_peak has its own rule for a failure), of a suite in parts by
    the slots that were open (Peaks.by_slots). The time of a failure only counts when it is longer than what is known or,
    before that, than the first guess: one that stops at the first line says nothing. Only the queue uses it, so a write
    that fails is no error."""
    for at_once, (used, throughout) in (slots or {parts: (ram_mib, True)}).items():
        keep_peak(suite, args, quick, used, throughout and not code, compiled, at_once)
    if code and seconds < (known_seconds(suite, args, quick) or expected_seconds({suite: args}, quick)):
        return
    path = times_path(suite, args, quick)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        for old in path.parent.iterdir():
            if time.time() - old.stat().st_mtime > TIMES_KEEP_S:
                old.unlink(missing_ok=True)
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(json.dumps({"seconds": round(seconds, 1), "args": args, "commitMiB": round(commit_mib),
                                         "ramMiB": round(ram_mib), "compiled": compiled, "code": code,
                                         "cpuPercent": round(cpu_percent, 1)}), encoding="utf-8")
        os.replace(temporary, path)
    except OSError:
        pass


def part_seconds_path(suite: str, quick: bool) -> Path:
    return lock_dir() / "times" / f"partes-{suite}-{'rapida' if quick else 'inteira'}.json"


def part_seconds(suite: str, quick: bool) -> dict[str, float]:
    """What each file or class of a suite in parts took the last time it passed here."""
    try:
        return {str(unit): float(s) for unit, s in json.loads(part_seconds_path(suite, quick).read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def keep_part_seconds(suite: str, quick: bool, seconds: dict[str, float]) -> None:
    """Only the balance uses it, so a write that fails is no error."""
    path = part_seconds_path(suite, quick)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(json.dumps({unit: round(s, 2) for unit, s in seconds.items()}), encoding="utf-8")
        os.replace(temporary, path)
    except OSError:
        pass


# One set of golden frames nobody timed here, and one frame of a review with --frames (desktop, 24/12/2026: the sets
# took from 3 to 23 s, and 0.5 to 0.6 s a frame). The table has the 390 s of all of them, for any request that was new.
GOLDEN_SET_S = 12
GOLDEN_FRAME_S = 0.6


def option_values(args: list[str], option: str) -> list[str]:
    """What a program of kind `script` gets in an option, its commas apart."""
    return [value for i, arg in enumerate(args[:-1]) if arg == option for value in args[i + 1].split(",") if value]


def golden_jobs(args: list[str]) -> int:
    value = next(iter(option_values(args, "--jobs")), "1")
    return min(max(int(value), 1), 8) if value.isdecimal() else 1


def golden_seconds(args: list[str]) -> float | None:
    """The sum of the sets of --suite, each by what it took alone; None when the request is of all of them."""
    names = list(dict.fromkeys(option_values(args, "--suite")))
    if frames := option_values(args, "--frames"):
        return max(3.0, len(frames) * GOLDEN_FRAME_S) if names else None
    alone = [known_seconds("animation-golden", ["--suite", name], False) or GOLDEN_SET_S for name in names]
    return max(sum(alone) / golden_jobs(args), max(alone)) if alone else None


# --- what a focused run nobody made before should take: the tests it chooses, each by what it took the last time ---
#
# One of 404 s went in as one of 30 (24/12/2026): every request that was new counted the same.

START_S = {"dotnet": 8, "pytest": 2, "node": 1}         # the program itself, before the first test and after the last
AT_ONCE = {"dotnet": 2, "node": max(1, (os.cpu_count() or 2) - 1)}      # classes (xunit.runner.json) and files run together


def tests_path(suite: str) -> Path:
    return lock_dir() / "times" / f"testes-{suite}.json"


def known_tests(suite: str, quick: bool = False) -> dict[str, tuple[float, bool, str]]:
    """{test: (seconds, whether it has the `render` mark, its file or class)}. Of a file or class with no test timed by
    itself yet, what it took as a whole in the last run in parts."""
    try:
        found = {str(test): (float(took[0]), bool(took[1]), time_limit.split_name(test)[0]) for test, took in json.loads(tests_path(suite).read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, AttributeError, TypeError, IndexError):
        found = {}
    timed, by_method = {group for *_, group in found.values()}, SPLITS[suite].by_method if suite in SPLITS else ()
    for level in (quick, not quick):
        for unit, seconds in part_seconds(suite, level).items():
            owner = unit.rpartition(".")[0]
            group = owner if not time_limit.is_file(unit) and owner.rpartition(".")[2] in by_method else unit
            if group not in timed:
                found.setdefault(unit, (seconds, False, group))
    return found


def keep_test_seconds(suite: str, timed: list[time_limit.Timed], whole: bool) -> None:
    """What each test that passed took, for the next request that chooses it. The whole suite forgets the tests that are
    gone. Only the queue uses it, so a write that fails is no error."""
    now = {test.test: [round(sum(test.cases.values()), 3), test.kind == time_limit.RENDER]
           for test in timed if not test.failed and not test.skipped}
    if not now:
        return
    path = tests_path(suite)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(lock_dir() / "testes.lock", "a+b") as handle:             # two lanes may end together
            for _ in range(100):
                if jq._try_lock(handle):
                    break
                time.sleep(0.02)
            else:
                return
            try:
                try:
                    before = {} if whole else json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    before = {}
                temporary = path.with_suffix(f".{os.getpid()}.tmp")
                temporary.write_text(json.dumps({**before, **now}, ensure_ascii=False), encoding="utf-8")
                os.replace(temporary, path)
            finally:
                jq._unlock(handle)
    except OSError:
        pass


def choice(expression: str, words: str, leaf):
    """(test -> whether the expression chooses it, its positive conditions) of a filter of `dotnet test` or a `-k` of
    pytest. `words` splits it; `leaf(text)` gives (test -> bool, whether it is positive). None when it does not parse."""
    leaves, python, negated = [], [], False
    for token in re.findall(words, expression):
        token = token.strip()
        if token in ("(", ")", "and", "or", "not", "|", "&"):
            python.append({"|": "or", "&": "and"}.get(token, token))
            negated = token == "not"
        elif token:
            holds, positive = leaf(token)
            python.append(f"v[{len(leaves)}]")
            leaves.append((holds, positive and not negated))
            negated = False
    try:
        rule = compile(" ".join(python), "filtro", "eval")      # only our own words: v[n], and, or, not, parentheses
    except (SyntaxError, ValueError):
        return None
    return (lambda test: bool(eval(rule, {"__builtins__": {}}, {"v": [holds(test) for holds, _ in leaves]})),
            [holds for holds, positive in leaves if positive])


def dotnet_choice(expression: str, known: dict, root: Path):
    def leaf(text: str):
        said = re.match(r"(\w+)\s*(!=|!~|=|~)(.*)", text)
        name, how, value = said.groups() if said else ("FullyQualifiedName", "~", text)
        value, positive = value.strip().lower(), not how.startswith("!")
        if name == "Category":
            render = lambda test: known[test][1] or time_limit.dotnet_kind(time_limit.Timed(*time_limit.split_name(test)), root) == time_limit.RENDER
            return (lambda test: (value == "render" and render(test)) == positive), False
        part = {"Name": lambda test: test.rpartition(".")[2], "ClassName": lambda test: test.rpartition(".")[0]}.get(name, lambda test: test)
        same = (lambda text_: text_ == value) if how.endswith("=") else (lambda text_: value in text_)
        return (lambda test: same(part(test).lower()) == positive), positive
    return choice(expression, r"[()|&]|[^()|&]+", leaf)


def chosen_tests(step: Step, args: list[str], known: dict[str, tuple[float, bool, str]], root: Path) -> tuple[set[str], bool]:
    """(the known tests that a focused run of this step chooses, whether every condition of it is known)."""
    tests, sure = set(known), True

    def only(found) -> None:
        nonlocal tests, sure
        if found is None:
            tests, sure = set(), False
            return
        holds, positive = found
        sure = sure and all(any(one(test) for test in known) for one in positive)
        tests = {test for test in tests if holds(test)}

    if step.kind == "dotnet":
        at = args.index("--filter") + 1 if "--filter" in args[:-1] else 0
        if at:
            only(dotnet_choice(args[at], known, root))
        if step.filter:
            only(dotnet_choice(step.filter, known, root))
        return tests, sure and bool(tests)
    args, _ = focus(step, args, root)
    places, value_of = [], ""
    for arg in args:
        option, _, value = arg.partition("=")
        if value_of == "-k":
            only(choice(arg, r"[()]|[^\s()]+", lambda word: ((lambda test: word.lower() in test.lower()), True)))
        elif value_of == "-m":
            only(choice(arg, r"[()]|[^\s()]+", lambda word: ((lambda test: word == "render" and known[test][1]), False)))
        elif option == "--test-name-pattern" and value:
            try:
                pattern = re.compile(value)
                only((lambda test: bool(pattern.search(time_limit.split_name(test)[1].replace(" > ", " "))), []))
            except re.error:
                sure = False
        elif not value_of and not arg.startswith("-"):
            places.append(re.sub(r"\[.*", "", ("" if step.cwd == "." else step.cwd + "/") + arg).rstrip("/"))
        value_of = arg if arg in _VALUE_OPTIONS and arg != "-s" else ""
    if places:
        inside = lambda place, test: test == place or test.startswith((place + "::", place + "/"))
        sure = sure and all(any(inside(place, test) for test in known) for place in places)
        tests = {test for test in tests if any(inside(place, test) for place in places)}
    return tests, sure and bool(tests)


def seconds_by_test(suite: str, args: list[str], quick: bool, root: Path = ROOT) -> tuple[float, bool]:
    """(what the tests that a focused run chooses take, whether all of them are known)."""
    known, total, sure = known_tests(suite, quick), 0.0, False
    for step in SUITES.get(suite, ()):
        if not step.tests or step.kind not in START_S or not meant_for(step, args, root):
            continue
        tests, all_known = chosen_tests(step, args, known, root)
        groups: dict[str, float] = {}
        for test in tests:
            seconds, _, group = known[test]
            groups[group] = groups.get(group, 0.0) + seconds
        # classes of xUnit and files of node run side by side, never faster than the longest one
        together = max(sum(groups.values()) / AT_ONCE.get(step.kind, 1), max(groups.values(), default=0.0))
        total, sure = total + START_S[step.kind] + together, sure or all_known
    return total, sure


def guess_seconds(suite: str) -> float:
    """A focused run of tests nobody timed: as long as the longer quarter of the focused runs of its suite,
    when there are some to tell, and never less than a file."""
    took = []
    for path in (lock_dir() / "times").glob(f"{suite}-inteira-*.json"):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            took += [float(record["seconds"])] if record["args"] else []
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return max(UNKNOWN_FOCUS_S, sorted(took)[len(took) * 3 // 4] if len(took) > 3 else 0.0)


def foresee(suite: str, args: list[str], quick: bool, root: Path = ROOT) -> tuple[float, bool]:
    """(how long the run should take, whether that is only a guess): the last time of the same request, else the sum of the
    tests it chooses, else what is known of the suite."""
    known = known_seconds(suite, args, quick)
    building = DOTNET_BUILD_S if suite in DOTNET_BUILD_MIB and all(compiles(suite, folder) for folder in LANES) else 0
    whole = SUITE_SECONDS.get(suite, (UNKNOWN_SUITE_S,) * 2)[0 if quick else 1]
    if known is not None:
        return known, False
    if suite == "animation-golden" and (golden := golden_seconds(args)) is not None:
        return golden, False
    if not args:
        return whole, False
    seconds, sure = seconds_by_test(suite, args, quick, root)
    if sure:
        return seconds + building, False
    if renders_for_real({suite: args}, root) and not names_one_test(args):
        return whole, True
    return max(min(guess_seconds(suite), whole), seconds + building), True


def expected_seconds(plan: dict[str, list[str]], quick: bool, root: Path = ROOT) -> float:
    return sum(foresee(suite, args, quick, root)[0] for suite, args in plan.items())


def only_a_guess(plan: dict[str, list[str]], quick: bool, root: Path = ROOT) -> bool:
    return any(foresee(suite, args, quick, root)[1] for suite, args in plan.items())


def names_one_test(args: list[str]) -> bool:
    """Whether the arguments point at tests by name, not at a file or a class of them."""
    return any("::" in arg or arg == "-k" or arg.startswith("--test-name-pattern") for arg in args)


def light_ram_mib(plan: dict[str, list[str]], seconds: float, root: Path = ROOT) -> float | None:
    """What a light run declares, or None when the run is not light: a focused one, of seconds, that renders nothing
    and is known to be small. What was never seen counts as the largest of its suite."""
    if seconds > LIGHT_S or not all(plan.values()) or may_render(plan, root):
        return None
    stages, profile = scheduler.load_table()[MACHINE_KIND]["stages"], scheduler.load_profile()
    used = [focused_ram_mib(suite, args, LIGHT) or (asked_row(suite, args, profile).ram_mib if suite in stages else LIGHT_RAM_MIB)
            for suite, args in plan.items()]
    declared = round(max(used, default=0) * job_memory.MARGIN)
    return declared if declared <= LIGHT_RAM_MIB else None


def lane_of(plan: dict[str, list[str]], seconds: float, root: Path = ROOT) -> tuple[str, bool]:
    """(lane, whether the run passes ahead of the longer ones in it)."""
    if light_ram_mib(plan, seconds, root) is not None:
        return LIGHT, seconds <= LIGHT_S / 2
    # tests asked by name are a few, even of a file marked `render`: 3 of seconds waited 20 minutes behind whole suites
    few = all(names_one_test(args) for args in plan.values()) and not RENDER_SUITES & set(plan) and not end_to_end(plan, root)
    if seconds <= QUICK_LANE_S and (few or not renders_for_real(plan, root)):
        return QUICK, seconds <= QUICK_FIRST_S
    return GENERAL, seconds <= GENERAL_FIRST_S


def lane_queue(lane: str, directory: Path | None = None) -> Path:
    base = directory or lock_dir()
    return base / "queue" if lane == GENERAL else base / lane / "queue"


# What two lanes would write or read at once in the same checkout: (suite step that writes it, suites that read it).
SHARED_OUTPUT = {"animation": {"animation", "animation-e2e", "library"}, "frontend": set()}


@contextmanager
def shared_output(suite: str, step: Step, poll: float = 0.5):
    """The build of animation/dist and of frontend/dist is alone; who reads the folder shares it. The other lane
    already runs, with its own place in the machine, so this wait always ends."""
    writes = step.kind == "npm" and step.target == "build" and step.cwd in SHARED_OUTPUT
    names = [step.cwd] if writes else [name for name, readers in SHARED_OUTPUT.items() if suite in readers]
    if not names:
        yield
        return
    folder = lock_dir() / "outputs"
    folder.mkdir(parents=True, exist_ok=True)
    checkout = hashlib.sha256(str(ROOT).lower().encode("utf-8")).hexdigest()[:16]
    with open(folder / f"{checkout}-{names[0]}.lock", "a+b") as handle:
        said = False
        while not (jq._try_lock(handle) if writes else jq.try_lock_shared(handle)):
            if not said:
                say(f"{suite}: esperando a outra rodada largar {names[0]}/dist")
                said = True
            time.sleep(poll)
        try:
            yield
        finally:
            (jq._unlock if writes else jq.unlock_shared)(handle)


OUT_OF_THE_LANE = "fora-da-faixa"
# Runs of the quick lane that may wait for the machine out of it, besides the one place that every lane has. With that
# place alone, one that waited for 33 minutes and then ran for 8 kept the next two in the lane, 20 minutes each, and all
# the short ones behind them (24/12/2026). They hold nothing while they wait: the slots of the machine limit who runs.
# The general lane has none: its next whole suite is told what passed meanwhile, and joins the deliveries of the others.
WAITERS_OUT = {QUICK: 4}


class LaneTicket(str):
    """The ticket of a lane, with what gives the lane to the next run (None inside the turn of another run)."""
    let_go = None


@contextmanager
def lane_for_who_waits(ticket: str, lane: str, description: str, poll: float = 1.0):
    """Around what a run does in its lane: when it waits for the machine longer than WAITS_S, or runs longer than
    OVERRUNS_S, the lane goes to the next one and this run goes on with the place it has in the machine, which decides
    what runs together. A run of 47 s that needed 1.8 GB held the lane for 6 minutes, in front of one that would have
    fitted; and in the general lane six runs waited 20 minutes with half of the memory free (24/12/2026). One run at a time
    out of each lane, and those of WAITERS_OUT that still wait; and only when somebody waits for something else: the same
    request waits for this one and reuses it. Yields what tells whether the machine was given."""
    clock = {"since": time.monotonic(), "running": False}

    def machine_given(running: bool) -> None:
        clock.update(since=time.monotonic(), running=running)

    let_go = getattr(ticket, "let_go", None)
    if let_go is None:
        yield machine_given
        return
    queue, done = lane_queue(lane), threading.Event()
    folder = queue.parent / OUT_OF_THE_LANE

    def a_place(running: bool):
        """The open and locked file of a free place out of the lane, or None. Who waits leaves for last the one place that
        serves who runs too, and that older copies of this file know."""
        extra = [] if running else [f"-{n}" for n in range(2, 2 + WAITERS_OUT.get(lane, 0))]
        for name in (*extra, ""):
            handle = open(folder.parent / f"{OUT_OF_THE_LANE}{name}.lock", "a+b")
            if jq._try_lock(handle):
                return handle
            handle.close()
        return None

    def watch() -> None:
        while not done.wait(poll):
            running, limit = clock["running"], OVERRUNS_S[lane] if clock["running"] else WAITS_S
            if time.monotonic() - clock["since"] < limit or not any(
                    t.name != ticket and jq._description(t, 10000) != " ".join(description.split()) for t in jq.live_tickets(queue)):
                continue
            folder.mkdir(parents=True, exist_ok=True)
            if (place := a_place(running)) is None:
                continue
            with place:
                try:
                    # the ticket goes on existing here: a run that one of our tests starts still finds its parent
                    with open(folder / ticket, "w+", encoding="utf-8") as mine:
                        mine.write(" ".join(description.split()))       # for --status; before the lock, which moves to its far offset
                        mine.flush()
                        jq._try_lock(mine)
                        why = f"{'passei' if running else 'espero a máquina há mais'} de {limit:.0f} s: " if limit else ""
                        say(f"{why}a {LANES[lane]} vai para o próximo, e eu sigo com o meu lugar na fila da máquina")
                        let_go()
                        done.wait()
                        jq._unlock(mine)
                    (folder / ticket).unlink(missing_ok=True)
                finally:
                    jq._unlock(place)
            return

    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    try:
        yield machine_given
    finally:
        done.set()
        thread.join(timeout=10)


def lane_status(lane: str) -> None:
    """The lane, and what each run that has its turn or has left it waits for in the machine."""
    queue, now = lane_queue(lane), time.time_ns()
    jq.status(queue, f"suítes de teste, {LANES[lane]}")
    machine = scheduler.scheduler_dir() / "queue"
    jobs = {job.ticket.pid: job for job in scheduler.live_jobs(machine)}

    def in_the_machine(ticket) -> str:
        if (job := jobs.get(ticket.pid)) is None:
            return "sem trabalho na máquina neste momento"
        return "rodando" if job.state == "running" else f"espera a máquina: {(job.info or {}).get('waitReason') or 'ainda sem motivo'}"

    has_the_turn = (jq.read_running(queue) or {}).get("ticket")
    for ticket in jq.live_tickets(queue) if queue.exists() else []:
        if ticket.name == has_the_turn:
            say(f"tem a vez, pid {ticket.pid}: {in_the_machine(ticket)}")
    for path in sorted((queue.parent / OUT_OF_THE_LANE).glob("*.ticket")):
        if not jq._is_stale(path, now):                                 # left by a run that was killed
            ticket = jq.parse_ticket(path)
            what = jq._description(ticket, 160)
            if what == "?" and ticket.pid in jobs:                      # an older copy writes no description
                what = jobs[ticket.pid].describe(160)
            say(f"cedeu a faixa, há {(now - ticket.enqueued_ns) / 1e9:.0f} s, pid {ticket.pid}: {what} — {in_the_machine(ticket)}")


@contextmanager
def output_folder(suite: str, lane: str, poll: float = 0.5, wait: bool = True):
    """The name of the folder this suite writes in: the lane's, or a second one while a run that left the lane still
    uses it. A build never writes over DLLs that a test process has open. The .NET suites share one, and take first the
    folder, of any lane, where there is nothing to compile. None when all are taken and it is not to `wait`."""
    group = "dotnet" if any(step.kind == "dotnet" for step in SUITES[suite]) else suite
    # a program of kind `script` writes where it wants: never two of them in one checkout
    names = (lane,) if any(step.kind == "script" for step in SUITES[suite]) else (lane, f"{lane}-2")
    if suite in DOTNET_BUILD_MIB:
        ready = {name: not compiles(suite, name) for other in (lane, *LANES) for name in (other, f"{other}-2")}
        names = sorted((name for name in ready if ready[name] or name in names), key=lambda name: not ready[name])
    folder = lock_dir() / "outputs"
    folder.mkdir(parents=True, exist_ok=True)
    checkout = hashlib.sha256(str(ROOT).lower().encode("utf-8")).hexdigest()[:16]
    while True:
        for name in names:
            with open(folder / f"{checkout}-{group}-{name}.lock", "a+b") as handle:
                if jq._try_lock(handle):
                    try:
                        yield name
                    finally:
                        jq._unlock(handle)
                    return
        if not wait:
            yield None
            return
        time.sleep(poll)


# --- what does not compile is said before the queue ---

BUILD_WAIT_S = 120              # for the compiler of another run; after this, it compiles in its turn, as before
# suite: (folder, what tsc is asked). The type check that starts its build (about 1 s), so only for the whole suite
TYPES_FIRST = {"animation": ("animation", ["-p", "tsconfig.json"]), "animation-e2e": ("animation", ["-p", "tsconfig.json"]),
               "frontend": ("frontend", ["-b", "--noEmit"])}


def may_compile_now(ram_mib: float) -> bool:
    """Never beside a measurement, nor when the memory of the compiler would not fit in the machine."""
    if scheduler.measure_lock_holder() is not None:
        return False
    profile = scheduler.load_profile()
    running = [job.need(profile) for job in scheduler.live_jobs(scheduler.scheduler_dir() / "queue") if job.state == "running"]
    nobody = scheduler.Need(0, False, 0.0, 0.0, 0.0)
    return scheduler.admission(scheduler.Need(0, False, ram_mib, 0.0, 0.0), running or [nobody], scheduler.usage_reader(profile)(), profile)[0]


@contextmanager
def only_compiler():
    """One run at a time compiles ahead of the queue, in the whole machine. Gives False when it waited too long."""
    lock_dir().mkdir(parents=True, exist_ok=True)
    limit, told = time.monotonic() + BUILD_WAIT_S, False
    with open(lock_dir() / "compila.lock", "a+b") as handle:
        while not (got := jq._try_lock(handle)) and time.monotonic() < limit:
            if not told:
                say("espero a compilação de outra rodada, antes de entrar na fila")
                told = True
            time.sleep(0.5)
        try:
            yield got
        finally:
            if got:
                jq._unlock(handle)


def compile_first(plan: dict[str, list[str]], lane: str, env: dict[str, str], ram_mib: int, root: Path = ROOT) -> dict[str, int]:
    """{suite: code} of the suite that does not compile, found out before the run asks for its turn: an error of C# used to
    come after the whole queue (24/12/2026). At the low priority of every step, with two processes. What it compiles stays
    in the folder where the tests will look for it, so nothing is compiled twice."""
    for name, args in plan.items():
        if name in TYPES_FIRST and not args:
            folder, options = TYPES_FIRST[name]
            tsc = root / folder / "node_modules" / "typescript" / "bin" / "tsc"
            if tsc.is_file() and (code := run_process([shutil.which("node") or "node", str(tsc), *options], root / folder, env, ram_mib, Peaks())):
                return {name: code}
    for name, args in plan.items():
        if name not in DOTNET_BUILD_MIB or "--artifacts-path" in args or "--no-build" in args:
            continue
        with only_compiler() as alone, output_folder(name, lane, wait=False) if alone else nullcontext() as folder:
            if folder is None or not compiles(name, folder) or not may_compile_now(DOTNET_BUILD_MIB[name]):
                continue
            say(f"{name}: compilo antes de entrar na fila")
            before_the_build(folder, root)
            code = run_process(["dotnet", "build", SUITES[name][0].target, "-m:2", "-v:q", "--nologo", "--artifacts-path", str(root / DOTNET_OUTPUT / folder)],
                               root, env, ram_mib, Peaks())
            if code:
                return {name: code}
    return {}


FIRST_ENV = "CLIPFORGE_RUN_TESTS_FIRST"     # 1: for who is repairing the tests, by the user's order and while it lasts
FIRST_LABEL = "[com prioridade]"
DELIVERY_ENV = "CLIPFORGE_TEST_DELIVERY"    # the file where --alone tells the runner of the copy what it put there


def first_place(queue: Path) -> int | None:
    """The seniority that puts a short run ahead of the other short ones that wait. Never ahead of the oldest long one:
    after jobqueue.MAX_SHORT_BYPASS passes the queue goes by seniority, and that is what gives the long one its turn."""
    running = (jq.read_running(queue) or {}).get("ticket")
    waiting = [t for t in jq.live_tickets(queue) if t.name != running]
    long = min((t.seniority_ns for t in waiting if t.priority == jq.LONG), default=None)
    shorts = min((t.seniority_ns for t in waiting if t.priority == jq.SHORT), default=None)
    return None if shorts is None else max(shorts - 1, 0 if long is None else long + 1)


@contextmanager
def test_turn(description: str, short: bool, lane: str = GENERAL, directory: Path | None = None, poll: float = 2.0,
              first: bool = False, asked_ns: int | None = None, leave=None):
    """One test run at a time in each lane. A run started by a test of a run that holds a turn goes on inside it
    (it would wait for its own parent for ever). `first`: see FIRST_ENV; who runs is not interrupted.
    `asked_ns` keeps the place of a run that left the queue and came back; `leave`: see jobqueue.fifo_turn."""
    queue = lane_queue(lane, directory)
    if scheduler.measuring_tree() is not None:
        # measured (scheduler.py --measure): a run that holds this queue may be waiting for the machine,
        # that is, for this measurement to end
        yield ""
        return
    held = os.environ.get(HELD_ENV, "").strip()
    for any_lane in LANES if held and jq._TICKET_RE.match(held) else ():
        queue_of = lane_queue(any_lane, directory)
        for ticket in (queue_of / held, queue_of.parent / OUT_OF_THE_LANE / held):
            if ticket.is_file() and not jq._is_stale(ticket, time.time_ns()):
                yield LaneTicket(held)
                return
    with jq.fifo_turn(queue, description, poll=poll, label="run_tests" if lane == GENERAL else f"run_tests: {LANES[lane]}",
                      priority=jq.SHORT if short or first else jq.LONG,
                      seniority_ns=first_place(queue) if first else asked_ns, leave=leave) as turn:
        ticket = LaneTicket(turn.ticket)
        ticket.let_go = turn.let_go
        yield ticket


@contextmanager
def try_heavy_lock():
    """heavy-measure.lock, without waiting: the pid the children may treat as its holder, or None when someone
    else has it. Yields the measurement around this run when there is one (it already covers the children)."""
    outer = scheduler.measuring_tree()
    if outer is not None:
        yield outer
        return
    path = scheduler.measure_lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    except FileExistsError:
        yield None
        return
    record = {"owner": "run_tests", "pid": os.getpid(), "startedAt": datetime.now().astimezone().isoformat(timespec="milliseconds")}
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(record) + "\n")
    try:
        yield os.getpid()
    finally:
        if scheduler._read_measure_lock() == record:        # never the lock of whoever came after
            scheduler._try_delete(path, attempts=50)


def wait_heavy_lock_free(poll: float = 2.0) -> None:
    """Wait, holding nothing of the machine, until nobody else has heavy-measure.lock."""
    said = None
    while scheduler.measuring_tree() is None and (holder := scheduler._read_measure_lock()) is not None:
        if scheduler.reclaim_lock(scheduler.measure_lock_path(), holder):
            continue
        if holder != said:
            say(f"esperando a trava de medição pesada ({holder.get('owner', '?')}, pid {holder.get('pid', '?')}); se o dono "
                f"morreu e ela não sair, apague {scheduler.measure_lock_path()}")
            said = holder
        time.sleep(poll)


@contextmanager
def heavy_place(description: str, stage: str | None = None, poll: float = 2.0, **need):
    """(machine ticket, pid that holds heavy-measure.lock) for the tests that take that lock themselves (golden
    frames, renderer integration, lint end to end). A test must not wait for it inside the machine turn: its
    holder may be waiting for the machine to get quiet, and the two would wait for each other. So the runner
    takes it for them, only once the machine is its own and without waiting; when someone else has it, the
    machine is given back before waiting. The children get the pid in CLIPFORGE_HEAVY_MEASURE_HELD."""
    while True:
        wait_heavy_lock_free(poll)
        with machine_place(description, stage, **need) as place, try_heavy_lock() as pid:
            if pid is not None:
                yield place, pid
                return
        say("a trava de medição pesada foi tomada por outro: devolvi a máquina e volto à fila")


# --- reuse of a result that passed (docs/index.html#fila-recursos, «Suítes de teste») -------------
#
# One hash of the whole tree, not one per suite: the suites read far outside their folders (the Skill checker
# reads the docs, xUnit runs the Python scripts, the ad reads the animation), and a dependency forgotten in a
# list would turn into a false «ok».

REUSE_MAX_AGE_S = 24 * 60 * 60      # what the key cannot see (fonts, drivers, system updates) gets a day at most
# the code running, not the files of later
RUNNER_SHA = hashlib.sha256(b"".join(Path(file).read_bytes() for file in (__file__, suite_parts.__file__, time_limit.__file__))).hexdigest()
# Variables that change at every run or shell and never what a test does. The RAM ceiling is in the key itself.
NEUTRAL_ENV = {LOCK_DIR_ENV, HELD_ENV, RAM_ENV, FIRST_ENV, DELIVERY_ENV, "CLIPFORGE_TEST_DESELECTED", suite_parts.RECORD_ENV, scheduler.HELD_ENV, scheduler.MEASURE_HELD_ENV,
               scheduler.LABEL_ENV, scheduler.CLASS_ENV, "CLIPFORGE_LOCK_OWNER"}
ENV_PREFIXES = ("CLIPFORGE_", "PYTHON", "PYTEST_", "NODE_", "NPM_CONFIG_", "DOTNET_", "MSBUILD", "VSTEST", "NUGET_", "ASPNETCORE_")
ENV_NAMES = {"CI", "TZ", "LANG", "LC_ALL", "CHROME_PATH"}
BROWSERS = tuple(f"C:/Program Files{x86}/{app}.exe" for x86 in ("", " (x86)")
                 for app in ("Google/Chrome/Application/chrome", "Microsoft/Edge/Application/msedge"))
# Ignored by Git and either rebuilt from the tree by the suite that uses it or never read by a test.
GENERATED = {"node_modules", "bin", "obj", "__pycache__", ".pytest_cache", "artifacts", ".venv", ".venv-narration",
             ".cache", ".vs", ".vscode", ".idea", "data", "Clips", "videos", "pacotes"}
DIST = "animation/dist"             # ignored, and read by suites that do not build it
REBUILDS_DIST = {"animation"}       # its first step builds it: the old content does not matter
# Written by the `frontend` suite itself and read by no test (test_run_tests.py looks for one): dated in the key, it
# threw away every result that had passed, at each run of that suite.
WRITTEN_ONLY = ("frontend/dist",)


@dataclass(frozen=True)
class TreeState:
    """What the tests can see of the checkout. `content` and `dist` go to the key; `stamps` (size and time of every
    file) only tells whether something was written during a run, even if it was put back."""
    content: str
    dist: str
    stamps: str


def tree_state(root: Path = ROOT) -> TreeState | None:
    """None when it cannot be read whole (not a Git checkout, a file in use): then nothing is reused."""
    content, dist, stamps = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()

    def add(name: str, digest, path: Path) -> None:
        # the bytes on disk, not `git diff`: that one hides line endings and files marked assume-unchanged
        info = path.stat()
        digest.update(f"{name}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode("utf-8"))
        stamps.update(f"{name}\0{info.st_size}\0{info.st_mtime_ns}\n".encode("utf-8"))

    try:
        # HEAD, the index, what differs from both and the new files; then the content of every one of them
        for part in (git_lines(root, "rev-parse", "HEAD"), git_lines(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")):
            content.update("\0".join(part).encode("utf-8") + b"\n")
        for name in sorted(set(git_lines(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"))):
            path = root / name
            if path.is_file():
                add(name, content, path)
            else:                                           # deleted, or another checkout inside this one
                content.update(f"{name}\0-\n".encode("utf-8"))
        ignored = git_lines(root, "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory")
        for name in sorted(ignored):
            path = root / name
            if GENERATED & set(Path(name).parts) or name.rstrip("/") in WRITTEN_ONLY:
                continue
            # a voice, a model, a recording: too large to read each time, dated instead
            for file in sorted(path.rglob("*")) if path.is_dir() else [path]:
                inside = file.relative_to(root)
                if file.is_file() and not GENERATED & set(inside.parts) \
                        and not any(inside.is_relative_to(folder) for folder in (DIST, *WRITTEN_ONLY)):
                    info = file.stat()
                    content.update(f"{inside}\0{info.st_size}\0{info.st_mtime_ns}\n".encode("utf-8"))
        for file in sorted((root / DIST).rglob("*")):
            if file.is_file():
                dist.update(f"{file.relative_to(root)}\0{hashlib.sha256(file.read_bytes()).hexdigest()}\n".encode("utf-8"))
        for lock in sorted(git_lines(root, "ls-files", "-z", "--", "*package-lock.json")):
            installed = (root / lock).parent / "node_modules" / ".package-lock.json"      # what npm really installed
            content.update(f"{lock}\0{hashlib.sha256(installed.read_bytes()).hexdigest() if installed.is_file() else '-'}\n"
                           .encode("utf-8"))
    except (OSError, subprocess.CalledProcessError):
        return None
    return TreeState(content.hexdigest(), dist.hexdigest(), stamps.hexdigest())


def _file_identity(path: str | Path | None) -> list | None:
    try:
        info = Path(path).stat()
        return [str(path), info.st_size, info.st_mtime_ns]
    except (OSError, TypeError):
        return None


def _answer(*cmd: str) -> str:
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"sem resposta: {type(error).__name__}"
    return f"{done.returncode} {done.stdout.decode('utf-8', 'replace').strip()}"


def tools_identity(python: str | None, env: dict[str, str]) -> dict:
    """Everything outside the tree that decides what a test does here: machine, tools and variables."""
    packages = ("import sys, importlib.metadata as m; print(sys.version); "
                "print(sorted({f\"{d.metadata['Name']}=={d.version}\" for d in m.distributions()}))")
    programs = [shutil.which(name) for name in ("node", "npm", "dotnet", "ffmpeg", "ffprobe", "git")]
    shell = Path.home() / ".cache" / "clipforge" / "chrome-headless-shell" / "browser.json"
    return {"runner": RUNNER_SHA, "root": str(ROOT), "machine": [platform.node(), platform.platform(), os.cpu_count()],
            "python": [_file_identity(python), _answer(python, "-c", packages) if python else None],
            "node": _answer(shutil.which("node") or "node", "--version"),
            "dotnet": _answer(shutil.which("dotnet") or "dotnet", "--version"),
            "programs": [_file_identity(p) for p in (*programs, *BROWSERS, os.environ.get("CHROME_PATH"), shell)],
            "env": {k: v for k, v in sorted(env.items())
                    if (k.upper().startswith(ENV_PREFIXES) or k.upper() in ENV_NAMES) and k.upper() not in NEUTRAL_ENV}}


def reusable_args(args: list[str]) -> bool:
    """Whether the focused arguments only choose tests of this tree. Anything else (a report to write, `-s` to look
    at the output, `--lf`, which reads the last run, a file outside the tree) always runs."""
    value_next = False
    for arg in args:
        if value_next:
            value_next = False
        elif arg in ("-k", "-m", "--filter"):
            value_next = True
        elif arg.startswith("-"):
            if arg not in ("-q", "-v", "-vv", "-x") and not arg.startswith("--test-name-pattern="):
                return False
        elif Path(arg.partition("::")[0]).is_absolute() or ".." in Path(arg.partition("::")[0]).parts:
            return False
    return True


class Reuse:
    """The results that passed, one small file per key under lock_dir()/passed. Never keeps a value of the
    environment, only the hash of the key."""

    def __init__(self, identity: dict, quick: bool, ram_mib: int, read: bool, write: bool, directory: Path | None = None):
        self.identity, self.quick, self.ram_mib = identity, quick, ram_mib
        self.read, self.write = read, write
        self.directory = directory or lock_dir() / "passed"

    def path(self, suite: str, args: list[str], state: TreeState) -> Path:
        key = {"identity": self.identity, "suite": suite, "steps": repr(SUITES[suite]), "args": args,
               "level": "quick" if self.quick else "full", "ramMiB": self.ram_mib, "tree": state.content,
               "dist": None if suite in REBUILDS_DIST else state.dist}
        return self.directory / (hashlib.sha256(json.dumps(key, sort_keys=True).encode("utf-8")).hexdigest() + ".json")

    @staticmethod
    def allowed(suite: str, args: list[str]) -> bool:
        # RENDER_SUITES depend on the GPU, its driver and what else the machine draws: they always run
        return suite not in RENDER_SUITES and reusable_args(args)

    def find(self, suite: str, args: list[str], state: TreeState | None) -> dict | None:
        if not self.read or state is None or not self.allowed(suite, args):
            return None
        try:
            record = json.loads(self.path(suite, args, state).read_text(encoding="utf-8"))
            age = time.time() - record["finished"]
            return record if 0 <= age <= REUSE_MAX_AGE_S and record["suite"] == suite else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def keep(self, suite: str, args: list[str], before: TreeState | None, after: TreeState | None, code: int,
             seconds: float, deselected: int) -> None:
        if not self.write or before is None or not self.allowed(suite, args):
            return
        path = self.path(suite, args, before)
        if code:
            path.unlink(missing_ok=True)            # it passed before and fails now: that pass proves nothing
            return
        if after is None or (before.content, before.stamps) != (after.content, after.stamps) \
                or (suite not in REBUILDS_DIST and before.dist != after.dist):
            say(f"{suite}: a árvore mudou durante a rodada, então este resultado não será reaproveitado")
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        for old in self.directory.iterdir():
            try:
                if time.time() - old.stat().st_mtime > REUSE_MAX_AGE_S:
                    old.unlink()
            except OSError:
                pass                                # another worktree's runner removed it first
        record = {"suite": suite, "finished": time.time(), "seconds": round(seconds, 1), "deselected": deselected}
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(json.dumps(record), encoding="utf-8")
        os.replace(temporary, path)


def say_reused(suite: str, record: dict) -> None:
    minutes = (time.time() - record["finished"]) / 60
    say(f"{suite}: REAPROVEITADO, não rodou agora. Passou em {datetime.fromtimestamp(record['finished']):%d/%m %H:%M} "
        f"(há {minutes:.0f} min, levou {record['seconds']:.0f} s) com a mesma árvore, os mesmos argumentos e as mesmas "
        "ferramentas. Para rodar de novo: --no-reuse")


RUNS_LOG, RUNS_LOG_BYTES = "rodadas.jsonl", 1_000_000


def note_run(record: dict) -> None:
    """One line per run: when it was asked for, when it began and how it ended. The history of the scheduler does not know
    the time in the lane nor who was tested with whom. Only for measuring, so a write that fails is no error."""
    path = lock_dir() / RUNS_LOG
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > RUNS_LOG_BYTES:
            os.replace(path, path.with_suffix(".old.jsonl"))
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass


def say_together(suite: str, record: dict) -> None:
    say(f"{suite}: PASSOU JUNTO com a mudança de outra(s) rodada(s) (há {(time.time() - record['finished']) / 60:.0f} min, levou "
        f"{record['seconds']:.0f} s). Também estavam na cópia: {some(record['with']) or 'os mesmos arquivos'}")
    say(f"{suite}: isto não prova a sua mudança sozinha. Se esses arquivos não entrarem no commit, rode de novo com --no-reuse")


def takes_heavy_lock(plan: dict[str, list[str]]) -> bool:
    """Whether a test of the plan takes heavy-measure.lock by itself (see heavy_place)."""
    return any(suite in GPU_SUITES for suite in plan) or os.environ.get("CLIPFORGE_ANIMATION_E2E") == "1"


def missing_for_render() -> str | None:
    """What this machine lacks to run RENDER_SUITES, None when nothing: a test that skips itself is not a pass."""
    shell = Path.home() / ".cache" / "clipforge" / "chrome-headless-shell" / "browser.json"
    try:
        browser = json.loads(shell.read_text(encoding="utf-8"))["executable"]["path"]
    except (OSError, ValueError, KeyError, TypeError):
        return "o chrome-headless-shell (scripts/setup-animation.ps1)"
    render = ROOT / "animation" / "render"
    if not Path(browser).is_file():
        return "o chrome-headless-shell (scripts/setup-animation.ps1)"
    if not (render / "node_modules" / "puppeteer-core").is_dir():
        return "animation/render/node_modules (scripts/setup-animation.ps1)"
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return "o FFmpeg no PATH"
    # the renderer's integration test asks for this adapter by name
    if "RX 9060" not in _answer(shutil.which("node") or "node", str(render / "tools" / "gpu-adapter.mjs"), "RX 9060").partition('"adapters"')[0]:
        return "a RX 9060 XT (o desktop)"
    return None


def run_suite(name: str, args: list[str], python: str | None, ram_mib: int, env: dict[str, str],
              report_dir: Path | None, root: Path = ROOT, quick: bool = False, lane: str = GENERAL,
              peaks: Peaks | None = None, at_once: Room | int = 1, touched: list[str] = ()) -> int:
    """`at_once`: how many parts of a suite of SPLITS run at the same time. `touched`: the files this run was asked about."""
    peaks = peaks or Peaks()
    reports: list[Path] = []
    started = time.monotonic()
    code = 0
    for index, step in enumerate(SUITES[name]):
        if step.kind in ("pytest", "dotnet") and splits(name, args):
            in_parts = run_pytest_parts if step.kind == "pytest" else run_dotnet_parts
            with shared_output(name, step):
                step_code = in_parts(name, index, step, python, ram_mib, env, report_dir, root, quick, lane, peaks, at_once, reports)
            if not step_code:
                folder = root / PARTS_FOLDER / f"{name}-{lane}"
                files = folder.glob("parte-*.jsonl") if step.kind == "pytest" else (report_dir or folder).glob(f"{name}-{index}-p*.trx")
                took = read_times(step, files, root)
                keep_test_seconds(name, took, not quick)
                step_code = limit_new_tests(name, step, [], took, python, ram_mib, env, root, lane, peaks, touched)
            code = code or step_code
            continue
        if args and not step.tests:
            say(f"{name}: execução focada, pulei «{step.kind} {step.target}»")
            continue
        if args and not meant_for(step, args, root):
            continue
        report = report_dir / report_name(name, index, step) if report_dir and step.kind not in ("npm", "script") else None
        step_args = args if step.tests else []
        if step.kind == "dotnet" and not {"--artifacts-path", "--no-build"} & set(step_args):
            before_the_build(lane, root)
        if quick and step.tests:
            step_args = quick_args(step, step_args)
        if step.kind == "script" and step.tests and splits(name, args):
            room = at_once if isinstance(at_once, Room) else Room(at_once)
            room.begin(SPLITS[name].parts, grows=False)
            step_args = ["--jobs", str(room.open)]
        # the seconds of each test, for the limit of the new ones. A reporter the caller asked for stays alone
        timed = step.kind in READ_TIMES and not any(a.startswith("--test-reporter") for a in step_args)
        scratch = Path(tempfile.mkdtemp(prefix="run-tests-times-")) if timed else None
        times = scratch / "times.jsonl" if timed else None
        trx = (report or scratch / report_name(name, index, step)) if step.kind == "dotnet" else None
        cmd = command_for(step, step_args, python, report or trx, root, lane, times if step.kind == "node" else None)
        step_env = {**env, **dict(step.env)}
        if step.kind == "pytest":
            cmd += ["-p", "pytest_suite_part"]
            step_env |= pytest_times(times, step_env)
        if quick and step.kind == "pytest":
            cmd += ["-p", "pytest_render_count"]       # scripts/pytest_render_count.py
        say(f"{name}: {subprocess.list2cmdline([Path(cmd[0]).name, *cmd[1:]])} (em {step.cwd})")
        with shared_output(name, step):
            step_code = run_process(cmd, root / step.cwd, step_env, ram_mib, peaks)
        if quick and step.kind == "pytest" and step_code == 5:
            say(f"{name}: nenhum teste rápido nesta seleção")
            step_code = 0
        if step.kind == "dotnet" and "--filter" in args:        # `dotnet test` passes when the filter finds nothing
            peaks.tests = (peaks.tests or 0) + ran_tests(trx)
            if not peaks.tests and not step_code:
                say(f"{name}: o filtro não achou NENHUM teste nesta suíte (ele procura o nome da classe, que pode não ser o do arquivo)"
                    + maybe(alike_tests(name, step, args, root)))
        # in the quick level the render tests are out on purpose, and nothing may be left
        if args and not quick and step.kind in ("pytest", "node") and not {"--collect-only", "--co"} & set(args):
            count = focused_count(step, times) if timed else None
            if count is not None:
                peaks.tests = (peaks.tests or 0) + count[0]
            elif not timed and not step_code:
                say(f"{name}: com --test-reporter eu não conto os testes: confira na saída se algum rodou")
            # pytest: 4 is a name it did not find, 5 a selection that left nothing
            if step.kind == "pytest" and step_code in (4, 5) or not step_code and count is not None and not count[0]:
                say(f"{name}: NENHUM teste rodou: " + (f"os {count[1]} escolhidos se pularam" if count and count[1] else
                    f"«{subprocess.list2cmdline(step_args)}» não achou nenhum{maybe(alike_tests(name, step, args, root))}"))
        if report is not None and report.exists():
            reports.append(report)
        if timed:
            took = read_times(step, [trx or times], root)
            keep_test_seconds(name, took, not args and not quick and len([s for s in SUITES[name] if s.tests]) == 1)
            if not step_code:
                step_code = limit_new_tests(name, step, step_args, took, python, ram_mib, env, root,
                                            lane, peaks, touched)
            shutil.rmtree(scratch, ignore_errors=True)
        code = code or step_code
        if step_code not in (0, TOO_SLOW) and step.kind != "script":
            break                       # a failed build makes the next steps meaningless; test programs are independent
    seconds = time.monotonic() - started
    if report_dir is not None:
        write_measure(report_dir, name, seconds, code, peaks, reports)
    say(f"{name}: {f'FALHOU (código {code})' if code else 'NADA RODOU' if peaks.tests == 0 else 'ok'} em {seconds:.0f} s, "
        f"pico de {peaks.commit_mib:.0f} MiB")
    return code


# --- the time limit of new tests (docs/index.html#tempo-dos-testes-novos; the rules are in time_limit.py) ---
#
# The programs of kind `script` (golden frames, transitions) say no time per test: nothing here sees them.

TOO_SLOW = 7                        # exit code: every test passed, and a new one is over its limit
READ_TIMES = {"pytest": lambda path, root: time_limit.read_pytest(path), "dotnet": lambda path, root: time_limit.read_trx(path),
              "node": time_limit.read_node}


def read_times(step: Step, files, root: Path) -> list[time_limit.Timed]:
    return [test for file in files for test in READ_TIMES[step.kind](file, root)]


def pytest_times(times: Path, env: dict[str, str]) -> dict[str, str]:
    """The environment that makes pytest_suite_part.py write there."""
    return {suite_parts.RECORD_ENV: str(times),
            "PYTHONPATH": os.pathsep.join(p for p in (str(ROOT / "scripts"), env.get("PYTHONPATH") or os.environ.get("PYTHONPATH", "")) if p)}


def limit_new_tests(name: str, step: Step, args: list[str], timed: list[time_limit.Timed], python: str | None, ram_mib: int,
                    env: dict[str, str], root: Path, lane: str, peaks: Peaks, touched: list[str]) -> int:
    """TOO_SLOW when a new test is over its limit here and again by itself: its time is measured twice, because the machine
    may be full. Only the time of a test that passed counts: one that fails or skips itself in the second measurement
    fails the run (1), as an error and not as slowness."""
    peaks.new_tests_s += time_limit.new_seconds(timed, touched) if touched else 0.0
    kind_of = {"dotnet": lambda test: time_limit.dotnet_kind(test, root), "node": lambda test: time_limit.node_kind(test, root)}.get(step.kind)
    if name in RENDER_SUITES:
        kind_of = lambda test: time_limit.RENDER
    slow = time_limit.too_slow(timed, root, kind_of)
    if not slow:
        return 0
    say(f"{name}: {len(slow)} teste(s) novo(s) acima do limite de tempo; meço de novo, sozinho(s): {some([s.test.test for s in slow])}")
    before = time_limit.yardstick()
    alone = {test.test: test for test in time_alone(step, args, [s.test for s in slow], python, ram_mib, env, root, lane)}
    broken = time_limit.broken([s.test for s in slow], list(alone.values()))
    for test, what in broken.items():
        for line in time_limit.broken_advice(test, what):
            say(line)
    slower = time_limit.slowness(before, time_limit.yardstick())
    again = {s.test.test: s for s in time_limit.too_slow(list(alone.values()), root, kind_of, slower)}
    guilty = [s for s in slow if s.test.test in again and s.test.test not in broken]
    for one in guilty:
        for line in time_limit.advice(one, again[one.test.test].seconds):
            say(line)
    if not guilty and not broken:
        say(f"{name}: sozinho(s), dentro do limite" + (f" (a máquina está {slower:.1f} vezes mais lenta que o normal)" if slower > 1.2 else ""))
    return 1 if broken else TOO_SLOW if guilty else 0


# Where the integration test of the animation renderer writes (animation/render/test/integration/run.mjs). One name for the
# whole run, and the renderer refuses a work folder that is not empty: each repetition gets its own.
RENDER_OUT_ENV = "CLIPFORGE_F1_RENDER_OUT"


def time_alone(step: Step, args: list[str], slow: list[time_limit.Timed], python: str | None, ram_mib: int, env: dict[str, str],
               root: Path, lane: str) -> list[time_limit.Timed]:
    """The same tests with nothing else of ours running. When the program fails and no test says so, those it ran for did."""
    folder = Path(tempfile.mkdtemp(prefix="run-tests-times-"))
    env, times, trx = {**env, **dict(step.env)}, folder / "times.jsonl", None
    render_out, turns = env.get(RENDER_OUT_ENV), itertools.count(2)

    def measure(cmd: list[str], chosen: list[time_limit.Timed]) -> list[time_limit.Timed]:
        times.unlink(missing_ok=True)
        if render_out:
            env[RENDER_OUT_ENV] = f"{render_out}-{next(turns)}"
        code = run_process(cmd, root / step.cwd, env, ram_mib, Peaks())
        found = time_limit.read_trx(trx, twice=True) if trx else read_times(step, [times], root)
        if code and not any(test.failed for test in found):
            say(f"a segunda medição terminou com o código {code}")
            for test in found:
                test.failed = test.test in {one.test for one in chosen}
        return found

    def measure_node(file: str) -> list[time_limit.Timed]:
        """One file at a time, so a name that is in two of them is not mixed. Only the chosen tests, or the whole file when
        node does not find one of them."""
        chosen = [test for test in slow if test.group == file]
        for options in ([time_limit.node_pattern(test.name) for test in chosen], []):
            cmd = command_for(replace(step, target=""), options, None, None, root, None, times)[:-1]
            found = measure([*cmd, str(root / file)], chosen)
            if {test.test for test in chosen} <= {test.test for test in found}:
                break
        return found

    if step.kind == "pytest":
        cmd = [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "pytest_suite_part", *(test.test for test in slow)]
        env |= pytest_times(times, env)
    elif step.kind == "dotnet":
        trx, chosen = folder / "times.trx", "|".join(f"FullyQualifiedName={test.test}" for test in slow)
        if "--filter" in args:
            at = args.index("--filter")
            args = [*args[:at], *args[at + 2:]]
        cmd = [*command_for(step, [*args, "--filter", chosen], None, trx, root, lane), "--no-build"]
        env[time_limit.TWICE_ENV] = "1"         # by itself, a test would pay for the start of the process
    try:
        if step.kind == "node":
            return [test for file in sorted({test.group for test in slow}) for test in measure_node(file)]
        return measure(cmd, slow)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def parts_folder(suite: str, lane: str, root: Path) -> Path:
    folder = root / PARTS_FOLDER / f"{suite}-{lane}"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def part_ceiling(suite: str, ram_mib: int, parts: int) -> int:
    """A ceiling of its own for each part, of `parts`, unless the user asked for another one. A single part is the whole suite."""
    return SPLITS[suite].ceiling_mib if parts > 1 and ram_mib in (DEFAULT_RAM_MIB, E2E_RAM_MIB) else ram_mib


def judge_parts(suite: str, codes: dict[str, int], listed: list[str], records: dict[str, suite_parts.Record], folder: Path) -> int:
    """The exit code of a suite that ran in parts: the first failure, else whether the parts were the suite."""
    failed = [part for part, code in codes.items() if code]
    problems = suite_parts.differences(listed, records)
    for problem in problems:
        say(f"{suite}: as partes não são a suíte: {problem}")
    if failed:
        say(f"{suite}: FALHARAM {', '.join(failed)}. O registro de cada uma está acima e em {folder}")
        return codes[failed[0]]
    if problems:
        return PARTS_DIFFER
    say(f"{suite}: os {len(set(listed))} testes da lista rodaram uma vez cada, em {len(records)} partes")
    return 0


def run_pytest_parts(name: str, index: int, step: Step, python: str, ram_mib: int, env: dict[str, str], report_dir: Path | None,
                     root: Path, quick: bool, lane: str, peaks: Peaks, at_once: Room | int, reports: list[Path]) -> int:
    split, folder = SPLITS[name], parts_folder(name, lane, root)
    units = suite_parts.test_files(root / step.cwd / step.target, root / step.cwd)
    spread = suite_parts.pieces(units, part_seconds(name, quick), split.parts, PIECES_PER_SLOT["pytest"], PIECE_S, split.together)
    env = {**env, **dict(step.env), "PYTHONPATH": os.pathsep.join(p for p in (str(ROOT / "scripts"), env.get("PYTHONPATH", "")) if p)}
    base = [python, "-m", "pytest", "-p", "no:cacheprovider", "-p", "pytest_suite_part"]
    # pytest itself says what the suite is; it reads the files once more, beside the parts
    parts = [Part("lista", [*base, "--collect-only", "-q", step.target], folder / "lista.log", {**env, suite_parts.RECORD_ENV: str(folder / "lista.jsonl")}, quiet=True)]
    for number, files in enumerate(spread, 1):
        part = f"parte {number} de {len(spread)}"
        cmd = [*base, *files, *(["-m", "not render", "-p", "pytest_render_count"] if quick else [])]
        if report_dir is not None:
            reports.append(report_dir / f"{name}-{index}-p{number}.xml")
            cmd.append(f"--junitxml={reports[-1]}")
        parts.append(Part(part, cmd, folder / f"parte-{number}.log",
                          {**env, suite_parts.RECORD_ENV: str(folder / f"parte-{number}.jsonl"),
                           **({DESELECTED_ENV: str(folder / f"parte-{number}.fora")} if quick else {})}))
        say(f"{name}, {part}: {len(files)} arquivo(s), registro em {parts[-1].log}")
    codes = run_parts(name, parts, at_once, root / step.cwd, part_ceiling(name, ram_mib, len(spread)), peaks)
    records = {part.name: suite_parts.read_pytest(part.log.with_suffix(".jsonl"))[1] for part in parts[1:]}
    if quick:
        codes = {part: 0 if code == 5 else code for part, code in codes.items()}        # a part of render tests only
        if DESELECTED_ENV in env:                                   # one file each: two processes never write the same one
            with open(env[DESELECTED_ENV], "a", encoding="utf-8") as total:
                total.writelines(file.read_text(encoding="utf-8") for file in sorted(folder.glob("*.fora")))
    code = judge_parts(name, codes, suite_parts.read_pytest(folder / "lista.jsonl")[0], records, folder)
    if not code:
        seconds: dict[str, float] = {}
        for record in records.values():
            seconds |= suite_parts.file_seconds(record)
        keep_part_seconds(name, quick, seconds)
    return code


def run_dotnet_parts(name: str, index: int, step: Step, python: str | None, ram_mib: int, env: dict[str, str], report_dir: Path | None,
                     root: Path, quick: bool, lane: str, peaks: Peaks, at_once: Room | int, reports: list[Path]) -> int:
    """Compiled once; then each part is a test process over the same DLL, with its own filter."""
    split, folder, env = SPLITS[name], parts_folder(name, lane, root), {**env, **dict(step.env)}
    output, project = root / DOTNET_OUTPUT / lane, Path(step.target).stem
    before_the_build(lane, root)
    code = run_process(["dotnet", "build", step.target, "-m:2", "--artifacts-path", str(output)], root / step.cwd, env, ram_mib, peaks)
    if code:
        return code
    dll, listing = output / "bin" / project / "debug" / f"{project}.dll", folder / "lista.txt"
    level = [f"--TestCaseFilter:{NOT_RENDER_DOTNET}"] if quick else []
    code = run_process(["dotnet", "vstest", str(dll), "--ListFullyQualifiedTests", f"--ListTestsTargetPath:{listing}", *level],
                       root / step.cwd, env, ram_mib, peaks)
    listed = suite_parts.read_dotnet_list(listing)
    if code or not listed:
        say(f"{name}: não consegui a lista de testes, então não há como saber se as partes são a suíte")
        return code or PARTS_DIFFER
    filters = suite_parts.dotnet_filters(listed, part_seconds(name, quick), split.parts * PIECES_PER_SLOT["dotnet"], split.by_method)
    parts, results = [], report_dir or folder
    for number, expression in enumerate(filters, 1):
        trx = f"{name}-{index}-p{number}.trx"
        if quick:
            expression = f"({expression})&{NOT_RENDER_DOTNET}" if expression else NOT_RENDER_DOTNET
        parts.append(Part(f"parte {number} de {len(filters)}",
                          ["dotnet", "test", str(dll), *(["--filter", expression] if expression else []),
                           "--logger", f"trx;LogFileName={trx}", "--results-directory", str(results)],
                          folder / f"parte-{number}.log", env))
        say(f"{name}, {parts[-1].name}: registro em {parts[-1].log}")
        if report_dir is not None:
            reports.append(results / trx)
    codes = run_parts(name, parts, at_once, root / step.cwd, part_ceiling(name, ram_mib, len(filters)), peaks)
    records = {part.name: suite_parts.read_trx(results / f"{name}-{index}-p{number}.trx") for number, part in enumerate(parts, 1)}
    code = judge_parts(name, codes, listed, records, folder)
    if not code:
        seconds: dict[str, float] = {}
        for record in records.values():
            for test, took in record.seconds.items():
                unit = suite_parts.dotnet_unit(test, split.by_method)
                seconds[unit] = seconds.get(unit, 0.0) + took
        keep_part_seconds(name, quick, seconds)
    return code


E2E_SWITCH = re.compile(r"CLIPFORGE_[A-Z0-9_]*E2E")        # the variables that turn end-to-end tests on


def e2e_switch_on() -> bool:
    return any(value == "1" and E2E_SWITCH.fullmatch(name) for name, value in os.environ.items())


def focused_files(plan: dict[str, list[str]], root: Path = ROOT) -> list[Path]:
    """The pytest files named by the arguments of the plan."""
    paths = [root / step.cwd / arg.partition("::")[0] for suite, args in plan.items() for step in SUITES[suite]
             if step.kind == "pytest" for arg in focus(step, args, root)[0]]
    return [p for p in paths if p.suffix == ".py" and p.is_file()]


def marked_render(path: Path) -> bool:
    """Whether a test of the file has the `render` mark. Read as code: a test about the runner writes the mark
    inside a string. A file that does not parse counts as marked, the careful reading."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig", errors="replace"))
    except (OSError, SyntaxError, ValueError):
        return True
    return any(isinstance(node, ast.Attribute) and node.attr == "render" and getattr(node.value, "attr", "") == "mark"
               for node in ast.walk(tree))


def dotnet_args(plan: dict[str, list[str]]) -> list[str]:
    return [arg for suite, args in plan.items() if any(s.kind == "dotnet" for s in SUITES[suite]) for arg in args]


def end_to_end(plan: dict[str, list[str]], root: Path = ROOT) -> bool:
    """Whether the run starts Blender, the GPU or a browser chain for real: an end-to-end switch on, an e2e
    file or an end-to-end filter. Such a run takes the whole machine and the wider RAM ceiling."""
    return any(suite in GPU_SUITES for suite in plan) \
        or e2e_switch_on() \
        or any("e2e" in p.name for p in focused_files(plan, root)) \
        or any(word in arg for arg in dotnet_args(plan) for word in ("E2E", "EndToEnd"))


def leaves_render_out(args: list[str]) -> bool:
    return any(args[i:i + 2] == ["-m", "not render"] for i in range(len(args)))


def asks_for_render(args: list[str]) -> bool:
    """`-m render`: the render tests of the suite, with no file named. The `-m:2` of dotnet is one argument, not two."""
    return any(arg == "-m" and re.search(r"(?<!not )\brender\b", args[i + 1]) for i, arg in enumerate(args[:-1]))


def renders_for_real(plan: dict[str, list[str]], root: Path = ROOT) -> bool:
    """Whether a run draws or encodes for real by name (a render suite, end to end, a file, mark or filter of
    render tests). It never enters the quick lane, whatever it takes."""
    return end_to_end(plan, root) or any(suite in RENDER_SUITES for suite in plan) \
        or any("Category=Render" in arg for arg in dotnet_args(plan)) or any(map(asks_for_render, plan.values())) \
        or any(marked_render(p) for suite, args in plan.items() if not leaves_render_out(args)
               for p in focused_files({suite: args}, root))


def may_render(plan: dict[str, list[str]], root: Path = ROOT) -> bool:
    """renders_for_real, and a .NET filter that names a class with tests of Category=Render without leaving them
    out. The careful reading, for the light lane only: any word of the filter found in such a file counts."""
    if renders_for_real(plan, root):
        return True
    for suite, args in plan.items():
        words = {word.rpartition(".")[2] for i, arg in enumerate(args[:-1]) if arg == "--filter" and NOT_RENDER_DOTNET not in args[i + 1]
                 for word in re.findall(r"[\w.]+", args[i + 1])} - {"FullyQualifiedName", "Name", "DisplayName", "ClassName"}
        for step in SUITES[suite] if words else ():
            for path in (root / step.target).parent.rglob("*.cs") if step.kind == "dotnet" else ():
                text = path.read_text(encoding="utf-8", errors="replace")
                if RENDER_TRAIT in text and any(word in text for word in words):
                    return True
    return False


# Files of GPU_SUITES that open one browser at a time and compare its frames with each other (moved-layer: 835 MiB
# committed, run_tests.py, 24/12/2026; VRAM and CPU above the lint's, which is the same browser). They hold the only GPU
# slot, so nobody else draws on the card, but not the CPU slots: 11 s of test waited 475 for the whole machine.
ONE_BROWSER = {"moved-layer.test.mjs"}
ONE_BROWSER_NEED = scheduler.Need(1, True, 1200.0, 700.0, 25.0)


def one_browser(plan: dict[str, list[str]]) -> bool:
    files = plan.get("animation-integration") or []
    return len(plan) == 1 and bool(files) and {Path(name).name for name in files} <= ONE_BROWSER


def suite_need(suite: str, args: list[str], quick: bool, profile) -> scheduler.Need:
    """What one suite declares: its row until this machine measured the same request (request_peaks), then what it took. A
    focused run that renders nothing and was never seen declares the most that such runs of the suite took."""
    row = scheduler.resolve_need(MACHINE_KIND, profile, stage=suite)
    if row.whole:
        return row
    renders = bool(args) and renders_for_real({suite: args})
    cpu = focused_cpu_percent(suite, args, renders) if args else None
    need = replace(row, cpu_percent=row.cpu_percent if cpu is None else min(cpu, row.cpu_percent))
    if renders:
        return replace(need, ram_mib=render_need(suite, args, profile).ram_mib)
    known = [focused_ram_mib(suite, args, QUICK)] if args else declared_peaks(suite, args, quick)
    # nothing is known of a focused run: the memory of one process, never of the parts together
    return replace(need, ram_mib=job_memory.reservation(asked_row(suite, args, profile).ram_mib, known, repeats=True))


def machine_need(plan: dict[str, list[str]], e2e: bool, parts: dict[str, int] | None = None, quick: bool = False) -> dict:
    """What the machine turn declares beyond the row of its stage: nothing when it is the row (suite_need). Several suites
    run one after the other: the largest peaks among what each would declare alone, CPU too, or two lanes of small suites
    would never fit together. Two focused suites that declared their whole rows, 4.2 GB, waited 18 and 21 minutes to use
    less than 1.2 (25/12/2026).
    End to end: the whole machine, GPU included. `parts` says with how many slots a suite in parts starts."""
    parts = parts or {}
    if e2e and one_browser(plan):
        return {"need": replace(ONE_BROWSER_NEED, ram_mib=job_memory.reservation(
            ONE_BROWSER_NEED.ram_mib, request_peaks("animation-integration", plan["animation-integration"], False), repeats=True))}
    if e2e:
        return {"need": scheduler.whole_machine(scheduler.load_profile(), True)}
    profile = scheduler.load_profile()
    needs = [at_once_need(suite, parts[suite], profile, quick) if suite in parts else suite_need(suite, args, quick, profile)
             for suite, args in plan.items()]
    if len(plan) == 1 and not parts:
        (suite,), (need,) = plan, needs
        row = scheduler.resolve_need(MACHINE_KIND, profile, stage=suite)
        if need == row:
            return {}
        if need == replace(row, ram_mib=need.ram_mib) and not renders_for_real(plan):
            return {"declare": {"ramMiB": need.ram_mib}}
        return {"need": need}
    peaks = {key: max(getattr(need, key) for need in needs) for key in ("ram_mib", "vram_mib", "cpu_percent")}
    return {"need": replace(needs[0], **peaks)}


def job_class(plan: dict[str, list[str]], expected: float, quick: bool, measure: bool) -> int | None:
    """The class of the run in the machine queue (scheduler.py, «Order»), unless $CLIPFORGE_JOB_CLASS says another: a
    measurement goes last, and a focused run, which somebody waits for to go on, first, when it is known to be short:
    a guess of 30 s would pass everybody and then take minutes."""
    if measure:
        return 4
    short = not quick and all(plan.values()) and expected <= scheduler.SHORT_TEST_S
    return 1 if short and not only_a_guess(plan, quick) else None


def summarize(results: dict[str, int], plan: dict[str, list[str]], deselected: int, quick: bool,
              reused: set[str] = frozenset(), left_out: str = "", touched: list[str] = (),
              together: set[str] = frozenset()) -> None:
    """What passed and, above all, what did not run: «ok» of the quick level is not a full validation."""
    failed = [s for s, code in results.items() if code]
    say(f"{'FALHARAM: ' + ', '.join(failed) if failed else 'tudo ok'} "
        f"({', '.join(s + (' [só o contrato]' if plan[s] else '') + (' [reaproveitado]' if s in reused else ' [junto com outra entrega]' if s in together else '') for s in results)})")
    if not quick:
        if left_out:
            say(f"validação INCOMPLETA: {', '.join(s for s in SUITES if s in RENDER_SUITES)} não rodaram, falta {left_out}")
        else:
            say("validação completa das suítes. Os testes ligados por variável de ambiente (Blender do Cenário 3D, "
                "narração na GPU, aceites do agendador) continuam à parte")
        return
    marks = sum(dotnet_render_marks(s) for s in plan)
    say(f"validação RÁPIDA, não é a completa. Pulados por serem de render (FFmpeg, navegador ou Blender de "
        f"verdade): {deselected} teste(s) do pytest e {marks} marca(s) «Category=Render» do .NET")
    missing = [s for s in SUITES if s not in plan and s not in RENDER_SUITES]
    if missing:
        say(f"suítes que não rodaram: {', '.join(missing)}. Antes de integrar, quem coordena roda --full")
    render = [s for s in SUITES if s in RENDER_SUITES]
    if render:
        say(f"suítes de render, que só o --full roda: {', '.join(render)}"
            + (f". O que mudou passa por {', '.join(touched)}: se mexeu no renderer, no runtime ou no visual, rode-as pelo nome"
               if touched else ""))


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Roda uma suíte por vez, em prioridade baixa e com teto de RAM.",
                                 epilog="O que vier depois de «--» vai para o pytest, o dotnet test ou o node --test da suíte.")
    ap.add_argument("suites", nargs="*", metavar="SUITE",
                    help=f"uma ou mais de: {', '.join(SUITES)} (com --changed: caminhos mexidos)")
    ap.add_argument("--changed", action="store_true",
                    help="validação rápida: as suítes do que mudou (git), sem os testes marcados render")
    ap.add_argument("--base", metavar="REF", help="com --changed: inclui o que os commits desde REF mudaram")
    ap.add_argument("--full", action="store_true", help="validação completa: todas as suítes, com os testes de render")
    ap.add_argument("--commit", metavar="REF",
                    help="roda o pedido numa cópia temporária desse commit, sem o que está mexido na worktree; com "
                         "--changed sem caminhos, vale o que o commit mudou")
    ap.add_argument("--alone", action="store_true",
                    help="com --changed e caminhos: testa numa cópia do último commit com só esses arquivos por cima, sem "
                         "o que outros agentes têm pela metade. De um arquivo que outros também mexem, --take, "
                         "--take-lines, --pick e --patch levam só os seus trechos, como no commit_paths.py")
    commit_paths.add_part_options(ap)
    ap.add_argument("--no-reuse", action="store_true",
                    help="roda de novo mesmo o que já passou com esta mesma árvore, argumentos e ferramentas")
    ap.add_argument("--list", action="store_true", help="mostra as suítes e o que cada uma roda")
    ap.add_argument("--status", action="store_true", help="mostra quem está testando e quem espera")
    ap.add_argument("--ram-mib", type=int, metavar="MIB",
                    help=f"teto de memória comprometida da árvore (padrão {DEFAULT_RAM_MIB} ou {RAM_ENV}; 0 = sem teto)")
    ap.add_argument("--measure", action="store_true",
                    help="guarda tempo por teste, pico de RAM e de processos e mostra os 20 mais lentos")
    ap.add_argument("--report", type=Path, metavar="PASTA",
                    help="com --measure: onde gravar (padrão artifacts/test-runs/<data>-<hora>)")
    ap.add_argument("--class", dest="job_class", metavar="CLASSE",
                    help=f"lugar na fila da máquina: {', '.join(scheduler.CLASSES)} (o mesmo que {scheduler.CLASS_ENV}). Sem "
                         "ela: teste focado e curto na frente, o resto como entrega, --measure por último")
    return ap


def run_on_commit(options: argparse.Namespace, args: list[str]) -> int:
    """The same request, by the runner of the commit, inside a copy of it (commit_checkout.py). The child waits for
    its turns like any other run; here only the copy is made."""
    import commit_checkout as cc
    if options.list or options.status:
        raise UsageError("--commit não vale com --list nem com --status")
    parts = bool(options.take or options.take_lines or options.pick or options.patch)
    if options.alone and (options.commit or options.base or not options.changed or not (options.suites or parts)):
        raise UsageError("--alone vale com --changed e os seus caminhos, sem --commit nem --base")
    mine = named_files(options.suites) if options.alone else []
    python = find_python()
    main_root = main_checkout()
    started = time.monotonic()
    try:
        chosen = commit_paths.asked_parts(mine, options, lambda name: commit_paths.relative(ROOT, str(ROOT / name)))
        with cc.kept_checkout(ROOT, options.commit or "HEAD", lock_dir() / "copias", jq._try_lock, jq._unlock,
                            [ROOT] + ([main_root] if main_root else [])) as (copy, commit, missing):
            if missing:
                say(f"sem node_modules em {', '.join(missing)}: o package-lock.json do commit não é o de nenhum checkout")
            for name in mine:
                cc.put(ROOT / name, copy / name)
            if parts:
                names, notes = cc.put_parts(ROOT, copy, commit, mine, chosen)
                mine = list(dict.fromkeys([*mine, *names]))
                if not mine:
                    raise UsageError("nada muda com esses trechos")
                for note in notes:
                    say(note)
            if warning := cc.anchors_left_out(ROOT, copy, mine):
                say(warning)
            about = copy.parent / "entrega.json"
            about.write_text(json.dumps({"commit": commit, "worktree": str(ROOT), "taken": time.time(),
                                         "files": {name: deliveries.sha(copy / name) for name in mine}}), encoding="utf-8")
            ask = mine or list(options.suites)
            if options.changed:
                ask.insert(0, "--changed")
                if options.base or not (options.suites or mine):
                    # read here: the copy has no branch besides main
                    base = options.base or f"{commit}~1"
                    ask += ["--base", cc.git(ROOT, "rev-parse", "--verify", f"{base}^{{commit}}")]
            if options.full:
                ask.append("--full")
            if options.ram_mib is not None:
                ask += ["--ram-mib", str(options.ram_mib)]
            if options.measure or options.report:       # the report outlives the copy
                report = options.report or ROOT / "artifacts" / "test-runs" / datetime.now().strftime("%Y%m%d-%H%M%S")
                ask += ["--measure", "--report", str(Path(report).resolve())]
            if options.no_reuse:
                ask.append("--no-reuse")
            env = child_env(python)
            env.pop(DELIVERY_ENV, None)
            if mine and not options.no_reuse and not options.measure and not options.report:
                env[DELIVERY_ENV] = str(about)
            if (options.changed or options.full or {"library", "animation-e2e"} & set(options.suites)) \
                    and (copy / "animation" / "node_modules").is_dir():
                # not versioned, and the library's tests read it
                built = run_process([shutil.which("npm") or "npm", "run", "build"], copy / "animation", env, 0, Peaks())
                if built:
                    say("animation: o build do commit falhou")
                    return built
            say(f"cópia do commit {commit[:8]} pronta em {time.monotonic() - started:.0f} s: {copy}")
            return run_process([python, str(copy / "scripts" / "run_tests.py"), *ask, *(["--", *args] if args else [])],
                               copy, env, 0, Peaks())
    except (cc.CheckoutError, commit_paths.Refused, re.error) as error:
        raise UsageError(str(error)) from error


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")     # a pipe on Windows is cp1252
        except (AttributeError, ValueError):
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    args: list[str] = []
    if "--" in argv:
        cut = argv.index("--")
        argv, args = argv[:cut], argv[cut + 1:]
    options = parser().parse_args(argv)
    scheduler.declare_class(parser(), options.job_class)
    if (options.take or options.take_lines or options.pick or options.patch) and not options.alone:
        say("--take, --take-lines, --pick e --patch só valem com --changed --alone")
        return 2
    if options.commit or options.alone:
        if hasattr(signal, "SIGBREAK"):
            signal.signal(signal.SIGBREAK, signal.default_int_handler)
        try:
            return run_on_commit(options, args)
        except UsageError as error:
            say(str(error))
            return 2
        except KeyboardInterrupt:
            say("interrompido: a árvore de processos foi encerrada e a cópia do commit, apagada")
            return 130
    if options.list:
        for name, steps in SUITES.items():
            print(f"{name:22s} " + "; ".join(f"{s.kind} {s.target}" + (f" (em {s.cwd})" if s.cwd != "." else "")
                                             for s in steps))
        return 0
    if options.status:
        try:
            for lane in LANES:
                lane_status(lane)
        except OSError:                                         # `--status | head` closed the pipe
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
        return 0
    touched: list[str] = []
    files: list[str] = []
    new_tests_s = 0.0
    no_rule: list[str] = []
    others: list[str] = []
    left_out = ""
    try:
        if options.changed and options.full:
            raise UsageError("escolha --changed ou --full")
        if options.base and not options.changed:
            raise UsageError("--base só vale com --changed")
        if (options.changed or options.full) and args:
            raise UsageError("«--» não vale com --changed nem com --full")
        if options.full and options.suites:
            raise UsageError("--full roda todas as suítes: não diga quais")
        if options.changed:
            if options.suites:
                files, origin = named_files(options.suites), "caminhos informados"
                try:
                    others = [f for f in uncommitted() if f not in files]
                except (OSError, subprocess.CalledProcessError):
                    pass                                # only for a hint after a failure
            else:
                files, origin = changed_files(options.base)
            plan, unmapped = plan_changed(files)
            no_rule = [f for f in unmapped if not NO_SUITE.match(f)]
            touched = render_suites_of(files)
            say(f"{len(files)} arquivo(s) ({origin}): "
                + (", ".join(f"{s}{' (só o contrato)' if a else ''}" for s, a in plan.items()) or "nenhuma suíte"))
            if texts := [f for f in unmapped if f not in no_rule]:
                say(f"nada a testar: {some(texts)}")
            if no_rule:
                say_no_rule(no_rule)
            if not plan:
                return NO_RULE if no_rule else 0
            if left := {s for s in plan if s in RENDER_SUITES}:
                raise UsageError(f"CHANGE_RULES não pode escolher suíte de render: {', '.join(left)}")
        elif options.full:
            plan = {name: [] for name in SUITES}
        else:
            unknown = [s for s in options.suites if s not in SUITES]
            if unknown or not options.suites:
                raise UsageError((f"suíte desconhecida: {unknown[0]}. " if unknown else "diga a suíte. ")
                                 + f"Suítes: {', '.join(SUITES)}")
            if args and len(options.suites) > 1 and any(
                    step.tests and step.kind != "dotnet" for s in options.suites for step in SUITES[s]):
                raise UsageError("argumentos depois de «--» valem para uma suíte só, ou para as de .NET juntas (api core)")
            if args and not any(step.tests for step in SUITES[options.suites[0]]):
                raise UsageError(f"a suíte {options.suites[0]} não tem testes para focar")
            args = one_spelling(args)
            plan = {name: args for name in options.suites}
            if lost := missing_paths(plan):
                raise UsageError(f"não existe: {', '.join(lost)} (caminho a partir da raiz, da pasta da suíte ou "
                                 f"da pasta de testes dela){maybe(alike_files(lost[0].partition('::')[0], suite_files(options.suites[0])))}")
            for name in options.suites if args else ():
                plan[name], notes = short_names(name, args)
                for note in notes:
                    say(note)
            args = plan[options.suites[0]]
        if any(name in RENDER_SUITES for name in plan) and (left_out := missing_for_render() or ""):
            if not options.full:
                raise UsageError(f"falta {left_out}: {', '.join(s for s in plan if s in RENDER_SUITES)} não pode rodar aqui")
            plan = {name: args for name, args in plan.items() if name not in RENDER_SUITES}
        kinds = {step.kind for s in plan for step in SUITES[s]}
        python = find_python() if "pytest" in kinds else None
        if python is None:
            try:
                python_for_env = find_python()          # C# tests that call the real scripts
            except UsageError:
                python_for_env = None
        else:
            python_for_env = python
        report_dir = None
        if options.measure or options.report:
            report_dir = (options.report or ROOT / "artifacts" / "test-runs" /
                          datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
            report_dir.mkdir(parents=True, exist_ok=True)
    except UsageError as error:
        say(str(error))
        return 2
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    what = "--changed: " if options.changed else "--full: " if options.full else ""
    description = f"{what}{' '.join(plan)}{' -- ' + ' '.join(args) if args else ''} ({ROOT.name})"
    env = child_env(python_for_env)
    first = env.pop(FIRST_ENV, "") == "1"       # of this run, not of the ones its tests start
    if first:
        description = f"{FIRST_LABEL} {description}"
    about = env.pop(DELIVERY_ENV, "")
    e2e_switched = e2e_switch_on()
    try:
        # the suites that render run last, in a machine turn of their own: the others keep fitting beside a render
        groups = (set(SUITES) - RENDER_SUITES, RENDER_SUITES - GPU_SUITES, GPU_SUITES)
        phases = [(part, end_to_end(part)) for part in ({s: a for s, a in plan.items() if s in group} for group in groups) if part]
        ceilings = [ram_ceiling(options.ram_mib, e2e) for _, e2e in phases]
    except UsageError as error:
        say(str(error))
        return 2
    mode = "focada" if args else "completa" if options.full else "rapida" if options.changed else ""
    results: dict[str, int] = {}
    counts: list[int | None] = []
    reused: set[str] = set()
    together: set[str] = set()
    deselected = 0
    asked_ns = time.time_ns()
    ran_at: list[float] = []
    nothing_ran: list[str] = []
    # a measurement wants the run itself; an end-to-end switch depends on the GPU and on files outside the tree
    may_reuse = not e2e_switched and any(Reuse.allowed(s, a) for s, a in plan.items())
    identity = tools_identity(python_for_env, env) if may_reuse else {}
    reuses = [Reuse(identity, options.changed, ram, read=may_reuse and not options.no_reuse and report_dir is None and not e2e,
                    write=may_reuse and not e2e) for (_, e2e), ram in zip(phases, ceilings)]

    delivery: deliveries.Delivery | None = None
    said_expected = False
    foreseen = {"expected": round(expected_seconds(plan, options.changed), 1), "guess": only_a_guess(plan, options.changed)}

    def take_answers() -> None:
        nonlocal deselected
        for name, record in delivery.answers().items():
            if name in plan and name not in results:
                say_together(name, record)
                results[name] = 0
                together.add(name)
                deselected += record["deselected"]

    def called() -> bool:
        """Whether there is something better than waiting for the turn: somebody tests my change, or has."""
        return delivery.claimed() or bool(delivery.answers().keys() - results.keys())

    def take_what_passed() -> None:
        nonlocal deselected
        state = tree_state() if any(r.read for r in reuses) else None
        for (part, _), reuse in zip(phases, reuses):
            for name, focused in part.items():
                if name not in results and (record := reuse.find(name, focused, state)):
                    say_reused(name, record)
                    results[name] = 0
                    reused.add(name)
                    deselected += int(record.get("deselected") or 0)

    try:
        take_what_passed()
        # inside the turn of another run, or measured, it compiles where it always did
        if report_dir is None and not os.environ.get(HELD_ENV, "").strip() and scheduler.measuring_tree() is None:
            waiting = {name: focused for name, focused in plan.items() if name not in results}
            if waiting and (broken := compile_first(waiting, lane_of(waiting, expected_seconds(waiting, options.changed))[0], env, ceilings[0])):
                results |= broken
                say(f"{', '.join(broken)}: não compila. Parei antes da fila e nenhum teste rodou")
                return next(iter(broken.values()))
        if about and options.changed and len(results) < len(plan):
            delivery = deliveries.Delivery(lock_dir() / "entregas", ROOT, {**json.loads(Path(about).read_text(encoding="utf-8")),
                                           "level": f"rapida {ceilings[0]}"}, {n: a for n, a in plan.items() if n not in results})
        while waiting := {name: focused for name, focused in plan.items() if name not in results}:
            if delivery is not None:
                if delivery.claimed():
                    say("outra rodada está testando a minha mudança junto com a dela: espero a resposta fora da fila")
                    delivery.wait()
                known = len(results)
                take_answers()
                if len(results) != known:
                    continue
            expected = expected_seconds(waiting, options.changed)
            lane, short = lane_of(waiting, expected)
            guess = only_a_guess(waiting, options.changed)
            if not said_expected and any(waiting.values()):
                say(f"tempo previsto: {expected:.0f} s" + (", só um palpite, porque há teste pedido que nunca rodou aqui: não passa à frente de quem espera" if guess else ""))
                said_expected = True
            short = short and not guess             # what nobody timed does not pass ahead as a short run
            light = light_ram_mib(waiting, expected) if lane == LIGHT else None
            with suppress(jq.Left), test_turn(description, short, lane, first=first, asked_ns=asked_ns,
                                              leave=called if delivery is not None else None) as ticket, \
                    lane_for_who_waits(ticket, lane, description) as machine_given:
                if delivery is not None:
                    take_answers()
                take_what_passed()                  # the run this one waited for may have been the same
                for (part, e2e), ram_mib, reuse in zip(phases, ceilings, reuses):
                    todo = {name: focused for name, focused in part.items() if name not in results}
                    if not todo:
                        continue
                    # the first word is the suite (its row in the table); the whole label keys the history
                    stage = f"{next(iter(todo)) if len(todo) == 1 else '+'.join(todo)} {mode}".strip()
                    heavy = takes_heavy_lock(todo)
                    place = heavy_place if heavy else machine_place
                    # it enters the queue with one slot, and declares each other one when it opens (MachineRoom)
                    parts = {name: 1 for name, focused in todo.items() if splits(name, focused)}
                    seconds = expected_seconds(todo, options.changed)
                    with place(description, stage, estimate_s=seconds,
                               job_class=job_class(todo, seconds, options.changed, options.measure),
                               guess=only_a_guess(todo, options.changed),
                               **({"need": scheduler.Need(0, False, light, 0.0, 0.0)} if light is not None
                                  else machine_need(todo, e2e, parts, options.changed))) as granted, \
                            tempfile.TemporaryDirectory(prefix="run-tests-") as scratch:
                        if delivery is not None:
                            if not delivery.start():
                                break               # who got the machine first is testing my change: its answer comes sooner
                            take_answers()
                            todo = {name: focused for name, focused in todo.items() if name not in results}
                        machine_given(True)
                        ticket_env = {HELD_ENV: ticket}
                        if heavy:
                            ticket_env |= {scheduler.HELD_ENV: granted[0], scheduler.MEASURE_HELD_ENV: str(granted[1])}
                            # the integration test would write into the main checkout of a worktree
                            env.setdefault(RENDER_OUT_ENV, str(
                                ROOT / "artifacts" / "test-runs" / f"{datetime.now():%Y%m%d-%H%M%S}-animation-integration"))
                        else:
                            ticket_env[scheduler.HELD_ENV] = granted
                        counter = Path(scratch) / "deselected"
                        if options.changed:
                            ticket_env[DESELECTED_ENV] = str(counter)
                            ticket_env["PYTHONPATH"] = os.pathsep.join(
                                p for p in [str(ROOT / "scripts"), os.environ.get("PYTHONPATH", "")] if p)
                        ran_at.append(time.time())
                        state = tree_state() if reuse.write else None

                        def run_one(name: str, focused: list[str]) -> dict:
                            """The suite over the copy as it is now; its result goes to who runs and to `passed/`."""
                            nonlocal state
                            counter.unlink(missing_ok=True)
                            started = time.monotonic()
                            peaks = Peaks()
                            room = MachineRoom(name, ticket_env[scheduler.HELD_ENV], options.changed) if name in parts else Room(1)
                            with output_folder(name, lane) as folder:
                                compiled = compiles(name, folder)
                                try:
                                    code = run_suite(name, focused, python, ram_mib, {**env, **ticket_env}, report_dir,
                                                     quick=options.changed, lane=folder, peaks=peaks, at_once=room,
                                                     touched=files)
                                except KeyboardInterrupt:       # it still may have shown that more is needed
                                    for slots, (used, _) in peaks.by_slots(room.open).items():
                                        keep_peak(name, focused, options.changed, used, False, compiled, slots)
                                    raise
                                finally:
                                    scheduler.note_peak(peaks.private_mib)
                                    warn_over(name, focused, room.open, peaks.private_mib, ticket_env[scheduler.HELD_ENV])
                            seconds = time.monotonic() - started
                            if peaks.tests == 0:
                                nothing_ran.append(name)
                            else:                               # a filter that found nothing took no time
                                keep_seconds(name, focused, options.changed, seconds, code, peaks.commit_mib,
                                             peaks.private_mib, compiled,
                                             100 * peaks.cpu_seconds / seconds / (os.cpu_count() or 1) if seconds else 0.0,
                                             slots=peaks.by_slots(room.open))
                            skipped = sum(int(n) for n in counter.read_text().split()) if counter.exists() else 0
                            after = tree_state() if reuse.write else None
                            if peaks.tests != 0 or code:        # nothing ran: there is nothing to reuse
                                reuse.keep(name, focused, state, after, code, seconds, skipped)
                            state = after
                            return {"code": code, "tests": peaks.tests, "newTestsS": peaks.new_tests_s, "seconds": round(seconds, 1),
                                    "deselected": skipped, "finished": time.time()}

                        def run_together(name: str, focused: list[str]) -> dict | None:
                            """The same suite for who else waits for it (deliveries.py); None when it proved nothing."""
                            nonlocal state
                            team = delivery and delivery.gather(name, focused, lambda file: name in plan_changed([file])[0])
                            if not team:
                                return None
                            mine, record = delivery.name, None
                            try:
                                with team.mounted() as ready:
                                    if ready:
                                        say(f"{name}: {len(team.others) + 1} entregas numa rodada só. Junto com a minha: {some(team.files_but(mine))}")
                                        state = tree_state() if reuse.write else None
                                        record = run_one(name, focused)
                                if record and not record["code"]:
                                    team.answer(record)
                                    together.add(name)
                                    say_together(name, {**record, "with": team.files_but(mine)})
                                    return record
                                say(f"{name}: " + ("falhou com as entregas juntas, o que não diz de quem é: rodo de novo só com a minha"
                                                   if record else "as entregas não couberam numa cópia só: rodo a minha sozinha"))
                                team.keep_apart()
                                team.let_go()                   # they need not wait for the second run
                                state = tree_state() if reuse.write else None
                                return run_one(name, focused)
                            finally:
                                team.let_go()
                                state = tree_state() if reuse.write else None       # what the next suite will see

                        for name, focused in todo.items():
                            record = run_together(name, focused) or run_one(name, focused)
                            results[name] = record["code"]
                            counts.append(record["tests"])
                            new_tests_s += record["newTestsS"]
                            deselected += record["deselected"]
                    machine_given(False)
    except KeyboardInterrupt:
        say("interrompido: a árvore de processos foi encerrada")
        return 130
    finally:
        if delivery is not None:
            delivery.close()
        note_run({"asked": round(asked_ns / 1e9, 1), "ran": round(ran_at[0], 1) if ran_at else None, "ended": round(time.time(), 1),
                  "lane": lane_of(plan, foreseen["expected"])[0], "first": first, **foreseen, "what": description[:200],
                  "suites": results, "together": sorted(together), "reused": sorted(reused),
                  **({"nothingRan": nothing_ran} if nothing_ran else {})})
    results = {name: results[name] for name in plan}
    if options.changed or options.full:
        summarize(results, plan, deselected, options.changed, reused, left_out, touched, together)
    if new_tests_s > time_limit.PHASE_BUDGET_S:
        say(f"aviso: os testes novos destes arquivos somam {new_tests_s:.0f} s; o orçamento de uma fase é "
            f"{time_limit.PHASE_BUDGET_S} s (docs/index.html#tempo-dos-testes-novos). Não reprova")
    code = next((code for code in results.values() if code), 0)
    if code and others:
        say(f"há {len(others)} arquivo(s) mexido(s) fora dos caminhos que você passou, que podem ser a causa: {some(others)}")
    if counts and not any(count is None or count for count in counts) and not reused and not code:
        say("nenhum teste rodou. Isto não é um «ok»")
        return NO_TEST_FOUND
    if no_rule:
        say_no_rule(no_rule)
    return code or (NO_RULE if no_rule else 0)


def some(names: list[str], limit: int = 8) -> str:
    return ", ".join(names[:limit]) + (f" e mais {len(names) - limit}" if len(names) > limit else "")


def say_no_rule(files: list[str]) -> None:
    say(f"NADA testou {some(files)}: nenhuma regra conhece esse caminho. Rode a suíte dele pelo nome e peça a regra a quem "
        "cuida de scripts/run_tests.py (CHANGE_RULES, ou NO_SUITE se for só texto)")


if __name__ == "__main__":
    sys.exit(main())
