"""Legenda que se posiciona sozinha e os avisos de `confere` que olham o corpo e os efeitos do vídeo."""
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402  abre motor/ e gente/
import caixas  # noqa: E402
import efeitos  # noqa: E402
import render_  # noqa: E402
from estudio import Ator, Close, Efeito, Plano, Texto, Video  # noqa: E402

FALAS = [dict(id="a", quem="zelador", texto="Quase pronto, falta só a água do café agora.", dur_s=1.6)]


def video(tmp_path, *planos, **k):
    v = Video("cafe", falas=[dict(f) for f in FALAS], pasta=str(tmp_path), **k)
    for p in planos:
        v.plano(p)
    return v.monta()


def olha(v, p, t):
    r = []
    v.anota, v._leg = True, None
    v.legenda(v.cena(p, t), p, t)
    render_._olha(p, v.info, v._leg, r.append)
    return r


# legenda ------------------------------------------------------------------------------------------------------------
def test_legenda_auto_sai_do_rosto_da_mao_e_da_letra_numa_linha_so(tmp_path):
    rosto = dict(falas=["a"], close=Close("zelador", y=250))
    v = video(tmp_path, Plano(**rosto), Plano(legenda="auto", **rosto), Plano("pixel", falas=["a"], legenda="auto", atores=Ator("zelador", pos=(0, 3.6), acao="apontar")),
              Plano(falas=["a"], legenda="auto", textos=[Texto("CAFÉ", 90, 188, tam="g", fundo="#111219", entra="corta")]))
    assert any("a legenda cobre o rosto" in a for a in olha(v, v.planos[0], 0.8))
    for p in v.planos[1:]:
        assert len({v.linha_legenda(p, t) for t in (0.2, 0.8, 1.5)}) == 1
        for t in (0.2, 0.8, 1.5):
            assert not any("legenda" in a for a in olha(v, p, t))
            x0, y0, x1, y1 = v._leg
            assert 26 <= y0 and y1 <= 265
            assert all(caixas.parte(v._leg, m) < 0.1 for _, _, M in caixas.na_tela(v.info) for m in M)
    x0, y0, x1, y1 = v._leg
    assert y1 < 188 - 4 or y0 > 188 + 14      # não ficou sobre o letreiro da cena


def test_legenda_auto_vale_para_o_video_e_respeita_quem_disse_a_sua(tmp_path):
    P = lambda **k: Plano("pixel", falas=["a"], atores=Ator("zelador", pos=(0, 3.6)), **k)  # noqa: E731
    v = video(tmp_path, P(), P(legenda=dict(y=240)), P(legenda=False), legenda="auto")
    assert [p.legenda for p in v.planos] == [dict(y="auto"), dict(y=240), False] and v.linha_legenda(v.planos[1], 0) == 240
    w = video(tmp_path, P())
    assert w.planos[0].legenda is True and w.linha_legenda(w.planos[0], 0) == 188
    assert render_.chaves(v)[0] != render_.chaves(w)[0]      # a escolha entra na chave do cache
    k = render_.chaves(v)
    v._linhas[0] = 99
    v._K = None
    assert render_.chaves(v) == k      # a linha medida, não: ela sai do próprio plano
    x = video(tmp_path, P(legenda="alto"))
    with pytest.raises(ValueError, match="'auto'"):
        x.linha_legenda(x.planos[0], 0)


def test_caixas_sem_desenhar_o_lugar_sao_as_da_cena(tmp_path):
    q = lambda x: Plano("pixel", atores=Ator("zelador", pos=(x, 3.6)))  # noqa: E731
    v = video(tmp_path, Plano("pixel", dur=1.0, atores=Ator("zelador", pos=[(0, (-0.5, 3.6)), (1, (0.5, 3.6))])), Plano(dur=1.0, close=Close("zelador")), Plano(dur=1.0, quadros=[q(0), q(0.3)]))
    for p in v.planos:
        v.cena(p, 0.4)
        a, b = ([(f, M) for _, f, M in caixas.na_tela(i, p.divisao)] for i in (v.info, v.onde_estao(p, 0.4)))
        assert a and a == b


# corpo que desliza ------------------------------------------------------------------------------------------------------
def test_acusa_corpo_que_desliza_sem_dar_passos(tmp_path):
    vai = [(0, (-0.5, 3.6)), (1, (0.5, 3.6))]
    P = lambda *a, **k: Plano("pixel", dur=1.0, atores=Ator("zelador", *a, **k))  # noqa: E731
    v = video(tmp_path, P(pos=vai, acao="apontar"), P(pos=vai), P(pos=vai, acao="apontar", desliza_ok=True), P(pos=(0, 3.6), acao="apontar"), P(pos=vai, acao="apontar", y=[(0, 0), (1, 0.9)]))
    r = [render_.desliza(v, p) for p in v.planos]
    assert [len(x) for x in r] == [1, 0, 0, 0, 0]
    nome, acao, t, m = r[0][0]
    assert (nome, acao) == ("zelador", "apontar") and m == pytest.approx(1.0, abs=0.2)


# efeito sobre o rosto -----------------------------------------------------------------------------------------------------
def test_acusa_efeito_do_video_que_tapa_o_rosto(tmp_path, monkeypatch):
    def bola(img, t, d, pt, info, r=16, y=0, forca=1.0):
        yy, xx = np.mgrid[:320, :180]
        m = (xx - pt[0]) ** 2 + (yy - pt[1] - y) ** 2 < r * r
        img = img.copy()
        img[m] = img[m] * (1 - forca) + np.array((1.0, 0.8, 0.2)) * forca
        return img

    monkeypatch.setitem(efeitos.EFEITOS, "bola_t", bola)
    P = lambda **k: Plano(dur=1.0, close=Close("zelador"), efeitos=[Efeito("bola_t", em=(90, 110), r=34, **k)])  # noqa: E731
    v = video(tmp_path, P(), P(y=140), P(forca=0.3), P(rosto_ok=True))
    r = [[a for a in olha(v, p, 0.5) if "efeito" in a] for p in v.planos]
    assert r[0] and "'bola_t' cobre o rosto de zelador" in r[0][0]
    assert r[1:] == [[], [], []]      # longe do rosto, luz que deixa ver embaixo e o que é de propósito
