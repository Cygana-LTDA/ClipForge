"""História sem voz: a legenda não finge que alguém fala, traz o nome de quem é e fica o tempo de ler."""
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402,F401  abre motor/ e gente/
import efeitos  # noqa: E402
import legenda_  # noqa: E402
import nomes  # noqa: E402
import render_  # noqa: E402
from estudio import Close, Plano, Video  # noqa: E402

CURTA = "Oi, tudo bem?"
LONGA = "Eu guardei esta carta por muitos anos porque não sabia como dizer que sentia a sua falta."


def video(tmp_path, texto=CURTA, dur=3.0, quem="florista", legenda=None, **k):
    v = Video("cafe", falas=[dict(id="f1", quem=quem, texto=texto, dur_s=dur)], pasta=str(tmp_path), **({"legenda": legenda} if legenda else {}))
    v.plano(Plano(None, falas=["f1"], close=Close("zelador"), **k))
    return v.monta()


def escrito(v, t, monkeypatch):
    """(linhas, quais palavras estão marcadas, nome) que a legenda manda desenhar no segundo t."""
    visto = []
    original = efeitos.legenda
    monkeypatch.setattr(efeitos, "legenda", lambda img, linhas, marca, x, y, cores, nome=None: (visto.append((linhas, marca, nome)), original(img, linhas, marca, x, y, cores, nome))[1])
    img = v.legenda(np.zeros((320, 180, 3), np.float32) + 0.5, v.planos[0], t)
    monkeypatch.setattr(efeitos, "legenda", original)
    return visto[0], img


def test_sem_voz_nenhuma_palavra_se_marca_e_o_nome_aparece(tmp_path, monkeypatch):
    com = video(tmp_path)
    (_, marca, nome), falada = escrito(com, 1.0, monkeypatch)
    assert any(any(m) for m in marca) and nome is None      # com voz continua como era
    (_, marca, nome), muda = escrito(video(tmp_path, legenda=dict(muda=True)), 1.0, monkeypatch)
    assert not any(any(m) for m in marca) and nome == "FLORISTA" and (muda != falada).any()


def test_nome_escrito_de_cada_um(tmp_path, monkeypatch):
    nome = lambda quem, L: escrito(video(tmp_path, quem=quem, legenda=L), 1.0, monkeypatch)[0][2]  # noqa: E731
    L = dict(muda=True, nome={"dona_gato": "DONA LIA", "narrador": None})
    assert [nome(q, L) for q in ("dona_gato", "narrador", "zelador")] == ["DONA LIA", None, "ZELADOR"]
    assert nome("dona_gato", dict(nome=True)) == "DONA GATO" and nome("zelador", dict(muda=True, nome="ELE")) == "ELE"


def test_cada_tela_muda_fica_o_tempo_do_que_tem_para_ler(tmp_path):
    v = video(tmp_path, LONGA, 9.0, legenda=dict(muda=True))
    F = v.planos[0].trechos[0][0]
    telas = [tuple(map(tuple, legenda_._pagina_muda(F, k / 12)[0])) for k in range(int(F.dur * 12))]
    P = F.texto.split()
    ordem = list(dict.fromkeys(telas))
    assert len(ordem) > 1 and ordem == [tuple(map(tuple, q)) for q in legenda_.paginas(F)]
    ritmo = [sum(len(P[i]) + 1 for l in q for i in l) / telas.count(q) for q in ordem]
    assert max(ritmo) / min(ritmo) < 1.15


def test_confere_acusa_a_fala_muda_curta_demais(tmp_path):
    aviso = lambda **k: [a for a in render_.revisa(video(tmp_path, LONGA, **k)) if "letras" in a and "f1" in a]  # noqa: E731
    assert len(aviso(dur=2.0, legenda=dict(muda=True))) == 1
    assert aviso(dur=9.0, legenda=dict(muda=True)) == [] and aviso(dur=2.0) == []


def test_opcao_da_legenda_vale_para_o_video_e_o_plano_pode_mudar(tmp_path):
    v = video(tmp_path, legenda=dict(muda=True, nome="ANA"), )
    assert v.planos[0].legenda["muda"] is True
    v = Video("cafe", falas=[dict(id="f1", quem="florista", texto=CURTA, dur_s=2)], pasta=str(tmp_path), legenda=dict(muda=True, nome="ANA"))
    v.plano(Plano(None, falas=["f1"], legenda=dict(nome="BIA", y=60)))
    v.plano(Plano(None, dur=1, legenda=False))
    v.monta()
    assert v.planos[0].legenda == dict(muda=True, nome="BIA", y=60) and v.planos[1].legenda is False


def test_opcao_escrita_errada_na_legenda_avisa(tmp_path):
    v = video(tmp_path, legenda=dict(mudo=True))
    assert [a for a in nomes.erros(v) if "mudo" in a]
    with pytest.raises(ValueError, match="muda"):
        v = video(tmp_path, legenda="muda")
        v.linha_legenda(v.planos[0], 1.0)
