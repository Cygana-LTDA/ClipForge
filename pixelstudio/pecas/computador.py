"""Computador de mesa que abre, deitado ou em pé, a manta xadrez que o embrulha e o lado de dentro dele, dez vezes maior. Lugar: dentro_do_computador.
Peças soltas (chame cores() antes): pc(S, x, z, y, giro, em_pe, nome) e manta_mesa(S, x, z, y, nome).
Estados: pc dict(aceso=1), pc_tampa dict(visivel=False, ang=), pc_vent dict(ang=), pc_bol1..3 (três bolachas escondidas), manta 0..1 (abre em quatro abas)."""
from . import _raiz
from salas import *
from motor import acaso_v
def cores():
    rampa('pc','#4A4550','#8A827C','#BDB3A2','#D6CBB4','#E6DCC4','#F4EDDA'); rampa('manta','#101C3C','#1E3568','#2F5296','#4A76BC','#7BA3D6','#A9C6E6'); rampa('biscoito','#2A1218','#552423','#83402E','#AB623E','#C98855','#E2B07A')
    rampa('placa_mae','#0F1C1B','#1B302B','#235040','#33704F','#5F9763','#9CC08A'); rampa('cobre','#2E1714','#56291F','#87452F','#B56A42','#D3925E','#EBBB86'); rampa('dino','#1A2A1C','#32502C','#55803A','#7DA64C','#A8C66E','#CFE09A')

PW,PH,PD=.46,.20,.42      # deitado: largura (é a altura da torre), altura e fundura
def xadrez(q,f=None):
    f=np.ones(len(q.u),bool) if f is None else f; p=.115
    a,b=np.mod(q.u,p),np.mod(q.v,p); q.pinta(f&((a<.038)|(b<.038)),nivel=-1); q.pinta(f&(a<.038)&(b<.038),nivel=-1)
    fu,fv=np.maximum(q.fu,.004),np.maximum(q.fv,.004); fx(q,f&((np.abs(a-.075)<fu*.55)|(np.abs(b-.075)<fv*.55)),'papel',3); fx(q,f&((np.abs(a-.019)<fu*.55)|(np.abs(b-.019)<fv*.55)),'vermelho',4)
def _frente_pc(q,f):
    """Frente do computador deitado: o alto da torre fica à esquerda. À direita, a frestinha sem tampa."""
    W_,H_=q.w,q.h; r=lambda a,b,c,d:f&q.ret(a*W_,b*H_,c*W_,d*H_)
    q.pinta(f&q.moldura(0,0,W_,H_,.008),nivel=1); fx(q,r(.05,.16,.29,.84),'pc',2); fx(q,r(.07,.22,.27,.78),'metal',3); fx(q,r(.10,.47,.24,.53),'preto',1); fx(q,r(.21,.28,.24,.36),'preto',2)
    d=np.hypot(q.u-.37*W_,q.v-.62*H_); fx(q,f&(d<.022),'metal',2); fx(q,f&(d<.014),'metal',4); on=q.est.get('aceso',0); fx(q,f&(np.hypot(q.u-.37*W_,q.v-.30*H_)<np.maximum(.007,q.fu*.8)),*(('led',4) if on else ('preto',2)))
    for k in range(5): fx(q,r(.45+k*.035,.18,.45+k*.035+.015,.82),'pc',0)
    fx(q,r(.67,.20,.95,.80),'pc',1); fx(q,r(.685,.25,.935,.75),'preto',0)
def _tampa(q):
    """Lateral de cima: a grade redonda da ventoinha, que é o «peito», e um adesivo de estrela."""
    t=q.face=='topo'; cx,cy=q.w*.60,q.h*.5; d=np.hypot(q.u-cx,q.v-cy); an=np.arctan2(q.v-cy,q.u-cx); q.pinta(t&q.moldura(.012,.012,q.w-.012,q.h-.012,.006),nivel=-1)
    fx(q,t&(d<.125),'pc',1); fx(q,t&(d<.115),'preto',1); g=q.est.get('ang',0.); fx(q,t&(d<.105)&(np.mod(an+g+d*6,2*np.pi/5)<.62),'metal',2)
    for k in range(4): fx(q,t&(np.abs(d-.022-.027*k)<np.maximum(q.fu*.55,.0035)),'pc',4)
    for a in range(4): fx(q,t&(d<.118)&(np.abs(np.sin(an-a*np.pi/4))*d<np.maximum(q.fu*.55,.0035)),'pc',3)
    fx(q,t&(d<.02),'pc',4); s=np.hypot(q.u-.085,q.v-.31); b=np.mod(np.arctan2(q.v-.31,q.u-.085)-np.pi/2+np.pi/5,2*np.pi/5)-np.pi/5; fx(q,t&(s*(np.cos(b)+np.abs(np.sin(b))*1.38)<.040),'ambar',3)
def _miolo(q):
    """Fundo com a placa: trilhas, encaixes e peças miúdas."""
    t=q.face=='topo'; q.pinta(t,cor=('metal',2)); m=t&q.ret(.12,.03,q.w-.03,q.h-.03); fx(q,m,'placa_mae',2); i,j=np.floor(q.u/.018).astype(int),np.floor(q.v/.018).astype(int)
    fx(q,m&(np.mod(q.v,.03)<np.maximum(q.fv,.003))&(acaso_v(j//2,i//6,3)>.45),'placa_mae',3); fx(q,m&(np.mod(q.u,.036)<np.maximum(q.fu,.003))&(acaso_v(i//2,j//5,4)>.6),'placa_mae',3)
    fx(q,m&(acaso_v(i,j,7)>.90),'preto',2); fx(q,m&(acaso_v(i,j,9)>.94),'cobre',4); fx(q,m&(acaso_v(i,j,11)>.965),'metal',4)
def pc(S,x,z,y=0.,giro=0,em_pe=False,nome='pc'):
    """Computador de mesa claro, com grade redonda e uma frestinha sem tampa. Deitado, ou em pé.
    Grupos: nome (tudo), nome_tampa (visivel=False abre; ang gira a ventoinha vista pela grade), nome_vent (ang), nome_bol1..3 e nome_dino."""
    e=.012; c=dict(sombra=False)
    with S.nome(nome,pivo=(x,y,z)),S.em(x,z,y+(PW/2 if em_pe else 0),giro),S.em(PH*-.5 if em_pe else 0,0,0,tomba=-90 if em_pe else 0):
        with S.junto():
            S.caixa(0,0,0,PW,e,PD,'pc',tex=_miolo); S.caixa(0,0,-PD/2+e/2,PW,PH-e,e,'pc',.10,tex=lambda q:_frente_pc(q,q.face=='frente')); S.caixa(0,0,PD/2-e/2,PW,PH-e,e,'pc')
            for a in (-1,1): S.caixa(a*(PW/2-e/2),0,0,e,PH-e,PD-2*e,'pc',.02)
        S.caixa(-.165,e,.05,.10,.13,.26,'metal',.05,tex=lambda q:(q.pinta((q.face=='topo')&q.moldura(.01,.01,q.w-.01,q.h-.01,.004),nivel=-1),fx(q,(q.face=='topo')&q.ret(.025,.08,.075,.17),'papel',4),fx(q,(q.face=='topo')&q.ret(.032,.13,.068,.14),'preto',2)))      # fonte
        for k in range(3): S.caixa(.145+.022*k,e,.13,.008,.05,.11,'vermelho' if k<2 else 'preto',.1,**c)
        S.caixa(.10,e,-.155,.17,.045,.07,'metal',.1,tex=lambda q:fx(q,(q.face=='topo')&q.ret(.03,.02,.10,.05),'papel',4),**c)
        cabo(S,[(-.11,.10,.0),(-.07,.13,.06),(-.03,.05,.14),(.06,.04,.15)],.012,'vermelho',3); cabo(S,[(-.11,.09,-.03),(-.06,.12,-.07),(.0,.05,-.12),(.03,.05,-.15)],.012,'ambar',3)
        cx,cz=.10*PW/.46-.054,.0; cx=.046
        S.caixa(cx,.055,cz,.235,.03,.235,'preto',.10,tex=lambda q:(fx(q,(q.face=='topo')&(np.hypot(q.u-q.w/2,q.v-q.h/2)<.112),'preto',0),[fx(q,(q.face=='topo')&(np.hypot(q.u-a,q.v-b)<.009),'metal',4) for a in (.016,q.w-.016) for b in (.016,q.h-.016)]))
        def pas(q): t=q.face=='topo'; d=np.hypot(q.u-.105,q.v-.105); an=np.arctan2(q.v-.105,q.u-.105); fx(q,t,'preto',1); k=np.mod(an+q.est.get('ang',.3)+d*7,2*np.pi/7); fx(q,t&(k<.60),'metal',3); fx(q,t&(k<.18),'metal',4); fx(q,t&(d<.036),'metal',2); fx(q,t&(d<.026),'papel',4); fx(q,t&(d<.012),'vermelho',3)
        with S.nome(nome+'_vent'): S.cilindro(cx,.075,cz,.105,.02,'preto',tex=pas,**c)
        for i,(a,b,h,ic,tb) in enumerate(((cx-.045,.055,.098,12,-10),(cx+.075,.045,.10,-8,14),(cx+.02,-.065,.098,-14,-8))):
            with S.nome(f'{nome}_bol{i+1}'): S.cilindro(a,h,b,.036,.013,'biscoito',.05,incl=ic,tomba=tb,**c,tex=lambda q,i=i:[fx(q,(q.face=='topo')&(np.hypot(q.u-.036-.02*np.cos(j*2.4+i),q.v-.036-.02*np.sin(j*2.4+i))<.0048),'biscoito',1) for j in range(5)])
        with S.nome(nome+'_tampa'): S.caixa(0,PH-e,0,PW,e,PD,'pc',.06,tex=_tampa)
    return cx
def manta_mesa(S,x,z,y,nome='manta'):
    """Manta xadrez que embrulha o computador deitado; estado={'manta': 0..1} abre em quatro abas sobre a mesa."""
    e=.012; W_,H_,D_=PW+.03,PH+.02,PD+.03; k=dict(sombra=False); pv=S._pil[-1][1]+S._pil[-1][0]@np.array([x,y,z],float)
    p=lambda a,b,c:(x+a,y+b,z+c)
    def aba(n,ang,larg,meio,fora):      # a aba do lado `ang`: um pedaço sobe pela lateral, outro deita por cima
        d,w=(D_/2,larg) if ang in(0,180) else (W_/2,larg); s=np.sin(np.radians(ang)); c=np.cos(np.radians(ang)); dx,dz=-s*d,-c*d
        dx,dz={0:(0,-D_/2),180:(0,D_/2),90:(-W_/2,0),-90:(W_/2,0)}[ang]
        with S.nome(n,pivo=p(dx,0,dz)):
            hor=ang in(0,180); S.caixa(x+dx,y,z+dz,larg if hor else e,H_,e if hor else larg,'manta',.03,tex=lambda q:xadrez(q),**k)
            with S.nome(n+'2',pivo=p(dx,H_,dz)):
                m=meio/2; S.caixa(x+dx+(0 if hor else np.sign(-dx)*m),y+H_-e/2+fora,z+dz+(np.sign(-dz)*m if hor else 0),larg if hor else meio,e,meio if hor else larg,'manta',.06,tex=lambda q:xadrez(q),**k)
    aba(nome+'_tr',180,W_+.02,.20,.000); aba(nome+'_e',90,D_+.02,.25,.010); aba(nome+'_d',-90,D_+.02,.25,.020); aba(nome+'_f',0,W_+.02,.22,.032)
    S.caixa(x,y-.004,z,W_+.06,.008,D_+.06,'manta',tex=lambda q:xadrez(q),**k)
    u=lambda v,a,b:float(np.clip((v-a)/(b-a),0,1))
    def mexe(v):
        f1,f2=u(v,.0,.34),u(v,.10,.46); l1,l2=u(v,.30,.70),u(v,.36,.80); r1,r2=u(v,.42,.84),u(v,.5,.92); b=u(v,.6,1.)
        return {nome+'_f2':dict(incl=-180*f2),nome+'_f':dict(incl=-90*f1),nome+'_d2':dict(tomba=-90*r2),nome+'_d':dict(tomba=-90*r1),nome+'_e2':dict(tomba=90*l2),nome+'_e':dict(tomba=90*l1),nome+'_tr2':dict(incl=90*b),nome+'_tr':dict(incl=90*b)}
    S.controles[nome]=mexe

FR_X,FR_Y=.98,1.12
@ambiente('dentro_do_computador')
def _():
    S=Sala(cx=90,horiz=150,olho=1.15); cores(); S.amb,S.forca=.17,.24; Z=4.5
    rampa('chapa','#12131C','#1E212E','#2E3342','#444B5A','#636B78','#8C9298'); rampa('assoalho','#2E1A20','#4E2E2A','#744634','#966044','#B47E58','#D2A076'); rampa('pessego','#4A2A30','#7C4A44','#AE7258','#D29A70','#E8BE8E','#F6DEB2')
    k=dict(sombra=False); E_,D_=-1.75,1.75
    def piso(q):
        t=q.face=='topo'; q.pinta(t&(q.grade(q.x,q.fu,.7)),nivel=-1); r=np.hypot(np.mod(q.x+.35,.7)-.35,np.mod(q.z,1.2)-.6); fx(q,t&(r<.06),'chapa',4); fx(q,t&(r<.06)&(np.abs(q.x-np.floor(q.x/.7+.5)*.7)<.015),'chapa',1)
        d=(q.z>2.0)&(np.abs(q.x)<FR_X*(1-(Z-q.z)*.10)); fx(q,t&d&(q.z>2.9),'pessego',2); fx(q,t&d&(q.z>3.7),'pessego',3)      # a luz do quarto entra pelo chão
    S.caixa(0,-.1,2.4,4,.1,4.4,'chapa',tex=piso,**k)
    def placa(q):
        f=q.face=='dir'; fx(q,f,'placa_mae',1); fx(q,f&(np.mod(q.y,.22)<np.maximum(q.fv,.03))&(acaso_v(np.floor(q.y/.22).astype(int),np.floor(q.z/.6).astype(int),2)>.35),'placa_mae',3); fx(q,f&(np.mod(q.z,.31)<np.maximum(q.fu,.03))&(acaso_v(np.floor(q.z/.31).astype(int),np.floor(q.y/.5).astype(int),5)>.5),'placa_mae',2)
    S.caixa(E_-.05,0,2.4,.1,3.4,4.4,'placa_mae',tex=placa,**k)
    for y,z,w,h,m in((.5,3.3,.8,.5,'preto'),(1.5,3.6,.5,.5,'chapa'),(1.6,2.6,.7,.4,'preto'),(.35,2.2,.5,.6,'preto')): S.caixa(E_+.06,y,z,.12,h,w,m,.1,tex=lambda q:(fx(q,(q.face=='dir')&q.ret(.08,q.h*.45,q.w*.6,q.h*.45+.04),'papel',2),fx(q,(q.face=='dir')&(np.hypot(q.u-.08,q.v-q.h+.08)<.03),'papel',3)))
    for i in range(4): S._põe('cil',E_+.14,.12+.0*i,2.75+.28*i,.24,(.09,.09,.24),'azulao',.1,lambda q:fx(q,q.face=='topo','metal',4),True,None,0,0,-90,arco=None,furo=0.,aberto=())
    S.caixa(D_+.05,0,2.4,.1,3.4,4.4,'chapa',.12,tex=lambda q:fx(q,(q.face=='esq')&(np.hypot(np.mod(q.z,.3)-.15,np.mod(q.y+.15*np.mod(np.floor(q.z/.3),2),.3)-.15)<.07)&(q.y>.9)&(q.y<2.6),'chapa',0),**k); S.caixa(0,3.2,2.4,4,.1,4.4,'chapa',-.1,**k)
    # a frente, por dentro: grade em cima com luz passando e a abertura rente ao chão
    def fr(q): f=q.face=='frente'; q.pinta(f&q.moldura(0,0,q.w,q.h,.04),nivel=1)
    with S.junto():
        S.caixa(-(FR_X+1.8)/2,0,Z,1.8-FR_X,3.3,.10,'chapa',.02,tex=fr,**k); S.caixa((FR_X+1.8)/2,0,Z,1.8-FR_X,3.3,.10,'chapa',.02,tex=fr,**k)
        S.caixa(0,FR_Y,Z,2*FR_X,3.3-FR_Y,.10,'chapa',.02,tex=lambda q:[fx(q,(q.face=='frente')&q.ret(.35,.55+.24*i,q.w-.35,.64+.24*i),'pessego',3 if i%2 else 4) for i in range(5)],**k)
    for a in(-FR_X-.03,FR_X+.03): S.caixa(a,0,Z-.06,.07,FR_Y+.06,.06,'chapa',.25,**k)
    S.caixa(0,FR_Y,Z-.06,2*FR_X+.13,.07,.06,'chapa',.25,**k)
    # lá fora: assoalho e parede quentes, fora de foco
    S.caixa(0,-.11,7.5,10,.10,5.9,'assoalho',.18,tex=lambda q:q.pinta((q.face=='topo')&q.grade(q.x,q.fu,1.2),nivel=-1),**k); S.caixa(0,0,10.4,12,5,.1,'pessego',.12,tex=lambda q:q.pinta(np.mod(q.x,1.6)<.8,soma=.1),**k); S.lampada(0,1.2,5.4,.55,3.6); S.lampada(0,.7,3.9,.22,2.4)
    # fios que pendem e poeira
    cabo(S,[(-1.2,3.2,3.4),(-1.1,2.3,3.3),(-.6,1.95,3.2),(.1,2.2,3.3),(.5,3.2,3.4)],.09,'vermelho',3); cabo(S,[(.7,3.2,2.9),(.9,2.1,2.9),(1.35,1.6,3.1),(1.6,1.0,3.3),(1.66,.0,3.4)],.08,'ambar',2); cabo(S,[(-1.6,3.2,2.6),(-1.3,2.6,2.6),(-1.2,3.2,2.5)],.08,'azulao',3)
    for i,(a,b) in enumerate(((-1.02,3.52),(-.48,3.72),(-.74,3.12))):
        with S.nome(f'bol{i+1}'): S.cilindro(a,0,b,.30,.11,'biscoito',.12,giro=i*40,tex=lambda q,i=i:([fx(q,(q.face=='topo')&(np.hypot(q.u-.30-.18*np.cos(j*2.4+i),q.v-.30-.18*np.sin(j*2.4+i))<.040),'biscoito',1) for j in range(6)],q.pinta((q.face=='lado')&(q.v<.03),nivel=-1)))
    for a,b,r in((1.1,3.9,.10),(1.25,3.75,.07),(-1.4,2.6,.09)): S.cilindro(a,0,b,r,r*.7,'metal',-.05,r2=r*.5)
    S.livre=dict(x=(-1.4,1.4),y=(.2,2.9),z=(-.5,3)); return S
