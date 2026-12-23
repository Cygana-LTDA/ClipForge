"""Muita coisa igual: a montanha de cocos em três tamanhos, os cocos que caem e a fila de frascos.
    montanha_cocos(S, x, z, nivel=3)                   no @ambiente; devolve a altura em que alguém senta (alto_do_monte(nivel) diz o mesmo sem desenhar)
    soltos=cocos_caindo(de=(x, y, z), para=(x, 0, z))  no Plano: uma lista de Solto"""
import contextlib,functools
import numpy as np
from gente_volume import F,hexs
from acervo.objetos.volume import _poe,movel,peca,solto
FICHAS=[
 {'id':'montanha_cocos','nome':'montanha de cocos','resumo':'monte de cocos em três tamanhos; gente senta no alto','canal':'livre'},
 {'id':'fila_colirio','nome':'fila de colírios','resumo':'frascos de colírio em fila, alguns vazios e caídos; cada um tem nome','canal':'livre'},
]
EXEMPLOS={
 'montanha_cocos':{'args':[0,4.8],'kw':{'nivel':2}},
 'fila_colirio':{'args':[-0.5,3],'kw':{'n':14,'colunas':7}},
}
MONTE={1:(1.5,.62),2:(2.6,1.25),3:(4.4,2.3)}      # largura e altura, em metros
def _topo(n,u):
    """Altura do monte no lado u (-1 a 1), de 0 a 1: um cone de lados arredondados, com o alto achatado para alguém sentar."""
    return np.clip(1.10*(1-np.abs(u)**1.25),0,1)
@functools.lru_cache(maxsize=40)
def montanha_img(nivel=1,escala=1.,semente=3):
    """(img, m, ancora) do monte visto de frente. ancora = chão, no meio."""
    if nivel not in MONTE: raise ValueError(f'montanha: nivel={nivel!r}: há {tuple(MONTE)}')
    lg,al=(v*63*escala for v in MONTE[nivel]); r=7.4*escala; W,H=int(lg+6*r),int(al+5*r); I=np.zeros((H,W,3),F); M=np.zeros((H,W),bool); g=np.random.default_rng(semente); cx,ch=W/2,H-1.5*r
    var=[peca('coco',escala,giro=a,incl=b,tomba=c)[:3] for a,b,c in ((0,10,0),(70,30,40),(150,50,-35),(210,20,80),(300,70,10),(40,85,0),(120,-20,120),(260,15,-70))]; P=[]
    dy=r*.92; n=int(al/dy)+1
    for j in range(n,-1,-1):
        y=j*dy
        for x in np.arange(-lg/2,lg/2+r,r*(1.80 if j else 1.5))+(j%2)*r*.90:
            if y+r*.6<=_topo(nivel,2*x/lg)*al+r*.35: P.append((x+g.uniform(-.13,.13)*r,y+g.uniform(-.12,.12)*r,g.integers(len(var))))
    for x,y,v in P:      # de cima para baixo: o de baixo está mais perto de quem olha
        i,m,a=var[v]; u=np.clip(.5+x/lg*.95-.10*(y/al)+g.uniform(-.13,.13),0,1); k=(1.06,1.,.90,.78,.66)[int(np.digitize(u,(.22,.45,.66,.86)))]; f=hexs('#0D2418')[0]
        sm=np.zeros_like(m); e=max(1,int(round(escala))); X,Y=cx+x-a[0],ch-y-a[1]+r*.45; _poe(I,M,np.broadcast_to(f,i.shape),m,X+e*.6,Y-e); _poe(I,M,np.clip(i*np.array([k,k,k*.98+.02],F),0,1),m,X,Y)
    c=np.maximum.accumulate; mi=c(M,0)&c(M,1)&c(M[:,::-1],1)[:,::-1]&c(M[::-1],0)[::-1]&~M; I[mi]=hexs('#0D2418')[0]; M|=mi      # o miolo é escuro: entre dois cocos não se vê o céu
    [a.setflags(write=False) for a in (I,M)]; return I,M,(cx,ch+r*.45)
def montanha_cocos(S,x,z,nivel=3,y=0.,rotulo=None,semente=3):
    """nivel: 1 (joelho), 2 (peito) ou 3 (bem mais alto que gente). Devolve a altura (m) em que alguém senta no alto."""
    e0=float(np.clip(S.f/(S._pil[-1][1]+S._pil[-1][0]@np.array([x,y,z],float))[2]/63.,.3,3.)); q=lambda e:round(e*20)/20; f=lambda e:montanha_img(nivel,q(e*e0),semente); i,m,a=f(1.)
    with (S.nome(rotulo) if rotulo else contextlib.nullcontext()): S.recorte(i,m,x,y,z,a,refaz=f)
    return y+alto_do_monte(nivel)
def alto_do_monte(nivel): return round(MONTE[nivel][1]+.10,3)
def cocos_caindo(de,para,n=8,ini=0.,cada=.16,dur=.8,semente=1,quica=True):
    """Lista de Solto: n cocos que saem de `de`, caem em volta de `para` e rolam. Pontos (x, y, z) em metros."""
    g=np.random.default_rng(semente); L=[]
    for j in range(n):
        t0=ini+j*cada; dx,dz=g.uniform(-.55,.55),g.uniform(-.25,.25); lado=1 if dx>0 else -1; a,b=np.array(de,float),np.array(para,float)+(dx,0,dz); al=a[1]-b[1]
        def onde(t,t0=t0,a=a,b=b,al=al,lado=lado):
            u=(t-t0)/dur
            if u<=0: return tuple(a)
            if u<1: return (*(a+(b-a)*u)[[0]],a[1]-al*u*u,(a+(b-a)*u)[2])
            v=(t-t0-dur)/.42; h=.16*max(0,4*v*(1-v)) if quica and v<1 else 0; return (b[0]+lado*.55*(1-np.exp(-1.6*(t-t0-dur))),b[1]+h,b[2])
        L.append(solto('coco',pos=onde,giro=float(g.integers(0,6)*60),tomba=lambda t,t0=t0,lado=lado:lado*(200*(t-t0) if t-t0<dur else 200*dur+240*(1-np.exp(-1.6*(t-t0-dur)))),visivel=lambda t,t0=t0:t>=t0,rotulo=f'coco{semente}_{j}'))
    return L
def fila_colirio(S,x,z,n=6,y=0.,passo=.17,colunas=10,vazios=.35,semente=2,rotulo='frascos'):
    """n frascos em pé, com alguns caídos (vazios = fração). Cada um tem nome: frascos0, frascos1... para o plano esconder."""
    g=np.random.default_rng(semente)
    for j in range(n):
        c,l=j%colunas,j//colunas; dx,dz=g.uniform(-.02,.02),g.uniform(-.02,.02); cai=g.random()<vazios and c%3==1; X,Z=x+c*passo+dx+(l%2)*passo*.4,z+l*.22+dz
        movel(S,'frasco',X,Z,y+(.055 if cai else 0),giro=float(g.integers(0,4)*30),tomba=(90. if g.random()<.5 else -90.) if cai else 0.,vazio=bool(cai),aberto=bool(cai),rotulo=f'{rotulo}{j}')
