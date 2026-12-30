"""Fábrica em apuros vista do escritório: o que acontece lá dentro soa abafado, atrás do vidro; o que está na mesa soa limpo. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import curva, modal, papel, poe, ruido, tempo, u
from audio.compor.pecas import S, abafa, atrito, bolha, fecha, nivela, no_lugar, seno, varre, volta

FICHAS=[
 {'id': 'fundo_fabrica', 'nome': 'fundo de fábrica', 'resumo': 'fundo de fábrica atrás do vidro: máquinas de costura e exaustor', 'cena': 'fábrica, oficina, trabalho ao longe', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 1, 'ataque': 0.0, 'dura': 6.0, 'volume_db': -21.0, 'soa': 'fraco', 'fundo': True},
 {'id': 'fundo_correria', 'resumo': 'fundo de muita gente correndo, atrás do vidro', 'cena': 'caos ao fundo, equipe apressada', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 2, 'ataque': 0.0, 'dura': 2.0, 'volume_db': -2.9, 'soa': 'forte', 'fundo': True},
 {'id': 'fundo_carrinho_pesado', 'resumo': 'fundo de carrinho pesado que passa, com uma rodinha que chia', 'cena': 'carga, equipamento levado às pressas', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3, 'ataque': 0.0, 'dura': 2.0, 'volume_db': -19.3, 'soa': 'fraco', 'fundo': True},
 {'id': 'fundo_chiado_de_fumaca', 'nome': 'fundo de chiado de fumaça', 'resumo': 'fundo de equipamento soltando fumaça, com chiado e faíscas', 'cena': 'servidor ou máquina queimando', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 4, 'ataque': 0.0, 'dura': 2.0, 'volume_db': -17.6, 'soa': 'fraco', 'fundo': True},
 {'id': 'raio_na_janela', 'resumo': 'estalo de raio e o trovão que treme a janela', 'cena': 'queda de luz, tempestade', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 5, 'ataque': 0.003, 'dura': 1.6, 'volume_db': -6.8, 'soa': 'forte'},
 {'id': 'energia_cai', 'resumo': 'tudo desliga junto, num tom que desce', 'cena': 'apagão, sistema que cai', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 0, 'ataque': 0.005, 'dura': 0.55, 'volume_db': -7.3, 'soa': 'forte'},
 {'id': 'nobreak_liga', 'resumo': 'chave do nobreak, dois bipes e a energia que volta', 'cena': 'luz de volta, reserva que assume', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 6, 'ataque': 0.004, 'dura': 1.0, 'volume_db': -7.3, 'soa': 'forte'},
 {'id': 'cabo_escapa', 'resumo': 'cabo que escapa da tomada e solta faíscas', 'cena': 'desconexão, fio solto', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 7, 'ataque': 0.004, 'dura': 0.6, 'volume_db': -3.9, 'soa': 'médio'},
 {'id': 'apito_que_desce', 'resumo': 'apito de êmbolo que desce, como queda de desenho animado', 'cena': 'mergulho, tombo, pilha que escorrega', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'mergulho': {'semente': 8, 'arg': 0, 'ataque': 0.0, 'dura': 0.74, 'volume_db': -10.8, 'soa': 'médio'},
     'escorrega': {'semente': 9, 'arg': 1, 'ataque': 0.0, 'dura': 0.97, 'volume_db': -9.0, 'soa': 'forte'},
  }},
 {'id': 'cabo_encaixa', 'resumo': 'conector que encaixa em dois cliques, com duas notas de «voltou»', 'cena': 'reconexão, conserto que deu certo', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 9, 'ataque': 0.004, 'dura': 0.7, 'volume_db': -5.4, 'soa': 'médio'},
 {'id': 'carretel_de_pesca', 'resumo': 'linha de pesca que desce, catraca por catraca', 'cena': 'golpe por e-mail, isca que chega', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 10, 'ataque': 0.0, 'dura': 1.0, 'volume_db': -0.5, 'soa': 'médio'},
 {'id': 'cadeira_de_rodinhas', 'resumo': 'cadeira de escritório que desliza sobre as rodinhas', 'cena': 'chegada apressada no escritório', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 11, 'ataque': 0.02, 'dura': 0.6, 'volume_db': -8.3, 'soa': 'forte'},
 {'id': 'tesourada', 'resumo': 'tesoura grande que fecha num corte só', 'cena': 'corte do perigo, interrupção', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 12, 'ataque': 0.088, 'dura': 0.6, 'volume_db': -1.7, 'soa': 'forte'},
 {'id': 'papel_cai', 'resumo': 'folha solta que cai e pousa', 'cena': 'documento cortado, papel que some', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 13, 'ataque': 0.3, 'dura': 0.6, 'volume_db': 0.0, 'soa': 'médio'},
 {'id': 'caneca_vira', 'resumo': 'caneca esbarrada que vira na mesa', 'cena': 'acidente com café', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 14, 'ataque': 0.004, 'dura': 0.7, 'volume_db': -3.6, 'soa': 'forte'},
 {'id': 'cafe_derrama', 'nome': 'café derrama', 'resumo': 'café que corre pela mesa e chia no teclado', 'cena': 'notebook molhado', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 15, 'ataque': 0.02, 'dura': 1.1, 'volume_db': 0.0, 'soa': 'médio'},
 {'id': 'aparece', 'resumo': '«póp» de alguém que aparece, em cinco alturas', 'cena': 'cabeças que surgem, itens que aparecem', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 0, 'arg': 0, 'ataque': 0.004, 'dura': 0.3, 'volume_db': -1.0, 'soa': 'forte'},
     '2': {'semente': 0, 'arg': 1, 'ataque': 0.004, 'dura': 0.3, 'volume_db': 0.0, 'soa': 'forte'},
     '3': {'semente': 0, 'arg': 2, 'ataque': 0.004, 'dura': 0.3, 'volume_db': 0.0, 'soa': 'forte'},
     '4': {'semente': 0, 'arg': 3, 'ataque': 0.004, 'dura': 0.3, 'volume_db': -3.5, 'soa': 'forte'},
     '5': {'semente': 0, 'arg': 4, 'ataque': 0.004, 'dura': 0.3, 'volume_db': -3.5, 'soa': 'forte'},
  }},
 {'id': 'notebook_desliza', 'resumo': 'notebook que desliza pela mesa: um sai, o outro entra', 'cena': 'troca de equipamento, substituição', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'sai': {'semente': 17, 'arg': 0, 'ataque': 0.05, 'dura': 0.5, 'volume_db': -2.8, 'soa': 'forte'},
     'entra': {'semente': 18, 'arg': 1, 'ataque': 0.05, 'dura': 0.5, 'volume_db': 0.0, 'soa': 'forte'},
  }},
 {'id': 'caneca_pousa', 'resumo': 'caneca cheia posta de volta na mesa', 'cena': 'cuidado, café devolvido', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 19, 'ataque': 0.004, 'dura': 0.5, 'volume_db': -0.5, 'soa': 'forte'},
 {'id': 'onda_de_papel', 'resumo': 'onda de envelopes que cresce e invade', 'cena': 'muitas mensagens, trabalho acumulado', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 20, 'ataque': 0.05, 'dura': 1.7, 'volume_db': -2.0, 'soa': 'forte'},
 {'id': 'placa_na_mola', 'resumo': 'plaquinha que salta numa mola e balança', 'cena': 'aviso que aparece, piada', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 0, 'ataque': 0.004, 'dura': 0.6, 'volume_db': -0.5, 'soa': 'forte'},
 {'id': 'mensagem_chega', 'resumo': 'aviso de mensagem nova; da 1 à 6, uma escada de notas em Dó', 'cena': 'mensagens que se acumulam, vendas que chegam', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 0, 'arg': 0, 'ataque': 0.003, 'dura': 0.4, 'volume_db': -4.0, 'soa': 'forte'},
     '2': {'semente': 0, 'arg': 1, 'ataque': 0.003, 'dura': 0.4, 'volume_db': -7.9, 'soa': 'forte'},
     '3': {'semente': 0, 'arg': 2, 'ataque': 0.003, 'dura': 0.4, 'volume_db': -5.2, 'soa': 'forte'},
     '4': {'semente': 0, 'arg': 3, 'ataque': 0.003, 'dura': 0.4, 'volume_db': -3.3, 'soa': 'forte'},
     '5': {'semente': 0, 'arg': 4, 'ataque': 0.003, 'dura': 0.4, 'volume_db': -5.8, 'soa': 'forte'},
     '6': {'semente': 0, 'arg': 5, 'ataque': 0.003, 'dura': 0.4, 'volume_db': -2.9, 'soa': 'forte'},
  }},
 {'id': 'caneta_risca', 'resumo': 'ponta de caneta que encosta e risca o papel', 'cena': 'assinatura, corte de um gasto, decisão', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 30, 'ataque': 0.003, 'dura': 0.6, 'volume_db': 0.0, 'soa': 'médio'},
 {'id': 'pilha_range', 'resumo': 'pilha que range e inclina atrás do vidro, cada vez mais tensa', 'cena': 'coisa prestes a cair, esforço para segurar', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 31, 'arg': 0, 'ataque': 0.05, 'dura': 0.75, 'volume_db': -4.2, 'soa': 'forte'},
     '2': {'semente': 32, 'arg': 1, 'ataque': 0.05, 'dura': 0.65, 'volume_db': -2.4, 'soa': 'forte'},
     '3': {'semente': 33, 'arg': 2, 'ataque': 0.05, 'dura': 0.55, 'volume_db': -4.3, 'soa': 'forte'},
  }},
 {'id': 'parafuso_cai', 'resumo': 'parafusinho que cai na mesa, com o «plim» e dois quiques', 'cena': 'detalhe que muda tudo, silêncio quebrado', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     '1': {'semente': 40, 'arg': 0, 'ataque': 0.004, 'dura': 1.6, 'volume_db': 0.0, 'soa': 'forte'},
     '2': {'semente': 41, 'arg': 1, 'ataque': 0.004, 'dura': 0.9, 'volume_db': 0.0, 'soa': 'forte'},
     '3': {'semente': 42, 'arg': 2, 'ataque': 0.004, 'dura': 0.9, 'volume_db': 0.0, 'soa': 'médio'},
  }},
 {'id': 'parafuso_rola', 'resumo': 'parafusinho que roda na mesa até parar', 'cena': 'espera depois de um susto', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 44, 'ataque': 0.0, 'dura': 0.8, 'volume_db': -2.4, 'soa': 'médio'},
 {'id': 'colchao_cai', 'nome': 'colchão cai', 'resumo': 'colchão que cai longe, fofo e pesado', 'cena': 'queda macia, atrás do vidro', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 50, 'ataque': 0.006, 'dura': 0.7, 'volume_db': 0.0, 'soa': 'forte'},
 {'id': 'penas_no_ar', 'resumo': 'só o ar e as penas de uma queda sem barulho', 'cena': 'desabamento fofo, travesseiros', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 51, 'ataque': 0.1, 'dura': 1.6, 'volume_db': -9.5, 'soa': 'médio'},
 {'id': 'pousa_e_quica', 'resumo': 'coisa redonda que cai no macio e quica', 'cena': 'mascote que pousa, bola no colchão', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 0, 'ataque': 0.004, 'dura': 0.8, 'volume_db': -4.0, 'soa': 'forte'},
]


def _vidro(x, lado=0., dist=2.6, corte=1700, denso=3):
    """O som do outro lado do vidro."""
    return fecha(abafa(no_lugar(x, 'oficina', lado, dist), corte), .08, denso)


def fundo_fabrica(rng):
    """Laço de 6 s."""
    n = S(6)
    t = tempo(n)
    y = np.stack([volta(rng, n, 60, 420), volta(rng, n, 60, 420)]) * 0.1 + 0.05 * np.sin(2 * np.pi * 60 * t) + 0.03 * np.sin(2 * np.pi * 120 * t)
    z = np.zeros(n + S(0.1))
    for a, q in ((0.3, 18), (2.2, 26), (4.4, 14)):
        for i in range(q):
            poe(z, modal(S(0.05), [(320, 0.02, 1), (760, 0.012, 0.6)], 0.0008, rng), a + i * 0.052, rng.uniform(0.5, 0.8))
    z[:S(0.1)] += z[n:]
    return (nivela(abafa(y + 0.12 * z[:n], 1100)), 0.0)


def fundo_correria(rng):
    """Laço de 2 s."""
    n = S(2)
    z = np.zeros(n + S(0.3))
    for p in range(5):
        for i in range(8):
            poe(z, modal(S(0.16), [(rng.uniform(90, 140), 0.06, 1), (rng.uniform(260, 420), 0.04, 0.7), (rng.uniform(800, 1300), 0.015, 0.4)], 0.0014, rng), (i * 0.25 + p * 0.049) % 2, rng.uniform(0.4, 0.9))
    z[:S(0.3)] += z[n:]
    return (nivela(abafa(np.stack([z[:n], np.roll(z[:n], 300)]), 1700)), 0.0)


def fundo_carrinho_pesado(rng):
    """Laço de 2 s."""
    n = S(2)
    t = tempo(n)
    z = volta(rng, n, 70, 500) * (0.75 + 0.25 * np.sin(2 * np.pi * 4 * t)) * 0.3
    g = np.clip(np.sin(2 * np.pi * 1.5 * t), 0, 1) ** 3
    z = z + 0.1 * g * np.sin(2 * np.pi * 1450 * t + 2.2 * np.sin(2 * np.pi * 3 * t))
    return (nivela(abafa(np.stack([z, z]), 1900)), 0.0)


def fundo_chiado_de_fumaca(rng):
    """Laço de 2 s."""
    n = S(2)
    z = volta(rng, n, 900, 5000) * 0.2
    for i in range(16):
        poe(z, ruido(rng, S(0.03), 1200, 8000) * np.exp(-tempo(S(0.03)) / 0.006), rng.uniform(0.02, 1.9), rng.uniform(0.2, 0.7))
    return (nivela(abafa(np.stack([z, z]), 2600)), 0.0)


def raio_na_janela(rng):
    n = S(1.6)
    x = np.zeros(n)
    poe(x, ruido(rng, S(0.12), 500, 9000) * np.exp(-tempo(S(0.12)) / 0.018), 0.003, 0.7)
    m = S(1.5)
    poe(x, ruido(rng, m, 35, 320) * curva(m, (0, 0), (0.03, 1), (0.3, 0.55), (0.6, 0.7), (1.5, 0)), 0.02, 0.55)
    return (fecha(abafa(no_lugar(x, 'oficina', -0.6, 3), 3200, 2), 0.3, 3), 0.003)


def energia_cai(rng):
    n = S(0.55)
    f = curva(n, (0, 440), (0.45, 55))
    y = sum((seno(f * k, n) / k for k in (1, 2, 3, 4))) * curva(n, (0, 0), (0.01, 1), (0.35, 0.6), (0.5, 0))
    return (fecha(no_lugar(y, 'loja', 0, 1.3), 0.05), 0.005)


def nobreak_liga(rng):
    n = S(1.0)
    x = np.zeros(n)
    poe(x, modal(S(0.2), [(140, 0.1, 1), (320, 0.06, 0.7), (900, 0.03, 0.4)], 0.001, rng), 0.004, 0.9)
    for t0, f in ((0.02, 1046.5), (0.14, 1568.0)):
        m = S(0.1)
        poe(x, seno(f, m) * curva(m, (0, 0), (0.004, 1), (0.08, 0.8), (0.1, 0)), t0, 0.5)
    m = S(0.7)
    poe(x, seno(curva(m, (0, 60), (0.35, 240), (0.7, 240)), m) * curva(m, (0, 0), (0.2, 0.5), (0.7, 0)), 0.05, 0.35)
    return (fecha(no_lugar(x, 'loja', -0.2, 1.3), 0.15), 0.004)


def cabo_escapa(rng):
    n = S(0.6)
    x = np.zeros(n)
    poe(x, modal(S(0.12), [(1100, 0.03, 1), (2300, 0.02, 0.8), (400, 0.05, 0.7)], 0.0003, rng), 0.004)
    for i in range(10):
        poe(x, ruido(rng, S(0.02), 1500, 9000) * np.exp(-tempo(S(0.02)) / 0.004), 0.03 + i * 0.035 + rng.uniform(0, 0.02), rng.uniform(0.2, 0.6))
    return (_vidro(x, -0.5, 1.6, 3200), 0.004)


def apito_que_desce(rng, v):
    """De êmbolo, com um tremor leve; o segundo desce mais."""
    a, b, d = ((1650, 520, .62), (1300, 330, .85))[v]
    n = S(d + .12)
    m = S(d)
    e = curva(m, (0, 0), (.03, 1), (d - .05, .85), (d, 0))
    h = curva(m, (0, a), (d, b)) * (1 + .012 * np.sin(2 * np.pi * 6.5 * tempo(m)))
    x = np.zeros(n)
    poe(x, (seno(h, m) + .10 * seno(2 * h, m)) * e + ruido(rng, m, 800, 4000) * e * .02, 0)
    return fecha(no_lugar(x, 'loja', 0, 1.4), .05), .0


def cabo_encaixa(rng):
    n = S(0.7)
    x = np.zeros(n)
    for t0, g in ((0.004, 1.0), (0.045, 0.7)):
        poe(x, modal(S(0.1), [(950, 0.03, 1), (2100, 0.02, 0.7), (330, 0.05, 0.8)], 0.0004, rng), t0, g)
    for t0, f in ((0.09, 784.0), (0.19, 1046.5)):
        m = S(0.25)
        t = tempo(m)
        poe(x, np.sin(2 * np.pi * f * t) * np.clip(t / 0.004, 0, 1) * np.exp(-t / 0.07), t0, 0.5)
    return (fecha(abafa(no_lugar(x, 'oficina', -0.4, 1.6), 4200), 0.1), 0.004)


def carretel_de_pesca(rng):
    n = S(1.0)
    x = np.zeros(n)
    for i in range(30):
        poe(x, modal(S(0.03), [(1700 + 20 * i, 0.008, 1), (3100, 0.006, 0.5)], 0.0002, rng), i * 0.031, 0.35 + 0.3 * (i % 4 == 0))
    return (fecha(abafa(no_lugar(x, 'oficina', 0.6, 1.6), 3800), 0.08), 0.0)


def cadeira_de_rodinhas(rng):
    n = S(0.6)
    x = np.zeros(n)
    m = S(0.42)
    poe(x, ruido(rng, m, 150, 1800) * curva(m, (0, 0), (0.05, 1), (0.36, 0.8), (0.42, 0)), 0, 0.12)
    for i in range(12):
        poe(x, modal(S(0.05), [(rng.uniform(300, 700), 0.02, 1)], 0.0006, rng), i * 0.034, rng.uniform(0.2, 0.5))
    return (_vidro(x, -0.4, 1.8, 2200), 0.02)


def tesourada(rng):
    n = S(0.6)
    x = np.zeros(n)
    m = S(0.09)
    f = curva(m, (0, 2600), (0.09, 5200))
    poe(x, varre(ruido(rng, m, 1500, 9000), [(f, 8, 1)], 0.05) * curva(m, (0, 0.2), (0.08, 1), (0.09, 0.4)), 0, 0.22)
    poe(x, modal(S(0.4), [(1900, 0.12, 1), (3150, 0.1, 0.8), (4700, 0.05, 0.5), (700, 0.05, 0.6)], 0.0002, rng), 0.088, 0.9)
    return (fecha(no_lugar(x, 'loja', 0.5, 1.4), 0.1, 3), 0.088)


def papel_cai(rng):
    n = S(0.6)
    m = S(0.35)
    x = np.zeros(n)
    poe(x, papel(rng, m, curva(m, (0, 60), (0.2, 260), (0.35, 0))), 0, 0.6)
    poe(x, modal(S(0.1), [(300, 0.04, 1), (800, 0.02, 0.6)], 0.001, rng), 0.3, 0.35)
    return (fecha(abafa(no_lugar(x, 'loja', 0.3, 1.4), 4500), 0.1), 0.3)


def caneca_vira(rng):
    n = S(0.7)
    x = np.zeros(n)
    for t0, g, k in ((0.004, 0.8, 1), (0.12, 1.0, 0.94), (0.27, 0.45, 1.05), (0.36, 0.25, 1.08)):
        poe(x, modal(S(0.3), [(1250 * k, 0.12, 1), (2480 * k, 0.09, 0.8), (3900 * k, 0.05, 0.5), (420, 0.05, 0.6)], 0.0003, rng), t0, g)
    return (fecha(no_lugar(x, 'loja_perto', -0.5, 0.8), 0.1, 3), 0.004)


def cafe_derrama(rng):
    n = S(1.1)
    x = np.zeros(n)
    m = S(0.9)
    poe(x, varre(ruido(rng, m, 300, 6000), [(curva(m, (0, 2200), (0.9, 600)), 2, 1)], 0.05) * curva(m, (0, 0), (0.03, 1), (0.3, 0.45), (0.9, 0)), 0, 0.14)
    for i in range(14):
        b = bolha(rng.uniform(400, 1200), 0.12)
        poe(x, b / np.abs(b).max(), rng.uniform(0.02, 0.8), rng.uniform(0.08, 0.3))
    for i in range(7):
        poe(x, ruido(rng, S(0.02), 1500, 9000) * np.exp(-tempo(S(0.02)) / 0.003), 0.35 + 0.07 * i, rng.uniform(0.15, 0.35))
    return (fecha(no_lugar(x, 'loja_perto', -0.2, 0.8), 0.1), 0.02)


def aparece(rng, v):
    k = (1, 1.12, 1.26, 1.5, 1.68)[v]
    b = bolha(330 * k, 0.22, 0.9, 0.12)
    x = np.zeros(S(0.3))
    poe(x, b / np.abs(b).max(), 0.003)
    return (fecha(no_lugar(x, 'loja', (0, -0.6, 0.6, -0.3, 0.3)[v], 1.2), 0.05), 0.004)


def notebook_desliza(rng, v):
    n = S(0.5)
    m = S(0.42)
    f = curva(m, (0, 700), (0.42, 2300)) if v else curva(m, (0, 2300), (0.42, 600))
    x = np.zeros(n)
    poe(x, varre(ruido(rng, m, 300, 7000), [(f, 3, 1)], 0.05) * curva(m, (0, 0), (0.12, 1), (0.42, 0)), 0, 0.4)
    v and poe(x, modal(S(0.1), [(280, 0.05, 1), (700, 0.03, 0.7)], 0.001, rng), 0.36, 0.5)
    return (fecha(no_lugar(x, 'loja_perto', 0.3, 0.8), 0.06), 0.05)


def caneca_pousa(rng):
    n = S(0.5)
    x = np.zeros(n)
    poe(x, modal(S(0.35), [(1400, 0.16, 1), (2750, 0.1, 0.6), (330, 0.06, 0.9)], 0.0006, rng), 0.004)
    return (fecha(no_lugar(x, 'loja_perto', -0.5, 0.8), 0.1), 0.004)


def onda_de_papel(rng):
    n = S(1.7)
    m = S(1.6)
    x = papel(rng, n, curva(n, (0, 150), (1.2, 1500), (1.6, 100)), 900, 6000)
    x = u(x) * 0.8 + u(ruido(rng, n, 120, 900)) * 0.25 * curva(n, (0, 0), (1.2, 1), (1.6, 0))
    return (_vidro(x, -0.2, 1.8, 3000, 2), 0.05)


def placa_na_mola(rng):
    n = S(0.6)
    t = tempo(n)
    f = 190 * (1 + 0.55 * np.exp(-t / 0.12) * np.sin(2 * np.pi * 13 * t))
    y = sum((seno(f * k, n) / k ** 1.2 for k in (1, 2, 3, 5))) * np.clip(t / 0.004, 0, 1) * np.exp(-t / 0.14)
    return (fecha(no_lugar(y, 'loja', 0.5, 1.4), 0.06), 0.004)


def mensagem_chega(rng, v):
    """Escada em Dó."""
    f = (1046.5, 1174.7, 1318.5, 1568.0, 1760.0, 2093.0)[v]
    n = S(0.4)
    t = tempo(n)
    y = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) * np.exp(-t / 0.03)) * np.clip(t / 0.003, 0, 1) * np.exp(-t / 0.07)
    return (fecha(no_lugar(y, 'loja', -0.6 + 0.22 * v, 1.4), 0.06), 0.003)


def caneta_risca(rng):
    n = S(0.6)
    m = S(0.5)
    x = np.zeros(n)
    poe(x, modal(S(0.05), [(1600, 0.012, 1), (700, 0.02, 0.7)], 0.0004, rng), 0.003, 0.6)
    poe(x, ruido(rng, m, 1800, 7000) * curva(m, (0, 0), (0.03, 0.8), (0.3, 0.5), (0.5, 0)) * (0.7 + 0.3 * np.sin(2 * np.pi * 23 * tempo(m))), 0.02, 0.1)
    return (fecha(no_lugar(x, 'loja_perto', 0.2, 0.6), 0.05), 0.003)


def pilha_range(rng, v):
    d = (0.6, 0.5, 0.4)[v]
    n = S(d + 0.15)
    m = S(d)
    h = curva(m, (0, 55 + 15 * v), (d, 105 + 25 * v))
    y = atrito(rng, h, curva(m, (0, 0.3), (d * 0.7, 1), (d, 0.2)), 0.16)
    y = varre(y, [(420 + 60 * v, 5, 1), (980 + 90 * v, 7, 0.7), (1900, 8, 0.3)], 0.08)
    x = np.zeros(n)
    poe(x, u(y), 0)
    return (_vidro(x, 0, 1.8, 2300), 0.05)


def parafuso_cai(rng, v):
    g = (1, 0.5, 0.28)[v]
    n = S(1.6 if v == 0 else 0.9)
    x = np.zeros(n)
    f = 2093.0 * (1, 1.02, 1.04)[v]
    poe(x, modal(n - S(0.01), [(f, 1.1 if v == 0 else 0.5, 1), (f * 2.76, 0.5, 0.45), (f * 5.4, 0.18, 0.2), (f * 0.502, 0.2, 0.25)], 0.0002, rng, 0.001), 0.004)
    poe(x, modal(S(0.08), [(380, 0.03, 1), (900, 0.02, 0.6)], 0.0006, rng), 0.004, 0.4)
    return (fecha(no_lugar(x, 'loja_perto', 0.4, 0.8), 0.15) * g, 0.004)


def parafuso_rola(rng):
    n = S(0.8)
    x = np.zeros(n)
    t0, p = (0.0, 0.045)
    while t0 < 0.7:
        poe(x, modal(S(0.05), [(2093 * rng.uniform(0.97, 1.03), 0.03, 1), (4400, 0.012, 0.5)], 0.0002, rng), t0, 0.5 * np.exp(-t0 / 0.3))
        t0 += p
        p *= 1.09
    return (fecha(no_lugar(x, 'loja_perto', 0.45, 0.8), 0.1), 0.0)


def colchao_cai(rng):
    n = S(0.7)
    x = np.zeros(n)
    poe(x, modal(S(0.4), [(62, 0.22, 1), (118, 0.14, 0.9), (230, 0.08, 0.6)], 0.004, rng), 0.004)
    poe(x, ruido(rng, S(0.35), 150, 1800) * np.exp(-tempo(S(0.35)) / 0.07), 0.006, 0.12)
    return (_vidro(x, -0.7, 2.0, 2600, 8), 0.006)


def penas_no_ar(rng):
    """A pilha desaba sem barulho: só ar e pena."""
    n = S(1.6)
    y = np.zeros((2, n))
    for lado in (-0.5, 0.5):
        m = S(1.5)
        z = varre(ruido(rng, m, 250, 4500), [(curva(m, (0, 500), (0.4, 1300), (1.5, 700)), 1.6, 1)], 0.05) * curva(m, (0, 0), (0.25, 1), (0.7, 0.45), (1.5, 0))
        w = np.zeros(n)
        poe(w, z, 0.02)
        y += no_lugar(w, 'loja', lado, 1.6)
    return (fecha(y, 0.3), 0.1)


def pousa_e_quica(rng):
    b = bolha(210, 0.3, -0.35, 0.16)
    x = np.zeros(S(0.8))
    c = bolha(300, 0.2, 0.5, 0.1)
    poe(x, b / np.abs(b).max(), 0.003)
    poe(x, c / np.abs(c).max(), 0.22, 0.5)
    return (fecha(no_lugar(x, 'loja', 0, 1.2), 0.06), 0.004)
