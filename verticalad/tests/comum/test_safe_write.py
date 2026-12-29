"""safe_write.py: a file is replaced whole, a reader that holds it for a moment is waited for, and one that never lets go is an error."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import adpaths
from media import safe_write

real_replace = os.replace


@pytest.fixture
def held(monkeypatch):
    """held(n): the next n replacements find the file open by somebody. Gives the list of waits, which take no time here."""
    waits = []
    monkeypatch.setattr(safe_write.time, "sleep", waits.append)

    def hold(times):
        errors = [PermissionError(13, "aberto por outro programa", str(i)) for i in range(times)]

        def replace(src, dst):
            if errors:
                raise errors.pop(0)
            real_replace(src, dst)
        monkeypatch.setattr(safe_write.os, "replace", replace)
        return waits
    return hold


def test_the_folder_is_made_and_the_file_replaced_without_leftovers(tmp_path):
    path = tmp_path / "review" / "listen.json"
    safe_write.write_json(path, {"a": "ç"})
    assert json.loads(path.read_text(encoding="utf-8")) == {"a": "ç"}
    safe_write.write_json(path, {"a": 2})
    assert json.loads(path.read_text(encoding="utf-8")) == {"a": 2}
    assert [f.name for f in path.parent.iterdir()] == ["listen.json"]


@pytest.mark.parametrize(("how", "text"), [({}, '{"b": "ç", "a": [1]}'), ({"indent": 1}, '{\n "b": "ç",\n "a": [\n  1\n ]\n}'),
                                           ({"indent": 2, "end": "\n"}, '{\n  "b": "ç",\n  "a": [\n    1\n  ]\n}\n')])
def test_the_text_is_the_one_each_file_had(tmp_path, how, text):
    safe_write.write_json(tmp_path / "novo.json", {"b": "ç", "a": [1]}, **how)
    (tmp_path / "como-antes.json").write_text(text, encoding="utf-8")
    assert (tmp_path / "novo.json").read_bytes() == (tmp_path / "como-antes.json").read_bytes()


def test_a_reader_that_lets_go_is_waited_for(tmp_path, held):
    path = tmp_path / "review.json"
    path.write_text("antes", encoding="utf-8")
    waits = held(3)
    safe_write.write_text(path, "depois")
    assert path.read_text(encoding="utf-8") == "depois" and waits == [safe_write.WAIT_S] * 3
    assert [f.name for f in tmp_path.iterdir()] == ["review.json"]


def test_the_app_reading_the_stems_does_not_stop_the_build(tmp_path, held):
    """The manifest of the stems used to be written apart, and the build stopped when the app had it open."""
    import ad_delivery
    import ad_sound
    write = lambda total: ad_delivery.write_stems_manifest(tmp_path, fps=30, frames=30, total=total, mix=ad_sound.MIX_DEFAULTS, output=tmp_path / "a.mp4")
    write(1.0)
    waits = held(3)
    assert json.loads(write(2.0).read_text(encoding="utf-8"))["total"] == 2.0 and len(waits) == 3
    assert [f.name for f in (tmp_path / "stems").iterdir()] == ["stems.json"]


def test_nobody_writes_a_small_file_apart():
    """A text written beside the file and put in its place is safe_write's work, which waits for who is reading. The files left out give way
    on purpose: what they write is a copy another build may be making at the same moment."""
    apart = re.compile(r"(\w+)\.write_text\((?:(?!\ndef ).)*?os\.replace\(\1,", re.S)
    media = Path(safe_write.__file__).resolve().parent
    assert {p.name for home in (media, adpaths.SCRIPTS) for p in home.rglob("*.py") if "tests" not in p.parts and apart.search(p.read_text(encoding="utf-8"))} == {"safe_write.py", "adcolor.py", "media_cache.py", "reuse_report.py"}


def test_a_reader_that_never_lets_go_is_the_error_of_windows(tmp_path, held):
    path = tmp_path / "review.json"
    path.write_text("antes", encoding="utf-8")
    waits = held(10 ** 4)
    with pytest.raises(PermissionError, match="aberto por outro programa"):
        safe_write.write_text(path, "depois")
    assert sum(waits) < 1 and len(waits) == safe_write.TRIES - 1
    assert path.read_text(encoding="utf-8") == "antes" and [f.name for f in tmp_path.iterdir()] == ["review.json"]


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


def test_another_error_is_not_waited_for(tmp_path, held, monkeypatch):
    waits = held(0)
    monkeypatch.setattr(safe_write.os, "replace", lambda *_: (_ for _ in ()).throw(OSError(28, "disco cheio")))
    with pytest.raises(OSError, match="disco cheio"):
        safe_write.write_text(tmp_path / "review.json", "depois")
    assert not waits and not list(tmp_path.iterdir())
