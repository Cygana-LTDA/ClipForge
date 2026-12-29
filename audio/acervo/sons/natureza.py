"""Bicho que se ouve sem aparecer. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import SR, curva, poe, tempo
from audio.compor.pecas import S, fecha, no_lugar

FICHAS=[
 {'id': 'grilo', 'resumo': 'grilo no silêncio, de um lado e do outro', 'cena': 'ninguém respondeu, piada que não colou', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 1085, 'arg': 0, 'ataque': 0.01, 'dura': 0.5, 'volume_db': -8, 'soa': 'médio'},
     '2': {'semente': 1102, 'arg': 1, 'ataque': 0.01, 'dura': 0.5, 'volume_db': -8, 'soa': 'médio'},
  }},
 {'id': 'passaro_na_janela', 'nome': 'pássaro na janela', 'resumo': 'bem-te-vi do outro lado da vidraça', 'cena': 'manhã, calma', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3629, 'ataque': 0.01, 'dura': 0.8, 'volume_db': -17.5, 'soa': 'médio'},
]


def grilo(rng, v):
    """Um cricrilar: pulsos de ~17 ms a cada ~38 ms; cada pulso cresce, cai de tom e morre com a asa."""
    n = int(.5 * SR)
    f0, k, per, lado = ((4650, 5, .0375, -1.3), (4280, 4, .0415, 1.3))[v]
    x = np.zeros(n)
    t = .006
    for i in range(k):
        d = (.016 + .0012 * i) * (1 + .05 * rng.standard_normal())
        m = int(d * SR)
        w = np.arange(m) / m
        fr = f0 * (1.012 - .035 * w + .004 * np.interp(w, np.linspace(0, 1, 7), rng.standard_normal(7)))
        ph = 2 * np.pi * np.cumsum(fr) / SR
        env = np.sin(np.pi * w ** .75) ** 1.3 * (1 + .18 * np.sin(2 * np.pi * w * d * f0 / 14 + rng.uniform(0, 6)))   # os dentes da asa
        y = env * (np.sin(ph) + .07 * np.sin(2 * ph + 1) + .035 * np.sin(3 * ph + 2))
        poe(x, y, t, (.45, .8, 1, .95, .8)[i])
        t += per * (1 + .04 * rng.standard_normal())
    return fecha(no_lugar(x, "terraco", lado, 2.6, 5 + v), grave=False), .010


def passaro_na_janela(rng):
    """Bem-te-vi do lado de fora da janela: duas notas curtas e uma que cai."""
    n, t0 = S(.80), .010
    x = np.zeros(n)
    for a, d, p, g in ((0, .095, [(0, 2150), (.03, 2700), (.095, 2500)], .7), (.125, .085, [(0, 2350), (.03, 2760), (.085, 2600)], .75), (.245, .27, [(0, 2500), (.06, 3250), (.14, 3050), (.27, 2250)], 1)):
        m = S(d)
        f = curva(m, *p) * (1 + .008 * np.interp(tempo(m) * 90, np.arange(40), rng.standard_normal(40)))
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = np.sin(ph) + .35 * np.sin(2 * ph + 1) + .10 * np.sin(3 * ph) + .45 * np.sin(.5 * ph + .4)
        y *= (1 + .35 * np.sin(2 * np.pi * 118 * tempo(m))) * curva(m, (0, 0), (d * .15, 1), (d * .6, .85), (d, 0))
        poe(x, y, t0 + a, g)
    f = np.fft.rfftfreq(2 * n, 1 / SR)
    x = np.fft.irfft(np.fft.rfft(x, 2 * n) / np.sqrt(1 + (f / 4200) ** 4))[:n]      # a vidraça
    return fecha(no_lugar(x, "estudio", -1.2, 3.0), .1), t0
