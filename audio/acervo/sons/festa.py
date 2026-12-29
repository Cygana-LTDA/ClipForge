"""Balão, confete e brilho. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import SR, curva, modal, papel, poe, ruido, sopro, tempo
from audio.compor.instrumentos import hz
from audio.compor.pecas import bolha, fecha, no_lugar

FICHAS=[
 {'id': 'baloes_sobem', 'nome': 'balões sobem', 'resumo': 'quatro balões largam, e o ar sobe com eles', 'cena': 'festa, surpresa, solução que aparece', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1238, 'ataque': 0.004, 'dura': 1.4, 'volume_db': -10, 'soa': 'médio'},
 {'id': 'balao_pousa', 'nome': 'balão pousa', 'resumo': 'balão ou bolha pousa; quatro notas do acorde de Ré', 'cena': 'itens que chegam um a um', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 1255, 'arg': 0, 'ataque': 0.008, 'dura': 0.45, 'volume_db': -8, 'soa': 'médio'},
     '2': {'semente': 1272, 'arg': 1, 'ataque': 0.008, 'dura': 0.45, 'volume_db': -8, 'soa': 'médio'},
     '3': {'semente': 1289, 'arg': 2, 'ataque': 0.008, 'dura': 0.45, 'volume_db': -8, 'soa': 'forte'},
     '4': {'semente': 1306, 'arg': 3, 'ataque': 0.008, 'dura': 0.45, 'volume_db': -8, 'soa': 'forte'},
  }},
 {'id': 'confete', 'resumo': 'dois canudos de festa, e o papel picado caindo', 'cena': 'comemoração', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1374, 'ataque': 0.003, 'dura': 1.85, 'volume_db': -2, 'soa': 'forte'},
 {'id': 'convite_brilha', 'resumo': 'papel encosta na parede e um brilho sobe em Ré', 'cena': 'cartaz, convite ou resultado revelado', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1391, 'ataque': 0.008, 'dura': 1.45, 'volume_db': -6, 'soa': 'médio'},
]


def baloes_sobem(rng):
    """Quatro balões largam, um depois do outro, e o ar sobe com eles até o painel abrir."""
    n = int(1.4 * SR)
    x = np.zeros((2, n))
    for i, (t0, m) in enumerate(((.0, 69), (1 / 6, 74), (1 / 3, 76), (5 / 12, 78))):
        y = np.zeros(n)
        poe(y, bolha(hz(m), .35, .45, .20, .003, .16), t0 + .004, .34 - .03 * i)
        poe(y, sopro(rng, int(.2 * SR), 500, 2600, .012, .10), t0 + .004, .035)
        x += no_lugar(y, "recepcao", (-.5, -.1, .3, .6)[i], 1.4)
    t = tempo(n)
    f = np.geomspace(500, 2600, 7)
    ar = sum(ruido(rng, n, a * .8, a * 1.25) * np.exp(-((t - .12 - .13 * i) / .20) ** 2) for i, a in enumerate(f))
    x += no_lugar(.032 * ar * (1 + .3 * ruido(rng, n, 2, 9)) * curva(n, (0, 0), (.08, 1), (.95, 1), (1.3, 0)), "recepcao", 0, 1.6)
    return fecha(x, .12, grave=False), .004


def balao_pousa(rng, v):
    n = int(.45 * SR)
    x = np.zeros(n)
    poe(x, bolha(hz((74, 76, 78, 81)[v]), .4, .20, .17 + .01 * rng.standard_normal(), .003, .16), .004, 1)
    poe(x, sopro(rng, int(.03 * SR), 900, 5000, .001, .012), .004, .10)
    poe(x, modal(int(.1 * SR), [(230, .05, 1), (420, .04, .5)], .002, rng), .004, .22)
    return fecha(no_lugar(x, "recepcao", (0, -.2, .15, 0)[v], 1.2), grave=False), .008


def confete(rng):
    """Dois canudos de festa, um de cada lado, e o papel picado caindo."""
    n = int(1.85 * SR)
    out = np.zeros((2, n))
    for v, (lado, t0, g) in enumerate(((-1.1, .003, 1.0), (1.1, .003 + 1 / 12, .82))):
        x = np.zeros(n)
        tubo = np.array([1, 2.02, 3.05, 4.1]) * (245, 285)[v]
        poe(x, modal(int(.3 * SR), [(f, .07 / (i + 1) ** .5, .9 / (i + 1) ** .7) for i, f in enumerate(tubo)], .0006, rng), t0, 1)
        poe(x, sopro(rng, int(.2 * SR), 500, 9000, .0003, .035), t0, .55)
        poe(x, sopro(rng, int(.3 * SR), 1500, 7000, .015, .22), t0 + .004, .10)
        out += g * no_lugar(x, "terraco", lado, 1.3)
    for lado in (-1.0, -.45, 0, .45, 1.0):       # cada punhado cai do seu lado
        d = curva(n, (0, 0), (.10, 60), (.30, 210), (.6, 150), (1.0, 60), (1.7, 0))
        y = papel(rng, n, d, 2200, 9000, 2.2, (.002, .006)) * .020 + .0035 * ruido(rng, n, 2500, 8000) * d / 210
        out += no_lugar(y, "terraco", lado, 1.3)
    return fecha(out, .25, 9, grave=False), .003


def convite_brilha(rng):
    """O papel encosta na parede e sete palhetas de metal sobem o acorde de Ré."""
    n = int(1.45 * SR)
    t0 = .008
    x = np.zeros(n)
    poe(x, sopro(rng, int(.05 * SR), 800, 7000, .0006, .018), t0, .30)
    poe(x, modal(int(.2 * SR), [(190, .06, 1), (340, .05, .8), (640, .035, .5), (1250, .02, .3)], .0015, rng), t0, .62)
    out = no_lugar(x, "recepcao", .1, 1.0)
    t = t0 + .055
    for i, m in enumerate((86, 90, 93, 95, 98, 102, 105)):
        f = hz(m)
        y = np.zeros(n)
        r = 1.05 - .09 * i
        poe(y, modal(int(1.2 * SR), [(f, r, 1), (f * 1.0011, r * .9, .5), (f * 2.756, r * .4, .22), (f * 5.40, r * .15, .07)], .00035, rng, .0003), t, (.30, .28, .27, .23, .25, .18, .15)[i])
        out += no_lugar(y, "recepcao", -.5 + .17 * i, 1.3)
        t += .048 * (1 + .05 * rng.standard_normal()) * (1 + .07 * i)
    return fecha(out, .25, grave=False), t0
