"""Ilustrações do modelo de carrossel ilustrado (AtomX «Ninguém acha o cabo?», 14/12/2026), aprovadas pelo Leon.

Uma função por card, cada uma devolve (svg, largura, altura) com 660 px de largura: 240 px na capa e no fecho,
380 px nos itens e na virada. As primitivas (trilhos, patch panel, cabos, etiquetas, checklist, cronômetro,
conversa, espaguete, lupa, anotação) estão em `ilustracao.py`. Troque os desenhos pelo assunto do carrossel novo,
mantendo uma ilustração por card e a paleta do manual.

    python modelo_ilustracoes.py      gera scripts\\ilustracoes\\*.png na pasta de entrega e a prancha em trabalho\\
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ilustracao import (G1, G2, G3, G4, PRETO, ROSA, VERM, anotacao, cabo, check, conversa, cronometro,  # noqa: E402
                        espaguete, etiqueta_q, lupa, patch_panel, t, trilhos)
import ilustracao as il  # noqa: E402


# ---------------------------------------------------------------- 1 · capa: espaguete e lupa
def capa():
    return espaguete() + lupa(470, 112), 660, 240


# ---------------------------------------------------------------- 2 · sem etiqueta
def etiqueta():
    w, h = 660, 380
    r = random.Random(3)
    s = trilhos(h)
    pp, portas = patch_panel()
    s += pp
    tons = [G3, "#9a9a9a", G3, "#8c8c8c", G3, "#a4a4a4", G3, "#959595", G3, "#9f9f9f", G3, "#8f8f8f"]
    destinos = sorted(r.uniform(70, 590) for _ in portas)
    r.shuffle(destinos)
    for (x, y), c, xd in zip(portas, tons, destinos):
        s += cabo(x, y, xd, h + 20, c, rnd=r)
    s += etiqueta_q(150, 232, -12) + etiqueta_q(330, 262, 8) + etiqueta_q(505, 222, -6)
    s += anotacao(330, 318, "porta 7 vai para onde?", 268)
    return s, w, h


# ---------------------------------------------------------------- 3 · sem mapa
def mapa():
    w, h = 660, 380
    s = f'<rect x="32" y="40" width="300" height="300" rx="14" fill="#141414" stroke="#333" stroke-width="2"/>'
    s += f'<rect x="32" y="40" width="300" height="52" rx="14" fill="#1e1e1e"/><rect x="32" y="78" width="300" height="14" fill="#1e1e1e"/>'
    s += t(52, 73, 17, "mapa_rede_FINAL(2).xlsx", G4, 600)
    for i in range(7):
        y = 108 + i * 28
        s += f'<line x1="44" y1="{y}" x2="320" y2="{y}" stroke="#2a2a2a" stroke-width="2"/>'
    for x in (110, 190, 260):
        s += f'<line x1="{x}" y1="100" x2="{x}" y2="296" stroke="#2a2a2a" stroke-width="2"/>'
    for (x, y, ww) in [(52, 114, 48), (120, 114, 56), (52, 142, 40), (200, 142, 44), (52, 170, 50)]:
        s += f'<rect x="{x}" y="{y}" width="{ww}" height="12" rx="3" fill="{G2}"/>'
    s += t(52, 322, 18, "editado em 2019", ROSA, 600)
    s += (f'<g transform="translate(196,232) rotate(-12)"><rect x="-86" y="-23" width="172" height="46" rx="8" fill="rgba(10,10,10,.6)" '
          f'stroke="{ROSA}" stroke-width="3"/>' + t(0, 8, 20, "DESATUALIZADO", ROSA, 700, "middle", 'letter-spacing="1"') + "</g>")
    # planta com cabos que somem
    s += f'<rect x="362" y="40" width="266" height="300" rx="6" fill="none" stroke="{G2}" stroke-width="4"/>'
    s += f'<line x1="362" y1="170" x2="520" y2="170" stroke="{G2}" stroke-width="4"/><line x1="520" y1="40" x2="520" y2="230" stroke="{G2}" stroke-width="4"/>'
    s += f'<line x1="450" y1="170" x2="450" y2="340" stroke="{G2}" stroke-width="4"/>'
    s += t(380, 68, 15, "SALA 1", G3, 600) + t(536, 68, 15, "SALA 2", G3, 600) + t(380, 198, 15, "SALA 3", G3, 600)
    s += t(466, 326, 15, "SALA 4", G3, 600)
    s += f'<rect x="548" y="270" width="56" height="44" rx="4" fill="{G1}" stroke="{G3}" stroke-width="2"/>' + t(576, 298, 13, "RACK", G4, 700, "middle")
    for (x1, y1) in [(410, 120), (570, 130), (400, 260), (490, 250)]:
        s += f'<path d="M548,292 Q{(548 + x1) / 2:.0f},{y1 + 40} {x1},{y1}" fill="none" stroke="{G3}" stroke-width="3" stroke-dasharray="8 7"/>'
        s += f'<circle cx="{x1}" cy="{y1}" r="15" fill="{PRETO}" stroke="{ROSA}" stroke-width="3"/>' + t(x1, y1 + 8, 20, "?", ROSA, 800, "middle")
    return s, w, h


# ---------------------------------------------------------------- 4 · cores sem regra
def cores():
    w, h = 660, 380
    r = random.Random(11)
    s = trilhos(h)
    pp, portas = patch_panel(etiquetas=False)
    s += pp
    paleta = ["#3B82F6", "#EAB308", "#22C55E", VERM, G4, "#8B5CF6", "#3B82F6", ROSA, "#22C55E", G3, "#EAB308", "#8B5CF6"]
    for (x, y), c in zip(portas, paleta):
        s += cabo(x, y, r.uniform(60, 400), h + 20, c, rnd=r)
    s += f'<rect x="432" y="150" width="190" height="200" rx="14" fill="rgba(10,10,10,.88)" stroke="#333" stroke-width="2"/>'
    s += t(452, 184, 15, "LEGENDA", G3, 700, extra='letter-spacing="3"')
    for i, c in enumerate(["#3B82F6", "#EAB308", "#22C55E", "#8B5CF6"]):
        y = 214 + i * 36
        s += f'<rect x="454" y="{y - 16}" width="34" height="18" rx="9" fill="{c}"/>' + t(500, y, 22, "= ?", ROSA, 700)
    return s, w, h


# ---------------------------------------------------------------- 5 · sobra enrolada
def sobra():
    w, h = 660, 380
    s = trilhos(h)
    s += f'<rect x="54" y="36" width="552" height="58" rx="8" fill="#161616" stroke="#333" stroke-width="2"/>'
    for i in range(16):
        x = 80 + i * 32
        s += f'<rect x="{x}" y="54" width="22" height="20" rx="2" fill="{PRETO}" stroke="{G2}" stroke-width="2"/>'
        s += f'<circle cx="{x + 11}" cy="84" r="3" fill="{ROSA if i % 3 else VERM}"/>'
    for i, x in enumerate((140, 200, 260, 330)):
        s += f'<path d="M{x},74 C{x},150 {300 + i * 10},140 {300 + i * 12},180" fill="none" stroke="{G3}" stroke-width="7" stroke-linecap="round"/>'
    for i in range(6):
        s += (f'<ellipse cx="{300 + i * 7}" cy="{258 + i * 4}" rx="{150 - i * 6}" ry="{70 - i * 3}" fill="none" '
              f'stroke="{G3 if i % 2 else "#8c8c8c"}" stroke-width="7"/>')
    s += f'<rect x="146" y="238" width="16" height="56" rx="4" fill="{G4}"/>'
    for i in range(4):
        s += f'<ellipse cx="{520 + i * 5}" cy="{300 + i * 3}" rx="{58 - i * 4}" ry="{32 - i * 2}" fill="none" stroke="{G2}" stroke-width="6"/>'
    s += f'<path d="M560,74 C570,160 540,230 525,268" fill="none" stroke="{G2}" stroke-width="6" stroke-linecap="round"/>'
    s += anotacao(166, 322, "15 m de sobra", 212)
    return s, w, h


# ---------------------------------------------------------------- 6 · rack virou depósito
def deposito():
    w, h = 660, 380
    s = f'<rect x="150" y="20" width="360" height="342" rx="8" fill="#111" stroke="{G2}" stroke-width="4"/>'
    for y in (128, 248):
        s += f'<rect x="156" y="{y}" width="348" height="8" fill="{G2}"/>'
    # roteador velho
    s += f'<line x1="190" y1="96" x2="176" y2="44" stroke="{G3}" stroke-width="6" stroke-linecap="round"/>'
    s += f'<line x1="300" y1="96" x2="318" y2="46" stroke="{G3}" stroke-width="6" stroke-linecap="round"/>'
    s += f'<rect x="172" y="92" width="150" height="36" rx="8" fill="{G1}" stroke="#3a3a3a" stroke-width="2"/>'
    for i in range(5):
        s += f'<circle cx="{192 + i * 16}" cy="110" r="4" fill="{VERM if i in (1, 3) else G2}"/>'
    # fonte solta
    s += f'<rect x="352" y="96" width="78" height="32" rx="6" fill="#333" stroke="#444" stroke-width="2"/>'
    s += f'<path d="M430,112 C470,100 470,150 440,160 C410,170 420,200 470,206" fill="none" stroke="{G2}" stroke-width="5"/>'
    # caixa NÃO MEXER e caixinha
    s += f'<rect x="174" y="152" width="190" height="96" rx="4" fill="#2c2c2c" stroke="#4a4a4a" stroke-width="2"/>'
    s += f'<rect x="174" y="188" width="190" height="10" fill="#3a3a3a"/><line x1="269" y1="152" x2="269" y2="248" stroke="#3a3a3a" stroke-width="8"/>'
    s += f'<rect x="196" y="206" width="146" height="32" rx="4" fill="{G4}"/>' + t(269, 229, 18, "NÃO MEXER", VERM, 800, "middle")
    s += f'<rect x="384" y="190" width="104" height="58" rx="4" fill="#262626" stroke="#444" stroke-width="2"/>'
    s += f'<rect x="392" y="172" width="88" height="18" rx="3" fill="#202020" stroke="#444" stroke-width="2"/>'
    # embaixo: switch escondido e cabos soltos
    s += f'<rect x="172" y="292" width="316" height="40" rx="6" fill="#161616" stroke="#333" stroke-width="2"/>'
    for i in range(10):
        s += f'<rect x="{190 + i * 28}" y="304" width="18" height="16" rx="2" fill="{PRETO}" stroke="{G2}" stroke-width="2"/>'
    s += f'<path d="M180,280 C240,250 300,300 360,268 C410,244 450,300 500,270" fill="none" stroke="{G3}" stroke-width="6"/>'
    s += f'<rect x="300" y="262" width="56" height="44" rx="6" fill="#3a3a3a" stroke="#555" stroke-width="2"/>'
    s += f'<path d="M356,272 C376,272 376,296 356,296" fill="none" stroke="#555" stroke-width="5"/>'
    # rótulos
    for (x, y, lx, ly, txt, anc) in [(176, 60, 40, 46, "roteador", "start"), (430, 108, 528, 90, "fonte solta", "start"),
                                     (364, 160, 528, 172, "caixa de quê?", "start"), (330, 266, 528, 286, "caneca", "start")]:
        s += f'<line x1="{x}" y1="{y}" x2="{lx + (0 if anc == "start" and lx > 300 else 90)}" y2="{ly - 6}" stroke="{ROSA}" stroke-width="2"/>'
        s += t(lx, ly, 18, txt, ROSA, 600)
    return s, w, h


# ---------------------------------------------------------------- 7 · virada: checklist e cronômetro
def virada():
    itens = ["Cabo sem etiqueta", "Sem mapa da rede", "Cores sem regra", "Sobra enrolada", "Rack virou depósito"]
    s = ""
    for i, txt in enumerate(itens):
        y = 52 + i * 62
        marcado = i in (0, 3)
        s += check(40, y, marcado) + t(92, y + 26, 24, txt, G4 if marcado else G3, 600 if marcado else 400)
    return s + cronometro(530, 196), 660, 380


# ---------------------------------------------------------------- 8 · fecho: mandar para quem cuida do rack
def fecho():
    return conversa("Quem cuida do rack", "5 sinais no rack", "Marcou quantos aí?"), 660, 240


ILUS = {"01-capa": capa, "02-etiqueta": etiqueta, "03-mapa": mapa, "04-cores": cores, "05-sobra": sobra,
        "06-deposito": deposito, "07-virada": virada, "08-fecho": fecho}


if __name__ == "__main__":
    import modelo_checklist as mc
    pasta = mc.pasta_scripts() / "ilustracoes"
    for p in il.gerar(ILUS, pasta, kit="atomx"):
        print(p)
    destino = mc.pasta_scripts().parent / "trabalho" / "prancha-ilustracoes.png"
    destino.parent.mkdir(parents=True, exist_ok=True)
    print("prancha", il.prancha(pasta, destino))
