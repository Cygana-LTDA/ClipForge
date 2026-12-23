"""Pegar, entregar e levar à boca."""
from gente_poses import SEGURA,_agacha,_vivo,acao,alto,chaves,com_objeto,onda,sua,volta
from acervo.acoes.parado import em_pe
FICHAS=[
 {'id': 'pegar', 'resumo': 'pega da mesa (0,75 m) à frente', 'canal': 'livre'},
 {'id': 'pegar_chao', 'nome': 'pegar do chão', 'resumo': 'agacha, pega do chão com as duas mãos e levanta', 'canal': 'livre'},
 {'id': 'levantar_objeto', 'resumo': 'ergue o objeto como troféu com a mão direita', 'canal': 'livre'},
 {'id': 'estender', 'resumo': 'entrega o objeto à frente', 'canal': 'livre'},
 {'id': 'puxar', 'resumo': 'agachado, arranca algo do chão num puxão (termina em pé de braço alto)', 'canal': 'livre'},
 {'id': 'morder', 'resumo': 'leva o objeto à boca aos 0,5 s, morde, mastiga (boca= alterna sozinha)', 'canal': 'livre'},
 {'id': 'enxugar_olho', 'resumo': 'passa o objeto (guardanapo) ou a mão no olho', 'canal': 'livre'},
]

@acao('pegar',1.5,False,nota='pega da mesa (0,75 m) à frente; a partir de 0,65 s o `objeto` está na mão')
def pegar(t,c,x):
    h=63*x.get('altura',.75)+3; P=em_pe(0,c,x)
    P.update(chaves(t,[(0,{'inc':1.5,'cur':0,'q':(0,0,0),'md':(16.5,-36,4),'cd':(.55,-.1,-1.),'wd':0.,'Md':(8,h+10,20),'hd':'solta','cab':(0,0),'cabv':0}),(.12,{'cabv':1,'cab':(0,-1)}),(.25,{'inc':-1,'q':(0,-.5,-1)}),(.55,{'inc':17,'cur':9,'q':(0,-2.5,-3),'wd':1.,'Md':(8,h+2,27),'cd':(.7,-.5,-1),'hd':'aberta'}),(.66,{'Md':(8,h,27),'hd':'segura'}),(.8,{'Md':(8,h,27),'inc':17,'cur':9,'cabv':1}),(1.2,{'inc':1,'cur':0,'q':(0,0,0),'wd':0.,'md':(9,-16,16),'cabv':0},volta),(1.5,{'inc':1.5})])); P['fd']=1
    if t>=.62: P['obj']=x.get('objeto') or 'caneca'
    return P
@acao('pegar_chao',1.9,False,nota='agacha, pega do chão com as duas mãos e levanta; de lado fica melhor')
def pegar_chao(t,c,x):
    k=c.get('alt',1.); P=em_pe(0,c,x); H=alto(c)
    P.update(chaves(t,[(0,{'qy':H,'q':(0,0,0),'inc':1.5,'cur':0,'we':0.,'wd':0.,'Me':(-10,30,15),'Md':(10,30,15),'pe':(-7.2,0,0),'pd':(7.2,0,2),'je':.1,'jd':.1,'cabv':0,'he':'solta','hd':'solta','pea':0,'pda':0}),(.14,{'cabv':1,'qy':H+.5}),(.62,{'qy':25*k+6,'q':(0,0,-11),'inc':34,'cur':16,'we':1.,'wd':1.,'Me':(-10,7,20),'Md':(10,7,20),'he':'aberta','hd':'aberta','pea':14,'pda':0,'je':.5,'jd':.5}),(.80,{'Me':(-10,5,20),'Md':(10,5,20),'he':'segura','hd':'segura'}),(.98,{'qy':27*k+6,'inc':30,'Me':(-11,9,20),'Md':(11,9,20)}),(1.46,{'we':1.,'wd':1.}),(1.5,{'Me':(-11.5,60*k,17),'Md':(11.5,60*k,17),'qy':H-.8,'q':(0,0,0),'inc':-3,'cur':2,'we':0.,'wd':0.,'je':.1,'jd':.1,'pea':0,'cabv':0},volta),(1.9,{'qy':H,'inc':1.5})]))
    if t>.98: q=SEGURA.get(x.get('objeto') or 'caixa',SEGURA['caixa'])[0](); P.update(q)
    P['fe']=P['fd']=1
    if t>=.80: P['obj']=x.get('objeto') or 'caixa'; P['obj_chao']=t<1.0
    return P
@acao('levantar_objeto',1.6,False,nota='ergue o `objeto` como troféu com a mão direita; segura no fim')
def levantar_objeto(t,c,x):
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'md':(9,-16,16),'cd':(.6,-1,-.4),'inc':1.5,'q':(0,0,0),'cab':(0,0),'cabv':0,'omb':(0,0),'pea':0,'pda':0}),(.25,{'md':(10,-22,14),'inc':6,'q':(0,-3.5,0),'cabv':1}),(.58,{'md':(15,24,6),'cd':(1,.1,.3),'inc':-3,'q':(0,0,0),'cabv':-1,'cab':(-1,0)},volta),(1.6,{'md':(15,23,6)})])); P.update(hd='segura',fd=1,obj=x.get('objeto') or 'pao')
    if x['vista']=='lado': u=sua((t-.25)/.33); P['md']=(P['md'][0],P['md'][1]-10*u,P['md'][2]+17*u)
    return _vivo(t,P,.6 if t>.8 else 0)
@acao('estender',1.0,False,nota='entrega o `objeto` à frente; no fim o braço fica esticado')
def estender(t,c,x):
    P=com_objeto(em_pe(0,c,x),x.get('objeto') or 'cartao'); m=P['md']; P.update(chaves(t,[(0,{'md':m,'inc':1.5,'cab':(0,0)}),(.16,{'md':(m[0],m[1]-1,m[2]-4),'inc':0}),(.5,{'md':(7,-11,30),'inc':7,'cab':(0,-1)},volta),(1.,{'md':(7,-11.6,29)})])); P['cd']=(.7,-1,-.4); 
    if P.get('fe')==1: P['me']=(-7,-11.6,P['md'][2]); P['ce']=(-.7,-1,-.4)
    P['fd']=1; return P
@acao('morder',2.0,False,nota='leva o `objeto` à boca aos 0,5 s, morde, mastiga (boca= alterna sozinha)')
def morder(t,c,x):
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'md':(9,-15,15),'cd':(.8,-1,-.3),'cab':(0,0),'inc':1.5,'cabv':0}),(.15,{'md':(10,-18,16)}),(.5,{'md':(3.6,-1.8,11),'cab':(0,-1),'inc':4},sua),(.72,{'md':(3.6,-1.8,11),'cab':(0,-1)}),(.85,{'md':(6,-3,15),'cab':(0,1),'inc':0},volta),(1.2,{'md':(9,-13,15),'cab':(0,0),'inc':1.5}),(2.,{'md':(9,-14,15)})])); P.update(hd='segura',fd=2 if x['vista']!='lado' and .35<t<.95 else 1,obj=x.get('objeto') or 'pao',mordido=t>.75,na_boca=.3<t<.85)
    if .3<t<.68: P['bo']=4 if t>.42 else 2
    elif t>.9: P['bo']=1 if int(t*6)%2 else 0
    return P
@acao('enxugar_olho',2.2,True,nota='passa o `objeto` (guardanapo) ou a mão no olho; expressao=preocupado ou feliz')
def enxugar_olho(t,c,x):
    s=onda(t,.55); L='e' if x['vista']=='frente' else 'd'; g=-1 if L=='e' else 1; a=(g*4.+.9*s,7.5,11) if x['vista']!='lado' else (g*2,8.5+.6*s,11.5); P=_vivo(t,{**em_pe(0,c,x),'m'+L:a,'c'+L:(g*.8,-1,.1),'h'+L:'segura','v'+L:-80 if g<0 else -100,'f'+L:2 if x['vista']!='lado' else 1,'inc':5,'cur':4,'cabv':1,'cabi':-3*g,'omb':(1.2*max(0,s),1.2*max(0,s))},.5); P['obj']='guardanapo' if (x.get('objeto') or 'guardanapo')=='guardanapo' else None; P['obj_L']=L
    if P['obj'] is None: P=_outra(P,x,L)
    return P
def _outra(P,x,L):
    o=x['objeto']; ot='e' if L=='d' else 'd'; q=SEGURA[o][0](); s=-1 if ot=='e' else 1
    P.update({'m'+ot:(s*abs(q['md'][0]),*q['md'][1:]),'c'+ot:(s*abs(q['cd'][0]),*q['cd'][1:]),'h'+ot:'segura','f'+ot:1,'obj':o,'obj_L':ot}); return P
@acao('puxar',.9,False,nota='agachado, arranca algo do chão num puxão (termina em pé de braço alto)')
def puxar(t,c,x):
    a=_agacha(c); H=alto(c); P=dict(em_pe(0,c,x)); P.update(chaves(t,[(0,{**a,'wd':1.,'Md':(8,4,22),'md':(12,-10,22),'cd':(.8,-.5,-.4),'inc':26}),(.25,{'qy':a['qy']-1.5,'Md':(8,4,22)}),(.55,{'qy':H,'q':(0,0,0),'inc':-6,'cur':-2,'wd':0.,'md':(17,12,14) if x['vista']!='lado' else (17,1,24),'je':0.,'jd':0.,'pea':0,'pe':(-8,0,-6),'pd':(8,0,3)},volta),(.9,{'inc':0,'md':(15,-6,17)})])); P.update(hd='segura',fd=1,obj=x.get('objeto')); return P
