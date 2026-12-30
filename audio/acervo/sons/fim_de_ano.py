"""Fim de expediente e plantão: interruptores, telefone fixo, susto da turma, pesadelos de T.I., relojoaria e fogos. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import SR, curva, modal, papel, poe, ruido, sopro, tempo, u
from audio.compor.pecas import S, abafa, bolha, caixinha, fecha, nivela, no_lugar, seno, varre, volta

FICHAS=[
 {'id': 'interruptor', 'resumo': 'interruptor de parede que apaga uma fileira de luz; da 1 à 4, cada vez mais grave', 'cena': 'fim de expediente, fileiras de luz que apagam', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 10, 'arg': 0, 'ataque': 0.003, 'dura': 0.4, 'volume_db': -1.1, 'soa': 'forte'},
     '2': {'semente': 11, 'arg': 1, 'ataque': 0.003, 'dura': 0.4, 'volume_db': -1.4, 'soa': 'forte'},
     '3': {'semente': 12, 'arg': 2, 'ataque': 0.003, 'dura': 0.4, 'volume_db': -1.0, 'soa': 'médio'},
     '4': {'semente': 13, 'arg': 3, 'ataque': 0.003, 'dura': 0.4, 'volume_db': 0.0, 'soa': 'médio'},
  }},
 {'id': 'telefone_fixo', 'resumo': 'telefone fixo de campainha, com dois sinos e o fone pulando no gancho', 'cena': 'ligação de última hora, chamada que ninguém quer atender', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'perto': {'semente': 20, 'arg': 0, 'ataque': 0.004, 'dura': 1.0, 'volume_db': -3.0, 'soa': 'forte'},
     'longe': {'semente': 21, 'arg': 1, 'ataque': 0.004, 'dura': 1.0, 'volume_db': -2.1, 'soa': 'forte'},
  }},
 {'id': 'notebook_abre', 'resumo': 'tampa de notebook que abre, e duas notinhas acordam', 'cena': 'alguém se prepara para trabalhar', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 31, 'ataque': 0.004, 'dura': 0.75, 'volume_db': -5.6, 'soa': 'forte'},
 {'id': 'trena', 'resumo': 'fita de trena que corre: puxada, ou voltando até bater', 'cena': 'medir uma parede, preparo, recolher a ferramenta', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'puxa': {'semente': 40, 'arg': 0, 'ataque': 0.002, 'dura': 0.75, 'volume_db': 0.0, 'soa': 'forte'},
     'volta': {'semente': 41, 'arg': 1, 'ataque': 0.162, 'dura': 0.75, 'volume_db': 0.0, 'soa': 'forte'},
  }},
 {'id': 'lupa_desce', 'resumo': 'lente que desce com um clique e um brilho limpo', 'cena': 'olhar de perto, detalhe que aparece', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 50, 'ataque': 0.004, 'dura': 0.9, 'volume_db': -1.5, 'soa': 'forte'},
 {'id': 'balao_estoura', 'nome': 'balão estoura', 'resumo': 'balão de festa que estoura e murcha', 'cena': 'susto no silêncio, fim de festa', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 60, 'ataque': 0.003, 'dura': 0.8, 'volume_db': 0.0, 'soa': 'forte'},
 {'id': 'pulo_de_susto', 'resumo': 'turma inteira pula de susto e cai quase junto', 'cena': 'susto em grupo', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 61, 'ataque': 0.004, 'dura': 0.6, 'volume_db': 0.0, 'soa': 'forte'},
 {'id': 'fone_do_gancho', 'resumo': 'fone tirado do gancho de um telefone fixo', 'cena': 'atender uma ligação', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 70, 'ataque': 0.004, 'dura': 0.5, 'volume_db': 0.0, 'soa': 'forte'},
 {'id': 'viva_voz', 'nome': 'viva-voz', 'resumo': 'botão do viva-voz, com o chiado do alto-falante que abre', 'cena': 'todos escutam a ligação', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 80, 'ataque': 0.004, 'dura': 0.9, 'volume_db': -3.0, 'soa': 'forte'},
 {'id': 'telas_de_erro', 'resumo': 'janelas de erro que se empilham na tela, cada vez mais depressa', 'cena': 'pesadelo de computador, sistema que trava', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 0, 'ataque': 0.004, 'dura': 1.0, 'volume_db': -3.2, 'soa': 'forte'},
 {'id': 'monstro_de_cabos', 'resumo': 'monte de cabos que se arrasta e rosna como eletricidade', 'cena': 'pesadelo de rede, bagunça de fios', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 91, 'ataque': 0.35, 'dura': 1.0, 'volume_db': -1.5, 'soa': 'forte'},
 {'id': 'maca_correndo', 'resumo': 'maca que corre sobre rodinhas, e o monitor que apita e fica reto', 'cena': 'urgência de hospital, computador que não volta', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 92, 'ataque': 0.02, 'dura': 1.0, 'volume_db': -10.9, 'soa': 'médio'},
 {'id': 'fundo_relojoaria', 'nome': 'fundo de relojoaria', 'resumo': 'fundo de loja com muitos relógios, cada um no seu passo', 'cena': 'relojoaria, espera, loja quieta', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 100, 'ataque': 0.0, 'dura': 4.0, 'volume_db': -6.1, 'soa': 'médio', 'fundo': True},
 {'id': 'cuco', 'resumo': 'portinha e o canto do relógio cuco, em três alturas', 'cena': 'hora cheia, relojoaria, tempo que acabou', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 110, 'arg': 0, 'ataque': 0.03, 'dura': 0.75, 'volume_db': -5.4, 'soa': 'forte'},
     '2': {'semente': 111, 'arg': 1, 'ataque': 0.03, 'dura': 0.75, 'volume_db': -3.7, 'soa': 'forte'},
     '3': {'semente': 112, 'arg': 2, 'ataque': 0.03, 'dura': 0.75, 'volume_db': -7.1, 'soa': 'forte'},
  }},
 {'id': 'bilhete_na_mesa', 'resumo': 'papel posto na mesa, com uma batidinha de dedo', 'cena': 'bilhete, orçamento, recado entregue', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 120, 'ataque': 0.18, 'dura': 0.5, 'volume_db': 0.0, 'soa': 'médio'},
 {'id': 'cadeira_de_praia', 'resumo': 'cadeira de alumínio que se abre sozinha e bate no chão', 'cena': 'férias adiadas, piada de verão', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 130, 'ataque': 0.004, 'dura': 0.8, 'volume_db': -1.7, 'soa': 'forte'},
 {'id': 'gelo_derrete', 'resumo': 'saco de gelo que vira água', 'cena': 'espera longa, festa que esfriou', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 131, 'ataque': 0.004, 'dura': 0.7, 'volume_db': -5.7, 'soa': 'forte'},
 {'id': 'suspiro_da_turma', 'resumo': 'várias pessoas soltam o ar juntas, sem voz', 'cena': 'alívio ou decepção em grupo', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 132, 'ataque': 0.06, 'dura': 0.9, 'volume_db': -5.3, 'soa': 'forte'},
 {'id': 'fogo_de_artificio', 'nome': 'fogo de artifício', 'resumo': 'fogo de artifício ao longe, com o estouro abafado e a chuva de faísca', 'cena': 'virada do ano, comemoração', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 140, 'arg': 0, 'ataque': 0.004, 'dura': 1.5, 'volume_db': -3.7, 'soa': 'forte'},
     '2': {'semente': 141, 'arg': 1, 'ataque': 0.004, 'dura': 1.5, 'volume_db': -1.5, 'soa': 'forte'},
     '3': {'semente': 142, 'arg': 2, 'ataque': 0.004, 'dura': 1.5, 'volume_db': -5.5, 'soa': 'forte'},
  }},
 {'id': 'janelas_acendem', 'resumo': 'onze janelas que acendem de baixo para cima, numa escada de notas em Sol', 'cena': 'prédio que acende, itens ligados um a um', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 150, 'ataque': 0.02, 'dura': 2.1, 'volume_db': -16.3, 'soa': 'médio'},
]


def interruptor(rng, v):
    """Cada vez mais grave, com o relé da fileira ao longe."""
    k = (1.12, 1.04, 0.96, 0.88)[v]
    x = np.zeros(S(0.4))
    poe(x, modal(S(0.12), [(1450 * k, 0.03, 1), (2600 * k, 0.02, 0.8), (420 * k, 0.05, 0.9), (210 * k, 0.06, 0.6)], 0.0004, rng), 0.003)
    poe(x, modal(S(0.1), [(1900 * k, 0.02, 0.6), (3300 * k, 0.012, 0.4)], 0.0002, rng), 0.026, 0.7)
    poe(x, modal(S(0.25), [(150 * k, 0.16, 1), (300 * k, 0.1, 0.6), (640, 0.04, 0.35)], 0.0012, rng), 0.05, 0.5)
    return (fecha(no_lugar(x, 'escuro', 0.2 * v - 0.3, 1.5), 0.06), 0.003)


def telefone_fixo(rng, v):
    """Martelinho entre dois sinos, Ré e Sol, e o fone pulando no gancho."""
    n = S(1.0 if v < 2 else 0.9)
    x = np.zeros(n)
    t, k = (0.0, 0)
    while t < 0.52:
        f = (1174.7, 1568.0)[k % 2]
        poe(x, modal(S(0.42), [(f, 0.3, 1), (f * 2.74, 0.14, 0.45), (f * 5.2, 0.05, 0.16)], 0.0003, rng, 0.001), 0.004 + t, rng.uniform(0.8, 1))
        t += (1 + 0.05 * rng.standard_normal()) / 23
        k += 1
    for d in (0, 0.13, 0.26, 0.39):
        poe(x, modal(S(0.12), [(230, 0.05, 1), (480, 0.04, 0.8), (1100, 0.02, 0.5)], 0.0008, rng), 0.004 + d, 0.55)
    return (fecha(no_lugar(x, 'escuro' if v else 'loja', (-0.1, 0.5, 0.0)[v], (1.0, 3.2, 1.2)[v]), 0.12, 3), 0.004)


def notebook_abre(rng):
    n = S(0.75)
    x = np.zeros(n)
    poe(x, modal(S(0.1), [(800, 0.03, 1), (1700, 0.02, 0.6), (3100, 0.01, 0.4)], 0.0004, rng), 0.004, 0.8)
    poe(x, sopro(rng, S(0.2), 900, 4000, 0.05, 0.12), 0.02, 0.05)
    for f, t0 in ((987.8, 0.22), (1480.0, 0.32)):
        m = S(0.4)
        t = tempo(m)
        poe(x, (np.sin(2 * np.pi * f * t) + 0.2 * np.sin(4 * np.pi * f * t)) * np.clip(t / 0.004, 0, 1) * np.exp(-t / 0.1), t0, 0.45)
    return (fecha(no_lugar(x, 'escuro', -0.3, 1.2), 0.1), 0.004)


def trena(rng, v):
    """Na volta a fita corre mais e bate."""
    d = 0.16 if v else 0.2
    n = S(0.75)
    x = np.zeros(n)
    m = S(d)
    f = curva(m, (0, 1500), (d, 3800) if v else (d, 2600))
    z = varre(ruido(rng, m, 900, 9000), [(f, 7, 1), (f * 1.9, 9, 0.6)], 0.05)
    g = 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * np.cumsum(curva(m, (0, 90), (d, 190))) / SR))
    poe(x, u(z * g * curva(m, (0, 0.2), (d * 0.8, 1), (d, 0.8))), 0.002, 0.55)
    if v:
        poe(x, modal(S(0.4), [(620, 0.09, 1), (1480, 0.07, 1), (2750, 0.05, 0.8), (4200, 0.03, 0.5), (240, 0.08, 0.9)], 0.0002, rng), 0.002 + d, 1.3)
        return (fecha(no_lugar(x, 'loja', -0.5, 1.2), 0.1, 3), 0.002 + d)
    poe(x, modal(S(0.25), [(2100, 0.1, 1), (3300, 0.07, 0.6)], 0.0002, rng), 0.002 + d, 0.5)
    return (fecha(no_lugar(x, 'escuro', -0.4, 1.2), 0.1), 0.002)


def lupa_desce(rng):
    n = S(0.9)
    x = np.zeros(n)
    poe(x, modal(S(0.1), [(1800, 0.03, 1), (3100, 0.02, 0.7)], 0.0003, rng), 0.004, 0.6)
    for f, g, t60 in ((2349, 1, 0.7), (3520, 0.5, 0.5), (4699, 0.35, 0.35)):
        poe(x, modal(S(0.8), [(f, t60, g)], 0.0004, rng, 0.001), 0.03, 0.6)
    return (fecha(no_lugar(x, 'escuro', 0.2, 1.1), 0.2), 0.004)


def balao_estoura(rng):
    n = S(0.8)
    x = np.zeros(n)
    poe(x, ruido(rng, S(0.12), 300, 9000) * np.exp(-tempo(S(0.12)) / 0.022), 0.003, 1.0)
    poe(x, modal(S(0.2), [(170, 0.07, 1.2), (390, 0.05, 1), (900, 0.03, 0.8)], 0.0006, rng), 0.003, 1.2)
    m = S(0.32)
    poe(x, seno(curva(m, (0, 900), (0.3, 420)), m) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 46 * tempo(m)))) * curva(m, (0, 0), (0.04, 0.3), (0.3, 0)), 0.1, 0.25)
    return (fecha(no_lugar(x, 'escuro', 0.5, 1.6), 0.15, 9), 0.003)


def pulo_de_susto(rng):
    n = S(0.6)
    x = np.zeros(n)
    for i in range(16):
        poe(x, modal(S(0.2), [(rng.uniform(80, 150), 0.08, 1), (rng.uniform(220, 420), 0.05, 0.7), (rng.uniform(700, 1400), 0.02, 0.35)], 0.0014, rng), 0.004 + (0 if i < 4 else rng.uniform(0, 0.11)), rng.uniform(0.4, 1))
    return (fecha(no_lugar(x, 'escuro', 0, 2.2), 0.1, 3), 0.004)


def fone_do_gancho(rng):
    n = S(0.5)
    x = np.zeros(n)
    for t0, k, g in ((0.004, 1, 1), (0.055, 1.3, 0.6), (0.12, 0.8, 0.35)):
        poe(x, modal(S(0.2), [(360 * k, 0.05, 1), (820 * k, 0.04, 0.9), (1750 * k, 0.02, 0.6), (1175, 0.22, 0.18)], 0.0005, rng), t0, g)
    return (fecha(no_lugar(x, 'escuro', 0, 0.9), 0.1), 0.004)


def viva_voz(rng):
    n = S(0.9)
    x = np.zeros(n)
    poe(x, modal(S(0.14), [(300, 0.06, 1), (950, 0.03, 0.9), (2100, 0.015, 0.5)], 0.0006, rng), 0.004)
    m = S(0.8)
    poe(x, ruido(rng, m, 500, 3500) * curva(m, (0, 0), (0.03, 1), (0.12, 0.45), (0.7, 0)), 0.07, 0.05)
    m = S(0.12)
    poe(x, seno(1175.0, m) * curva(m, (0, 0), (0.006, 1), (0.1, 0)), 0.08, 0.22)
    return (fecha(no_lugar(x, 'escuro', 0, 0.9), 0.2), 0.004)


def telas_de_erro(rng):
    n = S(1.0)
    x = np.zeros(n)
    for i, (t0, f) in enumerate(((0.0, 392), (0.22, 370), (0.4, 415), (0.54, 349), (0.65, 440), (0.75, 330), (0.84, 466))):
        m = S(0.17)
        t = tempo(m)
        poe(x, sum((np.sign(np.sin(2 * np.pi * f * q * t)) * g for q, g in ((1, 0.6), (1.06, 0.5)))) * curva(m, (0, 0), (0.004, 1), (0.12, 0.8), (0.16, 0)), t0, 0.5 + 0.07 * i)
    return (fecha(no_lugar(caixinha(x, 300, 5000), 'escuro', 0, 1.2), 0.02), 0.004)


def monstro_de_cabos(rng):
    n = S(1.0)
    t = tempo(n)
    ph = 2 * np.pi * np.cumsum(curva(n, (0, 55), (0.35, 70), (0.6, 112), (1.0, 78))) / SR
    z = sum((np.sin(k * ph + 0.8 * np.sin(2 * np.pi * 31 * t)) / k ** 0.7 for k in range(1, 22))) * curva(n, (0, 0.12), (0.33, 0.2), (0.42, 1), (0.9, 0.8), (1.0, 0))
    y = u(z) + 0.35 * u(varre(ruido(rng, n, 200, 6000), [(curva(n, (0, 500), (0.4, 2200), (1, 700)), 4, 1)], 0.05)) * curva(n, (0, 0.5), (0.35, 1), (1.0, 0.2))
    for i in range(14):
        poe(y, ruido(rng, S(0.02), 1500, 9000) * np.exp(-tempo(S(0.02)) / 0.004), 0.35 + rng.uniform(0, 0.55), rng.uniform(0.05, 0.16))
    return (fecha(no_lugar(y, 'escuro', 0, 1.3), 0.04, 4), 0.35)


def maca_correndo(rng):
    n = S(1.0)
    x = np.zeros(n)
    for i in range(26):
        poe(x, modal(S(0.06), [(rng.uniform(500, 900), 0.02, 1), (rng.uniform(1800, 2600), 0.012, 0.6)], 0.0004, rng), i * 0.036 + rng.uniform(0, 0.01), rng.uniform(0.2, 0.5))
    for t0, d in ((0.02, 0.09), (0.24, 0.09), (0.44, 0.09), (0.6, 0.38)):
        m = S(d)
        poe(x, seno(988.0, m) * curva(m, (0, 0), (0.005, 1), (d - 0.02, 1), (d, 0)), t0, 0.42)
    return (fecha(no_lugar(x, 'escuro', 0, 1.2), 0.02), 0.02)


def fundo_relojoaria(rng):
    """Laço de 4 s: cada relógio fecha a volta no seu passo."""
    n = S(4)
    y = np.zeros((2, n + S(0.3)))
    for i, (q, lado, g) in enumerate(((8, -0.6, 1.0), (16, 0.7, 0.45), (12, -0.1, 0.5), (20, 0.4, 0.28), (10, -0.8, 0.4), (28, 0.1, 0.16))):
        for k in range(q):
            a = (k + 0.13 * i) * 4 / q % 4
            h = 1.08 if k % 2 else 0.92
            b = (620 + 290 * i) * h
            z = modal(S(0.12), [(b, 0.035, 1), (b * 2.2, 0.02, 0.6), (b * 3.9, 0.01, 0.35)], 0.0003, rng)
            for c, p in ((0, (1 - lado) / 2), (1, (1 + lado) / 2)):
                poe(y[c], z, a, g * p ** 0.5)
    y[:, :S(0.3)] += y[:, n:]
    ar = np.stack([volta(rng, n, 150, 900), volta(rng, n, 150, 900)])
    return (nivela(y[:, :n] + 0.006 * ar), 0.0)


def cuco(rng, v):
    """Portinha e o «cu-co» de fole."""
    k = (1, 1.335, 0.749)[v]
    n = S(0.75)
    x = np.zeros(n)
    poe(x, modal(S(0.08), [(900, 0.02, 1), (1900, 0.012, 0.6)], 0.0004, rng), 0.004, 0.35)
    for f, t0, d in ((784 * k, 0.03, 0.16), (659 * k, 0.27, 0.24)):
        m = S(d)
        t = tempo(m)
        e = curva(m, (0, 0), (0.02, 1), (d * 0.7, 0.8), (d, 0))
        poe(x, (np.sin(2 * np.pi * f * t) + 0.16 * np.sin(4 * np.pi * f * t) + 0.05 * np.sin(6 * np.pi * f * t)) * e + ruido(rng, m, f * 0.9, f * 3) * e * 0.05, t0, 0.8)
    return (fecha(no_lugar(x, 'loja', (-0.5, 0.4, 0.1)[v], 1.6), 0.1), 0.03)


def bilhete_na_mesa(rng):
    n = S(0.5)
    x = np.zeros(n)
    m = S(0.2)
    poe(x, papel(rng, m, curva(m, (0, 300), (0.1, 500), (0.2, 0))), 0, 0.5)
    poe(x, modal(S(0.15), [(260, 0.05, 1), (620, 0.04, 0.8), (1500, 0.02, 0.4)], 0.001, rng), 0.18, 0.8)
    return (fecha(no_lugar(x, 'loja_perto', -0.2, 0.8), 0.1), 0.18)


def cadeira_de_praia(rng):
    n = S(0.8)
    x = np.zeros(n)
    poe(x, modal(S(0.2), [(1300, 0.07, 1), (2400, 0.05, 0.7), (3900, 0.03, 0.4), (500, 0.05, 0.7)], 0.0003, rng), 0.004, 0.8)
    m = S(0.12)
    poe(x, ruido(rng, m, 300, 3000) * curva(m, (0, 0), (0.03, 1), (0.12, 0)), 0.05, 0.16)
    for t0, g in ((0.35, 1.0), (0.5, 0.4)):
        poe(x, modal(S(0.2), [(180, 0.07, 1), (420, 0.05, 0.9), (1250, 0.05, 0.6), (2300, 0.03, 0.4)], 0.0008, rng), t0, g)
    return (fecha(no_lugar(x, 'loja', -0.6, 1.4), 0.1, 3), 0.004)


def gelo_derrete(rng):
    n = S(0.7)
    x = np.zeros(n)
    m = S(0.3)
    poe(x, varre(ruido(rng, m, 300, 7000), [(curva(m, (0, 2600), (0.3, 700)), 2.5, 1)], 0.05) * curva(m, (0, 0), (0.015, 1), (0.1, 0.5), (0.3, 0)), 0.004, 0.18)
    for i in range(9):
        b = bolha(rng.uniform(500, 1500), 0.12)
        poe(x, b / np.abs(b).max(), 0.05 + rng.uniform(0, 0.4), rng.uniform(0.1, 0.35))
    return (fecha(no_lugar(x, 'loja', 0.6, 1.4), 0.1), 0.004)


def suspiro_da_turma(rng):
    n = S(0.9)
    y = np.zeros((2, n))
    for i in range(6):
        m = S(0.75)
        f = curva(m, (0, rng.uniform(1100, 1700)), (0.75, rng.uniform(400, 650)))
        z = varre(ruido(rng, m, 250, 5000), [(f, 3, 1), (f * 2.3, 4, 0.4)], 0.03) * curva(m, (0, 0), (0.08, 1), (0.35, 0.5), (0.75, 0))
        w = np.zeros(n)
        poe(w, z, rng.uniform(0, 0.08))
        y += no_lugar(w, 'loja', rng.uniform(-0.9, 0.9), rng.uniform(1.2, 2))
    return (fecha(y, 0.1), 0.06)


def fogo_de_artificio(rng, v):
    n = S(1.5)
    x = np.zeros(n)
    k = (1, 0.86, 1.14)[v]
    poe(x, ruido(rng, S(0.35), 60, 900) * np.exp(-tempo(S(0.35)) / 0.06), 0.004, 0.55)
    poe(x, modal(S(0.6), [(72 * k, 0.35, 1.2), (140 * k, 0.22, 1), (310 * k, 0.1, 0.6)], 0.002, rng), 0.004, 1.0)
    for i in range(70):
        poe(x, modal(S(0.03), [(rng.uniform(2000, 5500), 0.008, 1)], 0.0002, rng), 0.12 + rng.beta(1.2, 2.6) * 1.1, rng.uniform(0.03, 0.13))
    return (fecha(no_lugar(abafa(x, 4200, 2), 'terraco', (-0.8, 0.7, 0)[v], 6), 0.3, 3), 0.004)


def janelas_acendem(rng):
    """Relés e uma escada em Sol."""
    n = S(2.1)
    y = np.zeros((2, n))
    for i, f in enumerate((392, 440, 494, 587, 659, 784, 880, 988, 1175, 1319, 1568)):
        x = np.zeros(S(0.7))
        poe(x, modal(S(0.08), [(1000, 0.02, 1), (2300, 0.012, 0.5)], 0.0004, rng), 0.002, 0.25)
        poe(x, modal(S(0.6), [(f, 0.4, 1), (f * 2, 0.2, 0.3), (f * 3.01, 0.1, 0.1)], 0.0008, rng, 0.001), 0.004, 0.5)
        w = np.zeros(n)
        poe(w, x, 0.02 + i * 0.165)
        y += no_lugar(w, 'loja', (-0.7, 0.6, 0)[i % 3], 2)
    return (fecha(y, 0.2), 0.02)
