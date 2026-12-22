"""Fala e movimento dos closes: bocas no ritmo das sílabas do português, gestos de cabeça e piscada. Tudo repetível (sem sorteio solto)."""
import re,zlib,unicodedata
from functools import lru_cache
import numpy as np
QUADRO=12
_ABERTA=dict(a=2,á=2,à=2,â=2,ã=2,é=2,e=1,ê=1,i=1,í=1,y=1,o=3,ó=3,ô=3,õ=3,u=3,ú=3,w=3)
def _sons(texto):
    """[(boca, peso, tipo)]; tipo: v vogal, x fecha/morde (não pode sumir), c consoante leve, p pausa."""
    out=[]
    for w in re.findall(r"[^\W\d_]+|[.,;:!?…]+|\d+",texto.lower()):
        if not w[0].isalpha(): out.append((0,1.6 if re.search(r'[.!?…]',w) else 1.,'p')); continue
        w=re.sub(r'([qg])u(?=[eéêií])',r'\1',w); w=w.replace('lh','l').replace('nh','n').replace('ch','x'); w=re.sub(r'^h|h','',w); n=len(w)
        for i,ch in enumerate(w):
            prox=w[i+1] if i+1<n else ''
            if ch in _ABERTA:
                b=_ABERTA[ch]; p=1.25 if unicodedata.normalize('NFD',ch)!=ch else 1.
                if i==n-1 and ch=='e' and n>1: b,p=1,.7
                if i==n-1 and ch=='o' and n>1: p=.8
                if i and w[i-1] in _ABERTA and ch in 'iu': p=.5     # ditongo
                if prox=='' and n>2 and ch=='a': b,p=1 if out and out[-1][0]==2 else 2,.8
                out.append((b,p,'v'))
            elif ch in 'bp' or ch=='m' and (prox in _ABERTA and prox!=''): out.append((0,.6,'x'))
            elif ch=='m': out.append((1,.35,'c'))                    # m de «sem», «campo»: só nasaliza
            elif ch in 'fv': out.append((4,.6,'x'))
            else: out.append((1,.3,'c'))
    while out and out[-1][2]=='p': out.pop()
    return out
@lru_cache(512)
def bocas_da_fala(texto,dur,palavras=None):
    """Bocas de todos os desenhos da fala (12 por segundo). palavras=((palavra,t0,t1),...) quando a voz existir."""
    n=max(1,int(round(dur*QUADRO))); ev=[]
    if palavras:
        for w,a,b in palavras:
            s=_sons(w); tot=sum(x[1] for x in s) or 1; t=a
            for q,p,k in s: d=(b-a)*p/tot; ev.append((t,t+d,q,k)); t+=d
    else:
        s=_sons(texto); tot=sum(x[1] for x in s) or 1; t=0.; util=max(dur-1/QUADRO,dur*.8)
        for q,p,k in s: d=util*p/tot; ev.append((t,t+d,q,k)); t+=d
    r=[0]*n; forca={'x':3.,'v':1.,'c':.45,'p':1.}
    for i in range(n):
        a,b=i/QUADRO,(i+1)/QUADRO; nota={}
        for t0,t1,q,k in ev:
            o=min(b,t1)-max(a,t0)
            if o>0: nota[(q,k)]=nota.get((q,k),0)+o*forca[k]*(1 if k!='x' or a<=(t0+t1)/2<b else .15)
        if nota: r[i]=max(nota,key=nota.get)[0]
    # boca parada demais numa palavra comprida: marca a sílaba com um desenho entreaberto
    for i in range(2,n-1):
        if r[i] in(2,3) and r[i]==r[i-1]==r[i-2]: r[i]=1
    r[-1]=0; return tuple(r)
def boca_da_fala(texto,t,dur,palavras=None):
    """Boca (0..4) no instante t de uma fala que dura dur segundos; fora dela, 0."""
    if t<0 or t>=dur: return 0
    r=bocas_da_fala(texto,round(float(dur),3),tuple(map(tuple,palavras)) if palavras else None); return r[min(int(t*QUADRO+1e-6),len(r)-1)]

# (tempo, x, y, giro)
GESTOS={'acenar':[(0,0,0,0),(.12,0,-1,0),(.30,0,4,0),(.48,0,0,0),(.64,0,3,0),(.84,0,0,0)],'negar':[(0,0,0,0),(.14,-3,0,0),(.36,4,0,0),(.58,-3,0,0),(.78,2,0,0),(.95,0,0,0)],
 'inclinar':[(0,0,0,0),(.12,1,-1,-1),(.34,-1,1,5),(9,-1,1,5)],'susto':[(0,0,0,0),(.08,1,-5,-1),(.20,1,-4,0),(.6,0,-2,0),(1.2,0,0,0)],'murchar':[(0,0,0,0),(.25,0,-1,0),(.7,0,3,2),(1.2,0,5,4),(9,0,5,4)],
 'levantar_queixo':[(0,0,0,0),(.10,0,1,0),(.30,0,-3,-2),(9,0,-3,-2)],'olhar_volta':[(0,0,0,0),(.2,-4,0,-1),(.7,-4,0,-1),(.95,4,0,1),(1.5,4,0,1),(1.8,0,0,0)],'espiar':[(0,0,0,0),(.25,3,2,3),(9,3,2,3)]}
def _pose(nome,t):
    if nome=='riso': f=np.exp(-.0*t); return (0,round(1.2*abs(np.sin(np.pi*3.2*t))*f),0)
    if nome=='falar': return (round(1.3*np.sin(2.1*t+.4)),round(1.1*np.sin(3.7*t)+.5*np.sin(6.1*t+1)),round(1.4*np.sin(1.3*t)))
    if nome=='tremer': return ((-1)**int(t*QUADRO),0,0)
    g=GESTOS[nome]; t=max(t,0)
    if t>=g[-1][0]: return g[-1][1:]
    i=max(k for k,q in enumerate(g) if q[0]<=t); a,b=g[i],g[i+1]; u=(t-a[0])/(b[0]-a[0]); u=u*u*(3-2*u); return tuple(round(a[k]+(b[k]-a[k])*u) for k in(1,2,3))
def gesto(nome,t,forca=1.):
    """Pose da cabeça para busto(**gesto(...)): cabeca, cabelo (um desenho atrasado) e giro em graus."""
    x,y,g=_pose(nome,t) if t>0 or nome not in GESTOS else (0,0,0); a,b,_=_pose(nome,t-1/QUADRO) if t>1/QUADRO else (0,0,0)
    return dict(cabeca=(round(x*forca),round(y*forca)),cabelo=(round(a*forca),round(b*forca)),giro=round(g*forca))
def gesto_close(nome,ini=0.,forca=1.):
    """O mesmo gesto como funções do tempo, para estudio.Close(quem, **gesto_close('negar', ini=1.2))."""
    return {k:(lambda t,k=k:gesto(nome,t-ini,forca)[k]) for k in('cabeca','cabelo','giro')}
def pisca(t,semente=''):
    """0 aberto, 1 meio, 2 fechado: piscadas a cada 2 a 4,5 s, às vezes duas juntas; três desenhos (1,2,1)."""
    k=0; ini=.9+zlib.crc32(f'{semente}a'.encode())%1000/700
    while ini<=t+.01 and k<4000:
        d=(t-ini)*QUADRO
        if d<3: return (1,2,1)[int(d)]
        h=zlib.crc32(f'{semente}{k}'.encode())%1000/1000; ini+=(.42 if h<.16 else 2.+2.5*h); k+=1
    return 0
