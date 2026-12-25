"""O lugar da voz: perto e longe se distinguem em mono e no fone, a palavra continua clara e nada muda de tempo."""
import os
import sys

import numpy as np
import pytest

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if P not in sys.path:
    sys.path.insert(0, P)
from som import base as B, espaco as E

SR = B.SR
SALAS = list(E.LUGARES)


@pytest.fixture(scope="module")
def fala():
    """Meio segundo com o espectro e o ritmo de sílabas de uma voz, e o primeiro ataque seco na amostra 0."""
    r = np.random.default_rng(2)
    t = np.arange(SR // 2) / SR
    x = B.ruido(r, len(t), 120, 700) + .35 * B.ruido(r, len(t), 1500, 6000)
    return x * .08 * (.15 + np.abs(np.cos(np.pi * 4 * t)))


def _db(y, x):
    return 10 * np.log10((B._k(np.atleast_2d(y)) ** 2).sum(1).mean() / (B._k(x) ** 2).sum())


def _onde(lugar, distancia, lado=0):
    return E.confere(dict(lugar=lugar, distancia=distancia, lado=lado))


def _c50(v):
    h = E.resposta(v["lugar"], v["metros"], v["lado"]).mean(0)
    k = SR // 20
    return 10 * np.log10((h[:k] ** 2).sum() / (h[k:] ** 2).sum())


def _brilho(y):
    p, f = np.abs(np.fft.rfft(y)) ** 2, np.fft.rfftfreq(len(y), 1 / SR)
    return 10 * np.log10(p[(f > 2000) & (f < 8000)].sum() / p[(f > 300) & (f < 1000)].sum())


@pytest.mark.parametrize("lugar", SALAS)
def test_longe_e_mais_baixo_e_mais_abafado_no_celular_e_no_fone(fala, lugar):
    perto, longe = (E.poe(fala, _onde(lugar, d)).T for d in ("perto", "longe"))
    assert _db(perto.mean(0), fala) - _db(longe.mean(0), fala) >= 6 and _db(perto, fala) - _db(longe, fala) >= 6
    assert -10.5 <= _db(longe.mean(0), fala) and abs(_db(perto.mean(0), fala)) < 2.5
    assert _brilho(perto.mean(0)) - _brilho(longe.mean(0)) > 1


@pytest.mark.parametrize("lugar", SALAS)
def test_a_palavra_continua_clara_e_o_ataque_no_lugar(lugar):
    """C50 é o som útil contra o eco. O som direto é o mais forte e cai na amostra 0, dos dois lados e no máximo de distância."""
    for d, lado in (("perto", 0), ("longe", 1), (E.LUGARES[lugar]["metros"][3], -1), (.3, 1)):
        v = _onde(lugar, d, lado)
        assert _c50(v) >= 6, (d, lado)
        assert np.abs(E.resposta(v["lugar"], v["metros"], v["lado"]).mean(0)).argmax() == 0, (d, lado)


def test_o_eco_passa_do_fim_sem_ser_cortado(fala):
    y = E.poe(fala, _onde("estacao", "longe"))
    cauda = y[len(fala):]
    assert y.dtype == np.float32 and len(cauda) > SR and np.abs(cauda[:SR // 4]).max() > 1e-3
    assert np.abs(cauda[-SR // 10:]).max() < 1e-4      # já sumiu quando o som acaba


def test_ouvido_e_seco_presente_e_nao_mais_alto(fala):
    y = E.poe(fala, E.confere(dict(lugar="ouvido")))
    assert len(y) == len(fala) and np.array_equal(y[:, 0], y[:, 1])      # sem eco nenhum
    assert abs(_db(y.mean(1), fala)) < .1 and _brilho(y[:, 0]) - _brilho(fala) > 1.5
    a = E.poe(fala, E.confere(dict(lugar="ouvido", lado=-1)))
    assert np.allclose(a.mean(1), y.mean(1), atol=1e-6) and (a[:, 0] ** 2).sum() > 4 * (a[:, 1] ** 2).sum()


def test_lado(fala):
    for lado in (-1, 1):
        y = E.poe(fala, _onde("rua", "perto", lado))
        assert 10 * np.log10((y[:, 1] ** 2).sum() / (y[:, 0] ** 2).sum()) * lado > 3


def test_fala_comprida_em_blocos_e_a_mesma(fala, monkeypatch):
    v = _onde("sala_media", "media")
    y = E.poe(fala, v)
    monkeypatch.setattr(E, "BLOCO", 31000)
    assert np.abs(E.poe(fala, v) - y).max() < 1e-6


def test_confere():
    assert E.confere(dict(lugar="Sala média")) == dict(lugar="sala_media", metros=.9, lado=0.)
    assert E.confere(dict(lugar="estação", distancia=7, lado=-.4)) == dict(lugar="estacao", metros=7., lado=-.4)
    assert E.confere(dict(lugar="nenhum")) is None
    dele = dict(lugar="rua", distancia="longe", lado=.5)
    assert E.confere(dict(distancia="perto"), dele) == dict(lugar="rua", metros=1., lado=.5)      # sem lugar, completa o do personagem
    assert E.confere(dict(lugar="ouvido"), dele) == dict(lugar="ouvido", metros=0., lado=0.)      # com lugar, vale sozinha


@pytest.mark.parametrize("v,diz", [
    (None, "lugar, distancia, lado"), ({}, "lugar, distancia, lado"), (dict(lugar="rua", eco=2), "lugar, distancia, lado"), (dict(lado=0), "falta"),
    (dict(lugar="caverna"), "sala_pequena"), (dict(lugar=3), "não conheço"), (dict(lugar="rua", distancia="ali"), "metros"), (dict(lugar="rua", distancia=True), "metros"),
    (dict(lugar="sala_pequena", distancia=9), "3,5 metros"), (dict(lugar="rua", distancia=.1), "0,3"), (dict(lugar="rua", distancia=float("nan")), "metros"),
    (dict(lugar="rua", lado=1.1), "lado"), (dict(lugar="rua", lado="esquerda"), "lado"), (dict(lugar="ouvido", distancia="longe"), "não tem distância"), (dict(lugar="nenhum", lado=0), "não tem lado"),
])
def test_valor_torto_e_recusado(v, diz):
    with pytest.raises(E.Erro, match=diz):
        E.confere(v)
