"""Susto, festa, cansaço e carinho."""
from math import cos
from math import pi
from gente_poses import _obj_livre,_vivo,acao,chaves,entra,onda,sua,volta
from acervo.acoes.parado import em_pe
FICHAS=[
 {'id': 'susto', 'resumo': 'encolhe, salta para trás e congela', 'canal': 'livre'},
 {'id': 'comemorar', 'resumo': 'pula com os punhos para o alto', 'canal': 'livre'},
 {'id': 'vibrar', 'resumo': 'comemora sem pular: braços no alto, balança (para o alto de escada, cadeira, grupo)', 'canal': 'livre'},
 {'id': 'bracos_alto', 'nome': 'braços no alto', 'resumo': 'procura sinal: objeto (celular, tablet, leitor) no alto, na ponta dos pés', 'canal': 'livre'},
 {'id': 'cocar_cabeca', 'nome': 'coçar a cabeça', 'resumo': 'coça a cabeça, em dúvida', 'canal': 'livre'},
 {'id': 'facepalm', 'resumo': 'mão na testa, ombros caem, cabeça baixa', 'canal': 'livre'},
 {'id': 'palmas', 'resumo': 'bate palmas', 'canal': 'livre'},
 {'id': 'desanimar', 'resumo': 'ombros caem, cabeça baixa, suspiro', 'canal': 'livre'},
 {'id': 'abracar', 'nome': 'abraçar', 'resumo': 'fecha os braços à frente e fica', 'canal': 'livre'},
 {'id': 'cabeca_na_mesa', 'nome': 'cabeça na mesa', 'resumo': 'desaba de cansaço sobre o balcão de 0,95 m (altura), braços esticados', 'canal': 'livre'},
]

@acao('susto',1.1,False,nota='encolhe, salta para trás e congela; expressao=surpreso')
def susto(t,c,x):
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'q':(0,0,0),'inc':1.5,'cur':0,'me':(-16.5,-36,4),'md':(16.5,-36,4),'ce':(-.6,-.5,-1),'cd':(.6,-.5,-1),'he':'solta','hd':'solta','cab':(0,0),'cabv':0,'omb':(0,0),'pe':(-7.2,0,0),'pd':(6.6,0,-1),'pea':0,'pda':0,'mecha':0}),(.09,{'q':(0,-3,0),'inc':5,'cab':(0,-1)}),(.26,{'q':(0,2.5,-3),'inc':-9,'cur':-3,'me':(-15,-10,15),'md':(15,-10,15),'ce':(-1,-.7,-.4),'cd':(1,-.7,-.4),'he':'aberta','hd':'aberta','cab':(0,2),'cabv':-1,'omb':(3,3),'pea':16,'pda':12,'mecha':-1},volta),(.42,{'q':(0,-1.8,-3),'pea':0,'pda':0,'mecha':0,'cab':(0,0)},entra),(.6,{'q':(0,-.8,-3),'inc':-7}),(1.1,{'me':(-14,-13,14),'md':(14,-13,14),'omb':(2,2),'cabv':0})])); P['ve']=-105; P['vd']=-75; P['fe']=P['fd']=1
    if x['vista']=='lado': P['ve']=P['vd']=-110
    if t>.6: j=.5*(int(t*12)%2); P['q']=(j,P['q'][1],P['q'][2])
    return P
@acao('comemorar',1.0,True,nota='pula com os punhos para o alto')
def comemorar(t,c,x):
    p=t%1.; P=em_pe(0,c,x); P.update(chaves(p,[(0,{'q':(0,-6,0),'inc':9,'me':(-15,-4,10),'md':(15,-4,10),'pe':(-8,0,0),'pd':(8,0,0),'pea':0,'pda':0,'je':.4,'jd':.4,'cabv':1,'mecha':0}),(.16,{'q':(0,0,0),'inc':-4,'me':(-19,22,3),'md':(19,22,3),'pea':25,'pda':25,'cabv':-1,'je':.1,'jd':.1},entra),(.36,{'q':(0,9,0),'pe':(-9,10,-3),'pd':(8,8,-1),'me':(-20,25,2),'md':(20,25,2),'mecha':1}),(.56,{'q':(0,-1,0),'pe':(-8,0,0),'pd':(8,0,0),'pea':0,'pda':0,'mecha':0},entra),(.68,{'q':(0,-5,0),'me':(-19,16,5),'md':(19,16,5),'inc':4,'je':.4,'jd':.4,'cabv':0}),(1.,{'q':(0,-6,0),'inc':9,'me':(-15,-4,10),'md':(15,-4,10),'cabv':1})],dict(me=.03,md=.05))); P.update(ce=(-1,-.3,.1),cd=(1,-.3,.1),he='punho',hd='punho')
    if x['vista']=='lado': P['me'],P['md']=(P['me'][0],P['me'][1],P['me'][2]+9),(P['md'][0],P['md'][1],P['md'][2]+9)
    P.update(dict(obj=x['objeto'],hd='segura',na_boca=True) if x.get('objeto') else {}); return P
@acao('vibrar',.9,True,nota='comemora sem pular: braços no alto, balança (para o alto de escada, cadeira, grupo)')
def vibrar(t,c,x):
    b=onda(t,.45); s=onda(t,.9); return dict(em_pe(0,c,x),q=(1.2*s,-.8-.8*b,0),rol=3*s,me=(-19,20+2*b,4),md=(19,20-2*b,4),ce=(-1,-.2,.2),cd=(1,-.2,.2),he='punho',hd=x.get('objeto') and 'segura' or 'punho',cabv=-1,obj=x.get('objeto'),fd=0) if x['vista']!='lado' else dict(em_pe(0,c,x),q=(1.2*s,-.8-.8*b,0),me=(-19,11+2*b,21),md=(19,11-2*b,19),ce=(-1,-.2,.2),cd=(1,-.2,.2),he='punho',hd=x.get('objeto') and 'segura' or 'punho',cabv=-1,obj=x.get('objeto'))
@acao('bracos_alto',1.4,True,nota='procura sinal: `objeto` (celular, tablet, leitor) no alto, na ponta dos pés')
def bracos_alto(t,c,x):
    s=onda(t,1.4); r=sua(onda(t,.7)*.5+.5); L=dict(em_pe(0,c,x),q=(1.5*s,2.0+1.2*r,0),pea=20+8*r,pda=20+8*r,pe=(-5,0,0),pd=(5,0,-1),rol=3.5*s,inc=-3,me=(-13+2*s,20+2*r,4),md=(13+3*s,25+2*r,5),ce=(-1,-.2,.3),cd=(1,-.2,.3),he='aberta',hd='segura',cabv=-1,na_boca=True,obj=x.get('objeto') or 'celular')
    if x['vista']=='lado': L.update(me=(-13,10,20),md=(13,14+2*r,21))
    return L
@acao('cocar_cabeca',1.8,True)
def cocar_cabeca(t,c,x):
    s=onda(t,.3) if .4<t%1.8<1.5 else 0; L='d' if x['vista']!='frente' else 'e'; g=-1 if L=='e' else 1; return _vivo(t,{**em_pe(0,c,x),'m'+L:(g*9.5,17+1.3*s,1. if x['vista']!='lado' else -4.),'c'+L:(g*1,-.1,.35),'h'+L:'aberta','v'+L:(-60 if g<0 else -120) if x['vista']!='lado' else -60,'f'+L:0 if x['vista']!='lado' else 1,'cabi':3*g,'cabv':1,'cab':(0,-1),'inc':3},.5)
@acao('facepalm',1.7,False,nota='mão na testa, ombros caem, cabeça baixa')
def facepalm(t,c,x):
    L='e' if x['vista']=='frente' else 'd'; g=-1 if L=='e' else 1; P=em_pe(0,c,x); alvo=(g*4.5,8.5,11) if x['vista']!='lado' else (g*2,8.5,8.5)
    P.update(chaves(t,[(0,{'m'+L:(g*16.5,-36,4),'c'+L:(g*.8,-1,.2),'cab':(0,0),'cabv':0,'inc':1.5,'cur':0,'omb':(0,0),'h'+L:'solta'}),(.18,{'cab':(0,1),'cabv':-1,'inc':-2,'omb':(1.5,1.5)}),(.48,{'m'+L:alvo,'h'+L:'plana','cab':(0,-1),'cabv':1,'inc':7,'cur':6},entra),(.7,{'cab':(0,-2),'cabv':2,'omb':(-1.5,-1.5),'cur':10}),(1.7,{'cab':(0,-2),'cur':11})])); P['v'+L]=(-62 if g<0 else -118) if x['vista']!='lado' else -118; P['f'+L]=2 if x['vista']!='lado' else 1; P['mira']='testa'; return P
@acao('abracar',.9,False,nota='fecha os braços à frente e fica; ponha a outra pessoa 0,28 m à frente, virada para esta')
def abracar(t,c,x):
    P=em_pe(0,c,x); b=onda(t,1.8) if t>.8 else 0; P.update(chaves(t,[(0,{'me':(-16,-30,8),'md':(16,-30,8),'ce':(-1,-.5,-.2),'cd':(1,-.5,-.2),'inc':1.5,'cab':(0,0),'cabi':0}),(.3,{'me':(-17,-12,20),'md':(17,-12,20),'inc':-2}),(.7,{'me':(-3,-14,24),'md':(4,-9,25),'inc':8,'cur':4,'cab':(-1,-1),'cabi':-4},volta),(.9,{'inc':7})])); P['rol']=1.2*b; P.update(he='plana',hd='plana',fe=1,fd=1); return P
@acao('palmas',.5,True)
def palmas(t,c,x):
    a=abs(cos(2*pi*t)); l=1.5+7*a; return dict(em_pe(0,c,x),me=(-l,-13+a,17),md=(l,-13+a,17),ce=(-1,-.8,-.2),cd=(1,-.8,-.2),he='aberta',hd='aberta',ve=-75 if x['vista']!='lado' else -135,vd=-105 if x['vista']!='lado' else -135,fe=1,fd=1,q=(0,-.8*(a<.4),0),cab=(0,-1 if a<.4 else 0))
@acao('desanimar',1.4,False,nota='ombros caem, cabeça baixa, suspiro')
def desanimar(t,c,x):
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'omb':(0,0),'inc':1.5,'cur':0,'cab':(0,0),'cabv':0,'q':(0,0,0)}),(.35,{'omb':(2.5,2.5),'inc':-3,'cab':(0,1),'cabv':-1}),(.95,{'omb':(-3,-3),'inc':5,'cur':13,'cab':(0,-2),'cabv':2,'q':(0,-1.5,-1)}),(1.4,{'cur':14})])); return _obj_livre(P,x)
@acao('cabeca_na_mesa',1.4,False,nota='desaba de cansaço sobre o balcão de 0,95 m (`altura`), braços esticados')
def cabeca_na_mesa(t,c,x):
    P=em_pe(0,c,x); h=63*x.get('altura',.95)+3; P.update(chaves(t,[(0,{'inc':1.5,'cur':0,'q':(0,0,0),'we':0.,'wd':0.,'Me':(-12,h+6,24),'Md':(12,h+6,26),'cab':(0,0),'pesc':0.,'cabv':0,'omb':(0,0)}),(.3,{'inc':-4,'omb':(2,2),'cabv':-1}),(.85,{'inc':52,'cur':24,'q':(0,-5,-12),'we':1.,'wd':1.,'Me':(-12,h,30),'Md':(12,h,33),'cab':(0,-3),'pesc':6.,'cabv':2,'omb':(-1,-1)},entra),(1.4,{'cur':25})])); P.update(he='plana',hd='plana',fe=1,fd=1,ce=(-1,-.2,-.4),cd=(1,-.2,-.4)); return P
