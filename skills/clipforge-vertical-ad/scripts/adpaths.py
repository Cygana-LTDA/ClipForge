"""Puts the folder of the machine scheduler (scheduler/) on sys.path: its files are plain modules, imported by name."""
import sys
from pathlib import Path

SCHEDULER = Path(__file__).resolve().parents[3] / "scheduler"
if str(SCHEDULER) not in sys.path:
    sys.path.insert(0, str(SCHEDULER))
