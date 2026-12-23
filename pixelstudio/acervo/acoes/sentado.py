"""Sentar, ficar sentado e levantar."""
from gente_poses import _obj_livre,_vivo,acao,alto,chaves,entra,onda,perna_px,sua,volta
from acervo.acoes.parado import em_pe
FICHAS=[
 {'id': 'sentado', 'resumo': 'sentado, parado', 'canal': 'livre'},
 {'id': 'sentado_falar', 'resumo': 'fala sentado, com gestos', 'canal': 'livre'},
 {'id': 'digitar_sentado', 'resumo': 'digita sentado', 'canal': 'livre'},
 {'id': 'sentar', 'resumo': 'senta, a partir de em pé', 'canal': 'livre'},
 {'id': 'levantar', 'resumo': 'levanta, a partir de sentado', 'canal': 'livre'},
]

def _senta_base(c,x):
    k=c.get('alt',1.); s=63*x.get('assento',.45)+6.4; a,b=perna_px(c); f=21*k; y=max(0.,s-1-24.2*k-b); return dict(qy=s,q=(0,0,0),pe=(-7,y,f),pd=(7,y,f+1.5),abe=10,abd=10,je=.12,jd=.12,inc=2,cur=3),k,s,f,y
COLO=lambda s:dict(we=1.,wd=1.,Me=(-8.5,s+7.5,15),Md=(8.5,s+7.5,15),ce=(-.9,-.6,-.9),cd=(.9,-.6,-.9),he='plana',hd='plana',fe=1,fd=1)
@acao('sentado',3.2,True,nota='assento de 0,45 m (`assento` muda); âncora = embaixo do quadril')
def sentado(t,c,x):
    P,k,s,f,y=_senta_base(c,x); P.update(COLO(s))
    if k<.7: P['pe']=(-5,y+2.2*max(0,onda(t,1.2)),f+3*onda(t,1.2)); P['pd']=(5,y+2.2*max(0,-onda(t,1.2)),f-3*onda(t,1.2)); P['pea']=P['pda']=12; P['Me']=(-9,s+2,6); P['Md']=(9,s+2,6)
    P=_vivo(t,P,.9)
    if x.get('objeto'): P.update(we=0.,wd=0.); P=_obj_livre(P,x)
    return P
@acao('sentado_falar',3.0,True)
def sentado_falar(t,c,x):
    P=sentado(0,c,{**x,'objeto':None}); s=P['qy']; P.update(chaves(t%3.,[(0,{'wd':1.,'we':1.,'md':(12,-20,16),'me':(-12,-20,16),'cd':(.7,-1,-.4),'ce':(-.7,-1,-.4),'hd':'plana','he':'plana','inc':2,'cab':(0,0)}),(.35,{'wd':0.,'hd':'aberta','inc':5,'cab':(-1,0)}),(.8,{'md':(17,-17,17),'cab':(0,-1)}),(1.2,{'md':(12,-19,17),'we':0.,'he':'aberta','cab':(0,0)}),(1.8,{'me':(-17,-17,16),'md':(17,-17,16),'inc':3}),(2.5,{'wd':1.,'we':1.,'hd':'plana','he':'plana','inc':2,'cab':(0,0)}),(3.,{'wd':1.,'we':1.})])); return _obj_livre(_vivo(t,P,.6),x)
@acao('digitar_sentado',1.0,True,nota='mesa de 0,75 m')
def digitar_sentado(t,c,x):
    P,k,s,f,y=_senta_base(c,x); h=63*x.get('altura',.75)+4.; p=t%1.; a=1.4 if int(p*12)%4 in(0,1) else 0; b=1.4 if int(p*12+2)%6 in(0,1) else 0
    P.update(inc=6,cur=4,we=1.,wd=1.,Me=(-5.5,h+a,20),Md=(6.5,h+b,20),ce=(-.8,-1,-.7),cd=(.8,-1,-.7),he='digita',hd='digita',fe=1,fd=1,cab=(0,-1 if .4<p<.65 else 0)); return P
FRENTE_SENTA=19.
@acao('sentar',1.25,False,nota='começa em pé 0,30 m à frente da âncora (os pés não saem do lugar) e termina em `sentado`')
def sentar(t,c,x):
    P0,k,s,f,y=_senta_base(c,x); H=alto(c); F=FRENTE_SENTA*k; e=em_pe(0,c,x); P=dict(e); C=COLO(s)
    P.update(chaves(t,[(0,{'qy':H,'q':(0,0,F),'inc':1.5,'cur':0,'pe':(-7,0,f),'pd':(7,0,f+1.5),'abe':20,'abd':8,'je':0.,'jd':0.,'we':0.,'wd':0.,'Me':C['Me'],'Md':C['Md'],'me':(-16.5,-35,4),'md':(16.5,-35,4),'cabv':0,'he':'solta','hd':'solta'}),(.15,{'qy':H+.4,'inc':-1}),(.45,{'inc':24,'cur':8,'q':(0,0,F-9),'qy':H-9*k,'me':(-14,-26,12),'md':(14,-26,12),'cabv':1}),(.80,{'inc':17,'qy':s-1.4,'q':(0,0,0),'abe':10,'abd':10,'je':.12,'jd':.12},entra),(.92,{'qy':s,'inc':12,'we':1.,'wd':1.,'he':'plana','hd':'plana','cabv':0}),(1.25,{'inc':2,'cur':3},sua)]))
    P['fe']=P['fd']=1
    if y>0: u=sua((t-.8)/.4); P['pe']=(-5,y*u,f); P['pd']=(5,y*u,f)
    return P
@acao('levantar',1.15,False,nota='o contrário de sentar; termina em pé 0,30 m à frente da âncora')
def levantar(t,c,x):
    P0,k,s,f,y=_senta_base(c,x); H=alto(c); F=FRENTE_SENTA*k; P=em_pe(0,c,x); C=COLO(s)
    P.update(chaves(t,[(0,{'qy':s,'q':(0,0,0),'inc':2,'cur':3,'pe':(-7,0,f),'pd':(7,0,f+1.5),'abe':10,'abd':10,'je':.12,'jd':.12,'we':1.,'wd':1.,'Me':C['Me'],'Md':C['Md'],'me':(-14,-26,10),'md':(14,-26,10),'he':'plana','hd':'plana','cabv':0}),(.3,{'inc':27,'cur':8,'qy':s,'cabv':-1}),(.7,{'qy':H-6*k,'q':(0,0,F-5),'inc':17,'we':0.,'wd':0.,'je':0.,'jd':0.}),(.95,{'qy':H+.3,'q':(0,0,F),'inc':-2,'cur':0,'me':(-16.5,-36,4),'md':(16.5,-36,4),'he':'solta','hd':'solta','cabv':0},volta),(1.15,{'qy':H,'inc':1.5})])); P['fe']=P['fd']=1; return P
