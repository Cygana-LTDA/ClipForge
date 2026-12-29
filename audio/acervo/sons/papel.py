"""Papel, cartão e embrulho. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import SR, curva, modal, papel, poe, ruido, sopro, tempo
from audio.compor.instrumentos import hz
from audio.compor.pecas import S, fecha, no_lugar

FICHAS=[
 {'id': 'papel_erguido', 'resumo': 'papel grosso erguido com as duas mãos até esticar', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3323, 'ataque': 0.012, 'dura': 0.62, 'volume_db': -13.5, 'soa': 'médio'},
 {'id': 'papel_abre', 'resumo': 'papel dobrado que se abre', 'cena': 'carta, mapa, orçamento', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1119, 'ataque': 0.006, 'dura': 0.6, 'volume_db': -13, 'soa': 'médio'},
 {'id': 'cartao_na_bancada', 'nome': 'cartão na bancada', 'resumo': 'cartão duro posto na bancada com firmeza', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 1034, 'arg': 0, 'ataque': 0.012, 'dura': 0.42, 'volume_db': -1, 'soa': 'forte'},
     '2': {'semente': 1051, 'arg': 1, 'ataque': 0.012, 'dura': 0.42, 'volume_db': -1, 'soa': 'forte'},
  }},
 {'id': 'cartao_vira', 'nome': 'cartão vira', 'resumo': 'cartão que vira no ar e assenta nos dedos', 'cena': 'revelação de um cartão ou de uma carta', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1357, 'ataque': 0.01, 'dura': 0.62, 'volume_db': -4, 'soa': 'forte'},
 {'id': 'buque_apertado', 'nome': 'buquê apertado', 'resumo': 'papel de buquê amassado em dois apertos', 'cena': 'mãos nervosas, espera', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1136, 'ataque': 0.04, 'dura': 0.62, 'volume_db': -12, 'soa': 'médio'},
 {'id': 'certo', 'resumo': 'sinal de certo: carimbo e uma nota de madeira, em Mi ou em Lá', 'cena': 'item conferido, tarefa feita', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'mi': {'semente': 1323, 'arg': 0, 'ataque': 0.005, 'dura': 0.6, 'volume_db': -6, 'soa': 'forte'},
     'la': {'semente': 1340, 'arg': 1, 'ataque': 0.005, 'dura': 0.6, 'volume_db': -6, 'soa': 'forte'},
  }},
]


MADEIRA = [(172, .11, 1.0), (298, .085, .9), (455, .07, .75), (690, .055, .6), (1040, .04, .45), (1630, .028, .35), (2480, .02, .22)]


BANCADA = [(296, .05, .45), (462, .05, .7), (705, .045, .9), (1060, .035, 1.0), (1640, .026, .9), (2500, .018, .7), (3700, .012, .45)]


def papel_erguido(rng):
    """Papel grosso erguido com as duas mãos: dobra, balança e para esticado."""
    n = S(.62)
    x = papel(rng, n, curva(n, (0, 1200), (.03, 1700), (.16, 500), (.30, 900), (.40, 1600), (.46, 300), (.58, 0)), 800, 6000, 1.7) * .05
    x += .09 * ruido(rng, n, 500, 3200) * curva(n, (0, 0), (.03, .8), (.18, .45), (.34, .8), (.42, .3), (.56, 0)) * np.clip(1 + .5 * ruido(rng, n, 4, 26), 0, 3)
    poe(x, sopro(rng, S(.05), 700, 6000, .0008, .022), .40, .35)      # a folha estica
    poe(x, modal(S(.12), [(290, .035, .8), (560, .03, .9), (1080, .018, .6)], .0012, rng), .40, .25)
    return fecha(no_lugar(x, "estudio", 0, 1.0), .06, 4), .012


def papel_abre(rng):
    n = int(.6 * SR)
    x = papel(rng, n, curva(n, (0, 1500), (.02, 700), (.18, 350), (.30, 900), (.42, 250), (.55, 0)), 900, 6500, 1.9) * .05
    x += .10 * ruido(rng, n, 700, 4200) * curva(n, (0, 0), (.02, .8), (.15, .5), (.28, .9), (.45, .2), (.56, 0)) * (1 + .4 * ruido(rng, n, 3, 18))
    poe(x, modal(int(.15 * SR), [(240, .05, 1), (510, .035, .7), (980, .02, .4)], .0018, rng), .006, .25)
    return fecha(no_lugar(x, "oficina", 0, .9), denso=5, grave=False), .006


def cartao_na_bancada(rng, v):
    """Cartão duro na bancada: ar saindo de baixo, borda, depois a folha assenta."""
    n = int(.42 * SR)
    t0 = .012
    x = np.zeros(n)
    poe(x, sopro(rng, int(.05 * SR), 180, 900, .010, .03), 0, .05)
    poe(x, modal(int(.25 * SR), [(f * (1, 1.07)[v], t, g) for f, t, g in BANCADA], .00035, rng, .02), t0, 1.0)
    poe(x, sopro(rng, int(.05 * SR), 1100, 9500, .0004, (.020, .016)[v]), t0, .62)
    d = (.017, .022)[v]
    poe(x, sopro(rng, int(.05 * SR), 900, 6500, .0008, .022), t0 + d, .26)
    poe(x, modal(int(.2 * SR), BANCADA, .0009, rng, .03), t0 + d, .26)
    poe(x, papel(rng, int(.12 * SR), curva(int(.12 * SR), (0, 500), (.12, 0)), 1800, 8000), t0 + .035, .012)
    return fecha(no_lugar(x, "loja_perto", (.25, -.05)[v], .5), denso=8, grave=False), t0


def cartao_vira(rng):
    """Papel duro virando no ar: o ar passa de grave a agudo, a folha estala ao dobrar e assenta nos dedos."""
    n = int(.62 * SR)
    t = tempo(n)
    e = curva(n, (0, 0), (.03, .35), (.10, 1), (.17, .75), (.27, .35), (.36, .1), (.45, 0))
    ab = np.clip((t - .02) / .16, 0, 1)
    ar = ruido(rng, n, 350, 1300) * (1 - ab) * .9 + ruido(rng, n, 1100, 4200) * ab * .75
    bate = 1 + .5 * np.sin(2 * np.pi * np.cumsum(38 - 40 * t) / SR) * np.exp(-t / .2)
    x = .20 * ar * e * bate
    poe(x, papel(rng, int(.3 * SR), curva(int(.3 * SR), (0, 300), (.07, 2600), (.16, 700), (.3, 0)), 1300, 8500, 1.5), .03, .055)
    poe(x, sopro(rng, int(.05 * SR), 900, 8000, .0006, .022), .115, .42)      # o estalo da folha esticando
    poe(x, modal(int(.12 * SR), [(330, .035, .8), (610, .03, .9), (1150, .02, .7), (2300, .012, .5)], .0009, rng), .115, .40)
    poe(x, modal(int(.12 * SR), [(260, .04, 1), (540, .03, .6), (1400, .015, .3)], .002, rng), .345, .20)
    poe(x, sopro(rng, int(.05 * SR), 1200, 6000, .001, .02), .345, .10)
    return fecha(no_lugar(x, "terraco", 0, .7), denso=6, grave=False), .010


def buque_apertado(rng):
    """Papel kraft amassando em dois apertos."""
    n = int(.62 * SR)
    d = curva(n, (0, 200), (.05, 3200), (.14, 1500), (.24, 500), (.31, 1700), (.42, 500), (.58, 0))
    x = papel(rng, n, d, 650, 5200, 1.35, (.004, .014)) * .05 + .04 * ruido(rng, n, 400, 2600) * d / 3200
    return fecha(no_lugar(x, "oficina", 0, 1.0), grave=False), .040


def certo(rng, v):
    """Carimbo no papel e uma lâmina de madeira: Mi e depois Lá, notas do acorde de Lá que resolve em Ré."""
    n = int(.6 * SR)
    f = hz((88, 93)[v])
    t0 = .005
    x = np.zeros(n)
    poe(x, modal(int(.55 * SR), [(f, .36, 1), (f * 3.95, .10, .30), (f * 9.3, .03, .10), (f / 2, .16, .22)], .0005, rng, .0006), t0, .8)
    poe(x, sopro(rng, int(.04 * SR), 700, 6000, .0006, .016), t0, .16)
    poe(x, modal(int(.2 * SR), MADEIRA[:4], .0018, rng), t0, .35)
    return fecha(no_lugar(x, "loja", (.25, .3)[v], .9), denso=3, grave=False), t0
