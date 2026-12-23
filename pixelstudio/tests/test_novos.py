"""Opções acrescentadas depois dos vídeos aprovados: cada uma faz o que diz, e quem não a pede continua com o desenho de sempre."""
import re
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402  abre motor/ e gente/
import gente  # noqa: E402
import gente_cabeca  # noqa: E402
import gente_cores  # noqa: E402
import gente_elenco  # noqa: E402
import render_  # noqa: E402
import rosto  # noqa: E402
import salas  # noqa: E402
from estudio import Close, Plano, Solto, Video  # noqa: E402


def video(tmp_path, *planos, **k):
    v = Video("cafe", falas=[], pasta=str(tmp_path), **k)
    for p in planos:
        v.plano(p)
    return v.monta()


def lugar(monkeypatch, faz, nome="provisorio"):
    """Uma sala pequena só para este teste."""
    monkeypatch.setitem(salas.AMBIENTES, nome, faz)
    return nome


# cores ----------------------------------------------------------------------------------------------------------------
def test_corpo_e_close_leem_a_mesma_tabela(monkeypatch):
    for nome in gente_cores.CORES:
        if nome not in gente_cores.NO_CLOSE:
            assert gente_cores.PANO[nome] is gente_cores.RAMPA[nome], nome
    assert set(gente_cores.NO_CLOSE) == {"terra", "amarelo"}      # diferença aprovada; uma nova se resolve dando outro nome à cor
    from gente_tela import rampa
    monkeypatch.delitem(gente_cores.RAMPA, "teste", raising=False)
    rampa("teste", "#101010", "#202020", "#303030", "#404040", "#505050")
    assert np.allclose(gente_cores.PANO["teste"][4], 80 / 255)
    del gente_cores.RAMPA["teste"]


def test_pessoa_nova_so_com_as_cores_do_corpo_tem_close(monkeypatch):
    for d in (gente_elenco.ELENCO, gente_elenco.G, gente_elenco.META, gente_elenco.GENTE, gente_cores.FIO_CORPO, gente_cores.FIO_CLOSE):
        for q in ("vizinha", "cobre"):
            monkeypatch.delitem(d, q, raising=False)
    gente_cores.cabelo("cobre", "#2A1410", "#4E2418", "#7C3A20", "#A8562C", "#C87E48")
    base = gente_elenco.ELENCO["namorada"]
    antigo = gente_elenco.GENTE["namorada"]
    close = {k: v for k, v in antigo.items() if k not in ("pele", "cabelo", "iris", "labio")}
    try:
        gente_elenco.registra("vizinha", dict(base, skin="escura", hair="cobre", iris="#335544", batom="#A04030"), {k: v for k, v in gente_elenco.G["namorada"].items()}, dict(gente_elenco.META["namorada"]), close)
        novo = gente_elenco.GENTE["vizinha"]
        assert (novo["pele"], novo["cabelo"], novo["iris"], novo["labio"]) == ("escura", "cobre", "#335544", "#A04030")
        assert rosto.busto("vizinha")["m"].any() and gente.desenha("vizinha")["m"].any()
    finally:
        for d in (gente_elenco.ELENCO, gente_elenco.G, gente_elenco.META, gente_elenco.GENTE, gente_cores.FIO_CORPO, gente_cores.FIO_CLOSE):
            for q in ("vizinha", "cobre"):
                d.pop(q, None)
        gente._atualiza()
    assert gente_elenco.GENTE["namorada"]["pele"] == "oriental"      # quem já dizia as suas ficou com elas


def test_cabeca_nao_pergunta_o_nome_de_ninguem():
    codigo = Path(gente_cabeca.__file__).read_text(encoding="utf8")
    assert not re.search(r"\bquem\s*(==|!=|in\b|not in\b)", codigo)
    for quem, meta in gente_elenco.META.items():
        assert set(meta.get("traco", {})) <= set(gente_cabeca.TRACO), quem


# lustre e objeto solto --------------------------------------------------------------------------------------------------
def com_lustre():
    from moveis import lampada_pendente
    from motor import Sala
    S = Sala()
    S.comodo(-2, 2, 5, 3, mat="papel")
    lampada_pendente(S, 0.5, 3.4, y=2.1, teto=3.0)
    return S


def test_lustre_no_fundo_do_close_inteiro_ou_fora(tmp_path, monkeypatch):
    n = lugar(monkeypatch, com_lustre, "com_lustre")
    P = lambda l: Plano(n, dur=1, camera=dict(y=1.7, x=0.1), close=Close("zelador", y=250, x=50, lustre=l))  # noqa: E731
    v = video(tmp_path, P(None), P("inteiro"), P("sem"))
    v.anota = True
    A, B, C = (v.cena(p, 0.5) for p in v.planos)
    r = []
    v.cena(v.planos[0], 0.5)
    fio = v.info["fio"]
    render_._olha(v.planos[0], v.info, None, r.append)
    assert fio.sum() > 7 and any("lustre" in a for a in r)
    escuras = lambda img: [img[l][fio[l]].max(-1).min() < 0.12 for l in np.where(fio.any(1))[0]]  # noqa: E731  linhas da tela em que o fio se vê
    assert all(escuras(B)) and not all(escuras(A)) and not any(escuras(C)[:-3])
    for p in v.planos[1:]:
        r = []
        v.cena(p, 0.5)
        render_._olha(p, v.info, None, r.append)
        assert not any("lustre" in a for a in r)
    with pytest.raises(ValueError, match="lustre"):
        Close("zelador", lustre="meio")


def com_mesa():
    from motor import Sala
    S = Sala()
    S.comodo(-2, 2, 5, 3, mat="papel")
    S.caixa(0, 0, 2.0, 1.2, 0.8, 0.8, "vermelho")
    return S


def test_solto_apoiado_aparece_com_a_camera_inclinada(tmp_path, monkeypatch):
    n = lugar(monkeypatch, com_mesa, "com_mesa")
    img, m = np.zeros((16, 16, 3), np.float32) + (0, 1, 0), np.ones((16, 16), bool)
    cam = dict(y=1.9, z=0.8, incl=-40)
    P = lambda y, **k: Plano(n, dur=1, camera=cam, soltos=Solto((img, m), (0, y, 2.0), sombra=False, nome="cubo", **k))  # noqa: E731
    verde = lambda v, p: int((np.abs(v.cena(p, 0.5) - (0, 1, 0)).max(-1) < 0.01).sum())  # noqa: E731
    v = video(tmp_path, P(0.5), P(0.5, apoiado=True), P(0.8), P(0.8, ancora=(8, 8)), P(0.8, ancora=(8, 8), apoiado=True), P(1.2), P(1.2, apoiado=True))
    v.anota = True
    q = [verde(v, p) for p in v.planos]
    assert q[0] == 0 and q[1] == q[2] > 100      # y baixo demais: sumia; apoiado, sobe para o tampo
    assert q[3] < q[4] == q[2]                   # âncora no meio: o tampo cortava a metade da frente
    assert q[5] == q[6]                          # mais alto que o tampo, continua no ar
    r = []
    v.cena(v.planos[0], 0.5)
    render_._olha(v.planos[0], v.info, None, r.append)
    assert any("30 cm por baixo" in a for a in r), r
