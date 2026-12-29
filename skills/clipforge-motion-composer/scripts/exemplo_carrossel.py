"""Modelo de carrossel em motion: o «Dicionário do técnico» da Shiva Labs (10/12/2026) reduzido a 5 cards.

Copie este arquivo, troque BRACO, TITULO, CARDS, os textos de build() e a trilha, e rode:

    python exemplo_carrossel.py                 cria os projetos (9:16 com trilha e feed 4:5 mudo) e tira os quadros
    python exemplo_carrossel.py revise [tag]    nova revisão e quadros
    python exemplo_carrossel.py render          renderiza e baixa MP4, capa e cards
    python verificar.py "<pasta de entrega>"    conferência final

A pasta de entrega sai de `motion_base.pasta_entrega(BRACO, TITULO)`:
`Clips\\Prontos\\Shiva\\Shiva Labs - <TITULO> (carrossel motion)` (ou sob `CLIPFORGE_CLIPS`).
A trilha vem de `CARROSSEL_TRILHA` ou de TRILHA; gere-a com os cortes que `leitura()` imprime
(`python -m audio clima --mood punchy --duration 19 --drop-at 11.5 --cuts 11.5,16 --hit-at 16 --register`).
Rode com o Python do .venv do ClipForge.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_base as mb  # noqa: E402
from motion_base import SEC_AT, STAGGER, Card, pill, pill_h, pulse, punch, rise, text  # noqa: E402

BRACO, TITULO = "Shiva Labs", "Exemplo do módulo - Dicionário do técnico"
KIT = mb.BRANDS / "shiva-labs"
MIDIAS = {"logo": KIT / "logo-vertical-red.svg", "simbolo": KIT / "logo-symbol.svg"}
LOGO_AR, SYMBOL_AR = 232.083 / 158.485, 37.839 / 83.656        # proporção dos viewBox
TRILHA = Path(os.environ["CARROSSEL_TRILHA"]) if os.environ.get("CARROSSEL_TRILHA") else None
T = mb.definir_tema(mb.TEMA_ECOSSISTEMA)                       # paleta do ecossistema, Exo 2 600/400
SOBRE = "DICIONÁRIO DO TÉCNICO"

# Texto contado de cada card (sem aspas, sem sobretítulo e sem o rótulo «Tradução:»), quadros e entrada.
CARDS = [
    Card("Capa", "Dicionário do técnico", 105, "cut"),
    Card("Verbete · Oxidou", "«Oxidou» caiu café aí, né?", 120, "slide"),
    Card("Verbete · Gambiarra", "«Gambiarra» o que a gente desfaz primeiro.", 120, "slide"),
    Card("Virada · Sobrou parafuso", "«Sobrou parafuso» no seu, nunca. Os do Bidu somem.", 135, "cut"),
    Card("Fecho", "Que verbete faltou? Comenta.", 90, "cut"),
]
MINIMOS = {0: 3.5, 3: 4.0, 4: 3.0}          # capa, piso da virada e fecho fixos

# Posições por formato (seção «Grade e áreas seguras» do padrão).
FMT = {
    "9x16": dict(W=1080, H=1920, X=120, TW=840, HEAD=300, TITLE=400, CARD_Y=760, CW=660,
                 LOGO_Y=288, CAPA_Y=440, FECHO_LOGO=860, FOOT=None, audio=True, safe=mb.ZONAS_9X16),
    "4x5": dict(W=1080, H=1350, X=80, TW=840, HEAD=110, TITLE=250, CARD_Y=600, CW=840,
                LOGO_Y=80, CAPA_Y=300, FECHO_LOGO=800, FOOT=1180, audio=False, safe=mb.ZONAS_4X5),
}


def logo(f, a, d, y, h):
    return mb.image("Logo", 0, d, f["X"], y, round(h * LOGO_AR), h, a["logo"])


def rodape(f, a, d):
    """Rodapé do 4:5: tridente de 40 px e site em 36 px, parado."""
    if not f["FOOT"]:
        return []
    y, sw = f["FOOT"], round(40 * SYMBOL_AR)
    return [mb.image("Tridente", 0, d, f["X"], y, sw, 40, a["simbolo"]),
            text("Site", 0, d, f["X"] + sw + 16, y - 3, 700, 36, "lotussquad.com/shiva-labs", fill=T.cinza,
                 fontWeight=T.peso_texto)]


def termo(f, d, itens, punch_pill=False, fill=None, color=None):
    """Termo do verbete no quadro 0: texto em 96 px e a palavra em pílula de 96 px numa linha própria."""
    L, y, X = [], f["TITLE"], f["X"]
    for kind, value in itens:
        if kind == "t":
            L.append(text(f"Termo: {value}", 0, d, X, y, f["TW"], 96, value))
            y += 116
        else:
            keys = punch(X, y) if punch_pill else pulse(X, y, SEC_AT)
            L.append(pill(f"Pílula: {value}", value, X, y, f["TW"], 96, 0, d, keys, fill=fill, color=color))
            y += pill_h(96) + 10
    return L


def build(fmt, a):
    f, X = FMT[fmt], FMT[fmt]["X"]
    cenas = []

    # Capa: sobretítulo, gancho inteiro e logotipo no quadro 0; pulso na pílula perto de 1 s.
    c = CARDS[0]
    y = f["CAPA_Y"]
    L = [mb.background(a, c.quadros), logo(f, a, c.quadros, f["LOGO_Y"], 96)]
    L += mb.overline(f, c.quadros, "O Bidu traduz", y)
    y += 56
    L.append(text("Gancho 1", 0, c.quadros, X, y, f["TW"], 120, "Dicionário"))
    y += 146
    L.append(text("Gancho 2", 0, c.quadros, X, y, f["TW"], 120, "do"))
    y += 146
    L.append(pill("Pílula: técnico", "técnico", X, y, f["TW"], 110, 0, c.quadros, pulse(X, y, 28)))
    cenas.append(mb.cena(c.nome, c.quadros, c.transicao, L + rodape(f, a, c.quadros)))

    # Verbetes: termo no quadro 0, card de tradução sobe no quadro 10.
    for c, (itens, trad) in zip(CARDS[1:3], [([("p", "«Oxidou»")], "caiu café aí, né?"),
                                           ([("p", "«Gambiarra»")], "o que a gente\ndesfaz primeiro.")]):
        L = [mb.background(a, c.quadros)] + mb.overline(f, c.quadros, SOBRE)
        L += termo(f, c.quadros, itens) + mb.translation_card(f, c.quadros, trad) + rodape(f, a, c.quadros)
        cenas.append(mb.cena(c.nome, c.quadros, c.transicao, L))

    # Virada: corte seco na batida, tudo no quadro 0, punch na pílula «somem.».
    c = CARDS[3]
    L = [mb.background(a, c.quadros)] + mb.overline(f, c.quadros, SOBRE)
    L += termo(f, c.quadros, [("t", "«Sobrou"), ("t", "parafuso»")])
    L += mb.translation_card(f, c.quadros, "no seu, nunca.\nOs do Bidu", keyword="somem.", start=0, punch_kw=True)
    cenas.append(mb.cena(c.nome, c.quadros, c.transicao, L + rodape(f, a, c.quadros)))

    # Fecho: CTA com pílula de ação vermelha, logotipo que assina, slogan e site.
    c, d = CARDS[4], CARDS[4].quadros
    y = f["TITLE"]
    L = [mb.background(a, d), text("CTA 1", 0, d, X, y, f["TW"], 96, "Que verbete")]
    y += 116
    L.append(pill("Pílula: faltou?", "faltou?", X, y, f["TW"], 72, 0, d, pulse(X, y, SEC_AT), fill=T.acao, color=T.branco))
    y += pill_h(72) + 10
    L.append(text("CTA 2", 0, d, X, y, f["TW"], 96, "Comenta."))
    ly, lh = f["FECHO_LOGO"], 160
    L.append(logo(f, a, d, ly, lh))
    L.append(text("Slogan", SEC_AT, d, X, ly + lh + 28, f["CW"], 36, "Cuidado dos deuses", fill=T.texto,
                  fontWeight=T.peso_texto, keys=rise(X, ly + lh + 28)))
    L.append(text("Site", SEC_AT + STAGGER, d, X, ly + lh + 78, f["CW"], 36, "lotussquad.com/shiva-labs",
                  fill=T.cinza, fontWeight=T.peso_texto, keys=rise(X, ly + lh + 78)))
    cenas.append(mb.cena(c.nome, d, c.transicao, L))

    return mb.documento(f, cenas, trilha=a.get("trilha") if f["audio"] else None)


if __name__ == "__main__":
    sys.exit(mb.executar(braco=BRACO, titulo=TITULO, cards=CARDS, fmt=FMT, build=build, midias=MIDIAS,
                         trilha=TRILHA, minimos=MINIMOS, ignorar=(SOBRE, "Tradução:"), cor_brilho=T.brilho))
