"""Whether the DLLs of a lane are of the C# there is now: what has to be compiled, and what MSBuild would wrongly keep."""
from __future__ import annotations

import json
import os
from contextlib import suppress
from pathlib import Path

import suite_map
from testrunner import common

# Physical memory of a .NET build from nothing (measured, 24/12/2026), and of a focused run that compiles nothing before
# this machine has its own numbers. Compiling is most of what such a run uses, so it is told apart.
DOTNET_BUILD_MIB = {"api": 860, "core": 330}
DOTNET_TEST_MIB = 450
DOTNET_BUILD_S = 15             # after a change of some files; it is what best fits the focused runs of 24/12/2026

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


def outdated_dlls(lane: str, root: Path = common.ROOT, sources: dict[str, list[int]] | None = None) -> dict[str, Path]:
    """{project: its DLL in obj/} of those MSBuild would take for good and that may not have the C# of now."""
    output = root / common.DOTNET_OUTPUT / lane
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


def before_the_build(lane: str, root: Path = common.ROOT) -> None:
    """Right before MSBuild, by who holds the folder: takes away the DLLs it would wrongly keep, and writes down the sources
    it is going to read. Taken before it reads them, so what is saved from here on is seen as new by the next build."""
    sources = dotnet_sources(root)
    if old := outdated_dlls(lane, root, sources):
        common.say(f"{', '.join(sorted(old))}: compilo de novo, porque um arquivo mudou durante a última compilação ou veio com data antiga (ou a pasta é de antes desta conferência)")
        for dll in old.values():
            dll.unlink(missing_ok=True)
    stamp = root / common.DOTNET_OUTPUT / lane / SOURCES_SEEN
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.with_suffix(".tmp").write_text(json.dumps(sources), encoding="utf-8")
    os.replace(stamp.with_suffix(".tmp"), stamp)


def compiles(suite: str, lane: str, root: Path = common.ROOT) -> bool:
    """Whether a .NET suite has C# newer than what this lane compiled last. The tests of the other suite do not count, and
    neither does what only the other one compiled: each has a copy of every DLL it uses beside its own."""
    if suite not in DOTNET_BUILD_MIB:
        return False
    own, *others = sorted((Path(suite_map.SUITES[s][0].target).stem for s in DOTNET_BUILD_MIB), key=lambda name: name != Path(suite_map.SUITES[suite][0].target).stem)
    built = max((p.stat().st_mtime for p in (root / common.DOTNET_OUTPUT / lane / "bin" / own / "debug").glob("ClipForge.*.dll")), default=0.0)
    for base, folders, files in os.walk(root / "backend"):
        folders[:] = [f for f in folders if f not in ("bin", "obj", *others)]
        for name in files:
            try:
                if name.endswith((".cs", ".csproj", ".props")) and os.stat(os.path.join(base, name)).st_mtime > built:
                    return True
            except OSError:
                return True                         # it went away while we looked
    return any(project not in others for project in outdated_dlls(lane, root))
