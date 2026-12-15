import sys
from pathlib import Path

# The voice scripts are standalone modules (run as `python script.py` from
# their folder), so the tests import them from the same directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "voice"))
