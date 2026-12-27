"""scripts/ffmpeg-version.ps1, which setup.ps1 runs: it says the version, warns about another one and never blocks."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = ROOT / "backend/src/ClipForge.Api/appsettings.json"
# YtDlpHealthTests.cs reads the same examples: the setup and the application say the same
EXAMPLES = json.loads((ROOT / "scripts/tests/ffmpeg-versions.json").read_text(encoding="utf-8"))
# A function hides the program of the same name, so the FFmpeg of the machine does not matter. 3>&1: the warnings.
RUN = """
$ErrorActionPreference = 'Stop'
$said = foreach ($line in (Get-Content -Raw -Encoding UTF8 lines.json | ConvertFrom-Json)) {
    function ffmpeg { $line }
    function ffprobe { $line }
    , @(& $env:CLIPFORGE_SCRIPT -Settings settings.json 3>&1 | ForEach-Object { $_.Message })
}
[IO.File]::WriteAllText((Join-Path $PWD 'said.json'), (ConvertTo-Json @($said)))
"""


@pytest.mark.skipif(not shutil.which("powershell"), reason="needs Windows PowerShell")
def test_the_setup_says_what_the_application_says(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIPFORGE_SCRIPT", str(ROOT / "scripts/ffmpeg-version.ps1"))
    (tmp_path / "settings.json").write_text(json.dumps({"Ffmpeg": {"TestedVersion": EXAMPLES["tested"]}}), encoding="utf-8")
    (tmp_path / "lines.json").write_text(json.dumps([case["line"] for case in EXAMPLES["cases"]]), encoding="utf-8")
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", RUN], cwd=tmp_path, check=True, capture_output=True)
    said = json.loads((tmp_path / "said.json").read_text(encoding="utf-8"))
    assert said == [[case["says"].replace("PROGRAMA", program) for program in ("FFmpeg", "ffprobe")] if case["says"] else [] for case in EXAMPLES["cases"]]


def test_the_setup_runs_it_and_the_message_keeps_its_accents():
    # Windows PowerShell reads a script without the mark in the code page of the system
    for name in ("setup.ps1", "ffmpeg-version.ps1"):
        assert (ROOT / "scripts" / name).read_bytes().startswith(b"\xef\xbb\xbf")
    assert "ffmpeg-version.ps1" in (ROOT / "scripts/setup.ps1").read_text(encoding="utf-8-sig")
    assert re.fullmatch(r"\d+(\.\d+)+", json.loads(SETTINGS.read_text(encoding="utf-8"))["Ffmpeg"]["TestedVersion"])
