"""Parado em pé, com pose."""
from gente_poses import _obj_livre,_vivo,acao,chaves,com_objeto,fk,onda,sua,volta
FICHAS=[
 {'id': 'parado', 'resumo': 'a pose de descanso própria de cada personagem', 'canal': 'livre'},
 {'id': 'em_pe', 'nome': 'em pé', 'resumo': 'braços soltos, respira', 'canal': 'livre'},
 {'id': 'segurar', 'resumo': 'parado com o objeto de objeto', 'canal': 'livre'},
 {'id': 'cruzar_bracos', 'nome': 'cruzar os braços', 'resumo': 'fecha os braços e fica (respira)', 'canal': 'livre'},
 {'id': 'mao_queixo', 'nome': 'mão no queixo', 'resumo': 'pensando', 'canal': 'livre'},
 {'id': 'mao_cintura', 'nome': 'mãos na cintura', 'resumo': 'mãos na cintura, orgulho ou impaciência', 'canal': 'livre'},
 {'id': 'duelo', 'resumo': 'mão perto do cinto, dedos mexendo, pernas abertas', 'canal': 'livre'},
 {'id': 'sacar', 'resumo': 'puxa o aparelho do cinto e ergue ao lado da cabeça (nunca apontado para alguém)', 'canal': 'livre'},
 {'id': 'apoiar_mesa', 'resumo': 'mãos apoiadas na mesa de 0,75 m, corpo inclinado', 'canal': 'livre'},
 {'id': 'encostar_ouvido', 'resumo': 'inclina e escuta algo sobre a bancada', 'canal': 'livre'},
 {'id': 'esconder_mao', 'nome': 'esconder a mão', 'resumo': 'leva a mão direita para trás das costas e fica', 'canal': 'livre'},
 {'id': 'olhar_em_volta', 'resumo': 'olha para os dois lados', 'canal': 'livre'},
]

@acao('em_pe',3.2,True,nota='braços soltos, respira; é a pose neutra de todos')
def em_pe(t,c,x):
    P=dict(fk('e',2+1.2*onda(t-.3,3.2),5,9),**{}); P.update(fk('d',4+1.2*onda(t-.4,3.2),5,13)); return _vivo(t,P)
@acao('segurar',3.2,True,nota='parado com o objeto de `objeto`')
def segurar(t,c,x): return _vivo(t,com_objeto(em_pe(0,c,x),x.get('objeto') or 'caixa'))
def _cruza(): return dict(me=(6.5,-21.5,12.5),md=(-6,-19.5,10.5),ce=(-1,-.75,.1),cd=(1,-.75,.1),he='segura',hd='segura',fe=1,fd=1)
@acao('cruzar_bracos',.8,False,nota='fecha os braços e fica (respira)')
def cruzar_bracos(t,c,x):
    k=_cruza(); P=em_pe(0,c,x); P.update(chaves(t,[(0,{'me':(-16.5,-36,4),'md':(16.5,-36,4),'ce':(-.6,-.6,-.8),'cd':(.6,-.6,-.8),'inc':1.5}),(.25,{'me':(-15,-22,16),'md':(13,-24,15),'ce':k['ce'],'cd':k['cd'],'inc':0}),(.55,{'me':k['me'],'md':k['md'],'inc':-1},volta),(.8,{'inc':0})])); P.update(fe=1,fd=1,he='segura' if t>.4 else 'solta',hd='segura' if t>.4 else 'solta'); P['cruzado']=t>=.55; return _vivo(t,P,.8 if t>.7 else 0)
@acao('mao_queixo',3.2,True,nota='pensando')
def mao_queixo(t,c,x):
    L='e' if x['vista']=='frente' else 'd'; g=-1 if L=='e' else 1; o='d' if L=='e' else 'e'; return _vivo(t,{**em_pe(0,c,x),'m'+L:(g*4.5,-.5,10.5),'c'+L:(g*.6,-1,.1),'h'+L:'segura','v'+L:-90,'f'+L:2 if x['vista']!='lado' else 1,'m'+o:(-g*-3.5,-20,12.5),'c'+o:(-g*1,-.7,0),'h'+o:'segura','f'+o:1,'cabi':3*g,'inc':1},.7)
@acao('duelo',2.4,True,nota='mão perto do cinto, dedos mexendo, pernas abertas')
def duelo(t,c,x):
    s=onda(t,.45) if t%2.4>.6 else 0; b=onda(t,2.4); P=dict(em_pe(0,c,x),pe=(-11,0,2),pd=(11,0,-2),abe=30,abd=30,q=(0,-2.2,0),inc=5,cur=2,me=(-22,-29+.8*s,3),md=(22,-29-.8*s,3),ce=(-1,.1,-.6),cd=(1,.1,-.6),he='aberta',hd='aberta',ve=100,vd=80,cabv=0,omb=(1,1),rol=.7*b); return _vivo(t,P,.6)
@acao('sacar',.6,False,nota='puxa o aparelho do cinto e ergue ao lado da cabeça (nunca apontado para alguém); `objeto` leitor ou tablet')
def sacar(t,c,x):
    P=duelo(0,c,x); P.update(chaves(t,[(0,{'md':(22,-29,3),'cd':(1,.1,-.6),'inc':5}),(.1,{'md':(18,-34,2),'inc':8}),(.3,{'md':(16,8,19),'cd':(.8,-1,-.1),'inc':1},volta),(.6,{'md':(16,7,18.5)})])); P.update(hd='segura' if t>.08 else 'aberta',vd=None,fd=1,sacou=t>.08); 
    if t>.08: P['obj']=x.get('objeto') or 'leitor'
    return P
@acao('mao_cintura',3.2,True,nota='mãos na cintura, orgulho ou impaciência')
def mao_cintura(t,c,x): return _vivo(t,dict(em_pe(0,c,x),me=(-13.5,-31.5,4.5),md=(13.5,-31.5,4.5),ce=(-1,.05,-.45),cd=(1,.05,-.45),he='punho',hd='punho',pe=(-9,0,0),pd=(9,0,0),inc=-1,ve=20,vd=160))
@acao('olhar_em_volta',2.8,True)
def olhar_em_volta(t,c,x):
    p=t%2.8; P=em_pe(t,c,x); 
    if .4<p<1.2: P['olh']=(-1,0); P['cab']=(-1,0) if p>.5 else (0,0); P['tor']=6*sua((p-.45)/.3)
    elif 1.6<p<2.4: P['olh']=(1,0); P['cab']=(1,0) if p>1.7 else (0,0); P['tor']=-6*sua((p-1.65)/.3); P['vira_cab']=x['vista']=='frente' and p>1.7
    return _obj_livre(P,x)
@acao('encostar_ouvido',1.2,False,nota='inclina e escuta algo sobre a bancada, a 0,95 m')
def encostar_ouvido(t,c,x):
    P=em_pe(0,c,x); h=48.; P.update(chaves(t,[(0,{'inc':1.5,'cur':0,'q':(0,0,0),'we':0.,'wd':0.,'Me':(-9,h+8,22),'Md':(9,h+8,24),'cabi':0,'cab':(0,0),'pesc':0.}),(.6,{'inc':44,'cur':16,'q':(0,-4,-9),'we':1.,'wd':1.,'pesc':-12.,'cabi':0,'cab':(0,-1)}),(1.2,{'inc':46})])); P.update(he='plana',hd='plana',fe=1,fd=1,ce=(-1,-.4,-.5),cd=(1,-.4,-.5)); return P
@acao('apoiar_mesa',3.2,True,nota='mãos apoiadas na mesa de 0,75 m, corpo inclinado')
def apoiar_mesa(t,c,x):
    h=63*x.get('altura',.75)+3; return _vivo(t,dict(em_pe(0,c,x),inc=22,cur=2,q=(0,-1.5,-6),we=1.,wd=1.,Me=(-13,h,22),Md=(13,h,22),ce=(-1,-.1,-.6),cd=(1,-.1,-.6),he='plana',hd='plana',fe=1,fd=1,pesc=-14.,cabv=0),.6)
@acao('esconder_mao',.7,False,nota='leva a mão direita para trás das costas e fica')
def esconder_mao(t,c,x):
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'md':(16.5,-36,4),'cd':(.8,-.4,-1),'omb':(0,0),'tor':0}),(.12,{'md':(18,-33,6)}),(.4,{'md':(6,-30,-12),'cd':(1,-.1,-.6),'omb':(1.5,2.5),'tor':-5},volta),(.7,{'omb':(1,1.5)})])); P['fd']=-1 if t>.2 and x['vista']=='frente' else 0; return _vivo(t,P,.6)
