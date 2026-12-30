"""Peças de que os efeitos do acervo são feitos: lugares, atrito, bolha, alto-falante, laços e acabamento."""
import numpy as np

from audio.base.sinal import SR, conv, convolve, pulso, sala, tempo, u

LUGARES = {  # tempo de eco (s), tamanho (m), quanto de cauda
    "estudio": (.36, (7.6, 6.4, 3.2), .20),
    "perto": (.20, (7.6, 6.4, 3.2), .09),
    "escuro": (.95, (9.5, 8.2, 4.4), .30),   # tela preta: sala maior, só para ela
    "praia": (.16, (24, 19, 13), .04),
    "loja": (.34, (6.2, 5.2, 2.8), .20),
    "loja_perto": (.22, (6.2, 5.2, 2.8), .10),
    "loja_noite": (.42, (6.2, 5.2, 2.8), .24),
    "terraco": (.22, (19, 15, 11), .06),
    "oficina": (.55, (7.2, 6.0, 3.2), .26),
    "recepcao": (.50, (8.0, 7.0, 3.4), .24),
}


def no_lugar(x, lugar, lado=0.0, dist=1.2, semente=5):
    rt, tam, dif = LUGARES[lugar]
    return convolve(x, sala((lado, dist), rt, tam, semente, dif))


def fecha(x, fim=.03, denso=0.0, grave=True):
    """Pico em −3 dBFS, pontas sem estalo. `denso` segura a ponta do golpe para o corpo se ouvir. Abaixo de 45 Hz só há
    peso morto, e ele sai; grave=False o deixa, como nos efeitos feitos antes dessa regra."""
    n, b = x.shape[1], int(fim * SR)
    if grave:
        f = np.fft.rfftfreq(2 * n, 1 / SR)
        x = np.fft.irfft(np.fft.rfft(x, 2 * n) / np.sqrt(1 + (45 / np.maximum(f, .1)) ** 4))[:, :n]
    if denso:
        x = np.tanh(x / np.abs(x).max() * 10 ** (denso / 20))
    x[:, :24] *= np.linspace(0, 1, 24)
    x[:, n - b:] *= .5 + .5 * np.cos(np.linspace(0, np.pi, b))
    return x * (10 ** (-3 / 20) / np.abs(x).max())


def S(seg):
    return int(round(seg * SR))


def varre(x, picos, seco=0.0, passo=256, jan=1024):
    """Ressonâncias que andam: picos = [(Hz ao longo do tempo, Q, ganho)], cada um curva ou número."""
    n = len(x)
    w = np.sqrt(np.hanning(jan + 1)[:jan])
    y = np.zeros(n + 2 * jan)
    z = np.pad(x, (jan, jan))
    f = np.maximum(np.fft.rfftfreq(jan * 2, 1 / SR), 1)
    for a in range(0, n + jan, passo):
        i = min(max(a - jan // 2, 0), n - 1)
        g = np.full(len(f), seco, complex)
        for hz, q, k in picos:
            h = hz[i] if np.ndim(hz) else hz
            g += (k[i] if np.ndim(k) else k) / (1 + 1j * q * (f / h - h / f))
        s = np.fft.irfft(np.fft.rfft(z[a:a + jan] * w, jan * 2) * g)[:jan]
        y[a:a + jan] += s * w
    return y[jan:jan + n] * 2 * passo / jan


def atrito(rng, hz, forca, irregular=.10, pico=.00025):
    """Prende e solta: um puxãozinho por volta, com o tempo e a força de cada um tremendo."""
    n = len(hz)
    lento = np.interp(np.arange(n), np.linspace(0, n, max(4, n // 900)), rng.standard_normal(max(4, n // 900)))
    fase = np.cumsum(hz * (1 + irregular * .6 * lento)) / SR
    bate = np.where(np.diff(np.floor(fase), prepend=0) > 0)[0]
    bate = np.clip(bate + (rng.standard_normal(len(bate)) * irregular * .25 * SR / hz[bate]).astype(int), 0, n - 1)
    x = np.zeros(n)
    x[bate] = forca[bate] * np.clip(1 + irregular * 2.2 * rng.standard_normal(len(bate)), .15, 2)
    return conv(x, pulso(pico))


def bolha(f, dur, sobe=.22, t60=.13, entra=.002, terceira=0.0):
    """Membrana mole: o tom sobe enquanto a bolha fecha."""
    t = tempo(S(dur))
    ph = 2 * np.pi * np.cumsum(f * (1 + sobe * (1 - np.exp(-t / .035)) - sobe * .75)) / SR
    x = np.sin(ph) * np.exp(-6.91 * t / t60) + .30 * np.sin(1.59 * ph) * np.exp(-6.91 * t / (t60 * .4))
    if terceira:
        x = x + terceira * np.sin(2.3 * ph) * np.exp(-6.91 * t / (t60 * .25))
    return x * np.minimum(1, t / entra)


def caixinha(x, grave=520, agudo=6500):
    """Alto-falante de celular: sem grave, três ressonâncias, um pouco de esforço."""
    f = np.fft.rfftfreq(2 * len(x), 1 / SR)
    g = 1 / np.sqrt(1 + (grave / np.maximum(f, 1)) ** 6) / np.sqrt(1 + (f / agudo) ** 6)
    for a, q, d in ((900, 2.5, 1.0), (2300, 3.5, .9), (3700, 4, .6)):
        g *= 1 + d / (1 + (q * (f / a - a / np.maximum(f, 1))) ** 2)
    return u(np.fft.irfft(np.fft.rfft(np.tanh(1.5 * u(x)), 2 * len(x)) * g)[:len(x)])


def volta(rng, n, lo, hi, ordem=2):
    """Ruído que emenda em si mesmo: sorteado na volta inteira."""
    f = np.fft.rfftfreq(n, 1 / SR)
    g = 1 / np.sqrt(1 + (lo / np.maximum(f, .1)) ** (2 * ordem)) / np.sqrt(1 + (f / hi) ** (2 * ordem))
    x = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * g, n)
    return x / x.std()


def nivela(x):
    return x * (10 ** (-3 / 20) / np.abs(x).max())


def seno(f, n):
    """Seno de n amostras, com a frequência parada ou em curva."""
    return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(f, n)) / SR)


def abafa(x, corte=1500, ordem=4):
    """O som do outro lado de um vidro ou de uma parede: sem agudo."""
    n = x.shape[-1]
    f = np.fft.rfftfreq(2 * n, 1 / SR)
    return np.fft.irfft(np.fft.rfft(x, 2 * n) / np.sqrt(1 + (f / corte) ** ordem), 2 * n)[..., :n]


def zumbido(rng, base, tabela, seg, ar, faixa_ar):
    n = S(seg)
    t = tempo(n)
    out = np.zeros((2, n))
    for k, g in tabela:
        for d in (0, 1 / seg):      # dois quase iguais: a luz respira, e a volta continua inteira
            ph = rng.uniform(0, 6.28)
            for c in range(2):
                out[c] += g * (.62 if d == 0 else .38) * np.sin(2 * np.pi * (base * k + d) * t + ph + .5 * c)
    respira = 1 + .12 * np.sin(2 * np.pi * t / seg)
    for c in range(2):
        out[c] = out[c] * respira + ar * volta(rng, n, *faixa_ar)
    return nivela(out), 0.0
