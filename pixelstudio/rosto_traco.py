"""Traço dos closes: formas curvas pintadas direto na grade, sem suavização de borda.

Tudo é desenhado em coordenadas locais (x para a direita, y para baixo, em pixels da grade final) e passa por
uma transformação antes de virar pixel: assim a cabeça inclina ou o queixo desce sem nunca ampliar nem girar
pixel pronto. O espelho troca só a geometria; a luz é sempre calculada na tela, vinda da esquerda.
"""
import numpy as np

def hexs(*h): return np.array([[int(x[i:i+2],16) for i in (1,3,5)] for x in h],np.float32)/255

_N=6; _u=(np.arange(_N)/_N)[:,None]
_B=np.concatenate([-.5*_u**3+_u**2-.5*_u, 1.5*_u**3-2.5*_u**2+1, -1.5*_u**3+2*_u**2+.5*_u, .5*_u**3-.5*_u**2],1)
def curva(p,fechada=True):
    """Catmull-Rom pelos pontos dados."""
    p=np.asarray(p,float)
    if len(p)<3: return p
    if fechada: q=np.stack([np.roll(p,1,0),p,np.roll(p,-1,0),np.roll(p,-2,0)],1)
    else:
        e=np.vstack([2*p[0]-p[1],p,2*p[-1]-p[-2]]); q=np.stack([e[:-3],e[1:-2],e[2:-1],e[3:]],1)
    r=np.einsum('ij,njk->nik',_B,q).reshape(-1,2)
    return r if fechada else np.vstack([r,p[-1:]])

def preenche(p,w,h):
    """Máscara do polígono, regra par-ímpar no centro do pixel."""
    p=np.asarray(p,float); a=p; b=np.roll(p,-1,0); out=np.zeros((h,w+1),np.int32)
    lo=np.minimum(a[:,1],b[:,1]); hi=np.maximum(a[:,1],b[:,1])
    y0=np.clip(np.ceil(lo-.5),0,h).astype(int); y1=np.clip(np.ceil(hi-.5),0,h).astype(int); n=y1-y0; k=n>0
    if not k.any(): return np.zeros((h,w),bool)
    a,b,y0,n=a[k],b[k],y0[k],n[k]; i=np.repeat(np.arange(len(n)),n); s=np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n)
    y=y0[i]+s; x=a[i,0]+(y+.5-a[i,1])*((b[i,0]-a[i,0])/(b[i,1]-a[i,1])); c=np.clip(np.ceil(x-.5),0,w).astype(int)
    np.add.at(out,(y,c),1); return (np.cumsum(out,1)[:,:w]&1).astype(bool)

class Tela:
    def __init__(s,w,h,ox,oy,espelho=False):
        s.w,s.h,s.ox,s.oy=w,h,ox,oy; s.z=1.; s.u=1.; s.e=-1 if espelho else 1
        s.img=np.zeros((h,w,3),np.float32); s.m=np.zeros((h,w),bool); s.f=lambda p:p; s.yy,s.xx=np.mgrid[0:h,0:w]+.5
    def tr(s,p):
        """Local -> tela (floats)."""
        p=s.f(np.asarray(p,float).reshape(-1,2)); return np.stack([s.ox+s.e*p[:,0],s.oy+p[:,1]],1)
    def mask(s,pts,suave=True,fechada=True):
        p=np.asarray(pts,float); return preenche(s.tr(curva(p) if suave else p),s.w,s.h)
    def pinta(s,m,cor,dentro=None,novo=True):
        if dentro is not None: m=m&dentro
        s.img[m]=cor if np.ndim(cor)==1 else cor[m]
        if novo: s.m|=m
        return m
    def forma(s,pts,cor,dentro=None,suave=True): return s.pinta(s.mask(pts,suave),cor,dentro)
    def fita(s,pts,larg,suave=True):
        """Máscara de um traço com largura variável (uma por ponto)."""
        p=np.asarray(pts,float); l=np.broadcast_to(np.asarray(larg,float)*s.z,(len(p),))
        if suave and len(p)>2:
            c=curva(p,False); i=np.linspace(0,len(p)-1,len(c)); l=np.interp(i,np.arange(len(p)),l); p=c
        d=np.gradient(p,axis=0); d/=np.maximum(np.hypot(d[:,0],d[:,1]),1e-6)[:,None]; n=np.stack([-d[:,1],d[:,0]],1)*l[:,None]/2/s.z
        return preenche(s.tr(np.vstack([p+n,(p-n)[::-1]])),s.w,s.h)
    def linha(s,pts,suave=True):
        """Máscara de linha de exatamente 1 pixel, sem degrau dobrado (no super close, um traço proporcional)."""
        if s.z>1.3: return s.fita(pts,.85/s.u,suave)
        p=s.tr(curva(pts,False) if suave else pts); m=np.zeros((s.h,s.w),bool); q=[]
        for (x1,y1),(x2,y2) in zip(p,p[1:]):
            n=int(max(abs(x2-x1),abs(y2-y1))*2)+1
            for i in range(n+1):
                c=(int(np.floor(x1+(x2-x1)*i/n)),int(np.floor(y1+(y2-y1)*i/n)))
                if not q or q[-1]!=c: q.append(c)
        i=1
        while i<len(q)-1:   # tira o canto em L: deixa a diagonal limpa
            a,b,c=q[i-1],q[i],q[i+1]
            if abs(a[0]-c[0])==1 and abs(a[1]-c[1])==1 and (b[0]==a[0] or b[1]==a[1]): q.pop(i)
            else: i+=1
        for x,y in q:
            if 0<=x<s.w and 0<=y<s.h: m[y,x]=True
        return m
    def traco(s,pts,cor,larg=None,dentro=None): return s.pinta(s.linha(pts) if larg is None else s.fita(pts,larg),cor,dentro)
    def ponto(s,x,y,cor,dentro=None):
        """Um pixel, na posição arredondada."""
        if s.z>1.3: a=.42/s.u; return s.pinta(s.mask([(x-a,y-a),(x+a,y-a),(x+a,y+a),(x-a,y+a)],False),cor,dentro)
        p=s.tr([(x,y)])[0]; i,j=int(np.floor(p[0])),int(np.floor(p[1]))
        if 0<=i<s.w and 0<=j<s.h and (dentro is None or dentro[j,i]): s.img[j,i]=cor; s.m[j,i]=True
