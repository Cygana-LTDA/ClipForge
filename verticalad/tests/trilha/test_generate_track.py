"""generate_track.py: a track made by code to fit one ad (python -m audio clima makes it)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "trilha" / "generate_track.py"
SR = 48000


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def test_edit_mode_fits_video_and_anchor(tmp_path):
    """--edit/--work: duration = edit total, drop on the anchor word (timing.js of the build)."""
    timing = {"fps": 30, "frames": 240, "total": 8.0,
              "words": {"T1": [["ola", 1.2, 1.5], ["mundo", 1.6, 2.0]], "T2": [["compre", 4.2, 4.6], ["agora", 4.7, 5.0]]}}
    work = tmp_path / "work"; work.mkdir()
    (work / "timing.js").write_text(f"window.TIMING = {json.dumps(timing)};\n", encoding="utf-8")
    edit = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "teste", "brand": "atomx",
            "source": "nao-usado.mov", "fps": 30, "frame": {}, "intro": {"seconds": 1.0},
            "takes": [{"id": "T1", "start": 0, "end": 3, "text": "ola mundo"},
                      {"id": "T2", "start": 3, "end": 6, "text": "compre agora"}],
            "endCard": {"seconds": 1.0}, "overlay": {"timeline": "timeline.js"}, "output": "x.mp4"}
    (tmp_path / "edit.json").write_text(json.dumps(edit), encoding="utf-8")
    out = tmp_path / "fit.wav"
    r = run("--mood", "punchy", "--edit", tmp_path / "edit.json", "--work", work, "--drop-on", "T2:compre", "--out", out, "--json")
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout.strip().splitlines()[-1])
    assert info["duration"] == pytest.approx(8.0, abs=1 / SR)
    assert info["dropAt"] == pytest.approx(4.2, abs=1e-6)


def test_it_only_makes_the_track_of_an_ad():
    r = run("--mood", "punchy", "--duration", "8", "--out", "x.wav")
    assert r.returncode == 2 and "python -m audio clima" in r.stderr
