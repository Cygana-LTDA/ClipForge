"""Pixel: sala de suporte clara e organizada. Tudo em 90°, vermelho nas paredes, branco nos móveis.
Só usa a base (motor.py); as peças novas estão aqui."""
import sys
from motor import *
import telas
FICHAS=[
 {'id': 'pixel', 'nome': 'Pixel', 'resumo': 'central de atendimento vermelha, com painel e monitores', 'canal': 'pixel'},
]
rampa('rubro','#2A0B13','#4C1019','#6C151E','#8A1B23','#A0262A','#B4342F')
rampa('placa','#3D3840','#6A636A','#8D8584','#ABA29B','#C3B9AC','#D6CCBA')
rampa('forro','#1A1117','#30272D','#3C3238','#3B262B','#4C3336','#614444')
rampa('alvo','#5A535C','#8A8286','#B3AAA4','#D3C9BA','#E8DFCC','#F6F0E0')
def fixa(q,m,nome,n):
    """Cor fixa que o filtro de pixel órfão do motor não apaga: a soma não muda a cor (o tom é fixo), só separa a chave."""
    q.pinta(m,soma=.013*(n+1),cor=(nome,n))
def carimba(q,a,b,linhas,cores):
    """Carimbo 1:1 com o canto (a, b) em pixels a partir do alto, à esquerda, da face."""
    x0,y0=q.px.min(),q.py.min()
    for j,l in enumerate(linhas.strip('\n').split('\n')):
        for i,c in enumerate(l):
            if c in cores: fixa(q,(q.px==x0+a+i)&(q.py==y0+b+j),*cores[c])
S=Sala(cx=54); S.alcance=1.5; ESQ,DIR,FUNDO,TETO=-1.9,1.9,5.6,3.6; M=.9
# superfícies ------------------------------------------------------------------------------------------------------
def parede(q,a,fase,f,base):
    """Placas quadradas de 90 cm: junta escura e, logo abaixo ou ao lado, um fio claro."""
    q.pinta(f,soma=base)
    q.pinta(f&(q.grade(a,q.fu,M,0,fase)|q.grade(q.y,q.fv,M,0,.0)),nivel=-1)
    q.pinta(f&(q.y>TETO-.13),nivel=-1)
    q.pinta(f&(q.y<.10),'cinza',soma=-.12); q.pinta(f&q._fio(q.y,q.fv,.11,.01),'cinza',soma=.10)
def fundo(q):
    parede(q,q.x,.10,q.face=='frente',.125); q.pinta((q.face=='frente')&(q.x>1.17)&(q.y<1.95),soma=.045)      # compensa o contato da estante, que caía bem no corte e soltava pixels escuros
def direita(q): parede(q,q.z,.19,q.face=='esq',.12)
def piso(q):
    f=q.face=='topo'; l=.6; i,j=np.floor((q.x-.1)/l).astype(int),np.floor(q.z/l).astype(int)
    q.pinta(f,soma=-.07+np.array([-.02,0,0,.02])[(acaso_v(i,j,2)*4).astype(int)]); q.pinta(f&(q.grade(q.x,q.fu,l,0,.1)|q.grade(q.z,q.fv,l)),nivel=-1)
def forro(q): q.pinta(np.ones(len(q.u),bool),cor=('forro',2)); fixa(q,q.grade(q.x,q.fu,M,0,.1)|q.grade(q.z,q.fv,M,0,.2),'forro',1)
S.comodo(vaos_dir=[(4.10,0,5.0,2.1)],esq=ESQ,dir=DIR,fundo=FUNDO,teto=TETO,mat='rubro',mat_piso='placa',mat_teto='forro',tex_fundo=fundo,tex_dir=direita,tex_piso=piso,tex_teto=forro)
# sol de uma janela que fica fora do quadro, à esquerda: mancha em quatro panos na parede, atrás da cabeça
L=(-1,.25,-.5)
def pano(x0,y0,x1,y1): return (FUNDO+L[2]*(x1-ESQ),y0+.25*(x0-ESQ),FUNDO+L[2]*(x0-ESQ),y1+.25*(x0-ESQ))
S.sol=dict(dir=L,forca=.36,panos=[pano(a,b,a+.39,c) for a in (.44,.88) for b,c in ((1.10,1.78),(1.84,2.50))])
# peças novas ------------------------------------------------------------------------------------------------------
def porta_dir(S,z,w=.9,h=2.1,mat='alvo'):
    """Porta fechada na parede direita, com batente, visor de vidro em pé e maçaneta reta."""
    def t(q):
        f=q.face=='esq'; v=q.ret(q.w-.42,.98,q.w-.16,q.h-.18); q.pinta(f&q.ret(q.w-.42-q.fu.mean(),.98-q.fv.mean(),q.w-.16+q.fu.mean(),q.h-.18+q.fv.mean()),nivel=-1)
        fixa(q,f&v,'cinza',1); fixa(q,f&v&(np.abs(q.v-1.62-(q.u-q.w+.3)*1.2)<.07),'cinza',3)
        q.pinta(f&q.moldura(.12,.16,q.w-.12,.80),nivel=-1)
        k=q.perto(.10,1.10); a,b=q.px[k]-q.px.min(),q.py[k]-q.py.min()
        carimba(q,a,b,'pp..\npp..\nmmmm\nppps\npp..\npp..\nss..',{'p':('preto',1),'m':('metal',4),'s':('alvo',1)})
    x=DIR
    with S.junto():
        for a in (-1,1): S.caixa(x-.03,0,z+a*(w/2+.04),.06,h+.08,.08,mat,.1)
        S.caixa(x-.03,h,z,.06,.08,w,mat,.1)
    S.corredor('dir',z-w/2,z+w/2,h)
    with S.nome('porta',pivo=(x-.012,0,z-w/2)): S.caixa(x-.012,0,z,.024,h,w,mat,-.04,tex=t)
    S.controles['porta']=lambda v:{'porta':dict(giro=80*v)}      # abre para fora, para não tapar o vão
def mesa_suporte(S,x,z,w,d,h=.74):
    """Mesa branca com dois painéis laterais e gaveteiro."""
    with S.em(x,z):
        S.caixa(0,h-.05,0,w,.05,d,'alvo',.04)
        for a in (-1,1): S.caixa(a*(w/2-.03),0,0,.05,h-.05,d-.06,'alvo',.05)
        S.caixa(0,.30,d/2-.06,w-.12,h-.35,.03,'alvo',-.27)
        def g(q):
            f=q.face=='frente'
            for k in (1,2): q.pinta(f&q.fioh(q.h*k/3),nivel=-1)
            for k in range(3): q.pinta(f&q.ret(q.w*.34,q.h*(k+.62)/3,q.w*.66,q.h*(k+.62)/3+q.fv),cor=('preto',2))
        S.caixa(w/2-.25,.06,-.02,.36,h-.13,d-.14,'alvo',.07,tex=g)
def notebook(S,x,y,z,w=.44,h=.31,incl=-10):
    """Notebook aberto e ligado, de frente para a câmera; na tela, quatro arquivos e a barra da cópia."""
    with S.em(x,z,y):
        S.caixa(0,0,-.13,w,.02,.28,'metal',.0,tex=lambda q:q.pinta((q.face=='topo')&q.ret(.03,.10,q.w-.03,q.h-.03),'preto',tom=.4) or fixa(q,(q.face=='topo')&q.ret(.03,.10,q.w-.03,q.h-.03)&((q.px+q.py)%2==0),'cinza',3))
        def tela(q):
            f=q.face=='frente'; q.pinta(f,cor=('preto',1))
            if q.est.get('tela','copia')!='copia': return telas.pinta_tela(q,f,q.est['tela'],q.est.get('v',0.),.02)
            q.pinta(f&q.ret(q.fu,q.fv,q.w-q.fu,q.h-q.fv),cor=('ardosia',1))
            g=Recorte(q,f); a=(int(np.ptp(q.px[f]))+1-21)//2
            for i in range(4): carimba(g,a+i*5+(i>1),4,'\n'.join(['oooo']*5),{'o':('alvo',5) if i<2 else ('metal',2)})
            n=int(round(21*q.est.get('v',10/21))); carimba(g,a,12,'\n'.join(['r'*n+'-'*(21-n)]*2),{'r':('vermelho',4),'-':('metal',1)})
        S.caixa(0,.02,.03,w,h,.02,'metal',tex=tela)
def hd(S,x,y,z,w=.29,h=.38,d=.24):
    """HD de backup: torre branca, telinha preta e quatro marcadores, dois com check."""
    def t(q):
        k=q.face=='frente'; g=Recorte(q,k); W_=int(np.ptp(q.px[k]))+1; a=(W_-15)//2
        carimba(g,a,2,'\n'.join(['t'*15]*15),{'t':('preto',0)})
        ok='rrrrrr\nrrrrrr\nrrrrpr\nrprprr\nrrprrr\nrrrrrr'; nao='mmmmmm\nm....m\nm....m\nm....m\nm....m\nmmmmmm'; cc={'r':('vermelho',3),'p':('alvo',5),'m':('metal',2)}
        for i,s_ in enumerate((ok,ok,nao,nao)): carimba(g,a+1+(i%2)*7,3+(i//2)*7,s_,cc)
        carimba(g,W_-5,20,'rr',{'r':('vermelho',4)}); carimba(g,2,20,'gggg',{'g':('alvo',1)})
    S.caixa(x,y,z,w,h,d,'alvo',.10,tex=t)
class Recorte:
    """Vista de uma face só: px e py contam a partir do canto dela, e a pintura não sai dela."""
    def __init__(s,q,k): s.q,s.k=q,k; s.px=np.where(k,q.px,q.px[k].min()+999); s.py=np.where(k,q.py,q.py[k].min()+999)
    def pinta(s,m,*a,**b): s.q.pinta(m&s.k,*a,**b)
def cadeira_giratoria(S,x,z,giro=0,mat='preto',tom=.10):
    """Cadeira de escritório preta: encosto reto com moldura, coluna e base em cruz reta com rodízios."""
    with S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,.08,0,.60,.045,.06,'metal',-.04); S.caixa(0,.08,0,.06,.045,.60,'metal',-.04)
        for a,b in ((-.28,0),(.28,0),(0,-.28),(0,.28)): S.caixa(a,0,b,.06,.075,.05,'preto',-.05)
        S.caixa(0,.12,0,.065,.30,.065,'metal'); S.caixa(0,.41,.02,.46,.075,.44,mat,tom)
        S.caixa(0,.44,-.225,.07,.14,.03,'metal',.05); S.caixa(0,.54,-.23,.42,.27,.055,mat,tom,tex=lambda q:q.pinta((q.face=='frente')&q.ret(.04,.045,q.w-.04,q.h-.045),nivel=-1))
def espada(S,x,z,semente=2):
    """Espada-de-são-jorge em vaso preto quadrado: folhas retas, em pé, com a borda clara."""
    a,h=.30,.30; S.caixa(x,0,z,a,h,a,'preto',.10,tex=lambda q:q.pinta((q.face=='topo')&q.ret(.03,.03,q.w-.03,q.h-.03),'nogueira',tom=.2))
    t=Tela(38,64,semente); t.n*=.1; b=63
    for bx,al,inc,nv in ((12,40,-3,2),(25,43,4,2),(18,57,0,2),(8,30,-5,3),(21,49,2,3),(29,31,6,2),(14,43,-2,3),(24,34,3,3)):
        for k in range(al+1):
            u=k/al; m=2.6 if u<.55 else 2.6*(1-(u-.55)/.45)**.8; c=bx+inc*u; l,r_=int(round(c-m)),int(round(c+m)); y=b-k
            faixa=(k+int(bx))%7<2
            for px in range(l,r_+1):
                v=(px-l)/max(r_-l,1); n=nv+(1 if v<.45 else 0)-(1 if faixa and 0<v<1 else 0)-(1 if k<3 else 0)
                if v==0: n=nv+2 if nv>2 else nv+1
                if v==1 and r_>l: n=nv-1
                t.ponto(px,y,'verde',max(0,min(5,n)))
    S.recorte(t.img,t.m,x,h,z-.02,(19,63))
def ferramentas(q):
    """Painel perfurado: furos de 4 em 4 px e cada peça com 1 px de sombra."""
    f=(q.face=='frente'); fixa(q,f&(q.px%4==1)&(q.py%4==2)&q.ret(.07,.07,q.w-.07,q.h-.07),'preto',3)
    g=Recorte(q,f)
    def peca(a,b,l,c):
        s_='\n'.join(''.join('s' if k!='.' else '.' for k in r) for r in l.strip('\n').split('\n')); carimba(g,a+1,b+1,s_,{'s':('preto',0)}); carimba(g,a,b,l,c)
    B={'w':('alvo',4),'l':('alvo',5),'g':('alvo',2),'k':('alvo',1)}; P={'w':('cinza',3),'l':('cinza',5),'g':('cinza',2),'k':('cinza',1)}; R={'w':('vermelho',3),'l':('vermelho',5),'g':('vermelho',2),'k':('vermelho',1)}
    tec='''
llllllllllllllllllllllllll
wkwkwkwkwkwkwkwkwkwwkwkwkg
wwwwwwwwwwwwwwwwwwwwwwwwwg
wkkwkwkwkwkwkwkwkkwwkwkwkg
wwwwwwwwwwwwwwwwwwwwwwwwwg
wkwkwkkkkkkkkkkwkwwwwwkwwg
gggggggggggggggggggggggggg'''
    peca(5,6,tec,B); peca(5,18,tec,P)
    rato='''
.lll.
lwkww
lwkww
lwkww
lwwwg
lwwwg
lwwwg
.ggg.'''
    peca(6,31,rato,B); peca(15,31,rato,R); peca(24,31,rato,P)
    peca(38,8,'''
....lllllll....
..llwwwwwwwll..
.lww.......wwg.
.lw.........wg.
lw...........wg
lw...........wg
rR...........rR
rrR.........rrR
rrR.........rrR
rrR.........rrR
rrR.........rrR
.rR.........rR.
.............w.
.........lww...''',dict(B,r=('vermelho',3),R=('vermelho',1)))
    # pendrives em fila, em ordem
    for i in range(4): peca(38+i*4,30,'ll\nww\nww\nww\nww\nkk',R if i==1 else B)
# cena -------------------------------------------------------------------------------------------------------------
with S.nome('luminaria'): S.caixa(.30,TETO-.05,3.25,1.5,.05,.24,'alvo',-.24,tex=lambda q:q.pinta((q.face=='base')&q.ret(.04,.04,q.w-.04,q.h-.04),'luz',tom=.75),sombra=False)
with S.nome('tapete'): tapete(S,.42,4.05,2.05,1.75,'cinza',tom=.13)
with S.nome('painel'): painel(S,-.36,1.10,1.36,1.14,'preto',tex=ferramentas)
with S.nome('estante'):
    n0=len(S.pecas); estante(S,1.60,5.42,.58,1.98,.34,itens=[
     [(.25,.24,'cinza',.1,'caixa'),(.25,.24,'preto',.12,'caixa')],
     [(.25,.24,'alvo',-.17,'caixa'),(.25,.24,'vermelho',0,'caixa')],
     [(.085,.27,'cinza',.1,'pasta')]*2+[(.085,.27,'vermelho',0,'pasta')]+[(.24,.22,'alvo',-.17,'caixa')],
     [(.25,.24,'vermelho',0,'caixa'),(.25,.24,'preto',.12,'caixa')],
     [(.25,.20,'alvo',-.17,'caixa'),(.25,.24,'cinza',.1,'caixa')]],mat='alvo')
    for p in S.pecas[n0:]:
        if p.mat=='alvo': p.tom+=.07      # frente em sombra: longe do corte entre dois níveis
with S.nome('blocos'):
    for a,b,m in ((0,0,'vermelho'),(.14,0,'preto'),(0,.14,'alvo')): S.caixa(1.50+a,1.98+b,5.40,.135,.135,.135,m,.12)      # blocos que se encaixam
porta_dir(S,4.55)
with S.nome('mesa'): mesa_suporte(S,-.42,4.30,1.36,.72)
with S.nome('notebook'): notebook(S,-.44,.74,4.36)
with S.nome('hd'): hd(S,.04,.74,4.30)
with S.nome('cabo_hd'): S.caixa(-.165,.75,4.28,.12,.018,.022,'preto',-.1); S.caixa(-.205,.745,4.28,.03,.03,.03,'metal',-.1)
with S.nome('caneca'):
    n0=len(S.pecas); caneca(S,-.79,.74,4.12,'vermelho')
    for p in S.pecas[n0:]: p.tom+=.14
with S.nome('cadeira'): cadeira_giratoria(S,-.46,3.32)
with S.nome('planta'): espada(S,1.46,3.35)
S.personagem('pixel',.60,4.0)
if __name__!='__main__' or 'vazia' not in sys.argv:      # só faz sombra: une a da mesa à do personagem, que deixavam uma mancha clara solta no tapete
    with S.nome('_sombra'): S.caixa(.38,.45,4.2,.40,.55,.02,'preto',so=('base',))
if __name__=='__main__': salva(sys.argv[1],S.render(sem=('pessoa',) if 'vazia' in sys.argv else ()))      # python -m acervo.lugares.sala_pixel saida.png [vazia]
