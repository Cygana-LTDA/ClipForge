"""testrunner/builds.py: when the C# has to be compiled again."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import builds, common  # noqa: E402


def test_a_run_compiles_when_a_source_is_newer_than_what_the_lane_built(tmp_path):
    source = tmp_path / "backend" / "src" / "A.cs"
    source.parent.mkdir(parents=True)
    source.write_text("class A;", encoding="utf-8")
    assert builds.compiles("api", common.LIGHT, tmp_path) and not builds.compiles("scripts", common.LIGHT, tmp_path)
    built = tmp_path / common.DOTNET_OUTPUT / common.LIGHT / "bin" / "ClipForge.Api.Tests" / "debug" / "ClipForge.Api.dll"
    built.parent.mkdir(parents=True)
    built.write_bytes(b"")
    os.utime(source, (1000, 1000))
    assert not builds.compiles("api", common.LIGHT, tmp_path)
    assert builds.compiles("api", common.QUICK, tmp_path)
    os.utime(source, (time.time() + 60,) * 2)
    assert builds.compiles("api", common.LIGHT, tmp_path)


def test_a_source_saved_during_the_build_is_compiled_by_the_next_one(tmp_path, capfd):
    """MSBuild looks at dates: the DLL came out newer than a file it did not have, and the lane kept the old code."""
    lane, output = common.QUICK, tmp_path / common.DOTNET_OUTPUT / common.QUICK
    api, core = (tmp_path / "backend" / "src" / f"ClipForge.{name}" / "A.cs" for name in ("Api", "Core"))
    shared = tmp_path / "backend" / "tests" / "Shared" / "B.cs"
    dlls = [output / "obj" / name / "debug" / f"{name}.dll" for name in ("ClipForge.Api", "ClipForge.Core", *builds.DOTNET_TESTS)]

    def save(path, at, text="class A;"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        os.utime(path, (at, at))

    def build(at):
        """What MSBuild writes: only the DLLs that are missing. Gives the projects compiled again."""
        builds.before_the_build(lane, tmp_path)
        again = [dll.stem for dll in dlls if not dll.is_file()]
        for dll in dlls:
            if not dll.is_file():
                save(dll, at)
        return again
    for path in (api, core, shared):
        save(path, 1000)
    assert len(build(1010)) == 4 and build(1020) == []                  # nothing changed, nothing is compiled
    save(api, 1005, "class Outra;")                                     # saved after the compiler read it
    assert builds.compiles("api", lane, tmp_path)
    assert build(1030) == ["ClipForge.Api"] and "ClipForge.Api: compilo de novo" in "".join(capfd.readouterr())
    assert build(1040) == []
    save(shared, 500, "class Antiga;")                                  # an old date, as a copied file brings
    assert build(1050) == list(builds.DOTNET_TESTS)
    save(core, 2000)                                                    # newer than the DLL: MSBuild sees it by itself
    assert build(1060) == [] and builds.outdated_dlls(lane, tmp_path) == {}
    (output / builds.SOURCES_SEEN).unlink()                          # a folder of before: once, all of it
    os.utime(core, (1000, 1000))
    assert len(build(1070)) == 4


def test_what_the_other_net_suite_compiled_does_not_count(tmp_path):
    output = tmp_path / common.DOTNET_OUTPUT / common.LIGHT / "bin"
    tests = tmp_path / "backend" / "tests" / "ClipForge.Core.Tests" / "A.cs"
    for path in (tests, output / "ClipForge.Core.Tests" / "debug" / "ClipForge.Core.dll"):
        path.parent.mkdir(parents=True)
        path.write_text("")
    assert not builds.compiles("core", common.LIGHT, tmp_path)
    dll = output / "ClipForge.Api.Tests" / "debug" / "ClipForge.Api.dll"
    dll.parent.mkdir(parents=True)
    dll.write_text("")
    os.utime(tests, (time.time() + 60,) * 2)
    assert builds.compiles("core", common.LIGHT, tmp_path) and not builds.compiles("api", common.LIGHT, tmp_path)
