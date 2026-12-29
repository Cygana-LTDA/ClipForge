"""The old addresses (skills/clipforge-vertical-ad/scripts, covers and renderer/site.cjs) still work. They and this file
go away when the three machines are on the new version (_movido.py)."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
OLD = REPO / "skills" / "clipforge-vertical-ad"
SHORTCUTS = sorted(p.stem for p in (OLD / "scripts").glob("*.py") if p.stem != "_movido")
sys.path.append(str(OLD / "scripts"))      # last: only _movido is taken from there
import _movido  # noqa: E402

sys.path.remove(str(OLD / "scripts"))


def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          cwd=REPO, timeout=120, **kwargs)


def test_every_shortcut_has_one_new_address():
    assert {"adlib", "build", "review", "whisper_lock"} <= set(SHORTCUTS)
    for name in SHORTCUTS:
        assert _movido.new_address(name).is_file()
        assert _movido.new_address(name).relative_to(REPO).as_posix() in (OLD / "scripts" / f"{name}.py").read_text(encoding="utf-8")


@pytest.mark.parametrize("name, args", [
    ("build", ["--help"]), ("build", ["nao-existe.json"]), ("review", ["nao-existe.json", "--work", "nao-existe"]),
    ("music", []), ("scheduler", ["--status"]), ("render_lock", ["--status"]),
    ("whisper_lock", ["--", sys.executable, "-c", "import sys; print('dentro'); sys.exit(7)"]),
])
def test_the_old_command_gives_what_the_new_one_gives(name, args):
    old, new = run(sys.executable, OLD / "scripts" / f"{name}.py", *args), run(sys.executable, _movido.new_address(name), *args)
    # --status prints the CPU and RAM of the moment: the numbers may move between the two runs
    assert (old.returncode, re.sub(r"[\d,]+", "#", old.stdout)) == (new.returncode, re.sub(r"[\d,]+", "#", new.stdout))
    # a traceback names two more files on the old address: the last line is the message
    assert old.stderr.splitlines()[-1:] == new.stderr.splitlines()[-1:]


@pytest.mark.parametrize("args, new", [
    (["--mood", "nao-existe"], ["-m", "audio", "clima"]),
    (["--mood", "punchy", "--edit", "nao-existe.json", "--work", "nao-existe"], [_movido.GENERATOR_FOR_AN_AD])])
def test_the_old_music_generator_goes_to_the_sound_module_or_to_the_ad_it_follows(args, new):
    old, new = run(sys.executable, OLD / "scripts" / "musicgen.py", *args), run(sys.executable, *new, *args)
    assert old.returncode == new.returncode != 0 and old.stdout == new.stdout
    assert old.stderr.splitlines()[-1:] == new.stderr.splitlines()[-1:] != []


def test_importing_from_the_old_folder_gives_the_real_modules():
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import build, adlib, render_lock, adpaths, musicgen; "
            "print(build.__file__, adlib.__file__, render_lock.__file__, build.adlib is adlib, "
            "build.BuildTurns is render_lock.BuildTurns, musicgen.__name__, sep=chr(10))")
    r = run(sys.executable, "-c", code, OLD / "scripts")
    assert r.returncode == 0, r.stderr
    new = [str(_movido.new_address(n)) for n in ("build", "adlib", "render_lock")]
    assert r.stdout.splitlines() == [*new, "True", "True", "audio.compor.climas"]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
def test_the_old_site_tool_answers_like_the_new_one():
    for args in ([], ["hash", "nao-existe.json"]):
        old = run("node", OLD / "renderer" / "site.cjs", *args)
        new = run("node", REPO / "verticalad" / "renderer" / "site.cjs", *args)
        assert (old.returncode, old.stdout) == (new.returncode, new.stdout)
    r = run("node", "-e", "console.log(Object.keys(require('./skills/clipforge-vertical-ad/renderer/site.cjs')).length)")
    assert int(r.stdout) > 3, r.stderr
