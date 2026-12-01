"""Shared pytest setup for the clipforge-vertical-ad Skill: the scripts are plain modules in
scripts/ (not a package), so tests import them by putting that folder on sys.path."""
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
