"""Telefone de mesa e celular. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import SR, conv, modal, poe, ruido, sopro, tempo, u
from audio.compor.instrumentos import hz
from audio.compor.pecas import S, fecha, no_lugar

FICHAS=[
 {'id': 'telefone_de_mesa', 'resumo': 'telefone de mesa tocando, com o aparelho pulando no tampo', 'cena': 'chamada urgente', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 6910, 'ataque': 0.004, 'dura': 0.66, 'volume_db': -16.0, 'soa': 'médio'},
 {'id': 'celulares_tocando', 'resumo': 'três celulares tocando juntos: no caos da loja ou cansados, à noite', 'cena': 'sobrecarga, todo mundo chamando', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'caos': {'semente': 1000, 'arg': 'caos', 'ataque': 0.0, 'dura': 1.267, 'volume_db': -7, 'soa': 'forte'},
     'noite': {'semente': 1170, 'arg': 'noite', 'ataque': 0.0, 'dura': 1.9, 'volume_db': -15, 'soa': 'médio'},
  }},
 {'id': 'celular_vibrando', 'resumo': 'celular vibrando na madeira, duas vezes', 'cena': 'mensagem que interrompe', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1017, 'ataque': 0.01, 'dura': 1.6, 'volume_db': -8, 'soa': 'médio'},
 {'id': 'celular_pousa', 'resumo': 'celular pousado na pedra: o vidro bate duas vezes', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 1187, 'arg': 0, 'ataque': 0.004, 'dura': 0.42, 'volume_db': -10, 'soa': 'médio'},
     '2': {'semente': 1204, 'arg': 1, 'ataque': 0.004, 'dura': 0.42, 'volume_db': -10, 'soa': 'médio'},
  }},
]


def aparelho(x, rng, abafa=None):
    """Alto-falante de celular: sem grave, três ressonâncias, um pouco de esforço; `abafa` corta o agudo."""
    f = np.fft.rfftfreq(2 * len(x), 1 / SR)
    g = 1 / np.sqrt(1 + (520 / np.maximum(f, 1)) ** 6) / np.sqrt(1 + (f / 8500) ** 4)
    for a, q, d in ((900, 2.5, 1.0), (2300, 3.5, .9), (3700, 4, .7)):
        a *= rng.uniform(.93, 1.07)
        g *= 1 + d / (1 + (q * (f / a - a / np.maximum(f, 1))) ** 2)
    if abafa:
        g /= np.sqrt(1 + (f / abafa) ** 5)
    y = np.fft.irfft(np.fft.rfft(np.tanh(1.5 * u(x)), 2 * len(x)) * g)[:len(x)]
    return u(y)


def nota_barra(f, dur, rng):
    """Lâmina de madeira: 1 : 3,93 : 9,4."""
    return modal(int(dur * SR), [(f, .32, 1), (f * 3.93, .09, .35), (f * 9.4, .03, .12)], .0004, rng, .001)


def nota_vidro(f, dur, rng):
    """Sino de vidro em FM: o brilho morre antes da nota."""
    t = tempo(int(dur * SR))
    i = 2.2 * np.exp(-t / .07)
    return np.sin(2 * np.pi * f * t + i * np.sin(2 * np.pi * f * 3.01 * t)) * np.exp(-6.91 * t / .55) * np.minimum(1, t / .002)


def nota_trinado(a, b, dur, rng, ritmo=15.0):
    """Campainha antiga: duas cápsulas de metal batidas em alternância por um martelinho."""
    n = int(dur * SR)
    x = np.zeros(n)
    k = 0
    t = 0.0
    while t < dur - .02:
        f = (a, b)[k % 2]
        poe(x, modal(int(.26 * SR), [(f, .22, 1), (f * 2.71, .12, .5), (f * 5.1, .05, .22)], .00025, rng, .001), t, rng.uniform(.8, 1))
        t += (1 + .06 * rng.standard_normal()) / ritmo
        k += 1
    return x


def melodia(notas, passo, n, faz, rng):
    x = np.zeros(n)
    for i, m in notas:
        poe(x, faz(hz(m), .6, rng), i * passo * (1 + .002 * rng.standard_normal()), rng.uniform(.85, 1))
    return x


def tremor(rng, n, liga, base=158.0):
    """Motor de vibração contra a madeira: o aparelho pula e bate, e cada batida soa a mesa e o vidro."""
    t = tempo(n)
    giro = base * (1 - .35 * np.exp(-np.maximum(t - liga[0][0], 0) / .03)) * (1 + .012 * np.interp(t * 20, np.arange(64), rng.standard_normal(64)))
    fase = np.cumsum(giro) / SR
    e = np.zeros(n)
    for a, b in liga:
        e += np.clip((t - a) / .025, 0, 1) * np.clip((b - t) / .05, 0, 1)
    bat = np.where(np.diff(np.floor(fase), prepend=0) > 0)[0]
    imp = np.zeros(n)
    imp[bat] = e[bat] * np.clip(1 + .45 * rng.standard_normal(len(bat)), .1, 2)
    m = int(.05 * SR)
    corpo = modal(m, [(316, .03, .5), (520, .025, .8), (840, .016, .9), (1350, .010, .9), (2700, .006, .7), (4600, .004, .5)], .00022, rng)
    x = conv(imp, corpo)
    return u(u(x) + .10 * ruido(rng, n, 200, 1800) * e * (.6 + .4 * np.sin(2 * np.pi * fase)))


def toques(n, rng, cansado):
    """Três melodias próprias, uma por aparelho. À noite: mais lentas, um pouco mais graves, sem a terça maior."""
    p, tom, ab = (1.42, -2.35, 1500) if cansado else (1.0, 0.0, None)
    b = -1 if cansado else 0
    um = [(0, 81), (1, 78 + b), (2, 86), (3, 83 + b), (4.5, 79), (5.5, 88), (6.5, 85), (8, 81), (9, 86), (10, 90 + b), (11, 83 + b), (12, 79), (13, 88)]
    dois = [(0, 86), (1, 86), (2, 91), (3.5, 90 + b), (5, 83 + b), (6, 88), (7, 93)]
    A = melodia([(i, m + tom) for i, m in um], .098 * p, n, nota_barra, rng)
    B = melodia([(i, m + tom) for i, m in dois], .152 * p, n, nota_vidro, rng)
    T = np.zeros(n)
    for a, d, f1, f2 in ((0, .42, 83 + b, 88), (.62, .60, 85 + b, 90 + b)):
        poe(T, nota_trinado(hz(f1 + tom), hz(f2 + tom), d * p, rng, 15 / (1.25 if cansado else 1)), a * p)
    return [aparelho(v, rng, ab) for v in (A, B, T)]


def telefone_de_mesa(rng):
    """Telefone de mesa tocando: um martelinho entre dois sinos pequenos, a caixa pulando no tampo."""
    n, t0 = S(.66), .004
    x = np.zeros(n)
    t, k = 0.0, 0
    while t < .40:
        f = (1130, 1420)[k % 2]
        poe(x, modal(S(.30), [(f, .20, 1), (f * 2.71, .10, .42), (f * 5.1, .04, .14)], .0004, rng, .001), t0 + t, rng.uniform(.8, 1) * (1 if t < .33 else .6))
        t += (1 + .06 * rng.standard_normal()) / 21
        k += 1
    pulo = [(188, .06, .8), (322, .055, 1), (540, .04, .9), (930, .025, .6), (1700, .014, .4)]
    for d in (0, 1 / 12, 3 / 12, 5 / 12):      # os três pulos do desenho
        poe(x, modal(S(.15), pulo, .0010, rng, .03), t0 + d, .75 if d else .5)
    f = np.fft.rfftfreq(2 * n, 1 / SR)
    x = np.fft.irfft(np.fft.rfft(x, 2 * n) / np.sqrt(1 + (f / 4200) ** 4))[:n]      # sem a ponta aguda que cansa no celular
    return fecha(no_lugar(x, "estudio", -.8, 1.9), .08, 4), t0


def _no_caos(rng):
    n = int(1.267 * SR)
    a, b, c = toques(n, rng, False)
    sala = "loja"
    x = .80 * no_lugar(a, sala, -.55, 1.0) + .62 * no_lugar(b, sala, .05, 1.1) + .85 * no_lugar(c, sala, .6, 1.0)
    x += .42 * no_lugar(tremor(rng, n, [(0, .40), (.62, 1.2)]), sala, .6, 1.0) + .30 * no_lugar(tremor(rng, n, [(.18, .85)], 171), sala, -.55, 1.0)
    return fecha(x, .012, grave=False), 0.0


def _de_noite(rng):
    n = int(1.9 * SR)
    a, b, c = toques(n, rng, True)
    x = np.zeros((2, n))
    for v, g, lado, t0 in ((c, .8, .5, 0), (a, .85, -.5, .10), (b, .6, 0, .35)):
        y = np.zeros(n)
        poe(y, v, t0)
        x += g * no_lugar(y, "loja_noite", lado, 2.4)
    x += .28 * no_lugar(tremor(rng, n, [(0, .55), (.95, 1.5)], 139), "loja_noite", .5, 2.0)
    x *= np.linspace(1, .72, n)
    return fecha(x, .06, grave=False), 0.0


def celulares_tocando(rng, quando):
    return {"caos": _no_caos, "noite": _de_noite}[quando](rng)


def celular_vibrando(rng):
    n = int(1.6 * SR)
    x = .9 * tremor(rng, n, [(.0, .42), (.68, 1.12)], 163)
    poe(x, modal(int(.06 * SR), [(1900, .02, 1), (3300, .012, .6)], .0003, rng), 0, .10)
    return fecha(no_lugar(x, "loja", .35, .8), grave=False), .010


def celular_pousa(rng, v):
    """Vidro e alumínio em pedra: contato curto, corpo do aparelho e um segundo toque da outra borda."""
    n = int(.42 * SR)
    x = np.zeros(n)
    corpo = [(620, .022, .4), (1050, .025, .6), (1850, .035, 1), (3150, .032, 1), (4900, .025, .8), (7300, .015, .5)]
    s = 1 + .05 * v
    for t0, g in ((.004, 1), (.004 + (.031, .024)[v], (.42, .55)[v]), (.004 + (.052, .040)[v], .16)):
        poe(x, modal(int(.2 * SR), [(f * s, t, a) for f, t, a in corpo], .00012, rng, .02), t0, g)
        poe(x, sopro(rng, int(.03 * SR), 2500, 11000, .0003, .008), t0, .25 * g)
    return fecha(no_lugar(x, "loja_perto", (-.35, 0)[v], .7), denso=6, grave=False), .004
