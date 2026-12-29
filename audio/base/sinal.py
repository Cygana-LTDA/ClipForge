"""Som por código: ruído, corpo batido, sala, volume, limitador e WAV. Só numpy, nenhuma amostra e nenhum download.
Som é sempre (2 canais, amostras) a 48 kHz, ou uma linha só enquanto ainda não entrou numa sala."""
import math
import wave
from contextlib import contextmanager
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


@lru_cache(maxsize=1)      # o limitador mede o volume da mesma música várias vezes
def _curva_k(n):
    z = np.exp(-2j * np.pi * np.fft.rfftfreq(n, 1 / SR) / SR)
    h = (1.53512485958697 - 2.69169618940638 * z + 1.19839281085285 * z ** 2) / (1 - 1.69065929318241 * z + .73248077421585 * z ** 2)
    h *= (1 - 2 * z + z ** 2) / (1 - 1.99004745483398 * z + .99007225036621 * z ** 2)
    h.flags.writeable = False
    return h


def _k(x):
    """Ponderação K (BS.1770) aplicada na frequência."""
    return filtra(x, _curva_k)


def lufs(x):
    p = np.pad((_k(x) ** 2).sum(0), (0, SR))
    c = np.concatenate([[0], np.cumsum(p)])
    i = np.arange(0, x.shape[1] - int(.4 * SR), int(.1 * SR))
    return _portoes((c[i + int(.4 * SR)] - c[i]) / (.4 * SR))


def _portoes(b):
    """O volume a partir da potência de cada janela, sem as que são silêncio nem as 10 dB abaixo do meio (BS.1770)."""
    L = lambda v: -.691 + 10 * np.log10(v + 1e-20)
    g = b[L(b) > -70]
    if not len(g):
        return -99.0
    g = g[L(g) > L(g.mean()) - 10]
    return float(L(g.mean()))


def lufs_aos_poucos(le, n, passo=30):
    """O mesmo volume de `lufs` sem ter o som inteiro na memória: le(i, j) devolve as amostras i a j, (2, j - i). O filtro esquece o
    passado em bem menos de um segundo, então cada pedaço leva um segundo de folga de cada lado. A diferença para `lufs` fica
    abaixo de um milésimo de dB, mas não é zero: som já aprovado continua medido por `lufs`."""
    h = SR // 10      # a janela de 0,4 s anda de 0,1 em 0,1 s
    E = []
    for a in range(0, n, passo * SR):
        b, i, j = min(n, a + passo * SR), max(0, a - SR), min(n, a + (passo + 1) * SR)
        e = (_k(le(i, j))[:, a - i:b - i] ** 2).sum(0)
        E.append(np.add.reduceat(e, np.arange(0, b - a, h)))
    E = np.concatenate(E)
    k = len(range(0, n - 4 * h, h))
    return _portoes(sum(E[q:q + k] for q in range(4)) / (4 * h)) if k else -99.0


def forca(x):
    """Volume do décimo de segundo mais forte, com o peso do ouvido (K): o que compara um golpe com outro."""
    p = (_k(np.pad(x, ((0, 0), (SR // 10, SR // 5)))) ** 2).sum(0)
    c = np.concatenate([[0], np.cumsum(p)])
    k = SR // 10
    return -.691 + 10 * math.log10((c[k:] - c[:-k]).max() / k + 1e-14)


# As duas de baixo são as de verticalad/scripts/trilha/musicgen.py, que não dá para importar daqui sem abrir o
# agendador e as pastas dos anúncios; um teste confere que o cálculo continua o mesmo.
def true_peak(x: np.ndarray, factor: int = 4) -> float:
    """Inter-sample peak estimate: FFT upsampling by `factor` (channels in rows)."""
    n = x.shape[1]
    X = np.fft.rfft(x, axis=1)
    up = np.fft.irfft(X, n * factor, axis=1) * factor
    return float(np.abs(up).max())


def limiter(x: np.ndarray, ceil: float, look: float = 0.004, release: float = 0.12) -> np.ndarray:
    """Look-ahead peak limiter on 64-sample blocks (gain linked across channels), then a hard
    guarantee that no sample exceeds `ceil`."""
    B = 64
    n = x.shape[1]
    nb = -(-n // B)
    peak = np.pad(np.abs(x).max(0), (0, nb * B - n)).reshape(nb, B).max(1)
    need = np.minimum(1.0, ceil / np.maximum(peak, 1e-9))
    la = max(1, int(look * SR / B))
    ahead = np.array([need[i:i + la + 1].min() for i in range(nb)])
    coef = 1 - np.exp(-B / (release * SR))
    g = np.empty(nb); cur = 1.0
    for i in range(nb):
        cur = ahead[i] if ahead[i] < cur else cur + (ahead[i] - cur) * coef
        g[i] = cur
    gs = np.interp(np.arange(n), np.arange(nb) * B + B / 2, g)
    y = x * gs
    over = np.abs(y).max()
    return y * (ceil / over) if over > ceil else y


def inteiros(x, rng=None):
    """O som em 16 bits, com dither de semente fixa. Onde ele é zero de verdade continua zero: o silêncio de uma piada
    não ganha chiado. Em pedaços, o mesmo `rng` passa de um para o outro."""
    y = x.T * 32767
    y = np.where(y == 0, 0, y + (np.random.default_rng(0) if rng is None else rng).triangular(-1, 0, 1, y.shape))
    return np.clip(np.round(y), -32768, 32767).astype("<i2")


def pronto(x):
    """O som como sairia de um WAV gravado e aberto de novo: gerado na hora ou lido do disco, a pista é a mesma."""
    return inteiros(x).T / 32768


def grava(path, x):
    """WAV novo de 16 bits; não sobrescreve."""
    grava_aos_poucos(path, lambda i, j: x[:, i:j], x.shape[1])


def grava_aos_poucos(path, le, n, passo=30 * SR):
    """O mesmo WAV sem ter o som inteiro na memória: le(i, j) devolve as amostras i a j."""
    rng = np.random.default_rng(0)
    with open(path, "xb") as f, wave.open(f, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.setnframes(n)
        for a in range(0, n, passo):
            w.writeframes(inteiros(le(a, min(n, a + passo)), rng).tobytes())


def _confere(w, path):
    if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (2, 2, SR):
        raise ValueError(f"{path}: precisa ser WAV estéreo, 16 bits, {SR} Hz")


def le(path):
    """Um WAV estéreo de 16 bits a 48 kHz, como os que `grava` faz."""
    with wave.open(str(path)) as w:
        _confere(w, path)
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).T / 32768


@contextmanager
def aberto(path):
    """(le, n) do mesmo WAV, lido só onde se pede."""
    with wave.open(str(path)) as w:
        _confere(w, path)

        def trecho(i, j):
            w.setpos(i)
            return np.frombuffer(w.readframes(j - i), "<i2").reshape(-1, 2).T / 32768
        yield trecho, w.getnframes()


def cliques(x):
    """Saltos isolados: 2ª diferença muito acima do que há 1 ms antes e depois."""
    return cliques_aos_poucos(lambda i, j: x[:, i:j], x.shape[1])


def cliques_aos_poucos(le, n, passo=30 * SR):
    w = 48
    fim = (n - 2) // w * w
    pico, med = [np.empty(0)], [np.empty(0)]
    for a in range(0, fim, passo):
        m = np.abs(np.diff(le(a, min(fim, a + passo) + 2).mean(0), 2)).reshape(-1, w)
        pico.append(m.max(1))
        med.append(np.median(m, 1))
    pico, med = np.concatenate(pico), np.concatenate(med)
    viz = np.maximum(np.roll(pico, 2), np.roll(pico, -2))
    k = (pico > .02) & (pico > 25 * (med + 1e-6)) & (pico > 8 * viz)
    return [round(float(i * w / SR), 3) for i in np.where(k)[0]]
