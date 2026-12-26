"""Lanterna de pilha com alça e um botão grande em cima: no lugar, de perto, e com a mão que a liga.

As medidas estão em centímetros em `M`; o objeto da sala e o desenho de perto usam os mesmos números, então a proporção com a mão e com o corpo não muda.
    with S.nome('lanterna',pivo=(x,0,z)): lanterna_de_pilha(S,x,z,y)          # y = onde ela apoia; a altura do meio do vidro é y+VIDRO_Y
    v.plano(None,dur=1.5,sobre=[Sobre(lambda t:liga(t,'zelador'),pos=(240,135),frente=False)])
Cores: vermelho gasto, cabeça de metal escuro, alça preta, botão creme."""
import numpy as np
from salas import rampa
from rosto_traco import Tela,hexs
from acervo.efeitos import luz_de_baixo
from acervo.objetos import maos_de_perto as mp
from acervo.objetos.maos_sombra import dedo,forma,_manga
FICHAS=[
 {'id':'lanterna_de_pilha','nome':'lanterna de pilha','resumo':'lanterna vermelha com alça e botão grande, de pé no chão; acende, apaga e gira','canal':'livre'},
 {'id':'desenho_lanterna_de_perto','nome':'lanterna de perto','resumo':'a mesma lanterna de lado, em tamanho de close, acesa ou apagada','canal':'livre','codigo':'mostra','exemplo':{'chama':[True]}},
 {'id':'desenho_mao_liga_lanterna','nome':'mão que liga a lanterna','resumo':'tela cheia: o polegar desce no botão e a luz nasce','canal':'livre','codigo':'gesto_liga','exemplo':{'chama':['zelador']}},
 {'id':'desenho_rosto_luz_de_baixo','nome':'rosto com luz de baixo','resumo':'close de qualquer pessoa com a luz da lanterna vindo do chão','canal':'livre','codigo':'rosto_aceso','exemplo':{'chama':['florista']}},
]
EXEMPLOS={
 'lanterna_de_pilha':{'args':[0,3]},
}
M=dict(larg=12.,alto=12.5,fundo=11.5,aba=7.2,cabeca=4.6,vidro=5.6,alca=5.6,barra=2.,botao=2.1,sobe=1.5)      # aba e vidro são raios
VIDRO_Y=M['aba']/100                                   # altura do meio do vidro acima do apoio
CORES=dict(lant_corpo=('#1C0C10','#46161A','#7A2522','#A83A2C','#CE5C3C','#EC8E5C'),lant_metal=('#0C0B12','#1F1E27','#3D3B43','#66625F','#A2947A','#F0DAA6'),
 lant_preto=('#08070C','#14131A','#26242C','#3A373E','#5C5450','#8C7C68'),lant_botao=('#3A2A26','#7C6250','#B89A78','#DCC49C','#F2E2C0','#FFF6DE'))
def cores():
    for n,c in CORES.items(): rampa(n,*c)
def lanterna_de_pilha(S,x,z,y=0.,tom=0.):
    """No lugar, acesa; o vidro fica em z e olha para quem está mais longe. Num grupo, estado={'lanterna':dict(giro=180)} vira e dict(acesa=False) apaga. A luz mesma é do lugar: S.lampada ou um foco."""
    cores(); m={k:v/100 for k,v in M.items()}; zc=z-m['cabeca']-m['fundo']/2; yb=y+m['alto']+m['alca']-m['barra']
    def corpo(q): q.pinta((q.face!='topo')&((q.v<.012)|(q.v>q.h-.012)),nivel=-1); q.pinta((q.face=='tras')&q.ret(.03,.035,q.w-.03,q.h-.035),nivel=1); q.pinta((q.face=='tras')&q.ret(.034,.039,q.w-.034,q.h-.039),nivel=-1)
    def vidro(q):
        f=(q.face=='topo')&(np.hypot(q.u-q.w/2,q.v-q.h/2)<m['vidro']); a=q.est.get('acesa',True); q.pinta(f,'lant_botao',nivel=5 if a else 1)
    S.caixa(x,y,zc,m['larg'],m['alto'],m['fundo'],'lant_corpo',tom,tex=corpo,sombra=False)
    S.cilindro(x,y+m['aba']-m['cabeca']/2,z-m['cabeca']/2,m['aba'],m['cabeca'],'lant_metal',tom,incl=90,tex=vidro,sombra=False)
    with S.junto():
        for d in(-1,1): S.caixa(x,y+m['alto'],zc+d*(m['fundo']/2-.012),m['barra'],m['alca']-m['barra'],.018,'lant_preto',tom+.06,sombra=False)
        S.caixa(x,yb,zc,m['barra']*1.15,m['barra'],m['fundo'],'lant_preto',tom+.10,sombra=False)
    S.cilindro(x,yb+m['barra'],zc+m['fundo']/2-m['botao']-.004,m['botao'],m['sobe'],'lant_botao',tom+.1,sombra=False)
# de perto, de lado: a luz sai para a direita -----------------------------------------------------------------------------------
def pontos(x,y):
    """Onde ficam as partes, em cm da tela (y para baixo): para a mão saber onde pegar."""
    t=y-M['alto']; b=t-M['alca']; return dict(topo=t,barra=(b,b+M['barra']),frente=x+M['fundo'],botao=(x+M['fundo']-M['botao']-.4,b),vidro=(x+M['fundo']+M['cabeca'],y-M['aba']),fim=x+M['fundo']+M['cabeca'])
def de_lado(T,k,x,y,acesa=False,aperta=0.,parte='tudo'):
    """aperta 0..1 desce o botão. parte: 'tudo', 'corpo' ou 'alca' (a mão passa entre as duas)."""
    C,A,E,B=(hexs(*CORES[n]) for n in('lant_corpo','lant_metal','lant_preto','lant_botao')); g=pontos(x,y); f=1. if acesa else 0.; p=lambda *L,s=False:T.mask([(a,b) for a,b in L],s)
    ret=lambda x0,y0,x1,y1,r=.5:p((x0+r,y0),(x1-r,y0),(x1,y0+r),(x1,y1-r),(x1-r,y1),(x0+r,y1),(x0,y1-r),(x0,y0+r))
    n=1 if acesa else 0
    if parte in('tudo','corpo'):
        X=g['frente']; m=ret(x,g['topo'],X,y,.8); T.pinta(m,C[1+n]); T.pinta(ret(x+.35,g['topo']+.35,X,g['topo']+1.5,.3)&m,C[3+n]); T.pinta(ret(x+.35,g['topo']+1.5,X,y-3.2,.1)&m,C[2+n]); T.pinta(ret(X-1.6,g['topo']+1.5,X,y-1.2,.1)&m,C[2+2*n])
        T.pinta(ret(x+1.7,g['topo']+3.4,X-2.4,y-2.4,.6),C[1+n]); T.pinta(ret(x+1.9,g['topo']+3.8,X-2.6,y-2.6,.5),C[2+n])      # a chapa do lado
        for q in range(3): T.pinta(ret(x+2.7,g['topo']+4.7+q*1.25,X-3.4,g['topo']+5.1+q*1.25,.05),C[1+n])
        ya,yb=y-2*M['aba'],y; a=ret(X,ya+1.,X+1.6,yb-1.,.3); T.pinta(a,A[1+n]); T.pinta(ret(X,ya+1.7,X+1.6,ya+3.4,.1)&a,A[2+n])
        c=ret(X+1.6,ya,g['fim'],yb,.6); T.pinta(c,A[1+n]); T.pinta(ret(X+1.6,ya+.5,g['fim'],ya+2.6,.1)&c,A[3+n]); T.pinta(ret(X+1.6,ya+2.6,g['fim'],ya+8.6,.1)&c,A[2+n])
        for q in(2.3,3.1): T.pinta(ret(X+q,ya,X+q+.22,yb,.05)&c,A[0])
        vx,vy=g['vidro']; v=p(*[(vx+1.1*np.cos(q),vy+(M['aba']-.5)*np.sin(q)) for q in np.linspace(-np.pi/2,np.pi/2,14)]); T.pinta(v,B[5] if acesa else A[3]); 
        if not acesa: T.pinta(p(*[(vx+.8*np.cos(q),vy-1.4+3.*np.sin(q)) for q in np.linspace(-np.pi/2,np.pi/2,10)]),A[4])
    if parte in('tudo','alca'):
        b0,b1=g['barra']; X=g['frente']
        for a0 in(x+.3,X-2.1): T.pinta(ret(a0,b1-.4,a0+1.8,g['topo']+.1,.1),E[2+n]); T.pinta(ret(a0+1.2,b1-.4,a0+1.8,g['topo']+.1,.1),E[1])
        m=ret(x,b0,X,b1,.8); T.pinta(m,E[2]); T.pinta(ret(x+.5,b0+.25,X-.5,b0+.8,.2),E[4]); T.pinta(ret(x+.3,b1-.6,X-.3,b1,.2)&m,E[1])
        bx,by=g['botao']; h=M['sobe']*(1-.72*aperta); T.pinta(ret(bx-M['botao']-.35,by-.35,bx+M['botao']+.35,by+.15,.1),E[1]); q=ret(bx-M['botao'],by-h-.3,bx+M['botao'],by-.2,.35); T.pinta(q,B[2+n]); T.pinta(ret(bx-M['botao']+.2,by-h-.3,bx+M['botao']-.2,by-h+.25,.2),B[4+n])
    return g

# a mão liga ---------------------------------------------------------------------------------------------------------------------
K=11.; X,Y=13.2,25.4; ESTALO=.75      # a luz nasce neste segundo
def liga(t,quem='zelador',rasgada=False):
    """Tela cheia horizontal (480x270), t em segundos: a mão na alça, o polegar desce no botão, e aos ESTALO segundos a luz nasce para a direita."""
    on=t>=ESTALO; ap=float(np.interp(t,[ESTALO-.17,ESTALO,ESTALO+.33,ESTALO+.5],[0.,1.,1.,.25])); g=pontos(X,Y); b0,b1=g['barra']; bx=g['botao'][0]
    I=np.zeros((270,480,3),np.float32); I[:]=(.085,.072,.110) if not on else (.075,.058,.080); yy,xx=np.mgrid[0:270,0:480]; vx,vy=g['vidro'][0]*K,g['vidro'][1]*K
    if on:      # o facho, em degraus, para a direita
        for ab,c in((.95,(.13,.095,.095)),(.62,(.25,.175,.13)),(.36,(.46,.34,.21)),(.16,(.72,.56,.34))): I[(xx>vx)&(np.abs(yy-vy)<66+(xx-vx)*ab)]=c
    T=Tela(480,270,0,0); T.f=lambda p:p*K; T.z=K; de_lado(T,K,X,Y,on,ap); I[T.m]=T.img[T.m]*(1. if on else (.92,.86,1.06))
    tin=(1.04,.86,.64) if on else (.66,.58,.66); kw=dict(luz=(.9,.45),cm=(44,25),centro=(0,0),tinta=tin,fim=(1.,1.)); d=1.1*ap
    P=_manga((8.4,4.6),(-14,-1.),4.7,6.,rasgada)+[dict(dedo([(6.,4.2),(9.4,4.8),(12.6,5.2)],[6.8,6.,6.4]),juntas=())]
    P+=[dict(forma([(10.6,2.6),(13.6,1.2),(18.,1.),(21.,2.2),(21.9,4.6),(21.4,6.6),(15.,7.),(12.,8.4),(10.4,7.6)]),grosso=5.)]
    for i,x in enumerate((20.4,18.4,16.4,14.5)): l=(2.15,2.25,2.2,1.95)[i]; P+=[dict(dedo([(x-.5,3.6+.2*i),(x+.15,6.+.12*i),(x+.05,8.4+.1*i),(x-.5,b1+1.25)],[l*1.04,l*1.08,l*1.02,l*.8]),juntas=(1,2),funde=1.1)]      # os dedos caem por cima da alça e fecham embaixo dela
    P+=[dict(dedo([(14.2,3.2),(17.6,2.4),(20.6,2.2+d*.3),(bx+.5,b0-2.1+d*1.)],[3.3,3.,2.7,2.3]),unha=True,juntas=(1,2),funde=1.5)]      # o polegar vai pela alça até o botão
    q=mp.perto(P,quem,K,**kw); mp.cola(I,q,0,0)
    if on:
        r0=np.hypot((xx-vx)*.8,yy-vy)
        for r,f in((104,.07),(80,.10),(60,.13)): m=r0<r; I[m]+=(np.array([1.,.88,.62])-I[m])*f
        if t<ESTALO+.09: I+=(np.array([1.,.9,.66])-I)*.12      # o estalo: um desenho mais claro
    return np.clip(I,0,1).astype(np.float32),np.ones((270,480),bool)
# para olhar ---------------------------------------------------------------------------------------------------------------------
def gesto_liga(quem): return lambda t:liga(min(t,1.4),quem)
def mostra(acesa=False): T=Tela(260,260,0,0); T.f=lambda p:p*K; T.z=K; de_lado(T,K,2.,21.,acesa); return T.img,T.m
def rosto_aceso(quem,**k):
    import rosto; d=luz_de_baixo.banho(rosto.busto(quem,extras='luz_de_baixo',**k)); return d['img'],d['m']
