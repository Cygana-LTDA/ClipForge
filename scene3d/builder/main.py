"""Entry point of the builder inside Blender (see scene3d/builder/__init__.py for the command).

    blender -b --factory-startup ... -P scene3d/builder/main.py -- --input <render-input.json>

Puts the repository root on sys.path (Blender's Python does not know the repository) and runs one
session; the exit code is run.main's (0 ok, 2 refused input, 3 failure).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scene3d.builder import run  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser(prog="scene3d/builder/main.py")
ap.add_argument("--input", required=True)
args = ap.parse_args(argv)
sys.exit(run.main(args.input))
