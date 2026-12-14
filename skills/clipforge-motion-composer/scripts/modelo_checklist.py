"""Modelo de carrossel ilustrado (padrão de 14/12/2026): o AtomX «Ninguém acha o cabo?», molde Checklist e sinais.

É o ponto de partida dos carrosséis novos: tem uma ilustração em todo card, as boas práticas do manual da marca
e a trilha do Banco de Músicas com o drop na virada. Copie este arquivo e o `modelo_ilustracoes.py`, troque BRACO,
TITULO, KIT, CARDS, ITENS, os textos e as ilustrações, e siga a ordem (detalhes em references/scripts.md):

    python modelo_ilustracoes.py                  gera as ilustrações e a prancha  -> o Leon aprova
    python trilha_banco.py previas ...            prévias da trilha               -> o Leon escolhe
    python trilha_banco.py cortar ...             trilha escolhida, com o drop na virada
    python modelo_checklist.py                    cria os projetos e tira os quadros (prancha 9:16 e 4:5)
    python modelo_checklist.py render             MP4 9:16, capa e cards 4:5
    python verificar.py "<pasta de entrega>"      conferência final

Manual da AtomX (2027) aplicado: logotipo «toda vermelha · fundo escuro» (a versão preferencial), sobretítulo com
traço e caixa alta espaçada, títulos em Exo 2 SemiBold, pílula de ação vermelha, pílula secundária com contorno
branco a 25 % no número do item, card translúcido na assinatura, fundo com grade e brilho vermelho. O degradê de
título fica de fora (o motor não faz degradê). Leia o manual do braço em `Downloads\\Manual\\` antes de trocar de marca.
Rode com o Python do .venv do ClipForge.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_base as mb  # noqa: E402
from motion_base import SEC_AT, Card, pill, pill_h, pulse, punch, rise, text  # noqa: E402

BRACO, TITULO = "AtomX", "Modelo - Checklist ilustrado"
KIT = mb.BRANDS / "atomx"
T = mb.definir_tema(mb.TEMA_ECOSSISTEMA)                          # paleta do manual, Exo 2 600 (SemiBold) / 400
LOGO_AR, SYMBOL_AR = 230.348 / 164.408, 104.393 / 89.712          # proporção dos viewBox do kit
SOBRE = "5 sinais no rack"
SLOGAN, SITE = "O X da questão", "lotussquad.com/atomx"
TRILHA = Path(os.environ["CARROSSEL_TRILHA"]) if os.environ.get("CARROSSEL_TRILHA") else None


def pasta_scripts() -> Path:
    return mb.pasta_entrega(BRACO, TITULO, criar=False) / "scripts"


def logo_toda_vermelha(destino: Path) -> Path:
    """Versão «toda vermelha · fundo escuro» do logotipo vertical (preferencial no manual da AtomX): o símbolo
    cinza-claro do kit passa para o vermelho #BE1622. Confira no manual do braço qual versão é a preferencial."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text((KIT / "logo-vertical.svg").read_text(encoding="utf-8").replace("#DDDDDD", "#BE1622"),
                       encoding="utf-8")
    return destino


ILUS = ("01-capa", "02-etiqueta", "03-mapa", "04-cores", "05-sobra", "06-deposito", "07-virada", "08-fecho")
ILUS_H = {"01-capa": 240, "08-fecho": 240}                         # altura de desenho a 660 px (os outros, 380)


def midias() -> dict:
    s = pasta_scripts()
    m = {"logo": s / "logo-vertical-red.svg", "simbolo": KIT / "logo-symbol.svg"}
    return m | {f"ilus-{n}": s / "ilustracoes" / f"{n}.png" for n in ILUS}


# Texto contado como no roteiro (com o número do item), quadros e entrada. A virada tem 125 quadros em vez de 120
# para o fecho cair 9 batidas depois do drop a 130 BPM (`trilha_banco.quadros_virada(130)`).
CARDS = [
    Card("Capa", "Ninguém acha o cabo?", 105, "cut"),
    Card("Item 1 · Etiqueta", "1 · Cabo sem etiqueta nas pontas", 105, "slide"),
    Card("Item 2 · Mapa", "2 · Ninguém tem o mapa da rede", 90, "slide"),
    Card("Item 3 · Cores", "3 · Cores de cabo sem regra", 90, "slide"),
    Card("Item 4 · Sobra", "4 · Sobra de cabo enrolada", 90, "slide"),
    Card("Item 5 · Depósito", "5 · O rack virou depósito", 90, "slide"),
    Card("Virada · Caça ao cabo", "Marcou 2 ou mais? Vai virar caça ao cabo.", 125, "cut"),
    Card("Fecho", "Manda para quem cuida do rack", 90, "cut"),
]
MINIMOS = {0: 3.5, 1: 3.5, 6: 4.0, 7: 3.0}

# Posições. A ilustração dos itens fica na zona de conteúdo (ILUS_9X16 / ILUS_4X5): no 9:16, 640 px de largura em
# y 852, para a base caber na área segura também durante a subida de 24 px.
FMT = {
    "9x16": dict(W=1080, H=1920, X=120, TW=840, HEAD=300, TITLE=400, LOGO_Y=288, CAPA_Y=440, CW=660, FOOT=None,
                 CAPA_IMG=1000, CHAT_Y=740, ASSIN_Y=1020, NUM_Y=288, audio=True, safe=mb.ZONAS_9X16, **mb.ILUS_9X16),
    "4x5": dict(W=1080, H=1350, X=80, TW=840, HEAD=110, TITLE=250, LOGO_Y=80, CAPA_Y=300, CW=840, FOOT=1180,
                CAPA_IMG=870, CHAT_Y=570, ASSIN_Y=870, NUM_Y=88, audio=False, safe=mb.ZONAS_4X5, **mb.ILUS_4X5),
}

# Itens: (número, linhas no quadro 0, apoio que sobe no quadro 10 ou None, pílula vermelha?, ilustração).
# Linha que começa com «*» é a palavra-chave em pílula numa linha própria.
ITENS = [
    ("1", ["Cabo sem", "*etiqueta"], "nas pontas", False, "02-etiqueta"),
    ("2", ["Ninguém tem o", "*mapa"], "da rede", True, "03-mapa"),          # re-gancho aos 7 s: destaque em vermelho
    ("3", ["*Cores", "de cabo"], "sem regra", False, "04-cores"),
    ("4", ["*Sobra", "de cabo"], "enrolada", False, "05-sobra"),
    ("5", ["O rack virou", "*depósito"], None, False, "06-deposito"),
]


def ilus(f, a, d, nome, y, start=SEC_AT + mb.STAGGER):
    return mb.ilustracao_camada(f, d, a[f"ilus-{nome}"], y, ILUS_H.get(nome, 380), f"Ilustração {nome}", start)


def rodape(f, a, d):
    """Rodapé do 4:5: ícone isolado (40 px) e o site em 36 px, parado."""
    if not f["FOOT"]:
        return []
    y, sw = f["FOOT"], round(40 * SYMBOL_AR)
    return [mb.image("Símbolo", 0, d, f["X"], y, sw, 40, a["simbolo"]),
            text("Site", 0, d, f["X"] + sw + 16, y - 3, 700, 36, SITE, fill=T.cinza, fontWeight=T.peso_texto)]


def item(f, a, c, numero, linhas, apoio, vermelho, nome_ilus):
    d, X = c.quadros, f["X"]
    L = [mb.background(a, d)] + mb.cabecalho_item(f, d, numero, SOBRE)
    y = f["TITLE"]
    for v in linhas:
        if v.startswith("*"):
            v = v[1:]
            kw = dict(fill=T.acao, color=T.branco) if vermelho else {}
            L.append(pill(f"Pílula: {v}", v, X, y, f["TW"], 96, 0, d, pulse(X, y, SEC_AT), **kw))
            y += pill_h(96) + 10
        else:
            L.append(text(f"Título: {v}", 0, d, X, y, f["TW"], 96, v))
            y += 116
    if apoio:
        L.append(text(f"Apoio: {apoio}", SEC_AT, d, X, y, f["TW"], 96, apoio, keys=rise(X, y)))
    L.append(ilus(f, a, d, nome_ilus, f["IMG_Y"]))
    return mb.cena(c.nome, d, c.transicao, L + rodape(f, a, d))


def build(fmt, a):
    f, X = FMT[fmt], FMT[fmt]["X"]
    cenas = []

    # Capa: logotipo, sobretítulo, gancho inteiro e ilustração no quadro 0; pulso na pílula perto de 1 s.
    c, d = CARDS[0], CARDS[0].quadros
    y = f["CAPA_Y"]
    L = [mb.background(a, d), mb.image("Logo", 0, d, X, f["LOGO_Y"], round(96 * LOGO_AR), 96, a["logo"])]
    L += mb.overline(f, d, SOBRE, y, letter_spacing=8)
    y += 56
    L.append(text("Gancho 1", 0, d, X, y, f["TW"], 120, "Ninguém"))
    y += 146
    L.append(text("Gancho 2", 0, d, X, y, f["TW"], 120, "acha o"))
    y += 146
    L.append(pill("Pílula: cabo?", "cabo?", X, y, f["TW"], 110, 0, d, pulse(X, y, 28)))
    L.append(ilus(f, a, d, "01-capa", f["CAPA_IMG"], start=0))
    cenas.append(mb.cena(c.nome, d, c.transicao, L + rodape(f, a, d)))

    for c, it in zip(CARDS[1:6], ITENS):
        cenas.append(item(f, a, c, *it))

    # Virada: corte seco no drop, tudo no quadro 0 (ilustração inclusive), punch na pílula.
    c, d = CARDS[6], CARDS[6].quadros
    y = f["TITLE"]
    L = [mb.background(a, d), text("Pergunta", 0, d, X, y, f["TW"], 56, "Marcou 2 ou mais?")]   # subtítulo 40–56 px
    y += 84
    L.append(text("Virada 1", 0, d, X, y, f["TW"], 96, "Vai virar"))
    y += 116
    L.append(pill("Pílula: caça ao cabo.", "caça ao cabo.", X, y, f["TW"], 96, 0, d, punch(X, y)))
    L.append(ilus(f, a, d, "07-virada", f["IMG_Y"], start=0))
    cenas.append(mb.cena(c.nome, d, c.transicao, L + rodape(f, a, d)))

    # Fecho: CTA em pílulas de ação vermelhas com pulso, conversa encaminhando e assinatura horizontal.
    c, d = CARDS[7], CARDS[7].quadros
    y = f["TITLE"]
    L = [mb.background(a, d)]
    for v in ("Manda para quem", "cuida do rack"):
        L.append(pill(f"CTA: {v}", v, X, y, f["TW"], 80, 0, d, pulse(X, y, SEC_AT), fill=T.acao, color=T.branco))
        y += pill_h(80) + 10
    L.append(ilus(f, a, d, "08-fecho", f["CHAT_Y"]))
    L += mb.assinatura(f, d, a["logo"], LOGO_AR, f["ASSIN_Y"], SLOGAN, SITE)
    cenas.append(mb.cena(c.nome, d, c.transicao, L))

    return mb.documento(f, cenas, trilha=a.get("trilha") if f["audio"] else None)


if __name__ == "__main__":
    if (sys.argv[1:2] or ["create"])[0] == "create":
        logo_toda_vermelha(pasta_scripts() / "logo-vertical-red.svg")
    sys.exit(mb.executar(braco=BRACO, titulo=TITULO, cards=CARDS, fmt=FMT, build=build, midias=midias(),
                         trilha=TRILHA, minimos=MINIMOS, ignorar=(SOBRE,), cor_brilho=T.brilho))
