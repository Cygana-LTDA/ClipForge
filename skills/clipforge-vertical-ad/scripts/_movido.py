"""Old address of the vertical ad scripts and of the machine queue.

Until 22/12/2026 they lived in this folder. A command written down before that (a message, a note, a video folder that
is already set up) still works through the files beside this one: each runs the new file in this same process, with the
same arguments, output, exit code and Ctrl+C, or hands the real module to whoever imports it.

They all go away together, with verticalad/tests/comum/test_atalhos.py, when the three machines are on the new version.
Nothing in the repository may use them (scripts/check_skills.py refuses it).
"""
import importlib.util
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


# The music generator is of the sound module now. With --edit it follows an ad, and then its new address is a command of the ad.
GENERATOR = REPO / "audio" / "comandos" / "climas.py"
GENERATOR_FOR_AN_AD = REPO / "verticalad" / "scripts" / "trilha" / "generate_track.py"


def new_address(name: str) -> Path:
    if name == "musicgen":
        return GENERATOR
    found = [*(REPO / "verticalad" / "scripts").glob(f"*/{name}.py"), *(REPO / "scheduler").glob(f"{name}.py")]
    if len(found) != 1:
        raise ImportError(f"{name}.py: esperava um arquivo novo, achei {len(found)}")
    return found[0]


def forward(module: str, old: str) -> None:
    """What an old file does: run its new address as the program, or become the real module."""
    new = new_address(Path(old).stem)
    if new == GENERATOR:
        if any(a.split("=")[0] == "--edit" for a in sys.argv[1:]):
            new = GENERATOR_FOR_AN_AD
        else:
            sys.path.append(str(REPO))
            import audio
            if module == "__main__":
                raise SystemExit(audio.generate_track())
            sys.modules[module] = importlib.import_module("audio.compor.climas")
            return
    if module == "__main__":
        # as if the new file had been called: its folder first, this one out of the way
        sys.path[:] = [str(new.parent), *(p for p in sys.path if Path(p or ".").resolve() != HERE)]
        sys.argv[0] = str(new)
        runpy.run_path(str(new), run_name="__main__")
        return
    scripts = str(REPO / "verticalad" / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import adpaths  # noqa: F401  (the new folders in front of this one)
    spec = importlib.util.spec_from_file_location(module, new)
    real = importlib.util.module_from_spec(spec)
    sys.modules[module] = real               # the import machinery returns what is here when this file ends
    spec.loader.exec_module(real)
