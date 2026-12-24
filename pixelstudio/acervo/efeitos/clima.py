"""Chuva, fumaça, poeira e faísca."""
import hashlib
import numpy as np, formato
from motor import W
from motor import H
from motor import acaso
from motor import acaso_v
from efeitos import C,_bola,pontos,reta
from efeitos import EFEITOS
FICHAS=[
 {'id': 'chuva', 'resumo': 'chuva com vento; só fora da janela, se pedir', 'canal': 'livre'},
 {'id': 'respingo', 'resumo': 'gotas batendo no chão', 'canal': 'livre'},
 {'id': 'fumaca', 'nome': 'fumaça', 'resumo': 'fumaça que sobe de um ponto', 'canal': 'livre'},
 {'id': 'poeira', 'resumo': 'nuvem curta de poeira no chão', 'canal': 'livre'},
 {'id': 'particulas', 'nome': 'partículas', 'resumo': 'pontinhos de luz no ar', 'canal': 'livre'},
 {'id': 'faisca', 'nome': 'faísca', 'resumo': 'faíscas que saltam', 'canal': 'livre'},
]

def _na_mesma_densidade(n,area,da_vertical):
    """Na horizontal, quantos elementos cobrem `area` tão juntos quanto n cobrem `da_vertical`. Na vertical é o próprio n: os sorteios não mudam."""
    return int(round(n*area/da_vertical)) if formato.HORIZONTAL else n
def _solto(*k):
    """O acaso() da tela deitada. O crc32 de chaves seguidas sai correlacionado: com dezenas de índices, os elementos caem em cachos, anéis e
    fileiras. O blake2b espalha e é igual em qualquer processo. Na vertical é o acaso de sempre, para os quadros dela não mudarem."""
    if not formato.HORIZONTAL: return acaso(*k)
    return int.from_bytes(hashlib.blake2b(repr(k).encode(),digest_size=4).digest(),'big')/2**32
def e_chuva(img,t,d,pt,info,forca=1.,vento=.18,so_fora=False,cor='#A9B4B8',longe=None):
    """Três camadas de riscos. so_fora=True chove só no céu visto pela janela; longe=z chove só além de z metros."""
    m=np.ones((H,W),bool)
    if so_fora and info.get('fora') is not None: m=info['fora']
    if longe and info.get('prof') is not None: m=info['prof']>longe
    c=C(cor); o=img
    for cam,(n,comp,vel,al) in enumerate(((70,4,330,.35),(46,7,470,.55),(20,12,640,.8))):
        # a gota dá a volta nos lados: na horizontal ela nasce só dentro da largura, senão as primeiras colunas levariam o dobro
        i=np.arange(int(_na_mesma_densidade(n,W*(H+40),180*360)*forca)); x=acaso_v(i,cam,3)*formato.escolhe(W+60,W); y=(acaso_v(i,cam,5)*(H+40)+vel*t)%(H+40)-20
        for k in range(comp): a=np.floor(x-(y+k)*vento).astype(int)%W; b=np.floor(y+k).astype(int); q=(b>=0)&(b<H); q[q]=m[b[q],a[q]]; o[b[q],a[q]]=o[b[q],a[q]]*(1-al)+c*al
    return o
def e_respingo(img,t,d,pt,info,y0=None,y1=None,n=None,cor='#D3DAD8'):
    """Gotas batendo no chão entre as linhas y0 e y1 da tela: sem dizer, 210 a 318 na vertical e 178 a 268 na horizontal, com as gotas tão juntas numa quanto na outra."""
    y0=formato.escolhe(210,178) if y0 is None else y0; y1=formato.escolhe(318,268) if y1 is None else y1; n=_na_mesma_densidade(26,W*(y1-y0),180*108) if n is None else n
    k=int(t*12); i=np.arange(n); f=(k+(acaso_v(i,1)*4).astype(int))//4; q=(k+(acaso_v(i,1)*4).astype(int))%4; x=acaso_v(i,f,2)*W; y=y0+acaso_v(i,f,4)*(y1-y0); c=C(cor)
    for a,b in (((-1,0),1),((1,0),1),((0,-1),0),((-2,-1),2),((2,-1),2)): m=q==b; pontos(img,x[m]+a[0],y[m]+a[1],c)
    return img
def e_fumaca(img,t,d,pt,info,n=9,larg=8,sobe=34,r=5,cores=('#5F575A','#8F8783','#C2B89E')):
    c=[C(q) for q in cores]; V=1.3
    for i in range(n):
        u=((t/V)+i/n)%1
        if t<V and u>t/V: continue
        _bola(img,pt[0]+(acaso('f',i)*2-1)*larg*(.4+u)+np.sin(t*3+i)*1.5,pt[1]-u*sobe,r*(.5+.9*u)*(1-u**3),c,pt[2],info)
    return img
def e_poeira(img,t,d,pt,info,n=8,cores=('#6E6470','#9A9189','#CEC3B2'),forca=1.,cheia=False):
    """Baforada no chão: passo pesado, freada, coisa caindo. Com forca acima de 1, cheia=True põe mais bolas em vez de bolas maiores."""
    u=min(t/.55,1); c=[C(q) for q in cores]
    if cheia and u<1:
        N=max(3,int(round(n*max(1,forca)**2)))
        for i in range(N): a=min(1,max(-1,i/(N-1)*2-1+(acaso('pa',i)-.5)*.15)); _bola(img,pt[0]+a*(4+16*u**.6)*forca,pt[1]-2-abs(np.cos(a*1.5))*(7*u*forca+6*(forca-1))*(1 if forca<=1 else .1+.9*acaso('ph',i)),(3.6*(1-u)+.4)*(1.1-abs(a)*.4)*(.75+.4*acaso('pr',i)),c,pt[2]-.3,info)
        return img
    if u<1:
        for i in range(n): a=(i/(n-1)*2-1); _bola(img,pt[0]+a*(4+16*u**.6)*forca,pt[1]-2-abs(np.cos(a*1.5))*7*u*forca,(3.6*(1-u)+.4)*(1.1-abs(a)*.4)*forca,c,pt[2]-.3,info)
    return img
def e_particulas(img,t,d,pt,info,n=None,cor='#F0CC88',x0=0,y0=None,x1=None,y1=None):
    """Poeirinha boiando na luz, na caixa (x0, y0, x1, y1) da tela: sem dizer, a largura toda, das linhas 40 a 260 na vertical e 34 a 220 na horizontal."""
    x1=W if x1 is None else x1; y0=formato.escolhe(40,34) if y0 is None else y0; y1=formato.escolhe(260,220) if y1 is None else y1; n=_na_mesma_densidade(26,(x1-x0)*(y1-y0),180*220) if n is None else n
    i=np.arange(n); x=x0+(acaso_v(i,1)*(x1-x0)+t*(2+4*acaso_v(i,2))+np.sin(t*.8+i)*3)%(x1-x0); y=y0+(acaso_v(i,3)*(y1-y0)-t*(1+3*acaso_v(i,4)))%(y1-y0); m=np.sin(t*2+i*1.7)>-.3; return pontos(img,x[m],y[m],C(cor))
def e_faisca(img,t,d,pt,info,n=14,forca=1.,cores=('#FFF8E2','#F8CF72','#C9493A'),repete=.45):
    k=int(t/repete); u=(t/repete)%1
    for i in range(n): a=acaso('s',k,i)*2*np.pi; v=(10+24*acaso('v',k,i))*forca; x=pt[0]+np.cos(a)*v*u; y=pt[1]+np.sin(a)*v*u*.8+22*u*u*forca; c=C(cores[min(2,int(u*3))]); pontos(img,[x,x-np.cos(a)],[y,y-np.sin(a)],c,z=pt[2]-.3 if pt[2] else None,info=info) if acaso('q',k,i)>u*.8 else None
    if u<.25: reta(img,pt[0]-4,pt[1],pt[0]+4,pt[1],C(cores[0])); reta(img,pt[0],pt[1]-4,pt[0],pt[1]+4,C(cores[0]))
    return img

EFEITOS.update(chuva=e_chuva,respingo=e_respingo,fumaca=e_fumaca,poeira=e_poeira,particulas=e_particulas,faisca=e_faisca)
