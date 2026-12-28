"""Sombra projetada, luz no rosto, boca no tamanho final e o que se registra de roupa e cabelo: opções do plano, do close e da ficha."""
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402,F401  abre motor/ e gente/
import atuacao_  # noqa: E402
import gente  # noqa: E402
import gente_cabeca  # noqa: E402
import gente_elenco  # noqa: E402
import gente_veste  # noqa: E402
import render_  # noqa: E402
import rosto  # noqa: E402
import salas  # noqa: E402
import sombra_  # noqa: E402
from estudio import Ator, Close, Plano, Video  # noqa: E402
from motor import Sala  # noqa: E402

LUZ = (-0.6, 1.3, 1.6)


@pytest.fixture(autouse=True)
def lugar(monkeypatch):
    """Uma parede lisa, e a mesma com uma fila de frascos."""
    def faz(cheia):
        S = Sala(cx=90, horiz=160, limpa=True)
        S.comodo(-2.4, 2.4, 5, 2.9, mat="papel")
        for i in range(14 if cheia else 0):
            S.cilindro(-1.05 + 0.16 * i, 0.9, 4.5, 0.045, 0.2 + 0.06 * (i % 4), "vermelho", sombra=False)
        return S
    monkeypatch.setitem(salas.AMBIENTES, "sombra_lisa_t", lambda: faz(False))
    monkeypatch.setitem(salas.AMBIENTES, "sombra_cheia_t", lambda: faz(True))


def monta(tmp_path, sala="sombra_lisa_t", atores=None, **k):
    v = Video("cafe", falas=[], pasta=str(tmp_path))
    v.plano(Plano(sala, dur=2, legenda=False, atores=atores or Ator("florista", pos=[(0, (-0.9, 3.6)), (2, (0.6, 3.6))], sombra=False), **k))
    return v.monta()


def escuro(v, t=0.5):
    """(onde a sombra projetada escureceu, quanto) no instante t."""
    v.cena(v.planos[0], t)
    g = next(reversed(v._fundos.values()))
    d = g["tons_sem_sombra"] - g["tons"]
    return d > 1e-6, d


# sombra projetada ---------------------------------------------------------------------------------------------------
def test_sombra_segue_o_passo_e_o_lugar_do_ator(tmp_path):
    v = monta(tmp_path, sombras=dict(de="florista", luz=LUZ))
    a, _ = escuro(v, 0.5)
    b, _ = escuro(v, 1.5)
    colunas = [np.where(m.any(0))[0].mean() for m in (a, b)]
    assert a.sum() > 400 and colunas[1] - colunas[0] > 20
    forma = [m[:, np.where(m.any(0))[0][0]:np.where(m.any(0))[0][-1] + 1] for m in (a, b)]
    assert forma[0].shape != forma[1].shape or (forma[0] != forma[1]).any()      # o passo muda a silhueta


def test_tom_da_sombra_e_o_tom_de_cada_ponto(tmp_path):
    um, dois = (escuro(monta(tmp_path, sombras=dict(de="florista", luz=LUZ, tons=n))) for n in (1, 2))
    assert (um[0] == dois[0]).mean() > 0.999
    k = um[0] & dois[0]
    assert np.median(um[1][k]) == pytest.approx(sombra_.NIVEL) and np.median(dois[1][k]) == pytest.approx(2 * sombra_.NIVEL)
    v = monta(tmp_path, sombras=dict(de="florista", luz=LUZ, alvo=0.3))
    k, _ = escuro(v)
    g = next(reversed(v._fundos.values()))
    assert np.median(g["tons"][k]) == pytest.approx(0.3)


def test_sombra_da_lanterna_tira_so_a_luz_dela(tmp_path):
    foco = dict(p=(0.0, 1.2, 0.5), alvo=(0.0, 1.2, 5.0), ang=26, forca=0.45)
    acesa = monta(tmp_path, focos=[foco], sombras=dict(de="florista", foco=0))
    m, d = escuro(acesa, 1.0)
    assert m.sum() > 300 and d.max() <= 0.45 + 1e-6
    apagada = monta(tmp_path, focos=[dict(foco, forca=0.0)], sombras=dict(de="florista", foco=0))
    assert not escuro(apagada, 1.0)[0].any()
    with pytest.raises(ValueError, match="focos="):
        sombra_.pede(monta(tmp_path, focos=[foco], sombras=dict(de="florista", foco=3)).planos[0], 0.5, None)


def test_luz_da_lanterna_e_a_mesma_conta_do_motor(tmp_path):
    """Quem escurece o que a lanterna somou tem de ler o mesmo número que ela somou: a sombra não refaz a conta."""
    foco = dict(p=(0.0, 1.2, 0.5), alvo=(0.0, 1.2, 5.0), ang=26, forca=0.45)
    v = monta(tmp_path, focos=[foco], sombras=dict(de="florista", foco=0))
    m, _ = escuro(v, 1.0)
    com = next(reversed(v._fundos.values()))["tons"].copy()
    s = monta(tmp_path)
    s.cena(s.planos[0], 1.0)
    sem = next(reversed(s._fundos.values()))["tons"]
    k = m & (np.abs(com - sem) < 0.5)
    assert k.sum() > 300 and np.abs(com - sem)[k].max() < 1e-5      # dentro da sombra, é como se a lanterna não existisse


def test_silhueta_e_desenhada_maior_que_o_ator(tmp_path):
    v = monta(tmp_path, sombras=dict(de="florista", luz=LUZ))
    from estudio import sala
    cam = v.camera(v.planos[0], 0.5, sala("sombra_lisa_t"))
    q, = sombra_.pede(v.planos[0], 0.5, cam)
    ator = atuacao_.resolve_ator(v.planos[0], v.planos[0].atores[0], 0.5, cam)
    assert q["m"].shape[0] > 3 * ator["m"].shape[0]


def test_sombra_pequena_em_objeto_miudo_nao_se_quebra(tmp_path):
    k = dict(de="florista", luz=(0.5, 0.9, 0.6), tam=0.32)
    a = Ator("florista", pos=(0, 2.4), y=0.75, visivel=False, sombra=False)
    cam = dict(z=1.6, y=1.2)
    lisa, _ = escuro(monta(tmp_path, atores=a, camera=cam, sombras=k))
    solta, _ = escuro(monta(tmp_path, "sombra_cheia_t", a, camera=cam, sombras=k))
    junta, _ = escuro(monta(tmp_path, "sombra_cheia_t", a, camera=cam, sombras=dict(k, miudo=0.3)))
    iguais = lambda m: (lisa & m).sum() / (lisa | m).sum()  # noqa: E731
    assert iguais(junta) > iguais(solta) and iguais(junta) > 0.955


def test_duas_sombras_da_mesma_pessoa_avisam(tmp_path):
    def avisos(comum):
        v = monta(tmp_path, atores=Ator("florista", pos=(0, 3.6), sombra=comum), sombras=dict(de="florista", luz=LUZ))
        return [a for a in render_.revisa(v) if "duas sombras" in a]
    assert len(avisos(True)) == 1 and "sombra=False" in avisos(True)[0] and avisos(False) == []


def test_duas_sombras_num_quadro_da_tela_dividida(tmp_path):
    def avisos(comum):
        dentro = Plano("sombra_lisa_t", atores=Ator("florista", pos=(0, 3.6), sombra=comum), sombras=dict(de="florista", luz=LUZ))
        v = Video("cafe", falas=[], pasta=str(tmp_path))
        v.plano(None, dur=1, legenda=False, quadros=[dentro, Plano(None, close=Close("zelador"))])
        return [a for a in render_.revisa(v) if "duas sombras" in a]
    assert len(avisos(True)) == 1 and avisos(True)[0].startswith("plano 1: florista") and avisos(False) == []


def test_sala_sombra_usa_a_lanterna_do_motor():
    """A peça do acervo escurece até um tom contado do que a sala tem sem sombra: com lanterna, a conta tem de ser a do motor."""
    from acervo.objetos.sombra_com_forma import SalaSombra
    S = SalaSombra(cx=90, horiz=160)
    S.comodo(-2.4, 2.4, 5, 2.9, mat="papel")
    S.guarda_paleta()
    foco = dict(p=(0.0, 1.2, 0.5), alvo=(0.0, 1.2, 5.0))      # sem ang, forca nem raio, valem os do motor
    g = S.geometria(S.cam0, True)
    k = g["ok"]
    assert np.allclose((S._base(g, [foco]) - S._base(g, []))[k], S._lanterna(g, foco)[k]) and S._lanterna(g, foco)[k].max() > 0.2


def test_sombra_mal_pedida_diz_o_que_falta():
    for ruim, diz in ((dict(luz=LUZ), "de="), (dict(de="x"), "luz="), (dict(de="x", luz=LUZ, foco=0), "luz="), (dict(forma={}, luz=LUZ), "pos="), (dict(forma={}, pos=(0, 0, 3), luz=LUZ, tomm=1), "tomm"), ("x", "dict")):
        with pytest.raises(ValueError, match=diz):
            Plano("sombra_lisa_t", dur=1, sombras=ruim)


# rosto de perto -----------------------------------------------------------------------------------------------------
def claro(d, cima, baixo):
    """Quanto a faixa de pele do meio do rosto é mais clara em cima que embaixo."""
    x, y = d["ancora"]
    i = d["img"].mean(-1)
    return i[int(y - cima) - 3:int(y - cima) + 3, int(x) - 8:int(x) + 8].mean() - i[int(y - baixo) - 3:int(y - baixo) + 3, int(x) - 8:int(x) + 8].mean()


@pytest.mark.parametrize("vista", ["frente", "lado"])
def test_direcao_da_luz_no_rosto(vista):
    normal, baixo, dir_ = (rosto.busto("zelador", vista, luz_de=q) for q in ("esq", "baixo", "dir"))
    assert (normal["img"] == rosto.busto("zelador", vista)["img"]).all()
    assert (normal["m"] == baixo["m"]).all() and (normal["img"] != baixo["img"]).any(-1).sum() > 300
    volta = np.roll(dir_["m"], int(normal["ancora"][0] - dir_["ancora"][0]), 1)
    assert (volta != normal["m"]).sum() == 0 and (dir_["img"] != normal["img"]).any()      # o mesmo desenho, no mesmo lugar, com outra luz


def test_luz_de_baixo_e_o_extra_antigo_dao_o_mesmo():
    from acervo.efeitos import luz_de_baixo  # noqa: F401
    a, b = rosto.busto("florista", luz_de="baixo"), rosto.busto("florista", extras="luz_de_baixo")
    assert (a["img"] == b["img"]).all() and (a["img"] != rosto.busto("florista")["img"]).any()


def test_luz_do_close_recusa_o_que_nao_existe():
    assert Close("zelador", luz_de="dir").extra == {"luz_de": "dir"}
    with pytest.raises(ValueError, match="luz_de='cima'"):
        Close("zelador", luz_de="cima")
    with pytest.raises(ValueError, match="gato"):
        rosto.busto("gato", luz_de="baixo")


def test_mao_acompanha_a_luz_da_direita():
    d = rosto.busto("zelador", luz_de="dir", mao="queixo")
    n = rosto.busto("zelador", mao="queixo")
    w = d["img"].shape[1]
    assert len(d["maos"]) == len(n["maos"]) == 1 and abs((d["maos"][0][0] - d["ancora"][0]) - (n["maos"][0][0] - n["ancora"][0])) <= 2 and d["maos"][0][2] <= w


# corpo ----------------------------------------------------------------------------------------------------------------
def largura_da_boca(e, **k):
    """Quantas colunas o maior traço escuro ligado (também na diagonal) ocupa na metade de baixo do rosto."""
    d = atuacao_.corpo("padeira", e, expressao="feliz", **k)
    escuros = (d["img"].max(-1) < 0.12) & d["m"]
    topo = np.where(d["m"].any(1))[0][0]
    solto = {(y, x) for y, x in zip(*np.where(escuros)) if topo + 13 * e <= y < topo + 23 * e}
    maior = 0
    while solto:
        fila, xs = [solto.pop()], set()
        while fila:
            y, x = fila.pop()
            xs.add(x)
            for q in [(y + a, x + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]:
                if q in solto:
                    solto.remove(q)
                    fila.append(q)
        maior = max(maior, len(xs))
    return maior


@pytest.mark.parametrize("e", [0.8, 0.6, 0.5, 0.42])
def test_boca_nitida_no_tamanho_final(e):
    """Um sorriso reduzido virava pontos soltos: com a opção é um traço inteiro."""
    assert largura_da_boca(e) < 3 <= largura_da_boca(e, boca_nitida=True)


def test_boca_nitida_nao_muda_quem_nao_pede_nem_o_tamanho_aprovado():
    for e in (1.0, 1.6):
        assert (atuacao_.corpo("padeira", e, expressao="feliz", boca_nitida=True)["img"] == atuacao_.corpo("padeira", e, expressao="feliz")["img"]).all()
    assert "face" not in atuacao_.corpo("padeira", 0.5, expressao="feliz")
    with pytest.raises(ValueError, match="boca_nitida"):
        gente.desenha("gato", "lado", "sentado", boca_nitida=True)


def test_corte_de_roupa_novo_se_registra(monkeypatch):
    monkeypatch.setattr(gente_veste, "CORTE", gente_veste.CORTE)
    monkeypatch.setitem(gente_elenco.ELENCO, "zelador", dict(gente_elenco.ELENCO["zelador"], kind="bata_t"))
    gente._CACHE.clear()
    try:
        with pytest.raises(ValueError, match="bata_t"):
            gente.desenha("zelador", "frente", "em_pe")
        visto = []
        gente_veste.corte("bata_t", lambda T, E, vista, V: visto.append(vista), perna=lambda comum, T, E, L, shade: (visto.append(L), comum(T, E, L, shade)))
        gente.desenha("zelador", "lado", "em_pe")
        assert "lado" in visto and {"d", "e"} <= set(visto)
        with pytest.raises(ValueError, match="polo"):
            gente_veste.corte("polo", lambda *a: None)
    finally:
        gente_veste.CORTE.pop("bata_t", None)
        gente._CACHE.clear()


def test_semente_dos_fios_na_ficha(monkeypatch):
    """Mudar o id não muda o cabelo de quem diz a sua semente; quem não diz tem o de sempre."""
    antes = gente.desenha("florista", "frente", "em_pe", escala=1.6)["img"].copy()
    letras = sum(map(ord, "florista"))
    def com(fios):
        monkeypatch.setitem(gente_cabeca.META, "florista", dict(gente_cabeca.META["florista"], fios=fios))
        gente._CACHE.clear()
        return gente.desenha("florista", "frente", "em_pe", escala=1.6)["img"]
    try:
        assert (com(letras) == antes).all() and (com(letras + 40) != antes).any()
    finally:
        monkeypatch.undo()
        gente._CACHE.clear()
