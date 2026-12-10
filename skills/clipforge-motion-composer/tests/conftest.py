"""pytest da Skill clipforge-motion-composer: os scripts são módulos soltos em scripts/ (sem pacote),
então os testes os importam pondo essa pasta no sys.path. A pasta de entrega de cada teste fica num
Clips temporário (CLIPFORGE_CLIPS), nunca no Clips da máquina."""
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


@pytest.fixture(autouse=True)
def _clips_isolado(tmp_path_factory, monkeypatch):
    clips = tmp_path_factory.mktemp("clips") / "Clips"
    clips.mkdir()
    monkeypatch.setenv("CLIPFORGE_CLIPS", str(clips))
    monkeypatch.delenv("CLIPFORGE_MOTION_API", raising=False)
    import motion_base
    monkeypatch.setattr(motion_base, "TEMA", motion_base.TEMA_ECOSSISTEMA)
    return clips
