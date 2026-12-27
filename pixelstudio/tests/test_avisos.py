"""Legenda que se posiciona sozinha e os avisos de `confere` que olham o corpo e os efeitos do vídeo."""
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
import efeitos  # noqa: E402
import moveis  # noqa: E402
import render_  # noqa: E402
import salas  # noqa: E402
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


def test_a_legenda_segue_a_lista_de_planos_que_o_video_trocou(tmp_path):
    P = lambda y: Plano(falas=["a"], legenda=dict(y=y))  # noqa: E731
    v = video(tmp_path, P(60), P("auto"))
    assert v.linha_legenda(v.planos[1], 0) == 60      # nada a cobrir: fica a linha do plano anterior
    v.planos, v.pronto = [P(90), P("auto")], False
    assert v.monta().linha_legenda(v.planos[1], 0) == 90


def test_o_video_que_tem_o_seu_linha_legenda_e_obedecido(tmp_path):
    class Meu(Video):
        def linha_legenda(s, p, t):
            return 90 if p.i == 0 else super().linha_legenda(p, t)

    v = Meu("cafe", falas=[dict(f) for f in FALAS], pasta=str(tmp_path))
    comum = video(tmp_path, Plano(falas=["a"], legenda=dict(y=90)))
    v.plano(Plano(falas=["a"])), v.plano(Plano(falas=["a"], legenda="auto"))
    v.monta()
    for w in (v, comum):
        w.quadro(6)
    assert v._leg == comum._leg      # no desenho
    assert v.linha_legenda(v.planos[1], 0) == 90      # e como linha do plano anterior


def test_caixas_sem_desenhar_o_lugar_sao_as_da_cena(tmp_path):
    q = lambda x: Plano("pixel", atores=Ator("zelador", pos=(x, 3.6)))  # noqa: E731
    v = video(tmp_path, Plano("pixel", dur=1.0, atores=Ator("zelador", pos=[(0, (-0.5, 3.6)), (1, (0.5, 3.6))])), Plano(dur=1.0, close=Close("zelador")), Plano(dur=1.0, quadros=[q(0), q(0.3)]))
    for p in v.planos:
        v.cena(p, 0.4)
        a, b = ([(f, M) for _, f, M in caixas.na_tela(i, p.divisao)] for i in (v.info, atuacao_.onde_estao(p, 0.4)))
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


# letra de placa ------------------------------------------------------------------------------------------------------------
def com_placa():
    S = salas.Sala(cx=90, horiz=150)
    S.comodo(esq=-2.5, dir=2.5, fundo=6, teto=2.9)
    moveis.quadro(S, 0, 1.5, 5.95, w=1.6, h=0.5, texto="ENTREGA", alt=0.12)
    return S


def sala_com_placa(nome, monkeypatch):
    monkeypatch.setitem(salas.AMBIENTES, nome, com_placa)


def test_acusa_letra_de_placa_pequena_demais(tmp_path, monkeypatch):
    sala_com_placa("com_placa_t", monkeypatch)
    v = video(tmp_path, *(Plano("com_placa_t", dur=1.0, camera=dict(z=z), **k) for z, k in ((0.0, {}), (2.6, {}), ([(0, 0.0), (1, 2.6)], {}), (0.0, dict(letra_ok=True)))))
    monkeypatch.setattr(render_, "desenhos", lambda v, ns, procs: [])
    monkeypatch.setattr(v, "n", 0)
    r = [a for a in render_.confere(v) if "placa" in a]
    assert len(r) == 1 and r[0].startswith("plano 1,") and "'ENTREGA'" in r[0] and "precisa de 7" in r[0]      # de perto, ou lida uma vez no plano, não acusa


def test_legenda_auto_sai_da_placa_da_sala(tmp_path, monkeypatch):
    sala_com_placa("placa_na_legenda_t", monkeypatch)
    v = video(tmp_path, Plano("placa_na_legenda_t", falas=["a"], legenda="auto", camera=dict(z=2.6, hz=205)))
    p = v.planos[0]
    v.legenda(v.cena(p, 0.8), p, 0.8)
    placa = v.info["placas"][0][-1]
    assert placa[1] < 188 + 24 and placa[3] > 188 and not caixas.toca(v._leg, placa)      # no 188 a legenda taparia a palavra


# texto que cai ---------------------------------------------------------------------------------------------------------------
def test_texto_cai_livre_nao_atravessa_rosto_e_cai_segue_igual(tmp_path):
    P = lambda entra, y: Plano(dur=1.0, close=Close("zelador"), textos=[Texto("CAFÉ", 90, y, fundo="#111219", entra=entra)])  # noqa: E731
    v = video(tmp_path, P("cai", 192), P("cai_livre", 192), P("cai_livre", 60), P("cai", 60))
    chega = lambda p, t: any("CAFÉ" in a for a in olha(v, p, t))  # noqa: E731
    assert chega(v.planos[0], 0.01) and not chega(v.planos[0], 0.5)
    assert not any(chega(v.planos[1], t) for t in (0.01, 0.09, 0.17, 0.5))
    q = [v.letreiros.queda(p, p.textos[0], 0) for p in v.planos[1:3]]
    assert q[0] < 40 and q[1] == 40      # sem rosto no caminho, é o mesmo 'cai'
    assert (v.cena(v.planos[2], 0.05) == v.cena(v.planos[3], 0.05)).all()


# poeira ------------------------------------------------------------------------------------------------------------------------
def test_poeira_cheia_tem_mais_bolas_e_nao_maiores(monkeypatch):
    from acervo.efeitos import clima

    def bolas(**k):
        r = []
        monkeypatch.setattr(clima, "_bola", lambda img, x, y, raio, *a: r.append(raio))
        clima.e_poeira(np.zeros((320, 180, 3), np.float32), 0.12, 1, (90, 200, 5.0), {}, **k)
        return r

    normal, forte, cheia = bolas(), bolas(forca=2.0), bolas(forca=2.0, cheia=True)
    assert len(normal) == len(forte) == 8 and len(cheia) > 2 * len(normal)
    assert max(forte) > 1.8 * max(normal) and max(cheia) < 1.25 * max(normal)


# nomes errados ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("k, espera", [
    (dict(efeitos=[Efeito("poera")]), "'poera' não existe. Quis dizer 'poeira'?"),
    (dict(efeitos=[Efeito("poeira", força=2)]), "não tem o parâmetro 'força'. Quis dizer 'forca'?"),
    (dict(efeitos=[Efeito("raio_ceu", forca=1)]), "não tem o parâmetro 'forca'"),      # o ** do acervo só engole o que o motor passa
    (dict(efeitos=[Efeito("exclama", "zelado_r")]), "que não está no plano. Quis dizer 'zelador'?"),
    (dict(estado={"notbook": dict(tela="erro")}), "não existe nesta sala. Quis dizer 'notebook'?"),
    (dict(estado={"notebook": dict(tla="erro")}), "não usa 'tla'. Quis dizer 'tela'?"),
    (dict(estado={"notebook": 1}), "recebe um dict"),
    (dict(estado={"notebook": dict(x=[(0, 0), (1, 1, "suvae")])}), "curva 'suvae'. Quis dizer 'suave'?"),
    (dict(camera=dict(zoom=2)), "a câmera não tem 'zoom'"),
    (dict(moldura="lembrança"), "Quis dizer 'lembranca'?"),
    (dict(entra=("íris", 0.5)), "Quis dizer 'iris'?"),
    (dict(entra=("iris", 0.5, dict(centro=(9, 9)))), "não tem o parâmetro 'centro'"),
])
def test_planos_recusa_nome_errado_e_diz_o_certo(tmp_path, capsys, k, espera):
    import acervo.efeitos.extras  # noqa: F401  raio_ceu

    v = video(tmp_path, Plano("pixel", dur=1.0, atores=Ator("zelador", pos=(0, 3.6))), Plano("pixel", dur=1.0, atores=Ator("zelador", pos=(0, 3.6)), **k))
    with pytest.raises(SystemExit, match="erro"):
        render_.main(v, ["planos"])
    s = capsys.readouterr().out
    assert "ERRO plano 2: " in s and espera in s and "total 2.00s" in s


def test_planos_aceita_o_que_existe_e_a_funcao_do_video(tmp_path, monkeypatch, capsys):
    monkeypatch.setitem(efeitos.EFEITOS, "livre_t", lambda img, t, d, pt, info, **k: img)
    monkeypatch.setitem(efeitos.EFEITOS, "certo_t", lambda img, t, d, pt, info, cor="#FFFFFF": img)
    q = Plano("pixel", atores=Ator("zelador"), efeitos=[Efeito("certo_t", core=1)])
    a = Ator("zelador", pos=(0, 3.6))
    ok = Plano("pixel", dur=1.0, atores=a, efeitos=[Efeito("livre_t", qualquer=1), Efeito("certo_t", cor="#000000"), Efeito("poeira", forca=[(0, 1), (1, 2, "sai")], cheia=True)], entra=("iris", 0.5, dict(em=(90, 90))),
               estado={"porta": [(0, 0), (0.6, 1)], "notebook": dict(tela="erro", v=0.5, x=lambda t: t), "luz": 0.4, "sol": 0}, camera=dict(mira="zelador", na_tela=(90, 100), treme=1, x=[(0, 0), (-0.1, 0.2)]))
    render_.main(video(tmp_path, ok), ["planos"])
    assert "ERRO" not in capsys.readouterr().out
    import nomes

    r = nomes.erros(video(tmp_path, Plano(dur=1.0, quadros=[q])))
    assert len(r) == 1 and "'core'" in r[0] and "'cor'" in r[0]      # também dentro da tela dividida
