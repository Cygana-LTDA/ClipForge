"""Mar, coco, gaivota, vento e quem trabalha na areia. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import SR, curva, modal, papel, poe, ruido, sopro, tempo, u
from audio.compor.pecas import S, atrito, bolha, caixinha, fecha, nivela, no_lugar, varre, volta

FICHAS=[
 {'id': 'coco_batendo', 'resumo': 'coco seco batendo em outro, oco; quatro batidas diferentes', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 3221, 'arg': 0, 'ataque': 0.005, 'dura': 0.4, 'volume_db': -5.0, 'soa': 'médio'},
     '2': {'semente': 3238, 'arg': 1, 'ataque': 0.005, 'dura': 0.4, 'volume_db': -8.5, 'soa': 'médio'},
     '3': {'semente': 3255, 'arg': 2, 'ataque': 0.005, 'dura': 0.4, 'volume_db': -5.0, 'soa': 'médio'},
     '4': {'semente': 3272, 'arg': 3, 'ataque': 0.005, 'dura': 0.4, 'volume_db': -8.5, 'soa': 'médio'},
  }},
 {'id': 'coco_na_chamada', 'resumo': 'coco batendo, ouvido pelo alto-falante de um celular', 'cena': 'alguém liga da praia', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3561, 'ataque': 0.005, 'dura': 0.4, 'volume_db': -9.0, 'soa': 'médio'},
 {'id': 'gaivota', 'resumo': 'gaivota longe: duas ou três chamadas', 'cena': 'praia, porto', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'duas': {'semente': 3204, 'arg': 0, 'ataque': 0.02, 'dura': 1.35, 'volume_db': -23.0, 'soa': 'fraco'},
     'tres': {'semente': 3680, 'arg': 1, 'ataque': 0.02, 'dura': 1.35, 'volume_db': -21.0, 'soa': 'fraco'},
  }},
 {'id': 'pe_na_agua', 'nome': 'pé na água', 'resumo': 'pé batendo na água: o tapa e as gotas', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 7080, 'arg': 0, 'ataque': 0.006, 'dura': 0.46, 'volume_db': -12.0, 'soa': 'médio'},
     '2': {'semente': 7097, 'arg': 1, 'ataque': 0.006, 'dura': 0.46, 'volume_db': -12.0, 'soa': 'médio'},
  }},
 {'id': 'canudo_no_fim', 'resumo': 'fim da bebida no canudo, em dois goles', 'cena': 'bebida acabou, folga', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3799, 'ataque': 0.02, 'dura': 0.98, 'volume_db': -11.0, 'soa': 'fraco'},
 {'id': 'lona_ao_vento', 'resumo': 'lona de faixa batendo no vento até esticar', 'cena': 'faixa, barraca, praia com vento', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3782, 'ataque': 0.04, 'dura': 1.5, 'volume_db': -15.5, 'soa': 'fraco'},
 {'id': 'agacha_na_areia', 'resumo': 'alguém se abaixa: pano da roupa e areia na sandália', 'cena': 'alguém se senta ou se agacha na praia', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3697, 'ataque': 0.03, 'dura': 0.5, 'volume_db': -12.5, 'soa': 'fraco'},
 {'id': 'fundo_mar', 'nome': 'fundo de mar', 'resumo': 'fundo de mar longe: três ondas por volta', 'cena': 'praia, férias', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 8134, 'ataque': 0.0, 'dura': 13.5, 'volume_db': -19.5, 'soa': 'fraco', 'fundo': True},
 {'id': 'fundo_mar_na_chamada', 'nome': 'fundo de mar na chamada', 'resumo': 'fundo de mar ouvido pelo celular, magro e com chiado', 'cena': 'alguém liga da praia', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 8185, 'ataque': 0.0, 'dura': 6.0, 'volume_db': -22.5, 'soa': 'fraco', 'fundo': True},
 {'id': 'fundo_cocos_rolando', 'nome': 'fundo de cocos rolando', 'resumo': 'fundo de cocos rolando numa caçamba de metal', 'cena': 'caminhão ou carrinho de cocos', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 8151, 'ataque': 0.0, 'dura': 4.0, 'volume_db': -12.5, 'soa': 'médio', 'fundo': True},
 {'id': 'fundo_aviao', 'nome': 'fundo de avião', 'resumo': 'fundo de aviãozinho a hélice, longe', 'cena': 'praia, propaganda no céu', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 8287, 'ataque': 0.0, 'dura': 5.0, 'volume_db': -19.0, 'soa': 'fraco', 'fundo': True},
]


def coco_seco(rng, v):
    n = S(.40)
    x = np.zeros(n)
    k = (1.0, .88, 1.13, .95)[v]
    oco = [(265, .06, .6), (410, .065, 1.0), (655, .05, .95), (1080, .032, .7), (1720, .018, .45), (2700, .010, .25)]
    toques = [(0, 1.0), ((.052, .061, .044, .070)[v], .42), ((.118, .096, .109, .150)[v], .20)]
    for i, (d, g) in enumerate(toques):
        poe(x, modal(S(.2), [(f * k * (1, 1.12, .93)[i], t, a) for f, t, a in oco], .0009, rng, .03), .005 + d, g)
        poe(x, sopro(rng, S(.03), 900, 5000, .0005, .010), .005 + d, .14 * g)
    return x


def coco_batendo(rng, v):
    return fecha(no_lugar(coco_seco(rng, v), "praia", (-1.3, -.8, -1.1, -.6)[v], 2.2), denso=5), .005


def coco_na_chamada(rng):
    """Um coco no chapéu de palha, ouvido pelo alto-falante da chamada."""
    x = coco_seco(rng, 0)
    poe(x, papel(rng, S(.12), curva(S(.12), (0, 2600), (.10, 0)), 900, 5000), .006, .030)      # a palha
    return fecha(no_lugar(caixinha(x), "perto", 0, .6), denso=5), .005


def gaivota(rng, v):
    """Duas ou três chamadas longe, cada uma um pouco mais baixa."""
    n = S(1.35)
    x = np.zeros(n)
    t0 = .02
    for i in range((2, 3)[v]):
        d = (.27, .22)[v] * (1 - .08 * i)
        m = S(d)
        f = curva(m, (0, 820), (d * .22, 1420), (d * .5, 1330), (d, 860)) * (1 - .05 * i) * (1.0, 1.08)[v]
        f = f * (1 + .02 * np.interp(tempo(m) * 45, np.arange(32), rng.standard_normal(32)))
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = sum(np.sin(k * ph + k) * g for k, g in ((1, .5), (2, 1), (3, .55), (4, .28), (5, .12)))
        y *= 1 + .5 * np.sin(2 * np.pi * np.cumsum(np.full(m, 74.0)) / SR)      # a garganta raspa
        poe(x, y * curva(m, (0, 0), (d * .12, 1), (d * .55, .8), (d, 0)), t0 + i * (.36, .30)[v], 1 - .2 * i)
    f = np.fft.rfftfreq(2 * n, 1 / SR)
    x = np.fft.irfft(np.fft.rfft(x, 2 * n) / np.sqrt(1 + (f / 3400) ** 4))[:n]
    eco = np.zeros(n)
    poe(eco, x, .19, .22)
    return fecha(no_lugar(x + eco, "praia", (1.8, -1.6)[v], 4.0), .2), t0


def pe_na_agua(rng, v):
    """Um pé batendo na água: o tapa, o leque de gotas e as bolhas que sobram."""
    n, t0 = S(.46), .006
    x = np.zeros(n)
    k = (1, 1.14)[v]
    poe(x, modal(S(.15), [(230 * k, .05, .8), (365 * k, .045, 1), (590 * k, .03, .6)], .0022, rng), t0, .55)
    poe(x, sopro(rng, S(.4), 700 * k, 6500, .004, .16), t0, .30)
    poe(x, sopro(rng, S(.4), 350, 1600, .008, .20), t0 + .004, .20)
    for _ in range(9):
        poe(x, bolha(rng.uniform(480, 1500), .1, rng.uniform(.2, .6), rng.uniform(.03, .07)), t0 + .03 + rng.exponential(.07), rng.uniform(.05, .16))
    return fecha(no_lugar(x, "praia", (-.7, -.3)[v], 2.4), .08, 4), t0


def canudo_no_fim(rng):
    """O fim do coco no canudo: ar e água brigando, em dois goles."""
    n, t0 = S(.98), .02
    e = curva(n, (0, 0), (.03, .7), (.24, 1), (.34, .9), (.37, 0), (.52, 0), (.56, .8), (.74, 1), (.80, 0))
    f = curva(n, (0, 21), (.36, 30), (.52, 23), (.80, 36))
    borb = atrito(rng, f, np.ones(n), .45, .006)
    x = varre(ruido(rng, n, 500, 6000) * (.12 + u(borb)) * e, [(curva(n, (0, 900), (.36, 1500), (.52, 950), (.80, 1750)), 4, 1), (2900, 5, .35), (480, 3, .4)], .04)
    x = u(x)
    poe(x, bolha(390, .14, .7, .08), .80, .35)
    return fecha(no_lugar(x, "praia", .6, 1.6)), t0


def lona_ao_vento(rng):
    """A lona da faixa batendo no vento até esticar."""
    n = S(1.5)
    t = tempo(n)
    f = curva(n, (0, 15), (1.3, 6))
    ph = np.cumsum(f * (1 + .25 * np.interp(t * 9, np.arange(24), rng.standard_normal(24)))) / SR
    bate = np.abs(np.sin(np.pi * ph)) ** 5
    a = curva(n, (0, 0), (.02, 1), (.7, .6), (1.4, 0))
    x = (.9 * ruido(rng, n, 180, 900) + .5 * ruido(rng, n, 900, 3400) * bate) * bate * a
    return fecha(no_lugar(x, "praia", .5, 3.0), .1), .04


def agacha_na_areia(rng):
    """O vendedor se abaixa: pano do avental e areia debaixo da sandália."""
    n = S(.50)
    d = curva(n, (0, 200), (.05, 2600), (.13, 1100), (.22, 2100), (.34, 500), (.46, 0))
    x = papel(rng, n, d, 700, 3800, 2.0, (.002, .005)) * .05 + .05 * ruido(rng, n, 400, 2400) * curva(n, (0, 0), (.06, 1), (.2, .5), (.27, .8), (.46, 0))
    return fecha(no_lugar(x, "praia", .7, 1.8), .06), .030


def fundo_mar(rng):
    """Mar longe: três ondas por volta, cada uma cresce, quebra e escorre; o agudo chega depois."""
    n = S(13.5)
    t = tempo(n)
    out = np.zeros((2, n))
    ondas = ((1.2, 1.0, 1.5), (5.4, .78, 1.3), (9.9, .92, 1.7))
    for lo, hi, g, chao, atraso, cauda in ((110, 480, 1.0, .55, -.25, 1.5), (450, 1700, .8, .28, 0, 1.2), (1600, 5200, .42, .10, .18, .85)):
        e = np.full(n, chao)
        for q, f, sobe in ondas:
            d = (t - q - atraso + 6.75) % 13.5 - 6.75
            e += f * np.where(d < 0, np.exp(-(d / (sobe * .55)) ** 2), np.exp(-np.maximum(d, 0) / cauda))
        for c in range(2):
            out[c] += g * e * volta(rng, n, lo, hi)
    return nivela(out), 0.0


def fundo_mar_na_chamada(rng):
    """O mesmo mar no alto-falante da chamada: magro, no meio, com um chiado de rede."""
    n = S(6)
    t = tempo(n)
    e = .5 + .5 * np.sin(2 * np.pi * t / 6 - 1) ** 2
    f = np.fft.rfftfreq(n, 1 / SR)
    x = volta(rng, n, 300, 3000) * e
    g = 1 / np.sqrt(1 + (520 / np.maximum(f, 1)) ** 6) / np.sqrt(1 + (f / 3600) ** 8)
    for a, q, d in ((900, 2.5, 1.0), (2300, 3.5, .9)):
        g *= 1 + d / (1 + (q * (f / a - a / np.maximum(f, 1))) ** 2)
    x = np.fft.irfft(np.fft.rfft(x) * g, n)
    return nivela(np.stack([x, x])), 0.0


def fundo_cocos_rolando(rng):
    """Cocos rolando na caçamba de metal: muitos toques pequenos, nunca no mesmo ritmo."""
    n = S(4)
    oco = [(270, .05, .7), (420, .055, 1), (670, .04, .8), (1100, .022, .5), (1800, .012, .25)]
    out = np.zeros((2, n))
    moldes = [modal(S(.12), [(f * k, t, a) for f, t, a in oco], .0011, rng, .04) for k in np.linspace(.82, 1.22, 9)]
    trem = np.zeros((2, n))
    for q in np.cumsum(rng.exponential(1 / 26, 400)):
        if q >= 4:
            break
        i, g, p = int(q * SR), min((1 - rng.random()) ** -.45, 3.2), rng.uniform(.25, .75)
        m = moldes[rng.integers(9)]
        ix = (i + np.arange(len(m))) % n
        for c, k in enumerate((1 - p, p)):
            trem[c][ix] += g * k * m
    f = np.fft.rfftfreq(n, 1 / SR)
    lata = sum(k / (1 + 1j * q * (f / a - a / np.maximum(f, 1))) for a, q, k in ((185, 9, .5), (312, 11, .6), (498, 13, .5), (790, 14, .35)))
    g = (1 + lata) / np.sqrt(1 + (f / 3800) ** 4)
    for c in range(2):
        out[c] = np.fft.irfft(np.fft.rfft(trem[c]) * g, n) + .05 * volta(rng, n, 120, 500)
    return nivela(np.tanh(out / np.abs(out).max() * 2.2)), 0.0


def fundo_aviao(rng):
    """Motorzinho a hélice, longe: os harmônicos de 82 Hz passam por um céu que come o agudo."""
    n = S(5)
    t = tempo(n)
    out = np.zeros((2, n))
    treme = .004 * np.sin(2 * np.pi * .4 * t) + .003 * np.sin(2 * np.pi * 1.2 * t + 1)
    f0 = 82.0
    for k in range(1, 25):
        f = f0 * k
        g = k ** -.55 / np.sqrt(1 + (f / 1100) ** 4) * (1 + 1.2 / (1 + (3 * (f / 410 - 410 / f)) ** 2))
        ph = rng.uniform(0, 6.28)
        # a fase do tremor fecha na volta: a parte inteira anda reto, a outra vai e vem
        dev = np.cumsum(f * treme) / SR
        dev -= np.linspace(dev[0], dev[-1], n)
        for c in range(2):
            out[c] += g * np.sin(2 * np.pi * (f * t + dev) + ph + .25 * k * c)
    am = 1 + .35 * np.sin(2 * np.pi * 27.4 * t) + .12 * np.sin(2 * np.pi * .6 * t)
    for c in range(2):
        out[c] = out[c] * am + .8 * volta(rng, n, 250, 1300) * am
    return nivela(out), 0.0
