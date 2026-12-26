"""scripts/ffmpeg-version.ps1, which setup.ps1 runs: it says the version, warns about another one and never blocks."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = ROOT / "backend/src/ClipForge.Api/appsettings.json"


@pytest.mark.skipif(not (shutil.which("powershell") and shutil.which("ffmpeg")), reason="needs Windows PowerShell and FFmpeg")
def test_another_version_is_a_warning_and_the_tested_one_is_not(tmp_path):
    installed = re.match(r"ffmpeg version ([^\s-]+)", subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout)[1]

    def said(tested):
        settings = tmp_path / f"{tested}.json"
        settings.write_text(json.dumps({"Ffmpeg": {"TestedVersion": tested}}), encoding="utf-8")
        return subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts/ffmpeg-version.ps1"),
                                 "-Settings", str(settings)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    same, other = said(installed), said("0.1")
    (same_text, _), (other_text, _) = same.communicate(), other.communicate()
    assert (same.returncode, other.returncode) == (0, 0)
    assert f"FFmpeg {installed}".encode() in same_text and b"testado com" not in same_text
    # the console breaks the line where it ends
    assert b"testado com o 0.1" in b" ".join(other_text.split())


def test_the_setup_runs_it_and_the_message_keeps_its_accents():
    # Windows PowerShell reads a script without the mark in the code page of the system
    for name in ("setup.ps1", "ffmpeg-version.ps1"):
        assert (ROOT / "scripts" / name).read_bytes().startswith(b"\xef\xbb\xbf")
    assert "ffmpeg-version.ps1" in (ROOT / "scripts/setup.ps1").read_text(encoding="utf-8-sig")
    assert re.fullmatch(r"\d+(\.\d+)+", json.loads(SETTINGS.read_text(encoding="utf-8"))["Ffmpeg"]["TestedVersion"])
