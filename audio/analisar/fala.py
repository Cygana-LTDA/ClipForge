"""Onde a fala está dentro de uma gravação."""
import numpy as np
from audio.base.sinal import SR
def util(x):
    """(início, fim) em amostras do trecho falado, sem o silêncio das pontas. O corte segue o volume da própria gravação e deixa uma folga, para não comer consoante fraca."""
    p=SR//100; m=x.mean(1); n=-(-len(m)//p); q=np.sqrt((np.pad(m,(0,n*p-len(m))).reshape(n,p)**2).mean(1)); k=np.where(q>max(q.max()*.012,10**(-60/20)))[0]
    if not len(k): return None
    return max(0,(k[0]-3)*p),min(len(m),(k[-1]+1+6)*p)
