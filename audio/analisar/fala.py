"""Onde a fala está dentro de uma gravação."""
import numpy as np
from audio.analisar.nivel import envelope
from audio.base.sinal import SR
def util(x):
    """(início, fim) em amostras do trecho falado, sem o silêncio das pontas. O corte segue o volume da própria gravação e deixa uma folga, para não comer consoante fraca."""
    p=SR//100; m=x.mean(1); n=-(-len(m)//p); q=np.sqrt((np.pad(m,(0,n*p-len(m))).reshape(n,p)**2).mean(1)); k=np.where(q>max(q.max()*.012,10**(-60/20)))[0]
    if not len(k): return None
    return max(0,(k[0]-3)*p),min(len(m),(k[-1]+1+6)*p)


def speech_edges(a: np.ndarray, sr: int, thr: float = -38.0, step: float = 0.01) -> tuple[float | None, float | None]:
    """First onset and last offset (seconds) where the 10 ms envelope crosses thr.
    Whisper starts the first word early and stretches the last one; these edges correct both."""
    e = envelope(a, sr, step)
    on = np.nonzero(e > thr)[0]
    if not len(on):
        return None, None
    return on[0] * step, (on[-1] + 1) * step


def speech_regions(a: np.ndarray, sr: int, thr: float = -42.0, gap: float = 0.4, min_len: float = 0.3):
    e = envelope(a, sr, 0.1)
    on = e > thr
    regs, i = [], 0
    g = int(gap / 0.1)
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and (on[j] or on[j:j + g].any()):
                j += 1
            if (j - i) * 0.1 >= min_len:
                seg = e[i:j]
                regs.append({"start": round(i * 0.1, 2), "end": round(j * 0.1, 2), "p85": round(float(np.percentile(seg, 85)), 1)})
            i = j
        else:
            i += 1
    return regs
