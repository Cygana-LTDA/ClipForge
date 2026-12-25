"""As histórias aprovadas (pixelstudio/historias/): cada uma ainda abre no estúdio de hoje, com o elenco, os lugares e os tempos do vídeo aprovado.
Nada é desenhado: comparar pixels é trabalho de quem mexe no desenho (historias/<nome>/LEIA.md diz o que foi conferido)."""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parents[1]
HISTORIAS = sorted(p.parent for p in (BASE / "historias").glob("*/video.py"))
GERADO = re.compile(r"\.(mp4|wav|m4a|mp3|ogg|flac|webm|png|jpe?g|npz|log|zip)$", re.I)
# cada história num processo: elas têm módulos com o mesmo nome e registram lugares e efeitos no estúdio inteiro
ABRE = """
import sys,json; sys.path.insert(0,sys.argv[1]); import estudio,render_,gente,salas_
v=render_.carrega(sys.argv[2]).monta()
P=[q for p in v.planos for q in [p,*(p.quadros or [])]]; quem={a.quem for p in P for a in [*p.atores,*p.close]}; lugares={p.sala for p in P if p.sala}
print(json.dumps(dict(dur=v.dur,planos=[[p.ini,p.dur] for p in v.planos],falta=sorted([q for q in quem if not gente.existe(q)]+[l for l in lugares if l not in salas_.AMBIENTES]))))
"""


def abre(pasta):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", ABRE, str(BASE), str(pasta / "video.py")], capture_output=True, text=True,
                          encoding="utf8", stdin=subprocess.DEVNULL, timeout=60, cwd=pasta, env={k: x for k, x in os.environ.items() if k != "PIXELSTUDIO_FORMATO"})


@pytest.fixture(scope="module")
def abertas():
    """Três processos por vez: um depois do outro, o tempo cresceria com cada história nova."""
    with ThreadPoolExecutor(3) as fila:
        return dict(zip(HISTORIAS, fila.map(abre, HISTORIAS)))


@pytest.mark.parametrize("pasta", HISTORIAS, ids=lambda p: p.name)
def test_abre_com_os_tempos_do_video_aprovado(pasta, abertas):
    r = abertas[pasta]
    assert r.returncode == 0, r.stderr[-2000:]
    hoje, aprovado = json.loads(r.stdout.splitlines()[-1]), json.loads((pasta / "tempos.json").read_text(encoding="utf8"))
    assert hoje["falta"] == [], "a história pede gente ou lugar que não existe"
    assert hoje["dur"] == pytest.approx(aprovado["dur"], abs=.002)
    assert hoje["planos"] == [pytest.approx([p["ini"], p["dur"]], abs=.002) for p in aprovado["planos"]]


def test_so_entram_as_fontes():
    """Texto pequeno, sem áudio, imagem, vídeo nem caminho do computador de alguém. O que a história gera aqui fica fora do Git."""
    assert HISTORIAS
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "."], cwd=BASE / "historias", capture_output=True, text=True, encoding="utf8", check=True)
    arquivos = [BASE / "historias" / a for a in r.stdout.splitlines()]
    assert [a.name for a in arquivos if GERADO.search(a.name)] == []
    for a in arquivos:
        if a.exists():
            texto = a.read_text(encoding="utf8")
            assert len(texto) < 60_000 and not re.search(r"[A-Za-z]:[\\/](?!/)|/home/|[\\/]Users[\\/]", texto), a
    for p in HISTORIAS:
        assert {"LEIA.md", "roteiro.md", "tempos.json"} <= {a.name for a in p.iterdir()} and list(p.glob("*.falas.json")), p.name
