"""O vertical (180x320) não muda nem um pixel: registro dos quadros na resolução do desenho, antes de ampliar e codificar (tests/vertical.json).

Cobre o que os outros registros daqui não cobrem: os 35 lugares na câmera própria, legenda, balão, texto, close, cartelas, divisões, cartão final,
transições, efeitos, molduras, movimento de câmera, o demo.py, as folhas, o que vai para o ffmpeg e as imagens do acervo.

Mudou de propósito, com a imagem nova aprovada? Regrave: python pixelstudio/tests/test_vertical.py grava
Para olhar os quadros registrados:                        python pixelstudio/tests/test_vertical.py folha PASTA_FORA_DO_REPOSITORIO
As imagens são calculadas em processos à parte (`calcula`): nada que outro teste registre ou troque em memória entra nelas."""
import hashlib
import importlib
import json
import os
import pkgutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
GUARDADO = Path(__file__).with_name("vertical.json")
PARTES = ("lugares", "filme")      # um processo para cada: rodam ao mesmo tempo
FUNDO = "#2A242D"


def u8(img):
    return np.clip(np.round(np.asarray(img) * 255), 0, 255).astype(np.uint8)      # a mesma conta que render_ faz antes do cache


def marca(*arrays):
    h = hashlib.sha1()
    for a in arrays:
        a = np.asarray(a)
        h.update(repr(a.shape).encode() + a.tobytes())      # o tamanho entra: tela trocada não passa por quadro igual
    return h.hexdigest()[:16]


def limpo(x):
    """Números do numpy e tuplas viram o que o JSON devolve, com 2 casas."""
    if isinstance(x, dict):
        return {str(k): limpo(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [limpo(v) for v in x]
    if isinstance(x, (bool, np.bool_, str, type(None))):
        return bool(x) if isinstance(x, np.bool_) else x
    return round(float(x), 2)


class Registro:
    def __init__(s):
        s.dados, s.imagens = {}, {}

    def nota(s, secao, chave, valor):
        d = s.dados.setdefault(secao, {})
        assert chave not in d, (secao, chave)
        d[chave] = limpo(valor)

    def quadro(s, secao, chave, img):
        a = np.asarray(img)
        a = a if a.dtype == np.uint8 else u8(a)
        s.nota(secao, chave, marca(a))
        s.imagens[f"{secao}/{chave}"] = a.copy()

    def desenho(s, secao, chave, i, m):
        """Desenho com máscara: o que está fora dela não vale."""
        a = np.where(m[..., None], u8(i), 0).astype(np.uint8)
        s.nota(secao, chave, marca(a, m))
        s.imagens[f"{secao}/{chave}"] = a


def abre():
    if str(BASE) not in sys.path:
        sys.path.insert(0, str(BASE))
    import estudio  # noqa: F401  abre motor/, gente/ e comandos/
    import salas
    from acervo import lugares

    for m in pkgutil.iter_modules(lugares.__path__):
        if not m.name.startswith("sala_"):      # as cinco aprovadas entram pelo nome (motor/salas_.py)
            importlib.import_module("acervo.lugares." + m.name)
    return estudio, salas


# lugares --------------------------------------------------------------------------------------------------------------------
def do_acervo(salas):
    return sorted(n for n, f in salas.AMBIENTES.items() if f.__module__.startswith(("acervo.lugares", "salas")))


def calcula_lugares(R):
    _, salas = abre()
    for n in do_acervo(salas):
        S = salas.sala(n)
        desfaz = S._aplica({})
        g = S.geometria(None, True)      # None = a câmera do lugar, como no vídeo
        img = S.compoe(g)
        desfaz()
        R.quadro("lugares", n, img)
        R.nota("lugares_camera", n, S.cam0.tupla())
        # onde cai cada letra e tela da sala: a legenda automática desvia delas, e um erro aqui só apareceria noutro vídeo
        R.nota("lugares_letras", n, marca(np.array([q[-1] for q in g["letras"]] or [[0, 0, 0, 0]], np.int64)))
    # as paredes que motor/salas_.py acrescenta às cinco aprovadas ficam fora da câmera delas: só aparecem com a câmera virada
    viradas = dict(lotus=((55, 1.0), (180, 3.0)), pixel=((-30, -0.8), (180, 3.0)), atomx=((-55, 0.8), (180, 3.0)), shiva=((-40, 1.0), (180, 3.0)), irisac=((110, 2.5), (-40, 0.5)))
    for n, cameras in viradas.items():      # (giro, quanto a câmera avança): ângulos em que o que foi acrescentado aparece
        S = salas.sala(n)
        for giro, z in cameras:
            R.quadro("contraplanos", f"{n} giro {giro}", S.render(cam=S.cam0.mais(giro=giro, z=z), estavel=True))


# o vídeo --------------------------------------------------------------------------------------------------------------------
FALAS = [
    dict(id="f1", quem="pixel", texto="Achei o problema: era só um cabo solto.", dur_s=2.6),
    dict(id="f2", quem="pixel", texto="Quando a chuva aperta e a rede cai, ninguém lembra do backup, mas todo mundo lembra de ligar pra gente na mesma hora.", dur_s=6.0),
    dict(id="f3", quem="lotus", texto="Pronto.", dur_s=0.9),
    dict(id="f4", quem="pixel", texto="Não é ficção, é sexta-feira.", dur_s=2.0),
    dict(id="f5", quem="atomx", texto="E eu já deixei a rede pronta.", dur_s=2.0),
]


def xadrez():
    """Um desenho solto qualquer, com buracos: o que importa é onde e de que tamanho ele cai."""
    y, x = np.mgrid[0:24, 0:18]
    i = np.zeros((24, 18, 3), np.float32) + np.array([0.9, 0.7, 0.2], np.float32)
    i[((x // 3 + y // 3) % 2) == 0] = (0.2, 0.4, 0.8)
    return i, (x - 9) ** 2 + (y - 12) ** 2 < 130


def cenas(estudio):
    """[(nome, Plano, [segundos do plano])]: cada plano junta o máximo de caminhos de desenho num quadro só."""
    from acervo.efeitos.cartelas import celular, papel, recado, tela_cheia
    from acervo.personagens import cygana  # noqa: F401  registra quem não é de gente
    import acervo.efeitos.extras  # noqa: F401  moldura_faixa e os efeitos a mais
    from estudio import Ator, Balao, Close, Efeito, Plano, Sobre, Solto, Texto, cartao_final

    liso = dict(sala=None, cor_fundo=FUNDO, legenda=False)
    C = [
        ("close-frente", Plano("pixel", falas=["f1"], close=Close("pixel", expressao="feliz"), camera=dict(z=1.2), estado={"notebook": dict(tela="erro")}), [1.3]),
        ("close-mao-lustre", Plano("lotus", falas=["f3"], dur=1.5, close=Close("lotus", vista="lado", espelho=True, fundo=2, lustre="inteiro", mao="queixo", x=70), legenda=dict(y=205, x=100, nome="LOTUS")), [0.5]),
        ("close-sem-lustre", Plano("lotus", dur=1, close=Close("zelador", lustre="sem", y=250, x=120, cor=(0.8, 0.7, 1.0), escala=1.3), camera=dict(y=1.7)), [0.5]),
        ("close-deitado", Plano(dur=1, close=[Close("pixel", deitado="dir", x=70, y=90, mao="queixo"), Close("atomx", deitado="esq", x=110, y=235)], **liso), [0.5]),
        ("close-cygana", Plano(dur=1, close=Close("cygana", escala=1.2, y=190, fundo=0), **liso), [0.5]),
        # legenda que desvia: close baixo e texto no alto; a fala longa vira várias telas
        ("legenda-auto", Plano("dentro_do_computador", falas=["f2"], close=Close("pixel", y=232), legenda="auto", textos=Texto("NO ALTO", y=40)), [0.8, 4.5]),
        ("legenda-auto-segue", Plano("pixel", falas=["f4"], atores=Ator("pixel", pos=(0.2, 2.4)), legenda="auto"), [1.0]),
        ("baloes", Plano("pixel", dur=2.5, legenda=False, atores=[Ator("pixel", pos=(-0.7, 3.2)), Ator("atomx", pos=(0.8, 3.8))],
                         baloes=[Balao("Fala aqui comigo", "pixel"), Balao("Será que dá?", (0.8, 1.9, 3.8), tipo="pensa", dy=-45, larg=70), Balao("CORRE!", (175, 300), tipo="grito", dx=-20)],
                         efeitos=Efeito("exclama", "atomx")), [0.04, 1.0]),
        ("textos", Plano(dur=2, textos=[
            Texto("TÍTULO COM ÁÉ", y=30), Texto("etiqueta com placa", y=66, tam="p", fundo="#BE1622"), Texto("sem contorno", y=90, tam="p", contorno=False, cor="#E6A53A"),
            Texto("DUAS|LINHAS JÁ", y=122, negrito=True, fundo="#34426A"), Texto("um texto bem comprido que precisa quebrar em várias linhas", y=175, tam="p", larg=90, entra="corta"),
            Texto("digitando agora mesmo", y=215, tam="p", ini=0.5), Texto("CAI", y=250, ini=0.75, entra="cai"), Texto("corta", y=290, tam="p", entra="corta")], **liso), [0.833]),
        ("cai-livre", Plano(dur=1, close=Close("pixel", y=200), textos=[Texto("CHEGOU", y=92, ini=0.25, entra="cai_livre"), Texto("por baixo", y=215, tam="p", ini=0.25, entra="cai_livre")], **liso), [0.333]),
        ("celular", Plano(dur=3, sobre=Sobre(celular([(0, "ele", "Chegou?"), (0.3, "eu", "Agora mesmo, pode testar aí."), (2.2, "ele", "Foi!")]), (90, 150)), **liso), [0.167, 1.8]),
        ("papel-recado", Plano(dur=3, sobre=[Sobre(papel("ORÇAMENTO", "Cabo novo|- trocar fonte|+ limpar tudo", carimbo="APROVADO"), (90, 130)), Sobre(recado("VOLTO JÁ"), (50, 268))], **liso), [1.5]),
        ("tela-cheia", Plano(dur=1, sobre=[Sobre(tela_cheia("erro"), (90, 90)), Sobre(tela_cheia("grafico", w=120, h=80), (90, 220))], **liso), [0.5]),
        ("divisao-v", Plano(dur=1, falas=["f1"], legenda="auto", divisao="v", quadros=[Plano(close=Close("pixel"), cor_fundo="#463D45", centro=70), Plano(close=Close("atomx"), cor_fundo="#34426A", centro=120)]), [0.083, 0.75]),
        ("divisao-h", Plano(dur=1, legenda=False, divisao="h", quadros=[Plano("pixel", atores=Ator("pixel", pos=(0, 3.0)), centro=190), Plano("atomx", atores=Ator("atomx", pos=(0, 3.4)))]), [0.5]),
        ("divisao-diag", Plano(dur=1, legenda=False, divisao="diag", quadros=[Plano(close=Close(q), cor_fundo=c, centro=x) for q, c, x in (("pixel", "#463D45", 90), ("atomx", "#34426A", 60), ("lotus", "#56111A", 120))]), [0.5]),
        # câmera: mira em quem anda, treme, inclina, gira; desenhos soltos, foco de lanterna, luz apagando, Sobre atrás, moldura e transição
        ("camera", Plano("oficina", dur=2, legenda=False, atores=[Ator("florista", pos=[(0, (-1.0, 3.6)), (1.5, (0.7, 3.2))])],
                         soltos=[Solto(xadrez(), (-0.5, 1.4, 3.0), escala=1.5), Solto(xadrez(), (0.6, 0.2, 2.8), apoiado=True)],
                         camera=dict(x=[(0, -0.4), (-0.01, 0.4)], z=0.3, incl=-6, giro=7, mira="florista", na_tela=(70, 170), treme=3),
                         focos=dict(p=(0, 1.5, 1.0), alvo=(0.4, 0.0, 3.5), forca=0.7), estado={"luz": 0.35}, sobre=Sobre(xadrez(), (30, 60), frente=False),
                         moldura="lembranca", entra=("fusao", 0.5)), [0.083, 1.0]),
        ("moldura-faixa", Plano(dur=1, close=Close("pixel"), moldura="faixa", **liso), [0.5]),
    ]
    for m, k in (("pixel", {}), ("atomx", {}), ("shiva", {}), ("irisac", {}), ("lotus", {}), ("cygana", {}), ("padaria", dict(nome="PADARIA AURORA DO BAIRRO NOVO"))):
        C.append((f"cartao-{m}", cartao_final(m, dur=2.2, linha="Assistência técnica", **k), [0.167] if m == "pixel" else [1.5]))
    return C


def filma(R, estudio, pasta):
    import atuacao_
    import caixas

    v = estudio.Video("pixel", falas=[dict(f) for f in FALAS], nome="registro", pasta=pasta)
    C = cenas(estudio)
    for _, p, _ in C:
        v.plano(p)
    v.monta()
    for nome, p, tempos in C:
        for t in tempos:
            n = int(round((p.ini + t) * estudio.QPS))
            u = n / estudio.QPS - p.ini
            chave = f"{nome} q{int(round(u * estudio.QPS)):02d}"      # quadro contado dentro da cena: mexer numa não renomeia as seguintes
            R.quadro("cenas", chave, v.quadro(n))
            if p.close or p.atores or p.quadros:
                R.nota("caixas", chave, [(a["nome"], f, M) for a, f, M in caixas.na_tela(atuacao_.onde_estao(p, u), p.divisao)])
        if p.trechos and p.legenda is not False:
            R.nota("legenda_linha", nome, v.linha_legenda(p, tempos[0]))
        for x in p.textos:
            if x.entra == "cai_livre":
                R.nota("queda", f"{nome} {x.texto}", v.letreiros.queda(p, x, p.quando(x.ini)))
        if nome == "camera":
            R.nota("camera", nome, v.camera(p, tempos[-1]).tupla())


def demo(R, estudio):
    """O demo.py, um quadro por momento: andar e susto, close com legenda, chicote, legenda baixa, blocos, chuva com van, porta, íris e cartão."""
    import demo as D

    v = D.v.monta()
    P = v.planos
    for t in (1.5, 2.9, P[1].ini + 1.0, P[2].ini, P[2].ini + 1.6, P[3].ini - 0.083, P[3].ini + 1.0, P[3].ini + 3.0, P[4].ini + 0.083, P[4].ini + 1.6):
        n = int(round(t * estudio.QPS))
        R.quadro("demo", f"q{n:03d}", v.quadro(n))


def bases():
    y, x = np.mgrid[0:320, 0:180]
    a = np.stack([x / 179, y / 319, ((x // 10 + y // 10) % 2) * 0.6 + 0.2], -1).astype(np.float32)
    b = np.stack([((x // 15) % 3) / 2, 1 - x / 179, ((y // 20) % 4) / 3], -1).astype(np.float32)
    return a, b


def transicoes(R):
    import efeitos

    a, b = bases()
    cor = efeitos.C("#BE1622")
    for nome in sorted(efeitos.TRANSICOES):
        for u in (0.3, 0.7):
            R.quadro("transicoes", f"{nome} u{u}", efeitos.TRANSICOES[nome](a, b, u, cor, 5))
    R.quadro("transicoes", "empurra esquerda", efeitos.TRANSICOES["empurra"](a, b, 0.4, cor, 5, dir="esquerda"))
    R.quadro("transicoes", "chicote volta", efeitos.TRANSICOES["chicote"](a, b, 0.7, cor, 5, dir=-1))


# efeito -> (em, segundo, argumentos). em: None, nome de ator, ponto do mundo
EFEITOS = dict(
    chuva=(None, 0.5, {}), respingo=(None, 0.5, {}), fumaca=("florista", 1.5, {}), poeira=((0.2, 0, 3.2), 0.3, {}), particulas=(None, 0.5, {}), faisca=("florista", 0.55, {}),
    linhas=(None, 0.5, {}), exclama=("florista", 0.5, {}), brilho=("florista", 0.5, {}), coracao=("florista", 1.2, {}), nota=("florista", 1.2, {}), zzz=("florista", 0.5, {}),
    gota=("florista", 0.5, {}), confete=(None, 0.9, {}), onda=("florista", 0.5, {}), sinal=("florista", 0.5, dict(v=2)),
    feixe=((0.0, 1.25, 3.2), 0.5, dict(para=(60, 250))), clarao=(None, 0.3, {}), escuro=(None, 0.5, {}), tremor=(None, 0.5, {}),
    luz_em=(None, 0.5, dict(quem="florista", borda="#F8CF72")), contra=(None, 0.5, dict(quem="florista")), ofusca=(None, 0.5, dict(quem="florista")),
    facho=(None, 0.5, dict(quem="florista")), raio_ceu=(None, 0.5, dict(v=1.0)), vidro_molhado=(None, 0.5, {}), sombra_de_cima=(None, 0.5, {}),
    claraboia=(None, 0.5, dict(c=(0.3, 3.4), teto=3.2, meia=(0.7, 0.5))), poeira_luz=(None, 0.5, dict(z=(2, 4.5), x=(-1.4, 1.4), n=70)),
    bolha=(None, 0.5, dict(x=(1, -1), z=(4, 4))), onda_ap=(None, 0.5, dict(p=(0, 2.0, 3.4), raio=1.5)), guarda_chuva=(None, 0.5, dict(quem="florista")),
    farelo=((0.0, 1.25, 3.2), 0.6, {}), vento=(None, 0.5, {}), plim=((0.0, 1.25, 3.2), 0.12, {}), sol=(None, 0.5, {}),
    luz_de_lado=(None, 0.5, dict(quem="florista", de=(1, -0.3), borda="#F8CF72")), contraluz=(None, 0.5, dict(quem="florista", larg=2, cor="#A6F0A8")),
)


def efeitos_e_molduras(R, estudio, pasta):
    import caixas
    import efeitos
    from acervo.efeitos import extras, luz_na_pessoa  # noqa: F401  importar registra

    v = estudio.Video("pixel", falas=[], nome="efeitos", pasta=pasta)
    p = estudio.Plano("rua_sol", dur=2, atores=estudio.Ator("florista", pos=(0, 3.4), acao="segurar", objeto="lanterna"), camera=dict(z=1.1, y=1.35, hz=150), legenda=False)
    p.monta({})
    p.i, p.ini = 0, 0.0
    base = v.cena(p, 0.5)
    info = v.info
    info["S"].ativa()
    R.quadro("efeitos", "base", base)
    for nome, (em, t, k) in EFEITOS.items():
        img = efeitos.EFEITOS[nome](base.copy(), t, p.dur, caixas._ponto(p, em, 0.5, info), info, **k)
        R.quadro("efeitos", nome, img)
    for nome in sorted(efeitos.MOLDURAS):
        R.quadro("molduras", nome, efeitos.MOLDURAS[nome](base.copy(), 0.15))


def letreiros(R, estudio):
    """O que os planos não alcançam: as cores de cada canal, a legenda nas beiradas, fundo de close com máscara, balão e logotipo nas quinas."""
    import efeitos
    import fonte

    a, _ = bases()
    img = a.copy()
    linhas, atual = [["Uma", "legenda", "de"], ["duas", "linhas"]], [[False, True, False], [False, False]]
    estilos = [("lotus", None), ("pixel", None), ("atomx", None), ("shiva", None), ("irisac", None), ("cygana", None), ("outro", None), ("outro", dict(cor="#0E7C66"))]
    caixas = []
    for i, (canal, estilo) in enumerate(estilos):
        E = {k: estudio._cor(estudio.estilo_de(canal, estilo)[k]) for k in estudio.NEUTRO}
        x = (79, 20, 170, 90)[i % 4]
        caixas.append(efeitos.legenda(img, linhas, atual, x, 26 + 37 * i, E, "NOME" if i % 3 == 0 else None))
    R.quadro("letreiros", "legenda dos canais", img)
    R.nota("letreiros", "caixas da legenda", caixas)
    img = a.copy()
    y, x = np.mgrid[0:320, 0:180]
    img[190:] = efeitos.simplifica(a, 1, inteiro=x < 60)[190:]
    img[255:] = efeitos.simplifica(a, 2)[255:]
    for pt, tipo in (((4, 40), "fala"), ((178, 60), "pensa"), ((90, 318), "grito")):
        efeitos.balao(img, "nas quinas", pt, 1.0, tipo=tipo)
    efeitos.texto(img, "cai de cima", 90, 130, t=0.06, entra="cai")
    efeitos.texto(img, "de baixo", 90, 170, t=0.06, entra="cai_livre", queda=-30)
    R.quadro("letreiros", "balão, queda e fundo de close", img)
    img = np.zeros((320, 180, 3), np.float32) + 0.1
    y0 = 4
    for marca_, k in (("pixel", {}), ("lotus", {}), ("outro", dict(nome="UM NOME DE CANAL BEM GRANDE QUE QUEBRA"))):
        i, m = efeitos.logotipo(marca_, "#F6F1E4", 0.2 if marca_ == "lotus" else 9.0, **k)
        efeitos.cola(img, i, m, (180 - m.shape[1]) // 2, y0)
        y0 += m.shape[0] + 8
    w = fonte.escreve("@", "g", True)
    efeitos.cola(img, efeitos.CREME, w, 172, 314)
    R.quadro("letreiros", "logotipos", img)
    R.nota("letreiros", "janelas", [efeitos.janelas(n, tipo, c) for n, tipo, c in ((2, "v", (10, 170)), (3, "h", (90, 40, 300)), (3, "diag", (0, 90, 180)))])


def na_tela_no_lugar(R, estudio):
    """test_nao_pisca guarda estes desenhos soltos; aqui, onde o Sobre de cada um os põe na tela."""
    from acervo.efeitos import pisca
    from acervo.objetos import na_tela
    from letreiro_ import Letreiros

    letreiros = Letreiros({})
    p = estudio.Plano(dur=3)
    a, _ = bases()
    for nome, o, t in (("aviao alto", na_tela.aviao_alto(), 1.6), ("aviao", na_tela.aviao(), 1.4), ("chamada", na_tela.chamada("ANA"), 0.5), ("palpebras", pisca.palpebras(lambda t: 0.45), 0.0)):
        img = a.copy()
        letreiros.sobre(img, o, p, t)
        R.quadro("na_tela", nome, img)


def saidas(R, estudio, pasta):
    """O que sai de render_: folha, quadros para aprovar, numeração da prévia e os bytes e argumentos que vão para o ffmpeg."""
    import render_

    v = estudio.Video("pixel", falas=[dict(FALAS[4])], nome="saidas", pasta=pasta)
    v.plano(dur=0.5, legenda=False, cor_fundo=FUNDO, textos=estudio.Texto("UM"))
    v.plano(falas=["f5"], close=estudio.Close("atomx"), cor_fundo="#34426A")
    v.plano(dur=0.5, legenda=False, cor_fundo="#56111A", textos=estudio.Texto("TRÊS"))
    v.monta()
    D = {}

    def desenhos(v_, ns, procs=2, mudo=False):
        for n in ns:
            if n not in D:
                D[n] = u8(v_.quadro(n))
        return {n: str(n) for n in ns}      # nome de arquivo, como o cache: limpa() olha o nome

    escrito, chamadas = [], []

    class Cano:
        def __init__(s, argv, **k):
            s.bytes, s.argv = [], argv
            chamadas.append(s)
            Path(argv[-1]).write_bytes(b"x")
            s.stdin = SimpleNamespace(write=s.bytes.append, close=lambda: None)

        def wait(s):
            return 0

    render_.desenhos, render_.le, render_.write = desenhos, lambda a: D[int(a)], lambda nome, img, up=1: escrito.append(u8(img) if img.dtype != np.uint8 else img)
    render_.subprocess = SimpleNamespace(Popen=Cano, PIPE=subprocess.PIPE)
    render_.folha(v, saida=os.path.join(pasta, "folha.png"), n=6)
    R.quadro("saidas", "folha", escrito.pop())
    render_.quadros(v, saida=os.path.join(pasta, "quadros.png"))
    R.quadro("saidas", "quadros para aprovar", escrito.pop())
    R.nota("saidas", "instante de cada plano", [render_.instante(v, p) for p in v.planos])
    som = os.path.join(pasta, "voz.wav")
    Path(som).write_bytes(b"x")
    for nome, k in (("final x6", dict(escala=6)), ("previa x4", dict(escala=4, numeros=True, som=som, mega=8.0, t0=0.25, t1=1.0))):
        render_.mp4(v, os.path.join(pasta, f"{nome}.mp4"), trancar=False, **k)
        c = chamadas.pop()
        R.nota("saidas", f"{nome} ffmpeg", [a.replace(pasta, "PASTA").replace("\\", "/") for a in c.argv])
        R.nota("saidas", f"{nome} quadros", [len(c.bytes), len(c.bytes[0]), marca(np.frombuffer(b"".join(c.bytes), np.uint8))])
    R.quadro("saidas", "numero da previa", render_._carimba(D[3], "p1  0.3s"))


def imagens_do_acervo(R, estudio):
    """comandos/imagens.py, um item de cada tipo e cada jeito de mostrar efeito (recorte de perto, comparado, transição, moldura, cartela)."""
    import imagens
    import io_

    T = {imagens.nome(d): d for d in imagens.C.itens()}
    guardado = []
    io_.write = lambda nome, img, up=1: guardado.append((u8(img), up))
    R.nota("imagens", "celas e zoom", [imagens.CELAS, imagens.ZOOM, imagens.VERSAO])
    for item in ("personagem/lotus", "lugar/galpao_patio", "acao/acenar", "objeto/mesa_redonda", "efeito/gota", "efeito/raio_ceu", "efeito/transicao_iris", "efeito/moldura_cinema", "efeito/cartela_recado", "efeito/tremor", "objeto/exterior", "objeto/mao_caneta"):
        imagens._uma(T[item], "PASTA")
        img, up = guardado.pop()
        R.quadro("imagens", item, img)
        R.nota("imagens", f"{item} ampliado", up)


def medidas(R, estudio):
    import motor
    import render_

    S = motor.Sala()
    R.nota("medidas", "tela do motor", [motor.W, motor.H, motor.ZOOM])
    R.nota("medidas", "tela do render", [render_.W, render_.H, render_.QPS, estudio.FPS])
    R.nota("medidas", "camera padrão", motor.Camera().tupla())
    R.nota("medidas", "camera da sala padrão", [*S.cam0.tupla(), S.olho])
    R.nota("medidas", "grão da sala", marca(np.round(S.ruido, 6)))


def calcula_filme(R):
    estudio, _ = abre()
    with tempfile.TemporaryDirectory() as pasta:
        medidas(R, estudio)
        demo(R, estudio)
        filma(R, estudio, pasta)
        transicoes(R)
        efeitos_e_molduras(R, estudio, pasta)
        letreiros(R, estudio)
        na_tela_no_lugar(R, estudio)
        saidas(R, estudio, pasta)
        imagens_do_acervo(R, estudio)      # por último: monta salas com a paleta trocada


def calcula(parte):
    R = Registro()
    {"lugares": calcula_lugares, "filme": calcula_filme}[parte](R)
    return R


def processos():
    """As duas partes, cada uma num processo novo e ao mesmo tempo; devolve as seções juntas."""
    with tempfile.TemporaryDirectory() as d:
        P, dados = [], {}
        try:
            for x in PARTES:
                with open(os.path.join(d, x + ".erro"), "wb") as erro:      # arquivo, e não PIPE: ninguém trava esperando ser lido
                    P.append((x, subprocess.Popen([sys.executable, "-X", "utf8", __file__, "calcula", x, os.path.join(d, x + ".json")], stdout=subprocess.DEVNULL, stderr=erro)))
            for x, p in P:
                assert p.wait(timeout=240) == 0, (Path(d) / (x + ".erro")).read_text(encoding="utf8", errors="replace")[-4000:]
                dados.update(json.loads((Path(d) / (x + ".json")).read_text(encoding="utf8")))
        finally:
            for _, p in P:
                if p.poll() is None:
                    p.kill()
                    p.wait()
        return dados


# os testes ------------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def agora():
    return processos()


@pytest.fixture(scope="module")
def guardado():
    return json.loads(GUARDADO.read_text(encoding="utf8"))


def diferencas(secao, antes, agora):
    a, b = antes.get(secao, {}), agora.get(secao, {})
    return [f"  {secao}: {k!r}: era {a.get(k, 'nada')}, saiu {b.get(k, 'nada')}" for k in sorted({*a, *b}) if a.get(k) != b.get(k)]


SECOES = (
    "medidas", "lugares", "lugares_camera", "lugares_letras", "contraplanos", "demo", "cenas", "caixas", "legenda_linha", "queda", "camera",
    "transicoes", "efeitos", "molduras", "letreiros", "na_tela", "saidas", "imagens",
)


@pytest.mark.parametrize("secao", SECOES)
def test_o_vertical_nao_mudou(secao, agora, guardado):
    fora = diferencas(secao, guardado, agora)
    if secao.startswith("lugares"):      # lugar novo no acervo não é mudança no vertical; os registrados é que não podem mudar nem sumir
        fora = [f for f in fora if "era nada" not in f]
    assert not fora, f"{len(fora)} mudança(s) no vertical (cena ou lugar, quadro). Para olhar: python pixelstudio/tests/test_vertical.py folha PASTA\n" + "\n".join(fora)


def test_o_registro_tem_os_35_lugares_e_todo_efeito(guardado, agora):
    assert len(guardado["lugares"]) == 35 and set(guardado) == set(SECOES)
    estragado = [n for n in guardado["efeitos"] if n != "base" and guardado["efeitos"][n] == guardado["efeitos"]["base"]]
    assert not estragado, f"efeito que não mudou a cena: nada dele está registrado ({estragado})"
    assert set(agora["efeitos"]) == set(guardado["efeitos"])


def test_ampliacao_de_6_vezes_e_por_pixel_inteiro(agora):
    """Com o filtro que o final manda ao ffmpeg, cada pixel vira um bloco de 6x6 em rgb, sem vizinho misturado."""
    argv = agora["saidas"]["final x6 ffmpeg"]
    filtro = argv[argv.index("-vf") + 1]
    a = u8(bases()[0])
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "180x320", "-i", "-", "-vf", filtro, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], input=a.tobytes(), capture_output=True, check=True, timeout=30)
    assert np.array_equal(np.frombuffer(r.stdout, np.uint8).reshape(1920, 1080, 3), a.repeat(6, 0).repeat(6, 1))


# gravar e olhar -------------------------------------------------------------------------------------------------------------
def folhas(pasta):
    """Folhas com todo quadro registrado, na resolução do desenho, com o nome em cima."""
    abre()
    import fonte
    from io_ import write      # antes de calcular: o cálculo troca io_.write por um que só guarda

    R = Registro()
    for x in PARTES:      # os dois cálculos no mesmo processo servem só para olhar; o registro sai de `processos`
        R.imagens.update(calcula(x).imagens)

    def rotulo(nome, larg):
        f = np.zeros((14, larg, 3), np.uint8) + 25
        m = fonte.escreve(nome)[:, : larg - 4]
        f[1 : 1 + m.shape[0], 2 : 2 + m.shape[1]][m] = (255, 217, 102)
        return f

    def cela(nome, a):
        if a.shape[1] > 360:
            return None
        if a.shape[0] > 320 or a.shape[1] > 180:
            a = a[:: max(1, -(-a.shape[0] // 320), -(-a.shape[1] // 180)), :: max(1, -(-a.shape[0] // 320), -(-a.shape[1] // 180))]
        c = np.zeros((320, 180, 3), np.uint8) + 60
        c[: a.shape[0], : a.shape[1]] = a
        return np.pad(np.concatenate([rotulo(nome.split("/", 1)[1].replace("_", " "), 180), c]), ((3, 3), (3, 3), (0, 0)), constant_values=110)

    os.makedirs(pasta, exist_ok=True)
    grupos = dict(lugares=("lugares", "contraplanos"), cenas=("demo", "cenas"), telas=("transicoes", "efeitos", "molduras", "letreiros", "na_tela", "imagens"))
    for nome, secoes in grupos.items():
        L = [c for k, a in R.imagens.items() if k.split("/")[0] in secoes for c in [cela(k, a)] if c is not None]
        por, cols = 24, 8
        for f in range(0, len(L), por):
            F = L[f : f + por]
            F += [np.zeros_like(F[0])] * (-len(F) % cols)
            write(os.path.join(pasta, f"vertical-{nome}-{f // por + 1}.png"), np.concatenate([np.concatenate(F[i : i + cols], 1) for i in range(0, len(F), cols)], 0))
    for k, a in R.imagens.items():
        if k.startswith("saidas/"):
            write(os.path.join(pasta, "vertical-" + k.replace("/", "-").replace(" ", "-") + ".png"), a)
    print(len(R.imagens), "quadros em", pasta)


if __name__ == "__main__":
    if sys.argv[1:2] == ["calcula"]:
        Path(sys.argv[3]).write_text(json.dumps(calcula(sys.argv[2]).dados, ensure_ascii=False), encoding="utf8")
    elif sys.argv[1:] == ["grava"]:
        dados = processos()
        GUARDADO.write_text(json.dumps({s: dados[s] for s in SECOES}, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
        print("gravado", GUARDADO, sum(map(len, dados.values())), "entradas")
    elif sys.argv[1:2] == ["folha"] and len(sys.argv) == 3:
        folhas(os.path.abspath(sys.argv[2]))
    else:
        print(__doc__)
