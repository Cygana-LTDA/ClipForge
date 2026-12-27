"""The parts of scripts/run_tests.py, one subject each; who uses whom is in docs/index.html#rodador-por-dentro.

A part calls another by the name of its module (`builds.compiles(...)`, never `from testrunner.builds import compiles`): a test
that replaces a name there replaces it for everybody, and one that looks for it in the wrong part fails at once. No part
imports run_tests, and there is no circle: scripts/tests/test_testrunner_parts.py reads the imports.
"""
import sys
from pathlib import Path

# The parts import the files beside run_tests.py and the queue of the machine by name, wherever the program started.
for _folder in (Path(__file__).resolve().parents[2] / "scheduler", Path(__file__).resolve().parents[1]):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))
