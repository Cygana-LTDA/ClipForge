"""Objetos de casa. O lugar em que eles nasceram está em acervo/lugares/casa.py."""
import numpy as np
from salas import *
from acervo.objetos.cartaz import cartaz,FW,FH
from acervo.objetos.escritorio import papel_impresso
FICHAS=[
 {'id': 'notebook_lista', 'resumo': 'notebook com lista de duas opções e visto', 'canal': 'livre', 'cores': 'casa.cores', 'exemplo': {'args': [0, 3], 'kw': {'y': 0, 'giro': 0}}},
 {'id': 'impressorinha', 'resumo': 'impressora de casa, com papel que sai', 'canal': 'livre', 'cores': 'casa.cores', 'exemplo': {'args': [0, 3], 'kw': {'y': 0}}},
 {'id': 'caixa_do_gato', 'resumo': 'caixa de papelão com abas que abrem', 'canal': 'livre', 'cores': 'casa.cores', 'exemplo': {'args': [0, 3], 'kw': {'y': 0}}},
 {'id': 'arranhador', 'resumo': 'arranhador de gato', 'canal': 'livre', 'cores': 'casa.cores'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'arranhador': {'args': [0, 3]},
}

def tela_lista(q,f):
    """Lista de duas linhas, com uma marcada. est: titulo, opcoes=(a, b), linha = 0..1 (a marcada), certo = 1 mostra o visto."""
    if not f.any(): return
    est=q.est; t=telas.Quadro(q,f,.012); W_,H_=t.larg,t.alt; B=lambda x,y,w,h,c:t.ret(x,y,w,h,c)
    if W_<60: t.fundo(('ardosia',1)); B(2,2,W_-4,max(1,H_//8),('vermelho',3)); B(3,H_//3,W_-6,max(1,H_//5),('papel',3)); B(3,H_*2//3,W_-6,max(1,H_//5),('papel',3)); return
    def esc(s,x,y,c,tam='p'):
        m=fonte.escreve(s,tam); l,k=(t.l-y).astype(int),(t.c-x).astype(int); g=(l>=0)&(l<m.shape[0])&(k>=0)&(k<m.shape[1])&t.m; g[g]=m[l[g],k[g]]; t.pinta(g,c)
    t.fundo(('papel',4)); B(0,0,W_,17,('vermelho',3)); B(0,17,W_,1,('vermelho',1)); esc(est.get('titulo','IMPRESSORAS'),7,2,('alvo',5)); [B(W_-10-i*7,6,4,4,('vermelho',5 if i else 4)) for i in range(3)]
    opc=est.get('opcoes',('ESCRITÓRIO','CASA')); lin=est.get('linha',0.); hl=(H_-24)//2; y0=21
    for i in (0,1): B(4,y0+i*hl+1,W_-8,hl-4,('papel',3))
    ys=int(round(y0+lin*hl)); B(3,ys,W_-6,hl-2,('vermelho',2)); B(4,ys+1,W_-8,hl-4,('vermelho',3))
    for i,nome in enumerate(opc):
        y=y0+i*hl; em=abs(lin-i)<.5; c=('alvo',5) if em else ('preto',2); m=y+hl//2
        ic=('.xxxxxx.\n.x.xx.x.\n.xxxxxx.\n.x.xx.x.\n.xxxxxx.\n.x.xx.x.\n.xxxxxx.\n.xx..xx.\n.xx..xx.' if i==0 else '....x....\n...xxx...\n..xxxxx..\n.xxxxxxx.\nxxxxxxxxx\n.xxxxxxx.\n.xx...xx.\n.xx...xx.\n.xx...xx.'); ic='\n'.join(''.join(k*2 for k in r) for r in ic.split('\n') for _ in (0,1)); t.desenho(9,m-10,ic,{'x':c}); esc(nome,33,m-11,c,'g' if W_>110 else 'p')
        if em and est.get('certo',0)>.5: t.desenho(W_-24,m-6,'...........xx\n..........xxx\n.........xxx.\nxx......xxx..\nxxx....xxx...\n.xxx..xxx....\n..xxxxxx.....\n...xxxx......\n....xx.......',{'x':('alvo',5)})
def notebook_lista(S,x,z,y=.74,giro=180,w=.42,h=.29):
    with S.em(x,z,y,giro):
        S.caixa(0,0,-.13,w,.02,.28,'metal',.1,tex=lambda q:(q.pinta((q.face=='topo')&q.ret(.03,.11,q.w-.03,q.h-.03),cor=('preto',2)),q.pinta((q.face=='topo')&q.ret(.03,.11,q.w-.03,q.h-.03)&((np.mod(q.v,.034)<q.fv)|(np.mod(q.u+.008*np.floor(q.v/.034),.034)<q.fu)),cor=('preto',4)),fx(q,(q.face=='topo')&q.ret(q.w*.36,.02,q.w*.64,.09),'metal',2)))
        S.caixa(0,.02,.02,w,h,.016,'metal',.08,tex=lambda q:(fx(q,q.face=='frente','preto',1),tela_lista(q,q.face=='frente'),[fx(q,(q.face=='tras')&(np.hypot(q.u-q.w/2+a,q.v-q.h/2+b)<r),*c) for a,b,r,c in ((0,.012,.032,('amar',3)),(-.034,-.022,.013,('amar',3)),(-.012,-.036,.013,('amar',3)),(.012,-.036,.013,('amar',3)),(.034,-.022,.013,('amar',3)))]),incl=-14)
def impressorinha(S,x,z,y=.74):
    """Impressora de casa. Estados: 'imp2' (dict x, tomba...) o conjunto; 'led2' dict(luz); 'papel2' pelo controle 'sai2' 0..1 (o cartaz sobe por cima)."""
    with S.nome('imp2',pivo=(x,y,z)),S.em(x,z,y):
        with S.junto(): S.caixa(0,.012,0,.50,.17,.36,'alvo',-.02,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.07,.035,q.w-.07,.085),'preto',1),fx(q,(q.face=='frente')&q.ret(.09,.035,q.w-.09,.045),'papel',3))); S.caixa(0,.182,.02,.46,.06,.30,'alvo',.04)
        for a in (-1,1): S.caixa(a*.2,0,-.12,.05,.014,.05,'preto')
        with S.nome('led2'): S.caixa(.165,.135,-.182,.075,.028,.008,'preto',tex=lambda q:fx(q,(q.face=='frente'),*(('led',4) if q.est.get('luz',0)>.5 else ('vermelho',2))),sombra=False); S.caixa(-.17,.135,-.182,.07,.028,.008,'ardosia',tex=lambda q:fx(q,(q.face=='frente'),*(('luz',4) if q.est.get('luz',0)>.5 else ('preto',2))),sombra=False)
        S.caixa(0,.238,.03,.36,.012,.05,'preto',.05)
        with S.nome('papel2'): papel_impresso(S,0,-.135,.03,lambda k,e:cartaz(k),frente=True,w=.27,h=.27*FH*4/FW/3)
    S.controles['sai2']=lambda v:{'papel2':dict(y=.40*v,visivel=v>.01)}
def caixa_do_gato(S,x,z,y=.74,w=.50,h=.33,d=.40):
    """Caixa de papelão grande, com as abas soltas (cabe um gato). 'caixa' treme inteira; abas pelo controle 'abas' 0..1."""
    def t(q):
        f=q.face=='frente'; fx(q,(q.face=='topo')&q.ret(.02,.02,q.w-.02,q.h-.02),'papelao',0)
        q.pinta(f&(np.abs(q.u-q.w/2)<.028)&(q.v>q.h-.07),cor=('papelao',5)); 
        for m in (f&q.ret(.05,.06,.23,.17)&~q.ret(.07,.10,.21,.13),f&q.ret(.09,.17,.19,.21)): q.pinta(m,cor=('papelao',1))
        for i in (0,1): fx(q,f&(np.abs(q.u-.33-i*.07)<.028*np.clip((.20-q.v)/.05,0,1))&(q.v>.15)&(q.v<.20),'papelao',1); fx(q,f&(np.abs(q.u-.33-i*.07)<.008)&(q.v>.08)&(q.v<=.15),'papelao',1)
    with S.nome('caixa',pivo=(x,y,z)),S.em(x,z,y):
        S.caixa(0,0,0,w,h,d,'papelao',.03,tex=t)
        with S.nome('aba_e',pivo=(-w/2,h,0)): S.caixa(-w/2+.115,h,0,.23,.012,d,'papelao',.09)
        with S.nome('aba_d',pivo=(w/2,h,0)): S.caixa(w/2-.115,h+.004,0,.23,.012,d,'papelao',.05)
    S.controles['abas']=lambda v:{'aba_e':dict(tomba=18+140*v),'aba_d':dict(tomba=-14-140*v)}
def arranhador(S,x,z):
    S.caixa(x,0,z,.62,.06,.5,'olivac',.02); S.cilindro(x-.12,.06,z,.055,.72,'corda',.05,tex=lambda q:q.pinta(np.mod(q.v,.045)<.02,nivel=-1)); S.caixa(x-.04,.78,z,.50,.05,.42,'olivac',.06); S.cilindro(x+.10,.83,z,.05,.52,'corda',.05,tex=lambda q:q.pinta(np.mod(q.v,.045)<.02,nivel=-1)); S.cilindro(x+.05,1.35,z,.21,.13,'olivac',.02,r2=.23); S.caixa(x-.24,.60,z-.1,.008,.18,.008,'papel',sombra=False); S.cilindro(x-.24,.55,z-.1,.03,.05,'vermelho',.1)
def cores():
    """As cores que o lugar e os móveis soltos usam."""
    rampa('parede','#3A3230','#5B4D43','#7F6C57','#A48C6C','#C4AB84','#DEC9A0'); rampa('tetoc','#2E2829','#473C38','#665748','#85725B','#A38E70','#BFA986')
    rampa('taco','#241817','#3E2822','#5C3C2D','#7B533A','#9A6D4A','#B88A60'); rampa('olivac','#1D2016','#323722','#4B5230','#687044','#8A915C','#AFB37C'); rampa('corda','#4A3626','#6E5238','#94724C','#B79465','#D3B584','#E8D2A6')
    rampa('noitec','#141321','#1E1B2E','#2C263D','#41334D','#5C4458','#80606A'); rampa('amar','#4A3018','#8A5F1E','#C0902C','#E4B848','#F4D67C','#FBEBB0'); rampa('caix','#3A2A24','#5C4232','#80604A','#A5805E','#C6A47C','#E0C6A0')
