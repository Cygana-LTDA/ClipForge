"""Objetos de computador. O lugar em que eles nasceram está em acervo/lugares/computador.py."""
from salas import *
from motor import acaso_v
FICHAS=[
 {'id': 'pc', 'nome': 'PC', 'resumo': 'computador de mesa que abre, deitado ou em pé', 'canal': 'livre', 'cores': 'computador.cores', 'exemplo': {'args': [0, 3], 'camera': {'y': 1.6, 'incl': -20}}},
 {'id': 'manta_mesa', 'resumo': 'manta xadrez que embrulha e abre em quatro abas', 'canal': 'livre', 'cores': 'computador.cores', 'exemplo': {'args': [0, 3, 0]}},
]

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
