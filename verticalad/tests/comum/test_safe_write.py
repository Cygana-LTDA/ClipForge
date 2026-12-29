"""The small files of the ad go through media/safe_write.py: the build waits for who is reading one, nobody writes one apart, and a folder without
permission is an error at once. What safe_write does by itself is in media/tests."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import adpaths
from media import safe_write


def test_the_app_reading_the_stems_does_not_stop_the_build(tmp_path, monkeypatch):
    """The manifest of the stems used to be written apart, and the build stopped when the app had it open."""
    import ad_delivery
    import ad_sound
    write = lambda total: ad_delivery.write_stems_manifest(tmp_path, fps=30, frames=30, total=total, mix=ad_sound.MIX_DEFAULTS, output=tmp_path / "a.mp4")
    write(1.0)
    waits, busy, real_replace = [], [PermissionError(13, "aberto por outro programa")] * 3, os.replace

    def replace(src, dst):
        if busy:
            raise busy.pop()
        real_replace(src, dst)
    monkeypatch.setattr(safe_write.time, "sleep", waits.append)
    monkeypatch.setattr(safe_write.os, "replace", replace)
    assert json.loads(write(2.0).read_text(encoding="utf-8"))["total"] == 2.0 and len(waits) == 3
    assert [f.name for f in (tmp_path / "stems").iterdir()] == ["stems.json"]


def test_nobody_writes_a_small_file_apart():
    """A text written beside the file and put in its place is safe_write's work, which waits for who is reading. The two files left out give way
    on purpose: what they write is a copy another build may be making at the same moment."""
    apart = re.compile(r"(\w+)\.write_text\((?:(?!\ndef ).)*?os\.replace\(\1,", re.S)
    media = Path(safe_write.__file__).resolve().parent
    assert {p.name for home in (media, adpaths.SCRIPTS) for p in home.rglob("*.py") if "tests" not in p.parts and apart.search(p.read_text(encoding="utf-8"))} == {"safe_write.py", "adcolor.py", "media_cache.py"}


# In a program of its own, which the test ends: whoever goes back to tempfile makes it try two billion names in a folder without permission.
REFUSED = """import sys; from pathlib import Path; sys.path.insert(0, r'{scripts}')
import adpaths, ad_files; from media import media_cache, safe_write
file = Path(sys.argv[1]) / 'review.json'
for write in (lambda: safe_write.write_text(file, 'x'), lambda: media_cache.temp_for(file), lambda: ad_files.temp_sibling(file)):
    try: write(); print('gravou')
    except PermissionError: print('recusado')
"""


@pytest.mark.skipif(os.name != "nt", reason="tempfile only insists on Windows")
def test_a_folder_without_permission_is_an_error_at_once(tmp_path):
    code = REFUSED.format(scripts=adpaths.SCRIPTS)
    rule = ["icacls", str(tmp_path)]
    subprocess.run([*rule, "/deny", "*S-1-1-0:(WD)"], check=True, capture_output=True)       # Everyone: no new files
    try:
        r = subprocess.run([sys.executable, "-c", code, str(tmp_path)], capture_output=True, text=True, timeout=15)
    finally:
        subprocess.run([*rule, "/remove:d", "*S-1-1-0"], check=True, capture_output=True)
    assert r.stdout.split() == ["recusado"] * 3, r.stderr
    assert not list(tmp_path.iterdir())
