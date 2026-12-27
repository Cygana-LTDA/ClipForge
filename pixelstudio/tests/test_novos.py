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
import atuacao_  # noqa: E402
import caixas  # noqa: E402
import gente  # noqa: E402
import gente_cabeca  # noqa: E402
import gente_cores  # noqa: E402
import gente_elenco  # noqa: E402
import render_  # noqa: E402
import rosto  # noqa: E402
import rosto_mao  # noqa: E402
import salas  # noqa: E402
import telas  # noqa: E402
from estudio import Ator, Close, Efeito, Plano, Solto, Video  # noqa: E402


def video(tmp_path, *planos, **k):
    v = Video("cafe", falas=k.pop("falas", []), pasta=str(tmp_path), **k)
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


# desenhos da segunda leva (MOT S57): tudo opção; sem ela o desenho é o de sempre, e isso é o test_desenho.py que guarda
def difere(a, b):
    return a["m"].shape != b["m"].shape or not np.array_equal(a["img"], b["img"])


def test_mao_do_close_muda_o_desenho_e_diz_onde_ficou():
    sem = rosto.busto("zelador")
    for pose in rosto_mao.POSES:
        for vista in ("frente", "lado"):
            b = rosto.busto("zelador", vista=vista, mao=pose)
            (x0, y0, x1, y1), = b["maos"]
            assert difere(b, rosto.busto("zelador", vista=vista)) and 0 <= x0 < x1 <= b["m"].shape[1] and 0 <= y0 < y1 <= b["m"].shape[0], (pose, vista)
    assert sem["maos"] == () and "rosto" not in sem
    a, b = (rosto.busto("mae", mao=dict(pose="aceno", lado=q)) for q in ("dir", "esq"))
    assert a["maos"][0][0] > a["ancora"][0] and b["ancora"][0] > b["maos"][0][2]      # cada mão do seu lado do pescoço
    assert len(rosto.busto("mae", mao=["testa", dict(pose="peito", lado="esq")])["maos"]) == 2
    for errada in ("pescoco", dict(pose="queixo", dedo=1), dict(pose="segura", objeto="nada"), dict(pose="queixo", gesto="garra")):
        with pytest.raises(ValueError):
            rosto.busto("mae", mao=errada)
    with pytest.raises(ValueError):
        rosto.busto("gato", mao="queixo")


def test_mao_do_close_anda_no_tempo_e_a_legenda_a_ve(tmp_path):
    v = video(tmp_path, Plano(None, dur=1.0, close=Close("florista", mao=[dict(pose="segura", sobe=[(0, 0.0), (0.5, 1.0)])])))
    p = v.planos[0]
    topo = [caixas.na_tela(atuacao_.onde_estao(p, t))[0][2] for t in (0.0, 0.25, 0.9)]
    assert (topo[0] == [] or topo[0][0][1] > topo[2][0][1]) and topo[2]
    rosto_, (mao,) = caixas.na_tela(atuacao_.onde_estao(p, 0.9))[0][1:]
    assert mao[1] > rosto_[1] and mao[3] <= 320


def test_vista_de_cima_serve_a_toda_acao_e_vira_para_onde_anda(tmp_path):
    for acao in gente.ACOES:
        assert gente.desenha("lotus", "cima", acao, 0.3, objeto="caneca")["m"].any(), acao
    for quem in gente.ELENCO:
        assert gente.desenha(quem, "cima", "andar", 0.2, girar=90)["m"].any(), quem
    v = video(tmp_path, Plano("pixel", dur=2.0, atores=[Ator("pixel", pos=[(0, (0, 3)), (1, (1, 3)), (2, (1, 4))], vista="cima")]))
    a = v.planos[0].atores[0]
    assert [atuacao_._rumo(v.planos[0], a, t, 0.0) % 360 for t in (0.5, 1.5)] == [270.0, 180.0]      # -180 e 180 são o mesmo rumo


def test_deitado_na_cama_e_deitado_de_um_quarto_de_volta(tmp_path):
    from acervo.acoes import deitar  # noqa: F401

    d = gente.desenha("zelador", "lado", "deitado")
    assert d["m"].shape[1] > 2 * d["m"].shape[0] and d["cabeca"][0] > d["ancora"][0]
    with pytest.raises(ValueError, match="só existe em vista='lado'"):
        gente.desenha("zelador", "frente", "deitado")
    v = video(tmp_path, Plano("pixel", dur=1.0, atores=[Ator("mae", pos=(0, 3), deita="dir", piscar=True), Ator("mae", nome="b", pos=(0, 3.5), deita="esq", piscar=True), Ator("mae", nome="c", pos=(0, 4), piscar=True)]))
    a, b, c = atuacao_.onde_estao(v.planos[0], 0.5)["atores"]
    assert a["m"].shape[1] > a["m"].shape[0] and np.array_equal(a["m"], atuacao_.onde_estao(v.planos[0], 0.5)["atores"][0]["m"])
    assert a["cabeca"][0] > a["ancora"][0] and b["cabeca"][0] < b["ancora"][0]
    assert c["m"].shape[0] > c["m"].shape[1]
    f = [caixas.na_tela(atuacao_.onde_estao(v2.planos[0], 0.5))[0][1] for v2 in (video(tmp_path, Plano(None, dur=1.0, close=Close("mae", x=90, y=150, deitado=q))) for q in ("dir", "esq"))]
    assert f[0][0] > 90 > f[1][2]
    with pytest.raises(ValueError):
        Close("mae", deitado="baixo")


def test_abraco_e_objeto_maior_na_mao():
    from acervo.acoes import abracar  # noqa: F401

    for vista in gente.VISTAS:
        assert difere(gente.desenha("crianca", vista, "abracar_objeto", 0.8, objeto="dinossauro", mostra=2), gente.desenha("crianca", vista, "abracar_objeto", 0.8)), vista
    n = [gente.desenha("pixel", "lado", "segurar", objeto="celular", escala=2.0, mostra=k) for k in (None, True, 3)]
    assert len({d["img"].tobytes() for d in n}) == 3 and n[2]["m"].sum() > n[1]["m"].sum() > n[0]["m"].sum()
    with pytest.raises(ValueError, match="mostra"):
        gente.desenha("pixel", "lado", "segurar", objeto="celular", mostra=9)


def test_acao_comeca_no_meio_e_emenda_sem_descer_o_braco(tmp_path):
    def mao(acao):
        v = video(tmp_path, Plano("pixel", dur=2.0, atores=Ator("pixel", pos=(0, 3), vista="lado", acao=[(0, "puxar"), (1.0, acao)])))
        a = [atuacao_.onde_estao(v.planos[0], t)["atores"][0] for t in (0.95, 1.0, 1.1, 1.2, 1.3, 1.4)]
        return [q["maos"]["dir"][1] - q["ancora"][1] for q in a], atuacao_._acao(v.planos[0], v.planos[0].atores[0], 1.2)

    solto, (_, zero) = mao("levantar_objeto")
    emenda, (nome, u) = mao(("levantar_objeto", "emenda"))
    assert nome == "levantar_objeto" and zero == 0 < u and max(solto) > solto[0] + 10 and max(emenda) <= emenda[0] + 3
    assert mao(("levantar_objeto", 0.4))[1] == ("levantar_objeto", 0.4)
    with pytest.raises(ValueError, match="emenda"):
        mao(("levantar_objeto", "logo"))
    v = video(tmp_path, Plano("pixel", dur=1.0, atores=Ator("pixel", acao=("voar", 0.2))))
    assert "'voar'" in "".join(render_.revisa(v))


def test_expressoes_do_corpo_sao_as_do_close_e_bigode_caido_e_opcao():
    assert set(gente.EXPRESSOES) == set(rosto.EXPRESSOES)
    for escala in (1.0, 2.0):
        assert len({gente.desenha("florista", acao="em_pe", expressao=e, escala=escala)["img"].tobytes() for e in gente.EXPRESSOES}) == len(gente.EXPRESSOES)
    for quem in ("zelador", "encanador", "estoquista_b"):
        assert difere(gente.desenha(quem, acao="em_pe"), gente.desenha(quem, acao="em_pe", bigode="caido"))
        assert difere(rosto.busto(quem), rosto.busto(quem, bigode="caido"))
    with pytest.raises(ValueError):
        rosto.busto("zelador", bigode="torto")


def test_luz_tem_nome_proprio_e_camisa_tambem(tmp_path):
    from acervo.efeitos import luz_na_pessoa  # noqa: F401

    def cena(**k):
        ef = k.pop("efeitos", ())
        return video(tmp_path, Plano("pixel", dur=1.0, efeitos=ef, atores=Ator("fornecedor", pos=(0, 3), **k))).cena
    c = {n: f(f.__self__.planos[0], 0.5) for n, f in dict(sem=cena(), luz=cena(luz=(1, 0.7, 0.5)), cor=cena(cor=(1, 0.7, 0.5)), camisa=cena(camisa=1), lado=cena(efeitos=[Efeito("luz_de_lado", quem="fornecedor", de=(1, 0))]), contra=cena(efeitos=[Efeito("contraluz", quem="fornecedor")]), outro=cena(efeitos=[Efeito("contraluz", quem="pixel")])).items()}
    assert np.array_equal(c["luz"], c["cor"]) and np.array_equal(c["sem"], c["outro"])
    assert len({c[n].tobytes() for n in ("sem", "luz", "camisa", "lado", "contra")}) == 5


# legenda que enxerga a letra das peças e não pula à toa -------------------------------------------------------------------------
def _sala_t(nome, monkeypatch, peca):
    def faz():
        S = salas.Sala(cx=90, horiz=150)
        S.comodo(esq=-2.2, dir=2.2, fundo=5, teto=2.9)
        peca(S)
        return S

    monkeypatch.setitem(salas.AMBIENTES, nome, faz)


def test_ator_com_tres_numeros_na_posicao_diz_onde_vai_a_altura():
    with pytest.raises(ValueError, match="a altura vai em y=0.5"):
        Ator("zelador", pos=(0, 0.5, 3.6))


def test_fusao_troca_cada_pixel_uma_vez_sem_misturar_cor():
    A, B = np.zeros((320, 180, 3), np.float32), np.ones((320, 180, 3), np.float32)
    f = estudio.efeitos.TRANSICOES["fusao"]
    n = [float(f(A, B, u, None, 5).mean()) for u in (0.0, 0.25, 0.5, 0.75, 1.0)]
    assert n == [0.0, 0.25, 0.5, 0.75, 1.0] and set(np.unique(f(A, B, 0.4, None, 5, lado=3))) == {0.0, 1.0}


def test_legenda_auto_sai_da_letra_de_tela_e_de_cartaz(tmp_path, monkeypatch):
    img = np.zeros((40, 30, 3), np.float32) + 0.8

    def tela(q):
        f = q.face == "frente"
        if f.any():
            t = telas.Quadro(q, f, 0.012)
            t.fundo(("papel", 4))
            t.escreve("PEDIDO", 4, 4, ("preto", 2))

    pecas = {
        "auto_cartaz_t": lambda S: S.caixa(0, 0.55, 3.5, 0.7, 0.75, 0.03, "papel", tex=lambda q: q.imagem(q.face == "frente", img)),
        "auto_tela_t": lambda S: S.caixa(0, 0.55, 3.5, 0.9, 0.6, 0.03, "metal", tex=tela),
    }
    for nome, peca in pecas.items():
        _sala_t(nome, monkeypatch, peca)
        v = video(tmp_path, Plano(nome, falas=["a"], legenda="auto", camera=dict(z=1.0)), falas=[dict(id="a", quem="zelador", texto="Olha o que está escrito ali na frente.", dur_s=1.4)])
        p = v.planos[0]
        v.legenda(v.cena(p, 0.8), p, 0.8)
        caixas_ = v._placas_em(p, 0.8, v.info)
        assert caixas_, nome
        assert not any(caixas.toca(v._leg, c) for c in caixas_), nome


def test_legenda_auto_fica_na_linha_do_plano_anterior_quando_ela_serve(tmp_path):
    F = [dict(id=i, quem="zelador", texto="Quase pronto, falta só a água.", dur_s=1.2) for i in "abc"]
    longe = dict(close=Close("zelador", y=120))
    v = video(tmp_path, Plano(falas=["a"], legenda=dict(y=236), **longe), Plano(dur=0.5), Plano(falas=["b"], legenda="auto", **longe), Plano(falas=["c"], legenda="auto", close=Close("zelador", y=262)), falas=F)
    assert v.linha_legenda(v.planos[2], 0) == 236      # serve: fica, mesmo com um plano mudo no meio
    assert v.linha_legenda(v.planos[3], 0) != 236      # cobriria o rosto: sai
    K = render_.chaves(v)
    antes = render_._chave(v, K, v.planos[2])
    v._linhas[2] = 230
    assert render_._chave(v, K, v.planos[2]) != antes and render_._chave(v, K, v.planos[0]) == K[0]      # a linha herdada entra no nome do desenho guardado


# sala limpa, argumento desconhecido e desenhos pedidos depois ----------------------------------------------------------------------
def _sala_clara(limpa, tom=0.0):
    def tex(q):
        q.pinta(q.fioh(1.2) & (q.y > 0), cor=("papel", 2))

    S = salas.Sala(cx=90, horiz=150, limpa=limpa)
    S.comodo(-2, 2, 6, 3, mat="papel", tex_fundo=tex)
    S.lampada(1.3, 2.0, 5.2, 0.3, 2.0)
    return S


def test_sala_limpa_guarda_o_fio_de_um_pixel_e_nao_mancha_a_parede():
    from motor import NOMES, PAL

    papel = PAL[NOMES.index("papel")]
    linha = lambda img, n: (np.abs(img[140:200, 8:172] - papel[n]).max(-1) < 1e-4).mean(1).max()  # noqa: E731  a linha da tela mais cheia dessa cor
    niveis = lambda img: sum((np.abs(img[95:210, 10:80] - papel[n]).max(-1) < 1e-4).any() for n in range(6))  # noqa: E731  longe da lâmpada
    antes, limpa = _sala_clara(False).render(), _sala_clara(True).render()
    assert linha(antes, 2) < 0.5 and linha(limpa, 2) > 0.9
    img = limpa.copy()
    fio = 140 + int((np.abs(limpa[140:200, 8:172] - papel[2]).max(-1) < 1e-4).mean(1).argmax())
    img[fio] = img[fio - 1]
    assert niveis(antes) > 1 and niveis(img) == 1


def test_personagem_da_sala_limpa_nao_e_recortado_pela_cor(monkeypatch):
    import e2

    for quem in e2.C:
        i = e2.draw(quem)
        assert np.array_equal(e2.mascara(quem), ~((np.abs(i - e2.BG).max(-1) < 1e-5) | (np.abs(i - e2.SH).max(-1) < 1e-5)))
    # Uma camisa da cor do fundo: pela cor, o tronco fica furado; pela máscara, não.
    monkeypatch.setitem(e2.R, "black", np.repeat(e2.BG[None] if e2.BG.ndim == 1 else e2.BG, 5, 0))
    m = [(S.personagem("lotus"), S.recortes[-1]["m"])[1] for S in (salas.Sala(limpa=False), salas.Sala(limpa=True))]
    assert m[1].sum() - m[0].sum() > 300


def test_argumento_desconhecido_do_ator_diz_o_nome_parecido(tmp_path):
    v = video(tmp_path, Plano("pixel", dur=0.5, atores=Ator("lotus", altrua=0.9)))
    with pytest.raises(ValueError, match="altrua=0.9.*altura="):
        v.cena(v.planos[0], 0.2)
    gente.desenha("lotus", altura=0.9, camisa=1, girar=10)      # conhecido, mesmo sem uso nesta ação
    gente.desenha("gato", "lado", "caixa", treme=True)


def test_vistas_do_gato_diz_o_que_ele_tem(tmp_path):
    from comandos import acervo

    with pytest.raises(SystemExit, match="lado.*frente.*--busca gato"):
        acervo.main(["vistas", "gato", str(tmp_path / "g.png")])


def test_abraco_em_volta_mostra_os_dedos_na_borda_de_la():
    from acervo.acoes import abracar  # noqa: F401

    d = lambda larg, **k: gente.desenha("lotus", "lado", "abracar_em_volta", 1.0, espelho=True, larg=larg, **k)  # noqa: E731
    for larg in (0.35, 0.45):
        r = d(larg)
        borda = r["ancora"][0] + 63 * (0.22 + larg)
        assert abs(r["m"].shape[1] - borda) < 3      # o desenho acaba na borda, nos dedos
    largo = d(0.8)
    assert largo["m"].shape[1] < largo["ancora"][0] + 63 * 0.8      # longe demais: a mão fica escondida, não solta no ar
    assert gente.desenha("lotus", "frente", "abracar_em_volta", 1.0)["m"].any()


def test_rosto_na_vista_de_cima_e_opcao_e_tem_expressao_e_boca():
    d = lambda **k: gente.desenha("lotus", "cima", "em_pe", 0.4, **k)  # noqa: E731
    assert difere(d(), d(rosto=1)) and not difere(d(), d(rosto=0))
    assert len({d(rosto=1, expressao=e)["img"].tobytes() for e in gente.EXPRESSOES}) == len(gente.EXPRESSOES)
    assert difere(d(rosto=1), d(rosto=1, boca=3)) and not difere(d(), d(boca=3))
    assert not difere(d(girar=180), d(girar=180, rosto=1))      # de costas não há rosto a mostrar


# prévia para o celular ------------------------------------------------------------------------------------------------------------
def test_mp4_diz_as_tres_cores_sem_mudar_a_imagem(tmp_path, monkeypatch):
    """Matriz, primárias e transferência: com uma só, o tocador adivinha as outras e a cor muda de um aparelho para outro."""
    import subprocess

    np.savez(tmp_path / "q.npz", i=np.random.default_rng(3).integers(0, 256, (320, 180, 3), np.uint8))
    monkeypatch.setattr(render_, "desenhos", lambda v, ns, procs=2: {n: str(tmp_path / "q.npz") for n in ns})
    f = tmp_path / "video.py"
    f.write_text("from estudio import *\nv=Video('cafe',falas=[],nome='mini')\nv.plano('pixel',dur=1.)\n", "utf-8")
    v = render_.carrega(str(f))
    campos = "stream=color_space,color_primaries,color_transfer,color_range"
    r = []
    for nome, filtro in (("com", render_.CORES), ("sem", "null")):
        monkeypatch.setattr(render_, "CORES", filtro)
        s = render_.mp4(v, str(tmp_path / f"{nome}.mp4"), escala=3, t1=0.25, trancar=False)
        cor = subprocess.run(["ffprobe", "-v", "error", "-show_entries", campos, "-of", "csv=p=0", s], capture_output=True, text=True).stdout.strip().strip(",")
        r.append((cor, subprocess.run(["ffmpeg", "-v", "error", "-i", s, "-f", "md5", "-"], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout))
    assert r[0][0] == "tv,bt709,bt709,bt709"
    assert r[0][1] == r[1][1] != ""


@pytest.mark.render
def test_previa_pequena_com_som_numeros_e_teto(tmp_path):
    import json
    import subprocess
    import wave

    a = tmp_path / "voz.wav"
    with wave.open(str(a), "wb") as w:
        w.setparams((1, 2, 48000, 0, "NONE", ""))
        w.writeframes((np.sin(np.arange(24000) / 20) * 9000).astype("<i2").tobytes())
    f = tmp_path / "video.py"
    f.write_text("from estudio import *\nv=Video('cafe',falas=[],nome='mini')\nv.plano(dur=1.,close=Close('zelador'))\n", "utf-8")
    v = render_.carrega(str(f))
    s = render_.mp4(v, str(tmp_path / "p.mp4"), procs=1, escala=4, trancar=False, numeros=True, som=str(a), mega=0.05)
    d = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,duration", "-of", "json", s], capture_output=True, text=True).stdout)["streams"]
    assert (d[0]["width"], d[0]["height"]) == (720, 1280) and d[1]["codec_type"] == "audio" and abs(float(d[1]["duration"]) - 1) < 0.1
    assert Path(s).stat().st_size < 60_000
    with pytest.raises(SystemExit, match="não achei"):
        render_.mp4(v, str(tmp_path / "q.mp4"), som="nada.wav", trancar=False)
