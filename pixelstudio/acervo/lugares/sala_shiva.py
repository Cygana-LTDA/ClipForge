"""Shiva Labs: laboratório de reparos, de dia. Bancada em primeiro plano à esquerda, janela na parede DIREITA."""
import sys
from motor import *
import telas
FICHAS=[
 {'id': 'shiva', 'nome': 'Shiva', 'resumo': 'bancada de conserto clara, azulejada', 'canal': 'shiva'},
]
# rampas da casa: cinza-claro de leve quente, sombra puxando ao roxo
rampa('parede','#4B4552','#7B7480','#ABA4A4','#CDC8C1','#DEDACF','#EEEADF')
rampa('junta','#443E4B','#6F6875','#9C9596','#BEB8B2','#CFCAC0','#E0DBD1')     # a mesma parede, meio passo mais escura
rampa('teto','#5A5460','#8B8488','#B4ADAA','#CFC9C0','#DFDACF','#EFEBE0')
rampa('piso','#2F2B37','#4B4651','#6A646B','#87817F','#A09A93','#B8B2A6')
rampa('junta_piso','#282430','#403B47','#5B555E','#77716F','#8F8983','#A49E94')
rampa('tampo','#4A4550','#7D7680','#ADA6A3','#CDC7BC','#E2DDD0','#F5F1E4')
rampa('gaveta','#3A3641','#5C5660','#837C80','#A8A19D','#C3BDB3','#DBD6C9')
rampa('ceu','#A9B4B8','#BCC5C5','#CDD3CE','#DBDDD3','#E8E6D8','#F4F0E1'); rampa('predio','#74808A','#87929A','#98A2A8','#A9B2B5','#BAC1C0','#CBCFCA')
rampa('placa','#0F1C1B','#1B302B','#2A4A3C','#3F674E','#5F8763','#8FAE7E'); rampa('cobre','#2E1714','#56291F','#87452F','#B56A42','#D3925E','#EBBB86')
rampa('ocre','#3A2418','#6B4422','#9C6A2C','#C58F3C','#DDB05A','#EBCB84'); rampa('luzb','#B9B4AC','#D6D1C6','#EBE7DB','#F6F3E8','#FCFAF1','#FFFFFA')
S=Sala(cx=74,horiz=155,olho=1.85); DIR,FUNDO,TETO,ESQ=1.75,6.2,4.8,-2.3; AZ=2.12
JAN=(4.35,1.32,5.62,2.72)

# funções novas ---------------------------------------------------------------------------------------------------
def comodo_dir(S,esq,dir,fundo,teto,vaos_dir=(),tex_dir=None,tex_fundo=None,tex_piso=None,tex_teto=None,frente=.5,esp=.22,mat='parede',mat_piso='piso',mat_teto='teto'):
    """Cômodo com a parede DIREITA à vista, com vãos (z0,y0,z1,y1). A esquerda fica fora do quadro e não é criada."""
    S.esq,S.fundo,S.teto,S.esp,S.dir=esq,fundo,teto,esp,dir; k=dict(sombra=False)
    with S.nome('parede_dir'),S.junto():
        a=frente
        def por(b,c,y0,y1): S.caixa(dir+esp/2,y0,(b+c)/2,esp,y1-y0,c-b,mat,tex=tex_dir,**k)
        for z0,y0,z1,y1 in sorted(vaos_dir): por(a,z0,0,teto); por(z0,z1,0,y0); por(z0,z1,y1,teto); a=z1
        por(a,fundo,0,teto)
    S.caixa((esq+dir)/2,0,fundo+esp/2,dir-esq,teto,esp,mat,tex=tex_fundo,**k)
    with S.nome('piso'): S.caixa((esq+dir)/2,-.1,(frente+fundo)/2,dir-esq,.1,fundo-frente,mat_piso,tex=tex_piso,**k)
    with S.nome('teto'): S.caixa((esq+dir)/2,teto,(frente+fundo)/2,dir-esq,.1,fundo-frente,mat_teto,tex=tex_teto,**k)
def janela_dir(S,vao,colunas=2,linhas=2,mat='preto',e=.05,rec=.10):
    z0,y0,z1,y1=vao; x=S.dir+rec; zm=(z0+z1)/2; k=dict(sombra=False)
    with S.junto():
        for y in (y0,y1-e): S.caixa(x,y,zm,e,e,z1-z0,mat,-.05,**k)
        for i in range(colunas+1): S.caixa(x,y0,z0+e/2+i*(z1-z0-e)/colunas,e,y1-y0,e,mat,-.05,**k)
        for i in range(1,linhas): S.caixa(x,y0+i*(y1-y0)/linhas-e/2,zm,e,e,z1-z0,mat,-.05,**k)
    S.caixa(S.dir-.03,y0-.05,zm,.18,.05,z1-z0+.12,'tampo',tex=lambda q:(q.pinta(q.face=='topo',cor=('tampo',5)),q.pinta(q.face=='esq',cor=('tampo',3)),q.pinta(q.face=='frente',cor=('tampo',4))),**k)
def barra(S,a,b,z,e=.03,mat='metal',tom=0.,d=None):
    """Barra fina entre dois pontos (x, y) num plano z: braço de luminária, tirante."""
    dx,dy=b[0]-a[0],b[1]-a[1]; L=np.hypot(dx,dy); return S.caixa((a[0]+b[0])/2,(a[1]+b[1])/2-L/2,z,e,L,d or e,mat,tom,tomba=np.degrees(np.arctan2(-dx,dy)))
def banco(S,x,z,h=.62,r=.19):
    """Banco redondo de oficina: assento preto, haste e aro de metal, base de disco."""
    S.cilindro(x,0,z,r*1.02,.035,'metal',-.08,r2=r*.9,tex=lambda q:(q.pinta(q.face=='topo',cor=('metal',3)),q.pinta(q.face!='topo',cor=('metal',1)))); S.cilindro(x,.035,z,.028,h-.12,'metal',.05)
    S.cilindro(x,.20,z,r*.80,.025,'metal',.05,furo=r*.68,sombra=False,tex=lambda q:(q.pinta(q.face=='topo',cor=('metal',4)),q.pinta(q.face!='topo',cor=('metal',2))))
    S.cilindro(x,h-.085,z,r*.95,.02,'metal'); S.cilindro(x,h-.065,z,r,.065,'preto',.04)

# cômodo ----------------------------------------------------------------------------------------------------------
def azulejo(q,a,f,lado):
    """Azulejo 30 x 15 em fiada desencontrada até AZ; em cima, tinta lisa com o corte inclinado da marca, só no tom."""
    b=lado&(q.y<AZ); fi=np.floor(q.y/.15); ju=q.grade(q.y,q.fv*(1.45 if a is q.z else 1),.15)|(np.mod(a+.15*np.mod(fi,2),.30)<f)
    q.pinta(b,soma=.14 if a is q.x else 0.); q.pinta(b&ju,'junta'); q.pinta(lado&q._fio(q.y,q.fv,AZ,.03),cor=('gaveta',2)); q.pinta(lado&q._fio(q.y,q.fv,AZ+.035,.01),soma=.10)
    q.pinta(lado&(q.y<.12),cor=('preto',2)); q.pinta(lado&q._fio(q.y,q.fv,.13,.01),cor=('preto',4))
def fundo(q):
    f=q.face=='frente'; q.pinta(f,soma=.08); azulejo(q,q.x,q.fu,f)
def direita(q):
    f=q.face=='esq'; q.pinta(f,soma=.03); azulejo(q,q.z,q.fu,f); q.pinta(f&(q.z>FUNDO-.16),nivel=-1)
    q.pinta(~f&(q.face=='frente'),cor=('tampo',4)); q.pinta(~f&(q.face=='topo'),cor=('tampo',5)); q.pinta(~f&(q.face=='base'),cor=('tampo',2))
def piso(q):
    f=q.face=='topo'; l=.6; i,j=np.floor((q.x-.17)/l).astype(int),np.floor(q.z/l).astype(int)
    q.pinta(f,soma=.05+np.array([-.06,0,0,.0,.05])[(acaso_v(i,j,3)*5).astype(int)]); q.pinta(f&(q.grade(q.x-.17,q.fu,l)|q.grade(q.z,q.fv,l)),'junta_piso'); b=f&(q.x<-.075)&(q.z>2.5)&(q.z<3.74); q.pinta(b,tom=.22); q.pinta(b&(q.z>3.3),tom=.08)
def teto(q):
    q.pinta(q.face=='base',cor=('teto',2)); l=(q.z>5.15)&(q.z<5.5); q.pinta(l,cor=('luzb',4)); q.pinta((q.z>5.5)&(q.z<5.5+q.fv*1.01),cor=('teto',1)); q.pinta(q.z>5.95,cor=('teto',1))
comodo_dir(S,ESQ,DIR,FUNDO,TETO,[JAN],tex_dir=direita,tex_fundo=fundo,tex_piso=piso,tex_teto=teto)
janela_dir(S,JAN)
S.ceu=cidade(S.cx,163,[(-99,('ceu',5)),(10,('ceu',4)),(34,('ceu',3)),(60,('ceu',2))],[('predio',4,34,8),('predio',2,22,7)],janelas=('predio',1))
S.sol=dict(dir=(-1,.42,-1.05),panos=[(2.62,3.35,3.30,5.0),(3.40,3.35,4.08,5.0)],forca=.17)   # janela alta fora do quadro: o corte inclinado na parede
S.grao=0

# painel de ferramentas -------------------------------------------------------------------------------------------
def ferramentas(q):
    """Ferramentas em pé num trilho, desenhadas 1:1 em pixels; x a partir da esquerda do miolo, y a partir do trilho."""
    f=q.face=='frente'; X=q.px-q.px[f].min()-4; Y=q.py[f].max()-5-q.py; q.pinta(f&(X%4==3)&(Y%4==0)&(Y>0),cor=('preto',3))
    def P(x,y,w,h,c,n): q.pinta(f&(X>=x)&(X<x+w)&(Y>=y)&(Y<y+h),cor=(c,n))
    def cabo(x,h,c,n): P(x,0,3,h,c,n); P(x,0,1,h,c,min(5,n+1)); P(x+2,0,1,h,c,n-1); P(x,h-2,3,1,c,n-1)
    def chave(x,h,l,c,n): cabo(x,h,c,n); P(x+1,h,1,l,'metal',4); P(x+1,h+l-1,1,1,'metal',5)
    chave(1,10,13,'papel',3); chave(7,11,10,'vermelho',3); chave(13,8,8,'papel',3)
    P(19,0,1,17,'metal',4); P(22,0,1,17,'metal',3); P(19,0,4,4,'metal',4); P(20,16,1,5,'metal',5); P(21,16,1,5,'metal',3)      # pinça
    cabo(26,8,'madeira',4); P(27,8,1,5,'metal',4)
    for k in range(3): P(26-k//2,13+k*2,3+k//2*2,2,'metal',4); P(26-k//2,13+k*2,1,2,'metal',5)                               # espátula
    P(33,0,1,10,'madeira',5); P(34,0,1,10,'madeira',3); P(32,10,4,3,'metal',4); P(32,12,4,1,'metal',2); P(32,13,4,5,'papel',4); P(35,13,1,5,'papel',2); P(33,18,2,2,'papel',4)  # pincel
    P(42,0,1,9,'metal',4); P(43,0,1,9,'metal',2); P(41,9,4,8,'metal',4); P(39,11,8,4,'metal',4); P(40,10,6,6,'metal',4); P(41,10,4,6,'ceu',0); P(40,11,6,4,'ceu',0); P(41,13,2,2,'ceu',5)   # lupa
    P(-1,-2,49,2,'metal',4); P(-1,-3,49,1,'metal',1)
with S.nome('painel'):
    painel(S,-.74,1.55,1.30,.86,'preto',moldura='metal',tex=ferramentas)
# bancada ---------------------------------------------------------------------------------------------------------
BX,BZ,BW,BD,BH=-.70,3.32,1.26,.84,.92
def bancada(S):
    with S.em(BX,BZ):
        S.caixa(0,BH-.055,0,BW,.055,BD,'tampo',tex=lambda q:(q.pinta(q.face!='topo',cor=('tampo',3)),q.pinta(q.face=='topo',cor=('tampo',4)),q.pinta((q.face!='topo')&(q.v<q.fv*1.5),cor=('preto',2)))).brilho=.0
        for a in (-1,1):
            for b in (-1,1): S.caixa(a*(BW/2-.05),0,b*(BD/2-.05),.055,BH-.055,.055,'preto',.05,sombra=a>0)
        S.caixa(0,BH-.13,-BD/2+.05,BW-.1,.075,.04,'preto',.05)
        S.caixa(0,.16,0,BW-.1,.04,BD-.08,'metal',.02)
        def gav(q):
            f=q.face=='frente'; q.pinta(f&q.grade(q.v,q.fv,q.h/3),cor=('gaveta',1))
            q.pinta(f&q.grade(q.v+q.fv,q.fv,q.h/3),cor=('gaveta',5))
            for i in range(3): q.pinta(f&q.ret(q.w*.32,(i+.62)*q.h/3,q.w*.68,(i+.62)*q.h/3+q.fv*2),cor=('preto',2))
        S.caixa(-.02,.20,-.02,.52,.58,.70,'gaveta',.12,tex=lambda q:(gav(q),q.pinta(q.face=='dir',cor=('gaveta',0))))
        S.caixa(.40,.20,.24,.40,.66,.03,'preto',tex=lambda q:q.pinta(q.u>-1,cor=('preto',2)))
        S.caixa(.40,.64,-.33,.38,.20,.04,'preto',tex=lambda q:q.pinta(q.u>-1,cor=('preto',2)))     # fecha a fresta por onde a luz fazia um risco no piso
        def org(q): f=q.face=='frente'; q.pinta(f,tom=.40); q.pinta(f&(q.v>q.h-.045),tom=.72); q.pinta(f&(q.v>q.h-.045-q.fv)&(q.v<=q.h-.045),tom=.2); q.pinta(q.face=='topo',cor=('preto',2)); q.pinta(f&q.ret(q.w*.28,q.h*.30,q.w*.72,q.h*.30+q.fv*4),cor=('papel',4)); q.pinta(f&q.ret(q.w*.28,q.h*.30,q.w*.72,q.h*.30+q.fv*1),cor=('papel',2))
        S.caixa(.415,.20,-.12,.27,.23,.42,'metal',.12,tex=org); S.caixa(.415,.43,-.12,.25,.20,.40,'gaveta',.02,tex=org)
with S.nome('bancada'): bancada(S)
with S.em(BX,BZ,BH):
    S.caixa(.14,0,-.02,.72,.012,.66,'preto',tex=lambda q:(q.pinta(q.face=='topo',cor=('preto',2)),q.pinta(q.face!='topo',cor=('preto',3))))     # manta
def notebook(q):
    """Base sem a tampa: cooler e tubo de cobre em cima, placa, memória vermelha e, embaixo, a bateria."""
    f=q.face=='topo'; W_,H_=q.w,q.h; r=lambda a,b,c,d:f&q.ret(a*W_,b*H_,c*W_,d*H_)
    q.pinta(f,cor=('metal',4)); q.pinta(~f,cor=('metal',2)); q.pinta(r(.04,.07,.96,.95),cor=('placa',2))
    q.pinta(r(.07,.10,.93,.36),cor=('preto',1))
    for i in range(3): q.pinta(r(.09+.28*i,.13,.35+.28*i,.33),cor=('preto',3))
    for i in (1,2): q.pinta(r(.355+.28*(i-1),.10,.355+.28*(i-1)+.02,.36),cor=('metal',2))
    cx,cy=.20*W_,.68*H_; d=np.hypot(q.u-cx,q.v-cy); q.pinta(f&(d<.080),cor=('metal',4)); q.pinta(f&(d<.064),cor=('preto',1)); q.pinta(f&(d<.022),cor=('metal',4))
    q.pinta(r(.35,.78,.72,.86),cor=('cobre',4)); q.pinta(r(.44,.54,.62,.84),cor=('metal',4)); q.pinta(r(.72,.46,.92,.88),cor=('vermelho',4)); q.pinta(r(.72,.46,.92,.52),cor=('cobre',5))
def tela_off(q):
    f=q.face=='frente'
    if q.est.get('tela','off')!='off': q.pinta(f,cor=('preto',3)); return telas.pinta_tela(q,f,q.est['tela'],q.est.get('v',0.),.02)
    q.pinta(f,cor=('preto',3)); m=f&q.ret(.022,.03,q.w-.022,q.h-.02); q.pinta(m,cor=('preto',1)); k=q.u-q.v*.6; q.pinta(m&(k>.20)&(k<.30),cor=('preto',2)); q.pinta(m&(k>.33)&(k<.35),cor=('preto',2))
with S.nome('notebook'),S.em(BX+.14,BZ-.02,BH+.012):
    S.caixa(0,0,.10,.40,.07,.03,'metal',-.1)
    S.caixa(0,.055,0,.52,.03,.36,'metal',tex=notebook,incl=-24)
    S.caixa(0,.125,.20,.52,.35,.018,'metal',tex=tela_off,incl=10)
    for a in (-1,1): S.caixa(a*.17,.115,.165,.07,.04,.04,'metal',.05)
def multimetro(S,x,z):
    def t(q):
        f=q.face=='frente'; X=q.px-q.px[f].min(); Y=q.py-q.py[f].min(); q.pinta(f,cor=('ocre',3)); q.pinta(f&(X==0),cor=('ocre',4)); q.pinta(f&(X>=1)&(X<=5)&(Y>=2)&(Y<=5),cor=('ceu',1)); q.pinta(f&(X>=2)&(X<=4)&(Y>=7)&(Y<=9),cor=('preto',2)); q.pinta(f&(X==3)&(Y==7),cor=('papel',5))
        q.pinta(f&((X==1)|(X==5))&(Y==11),cor=('preto',1))
    S.caixa(x,.0,z,.10,.18,.045,'ocre',tex=t,incl=0)
def bandeja(S,x,z,w=.17,d=.15):
    S.caixa(x,0,z,w,.03,d,'metal',.05,tex=lambda q:(q.pinta((q.face=='topo')&q.ret(q.fu,q.fv,q.w-q.fu,q.h-q.fv),cor=('metal',1)),q.pinta((q.face=='topo')&q.ret(q.fu,q.fv,q.w-q.fu,q.h-q.fv)&((q.px*2+q.py*3)%5==0),cor=('metal',5))))
def frasco(S,x,z,liq='ceu',tampa='vermelho',r=.035,h=.13,mat='tampo'):
    S.cilindro(x,0,z,r,h,mat,.05,tex=lambda q:q.pinta((q.face=='lado')&(q.v>h*.25)&(q.v<h*.62),liq)); S.cilindro(x,h,z,r*.55,.05,tampa,.05)
with S.em(BX,BZ,BH):
    with S.nome('multimetro'): multimetro(S,.50,.12)
    with S.nome('bandeja'): bandeja(S,.50,-.20)
    with S.nome('frasco'): frasco(S,-.36,-.12,'preto')
# luminária articulada
lz=BZ+.20; b0=(BX-.21,BH+.02); b1=(BX-.29,BH+.40); b2=(BX-.05,BH+.70)
with S.nome('luminaria'):
    S.cilindro(b0[0],BH,lz,.085,.03,'preto',.12)
    with S.junto(): barra(S,b0,b1,lz,.028,'preto',.12); barra(S,b1,b2,lz,.028,'preto',.12)
    S.cilindro(b2[0]+.05,b2[1]-.13,lz-.03,.13,.13,'preto',.10,r2=.045,aberto=('base',),incl=30,tex=lambda q:q.pinta(q.dentro,cor=('luzb',5)))
    S.lampada(b2[0]+.10,b2[1]-.10,lz-.05,.35,.9)
# direita: gaveteiro de peças, banco ------------------------------------------------------------------------------
def gaveteiro(S,z,w=1.2,h=.98,d=.40,col=4,lin=5):
    def t(q):
        f=q.face=='frente'; a,b=q.w/col,q.h/lin; i,j=np.floor(q.u/a).astype(int),np.floor(q.v/b).astype(int); u,v=q.u-i*a,q.v-j*b
        n=np.array([4,3,4,5,3,4])[(acaso_v(i,j,2)*6).astype(int)]
        for k in range(2,6): q.pinta(f&(n==k),cor=('gaveta',k))
        q.pinta(f&(acaso_v(i,j,8)>.93),cor=('vermelho',3)); q.pinta(f&((u<q.fu)|(v<q.fv*1.7)|(q.u>q.w-q.fu)|(q.v>q.h-q.fv*1.7)),cor=('preto',3))   # rampa diferente da gaveta: senão o filtro de pixel órfão junta as duas
        q.pinta(q.face=='topo',cor=('gaveta',4)); e=q.face=='dir'; q.pinta(e,cor=('gaveta',3)); q.pinta(e&(q.v>q.h-q.fv),cor=('gaveta',5)); q.pinta(e&(q.u>q.w-q.fu*1.01),cor=('gaveta',1)); q.pinta(e&(q.v<.06),cor=('preto',2))
        k=e&q.ret(q.w*.2,q.h*.70,q.w*.8,q.h*.86); q.pinta(k&(((q.v-q.h*.70)//q.fv)%2==0),cor=('gaveta',1))
    with S.em(S.dir-d/2-.01,z,giro=90): S.caixa(0,0,0,w,h,d,'gaveta',.02,tex=t)
with S.nome('gaveteiro'): gaveteiro(S,5.2)
with S.em(1.53,4.8,.98):
    S.caixa(-.03,0,.62,.26,.17,.34,'preto',.08,tex=lambda q:q.pinta((q.face=='frente')&q.ret(q.w*.3,q.h*.35,q.w*.7,q.h*.65),'papel'))
    frasco(S,.06,.0,'papel','vermelho',.055,.18,'azul')
def prateleira(S,x,y,w=.66,d=.24):
    S.caixa(x,y,FUNDO-d/2,w,.045,d,'tampo',.05); a=x-w/2+.05
    for lw,lh,m,t in ((.17,.22,'preto',.1),(.04,0,'',0),(.12,.28,'metal',-.02),(.12,.20,'vermelho',.05),(.02,0,'',0),(.10,.14,'preto',.15)):
        if m: S.caixa(a+lw/2,y+.045,FUNDO-d/2,lw-.01,lh,d*.7,m,t,tex=lambda q:q.pinta((q.face=='frente')&q.ret(q.fu,q.h*.45,q.w-q.fu,q.h*.45+q.fv*2),'papel',soma=.05))
        a+=lw
with S.nome('prateleira'): prateleira(S,1.36,2.32)
with S.nome('banco'): banco(S,1.12,3.35)
S.personagem('shiva',.52,4.0)
if __name__=='__main__': salva(sys.argv[1],S.render(sem=('pessoa',) if 'vazia' in sys.argv else ()))      # python -m acervo.lugares.sala_shiva saida.png [vazia]
