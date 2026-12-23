"""Falar com o corpo: gestos, sim, não, telefone."""
import numpy as np
from gente_poses import SEGURA,_anda,_gesto,_obj_livre,_vivo,acao,chaves,entra,onda,volta
from acervo.acoes.parado import em_pe
FICHAS=[
 {'id': 'falar', 'resumo': 'gestos calmos', 'canal': 'livre'},
 {'id': 'falar_forte', 'resumo': 'conta nos dedos e bate a mão', 'canal': 'livre'},
 {'id': 'apontar', 'resumo': 'aponta para o lado, a frente, o alto, o chão ou o outro', 'canal': 'livre'},
 {'id': 'sim', 'resumo': 'faz que sim', 'canal': 'livre'},
 {'id': 'nao', 'nome': 'não com a cabeça', 'resumo': 'faz que não', 'canal': 'livre'},
 {'id': 'acenar', 'resumo': 'acena com a mão', 'canal': 'livre'},
 {'id': 'telefone', 'resumo': 'telefone no ouvido', 'canal': 'livre'},
 {'id': 'telefone_dois', 'resumo': 'um celular em cada orelha, corpo indo de um para o outro', 'canal': 'livre'},
 {'id': 'dar_de_ombros', 'resumo': 'dá de ombros', 'canal': 'livre'},
 {'id': 'mao_peito', 'nome': 'mão no peito', 'resumo': 'mão no peito, comovido', 'canal': 'livre'},
]

AB_E=dict(me=(-13,-19,17),ce=(-.7,-1,-.4),he='aberta'); AB_D=dict(md=(13,-19,17),cd=(.7,-1,-.4),hd='aberta'); SO_E=dict(me=(-16.5,-36,4),ce=(-.55,-.1,-1.),he='solta'); SO_D=dict(md=(16.5,-36,4),cd=(.55,-.1,-1.),hd='solta')
def _palmas_fora(P,x):
    if x['vista']!='frente': return P
    for L,g in(('e',-1),('d',1)):
        if P.get('h'+L)=='aberta' and P.get('v'+L) is None: P['v'+L]=None if abs(P['m'+L][0])<16 else (-150 if g<0 else -30)
    return P
@acao('falar',3.4,True,nota='gestos calmos; use boca= para a fala')
def falar(t,c,x):
    P=_gesto(t,c,x,[(0,{**SO_E,**SO_D,'cab':(0,0),'inc':1.5,'cabv':0}),(.18,{'cab':(0,-1),'inc':.6}),(.42,{**AB_E,'cab':(-1,0),'inc':3.5},volta),(.9,{'me':(-15,-17,18),'cab':(-1,-1)}),(1.15,{'me':(-12,-21,16),'cab':(0,0)}),(1.45,{**AB_D,'cab':(0,-1)},volta),(1.7,{'me':(-20,-19,16),'md':(20,-19,16),'cab':(1,0),'inc':2.5}),(2.3,{'me':(-18,-20,15),'md':(18,-20,15)}),(2.9,{**SO_E,**SO_D,'cab':(0,0),'inc':1.5}),(3.4,{**SO_E,**SO_D,'cab':(0,0),'inc':1.5})],3.4); return _obj_livre(_palmas_fora(P,x),x)
@acao('falar_forte',2.4,True,nota='conta nos dedos e bate a mão; para bronca, venda, urgência')
def falar_forte(t,c,x):
    P=_gesto(t,c,x,[(0,{'me':(-8,-17,17),'ce':(-.8,-1,-.3),'he':'plana','md':(10,-14,16),'cd':(.8,-1,-.2),'hd':'aponta','inc':4,'cab':(0,0)}),(.15,{'md':(11,-9,14),'cab':(0,1)}),(.28,{'md':(9,-17,17),'cab':(-1,-1),'inc':6},entra),(.6,{'md':(9,-17,17)}),(.75,{'md':(12,-9,14),'cab':(0,1),'inc':3}),(.88,{'md':(8,-17,17),'cab':(-1,-1),'inc':6},entra),(1.25,{'md':(8,-17,17),'hd':'aberta'}),(1.5,{'md':(21,-14,14),'me':(-21,-14,14),'he':'aberta','cab':(1,0),'inc':1},volta),(2.0,{'md':(20,-16,14),'me':(-20,-16,14),'cab':(0,0)}),(2.4,{'me':(-8,-17,17),'md':(10,-14,16),'he':'plana','hd':'aponta','inc':4})],2.4); return _obj_livre(_palmas_fora(P,x),x)
def _dir_aponta(x):
    d=x.get('para') or ('lado' if x['vista'] in('frente','costas') else 'frente'); return {'lado':(-41,-9,9),'frente':(-9,-6,30),'cima':(-15,21,17),'baixo':(-14,-26,20),'outro':(20,-8,21)}[d],d
@acao('apontar',1.1,False,nota="`para` = 'lado' | 'frente' | 'cima' | 'baixo' | 'outro'; segura no fim")
def apontar(t,c,x):
    al,d=_dir_aponta(x); L='e' if x['vista']=='frente' else 'd'; o='d' if L=='e' else 'e'; s=1 if L=='e' else -1; al=(al[0]*s,al[1],al[2]); po=(-.5*s,-1.,-.1)
    P=em_pe(0,c,x); g=6*s if d=='lado' else 0
    ch=[(0,{'m'+L:(-16.5*s,-36,4),'c'+L:(-.6*s,-.6,-.8),'h'+L:'solta','cab':(0,0),'tor':0,'inc':1.5}),(.16,{'m'+L:(-9*s,-30,8),'tor':-g,'inc':2.5,'cab':(-1*s if d=='lado' else 0,0)}),(.40,{'m'+L:al,'c'+L:po,'h'+L:'aponta','tor':g,'inc':4 if d!='cima' else -2,'cab':(-1*s if d=='lado' else 0,0)},volta),(.62,{'m'+L:(al[0]*.97,al[1]-.6,al[2]*.97)}),(1.1,{'m'+L:(al[0]*.97,al[1]-.6,al[2]*.97)})]
    P.update(chaves(t,ch)); P['f'+L]=0 if d=='lado' else 1; P=_vivo(t,P,.5 if t>.7 else 0)
    if x.get('objeto') and x['objeto'] in SEGURA and SEGURA[x['objeto']][1]: 
        q=SEGURA[x['objeto']][0](); 
        if L=='d': q={('me' if k=='md' else 'ce' if k=='cd' else 'he' if k=='hd' else k):((-v[0],)+v[1:] if isinstance(v,tuple) else v) for k,v in q.items() if k!='vd'}
        P.update(q); P['obj']=x['objeto']; P['obj_L']=o
    return P
@acao('acenar',1.2,True)
def acenar(t,c,x):
    if x['vista'] in('lado','3q_costas'): s=onda(t,.6); return _vivo(t,dict(em_pe(0,c,x),md=(17,9-abs(s),20+3*s),cd=(.5,-1,0),hd='aberta',vd=-90-14*s),.6)
    s=onda(t,.6); return _vivo(t,dict(em_pe(0,c,x),me=(-22-4*s,12-abs(s),6),ce=(-1,-1,0),he='aberta',ve=-95-14*s if x['vista']=='frente' else -90-14*s,cab=(0,0),cabi=2,inc=0,fe=0,rol=-1.5),.6)
@acao('telefone',3.2,True,nota='telefone no ouvido; use boca= para falar. `mao`=\'e\' troca a mão')
def telefone(t,c,x):
    L='e' if x['vista']=='frente' else 'd'; L=x.get('mao',L); s=-1 if L=='e' else 1; o='d' if L=='e' else 'e'; P=em_pe(0,c,x); P.update({'m'+L:(s*10.4,5.5,3.),'c'+L:(s*.9,-1.,.25),'h'+L:'segura','v'+L:-80 if (s<0) else -100,'f'+L:2 if x['vista']!='lado' else 1}); P['cabi']=-3 if x['vista']!='lado' else 0
    if x['vista']=='lado': P['v'+L]=-70; P['c'+L]=(s*1.,-.45,-.35); P['m'+L]=(s*9,5.5,1.)
    P.update(chaves(t%3.2,[(0,{'cab':(0,0),'inc':1.5}),(.5,{'cab':(0,-1),'inc':3}),(1.2,{'cab':(0,0)}),(2.0,{'cab':(0,-1),'inc':1}),(2.6,{'cab':(0,0),'inc':1.5}),(3.2,{'cab':(0,0)})])); P['obj']='celular_ouvido'; P['obj_L']=L
    if x.get('andando'): b=_anda(t,c,x,10/12,63*1.02*c.get('alt',1.)); b.update({k:v for k,v in P.items() if k[0] in 'mchvf' and k[-1]==L or k in('obj','obj_L','cabi')}); return b
    return _vivo(t,P,.8)
@acao('mao_peito',2.0,False,nota='mão no peito, comovido')
def mao_peito(t,c,x):
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'md':(16.5,-36,4),'cd':(.8,-.8,-.5),'inc':1.5,'cabi':0,'hd':'solta'}),(.4,{'md':(-1.5,-13,11),'hd':'plana','inc':-2,'cabi':4},volta),(2.,{'inc':-1})])); P['fd']=1; return _vivo(t,P,1.1 if t>.5 else 0)
@acao('dar_de_ombros',1.2,False)
def dar_de_ombros(t,c,x):
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'omb':(0,0),'me':(-16.5,-36,4),'md':(16.5,-36,4),'he':'solta','hd':'solta','cabi':0,'ce':(-.8,-1,-.5),'cd':(.8,-1,-.5)}),(.3,{'omb':(4.2,4.2),'me':(-22,-19,13),'md':(28,-19,11),'he':'aberta','hd':'aberta','cabi':5},volta),(.75,{'omb':(4,4),'me':(-22,-19,13),'md':(28,-19,11),'cabi':5}),(1.2,{'omb':(0,0),'me':(-16.5,-36,4),'md':(16.5,-36,4),'he':'solta','hd':'solta','cabi':0})])); return _obj_livre(P,x)
@acao('sim',1.0,True,nota='faz que sim')
def sim(t,c,x): s=onda(t,.5,-.25)*.5+.5; P=em_pe(0,c,x); P['cabv']=int(round(2*s)); P['cab']=(0,-round(2*s)); P['inc']=1.5+2.5*s; return _obj_livre(P,x)
@acao('nao',1.0,True,nota='faz que não')
def nao(t,c,x): P=em_pe(0,c,x); s=onda(t,.5); P['cab']=(round(1.4*s),0); P['olh']=(int(np.sign(round(s*1.2))),0); return _obj_livre(P,x)
@acao('telefone_dois',1.6,True,nota='um celular em cada orelha, corpo indo de um para o outro')
def telefone_dois(t,c,x):
    a=telefone(0,c,{**x,'mao':'e','andando':False}); b=telefone(0,c,{**x,'mao':'d','andando':False}); s=onda(t,1.6); a.update({k:v for k,v in b.items() if k[0] in 'mchvf' and k[-1]=='d' and len(k)==2}); a.update(obj='celular_ouvido',obj_L='ed',rol=2.5*s,q=(1.4*s,-.6*abs(s),0),cabi=-5*s if x['vista']!='lado' else 0); return a
