"""Relógio, sino, luz, campainha e o ar de uma sala vazia. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import SR, conv, curva, modal, poe, pulso, ruido, tempo
from audio.compor.instrumentos import hz
from audio.compor.pecas import S, fecha, no_lugar, zumbido

FICHAS=[
 {'id': 'relogio', 'nome': 'relógio', 'resumo': 'relógio de parede: o tique e o taque, que se alternam', 'cena': 'espera, pressa, vigia, suspense', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'tique': {'semente': 6400, 'arg': 0, 'ataque': 0.006, 'dura': 0.36, 'volume_db': -7.5, 'soa': 'médio'},
     'taque': {'semente': 6417, 'arg': 1, 'ataque': 0.006, 'dura': 0.36, 'volume_db': -7.5, 'soa': 'médio'},
  }},
 {'id': 'sino_de_relogio', 'nome': 'sino de relógio', 'resumo': 'uma batida de sino de relógio antigo, em Mi', 'cena': 'a hora chegou, fim do turno', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3068, 'ataque': 0.01, 'dura': 2.6, 'volume_db': -6.5, 'soa': 'forte'},
 {'id': 'luz_se_espalha', 'resumo': 'luzes que acendem do meio para fora, com relés pequenos', 'cena': 'sala que acende, energia que volta', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3663, 'ataque': 0.03, 'dura': 1.35, 'volume_db': -10.0, 'soa': 'médio'},
 {'id': 'campainha_de_balcao', 'nome': 'campainha de balcão', 'resumo': 'campainha de balcão, em Mi agudo', 'cena': 'cliente chega, atenção, ideia', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1221, 'ataque': 0.014, 'dura': 1.8, 'volume_db': -8, 'soa': 'forte'},
 {'id': 'fundo_sala_vazia', 'resumo': 'fundo de sala vazia, com o painel elétrico ao longe', 'cena': 'sala à noite, abandono, suspense', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 8117, 'ataque': 0.0, 'dura': 5.0, 'volume_db': -31.0, 'soa': 'fraco', 'fundo': True},
 {'id': 'fundo_botao_aceso', 'nome': 'fundo de botão aceso', 'resumo': 'fundo de botão aceso no escuro: um zumbido pequeno', 'cena': 'escuro com uma luz só, suspense', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 8100, 'ataque': 0.0, 'dura': 4.0, 'volume_db': -25.5, 'soa': 'fraco', 'fundo': True},
]


def relogio(rng, v):
    """Relógio de parede grosso: a roda bate duas vezes na âncora e a caixa de madeira responde."""
    n, t0, k = S(.36), .006, (1.10, .90)[v]
    x = np.zeros(n)
    caixa = [(196, .09, .55), (318, .085, .8), (512, .07, 1.0), (790, .055, .9), (1230, .035, .6)]
    metal = [(2150, .030, .55), (3380, .022, .5), (5200, .012, .3)]
    for d, g in ((0, 1), (.013, .55)):
        poe(x, modal(S(.25), [(f * k, t, a) for f, t, a in caixa], .0007, rng, .01), t0 + d, .9 * g)
        poe(x, modal(S(.1), [(f * k, t, a) for f, t, a in metal], .00014, rng, .01), t0 + d, .34 * g)
    return fecha(no_lugar(x, "estudio", (-.25, .2)[v], 1.1), denso=7), t0


def sino_de_relogio(rng):
    """Uma batida de sino de relógio antigo. Os modos são os de um sino fundido (zumbido, prima, terça
    menor, quinta, oitava) e cada um é um par quase igual, que bate devagar. A nota é Mi: cabe no Lá maior
    e no Sol maior em que as músicas entram; a terça fica fraca e curta para não brigar com nenhuma."""
    n, t0 = S(2.6), .010
    t = tempo(n)
    f0 = 329.63
    s = np.zeros(n)
    for r, t60, g, par in ((.5, 2.7, .55, .6), (1, 2.3, 1, .9), (1.19, .5, .22, 1.3), (1.5, 1.2, .35, 1.7), (2, 1.7, .95, 2.1), (2.66, .8, .4, 3), (3.01, .9, .42, 4), (4.17, .5, .30, 6), (5.43, .22, .14, 9)):
        for q, d in ((.6, -1), (.4, 1)):
            s += g * q * np.sin(2 * np.pi * (f0 * r + d * par / 2) * t) * np.exp(-6.91 * t / t60)
    x = np.zeros(n)
    poe(x, conv(s, pulso(.0009)), t0)
    poe(x, modal(S(.2), [(210, .07, .8), (430, .05, .8), (1150, .02, .6), (3300, .01, .4)], .0006, rng), t0, .35)      # o martelo
    return fecha(no_lugar(x, "estudio", -.35, 1.6), .5, 3), t0


def luz_se_espalha(rng):
    """As linhas acendem do meio para fora: reles pequenos que se espalham e um sopro morno embaixo."""
    n = S(1.35)
    t = tempo(n)
    out = np.zeros((2, n))
    e = curva(n, (0, 0), (.10, .8), (.35, 1), (.8, .5), (1.25, 0)) ** 1.3
    for k, (lo, hi) in enumerate(((260, 620), (620, 1400), (1400, 3200))):
        w = np.exp(-((t - .10 - .20 * k) / .30) ** 2)
        for c in range(2):
            out[c] += .040 * ruido(rng, n, lo, hi) * e * w * (1.2, 1, .7)[k]
    zum = sum(g * np.sin(2 * np.pi * f * t + k) for k, (f, g) in enumerate(((120, .5), (240, .8), (360, .6), (480, .45), (600, .3), (840, .16)))) * e
    out += .030 * zum
    q = .03
    i = 0
    while q < .95:
        y = np.zeros(n)
        poe(y, modal(S(.08), [(f * rng.uniform(.9, 1.12), d, a) for f, d, a in ((880, .022, .7), (1650, .016, 1), (2900, .009, .6))], .0003, rng), q, .30 * np.exp(-q / .5) * rng.uniform(.6, 1))
        out += no_lugar(y, "estudio", (-1, 1)[i % 2] * min(1.6, .15 + 1.5 * q), 1.2)
        q += (.075 + .02 * i * .35) * rng.uniform(.7, 1.3)
        i += 1
    return fecha(out, .2), .030


def campainha_de_balcao(rng):
    """Campainha de balcão: Mi7, a quinta do acorde de Lá que a música deixa no ar. Cada modo é um par
    quase igual, e o par bate, como num sino torneado."""
    n = int(1.8 * SR)
    t0 = .014
    t = tempo(n)
    f0 = hz(100)
    x = np.zeros(n)
    s = np.zeros(n)
    for r, t60, g, par in ((1, 1.55, 1, 2.3), (2.67, .85, .50, 5.1), (4.92, .38, .24, 9), (7.4, .16, .12, 14)):
        for sinal, q in ((-1, .60), (1, .40)):
            s += g * q * np.sin(2 * np.pi * (f0 * r + sinal * par / 2) * t) * np.exp(-6.91 * t / t60)
    s = conv(s, pulso(.00016))
    poe(x, s, t0)
    poe(x, modal(int(.08 * SR), [(720, .02, .7), (1500, .018, .8), (3900, .008, .5)], .0004, rng), 0, .10)       # o botão descendo
    poe(x, modal(int(.12 * SR), [(210, .05, 1), (390, .04, .6)], .0015, rng), t0, .14)       # a base no balcão
    return fecha(no_lugar(x, "recepcao", -.45, 1.5), .35, grave=False), t0


def fundo_sala_vazia(rng):
    """O painel e a sala vazia: mais ar do que nota."""
    return zumbido(rng, 60, [(2, .55), (4, .55), (6, .36), (8, .24), (10, .15), (12, .08)], 5, .55, (180, 1100))


def fundo_botao_aceso(rng):
    """O botão aceso: transformador pequeno, com harmônicos que o celular consegue tocar."""
    return zumbido(rng, 120, [(1, .55), (2, .9), (3, .75), (4, .7), (5, .5), (7, .34), (9, .2), (11, .12)], 4, .18, (500, 2600))
