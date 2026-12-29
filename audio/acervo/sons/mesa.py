"""Teclas, botão e coisas pequenas de mesa. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import modal, poe, sopro, tempo
from audio.compor.pecas import S, bolha, fecha, no_lugar

FICHAS=[
 {'id': 'teclado', 'resumo': 'duas teclas quase juntas; quatro toques diferentes', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 3357, 'arg': 0, 'ataque': 0.004, 'dura': 0.24, 'volume_db': -11.5, 'soa': 'médio'},
     '2': {'semente': 3374, 'arg': 1, 'ataque': 0.004, 'dura': 0.24, 'volume_db': -11.0, 'soa': 'médio'},
     '3': {'semente': 3408, 'arg': 2, 'ataque': 0.004, 'dura': 0.24, 'volume_db': -10.5, 'soa': 'médio'},
     '4': {'semente': 3425, 'arg': 3, 'ataque': 0.004, 'dura': 0.24, 'volume_db': -10.5, 'soa': 'médio'},
  }},
 {'id': 'botao_clic', 'nome': 'botão grande', 'resumo': 'clique de botão grande, com a trava e o eco do escuro', 'cena': 'decisão, tela preta, corte seco', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3102, 'ataque': 0.012, 'dura': 1.15, 'volume_db': -0.5, 'soa': 'forte'},
 {'id': 'tecla_cai', 'resumo': 'pecinha de plástico cai no chão, pula e assenta', 'cena': 'algo quebrou, silêncio depois', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3136, 'ataque': 0.004, 'dura': 0.62, 'volume_db': -7.5, 'soa': 'médio'},
 {'id': 'peca_encaixa', 'nome': 'peça encaixa', 'resumo': 'peça entra no lugar: um toque cheio e um cliquezinho', 'cena': 'o conserto dá certo, a ideia se completa', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3646, 'ataque': 0.005, 'dura': 0.5, 'volume_db': -1.0, 'soa': 'forte'},
 {'id': 'frasco_pousa', 'resumo': 'frasco pequeno pousado na mesa', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3476, 'ataque': 0.004, 'dura': 0.26, 'volume_db': -11.0, 'soa': 'médio'},
 {'id': 'gota_de_colirio', 'nome': 'gota de colírio', 'resumo': 'gota que cai com um «pim» de vidro', 'cena': 'gota que acorda, alívio, ideia pequena', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3442, 'ataque': 0.005, 'dura': 0.72, 'volume_db': -9.0, 'soa': 'médio'},
]


def teclado(rng, v):
    """Dedos em duas teclas quase juntas: o plástico bate, a base responde, a tecla volta."""
    n, t0 = S(.24), .004
    x = np.zeros(n)
    k = (1, .93, 1.08, .97)[v]
    m = [(345, .035, .8), (590, .03, 1), (980, .022, .8), (1850, .014, .6), (3100, .008, .4)]
    for d, g in ((0, 1), ((.028, .041, .022, .035)[v], .7), (.088, .20), (.112, .14)):
        poe(x, modal(S(.12), [(f * k * (1 + .03 * rng.standard_normal()), t, a) for f, t, a in m], .0005, rng, .03), t0 + d, g)
        poe(x, sopro(rng, S(.02), 1500, 7000, .0003, .006), t0 + d, .18 * g)
    return fecha(no_lugar(x, "estudio", (-.35, .05, -.3, 0)[v], 1.1), denso=4), t0


def botao_clic(rng):
    """O botão grande: o dedo vence a mola, o contato bate no fundo e a trava responde. Depois, o escuro."""
    n, t0 = S(1.15), .012
    x = np.zeros(n)
    corpo = [(98, .20, .45), (152, .18, .6), (236, .14, .8), (372, .11, 1.0), (565, .09, 1.1), (905, .065, 1.0), (1480, .04, .8)]
    poe(x, modal(S(.6), corpo, .0006, rng), t0, 1.0)
    poe(x, sopro(rng, S(.08), 900, 9000, .0003, .020), t0, .62)
    poe(x, modal(S(.2), [(1750, .035, 1), (2680, .028, .9), (4300, .016, .6)], .00016, rng), t0, .50)
    d = .062
    poe(x, modal(S(.4), [(f * 1.32, t * .6, g) for f, t, g in corpo[2:]], .0005, rng), t0 + d, .50)
    poe(x, modal(S(.2), [(2150, .04, 1), (3320, .03, .9), (5100, .018, .6)], .00014, rng), t0 + d, .42)
    poe(x, sopro(rng, S(.05), 1500, 10000, .0003, .010), t0 + d, .30)
    t = tempo(S(.5))      # a mola
    poe(x, sum(g * np.sin(2 * np.pi * f * t + 1.1 * np.sin(2 * np.pi * 31 * t)) for f, g in ((640, 1), (1010, .6), (1530, .4))) * np.exp(-t / .055), t0 + .004, .06)
    seco = no_lugar(x, "perto", 0, .6)
    return fecha(.86 * seco + .42 * no_lugar(x, "escuro", 0, 2.2), .35, 8), t0


def tecla_cai(rng):
    """Uma tecla minúscula caindo no chão liso: bate, pula e assenta."""
    n, t0 = S(.62), .004
    x = np.zeros(n)
    m = [(1240, .035, .5), (2280, .045, 1), (3650, .032, .8), (5900, .016, .45), (610, .03, .35)]
    for d, g, k in ((0, 1, 1), (.233, .50, 1.05), (.300, .16, 1.08), (.337, .08, 1.1)):
        poe(x, modal(S(.15), [(f * k, t, a) for f, t, a in m], .00016, rng, .012), t0 + d, g)
        poe(x, sopro(rng, S(.02), 2500, 9000, .0002, .005), t0 + d, .16 * g)
    return fecha(no_lugar(x, "estudio", -.5, 1.5), denso=4), t0


def peca_encaixa(rng):
    """A peça entra no buraco: um toc cheio e o cliquezinho de quem encaixou certo."""
    n, t0 = S(.50), .005
    x = np.zeros(n)
    poe(x, modal(S(.4), [(168, .12, .4), (262, .11, .7), (418, .09, 1), (668, .07, 1), (1050, .045, .8), (1600, .025, .5)], .0008, rng), t0, 1)
    poe(x, sopro(rng, S(.04), 900, 6000, .0004, .010), t0, .24)
    poe(x, modal(S(.1), [(1540, .03, 1), (2430, .022, .8), (3900, .012, .4)], .0002, rng), t0 + .030, .34)
    return fecha(no_lugar(x, "estudio", .05, .8), denso=4), t0


def frasco_pousa(rng):
    n, t0 = S(.26), .004
    x = np.zeros(n)
    m = [(255, .05, .7), (430, .045, 1), (760, .035, .9), (1290, .02, .6), (2200, .010, .35)]
    for d, g in ((0, 1), (.034, .32)):
        poe(x, modal(S(.2), m, .0010, rng, .03), t0 + d, g)
    poe(x, sopro(rng, S(.03), 900, 5000, .0005, .010), t0, .16)
    return fecha(no_lugar(x, "estudio", .25, 1.1), denso=3), t0


def gota_de_colirio(rng):
    """A gota do colírio: cai no olho com um «pim» de vidro e um fundo de água."""
    n, t0 = S(.72), .005
    x = np.zeros(n)
    poe(x, bolha(1050, .2, .8, .08), t0, .55)
    poe(x, modal(S(.6), [(1568, .42, 1), (1568 * 1.004, .36, .5), (1568 * 2.76, .14, .25), (1568 * 5.4, .05, .09), (784, .16, .28)], .0005, rng, .0005), t0 + .010, .62)
    poe(x, sopro(rng, S(.04), 1500, 7000, .0008, .012), t0, .10)
    return fecha(no_lugar(x, "estudio", .15, 1.0), .12), t0
