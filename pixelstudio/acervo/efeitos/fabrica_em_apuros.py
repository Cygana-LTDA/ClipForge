"""Efeitos de confusão atrás de um vidro. Importar já registra: from acervo.efeitos import fabrica_em_apuros.
    fumaca_grossa(ponto), brilho_do_vidro, raio, so_olhos (o apagão), fio (cabo da mão até um ponto), penas e nuvem (a queda macia)"""
import numpy as np
import caixas
from efeitos import EFEITOS
FICHAS=[
 {'id': 'fumaca_grossa', 'resumo': 'fumaça escura e grossa de máquina torrando', 'canal': 'livre', 'exemplo': {'lugar': 'fabrica', 'kw': {'em': [0.1, 1.58, 5.6]}}},
 {'id': 'brilho_do_vidro', 'resumo': 'duas faixas claras na diagonal: há um vidro na frente', 'canal': 'livre', 'exemplo': {'lugar': 'fabrica'}},
 {'id': 'so_olhos', 'resumo': 'apagão: tudo quase preto e só os olhos aparecem', 'canal': 'livre'},
 {'id': 'raio', 'resumo': 'clarão de raio, a cena inteira clara por dois desenhos', 'canal': 'livre', 'exemplo': {'kw': {'dura': 9.0}}},
 {'id': 'fio', 'nome': 'cabo de rede esticado', 'resumo': 'cabo de rede da mão de quem segura até um ponto do lugar', 'canal': 'livre', 'exemplo': {'kw': {'quem': 'florista', 'ate': [0.8, 0.4, 3.2]}}},
 {'id': 'penas', 'resumo': 'penas que caem balançando, atrás do vidro', 'canal': 'livre'},
 {'id': 'nuvem', 'resumo': 'nuvem branca que enche a tela e se desfaz, para queda macia', 'canal': 'livre'},
]
_S=np.random.default_rng(11).random((3,600,8))
def sorte(s,i,k): return float(_S[s%3,i%600,k])      # sorteio fixo: o desenho é sempre o mesmo
def e_fumaca_grossa(img,t,d,pt,info,larg=13,sobe=80,n=16,vento=-46,v=1.):
    """Fumaça de servidor torrando: bolas grandes que nascem escuras, crescem, clareiam e ficam para trás. Já está cheia no primeiro quadro."""
    x0,y0=pt[:2]; yy,xx=np.mgrid[0:img.shape[0],0:img.shape[1]]; C=[np.array(c) for c in ((.22,.20,.24),(.36,.33,.37),(.52,.49,.51),(.68,.65,.65))]; B=[]
    for i in range(n):
        u=(t*.62+i/n)%1.; a=i*2.399; B.append((u,x0+np.sin(a)*larg*(.35+.65*u)+vento*u,y0-sobe*u,(4.+9.*np.sin(np.pi*min(u*.62+.12,1.)))*v))
    for u,x,y,r in sorted(B,reverse=True):
        k=np.hypot(xx-x,yy-y); c=min(int(u*4.2),3)
        if u>.86: m=(k<r)&((xx+yy)%2==0)      # some em xadrez, sem transparência
        else: m=k<r
        img[m]=C[c]; img[m&(np.hypot(xx-x+r*.28,yy-y+r*.34)<r*.58)]=C[min(c+1,3)]
    return img
def e_brilho_do_vidro(img,t,d,pt,info,y1=163,v=.13):
    """Duas faixas claras na diagonal: é por elas que se entende que há vidro entre a dona e a fábrica."""
    yy,xx=np.mgrid[0:img.shape[0],0:img.shape[1]]; q=xx+yy*.62; m=(yy<y1)&(xx>12)&(xx<172)&(((q>62)&(q<84))|((q>90)&(q<96))|((q>196)&(q<212))); img[m]=img[m]*(1-v)+v; return img
def e_so_olhos(img,t,d,pt,info,v=1.,pisca=.9):
    """A luz acabou: tudo quase preto, e só os olhos de quem está em cena."""
    B=[(caixas.rosto(a,info),a) for a in info['atores']]; img[:]=img*np.array([.10,.10,.17])*v+img*(1-v)
    for i,(b,a) in enumerate(B):
        if b is None: continue
        x0,y0,x1,y1=b; w,h=x1-x0,y1-y0; perto=w>40; lado=a.get('vista')=='lado'; cx=(x0+x1)/2; cy=y0+h*(.67 if perto else .52); D=[-.2,.13] if perto else [-.2,.2] if not lado else [.0,.3]; r=w*.068
        yy,xx=np.mgrid[0:img.shape[0],0:img.shape[1]]
        for k in D:
            if not perto: x,y=int(round(cx+k*w)),int(round(cy)); img[y-1:y+1,x-1:x+2]=(.98,.96,.90); img[y,x+(1 if lado else 0)]=(.06,.05,.10); continue
            x=cx+k*w; m=((xx-x)/r)**2+((yy-cy)/(r*(1.05 if t%2.2<2.05 else .25)))**2<1; img[m]=(.98,.96,.90); n=np.hypot(xx-x-(.0 if perto else .6),yy-cy)<r*.45; img[n&m]=(.06,.05,.10)
    return img
def e_raio(img,t,d,pt,info,ini=0.,dura=.17):
    """O clarão do raio: a cena inteira clara por dois desenhos."""
    if ini<=t<ini+dura: img[:]=np.clip(img*.45+np.array([.60,.66,.80]),0,1)
    return img
def e_fio(img,t,d,pt,info,quem='atomx',ate=(1.2,.5,6.),cor=(.13,.42,.62),luz=(.40,.72,.88),folga=20,mao=None):
    """O cabo de rede, da mão de quem segura até um ponto da fábrica."""
    for q in info['atores']:
        if q['nome']!=quem or not q.get('maos'): continue
        X,Y,z=info['cam'].ve(q['p']); x0,y0=int(round(X-q['ancora'][0])),int(round(Y-q['ancora'][1])); M=[v for v in q['maos'].values() if v is not None]; a=min(M,key=lambda v:v[0]); A=np.array([x0+a[0]+3.,y0+a[1]+1.]); B=np.array(info['cam'].ve(ate)[:2]); u=np.linspace(0,1,260)[:,None]; P=A+(B-A)*u+np.array([0,1.])*(folga*4*u*(1-u)+5*np.sin(u*13+t*9)*u*(1-u)*3)
        for p in P: i,j=int(p[1]),int(p[0]); (0<=i<img.shape[0]-1 and 0<=j<img.shape[1]) and (img.__setitem__((i,j),luz),img.__setitem__((i+1,j),cor))
    return img
def e_penas(img,t,d,pt,info,n=30,topo=-8,base_=164):
    """Penas que caem devagar, balançando: uma lâmina curva, com a haste no meio."""
    H_,W_=img.shape[:2]; yy,xx=np.mgrid[0:H_,0:W_]; livre=(yy<base_)&(xx>=13)&(xx<172)
    for a in info['atores']:
        b=caixas.rosto(a,info)
        if b is not None: livre&=~((xx>=b[0]-3)&(xx<=b[2]+3)&(yy>=b[1]-3)&(yy<=b[3]+3))
    for i in range(n):
        y=topo+((sorte(1,i,1)*(base_-topo)+t*(14+10*sorte(1,i,2)))%(base_-topo)); x=sorte(1,i,3)*160+10+6*np.sin(t*1.7+i); a=.6*np.sin(t*1.7+i+1.2)+(sorte(1,i,4)-.5)*1.6; g=4.+2.6*sorte(1,i,5); u=(xx-x)*np.cos(a)+(yy-y)*np.sin(a); w=-(xx-x)*np.sin(a)+(yy-y)*np.cos(a)+.035*u*u; m=(np.abs(u)<g)&(np.abs(w)<1.9*(1-(np.maximum(u,0)/g)**2)*(1 if g else 1))&livre
        img[m]=(1.,.98,.95); img[m&(w>.5)]=(.80,.78,.84); img[(np.abs(u+1.2)<g)&(np.abs(w)<.5)&livre]=(.66,.62,.70)
    return img
def e_nuvem(img,t,d,pt,info,nasce=.25,some=.8,base_=164,n=60,ja=0.):
    """A nuvem branca da queda: bolas que enchem a fábrica em `nasce` s e se desfazem em `some` s, atrás do vidro. ja= segundos já passados antes do corte."""
    yy,xx=np.mgrid[0:img.shape[0],0:img.shape[1]]; t=t+ja; k=min(t/nasce,1.); vidro=(yy<base_)&(xx>=13)&(xx<172); f=float(np.clip((t-nasce)/some,0,1)); C=[np.array(c) for c in ((.80,.76,.80),(.92,.89,.90),(1.,.98,.95))]
    for i in range(n):
        x=14+((i*.618)%1.)*158; y=base_-6-sorte(2,i,2)*112*(.35+.65*k)-10*f; r=(15+17*sorte(2,i,3))*k*(1-f)**.8
        if r<1.5: continue
        for c,q,o in ((C[0],1.,0),(C[1],.86,.12),(C[2],.55,.30)): img[(np.hypot(xx-x+r*o,yy-y+r*o)<r*q)&vidro]=c
    return img
EFEITOS.update(fumaca_grossa=e_fumaca_grossa,brilho_do_vidro=e_brilho_do_vidro,nuvem=e_nuvem,so_olhos=e_so_olhos,raio=e_raio,fio=e_fio,penas=e_penas)
