"""A porta da narração (audio/narracao/__init__.py), aberta de fora: num processo novo, sem as pastas que os outros testes põem no caminho."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CODE = """import sys; sys.path.append(sys.argv[1])
from audio.narracao import {names}
import audio.narracao as porta
print({show})
"""


def opened(names: str, show: str) -> str:
    r = subprocess.run([sys.executable, "-c", CODE.format(names=names, show=show), str(ROOT)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def test_the_normalizers_open_without_numpy_and_without_the_rest_of_the_sound():
    """The benchmark reads them in environments that have only the standard library."""
    rest = "[m for m in sys.modules if m.startswith('audio.') and not m.startswith('audio.narracao') or m == 'numpy']"
    assert opened("normalize_en, normalize_ptbr, textprep", f"{rest}, textprep.normalize_ptbr is normalize_ptbr") == "[] True"


def test_every_name_of_the_door_opens_and_no_other_does():
    assert opened("blind, evaluate, importer, manifest, metrics",
                  "all(getattr(porta, nome) for nome in porta.__all__), hasattr(porta, 'audio_post'), sys.path[-1].endswith('narracao')") == "True False True"
