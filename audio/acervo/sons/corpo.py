"""O que o corpo de alguém faz, sem voz. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import SR, curva, modal, poe, ruido, sopro, tempo, u
from audio.compor.pecas import S, atrito, bolha, fecha, no_lugar, varre

FICHAS=[
 {'id': 'passinho', 'resumo': 'ponta do tênis no piso, passo leve', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 3731, 'arg': 0, 'ataque': 0.006, 'dura': 0.26, 'volume_db': -5.5, 'soa': 'médio'},
     '2': {'semente': 3748, 'arg': 1, 'ataque': 0.006, 'dura': 0.26, 'volume_db': -6.0, 'soa': 'médio'},
  }},
 {'id': 'joelho_no_chao', 'nome': 'joelho no chão', 'resumo': 'joelho pousa no assoalho de madeira, com o pano da roupa', 'cena': 'pedido, reverência', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1068, 'ataque': 0.17, 'dura': 0.62, 'volume_db': -9, 'soa': 'médio'},
 {'id': 'testa_no_balcao', 'nome': 'testa no balcão', 'resumo': 'testa cai no balcão, e os lápis tremem depois', 'cena': 'cansaço, derrota cômica', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1153, 'ataque': 0.006, 'dura': 0.62, 'volume_db': -7, 'soa': 'forte'},
 {'id': 'mao_agarra', 'nome': 'mão agarra', 'resumo': 'mão que surge e agarra: o ar, a palma e o aperto', 'cena': 'susto, flagrante, alguém é detido', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3765, 'ataque': 0.14, 'dura': 0.62, 'volume_db': -1.0, 'soa': 'forte'},
 {'id': 'dedo_no_ar', 'resumo': 'dedo cortando o ar no «não, não»', 'cena': 'personagem nega com o dedo', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 7250, 'arg': 0, 'ataque': 0.075, 'dura': 0.2, 'volume_db': -16.5, 'soa': 'fraco'},
     '2': {'semente': 7267, 'arg': 1, 'ataque': 0.075, 'dura': 0.2, 'volume_db': -16.5, 'soa': 'fraco'},
  }},
 {'id': 'ronco', 'resumo': 'ronco de desenho animado, sem voz: puxa o ar e solta um assobio', 'cena': 'cochilo, tédio', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3391, 'ataque': 0.05, 'dura': 1.06, 'volume_db': -15.0, 'soa': 'médio'},
 {'id': 'oculos', 'nome': 'óculos', 'resumo': 'óculos escorregam no nariz ou sobem de volta', 'cena': 'espanto, disfarce, conferir melhor', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'desce': {'semente': 3595, 'arg': 0, 'ataque': 0.4, 'dura': 0.56, 'volume_db': -5.0, 'soa': 'médio'},
     'sobe': {'semente': 3714, 'arg': 1, 'ataque': 0.3, 'dura': 0.46, 'volume_db': -9.5, 'soa': 'fraco'},
  }},
 {'id': 'gota_de_suor', 'resumo': 'gota de suor de desenho animado', 'cena': 'nervosismo, aperto cômico', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3000, 'ataque': 0.004, 'dura': 0.26, 'volume_db': -11.0, 'soa': 'médio'},
]


def passinho(rng, v):
    """Ponta do tênis no piso: toque de borracha e um risquinho."""
    n, t0 = S(.26), .006
    x = np.zeros(n)
    k = (1, 1.09)[v]
    poe(x, modal(S(.2), [(248 * k, .05, .5), (402 * k, .05, .9), (640 * k, .04, 1), (1060 * k, .025, .7)], .0010, rng), t0, 1)
    poe(x, sopro(rng, S(.1), 900, 4500, .006, .030), t0 + .012, .12)
    return fecha(no_lugar(x, "estudio", (1.2, .7)[v], 1.6)), t0


def joelho_no_chao(rng):
    """Tecido e o joelho no assoalho de madeira."""
    n = int(.62 * SR)
    t0 = .17
    pano = ruido(rng, n, 350, 3200) * curva(n, (0, 0), (.06, .7), (.13, 1), (.19, .5), (.30, .25), (.45, 0)) * np.clip(1 + .5 * ruido(rng, n, 6, 40), 0, 3)
    x = .055 * pano
    poe(x, modal(int(.4 * SR), [(96, .13, .5), (158, .13, .9), (236, .10, 1.0), (347, .08, .9), (610, .05, .55), (930, .03, .3)], .0026, rng), t0, 1)
    poe(x, sopro(rng, int(.1 * SR), 200, 1300, .003, .05), t0, .12)
    return fecha(no_lugar(x, "terraco", -.4, 1.4), grave=False), t0


def testa_no_balcao(rng):
    """Testa no balcão: macio no contato, oco na madeira, e os lápis tremem depois."""
    n = int(.62 * SR)
    t0 = .006
    x = np.zeros(n)
    poe(x, modal(int(.5 * SR), [(112, .15, .45), (183, .14, .8), (268, .12, 1.0), (415, .09, 1.0), (640, .06, .8), (980, .04, .5)], .0018, rng), t0, 1)
    poe(x, sopro(rng, int(.1 * SR), 250, 2200, .002, .035), t0, .16)
    for t, g in ((.045, .10), (.083, .07), (.108, .05), (.150, .03)):
        poe(x, modal(int(.1 * SR), [(1350, .03, .8), (2250, .025, .7), (3900, .015, .4)], .0004, rng, .05), t, g)
    return fecha(no_lugar(x, "loja_noite", .45, 1.6), denso=5, grave=False), t0


def mao_agarra(rng):
    """A mão sai do escuro e agarra o dedo: o ar, a palma e a borracha apertando."""
    n, t0 = S(.62), .14
    t = tempo(n)
    x = np.zeros(n)
    w = np.clip(t / t0, 0, 1)
    x += .11 * w ** 2.2 * (t < t0) * (ruido(rng, n, 350, 1200) * (1 - w) + ruido(rng, n, 900, 3200) * w)
    poe(x, sopro(rng, S(.12), 700, 7500, .0005, .028), t0, .85)
    poe(x, sopro(rng, S(.12), 900, 5000, .0006, .018), t0 + .009, .45)
    poe(x, modal(S(.3), [(176, .08, .7), (285, .075, 1), (465, .055, 1), (780, .035, .8), (1320, .02, .5)], .0009, rng), t0, 1)
    m = S(.16)
    a = curva(m, (0, 0), (.02, 1), (.10, .6), (.15, 0))
    poe(x, u(varre(atrito(rng, curva(m, (0, 170), (.15, 250)), a, .2), [(curva(m, (0, 800), (.15, 1350)), 6, 1), (2400, 7, .5)]) + 1e-9), t0 + .055, .20)
    return fecha(no_lugar(x, "estudio", -.1, 1.0), denso=12), t0


def dedo_no_ar(rng, v):
    """O dedo cortando o ar no «não, não»."""
    n, t0 = S(.20), .075
    t = tempo(n)
    e = np.exp(-((t - t0) / .030) ** 2)
    return fecha(no_lugar(e * ruido(rng, n, (520, 680)[v], (1500, 1900)[v]), "perto", (-.35, .15)[v], .8)), t0


def ronco(rng):
    """Ronco de desenho, sem voz: uma palheta mole que treme puxando ar e um assobio que solta."""
    n, t0 = S(1.06), .05
    a = curva(n, (0, 0), (.10, .5), (.45, 1), (.60, .7), (.66, 0))
    f = curva(n, (0, 23), (.62, 34))
    x = varre(atrito(rng, f, a, .16, .004) + .02 * ruido(rng, n, 150, 1500) * a, [(curva(n, (0, 260), (.6, 420)), 3, 1), (curva(n, (0, 900), (.6, 1250)), 5, .5), (2300, 5, .12)])
    x = u(x)
    b = curva(n, (.70, 0), (.78, .8), (.92, 1), (1.02, 0))
    t = tempo(n)
    ph = 2 * np.pi * np.cumsum(curva(n, (.70, 1150), (1.02, 760)) * (1 + .012 * np.sin(2 * np.pi * 7 * t))) / SR
    x += b * (.10 * np.sin(ph) + .05 * varre(ruido(rng, n, 400, 3000), [(1000, 9, 2.2)]))
    return fecha(no_lugar(x, "estudio", .1, 1.4), .04), t0


def oculos(rng, v):
    """Haste de plástico escorregando no nariz e parando. v=1: a lente sobe, mais curto."""
    d = (.40, .30)[v]
    n = S(d + .16)
    a = curva(n, (0, 0), (.05, .7), (d * .8, 1), (d, .25), (d + .02, 0))
    f = curva(n, (0, 300), (d, 210)) if v == 0 else curva(n, (0, 210), (d, 300))
    x = u(varre(atrito(rng, f, a, .5, .00012), [(curva(n, (0, 2600), (d, 1700)) if v == 0 else curva(n, (0, 1700), (d, 2500)), 4, 1), (4300, 5, .4), (900, 3, .3)]) + 1e-9) * .30
    x += .03 * ruido(rng, n, 1500, 6000) * a
    poe(x, modal(S(.1), [(720, .025, .7), (1420, .022, 1), (2650, .016, .8), (4400, .009, .4)], .0003, rng), d, .8)
    return fecha(no_lugar(x, "praia", 0, .8)), d


def gota_de_suor(rng):
    n, t0 = S(.26), .004
    x = np.zeros(n)
    poe(x, bolha(1180, .2, .55, .075), t0, 1)
    poe(x, sopro(rng, S(.05), 1500, 6000, .001, .014), t0, .05)
    return fecha(no_lugar(x, "perto", -.6, .8)), t0
