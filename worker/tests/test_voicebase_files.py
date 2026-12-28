"""Os arquivos da base de voz numa pasta que não aceita arquivo novo: o erro vem na hora."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
# Num programa à parte, que o teste encerra: com tempfile, o Windows faria o Python tentar dois bilhões de nomes.
REFUSED = f"""import sys; from pathlib import Path; sys.path.insert(0, r'{ROOT}')
from worker.narration.voicebase import manifest, prepare
folder = Path(sys.argv[1])
def scratch():
    with prepare._scratch(folder): pass
for write in (lambda: manifest.save(folder, {{}}), scratch):
    try: write(); print('gravou')
    except PermissionError: print('recusado')
"""


@pytest.mark.skipif(os.name != "nt", reason="o tempfile só insiste no Windows")
def test_a_folder_without_permission_is_an_error_at_once(tmp_path):
    rule = ["icacls", str(tmp_path)]
    subprocess.run([*rule, "/deny", "*S-1-1-0:(WD,AD)"], check=True, capture_output=True)     # Todos: nem arquivo nem pasta nova
    try:
        r = subprocess.run([sys.executable, "-c", REFUSED, str(tmp_path)], capture_output=True, text=True, timeout=15)
    finally:
        subprocess.run([*rule, "/remove:d", "*S-1-1-0"], check=True, capture_output=True)
    assert r.stdout.split() == ["recusado"] * 2, r.stderr
    assert not list(tmp_path.iterdir())
