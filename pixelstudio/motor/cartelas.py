"""Desenhos de tela inteira ou quase, para Sobre(...): celular na mão com conversa, folha legível, recado, mapa de luzes. Cada função
devolve f(t) -> (img, m), com t em segundos do plano, e aceita tempos em segundos. Na tela deitada cada uma tem o seu desenho, mais largo e com letra maior."""
import numpy as np, fonte, efeitos
from efeitos import C,cola,PRETO
def _tela(w,h): return np.zeros((h,w,3),np.float32),np.zeros((h,w),bool)
def _ret(i,m,x0,y0,x1,y1,cor,r=0):
    h,w=m.shape; yy,xx=np.mgrid[0:h,0:w]; k=(xx>=x0)&(xx<x1)&(yy>=y0)&(yy<y1)
    if r: qx=np.maximum(np.maximum(x0+r-xx,xx-(x1-1-r)),0); qy=np.maximum(np.maximum(y0+r-yy,yy-(y1-1-r)),0); k&=np.hypot(qx,qy)<=r+.3
    i[k]=C(cor) if isinstance(cor,str) else cor; m|=k
def _cola(i,q,x,y,cor):
    h,w=q.shape; H,W=i.shape[:2]; a,b,c,d=max(y,0),min(y+h,H),max(x,0),min(x+w,W)
    if a<b and c<d: i[a:b,c:d][q[a-y:b-y,c-x:d-x]]=C(cor) if isinstance(cor,str) else cor
def linhas(s,larg,tam='p'):
    r=[]
    for par in s.split('|'): r+=[' '.join(par.split()[k] for k in l) for l in fonte.quebra(par,larg,tam)] if par.strip() else ['']
    return r

# o que já existe pronto; cada arquivo usa o que está acima, por isso entra no fim
from acervo.efeitos.cartelas import celular,papel,recado,tela_cheia
