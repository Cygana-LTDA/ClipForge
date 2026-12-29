"""Puts every subject folder of this module, the machine scheduler (scheduler/) and the repository, for `import audio` and `from media import`, on sys.path.

The scripts are plain modules that import each other by name, so a script that imports one of another folder starts
with these two lines (scripts/tests/test_ad_subjects.py checks it):

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)

The folders go in front of the installed packages on purpose: `build` also exists on PyPI. The repository goes last: nothing at its root may win
over the standard library or over a name of this module.
"""
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parents[1]
SCHEDULER = REPO / "scheduler"
SUBJECTS = ("comum", "montagem", "legenda", "trilha", "recorte", "material", "revisao")

for _folder in (SCHEDULER, *(SCRIPTS / name for name in SUBJECTS)):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))
if str(REPO) not in sys.path:
    sys.path.append(str(REPO))
