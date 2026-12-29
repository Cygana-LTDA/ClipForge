"""Som por código: ruído, corpo batido, sala e filtro. Só numpy, nenhuma amostra e nenhum download.
Som é sempre (2 canais, amostras) a 48 kHz, ou uma linha só enquanto ainda não entrou numa sala."""
from functools import lru_cache

import numpy as np

SR = 48000
_TAM = [2 ** k * m // 2 for k in range(14, 20) for m in (2, 3)]


def _fft_n(n: int) -> int:
    return next((t for t in _TAM if t >= n), 1 << int(np.ceil(np.log2(n))))


def ruido(rng, n, lo, hi, ordem=2):
    """Ruído branco limitado por rampas suaves em lo e hi, rms 1."""
    m = _fft_n(n)
    f = np.fft.rfftfreq(m, 1 / SR)
    g = 1 / np.sqrt(1 + (lo / np.maximum(f, 1)) ** (2 * ordem)) / np.sqrt(1 + (f / hi) ** (2 * ordem))
    x = np.fft.irfft(np.fft.rfft(rng.standard_normal(m)) * g, m)[:n]
    return x / (x.std() + 1e-12)


@lru_cache(maxsize=64)      # a mesma sala serve a vários sons, e montar uma custa mais que o som
def sala(pos, rt60=.65, tamanho=(8.4, 6.6, 3.5), semente=5, difuso=.32):
    """Resposta estéreo: imagens das paredes até a 3ª ordem para dois microfones ORTF e cauda difusa
    que cai mais rápido no agudo. pos = (lado em m, distância em m). O som direto vale ~1."""
    n = int((rt60 * 1.25 + .08) * SR)
    Lx, Ly, Lz = tamanho
    mx, my, mz = Lx / 2 + .13, 1.2, 1.55
    sx, sy, sz = mx + pos[0], my + pos[1], 1.1
    d0 = np.hypot(pos[0], pos[1])
    ordens = [np.zeros((2, n)) for _ in range(4)]
    for i in range(-3, 4):
        for j in range(-3, 4):
            for k in range(-3, 4):
                o = abs(i) + abs(j) + abs(k)
                if o > 3:
                    continue
                x, y, z = (q * L + (s if q % 2 == 0 else L - s) for q, L, s in ((i, Lx, sx), (j, Ly, sy), (k, Lz, sz)))
                for ch, s in enumerate((-1, 1)):
                    v = np.array([x - (mx + s * .085), y - my, z - mz])
                    d = np.linalg.norm(v)
                    eixo = np.array([s * np.sin(np.radians(50)), np.cos(np.radians(50)), 0])
                    g = (.5 + .5 * v @ eixo / d) * d0 / d * .72 ** o
                    q = (d - d0 + .3) / 343 * SR
                    a = int(q)
                    if a + 1 < n:
                        ordens[o][ch, a] += g * (1 - q + a)
                        ordens[o][ch, a + 1] += g * (q - a)
    f = np.fft.rfftfreq(n, 1 / SR)
    direto = np.sqrt((ordens[0].sum(1) ** 2).mean())
    out = sum(np.fft.irfft(np.fft.rfft(h, axis=1) / (1 + (f / 7500) ** 2) ** (o * .5), n, axis=1) for o, h in enumerate(ordens))
    rng = np.random.default_rng(semente)
    t = np.arange(n) / SR
    late = np.zeros((2, n))
    for lo, hi, r, g in ((180, 700, 1.1, 1), (700, 2200, 1.0, .75), (2200, 7000, .62, .4)):
        for ch in range(2):
            late[ch] += ruido(rng, n, lo, hi) * np.exp(-6.9 * t / (rt60 * r)) * g
    late *= np.clip((t - .012) / .03, 0, 1)
    out += late * difuso * np.sqrt((out ** 2).sum() / (late ** 2).sum())
    out /= direto
    out.flags.writeable = False
    return out


def _so_pequenos(n):
    """Se n só tem fatores até 11: a FFT de um tamanho com um primo grande leva várias vezes mais tempo."""
    for q in (2, 3, 5, 7, 11):
        while n % q == 0:
            n //= q
    return n == 1


@lru_cache(maxsize=32)
def _tamanho(n):
    """O primeiro tamanho de FFT rápido a partir de n."""
    q = -(-n // 64)
    while not _so_pequenos(q):
        q += 1
    return 64 * q


BORDA = SR // 2      # depois de meio segundo, o que sobra da resposta de qualquer filtro daqui e de compor.py soma menos de -100 dB


def filtra(x, ganho):
    """x vezes ganho(m), a resposta do filtro na grade da rfft de m amostras. A conta é circular nas n amostras de x, como sempre foi
    nas músicas aprovadas: para usar um tamanho rápido, o som cresce com o próprio começo depois do fim e o próprio fim antes do
    começo, e não com zeros, que mudariam as pontas. Uma linha por vez, para não guardar o espectro das duas."""
    n = x.shape[-1]
    if n <= 4 * BORDA or _so_pequenos(n):
        return np.fft.irfft(np.fft.rfft(x, axis=-1) * ganho(n), n, axis=-1)
    m = _tamanho(n + 2 * BORDA)
    g, y = ganho(m), np.empty(x.shape)
    for c in np.ndindex(x.shape[:-1]):
        y[c] = np.fft.irfft(np.fft.rfft(np.concatenate([x[c], x[c][:m - n - BORDA], x[c][-BORDA:]])) * g, m)[:n]
    return y


def convolve(x, ir):
    m = _tamanho(len(x) + ir.shape[1])
    X = np.fft.rfft(x, m)
    return np.stack([np.fft.irfft(X * np.fft.rfft(h, m), m)[:len(x)] for h in ir])


def conv(x, h):
    m = 1 << int(np.ceil(np.log2(len(x) + len(h))))
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(h, m), m)[:len(x)]


def tempo(n):
    return np.arange(n) / SR


def pulso(tc):
    """Força do contato: meia senoide de tc segundos. Contato macio e longo não excita agudo."""
    k = max(3, int(tc * SR))
    p = np.sin(np.pi * (np.arange(k) + .5) / k)
    return p / p.sum()


def modal(n, modos, tc, rng, solto=.012):
    """Corpo batido: modos (Hz, T60 s, ganho), cada golpe com desvio pequeno de afinação e força."""
    t = tempo(n)
    x = np.zeros(n)
    for f, t60, g in modos:
        x += g * (1 + .12 * rng.standard_normal()) * np.sin(2 * np.pi * f * (1 + solto * rng.standard_normal()) * t) * np.exp(-6.91 * t / t60)
    return conv(x, pulso(tc))


def poe(x, y, t0, g=1.0):
    a = int(round(t0 * SR))
    if a < 0:
        y, a = y[-a:], 0
    k = min(len(y), len(x) - a)
    if k > 0:
        x[a:a + k] += g * y[:k]
    return x


def sopro(rng, n, lo, hi, sobe, t60, t0=0.0):
    """Ruído filtrado com subida em `sobe` segundos e queda de `t60`."""
    t = tempo(n) - t0
    e = np.where(t < 0, 0, np.minimum(1, np.maximum(t, 0) / sobe) * np.exp(-6.91 * np.maximum(t - sobe, 0) / t60))
    return ruido(rng, n, lo, hi) * e


def papel(rng, n, dens, lo=1200, hi=8000, dureza=1.6, t60=(.003, .010)):
    """Papel estalando: chuva de microestalos, poucos fortes e muitos fracos, cada um numa dobra que
    ressoa de um jeito. `dens` = estalos por segundo ao longo do tempo."""
    x = np.zeros(n)
    k = 9
    trens = np.zeros((k, n))
    onde = np.where(rng.random(n) < np.broadcast_to(dens, n) / SR)[0]
    amp = np.minimum((1 - rng.random(len(onde))) ** (-1 / dureza), 14) * rng.choice([-1, 1], len(onde))
    trens[rng.integers(0, k, len(onde)), onde] = amp
    m = int(.02 * SR)
    for tr in trens:
        h = sum(rng.uniform(.4, 1) * np.sin(2 * np.pi * f * tempo(m)) * np.exp(-6.91 * tempo(m) / rng.uniform(*t60))
                for f in np.geomspace(lo, hi, 4) * rng.uniform(.75, 1.3, 4))
        x += conv(tr, h)
    return x


def curva(n, *pts):
    return np.interp(tempo(n), [p[0] for p in pts], [p[1] for p in pts])


def u(x):
    return x / (np.abs(x).max() + 1e-12)
