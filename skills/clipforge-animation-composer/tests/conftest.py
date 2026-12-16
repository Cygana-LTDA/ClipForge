"""Shared pytest setup for the clipforge-animation-composer Skill: composer.py is a plain module in
scripts/ (not a package), so tests import it by putting that folder on sys.path."""
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
