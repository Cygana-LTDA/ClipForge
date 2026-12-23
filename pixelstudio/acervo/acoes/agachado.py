"""Agachar e ajoelhar."""
from gente_poses import SEGURA,_agacha,_obj_livre,_vivo,acao,alto,chaves,entra,onda,volta
from acervo.acoes.falar import telefone
from acervo.acoes.parado import em_pe
FICHAS=[
 {'id': 'agachar', 'resumo': 'de cócoras', 'canal': 'livre'},
 {'id': 'agachado', 'resumo': 'de cócoras, parado', 'canal': 'livre'},
 {'id': 'agachado_mexer', 'resumo': 'agachado, mexe em algo perto do chão', 'canal': 'livre'},
 {'id': 'agachado_telefone', 'resumo': 'escondido, agachado, telefone no ouvido', 'canal': 'livre'},
 {'id': 'ajoelhar', 'resumo': 'desce num joelho e estende o objeto com as duas mãos', 'canal': 'livre'},
]

@acao('agachar',.9,False,nota='de cócoras; termina em `agachado`')
def agachar(t,c,x):
    P=em_pe(0,c,x); H=alto(c); a=_agacha(c); fim=agachado(0,c,x)
    P.update(chaves(t,[(0,{'qy':H,'q':(0,0,0),'inc':1.5,'cur':0,'pe':(-7.2,0,-4),'pd':(6.6,0,1),'pea':0,'pda':0,'je':0.,'jd':0.,'abe':28,'abd':6,'we':0.,'wd':0.,'Me':fim['Me'],'Md':fim['Md'],'cabv':0}),(.14,{'qy':H+.5,'inc':-1,'cabv':1}),(.62,{**a,'qy':a['qy']-1.5,'inc':22,'we':1.,'wd':1.,'cabv':0}),(.9,{'qy':a['qy'],'inc':a['inc']})])); P['he'],P['hd']=(fim['he'],fim['hd']) if t>.45 else ('solta','solta'); P['fe']=P['fd']=1; return P
@acao('agachado',3.2,True)
def agachado(t,c,x):
    P=_agacha(c); k=c.get('alt',1.); P.update(we=1.,wd=1.,Me=(-12*k,29*k,10*k),Md=(11*k,27*k,16*k),ce=(-1,-.3,-.4),cd=(1,-.3,-.4),he='plana',hd='plana',fe=1,fd=1); P=_vivo(t,P,.7)
    if x.get('objeto') and x['objeto'] in SEGURA: P.update(we=0.,wd=0.); P=_obj_livre(P,x)
    return P
@acao('agachado_mexer',1.2,True,nota='mexe em algo a 0,20 m do chão à frente (`altura` em metros)')
def agachado_mexer(t,c,x):
    P=agachado(0,c,{**x,'objeto':None}); h=63*x.get('altura',.2); p=(t/1.2)%1; P.update(inc=24,cur=13,Me=(-6,h+1.5*onda(p,.5),25),Md=(6+2*onda(p,1.),h+2+2.2*onda(p,.5,.25),26),he='segura',hd='segura',cabv=1,cab=(0,-1 if .5<p<.75 else 0)); 
    if x.get('objeto'): P['obj']=x['objeto']
    return P
@acao('ajoelhar',1.1,False,nota='desce num joelho e estende o `objeto` com as duas mãos; segura no fim')
def ajoelhar(t,c,x):
    k=c.get('alt',1.); H=alto(c); P=em_pe(0,c,x)
    P.update(chaves(t,[(0,{'qy':H,'q':(0,0,0),'inc':1.5,'pe':(-6,0,0),'pd':(6,0,0),'pea':0,'pda':0,'me':(-6,-18,14),'md':(6,-18,14),'ce':(-.7,-1,-.5),'cd':(.7,-1,-.5),'cabv':0,'abe':6,'abd':4}),(.3,{'pd':(6,3,9),'qy':H-6,'inc':6}),(.6,{'pd':(6.5,0,17*k),'pe':(-6,0,-22*k),'pea':66,'qy':25*k+7,'q':(0,0,-2),'inc':5},entra),(.68,{'qy':25*k+5.6,'cabv':-1}),(.95,{'me':(-4.5,-8,24),'md':(4.5,-8,24),'inc':3},volta),(1.1,{'me':(-4.5,-8.6,23.4),'md':(4.5,-8.6,23.4)})])); P.update(he='segura',hd='segura',fe=1,fd=1,pole=(-.7,.75),obj=x.get('objeto') or 'caixa_anel',dois=True); return _vivo(t,P,.7) if t>1. else P
@acao('agachado_telefone',3.2,True,nota='escondido, agachado, telefone no ouvido')
def agachado_telefone(t,c,x):
    P=agachado(t,c,{**x,'objeto':None}); T_=telefone(t,c,{**x,'andando':False}); L=T_['obj_L']; P.update({k:T_[k] for k in('m'+L,'c'+L,'h'+L,'v'+L,'f'+L,'cabi','obj','obj_L')}); P['w'+L]=0.; return P
