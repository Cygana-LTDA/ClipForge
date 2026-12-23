"""A Cygana (acervo/personagens/cygana.py): a forma segue a marca, o desenho segue o aprovado e ela atua pelas portas do estúdio.

tests/cygana.json guarda o hash dos pixels aprovados pelo usuário, tirado antes de o personagem entrar no acervo: "estado/acabamento/escala"."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402  abre motor/ e gente/
import fonte  # noqa: E402
import gente  # noqa: E402
import gente_elenco  # noqa: E402
import rosto  # noqa: E402
from acervo.lugares import recepcao  # noqa: E402,F401  a sala de paredes lisas do teste de plano
from acervo.personagens import cygana  # noqa: E402
from estudio import Ator, Close, Video  # noqa: E402

APROVADO = json.loads(Path(__file__).with_name("cygana.json").read_text(encoding="utf8"))
# pose da folha aprovada -> ação do acervo que começa nela
ACAO = dict(
    neutro="parado", desconfiado="desconfiar", panico="panico", cansado="cansado", satisfeito="satisfeito", apontando="apontar",
    avisei="avisar", teclado="digitar", dormindo="digitar_dormindo", segurando="empurrar_arco", boia="boiar",
)
ESTADO = {**{k: cygana.POSTURA[k] for k in ACAO}, "piscando": dict(fecha=1.0), "fala1": dict(fecha=0.10, olhar=(0, 0.10))}


def marca(d):
    im = np.clip(np.round(d["img"] * 255), 0, 255).astype(np.uint8)
    im[~d["m"]] = 0
    ys, xs = np.nonzero(d["m"])
    ax, ay = d["ancora"]
    corte = im[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    return [hashlib.sha256(corte.tobytes()).hexdigest()[:16], int(xs.min() - ax), int(ys.min() - ay), corte.shape[1], corte.shape[0]]


def faz(acao="parado", t=0.0, **k):
    return gente.desenha("cygana", acao=acao, t=t, **k)


def igual(a, b):
    return a["m"].shape == b["m"].shape and a["ancora"] == b["ancora"] and (a["m"] == b["m"]).all() and (a["img"] == b["img"]).all()


# a marca -----------------------------------------------------------------------------------------------------------------------
def test_a_forma_guardada_e_a_oficial():
    """O estúdio não lê o motor de animação; se o símbolo mudar lá, este teste manda atualizar QUADRO e CONTORNO."""
    texto = (BASE.parent / "animation" / "src" / "brand" / "logos.data.ts").read_text(encoding="utf8")
    trecho = texto[texto.index('"cygana"') :]
    achado = re.search(r"symbol: \{[^\n]*?viewBox: '([^']+)'[^\n]*?d=\\?\"([^\"\\]+)\\?\"", trecho)
    assert achado, "logos.data.ts mudou de formato"
    assert (cygana.QUADRO, cygana.CONTORNO) == achado.groups()


def test_em_repouso_a_linha_devolve_o_contorno_oficial():
    """O corpo é a linha central mais meia espessura; no arco, os dois lados refeitos caem em cima das duas curvas oficiais."""
    meia = cygana._mundo(cygana.AC, cygana.AL)
    _, (fora, _) = cygana.oficial()
    for lado, curva in ((cygana.AC - meia, fora[0][::-1]), (cygana.AC + meia, fora[2])):
        oficial = cygana.curva(curva, 2000)
        assert np.linalg.norm(lado[:, None] - oficial[None], axis=2).min(1).max() < 0.15  # em unidades do símbolo, que tem 257 de largura


@pytest.mark.parametrize("pose", ESTADO)
def test_desenho_igual_ao_aprovado(pose):
    for acabamento in ("1", "2"):
        assert marca(cygana.traca(int(acabamento), ESTADO[pose], 1.0)) == APROVADO[f"{pose}/{acabamento}/1.0"]


@pytest.mark.render
def test_desenho_igual_ao_aprovado_em_todas_as_escalas():
    assert len(APROVADO) == 78
    for chave, valor in APROVADO.items():
        pose, acabamento, escala = chave.split("/")
        assert marca(cygana.traca(int(acabamento), ESTADO[pose], float(escala))) == valor, chave


@pytest.mark.parametrize("pose", ACAO)
def test_acao_comeca_na_pose_aprovada(pose):
    assert marca(faz(ACAO[pose])) == APROVADO[f"{pose}/2/1.0"]


def test_acabamento_e_parametro_com_a_luz_por_padrao():
    assert marca(faz()) == marca(faz(acabamento="luz")) == APROVADO["neutro/2/1.0"]
    assert marca(faz(acabamento="linha")) == APROVADO["neutro/1/1.0"] != APROVADO["neutro/2/1.0"]
    assert marca(faz(escala=1.4)) == APROVADO["neutro/2/1.4"]


def test_o_simbolo_nunca_sai_espelhado():
    so = dict(maos=False, pes=False)
    assert igual(faz(**so), faz(espelho=True, **so))
    a, b = faz("avisar"), faz("avisar", espelho=True)
    assert a["maos"]["dir"][1] < a["maos"]["esq"][1] and b["maos"]["esq"][1] < b["maos"]["dir"][1]  # a mão que avisa troca de lado


# atuar -------------------------------------------------------------------------------------------------------------------------
def test_toda_acao_e_expressao_sai_desenhada():
    ficha = cygana.FICHAS[0]
    assert sorted(ficha["acoes"]) == sorted(gente.acoes_de("cygana"))
    for a in ficha["acoes"]:
        for v in ("frente", "lado"):
            d = faz(a, 0.4, vista=v)
            assert d["m"].any() and np.isfinite(d["img"]).all() and 0 <= d["img"].min() and d["img"].max() <= 1, (a, v)
    assert len({marca(faz(expressao=e))[0] for e in gente.EXPRESSOES}) == len(gente.EXPRESSOES)


@pytest.mark.parametrize("acao", ("andar", "correr"))
def test_o_pe_no_chao_nao_patina(acao):
    """O pé apoiado anda para trás na mesma velocidade com que o estúdio leva o corpo para a frente."""
    a = cygana.ACOES[acao]
    velocidade = a["passo"] / a["dur"]
    dt = a["dur"] / 40
    n = 0
    for i in range(40):
        p, q = a["f"](i * dt, "lado")["pes"], a["f"]((i + 1) * dt, "lado")["pes"]
        for k in (0, 1):
            if p[k]["p"][1] == q[k]["p"][1] == 0 and q[k]["p"][0] < p[k]["p"][0]:
                n += 1
                assert (p[k]["p"][0] - q[k]["p"][0]) * cygana.PORTE / 63 / dt == pytest.approx(velocidade, rel=1e-6)
    assert n >= 36


def test_maos_e_pes_atuam_sem_o_corpo():
    maos = faz("nao", 0.125, corpo=False, pes=False)
    assert 0 < maos["m"].sum() < faz("nao", 0.125)["m"].sum() / 2
    um_pe = faz(corpo=False, maos=False, pes=[None, dict(p=(0, 6, 0), gira=80, bico=-20)])
    assert 0 < um_pe["m"].sum() < maos["m"].sum()
    assert not faz(corpo=False, maos=False, pes=False)["m"].any()


def test_reflexo_e_acessorio_sao_encaixes(monkeypatch):
    limpo = faz()
    assert not igual(limpo, faz(reflexo="botao"))
    assert not igual(faz(reflexo="botao"), faz(reflexo=("botao", 0.0)))
    com = faz(acessorio="boia")
    assert com["m"].sum() > limpo["m"].sum() + 500
    monkeypatch.setitem(cygana.ACESSORIOS, "outra", cygana.ACESSORIOS["boia"])  # quem registra um novo não mexe no desenho
    assert igual(com, faz(acessorio="outra"))


def test_o_erro_diz_o_que_existe():
    for k, texto in (
        (dict(acao="varrer"), "parado"), (dict(maos=[None, "garra"]), "aberta"), (dict(acessorio="chapeu"), "boia"),
        (dict(reflexo="lua"), "botao"), (dict(objeto="vassoura"), "caneca"), (dict(vista="cima"), "frente"),
    ):
        with pytest.raises(ValueError, match=texto):
            faz(**k)


# no vídeo ----------------------------------------------------------------------------------------------------------------------
PALAVRAS = [[0.05, 0.25], [0.25, 0.62], [1.2, 1.65], [1.65, 2.2]]
FALAS = [
    dict(id="a", quem="cygana", texto="Eu disse: ninguém mexe.", dur_s=2.4, palavras=PALAVRAS),
    dict(id="b", quem="zelador", texto="Mas era só uma vírgula.", dur_s=1.7),
]


def test_fala_no_tempo_das_palavras_e_para_quando_ouve():
    """Sem boca: o arco e o corpo se mexem com a abertura que os outros têm na boca."""
    fala = estudio.Fala(FALAS[0])
    corpo = dict(maos=False, pes=False)
    quieto = marca(faz(**corpo))
    marcas = {t: marca(faz(boca=fala.boca(t), **corpo)) for t in np.arange(0, 2.4, 1 / 12)}
    assert len({m[0] for m in marcas.values()}) >= 3
    assert all(m == quieto for t, m in marcas.items() if 0.75 < t < 1.1)  # a pausa entre as palavras
    assert any(m != quieto for t, m in marcas.items() if 0.05 < t < 0.6)
    assert marca(rosto.busto("cygana", boca=2)) != marca(rosto.busto("cygana")) == marca(rosto.busto("cygana", boca=0))


def test_atriz_e_close_num_plano(tmp_path):
    v = Video("cygana", falas=[dict(f) for f in FALAS], pasta=str(tmp_path))
    anda = Ator("cygana", pos=[(0, (-0.6, 3.6)), (1.2, (0.4, 3.6))], expressao="desconfiado")
    v.plano("recepcao_sol", falas=["a"], camera=dict(z=0.6), atores=[anda, Ator("zelador", pos=(0.9, 3.9))])
    v.plano("recepcao_sol", falas=["b"], close=Close("cygana", reflexo="botao", mao="aviso"))
    v.monta()
    a, b = v.quadro(0.5), v.quadro(v.dur - 0.5)
    for q in (a, b):  # o vermelho da marca aparece nos dois
        q = np.asarray(q, np.float32)
        q = q / 255 if q.max() > 1 else q
        assert (np.abs(q - np.array([0xBE, 0x16, 0x22]) / 255).max(-1) < 0.05).sum() > 300


def test_a_cor_da_cygana_nao_cai_no_ambar(tmp_path):
    assert estudio.MARCA["cygana"]["cor"] == "#BE1622"
    import novo

    novo.cria(str(tmp_path / "conto"), "conto", "cygana")
    assert "#E6A53A" not in (tmp_path / "conto" / "video.py").read_text(encoding="utf8")


def test_aspas_angulares_na_fonte():
    a, b, nada = (np.asarray(fonte.escreve(c)) for c in "«»?")
    assert a.any() and b.any() and not (a.shape == nada.shape and (a == nada).all())
    assert a.sum() == b.sum() and not (a == b).all()


def test_quem_nao_usa_a_cygana_nao_a_carrega():
    """Só o vídeo que a importa a tem no elenco: as outras histórias seguem com o cache e a lista de antes."""
    codigo = f"import sys; sys.path.insert(0,{str(BASE)!r}); import estudio,gente; assert 'cygana' not in gente.QUEM and 'gato' in gente.QUEM; from acervo.personagens import cygana; assert 'cygana' in gente.QUEM"
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", codigo], capture_output=True, text=True, encoding="utf8", timeout=60)
    assert r.returncode == 0, r.stderr


def test_personagem_proprio_novo_entra_pela_mesma_porta():
    """Um registro e ele já é do elenco, atua e tem close, sem editar outro arquivo."""
    p = gente_elenco.PROPRIOS["cygana"]
    try:
        gente_elenco.registra_proprio("prova", corpo=p["corpo"], close=p["close"], acoes=dict(parado=dict(dur=1.0, repete=True)))
        assert "prova" in gente.QUEM and list(gente.acoes_de("prova")) == ["parado"]
        assert marca(gente.desenha("prova")) == marca(faz()) and marca(rosto.busto("prova")) == marca(rosto.busto("cygana"))
    finally:
        gente_elenco.PROPRIOS.pop("prova", None)
        gente._atualiza()
    assert "prova" not in gente.QUEM
