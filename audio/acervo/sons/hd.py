"""Os sons de «Como funciona um HD?»: encaixe seco, virada de velocidade, motor, parafuso, braço, queda e volta da fita. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar.
Os dois canais são quase iguais: foram feitos para o alto-falante do celular. Os que têm nota aceitam outra: encaixe_seco(rng, "leve", "C4")."""
import numpy as np

from audio.base import sinal as B
from audio.base.sinal import SR, conv, pulso, ruido, tempo
from audio.compor.instrumentos import chip, hz, midi
from audio.compor.pecas import S, fecha

FICHAS=[
 {'id': 'encaixe_seco', 'nome': 'encaixe seco', 'resumo': 'peça de metal que entra no lugar: baque, estalo e um bipe curto, em três pesos', 'cena': 'remontagem, passo a passo, peça que encaixa', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'leve': {'semente': 1, 'arg': 'leve', 'ataque': 0.002, 'dura': 0.07, 'volume_db': -2.0, 'soa': 'forte'},
     'medio': {'semente': 2, 'arg': 'medio', 'ataque': 0.002, 'dura': 0.08, 'volume_db': -2.3, 'soa': 'forte'},
     'pesado': {'semente': 3, 'arg': 'pesado', 'ataque': 0.002, 'dura': 0.1, 'volume_db': -2.4, 'soa': 'forte'},
  }},
 {'id': 'dobra_2x', 'nome': 'virada de velocidade', 'resumo': 'varrida curta que sobe e acaba em duas notas de videogame', 'cena': 'a velocidade dobra, muda a fase, aparece um selo', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 4, 'ataque': 0.25, 'dura': 0.37, 'volume_db': -8.0, 'soa': 'forte'},
 {'id': 'pio_freio', 'nome': 'pio de videogame', 'resumo': 'um pio curto; vários, cada vez mais graves e espaçados, são uma freada', 'cena': 'a cena freia, contagem, câmera lenta', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 5, 'ataque': 0.001, 'dura': 0.055, 'volume_db': -12.6, 'soa': 'médio'},
 {'id': 'motor_puxa', 'nome': 'puxada de motor', 'resumo': 'nota grave que nasce num toque e escorrega: uma bobina puxando', 'cena': 'motor passo a passo, ímã, máquina lenta', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 6, 'ataque': 0.002, 'dura': 0.35, 'volume_db': -8.5, 'soa': 'forte'},
 {'id': 'parafuso_aperta', 'nome': 'parafuso apertado', 'resumo': 'volta curta de chave no metal, com um tom no fim', 'cena': 'montagem, conserto de bancada', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 7, 'ataque': 0.001, 'dura': 0.09, 'volume_db': -3.3, 'soa': 'forte'},
 {'id': 'braco_pula', 'nome': 'salto do braço', 'resumo': 'tique seco e mínimo de uma peça leve que muda de lugar', 'cena': 'braço de HD, ponteiro, máquina que procura', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 8, 'ataque': 0.001, 'dura': 0.03, 'volume_db': -1.5, 'soa': 'médio'},
 {'id': 'vento_camera', 'nome': 'vento de câmera', 'resumo': 'sopro curto da câmera que passa', 'cena': 'mergulho, aproximação rápida, passagem de câmera', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 9, 'ataque': 0.3, 'dura': 0.6, 'volume_db': -11.0, 'soa': 'médio'},
 {'id': 'ar_fino', 'nome': 'ar fino', 'resumo': 'sopro baixinho e contínuo de um vão estreito', 'cena': 'peça que flutua, visão de muito perto, pausa', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 10, 'ataque': 0.0, 'dura': 2.5, 'volume_db': -20.8, 'soa': 'fraco'},
 {'id': 'toque_agudo', 'nome': 'toque fino', 'resumo': 'uma nota aguda e limpa, como um copo tocado de leve', 'cena': 'algo minúsculo aparece, comparação de tamanho', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 11, 'ataque': 0.002, 'dura': 0.75, 'volume_db': -9.1, 'soa': 'forte'},
 {'id': 'trava_rampa', 'nome': 'peça que estaciona', 'resumo': 'deslize curto que acaba numa trava', 'cena': 'peça volta para o descanso, gaveta, encaixe de segurança', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 12, 'ataque': 0.171, 'dura': 0.25, 'volume_db': -1.8, 'soa': 'forte'},
 {'id': 'raspa_metal', 'nome': 'raspada no metal', 'resumo': 'raspada áspera de metal contra metal', 'cena': 'estrago, risco, defeito', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 13, 'ataque': 0.002, 'dura': 0.52, 'volume_db': -9.1, 'soa': 'médio'},
 {'id': 'baque_queda', 'nome': 'baque de queda', 'resumo': 'baque grave de objeto pesado que cai, com um estalo', 'cena': 'queda de aparelho, batida', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 14, 'ataque': 0.002, 'dura': 0.3, 'volume_db': -1.8, 'soa': 'forte'},
 {'id': 'rebobina', 'nome': 'fita que volta', 'resumo': 'notas correndo para trás, que acabam numa parada', 'cena': 'a cena volta no tempo, recomeço', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 15, 'ataque': 0.605, 'dura': 1.0, 'volume_db': -6.4, 'soa': 'forte'},
 {'id': 'acorde_chega', 'nome': 'acorde que chega', 'resumo': 'acorde ao contrário, que cresce e corta', 'cena': 'antes da virada, volta ao começo', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 16, 'ataque': 0.0, 'dura': 1.0, 'volume_db': -6.5, 'soa': 'forte'},
 {'id': 'giro_motor', 'nome': 'fundo de motor girando', 'resumo': 'fundo de motor elétrico pequeno, em volta fechada; aceita curva de velocidade', 'cena': 'computador ligado, HD, máquina por perto', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 17, 'ataque': 0.0, 'dura': 4.0, 'volume_db': -11.5, 'soa': 'fraco', 'fundo': True},
]

# segundos de cada peso, e de onde a onde o baque desce, em Hz
DURA = dict(leve=.070, medio=.080, pesado=.100)
GRAVE = dict(leve=(130, 72), medio=(120, 56), pesado=(105, 45))
ATAQUE = .002


def _mono(x):
    return np.stack([x] * 2)


def _some(n, t60, fim=.012):
    """Queda e saída suave: acaba em zero dentro da duração dita."""
    t, b = tempo(n), S(fim)
    e = np.exp(-6.91 * t / t60)
    e[n - b:] *= .5 + .5 * np.cos(np.linspace(0, np.pi, b))
    return e


def _desliza(de, ate, n, em):
    """Fase de um tom que vai de `de` a `ate` Hz em `em` segundos e fica lá."""
    p = np.clip(tempo(n) / em, 0, 1)
    return 2 * np.pi * np.cumsum(de * (ate / de) ** (1 - (1 - p) ** 2)) / SR


def encaixe_seco(rng, peso="medio", nota="A3", bipe="E6"):
    """Peça de metal que entra no lugar. nota = onde o tom que sobe de 150 Hz pousa; bipe = nota do acorde perto de 1.400 Hz onde o bipe de 2.000 pousa."""
    d = DURA[peso]
    n, f = S(d), float(hz(midi(nota)))
    a, b = GRAVE[peso]
    sobe = np.minimum(1, tempo(n) / ATAQUE)
    baque = np.tanh(1.6 * np.sin(_desliza(a, b, n, d * .7))) / np.tanh(1.6) * _some(n, d * .9)
    ph = _desliza(150, f, n, .028)
    tom = (np.sin(ph) + .50 * np.sin(2 * ph) + .33 * np.sin(3 * ph) + .20 * np.sin(4 * ph)) * _some(n, d * 1.6)
    q = _some(n, d * .5) * np.sin(_desliza(2000, float(hz(midi(bipe))), n, .035))
    m = S(.012)
    e = np.zeros(n)
    e[:m] = conv(ruido(rng, m, 2500, 11000), pulso(.0001)) * np.exp(-tempo(m) / .0022)
    e /= np.abs(e).max()
    x = baque + .80 * tom + .26 * q + .55 * e
    return fecha(np.stack([x * sobe] * 2), fim=.008, denso=7), ATAQUE


def dobra_2x(rng, notas=("E5", "A5")):
    """O 2x: 250 ms de sopro que cresce, discreto, e um pip de duas notas no tempo."""
    sobe, d1, d2 = .250, .045, .075
    n = S(sobe + d1 + d2)
    x = np.zeros(n)
    k = S(sobe)
    r = np.linspace(0, 1, k)
    x[:k] = ruido(rng, k, 900, 5200) * r ** 2.6 * .075 * np.clip((1 - r) / .03, 0, 1)
    for t, d, nota, g in ((sobe, d1, notas[0], .8), (sobe + d1, d2, notas[1], 1.)):
        y = chip("pulso", nota, d, g, rng, dict(duty=.25, cai=3, fica=.35))
        a = S(t)
        x[a:a + len(y)] += y[:n - a] / .16 * .6
    return fecha(np.stack([x] * 2), fim=.010), sobe


def pio_freio(rng, nota="A5", d=.055):
    """Um pio de videogame. Vários, cada vez mais graves e mais espaçados, são uma freada."""
    return fecha(_mono(chip("pulso", nota, d, .8, rng, dict(duty=.25, cai=3, fica=.3))), fim=.012), .001


def _toque(nota, d, partes, t60, ataque=.002):
    """Soma de parciais (múltiplo, ganho) numa nota, com queda e fim em zero."""
    n = S(d); t = np.arange(n) / SR; f = float(hz(midi(nota)))
    return sum(g * np.sin(2 * np.pi * f * k * t) * np.exp(-6.91 * t / (t60 / k ** .5)) for k, g in partes) * np.minimum(1, t / ataque)


def motor_puxa(rng, nota="A2", puxa=.25):
    """Uma nota por passo: um clique quando a bobina acende, a subida enquanto puxa e o patamar quando o ímã chega."""
    d = puxa + .10; n = S(d); t = np.arange(n) / SR; f = float(hz(midi(nota))); u = np.clip(t / puxa, 0, 1); ph = 2 * np.pi * np.cumsum(f * 2 ** (-(1 - u ** 2) * 7 / 12)) / SR
    x = sum(g * np.sin(k * ph) for k, g in ((1, 1), (2, .8), (3, .55), (4, .42), (5, .3), (6, .22), (8, .12))) * (.35 + .65 * u ** 1.5) * np.minimum(1, t / .004) * np.clip((d - t) / .09, 0, 1)
    m = S(.02); x[:m] += B.ruido(rng, m, 1500, 7000) * np.exp(-np.arange(m) / SR / .004) * .5; return fecha(_mono(np.tanh(x)), fim=.02), .002


def parafuso_aperta(rng, nota="E4"):
    x = np.zeros(S(.09))
    for a, g in ((0, 1.), (.030, .6), (.058, .75)): m = min(S(.028), len(x) - S(a)); t = np.arange(m) / SR; x[S(a):S(a) + m] += g * (B.ruido(rng, m, 2500, 9000) * np.exp(-t / .0028) * .8 + np.sin(2 * np.pi * float(hz(midi(nota))) * 2 * t) * np.exp(-t / .012) * 1.1)
    return fecha(_mono(x), fim=.008, denso=4), .001


def braco_pula(rng):
    n = S(.03); t = np.arange(n) / SR; return fecha(_mono((B.ruido(rng, n, 1500, 8000) * .5 + np.sin(2 * np.pi * 2350 * t)) * np.exp(-t / .005)), fim=.006, denso=4), .001


def vento_camera(rng, d=.6):
    """Ruído em sino, com o brilho no meio dele."""
    n = S(d); u = np.linspace(0, 1, n); s = np.sin(np.pi * u); return fecha(_mono(B.ruido(rng, n, 900, 4500) * s ** 2 * .7 + B.ruido(rng, n, 6000, 15000) * s ** 4), fim=.03), d / 2


def ar_fino(rng, d=2.5):
    n = S(d); t = np.arange(n) / SR; return fecha(_mono(B.ruido(rng, n, 3500, 10000) * np.clip(t / .2, 0, 1) * np.clip((d - t) / .35, 0, 1) * (1 + .25 * np.sin(2 * np.pi * 2 * t))), fim=.05), 0.


def toque_agudo(rng): return fecha(_mono(_toque("A6", .75, ((1, 1), (2, .35), (3.01, .12), (.5, .25)), .60)), fim=.08), .002


def trava_rampa(rng):
    a = .17; n = S(.25); k = S(a); x = np.zeros(n); u = np.linspace(0, 1, k); x[:k] = B.ruido(rng, k, 1200, 5000) * u ** 2 * .22 * np.clip((1 - u) / .06, 0, 1)
    m = n - k; t = np.arange(m) / SR; x[k:] = (B.ruido(rng, m, 1500, 8000) * np.exp(-t / .003) * .8 + np.sin(2 * np.pi * 880 * t) * np.exp(-t / .018) + .7 * np.sin(2 * np.pi * 330 * t) * np.exp(-t / .02)) * 1.; return fecha(_mono(x), fim=.01, denso=3), a + .001


def _risco(rng, d=.055, f=1.):
    n = S(d); t = np.arange(n) / SR; x = sum(g * np.sin(2 * np.pi * q * f * t + 2.5 * np.sin(2 * np.pi * 190 * t)) for q, g in ((1210, 1), (1870, .7), (2930, .6), (4350, .4))) + B.ruido(rng, n, 2000, 9000) * .8; return x * np.minimum(1, t / .002) * np.exp(-t / .020) * np.clip((d - t) / .01, 0, 1)


def raspa_metal(rng):
    x = np.zeros(S(.5) + S(.02))
    for i in range(8): y = _risco(rng, f=1.12 - .03 * i) * (1 - .06 * i); a = S(.0625 * i); x[a:a + len(y)] += y[:len(x) - a]
    return fecha(_mono(x), fim=.01, denso=3), .002


def baque_queda(rng, d=.30):
    """A queda: o baque pesado sem bipe, com a carcaça batendo."""
    n = S(d); t = np.arange(n) / SR; g = np.tanh(4 * np.sin(2 * np.pi * np.cumsum(42 + 80 * np.exp(-t / .035)) / SR)) * np.exp(-t / .085)
    c = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / z) for f, a, z in ((233, .8, .06), (587, .6, .045), (911, .55, .035), (1433, .4, .025))) + B.ruido(rng, n, 500, 6000) * np.exp(-t / .014) * .7
    return fecha(_mono((g + c) * np.minimum(1, t / .0015)), fim=.05, denso=7), .002


def rebobina(rng):
    """A raspada e o baque de trás para a frente: os riscos se fecham até 0,60 s, o baque é sugado ali, e o resto sobe até 1 s."""
    x = np.zeros(S(1.)); b = baque_queda(rng)[0][0][::-1]
    for i in range(8): y = _risco(rng, f=.80 + .05 * i)[::-1] * (.35 + .06 * i); a = S(.075 * i); x[a:a + len(y)] += y
    a = S(.605) - len(b); x[a:a + len(b)] += b * 1.1; k = len(x) - S(.60); u = np.linspace(0, 1, k); ph = 2 * np.pi * np.cumsum(220 * 4 ** u) / SR
    x[-k:] += (np.sin(ph) + .5 * np.sin(2 * ph) + .3 * np.sin(3 * ph)) * .28 * u ** .7 * np.clip((1 - u) / .06, 0, 1); return fecha(_mono(x), fim=.02, denso=2), .605


def acorde_chega(rng):
    n = S(1.); t = np.arange(n) / SR; return fecha(_mono(sum(g * np.sin(2 * np.pi * float(hz(midi(q))) * t + i) for i, (q, g) in enumerate((("A2", .8), ("E3", .7), ("A3", .8), ("C4", .7), ("E4", .7), ("A4", .6), ("C5", .4), ("A5", .3), ("E6", .15)))) * t ** 2 * (1 + .15 * np.sin(2 * np.pi * 8 * t))), fim=.03), 0.


def giro_motor(rng, dur=4., passo=0, vel=1.):
    """O motor de fundo, em volta fechada: a altura nunca muda (lá 2). O que sobe e desce com a velocidade é o ritmo das pulsações, o brilho e o volume.
    passo = quantas vezes a velocidade foi cortada ao meio, e vel = a força dela (0 a 1): um número, ou uma lista com um valor a cada 0,01 s de `dur`, que deve ser um número inteiro de segundos.
    Todas as frequências são inteiras e o ruído é periódico em `dur`: por isso ele dá a volta sem emenda."""
    n, q = S(dur), S(dur) * 100 // SR
    t_, eixo = np.arange(n) / SR, np.arange(0, dur, .01)[:q]
    k, vel = (np.broadcast_to(np.asarray(v, float), q) for v in (passo, vel))
    liso = lambda v, j=6: np.convolve(np.tile(v, 3), np.ones(j) / j, "same")[len(v):2 * len(v)]
    curva = lambda v: np.interp(t_, np.arange(0, dur + .01, .01)[:q + 1], np.append(v, v[0]))
    f = np.fft.rfftfreq(n, 1 / SR)
    W = np.fft.rfft(rng.standard_normal(n))
    def faixa(a, b): y = np.fft.irfft(W / np.sqrt(1 + (a / np.maximum(f, 1)) ** 4) / np.sqrt(1 + (f / b) ** 4), n); return y / y.std()
    v, som = curva(liso(vel)), np.zeros(n)
    for i, g in enumerate((1, .7, .6, .5, .42, .36, .30, .25, .2, .16), 1):
        som += g * np.sin(2 * np.pi * 110 * i * t_ + i * i) * v ** (.4 + .22 * i)
    ruido_ = faixa(500, 1800) * v ** 1.2 * .5 + faixa(1800, 6000) * v ** 2.2 * .35
    pulsa = np.zeros(n)
    for p in range(11):
        w = curva(liso((k == p).astype(float)))
        r = 2. ** (5 - p)
        fase = np.mod(r * t_, 1) if r >= 1 else np.zeros(n)
        pulsa += w * (1 - min(.75, .12 * p + .15) * (1 - np.exp(-fase * 5)) / (1 - np.exp(-5)))
    x = (som * .5 + ruido_) * pulsa
    return _mono(x / np.abs(x).max() * .5), 0.
