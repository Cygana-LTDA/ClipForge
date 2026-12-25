"""O gesto da marca IRISAC: as conversas saem dos celulares em balões, se cruzam e pousam, uma em cada fila, num painel redondo só.
    from acervo.objetos import conversas
    v.plano('irisac', ..., sobre=Sobre(conversas.convergem(lambda t:((40,250),(70,252),(100,250))),(formato.CX,formato.CY)))
    v.plano('floricultura', ..., estado={'cel0':conversas.toque(0),'cel1':conversas.toque(1)})        os celulares do balcão pulam e tremem
Cada cliente é uma linha de CLIENTES: (flor, cor, ícone). Não há nome nem texto de ninguém."""
import numpy as np, formato
from functools import lru_cache
from formato import W,H
from acervo.objetos.flores import Folha,flor,coracao,chave,celular
from acervo.objetos.flores_de_perto import sua,entre
FICHAS=[
 {'id':'desenho_icones_conversa','nome':'ícones de conversa','resumo':'os cinco assuntos: coração, chave inglesa, balão de festa, flor e recado','canal':'irisac','codigo':'icones','exemplo':{'chama':[]}},
 {'id':'desenho_balao_conversa','nome':'balão de conversa','resumo':'balão redondo com a flor e o assunto de um cliente','canal':'irisac','codigo':'balao','exemplo':{'chama':[0,28,True]}},
 {'id':'desenho_painel_vazio','nome':'painel de conversas vazio','resumo':'painel redondo de vidro escuro com aro rosa, ainda vazio','canal':'irisac','codigo':'disco','exemplo':{'chama':[]}},
 {'id':'desenho_painel_conversas','nome':'painel de conversas','resumo':'painel redondo com uma fila por cliente; uma delas pode acender','canal':'irisac','codigo':'painel','exemplo':{'chama':[4,0]}},
 {'id':'desenho_painel_mini','nome':'painel pequeno','resumo':'o painel redondo em miniatura, para pôr em pé num balcão','canal':'irisac','codigo':'painel_mini','exemplo':{'chama':[40]}},
 {'id':'desenho_conversas_convergem','nome':'conversas que convergem','resumo':'balões sobem dos celulares, se cruzam e pousam num painel só','canal':'irisac','codigo':'cena_convergem','exemplo':{'chama':[1.7]}},
 {'id':'desenho_celular_tocando','nome':'celular tocando','resumo':'celular que pula duas vezes e treme enquanto toca','canal':'livre','codigo':'celular_tocando','exemplo':{'chama':[]}},
]
CLIENTES=[('rosa','rosa','casa'),('girassol','amarelo','pia'),('tulipa','lilas','festa'),('margarida','creme','mae'),('bola','ceu','nota')]
def icone(F,x,y,t):
    if t=='casa': coracao(F,x,y,5.4)
    elif t=='pia': G=Folha(16,16); chave(G,8,8,14,48); F.cola(*G.par(),x-8,y-8)
    elif t=='festa': F.elipse(x,y-1,3.6,4.3,0,'laranja',.6); F.linha(x,y+3,x,y+6,('miolo',2))
    elif t=='mae': F.elipse(x,y,4.2,4.2,0,'amarelo',.62); F.linha(x-2,y-1,x-2,y-1,('miolo',1)); F.linha(x+1,y-1,x+1,y-1,('miolo',1)); F.linha(x-2,y+1,x+1,y+1,('miolo',1))
    else: [F.linha(x-4,y-3+i*3,x+(4,2,3)[i],y-3+i*3,('miolo',3)) for i in range(3)]
def icones():
    """Os cinco ícones lado a lado, para olhar; num desenho seu use icone(F, x, y, nome)."""
    F=Folha(100,22); F.ret(0,0,100,22,('papel',5),4); [icone(F,12+i*19,11,q[2]) for i,q in enumerate(CLIENTES)]; return F.par()
@lru_cache(None)
def balao(j,R=17,cor=False):
    """Balão de conversa redondo com a flor e o cartão do cliente j dentro. cor=True: contorno rosa cheio (o pedido dele)."""
    n=int(R*2+10); F=Folha(n,n); c=n/2; tipo,r,ic=CLIENTES[j%5]; b=lambda q:(np.hypot(F.X-c,F.Y-c)<q)
    rab=lambda q:np.maximum(np.abs((F.X-(c-R*.62))-(F.Y-(c+R*.80))*-.5)-(q+1.5),(F.Y-(c+R*1.12+q)))<0; tail=(F.Y>c+R*.5)&rab(1.6)&(F.X<c)
    F.cor(b(R+1.6)|tail,('rosa',3 if cor else 4)); F.cor(b(R),('papel',5 if cor else 4)); F.tom(b(R)&~(np.hypot(F.X-c+1.5,F.Y-c+1.5)<R),'papel',.58)
    q=R/17; flor(F,c-R*.34,c-R*.10,R*.40,tipo,r,0,False); F.ret(c+R*.10,c-R*.32,c+R*.80,c+R*.36,('papel',3)); F.ret(c+R*.10+1,c-R*.32+1,c+R*.80-1,c+R*.36-1,('papel',5)); 
    if R>=14: icone(F,c+R*.45,c+R*.02,ic)
    else: F.elipse(c+R*.45,c+R*.02,1.8,1.8,0,'rosa' if ic=='casa' else 'azul' if ic=='pia' else 'laranja',.6)
    return F.i,F.m
@lru_cache(None)
def disco(R=74):
    """O painel redondo vazio: vidro escuro, aro rosa, brilho."""
    n=R*2+8; F=Folha(n,n); c=n/2; d=np.hypot(F.X-c,F.Y-c); F.cor(d<R+2.5,('rosa',1)); F.cor(d<R+1.2,('rosa',4)); F.cor(d<R-1.2,('rosa',3)); F.cor(d<R-3.2,('noite',0)); F.cor(d<R-4.2,('noite',2)); k=(d<R-4.2)&((F.X-c)*.5+(F.Y-c)>R*.55); F.cor(k,('noite',1)); a=(d>R-8)&(d<R-6.6)&(F.X-c<-R*.25)&(F.Y-c<-R*.35); F.cor(a,('noite',4)); return F.i,F.m
LINHAS=[(1,-42),(0,-14),(2,14),(3,42)]      # (cliente, linha em relação ao centro do painel de raio 74)
def painel(cheias=4,acesa=False,t=0.,R=74):
    """O painel com uma fila por cliente: flor, cartão e a conversa dele em barrinhas. acesa = realça a linha das rosas."""
    F=Folha(R*2+8,R*2+8); F.cola(*disco(R),0,0); c=F.w/2; e=R/74
    for j,dy in LINHAS[:cheias]:
        y=c+dy*e; hw=min(56,np.sqrt(max((R-12)**2-(abs(dy)*e+11*e)**2,1))); x0=c-hw; x1=c+hw; on=acesa is not False and j==int(acesa); F.ret(x0,y-11.5*e,x1,y+11.5*e,('rosa',3) if on else ('noite',3),5); F.ret(x0+1,y-10.5*e,x1-1,y+10.5*e,('papel',4) if on else ('noite',2),4)
        tipo,r,ic=CLIENTES[j]; flor(F,x0+13*e,y,8.2*e,tipo,r,0,False); F.ret(x0+25*e,y-7*e,x0+42*e,y+7*e,('papel',3)); F.ret(x0+26*e,y-6*e,x0+41*e,y+6*e,('papel',5)); icone(F,x0+33.5*e,y,ic)
        for k in range(2): L=(x1-x0-54*e)*(.95,.6)[(k+j)%2]; F.ret(x0+48*e,y-5*e+k*6*e,x0+48*e+L,y-2*e+k*6*e,(('rosa',3),('rosa',5))[k] if on else (('noite',5),('noite',4))[k],1)
    return F.par()
@lru_cache(None)
def painel_mini(R=20):
    """O painel pequeno, para o balcão da loja: três filas coloridas."""
    n=R*2+4; F=Folha(n,n); c=n/2; d=np.hypot(F.X-c,F.Y-c); F.cor(d<R+1.2,('rosa',1)); F.cor(d<R+.3,('rosa',3)); F.cor(d<R-1.6,('noite',1)); q=R/20
    for j,(cr,dy) in enumerate((('rosa',-8),('amarelo',0),('lilas',8))): y=c+dy*q; hw=np.sqrt((R-4*q)**2-(abs(dy)*q+2*q)**2); F.elipse(c-hw+3*q,y,2.8*q,2.8*q,0,cr,.6); F.ret(c-hw+7.5*q,y-2.2*q,c+hw,y+2.2*q,('papel',4) if j==0 else ('noite',4),1)
    return F.i,F.m
def _curva(P,u):
    a,b,c,d=[np.array(p,float) for p in P]; v=1-u; return a*v**3+3*b*v*v*u+3*c*v*u*u+d*u**3
def convergem(origens,centro=None,R=74,abre=1.15,pousos=(1.55,1.85,2.10,2.35),destaque=2.9,ini=.10):
    """Balões saem dos aparelhos (origens em pixels da tela, função de t), sobem dos dois lados em curva, se cruzam e pousam cada um na sua
    fila do painel redondo. O gesto da marca: tudo converge para um lugar só.
    centro = o do painel (na tela em pé, (90,112)); abre = quando ele se abre; pousos = quando cada balão chega; destaque = quando a fila do primeiro acende."""
    centro=centro or formato.escolhe((90,112),(240,120))
    q=((1,-1),(0,1),(2,1),(1,-1))      # de que aparelho sai e para que lado abre a curva do cliente j
    def f(t):
        F=Folha(W,H); O=origens(t); e=sua(entre(t,abre,abre+.42)); cx,cy=centro
        if e>0:
            n=sum(t>=p for p in pousos)
            if e>=.985 or t>abre+.5: g=int((t-destaque)/.21); i,m=painel(n,False if t<destaque else (1,0,2,3,1,0)[min(g,5)]); F.cola(i,m,cx-m.shape[1]/2,cy-m.shape[0]/2)
            else: i,m=disco(max(4,int(R*e))); F.cola(i,m,cx-m.shape[1]/2,cy-m.shape[0]/2)
        for n_,(j,dy) in enumerate(LINHAS):
            o,s=q[n_]; a=ini+n_*.16; b=pousos[n_]
            if not a<=t<b: continue
            u=entre(t,a,b); u=u*u*(3-2*u)*.6+u*.4; y=cy+dy; hw=min(56,np.sqrt(max((74-12)**2-(abs(dy)+11)**2,1))); P=[O[o],(cx-10+s*formato.escolhe(8,60),O[o][1]-112),(cx+s*formato.escolhe(112,170),cy-34),(cx-hw+13,y)]; x,yy=_curva(P,u)
            R_b=int(round(6+13*sua(entre(u,0,.25))-9*sua(entre(u,.80,1.)))); 
            for k in range(1,5):
                w=max(0,u-.035*k); X,Y=_curva(P,w); F.elipse(X,Y,max(1,2.6-.5*k),max(1,2.6-.5*k),0,'rosa',.75,.1) if k*.035<u else None
            i,m=balao(j,max(6,R_b),j==0); F.cola(i,m,x-m.shape[1]/2,yy-m.shape[0]/2)
        for j,p in enumerate(pousos):
            if p<=t<p+.17: y=cy+LINHAS[j][1]; [F.linha(cx+a*62,y+b,cx+a*(70+30*(t-p)),y+b*1.6,('rosa',5),2) for a in(-1,1) for b in(-6,0,6)]
        return F.par()
    return f
def cena_convergem(t=3.):
    """O instante t de `convergem`, com três celulares parados embaixo: para olhar."""
    O=formato.escolhe(((40,262),(78,266),(116,262)),((150,232),(240,238),(330,232))); F=Folha(W,H)
    for (x,y),c in zip(O,('rosa','folha','ceu')): i,m=celular(c,True,1.); F.cola(i,m,x-11,y)
    i,m=convergem(lambda t:O)(t); F.cola(i,m,0,0); return F.par()
def toque(i,ini=0.,fim=99.,x=0.,z=0.):
    """Celular que toca: pula duas vezes e treme, cada um (i = 0, 1, 2...) no seu ritmo. Devolve f(t) -> dict(x, y, z) em metros, para estado={'cel0': toque(0)}."""
    def f(t):
        if not ini<=t<fim: return dict(x=x,z=z)
        u=(t*2.6+i*.37)%1; h=abs(np.sin(np.pi*u*2))*(.10 if u<.5 else .05); return dict(x=x+(.014 if int(t*12+i)%2 else -.014),y=h,z=z)
    return f
def celular_tocando(cor='rosa',i=0,ini=0.,fim=99.,k=2.):
    """f(t) -> (img, m): o celular de flores.celular a pular e tremer. k = tamanho."""
    p=toque(i,ini,fim)
    def f(t):
        q=p(t); a,m=celular(cor,ini<=t<fim and int(t*12)%4<3,k); F=Folha(m.shape[1]+6,m.shape[0]+int(12*k)); F.cola(a,m,3+round(q['x']*100),F.h-m.shape[0]-round(q.get('y',0.)*110*k/1.)); return F.par()
    return f
