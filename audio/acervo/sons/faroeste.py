"""Faroeste no galpão: botas com espora, correria, sinal que cai, obra, caminhão e vento. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import SR, conv, curva, modal, papel, poe, ruido, sopro, tempo, u
from audio.compor.pecas import S, atrito, fecha, nivela, no_lugar, varre, volta

FICHAS=[
 {'id': 'bota_com_espora', 'resumo': 'bota que pisa devagar, com a espora tilintando; três perto e duas longe', 'cena': 'duelo, chegada de quem impõe respeito', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 20, 'arg': 0, 'ataque': 0.01, 'dura': 0.9, 'volume_db': -3.0, 'soa': 'forte'},
     '2': {'semente': 21, 'arg': 1, 'ataque': 0.01, 'dura': 0.9, 'volume_db': -3.5, 'soa': 'forte'},
     '3': {'semente': 22, 'arg': 2, 'ataque': 0.01, 'dura': 0.9, 'volume_db': -4.0, 'soa': 'forte'},
     'longe_1': {'semente': 23, 'arg': 3, 'ataque': 0.01, 'dura': 0.9, 'volume_db': -6.5, 'soa': 'forte'},
     'longe_2': {'semente': 24, 'arg': 4, 'ataque': 0.01, 'dura': 0.9, 'volume_db': -6.0, 'soa': 'forte'},
  }},
 {'id': 'passo_correndo', 'resumo': 'passo de quem corre no piso de galpão', 'cena': 'correria, fila que anda atrás de alguém', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 40, 'arg': 0, 'ataque': 0.004, 'dura': 0.3, 'volume_db': -4.5, 'soa': 'médio'},
     '2': {'semente': 41, 'arg': 1, 'ataque': 0.004, 'dura': 0.3, 'volume_db': -4.2, 'soa': 'médio'},
  }},
 {'id': 'saca_do_cinto', 'resumo': 'aparelho sacado do cinto, como arma de faroeste', 'cena': 'duelo de brincadeira, pegar algo depressa', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 50, 'ataque': 0.12, 'dura': 0.42, 'volume_db': -4.5, 'soa': 'médio'},
 {'id': 'trombada', 'resumo': 'dois corpos se batem e param', 'cena': 'encontrão, freada, chegada ao mesmo lugar', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 60, 'ataque': 0.005, 'dura': 0.8, 'volume_db': -6.0, 'soa': 'forte'},
 {'id': 'bip_de_sinal', 'resumo': 'bipe de aparelho medindo sinal: duas barras que sobem, uma medida e a queda', 'cena': 'Wi-Fi, celular ou medidor que acha ou perde o sinal', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'sobe_1': {'semente': 0, 'arg': 0, 'ataque': 0.004, 'dura': 0.19, 'volume_db': -17.0, 'soa': 'médio'},
     'sobe_2': {'semente': 0, 'arg': 1, 'ataque': 0.004, 'dura': 0.19, 'volume_db': -17.0, 'soa': 'médio'},
     'mede': {'semente': 0, 'arg': 2, 'ataque': 0.004, 'dura': 0.18, 'volume_db': -18.5, 'soa': 'médio'},
     'morre': {'semente': 0, 'arg': 3, 'ataque': 0.004, 'dura': 0.46, 'volume_db': -15.0, 'soa': 'médio'},
  }},
 {'id': 'portao_de_aco', 'nome': 'portão de aço', 'resumo': 'porta de aço de enrolar que sobe, range e para', 'cena': 'galpão, loja que abre, entrada de alguém', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 70, 'ataque': 0.02, 'dura': 1.35, 'volume_db': -5.0, 'soa': 'forte'},
 {'id': 'encaixe_de_calha', 'resumo': 'peça de metal que encaixa em dois cliques', 'cena': 'instalação, cabo na calha, montagem', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 90, 'arg': 0, 'ataque': 0.004, 'dura': 0.3, 'volume_db': -6.0, 'soa': 'médio'},
     '2': {'semente': 91, 'arg': 1, 'ataque': 0.004, 'dura': 0.3, 'volume_db': -7.0, 'soa': 'médio'},
  }},
 {'id': 'fita_arrancada', 'resumo': 'fita adesiva arrancada do chão num puxão', 'cena': 'tirar uma marca, abrir uma caixa, revelação', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 100, 'ataque': 0.012, 'dura': 0.42, 'volume_db': -5.0, 'soa': 'médio'},
 {'id': 'lapis_risca', 'nome': 'lápis risca', 'resumo': 'lápis riscando papel, três traços compridos', 'cena': 'plano, planta, desenho da solução', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 80, 'ataque': 0.03, 'dura': 1.35, 'volume_db': -5.5, 'soa': 'médio'},
 {'id': 'caminhao_sai', 'nome': 'caminhão sai', 'resumo': 'caminhão que arranca e vai embora', 'cena': 'pátio de carga, entrega, despedida', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 110, 'ataque': 0.02, 'dura': 2.2, 'volume_db': -5.5, 'soa': 'médio'},
 {'id': 'porta_de_van', 'resumo': 'porta de correr de van que fecha', 'cena': 'equipe que vai embora, serviço terminado', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 120, 'ataque': 0.006, 'dura': 0.7, 'volume_db': -3.0, 'soa': 'forte'},
 {'id': 'mordida', 'resumo': 'mordida em coisa de casca, com a segunda mastigada', 'cena': 'comida, roubo de lanche', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 130, 'ataque': 0.02, 'dura': 0.4, 'volume_db': -4.5, 'soa': 'médio'},
 {'id': 'pega_do_prato', 'resumo': 'mão rápida que tira algo do prato, e a louça tine', 'cena': 'roubo de lanche, última fatia', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 140, 'ataque': 0.12, 'dura': 0.35, 'volume_db': -3.0, 'soa': 'forte'},
 {'id': 'plastico_rolando', 'nome': 'plástico rolando', 'resumo': 'bola de plástico-bolha rolando com o vento, no lugar da bola de mato', 'cena': 'duelo, silêncio, lugar vazio', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 150, 'ataque': 0.1, 'dura': 1.5, 'volume_db': -9.0, 'soa': 'fraco'},
 {'id': 'fundo_vento_na_fresta', 'nome': 'fundo de vento na fresta', 'resumo': 'fundo de vento que assobia numa fresta', 'cena': 'faroeste, galpão vazio, silêncio de comédia', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 11, 'ataque': 0.0, 'dura': 6.0, 'volume_db': -22.0, 'soa': 'fraco', 'fundo': True},
]


def bota_com_espora(rng, v):
    """Salto, sola e a rodinha da espora, que tilinta quatro vezes. De 3 em diante, longe."""
    n = S(.9)
    x = np.zeros(n)
    k = (1, 1.07, .95)[v % 3]
    poe(x, modal(S(.3), [(92 * k, .10, 1), (170 * k, .08, .8), (310 * k, .04, .5), (720 * k, .02, .3)], .0012, rng), .01)
    poe(x, modal(S(.2), [(140 * k, .06, .6), (420 * k, .03, .5)], .002, rng), .085, .5)
    poe(x, sopro(rng, S(.12), 500, 3800, .004, .05), .085, .10)
    for j, d in enumerate((.05, .088, .118, .16)):
        poe(x, modal(S(.5), [(3150 * k, .22, 1), (4480 * k, .16, .7), (6230 * k, .10, .5)], .0001, rng, .02), d, .11 * .72 ** j)
    return fecha(no_lugar(x, "escuro", 0, 3.2 if v > 2 else 1.7), .2), .01


def passo_correndo(rng, v):
    x = np.zeros(S(.3))
    k = 1 + .09 * v
    poe(x, modal(S(.2), [(120 * k, .06, 1), (260 * k, .04, .7), (560 * k, .02, .4)], .001, rng), .004)
    poe(x, sopro(rng, S(.1), 700, 5000, .003, .04), .004, .16)
    return fecha(no_lugar(x, "oficina", .4 * (-1) ** v, 1.6)), .004


def saca_do_cinto(rng):
    n = S(.42)
    x = varre(ruido(rng, n, 300, 9000), [(curva(n, (0, 700), (.16, 3600), (.42, 1500)), 2.2, 1)], .05) * curva(n, (0, 0), (.12, 1), (.19, .35), (.42, 0))
    x = u(x) * .5
    poe(x, modal(S(.15), [(1450, .03, 1), (2600, .02, .7), (520, .04, .5)], .0004, rng), .17, .8)
    return fecha(no_lugar(x, "oficina", 0, 1.4)), .12


def trombada(rng):
    x = np.zeros(S(.8))
    poe(x, modal(S(.4), [(78, .22, 1), (128, .16, .9), (215, .10, .6)], .004, rng), .005)
    poe(x, sopro(rng, S(.3), 200, 2200, .004, .16), .005, .35)
    for d in (.09, .15):
        poe(x, modal(S(.2), [(900, .03, .6), (1700, .02, .5)], .0006, rng), d, .25)
    return fecha(no_lugar(x, "oficina", 0, 1.5), .1, 5), .005


def bip_de_sinal(rng, v):
    """Apito de aparelho, sem ruído: (Hz, segundos, quanto cai no caminho)."""
    f, d, desce = ((1175, .07, 0), (1568, .07, 0), (1319, .06, 0), (880, .34, .45))[v]
    t = tempo(S(d + .12))
    ph = 2 * np.pi * np.cumsum(f * (1 - desce * np.clip(t / d, 0, 1))) / SR
    x = (np.sin(ph) + .22 * np.sin(3 * ph)) * np.clip(t / .004, 0, 1) * np.clip((d - t) / .012, 0, 1)
    return fecha(no_lugar(x, "perto", .1, 1.)), .004


def portao_de_aco(rng):
    """Lâminas batendo no trilho, um rangido e a batida no fim do curso."""
    n = S(1.35)
    b = atrito(rng, curva(n, (0, 9), (.35, 24), (.95, 27), (1.2, 10)), curva(n, (0, .5), (.3, 1), (1., .9), (1.2, .2)), .25, .0004)
    x = u(conv(b, modal(S(.25), [(240, .09, .7), (415, .10, 1), (780, .07, .8), (1390, .05, .5), (2350, .03, .3)], .0003, rng, .03)))
    x = x + .10 * u(ruido(rng, n, 120, 1400) * curva(n, (0, 0), (.3, 1), (1., .8), (1.25, 0)))
    range_ = atrito(rng, curva(n, (0, 190), (.4, 330), (.9, 270)), curva(n, (0, 0), (.1, 1), (.5, .5), (.8, 0)), .3)
    x = x + .22 * u(varre(range_, [(1250, 9, 1), (2100, 11, .7)]))
    poe(x, modal(S(.3), [(95, .18, 1), (190, .12, .7)], .003, rng), 1.12, .9)
    return fecha(no_lugar(x, "escuro", 0, 2.6), .2), .02


def encaixe_de_calha(rng, v):
    x = np.zeros(S(.3))
    k = (1, 1.12)[v]
    poe(x, modal(S(.2), [(1180 * k, .04, 1), (2350 * k, .03, .8), (3900 * k, .02, .5), (430 * k, .05, .4)], .0002, rng), .004)
    poe(x, modal(S(.2), [(1600 * k, .03, 1), (3100 * k, .02, .6)], .0002, rng), .034, .6)
    return fecha(no_lugar(x, "oficina", .3, 1.8)), .004


def fita_arrancada(rng):
    n = S(.42)
    e = curva(n, (0, 0), (.012, 1), (.22, .85), (.31, .1), (.42, 0))
    x = papel(rng, n, 2600 * e + 1, 900, 7000, 1.9, (.002, .007)) * e
    x = u(varre(x, [(curva(n, (0, 1100), (.3, 3400)), 1.4, 1)], .35)) + .3 * u(ruido(rng, n, 900, 8000) * e)
    return fecha(no_lugar(x, "oficina", 0, 1.3)), .012


def lapis_risca(rng):
    """Três riscos compridos, com o grão do papel."""
    n = S(1.35)
    f = curva(n, (0, 0), (.05, 1), (.3, .9), (.36, .1), (.42, 1), (.7, .9), (.76, .1), (.82, 1), (1.1, .8), (1.16, .2), (1.3, 0))
    x = ruido(rng, n, 1800, 7500) * f * (1 + .5 * ruido(rng, n, 30, 180)) * .5 + .25 * ruido(rng, n, 300, 900) * f
    return fecha(no_lugar(x, "perto", .1, 1.)), .03


def caminhao_sai(rng):
    n = S(2.2)
    b = atrito(rng, curva(n, (0, 24), (.5, 33), (.8, 27), (1.6, 40), (2.2, 42)), np.ones(n), .12, .0012)
    x = u(varre(b, [(95, 2, 1), (180, 3, .8), (410, 3, .35)], .05)) + .14 * u(ruido(rng, n, 150, 1800))
    x *= curva(n, (0, .5), (.25, 1), (1.2, .7), (2.2, .1))
    return fecha(no_lugar(x, "terraco", -.6, 3.), .3), .02


def porta_de_van(rng):
    x = np.zeros(S(.7))
    poe(x, modal(S(.4), [(88, .16, 1), (165, .13, .9), (290, .08, .6), (620, .04, .35)], .002, rng), .006)
    poe(x, sopro(rng, S(.12), 300, 2600, .003, .05), .006, .3)
    poe(x, modal(S(.15), [(1350, .03, 1), (2500, .02, .6)], .0003, rng), .055, .3)
    return fecha(no_lugar(x, "terraco", .4, 1.8), .1, 4), .006


def mordida(rng):
    n = S(.4)
    x = u(papel(rng, n, curva(n, (0, 0), (.02, 900), (.09, 260), (.16, 0), (.2, 420), (.27, 0)), 700, 3800, 2.6, (.004, .012)))
    poe(x, modal(S(.1), [(330, .03, 1), (690, .02, .5)], .002, rng), .02, .35)
    return fecha(no_lugar(x, "perto", 0, 1.)), .02


def pega_do_prato(rng):
    n = S(.35)
    x = u(ruido(rng, n, 500, 5000) * curva(n, (0, 0), (.10, 1), (.15, .1), (.35, 0))) * .4
    poe(x, modal(S(.25), [(1900, .10, 1), (3300, .07, .6), (5100, .05, .4)], .0002, rng), .12, .45)
    return fecha(no_lugar(x, "perto", 0, 1.1)), .12


def plastico_rolando(rng):
    n = S(1.5)
    e = curva(n, (0, .2), (.4, 1), (1.1, .9), (1.5, 0))
    x = papel(rng, n, 55 * e * (1 + .6 * np.sin(2 * np.pi * 2.6 * tempo(n))), 600, 3200, 2.2, (.004, .012))
    return fecha(no_lugar(x, "oficina", 0, 1.6), .1), .1


def fundo_vento_na_fresta(rng):
    """Seis segundos que emendam: tudo o que muda dá voltas inteiras neles."""
    n = S(6)
    t = tempo(n)
    onda = lambda k, f: np.sin(2 * np.pi * k * t / 6 + f)
    dobro = lambda x: np.tile(x, 2)
    x = varre(dobro(volta(rng, n, 90, 2600, 1)), [(dobro(420 + 150 * onda(1, 0) + 60 * onda(2, 1)), 7, 1.), (dobro(900 + 260 * onda(1, 1.2)), 12, .45)], .06)[n // 2:n // 2 + n]
    y = x * (.62 + .3 * onda(1, -1) + .08 * onda(3, 0))
    return nivela(np.stack([y, np.roll(y, S(.011))])), 0.0
