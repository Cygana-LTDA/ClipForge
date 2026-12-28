"""Achar e usar o que já existe: a técnica no acervo, só os novos, o efeito que é de close e o item pedido pelo id."""
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402,F401  abre motor/, gente/ e comandos/
import acervo as A  # noqa: E402

sys.path.insert(0, str(BASE / "comandos"))
import importlib.util  # noqa: E402

_s = importlib.util.spec_from_file_location("comandos_acervo", BASE / "comandos" / "acervo.py")
C = importlib.util.module_from_spec(_s)
_s.loader.exec_module(C)


def test_tecnica_e_um_tipo_com_o_lugar_e_a_chamada():
    T = [d for d in A.fichas() if d["tipo"] == "tecnica"]
    assert {"sombra_projetada", "sombra_da_lanterna", "luz_no_rosto"} <= {d["id"] for d in T}
    for d in T:
        assert (BASE / d["onde"]).is_file()
        assert "v.plano(" in C.chamada(d)


def test_chamada_da_tecnica_roda_como_esta_escrita(tmp_path):
    """Num Python novo, como no video.py de quem copia: aqui, outro teste já podia ter importado o lugar."""
    for i, d in enumerate(d for d in A.fichas() if d["tipo"] == "tecnica"):
        fim = f"p = v.monta().planos[0]\nassert v.cena(p, .5).std() > .02, {d['id']!r}\n"
        (tmp_path / f"t{i}.py").write_text(C.chamada(d) + "\n" + fim, encoding="utf-8")
    roda = "import sys; from estudio import *\nfor i in range(int(sys.argv[1])):\n    v = Video('cafe', falas=[], pasta='.')\n    exec(open(f't{i}.py', encoding='utf-8').read())\n"
    (tmp_path / "video.py").write_text(roda, encoding="utf-8")
    r = subprocess.run([sys.executable, "-X", "utf8", "video.py", str(i + 1)], cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(BASE)}, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[-600:]


def test_so_os_novos(monkeypatch):
    todos = C.filtra()
    monkeypatch.setattr(C, "ja_havia", lambda ref: {"%s/%s" % (d["tipo"], d["id"]) for d in todos if d["id"] != "capacho"})
    assert [d["id"] for d in C.filtra(novos="x")] == ["capacho"]


def test_ponto_do_repositorio_que_nao_existe():
    with pytest.raises(SystemExit, match="--novos nao-ha-este"):
        C.ja_havia("nao-ha-este")


@pytest.mark.parametrize("efeito", ["luz_de_baixo_close", "luz_entre_dois"])
def test_efeito_de_close_se_mostra_num_close(efeito):
    d = next(d for d in A.fichas() if d["id"] == efeito and d["tipo"] == "efeito")
    I = C.desenho(d, *C.CELAS["efeito"])
    assert "close=[Close(" in C.chamada(d)
    fundo = I[4:9, 4:9].reshape(-1, 3).mean(0)
    assert (np.abs(I - fundo).max(-1) > 0.08).mean() > 0.25      # o rosto enche a folha; a pessoa inteira na sala ocupa bem menos


def test_item_pelo_id_traz_as_cores_do_assunto():
    import acervo.efeitos.luz_de_baixo  # noqa: F401
    import acervo.objetos.casa_clara  # noqa: F401
    import acervo.objetos.na_mao_coco  # noqa: F401  como no alto do arquivo de um vídeo
    from motor import Sala
    f = A.traz("capacho")
    assert f.__name__ == "capacho"
    S = Sala(cx=90, horiz=130)
    S.comodo(-2, 2, 4, 3, mat="papel")
    n = len(S.pecas)
    f(S, 0, 3)      # sem chamar as cores do assunto antes
    S.guarda_paleta()
    assert len(S.pecas) > n and S.render(estavel=True).max() > 0.2
    assert A.traz("mao_coco") == "coco"      # o nome que Ator(objeto=) entende
    assert A.traz("luz_entre_dois") == "luz_entre_dois"
    with pytest.raises(ValueError, match="capacho"):
        A.traz("capaxo")
    with pytest.raises(ValueError, match="tecnica"):
        A.traz("luz_no_rosto")


def test_traz_dentro_de_funcao_so_com_o_arquivo_ja_aberto(monkeypatch):
    """O cache segue os arquivos abertos quando o desenho começou: item trazido depois deixaria desenho velho no vídeo."""
    d = next(d for d in A.fichas() if d["id"] == "capacho")
    monkeypatch.delitem(sys.modules, d["arquivo"][:-3].replace("/", "."), raising=False)
    with pytest.raises(RuntimeError, match="alto do arquivo"):
        A.traz("capacho")
