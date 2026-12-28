"""Letra que se lê de longe, sem mostrar bloco: a fonte do estúdio redesenhada no tamanho em que aparece.
Numa textura: letra_tela(q, face, ['LINHA 1','LINHA 2'], ('rampa', tom), largura, altura) cabe sozinha e cai em pixels inteiros da tela; letra_lisa(q, face, texto, x, y, alt, cor) é o traço
liso, para letra inclinada ou muito perto. Na tela: Sobre(letrona('CLIC.', 40), pos=(90, 160)). Placa pronta: placa_aviso(S, x, z, y, texto='A|B')."""
import numpy as np
from functools import lru_cache
import fonte
from motor import Peca,hexs
from moveis import fx
FICHAS=[
 {'id':'placa_aviso','resumo':'placa de parede com letra que se lê de longe; muda ou some pelo estado','canal':'livre'},
 {'id':'desenho_letrona','nome':'letra grande','resumo':'palavra em letra grande, para a tela inteira','canal':'livre','codigo':'letrona'},
]
EXEMPLOS={
 'placa_aviso':{'args':[0,3],'kw':{'y':1.0,'texto':'VOLTO|JÁ'}},
 'desenho_letrona':{'chama':['CLIC.',40]},
}
K_=8      # amostras por pixel de letra
@lru_cache(512)
def _traco(texto):
    """Distância (em pixels de letra) de cada ponto ao traço do texto."""
    m=fonte.escreve(texto); h,w=m.shape; P=[(j,i) for j in range(h) for i in range(w) if m[j,i]]; E=set(P); seg=[]
    for j,i in P:
        for a,b in ((0,1),(1,0)):
            if (j+a,i+b) in E: seg.append((j,i,j+a,i+b))
        for b in (-1,1):
            if (j+1,i+b) in E and (j+1,i) not in E and (j,i+b) not in E: seg.append((j,i,j+1,i+b))
        seg.append((j,i,j,i))
    yy,xx=(np.mgrid[0:(h+2)*K_,0:(w+2)*K_]+.5)/K_-1.5; d=np.full(yy.shape,9.)
    for a,b,c,e in seg:
        vy,vx=c-a,e-b; n=max(vy*vy+vx*vx,1e-9); t=np.clip(((yy-a)*vy+(xx-b)*vx)/n,0,1); d=np.minimum(d,np.hypot(yy-a-t*vy,xx-b-t*vx))
    return d
def letra_lisa(q,f,texto,x,y,alt,cor,grosso=.52):
    """Escreve com o canto de baixo à esquerda da maiúscula em (x, y)."""
    d=_traco(texto); p=alt/7; c=np.floor(((q.u-x)/p+1)*K_).astype(int); l=np.floor(((y+alt-q.v)/p+fonte.TOPO+1)*K_).astype(int); k=f&(c>=0)&(c<d.shape[1])&(l>=0)&(l<d.shape[0]); k[k]=d[l[k],c[k]]<grosso; fx(q,k,*cor); return k
# Letra miúda (3x5) para quando a placa está longe demais para a fonte do estúdio.
MIUDA=dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789,.-$%!',['010101111101101','110101110101110','011100100100011','110101101101110','111100110100111','111100110100100','011100101101011','101101111101101','111010010010111','001001001101010','101101110101101','100100100100111','101111111101101','110101101101101','111101101101111','110101110100100','111101101111001','110101110101101','011100010001110','111010010010010','101101101101111','101101101101010','101101111111101','101101010101101','101101010010010','111001010100111','111101101101111','010110010010111','110001010100111','110001010001110','101101111001001','111100110001110','011100111101111','111001010010010','111101111101111','111101111001110','000000000010100','000000000000010','000000111000000','011110010011110','101001010100101','010010010000010']))
@lru_cache(256)
def _miuda(t):
    c=[]
    for a in t.upper(): c+=[np.zeros((5,2),bool) if a==' ' else np.array([x=='1' for x in MIUDA.get(a,MIUDA['-'])]).reshape(5,3),np.zeros((5,1),bool)]
    return np.concatenate(c[:-1],1)
def letrona(texto,alt,cor='#F3ECD6',grosso=.62):
    """Letra grande com o traço da fonte do estúdio, redesenhada no tamanho: o pixel continua do mesmo tamanho do resto."""
    d=_traco(texto); p=alt/7.; h,w=int(d.shape[0]/K_*p),int(d.shape[1]/K_*p); y,x=np.mgrid[0:h,0:w]; m=d[np.clip(((y+.5)/p*K_).astype(int),0,d.shape[0]-1),np.clip(((x+.5)/p*K_).astype(int),0,d.shape[1]-1)]<grosso
    return np.broadcast_to(hexs(cor)[0],(h,w,3)).astype(np.float32),m
def letra_tela(q,f,linhas,cor,larg,alt):
    """Letreiro de frente que se lê de longe: cada pixel da letra cai em pixels inteiros da TELA, por isso nenhuma haste some. Cabe em
    larg x alt metros, no meio da face; troca sozinho para a letra miúda quando a do estúdio não cabe. De lado, cai na letra lisa."""
    if not f.any(): return
    larg,alt=float(np.max(larg)),float(np.max(alt))      # q.w e q.h, a medida da peça, vêm um número por ponto
    fu,fv=np.median(np.broadcast_to(q.fu,q.u.shape)[f]),np.median(np.broadcast_to(q.fv,q.v.shape)[f]); W,H=float(np.max(q.w)),float(np.max(q.h)); torto=np.ptp(np.broadcast_to(q.fu,q.u.shape)[f])>fu*.05
    G=[fonte.escreve(l)[fonte.TOPO:fonte.TOPO+(9 if ',' in l or l!=l.upper() else 7)] for l in linhas]; M=[_miuda(l) for l in linhas]; n=len(linhas); vao=2+2*any(c in 'ÁÉÍÓÚÂÊÔÃÕÀ' for l in linhas[1:] for c in l)      # o til e o agudo moram no vão entre as linhas
    esc=lambda A,h:min(larg/fu/max(a.shape[1] for a in A),alt/fv/(n*h+(n-1)*vao))
    if torto:
        a=min(alt/(n*1.3),larg*7/max(g.shape[1] for g in G)); [letra_lisa(q,f,l,W/2-G[i].shape[1]*a/14,H/2+((n-1)/2-i)*a*1.4-a/2,a,cor) for i,l in enumerate(linhas)]; return
    e=esc(G,7); A,h=(G,7) if e>=1 else (M,5); k=max(1,int(esc(A,h)+.02))
    def grade(v,p): a=v/p; z=np.exp(2j*np.pi*a[f]).mean(); return np.round(a-np.angle(z)/(2*np.pi)).astype(int)
    c,l=grade(q.u-W/2,fu),-grade(q.v-H/2,fv); T=n*h+(n-1)*vao
    for i,m in enumerate(A):
        x,y=c+(m.shape[1]*k)//2,l+(T*k)//2-i*(h+vao)*k; topo=3 if h==7 and i else 0; m=fonte.escreve(linhas[i])[fonte.TOPO-topo:fonte.TOPO+(9 if m.shape[0]>7 else 7)] if topo else m; y=y+topo*k; o=f&(x>=0)&(y>=0)&(x<m.shape[1]*k)&(y<m.shape[0]*k); o[o]=m[y[o]//k,x[o]//k]; fx(q,o,*cor)
class Aviso(Peca):
    """Placa que só existe quando o estado lhe dá um texto."""
    def hit(s,o,d,longe=None,eps=1e-4):
        t,f=Peca.hit(s,o,d,longe,eps); return (t,f) if s.est.get('texto') else (np.full(np.shape(t),np.inf),f)
def placa_aviso(S,x,z,y=1.,texto=None,larg=1.72,alt=1.54,papel='papel',tinta='preto',nome='placa'):
    """Placa de frente, com as costas em z. Várias linhas: 'A|B'. Sem texto, ela só aparece quando o plano lhe dá um: estado={nome: dict(texto='A|B')}."""
    def t(q):
        a=q.est.get('texto',texto); f=q.face=='frente'; fx(q,f,papel,4); fx(q,f&q.moldura(.0,.0,q.w,q.h,.035),tinta,1)
        if a: letra_tela(q,f,a.split('|'),(tinta,0),larg-.06,alt-.08)
    with S.nome(nome):
        p=S.caixa(x,y,z-.025,larg,alt,.05,papel,tex=t,sombra=False)
        if not texto: p.__class__=Aviso
