"""As peças aprovadas da história «Não pisca» saem do acervo como foram aprovadas, por hash dos pixels (tests/nao_pisca.json).

Os hashes nasceram dos arquivos aprovados da história, e não do acervo. Mudou uma peça de propósito, com a imagem aprovada de novo?
Regrave: python pixelstudio/tests/test_nao_pisca.py grava"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402
import atuacao_  # noqa: E402
import efeitos  # noqa: E402
import gente  # noqa: E402
import rosto  # noqa: E402
import salas  # noqa: E402
from acervo.acoes import boia, botao, coco, oculos, soterrado  # noqa: E402,F401  importar registra
from acervo.efeitos import pisca  # noqa: E402
from acervo.lugares import estudio_cygana, praia as lugar_praia  # noqa: E402
from acervo.objetos import avisos, cocos, letras, na_mao_coco, na_tela, no_olho, vestir, volume  # noqa: E402,F401
from acervo.objetos.praia import basculante  # noqa: E402
from acervo.personagens import praia  # noqa: E402,F401

GUARDADO = Path(__file__).with_name("nao_pisca.json")
MAOS = [dict(p=(-18, 22, 20), ang=60, gira=180, pose="segura"), dict(p=(18, 22, 20), ang=-60, gira=180, pose="segura")]
# (lugar, câmera, estado): cada versão uma vez, e o que muda por estado
LUGARES = {
    "tarde": ("cygana", {}, dict(vida=2.5, hora=17.983)),
    "linhas de perto": ("cygana", estudio_cygana.CAMERAS["sala_detalhe"][1], dict(vida=0.0)),
    "consertada": ("cygana", dict(z=0.4, giro=12), dict(vida=2.0, conserto=0.5)),
    "noite": ("cygana_noite", estudio_cygana.CAMERAS["sala_mesa"][1], dict(hora=2.2)),
    "amanhecer": ("cygana_amanhecer", {}, dict(virgula=1.0)),
    "apagada": ("cygana_apagada", dict(giro=-20), {}),
    "praia": ("praia", dict(z=-0.5), dict(vida=3.3)),
    "praia, quiosque": ("praia", dict(z=2.5, x=1.1), dict(visor=dict(texto="COCO 100"))),
    "praia, tarde": ("praia_tarde", {}, dict(vida=7.9, mare=1.7)),
    "peças": ("_nao_pisca", {}, {}),
}
# (quem, vista, ação, segundo, o resto)
CORPOS = [
    *[("apressado", v, "parado", 0.2, dict(escala=e)) for v, e in (("frente", 1.0), ("lado", 1.5), ("costas", 1.0), ("3q_costas", 2.0))],
    *[("vendedor_coco", v, "parado", 0.2, dict(escala=e)) for v, e in (("frente", 1.0), ("lado", 1.5), ("costas", 1.0), ("3q_costas", 2.0))],
    *[("apressado", "lado", a, 0.4, {}) for a in ("ponta_dos_pes", "dedo_congelado", "apertar_botao", "recolher_dedo", "dedo_preso")],
    *[("apressado", "frente", a, 0.4, {}) for a in ("dedo_congelado", "vestir_boia", "andar_boia", "parado_boia", "abracar_pato", "baixar_oculos", "sentado_coco")],
    *[("vendedor_coco", "frente", a, 0.6, {}) for a in ("telefone_coco", "estender_coco", "olhar_embaixo", "tomar_coco", "procurar_canudo", "soterrado")],
    *[("apressado", "frente", "vestir_boia", t, dict(vem_de=-0.4)) for t in (0.1, 0.3)],
    ("apressado", "lado", "andar", 0.3, dict(boia=True, escuros=True, espelho=True)),
    ("vendedor_coco", "costas", "segurar", 0.3, dict(objeto="coco_aberto", boia=True)),
    ("florista", "frente", "andar", 0.3, dict(boia=True, escuros=0.5)),
    ("cygana", "frente", "parado", 0.4, dict(acessorio=["pato", dict(nome="oculos", dy=9.0)])),
    ("cygana", "lado", "andar", 0.3, dict(acessorio=["pato_dir", "oculos"])),
    ("cygana", "frente", "parado", 0.4, dict(acessorio="virgula", maos=MAOS)),
    ("cygana", "frente", "parado", 0.4, dict(acessorio=["virgula_media", "virgula_pequena"])),
    ("cygana", "frente", "parado", 0.4, dict(acessorio="bilhete", maos=MAOS)),
    ("cygana", "frente", "parado", 0.4, dict(maos=[dict(obj="frasco"), dict(obj="virgula")])),
    ("cygana", "frente", "parado", 0.4, dict(reflexo=("botao_dedo", 0.8))),
    ("cygana", "frente", "parado", 0.4, dict(reflexo=("patinho", 1.0))),
]
CLOSES = [
    ("apressado", "frente", dict(expressao="feliz", boca=1)),
    ("apressado", "lado", dict(extras=dict(escuros=0.0))),
    ("apressado", "frente", dict(extras=dict(escuros=0.7), mao=dict(pose="segura", objeto="pato", sobe=6))),
    ("vendedor_coco", "frente", dict(mao=dict(pose="segura", objeto="coco_canudo"))),
    ("vendedor_coco", "lado", dict(expressao="surpreso")),
]
FORMAS = [
    ("pato", {}), ("coco", {}), ("coco", dict(canudo=True)), ("coco", dict(cortado=True)), ("frasco", {}), ("frasco", dict(aberto=True, vazio=True)), ("virgula", {}),
    ("chiclete", {}), ("chiclete", dict(h=5.0)), ("botao", {}), ("botao", dict(aceso=True)), ("chinelos", {}), ("bolsa", {}), ("oculos", {}),
]


def marca(img, mascara=None):
    img = np.asarray(img)
    if mascara is not None:
        img = np.where(mascara[..., None], img, 0)
    h = hashlib.sha1(np.clip(np.round(img * 255), 0, 255).astype(np.uint8).tobytes())
    if mascara is not None:
        h.update(np.asarray(mascara, bool).tobytes())
    return h.hexdigest()[:16]


def lugar(nome):
    onde, camera, estado = LUGARES[nome]
    s = salas.sala(onde)
    return marca(s.render(cam=s.cam0.com(**camera), estado=estado, estavel=True))


def com_pecas(S):
    """As peças que são móvel, todas numa sala só."""
    cocos.montanha_cocos(S, 0.45, 7.7, 3)
    basculante(S, -3.25, 8.0)
    avisos.placa_tabuas(S, -0.4, 4.6)
    avisos.placa_zebrada(S, -1.1, 1.6, 5.0)
    avisos.bilhete_preso(S, 1.0, 1.2, 4.4, 20)
    cocos.fila_colirio(S, -1.0, 3.6, 14, colunas=7)
    volume.boia_pato(S, -0.8, 3.2, giro=-35.0)


salas.ambiente("_nao_pisca")(lambda: lugar_praia.praia("sol", extra=com_pecas))


def corpo(i):
    quem, vista, acao, t, k = CORPOS[i]
    d = gente.desenha(quem, vista, acao, t, **k)
    return marca(d["img"], d["m"])


def close(i):
    quem, vista, k = CLOSES[i]
    d = rosto.busto(quem, vista, **k)
    return marca(d["img"], d["m"])


def pecas():
    """{nome: hash} do que não é gente nem lugar."""
    ruido = np.random.default_rng(1).random((320, 180, 3)).astype(np.float32)
    r = {f"{n} {sorted(k)}": marca(*volume.peca(n, 1.5, giro=30, incl=20, **k)[:2]) for n, k in FORMAS}
    r.update({f"monte {n}": marca(*cocos.montanha_img(n, 0.7)[:2]) for n in (1, 2, 3)})
    r.update(
        bilhete=marca(*avisos.bilhete("g")), letrona=marca(*letras.letrona("CLIC.", 40)), gota=marca(*na_tela.gota(0.3)), suor=marca(*na_tela.suor(0.9)),
        respingo=marca(*na_tela.respingo(0.2)), brilho=marca(*na_tela.brilho_botao(0.1)), aviao=marca(*na_tela.aviao_img(0.1)), faixa=marca(*na_tela.faixa_img(0.4)),
        faixa_pequena=marca(*na_tela.faixa_img(0.4, False)), aviao_alto=marca(*na_tela.aviao_alto().fazer(1.2)), aviao_passa=marca(*na_tela.aviao().fazer(1.2)),
        chamada=marca(*na_tela.chamada("ANA").fazer(0.5)), palpebras=marca(*pisca.palpebras(lambda t: 0.4).fazer(0)), palpebras_fechadas=marca(*pisca.palpebras(lambda t: 0.0).fazer(0)), de_perto=marca(*volume.solto_de_perto("virgula", (0, 0, 1), giro=30).fazer(0)[:2]), pisca=marca(efeitos.TRANSICOES["pisca"](ruido, ruido[::-1], 0.3, None, 3)),
    )
    return r


def tudo():
    return dict(lugares={n: lugar(n) for n in LUGARES}, corpos=[corpo(i) for i in range(len(CORPOS))], closes=[close(i) for i in range(len(CLOSES))], pecas=pecas())


@pytest.fixture(scope="module")
def guardado():
    return json.loads(GUARDADO.read_text(encoding="utf8"))


@pytest.mark.parametrize("nome", LUGARES)
def test_lugar_igual_ao_aprovado(nome, guardado):
    assert lugar(nome) == guardado["lugares"][nome]


@pytest.mark.parametrize("i", range(len(CORPOS)), ids=lambda i: "-".join(CORPOS[i][:3]))
def test_corpo_igual_ao_aprovado(i, guardado):
    assert corpo(i) == guardado["corpos"][i]


@pytest.mark.parametrize("i", range(len(CLOSES)), ids=lambda i: "-".join(CLOSES[i][:2]))
def test_close_igual_ao_aprovado(i, guardado):
    assert close(i) == guardado["closes"][i]


def test_pecas_iguais_as_aprovadas(guardado):
    assert pecas() == guardado["pecas"]


def test_texto_e_marca_sao_parametros():
    s = estudio_cygana.estudio_cygana("noite", textos=[(0, "OUTRA HISTÓRIA"), (1, "@")], texto="PÃO 2|50")
    linhas = s.grupos["painel"].pecas[0].linhas
    assert linhas.n == 2 and [w for *_, w, _ in linhas.pecas(1)] == ["PÃO", "2", ",", "50"]
    assert marca(*na_tela.faixa_img(0.0, marca=None, linhas=("PÃO QUENTE",))) != marca(*na_tela.faixa_img(0.0))
    assert marca(*avisos.bilhete("p", linhas=("VOLTO", "JÁ"))) != marca(*avisos.bilhete("p"))
    no_olho.bilhete_na_mao("recado", ("OI",))
    com = [gente.desenha("cygana", acessorio=a)["img"] for a in ("recado", "bilhete")]
    assert com[0].shape != com[1].shape or (com[0] != com[1]).any()


def test_vestir_vale_em_qualquer_pessoa_e_a_acao_pode_ser_contrariada():
    d = lambda **k: marca(*(lambda r: (r["img"], r["m"]))(gente.desenha("zelador", "frente", "parado_boia", 0.2, **k)))  # noqa: E731
    assert d() == d(boia=True) != d(boia=False)
    assert d(escuros=0.0) != d() and d(escuros=0.0) != d(escuros=1.0)
    with pytest.raises(ValueError, match="escuros"):
        gente.desenha("zelador", escurus=True)


def test_alvo_do_dedo_e_parametro():
    d = lambda **k: gente.desenha("florista", "lado", "apertar_botao", 1.0, **k)  # noqa: E731
    assert np.array_equal(d()["img"], d(alvo=botao.ALVO)["img"])
    alto, baixo = d(alvo=(0.45, 1.3))["maos"]["dir"], d(alvo=(0.45, 0.8))["maos"]["dir"]
    assert alto[1] < baixo[1]


def test_acessorio_anda_no_tempo():
    k = atuacao_._extra(estudio.Ator("cygana", pes=[None, dict(p=[(0, (0, 0, 0)), (1.0, (10, 4, 0), "linear")])]), 0.5, estudio.Plano("cygana", dur=2.0))
    assert k["pes"][0] is None and tuple(k["pes"][1]["p"]) == pytest.approx((5, 2, 0))
    a = estudio.Ator("cygana", acessorio=["pato", dict(nome="oculos", dy=[(0, 0.0), (1.0, 14.0, "linear")])])
    assert [atuacao_._extra(a, t, estudio.Plano("cygana", dur=2.0))["acessorio"][1]["dy"] for t in (0.0, 0.5, 1.0)] == pytest.approx([0.0, 7.0, 14.0])


def test_a_base_nao_carrega_estas_pecas():
    """Vestir, estampar e pôr no rosto são registros: vazios, o desenho dos outros vídeos é o de sempre."""
    fala = "import estudio,gente_veste as v,efeitos,sys; print(len(v.VESTE),len(v.NO_CLOSE),len(v.ESTAMPA),'pisca' in efeitos.TRANSICOES,'acervo.objetos.volume' in sys.modules)"
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", fala], cwd=BASE, capture_output=True, text=True, encoding="utf8")
    assert r.stdout.split() == ["0", "0", "0", "False", "False"], r.stderr


if __name__ == "__main__":
    if sys.argv[1:] == ["grava"]:
        GUARDADO.write_text(json.dumps(tudo(), ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
        print("gravado", GUARDADO)
