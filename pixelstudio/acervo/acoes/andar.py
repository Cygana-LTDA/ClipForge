"""Andar, correr, subir e engatinhar."""
from math import sin
from math import cos
from math import pi
from gente_poses import _anda,_vivo,acao,alto,chaves,com_objeto,fk,onda,sua
from acervo.acoes.parado import em_pe
FICHAS=[
 {'id': 'andar', 'resumo': 'anda; com objeto, os braços carregam', 'canal': 'livre'},
 {'id': 'andar_devagar', 'resumo': 'passo pesado, de quem chega como herói', 'canal': 'livre'},
 {'id': 'correr', 'resumo': 'corre', 'canal': 'livre'},
 {'id': 'subir_escada', 'resumo': 'sobe escada de mão', 'canal': 'livre'},
 {'id': 'na_escada', 'resumo': 'parado no degrau, uma mão segura', 'canal': 'livre'},
 {'id': 'engatinhar', 'resumo': 'engatinha', 'canal': 'livre', 'vistas': ['lado']},
 {'id': 'empurrar_porta', 'resumo': 'empurra com a mão direita, corpo entra junto', 'canal': 'livre'},
 {'id': 'desviar_pes', 'nome': 'desviar os pés', 'resumo': 'levanta um pé, depois o outro, olhando para o chão', 'canal': 'livre'},
]

@acao('andar',10/12,True,passo=1.02,nota='10 desenhos; com `objeto` os braços carregam')
def andar(t,c,x):
    P=_anda(t,c,x,10/12,63*1.02*c.get('alt',1.)); return com_objeto(P,x.get('objeto'))
@acao('andar_devagar',14/12,True,passo=.80,nota='passo pesado, de quem chega como herói')
def andar_devagar(t,c,x):
    P=_anda(t,c,x,14/12,63*.80*c.get('alt',1.),1.15,.75); return com_objeto(P,x.get('objeto'))
@acao('correr',8/12,True,passo=1.90,nota='8 desenhos, com voo')
def correr(t,c,x):
    T=8/12; p=(t/T)%1; k=c.get('alt',1.); D=63*1.9*k; du=.32; ap=D*du; P={}; lat=2.6*k**.5
    for L,s,ph in(('e',-1,p),('d',1,(p+.5)%1)):
        if ph<du: f=ap*.42-D*ph; y=0; a=-8*(1-ph/.05) if ph<.05 else 0; u=max(0,(ph-.16)/(du-.16)); a=a+48*u
        else:
            u=(ph-du)/(1-du); f=(ap*.42-ap)+ap*1.0*sua(u)+9*k*sin(pi*u)*u; y=17*k*sin(pi*u**.8)*(1-.25*u); a=48+38*sin(pi*min(1,u*1.3)) if u<.5 else 78*(1-sua((u-.5)/.5))-6*sua((u-.5)/.5)
        P['p'+L]=(s*lat,y,f); P['p'+L+'a']=a
    m=2*2*pi*(p-du/2); P['q']=(-.8*cos(2*pi*(p-du/2)),(-3.4-2.6*cos(m))*(k*.7+.3),0); P['gir']=8*cos(2*pi*p); P['tor']=-16*cos(2*pi*(p-.03)); P['inc']=13; P['cur']=-3; P['abe']=P['abd']=3
    for L,ph in(('e',p+.5),('d',p)): b=cos(2*pi*(ph-.02)); P.update(fk(L,-4+44*b,8,86+10*b,dentro=14)); P['h'+L]='punho'
    P['cab']=(0,-.35*P['q'][1]-1); P['mecha']=1 if -cos(m)>.2 else 0; P['pesc']=-8
    if x.get('objeto'):
        P=com_objeto(P,x['objeto'])
        if P['obj'] in('tablet','celular','leitor'): P['md']=(9,-18,16)
    return P
@acao('empurrar_porta',1.4,False,nota='empurra com a mão direita, corpo entra junto; de lado ou de costas')
def empurrar_porta(t,c,x):
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'md':(12,-16,14),'cd':(.6,-1,-.5),'q':(0,0,0),'inc':1.5,'pd':(6.6,0,0),'pe':(-6,0,0),'pea':0,'pda':0,'hd':'solta','wd':0.}),(.25,{'md':(9,-7,24),'hd':'aberta','inc':-1}),(.45,{'md':(9,-7,21),'inc':6,'q':(0,-2,2)}),(.7,{'pd':(6,5,9)}),(.9,{'pd':(6,0,18),'q':(0,-3,10),'inc':15,'md':(9,-3,31),'pea':22}),(1.4,{'q':(0,-2.6,11),'inc':13})])); P['fd']=1; P['vd']=-85 if x['vista']!='lado' else -100; return P
SOBE=36.
@acao('subir_escada',1.0,True,passo=SOBE/63,nota='escada de mão à frente (de costas ou de lado); PASSO aqui é a ALTURA por ciclo')
def subir_escada(t,c,x):
    p=t%1.; P={}; k=c.get('alt',1.)
    def y(ph,d=.66):  # preso no degrau desce em relação ao corpo; solto, sobe
        if ph<d: return SOBE*(d/2-ph),0.
        u=(ph-d)/(1-d); return -SOBE*d/2+SOBE*d*sua(u),sin(pi*u)
    for L,s,ph in(('e',-1,p),('d',1,(p+.5)%1)): v,so=y(ph); P['p'+L]=(s*6,14+v,9-5*so); P['p'+L+'a']=6*so; P['j'+L]=.35
    for L,s,ph in(('e',-1,(p+.5)%1),('d',1,p)): v,so=y(ph,.62); P['M'+L]=(s*8.5,82*k+v*.9,17-4*so); P['w'+L]=1.; P['c'+L]=(s*.9,-1,-.2); P['h'+L]='punho'; P['v'+L]=-90; P['f'+L]=1 if x['vista']=='lado' else 0
    P.update(qy=alto(c)+8,q=(1.2*sin(2*pi*p),0,-6),inc=5,rol=2.*sin(2*pi*p),cabv=-1,abe=2,abd=2); return P
@acao('na_escada',3.2,True,nota='parado no degrau (0,25 m do chão), uma mão segura; `objeto` na outra')
def na_escada(t,c,x):
    k=c.get('alt',1.); P=dict(pe=(-6,16,9),pd=(6,16+18,10),je=.2,jd=.35,abe=2,abd=2,qy=alto(c)+13,q=(0,0,-5),inc=4,cur=0,we=1.,Me=(-9,86*k,17),ce=(-.9,-1,-.2),he='punho',ve=-90,fe=1 if x['vista']=='lado' else 0,wd=0.,cd=(1,-.5,0),md=(14,-6,20),hd='segura',cabv=-1); P=_vivo(t,P,.7)
    if x.get('objeto'): P['obj']=x['objeto']; P['md']=(15,18,10) if x.get('alto',False) else (13,-8,19); P['cd']=(1,-.3,.2)
    return P
@acao('engatinhar',1.0,True,passo=.55,nota='só de lado e 3/4 de costas')
def engatinhar(t,c,x):
    p=t%1.; D=63*.55; P={}; k=c.get('alt',1.)
    def ff(ph,d=.62):
        if ph<d: return D*(d/2-ph),0.
        u=(ph-d)/(1-d); return -D*d/2+D*d*sua(u),sin(pi*u)
    for L,s,ph in(('e',-1,p),('d',1,(p+.5)%1)): v,so=ff(ph); P['p'+L]=(s*5.5,1.5*so,-36*k+v); P['p'+L+'a']=78; P['j'+L]=.0
    for L,s,ph in(('e',-1,(p+.5)%1),('d',1,p)): v,so=ff(ph); P['M'+L]=(s*8.5,4.5+4*so,31*k+v*.8); P['w'+L]=1.; P['c'+L]=(s*.8,0,-.6); P['h'+L]='plana'; P['v'+L]=170 if x['vista']=='lado' else 90; P['f'+L]=1 if (x['vista']=='lado' and L=='d') else 0
    P.update(qy=25*k+4.5,q=(0,.5*onda(p,.5),0),inc=74,cur=4,rol=2*onda(p,1.),pol=(-1.,.8),pesc=-62,cabv=0,cab=(0,0)); return P
@acao('desviar_pes',1.6,True,nota='levanta um pé, depois o outro, olhando para o chão')
def desviar_pes(t,c,x):
    P=em_pe(0,c,x); p=(t/1.6)%1; k=c.get('alt',1.); L,u,s=('e',p*2,-1) if p<.5 else ('d',p*2-1,1); h=sua(u/.35) if u<.35 else 1. if u<.62 else 1-sua((u-.62)/.38); P.update({'p'+L:(s*(4.5+1.5*h),12*k*h,-1+4*h),'p'+L+'a':14*h}); P.update(q=(-s*2.6*h,-1.2*h,0),rol=-s*4*h,cabv=2,cab=(0,-1),me=(-25-2*h,-17+7*h,5),md=(25+2*h,-17+7*h,5),ce=(-.6,-1,-.5),cd=(.6,-1,-.5),he='aberta',hd='segura' if x.get('objeto') else 'aberta',inc=4,obj=x.get('objeto')); return P
