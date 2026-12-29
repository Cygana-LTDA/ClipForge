"""A força de um som: o volume de um arquivo, pelo FFmpeg, e a conta por trechos, que dá o mesmo que o som inteiro."""
import json
import numpy as np
from audio.base.ffmpeg import roda
from audio.base.sinal import SR
def db(x): return 10**(x/20)
def rms(x):
    """A força de um som, sem contar o silêncio. x = as amostras ou os pedaços delas, em ordem (cortes)."""
    p=SR//20; Q=[]
    for y in [x] if isinstance(x,np.ndarray) else x:
        n=len(y)//p
        if n: Q.append((y[:n*p].reshape(n,-1)**2).mean(1))
    q=np.concatenate(Q) if Q else (y**2).mean(keepdims=True); q=q[q>max(q.max()*1e-3,1e-10)]; return float(np.sqrt(q.mean())) if len(q) else 0.
PEDACO=SR*10      # múltiplo do vigésimo de segundo de rms: assim a conta em pedaços é a mesma, bit a bit, do som inteiro
def cortes(n): return [(a,min(n,a+PEDACO)) for a in range(0,n,PEDACO)]
def volume(a):
    """(LUFS, dBTP) de um arquivo."""
    t=roda('ffmpeg','-hide_banner','-nostats','-i',a,'-map','0:a:0','-af','loudnorm=print_format=json','-f','null','-').stderr.decode('utf-8','replace'); d=json.loads(t[t.rindex('{'):t.rindex('}')+1]); return float(d['input_i']),float(d['input_tp'])
