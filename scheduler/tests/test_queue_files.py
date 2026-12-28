"""The small files of the queue (jobqueue.write_json_atomic): what a folder that takes no new file does to who writes them."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

import jobqueue

# In a program of its own, which the test ends: whoever goes back to tempfile makes it try two billion names there.
REFUSED = f"""import sys; from pathlib import Path; sys.path.insert(0, r'{Path(jobqueue.__file__).parent}')
import jobqueue as jq
folder = Path(sys.argv[1])
try: jq.write_json_atomic(folder / 'machine.json', {{}}); print('gravou')
except PermissionError: print('recusado')
jq._write_running(folder / 'queue', jq.parse_ticket(Path('00000000000000000001-1.ticket')), 'render')
print('segue')
"""


@pytest.mark.skipif(os.name != "nt", reason="tempfile only insists on Windows")
def test_a_folder_without_permission_is_an_error_at_once_and_never_costs_the_turn(tmp_path):
    rule = ["icacls", str(tmp_path)]
    subprocess.run([*rule, "/deny", "*S-1-1-0:(WD)"], check=True, capture_output=True)       # Everyone: no new files
    try:
        r = subprocess.run([sys.executable, "-c", REFUSED, str(tmp_path)], capture_output=True, text=True, timeout=15)
    finally:
        subprocess.run([*rule, "/remove:d", "*S-1-1-0"], check=True, capture_output=True)
    assert r.stdout.split() == ["recusado", "segue"], r.stderr
    assert not list(tmp_path.iterdir())


def test_what_is_written_takes_the_place_of_the_old_one_and_leaves_nothing_beside_it(tmp_path):
    for value in ("antes", "depois ç"):
        assert jobqueue.write_json_atomic(tmp_path / "a.json", {"valor": value})
    jobqueue._write_running(tmp_path / "queue", jobqueue.parse_ticket(Path("00000000000000000001-1.ticket")), "render")
    assert "depois ç" in (tmp_path / "a.json").read_text(encoding="utf-8")
    assert jobqueue.read_running(tmp_path / "queue")["description"] == "render"
    assert sorted(f.name for f in tmp_path.iterdir()) == ["a.json", "running.json"]
