"""Puts every subject folder of this module and the machine scheduler (scheduler/) on sys.path.

The scripts are plain modules that import each other by name, so a script that imports one of another folder starts
with these two lines (scripts/tests/test_ad_subjects.py checks it):

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)

In front of the installed packages on purpose: `build` also exists on PyPI.
"""
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SCHEDULER = SCRIPTS.parents[1] / "scheduler"
SUBJECTS = ("comum", "montagem", "legenda", "trilha", "recorte", "material", "revisao")

for _folder in (SCHEDULER, *(SCRIPTS / name for name in SUBJECTS)):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))
