"""Medir um som em amostras e segurar o pico dele: volume com o peso do ouvido, pico entre as amostras, limitador e procura de cliques.
O volume de um arquivo, pelo FFmpeg, está em audio/analisar/volume.py."""
import math
from functools import lru_cache

import numpy as np

from audio.base.sinal import SR, filtra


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
