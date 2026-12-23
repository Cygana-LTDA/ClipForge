"""Ações: cada função devolve a pose num instante t (segundos). Medidas em px da escala 1 (63 por metro), eixos do corpo (l, y, f) de gente_corpo.

Regras de animação usadas aqui: antecipação antes da ação forte, quadril que manda, braço e cabelo atrasados, olho que chega primeiro e pausa no fim.
'm?' = mão no referencial do peito (origem na base do pescoço); 'M?' = mão no mundo (chão); 'w?' escolhe entre os dois.
"""
import numpy as np
from math import sin,cos,pi,radians
OMBRO=(14.7,-7.5); LB=(16.2,15.4)
def sua(u): u=min(max(u,0.),1.); return u*u*(3-2*u)
def volta(u,k=1.5): u=min(max(u,0.),1.)-1; return 1+u*u*((k+1)*u+k)           # passa do ponto e volta
def entra(u): u=min(max(u,0.),1.); return u*u*u
def onda(t,T,f=0.): return sin(2*pi*(t/T+f))
def lerp(a,b,u):
    if a is None or b is None or isinstance(a,(str,bool)) or isinstance(b,(str,bool)): return b if u>=.5 else a
    if isinstance(a,tuple): return tuple(x+(y-x)*u for x,y in zip(a,b))
    return a+(b-a)*u
def chaves(t,lista,atraso=None):
    """lista = [(tempo, {canal: valor}, suavização)]. Canal ausente segura o último valor. atraso = {canal: segundos}."""
    canais={k for _,d,*_ in lista for k in d}; out={}
    for c in canais:
        tt=t-(atraso or {}).get(c,0.); ant=None; prox=None
        for it in lista:
            if c in it[1]:
                if it[0]<=tt: ant=it
                elif prox is None: prox=it
        if ant is None: out[c]=prox[1][c]
        elif prox is None: out[c]=ant[1][c]
        else: f=prox[2] if len(prox)>2 else sua; out[c]=lerp(ant[1][c],prox[1][c],f((tt-ant[0])/(prox[0]-ant[0])))
    return out
def fk(L,balanco,abre,cotovelo,dentro=0.):
    """Mão por ângulos: balanço do ombro (frente positivo), abertura e dobra do cotovelo. Devolve canais da pose."""
    s=-1 if L=='e' else 1; a,b,e=radians(balanco),radians(abre),radians(cotovelo); u=np.array([s*sin(b),-cos(b)*cos(a),cos(b)*sin(a)]); ab=a+e; d=radians(dentro)
    v=np.array([s*sin(b)*.5-s*sin(d),-cos(ab)*cos(d),sin(ab)*cos(d)]); v/=np.linalg.norm(v); O=np.array([s*OMBRO[0],OMBRO[1],0]); C=O+LB[0]*u; H=C+LB[1]*v; p=C-(O+H)/2
    if np.linalg.norm(p)<.8: p=np.array([s*.4,-.1,-1.])
    return {'m'+L:tuple(H),'c'+L:tuple(p/np.linalg.norm(p))}
def perna_px(c): k=c.get('alt',1.); return 49.2*k,(8. if k>.7 else 5.76)
def alto(c): a,b=perna_px(c); return (a+b)*.996
def respira(t,T=3.2):
    b=max(0.,onda(t,T,-.25)*.5+.5); b=sua(b); return b
def passinho(v,q=.5): return round(v/q)*q
def _vivo(t,P,forca=1.):
    """Respiração e um balanço lento de peso, somados a qualquer pose parada."""
    b=respira(t)*forca; o=P.get('omb',(0,0)); P['omb']=(o[0]+.9*b,o[1]+.9*b); c=P.get('cab',(0,0)); P['cab']=(c[0],c[1]+passinho(.8*respira(t-.18)*forca,1.)); q=P.get('q',(0,0,0)); P['q']=(q[0]+.6*onda(t,6.4)*forca,q[1]-.25*abs(onda(t,6.4)),q[2]); return P
# braços que seguram -----------------------------------------------------------------------------------------------------
def dois(l,y,f,d=.0): return dict(me=(-l,y+d,f),md=(l,y-d,f),ce=(-.8,-1.,-.5),cd=(.8,-1.,-.5),he='segura',hd='segura',fe=1,fd=1)
def um(L,l,y,f,kind='segura',polo=(.6,-1.,-.5),v=None):
    s=-1 if L=='e' else 1; return {'m'+L:(s*l,y,f),'c'+L:(s*polo[0],polo[1],polo[2]),'h'+L:kind,'v'+L:v}
SEGURA={ # objeto -> (canais dos braços, mão que fica livre)
 'caixa':(lambda:dois(11.5,-27,17),''),'computador':(lambda:dois(10.5,-23,16),''),'cobertor':(lambda:dict(dois(8,-22,17),me=(-8,-29,15),md=(9,-17,19)),''),'maleta':(lambda:um('d',18.5,-37.5,2),'e'),
 'pastas':(lambda:um('d',13.5,-27,10,polo=(.9,-.4,-.9)),'e'),'pilha':(lambda:dois(8,-24,17),''),'prancheta':(lambda:um('d',7,-20,16),'e'),'folha':(lambda:um('d',10,-17,18),'e'),'tablet':(lambda:um('d',7,-17,17),'e'),
 'celular':(lambda:um('d',9,-13,16),'e'),'buque_rosas':(lambda:um('d',7,-19,15),'e'),'buque_girassois':(lambda:um('d',7,-19,15),'e'),'cartao':(lambda:um('d',7,-13,16),'e'),'convite':(lambda:um('d',7,-13,16),'e'),'caixa_anel':(lambda:um('d',6,-15,17),'e'),
 'lanterna':(lambda:um('d',14,-22,17),'e'),'rolo_massa':(lambda:um('d',15,-14,8,polo=(.8,-1,0)),'e'),'pao':(lambda:um('d',8,-14,16),'e'),'pao_queijo':(lambda:um('d',8,-14,16),'e'),'bolacha':(lambda:um('d',8,-14,16),'e'),'bandeja':(lambda:dois(9,-22,18),''),'assadeira':(lambda:dois(12,-23,18),''),
 'escada':(lambda:um('d',14.2,-4,17,polo=(.5,-1,.3)),'e'),'medidor':(lambda:um('d',6,-17,17),'e'),'leitor':(lambda:um('d',12,-14,20),'e'),'chave_fenda':(lambda:um('d',16,-13,12,polo=(.8,-1,-.2)),'e'),'chave_inglesa':(lambda:um('d',16,-13,12,polo=(.8,-1,-.2)),'e'),'pinca':(lambda:um('d',11,-15,16),'e'),
 'caneca':(lambda:um('d',10,-18,15),'e'),'caneta':(lambda:um('d',12,-17,16),'e'),'guardanapo':(lambda:um('d',12,-19,15),'e'),'placa':(lambda:dois(9,-18,17),''),'notebook':(lambda:um('d',12.5,-27,11,polo=(.9,-.4,-.9)),'e'),'cabo':(lambda:um('d',12,-17,16),'e'),'trena':(lambda:um('d',10,-18,16),'e'),'dinossauro':(lambda:um('d',8,-14,16),'e'),'gato':(lambda:dict(dois(6,-24,15),me=(-6,-28,14),md=(8,-19,15)),''),'fone':(lambda:um('d',12,-17,16),'e')}
def com_objeto(P,obj):
    if obj and obj in SEGURA: P.update(SEGURA[obj][0]()); P['obj']=obj
    return P
LIVRE_E={'parado','em_pe','andar','correr','segurar'}
# ----------------------------------------------------------------------------------------------------------------------------
A={}
def acao(nome,dur,repete,passo=None,nota=''):
    def d(f): A[nome]=dict(f=f,dur=dur,repete=repete,passo=passo,nota=nota); return f
    return d
@acao('em_pe',3.2,True,nota='braços soltos, respira; é a pose neutra de todos')
def em_pe(t,c,x):
    P=dict(fk('e',2+1.2*onda(t-.3,3.2),5,9),**{}); P.update(fk('d',4+1.2*onda(t-.4,3.2),5,13)); return _vivo(t,P)
@acao('segurar',3.2,True,nota='parado com o objeto de `objeto`')
def segurar(t,c,x): return _vivo(t,com_objeto(em_pe(0,c,x),x.get('objeto') or 'caixa'))
D_ANDA=.60
def _anda(t,c,x,T,passo,estilo=1.,br=1.):
    p=(t/T)%1.; k=c.get('alt',1.); D=passo; ap=D_ANDA*D; f0=ap*.47; P={}; lat=3.2 if x['vista'] in('frente','costas') else 3.
    for L,s,ph in(('e',-1,p),('d',1,(p+.5)%1)):
        if ph<D_ANDA:
            f=f0-D*ph; y=0.; a=-20*(1-sua(ph/.10)) if ph<.10 else 0.
            if ph>.36: u=(ph-.36)/(D_ANDA-.36); a=42*u**1.5
        else:
            u=(ph-D_ANDA)/(1-D_ANDA); f=(f0-ap)+(ap)*sua(u)*1.0; y=(5.2*sin(pi*min(1,u*1.05))**1.0)*(k*.5+.5); a=42*(1-sua(u/.55)) if u<.55 else -20*sua((u-.55)/.45)
        P['p'+L]=(s*lat*k**.5,y,f); P['p'+L+'a']=a
    ps=(p-D_ANDA/2)*2*pi*2; P['q']=(-1.3*cos(2*pi*(p-D_ANDA/2)),(-2.1+1.35*cos(ps))*(k*.7+.3)*estilo,0); P['gir']=5.5*cos(2*pi*p); P['tor']=-9*cos(2*pi*(p-.04)); P['rol']=1.6*cos(2*pi*(p-D_ANDA/2)); P['inc']=4.*estilo; P['cur']=-1.
    P['abe']=P['abd']=7.
    for L,ph in(('e',p+.5),('d',p)): b=cos(2*pi*(ph-.06)); b2=cos(2*pi*(ph-.13)); P.update(fk(L,2+21*b*br,5,14+11*max(0,b2)+6*b2))
    P['cab']=(0,.5*(P['q'][1]*-1-1.6)); P['mecha']=0; return P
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
def _gesto(t,c,x,chs,T,base=None):
    P=dict(base or em_pe(0,c,x)); P.update(chaves(t%T,chs,dict(cab=.0,ce=0,cd=0))); return _vivo(t,P,.6)
AB_E=dict(me=(-13,-19,17),ce=(-.7,-1,-.4),he='aberta'); AB_D=dict(md=(13,-19,17),cd=(.7,-1,-.4),hd='aberta'); SO_E=dict(me=(-16.5,-36,4),ce=(-.55,-.1,-1.),he='solta'); SO_D=dict(md=(16.5,-36,4),cd=(.55,-.1,-1.),hd='solta')
def _palmas_fora(P,x):
    if x['vista']!='frente': return P
    for L,g in(('e',-1),('d',1)):
        if P.get('h'+L)=='aberta' and P.get('v'+L) is None: P['v'+L]=None if abs(P['m'+L][0])<16 else (-150 if g<0 else -30)
    return P
def _obj_livre(P,x):
    """Com objeto numa mão, só a outra gesticula."""
    o=x.get('objeto')
    if o and o in SEGURA: q=SEGURA[o][0](); P.update(q); P['obj']=o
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
@acao('digitar',1.0,True,nota='em pé, balcão ou mesa de 0,75 m a 0,30 m à frente; `altura` muda')
def digitar(t,c,x):
    h=63*x.get('altura',.75)+4.5; p=t%1.; a=1.4 if int(p*12)%4 in(0,1) else 0; b=1.4 if int(p*12+2)%6 in(0,1) else 0
    P=dict(em_pe(0,c,x),inc=9,cur=9,q=(0,-1.2,-3),we=1.,wd=1.,Me=(-5.5,h+a,20),Md=(6.5,h+b,20),ce=(-1,-.6,-.6),cd=(1,-.6,-.6),he='digita',hd='digita',fe=1,fd=1,cabv=1,cab=(0,-1 if p>.6 else 0)); return P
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
def _agacha(c): k=c.get('alt',1.); return dict(qy=20*k+6,q=(0,0,-10*k),inc=16,cur=10,pe=(-8.5*k**.5,0,-9*k),pd=(8.5*k**.5,0,4*k),pea=34,pda=0,je=.55,jd=.55,abe=22,abd=20)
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
@acao('cocar_cabeca',1.8,True)
def cocar_cabeca(t,c,x):
    s=onda(t,.3) if .4<t%1.8<1.5 else 0; L='d' if x['vista']!='frente' else 'e'; g=-1 if L=='e' else 1; return _vivo(t,{**em_pe(0,c,x),'m'+L:(g*9.5,17+1.3*s,1. if x['vista']!='lado' else -4.),'c'+L:(g*1,-.1,.35),'h'+L:'aberta','v'+L:(-60 if g<0 else -120) if x['vista']!='lado' else -60,'f'+L:0 if x['vista']!='lado' else 1,'cabi':3*g,'cabv':1,'cab':(0,-1),'inc':3},.5)
@acao('facepalm',1.7,False,nota='mão na testa, ombros caem, cabeça baixa')
def facepalm(t,c,x):
    L='e' if x['vista']=='frente' else 'd'; g=-1 if L=='e' else 1; P=em_pe(0,c,x); alvo=(g*4.5,8.5,11) if x['vista']!='lado' else (g*2,8.5,8.5)
    P.update(chaves(t,[(0,{'m'+L:(g*16.5,-36,4),'c'+L:(g*.8,-1,.2),'cab':(0,0),'cabv':0,'inc':1.5,'cur':0,'omb':(0,0),'h'+L:'solta'}),(.18,{'cab':(0,1),'cabv':-1,'inc':-2,'omb':(1.5,1.5)}),(.48,{'m'+L:alvo,'h'+L:'plana','cab':(0,-1),'cabv':1,'inc':7,'cur':6},entra),(.7,{'cab':(0,-2),'cabv':2,'omb':(-1.5,-1.5),'cur':10}),(1.7,{'cab':(0,-2),'cur':11})])); P['v'+L]=(-62 if g<0 else -118) if x['vista']!='lado' else -118; P['f'+L]=2 if x['vista']!='lado' else 1; P['mira']='testa'; return P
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
@acao('ajoelhar',1.1,False,nota='desce num joelho e estende o `objeto` com as duas mãos; segura no fim')
def ajoelhar(t,c,x):
    k=c.get('alt',1.); H=alto(c); P=em_pe(0,c,x)
    P.update(chaves(t,[(0,{'qy':H,'q':(0,0,0),'inc':1.5,'pe':(-6,0,0),'pd':(6,0,0),'pea':0,'pda':0,'me':(-6,-18,14),'md':(6,-18,14),'ce':(-.7,-1,-.5),'cd':(.7,-1,-.5),'cabv':0,'abe':6,'abd':4}),(.3,{'pd':(6,3,9),'qy':H-6,'inc':6}),(.6,{'pd':(6.5,0,17*k),'pe':(-6,0,-22*k),'pea':66,'qy':25*k+7,'q':(0,0,-2),'inc':5},entra),(.68,{'qy':25*k+5.6,'cabv':-1}),(.95,{'me':(-4.5,-8,24),'md':(4.5,-8,24),'inc':3},volta),(1.1,{'me':(-4.5,-8.6,23.4),'md':(4.5,-8.6,23.4)})])); P.update(he='segura',hd='segura',fe=1,fd=1,pole=(-.7,.75),obj=x.get('objeto') or 'caixa_anel',dois=True); return _vivo(t,P,.7) if t>1. else P
@acao('estender',1.0,False,nota='entrega o `objeto` à frente; no fim o braço fica esticado')
def estender(t,c,x):
    P=com_objeto(em_pe(0,c,x),x.get('objeto') or 'cartao'); m=P['md']; P.update(chaves(t,[(0,{'md':m,'inc':1.5,'cab':(0,0)}),(.16,{'md':(m[0],m[1]-1,m[2]-4),'inc':0}),(.5,{'md':(7,-11,30),'inc':7,'cab':(0,-1)},volta),(1.,{'md':(7,-11.6,29)})])); P['cd']=(.7,-1,-.4); 
    if P.get('fe')==1: P['me']=(-7,-11.6,P['md'][2]); P['ce']=(-.7,-1,-.4)
    P['fd']=1; return P
@acao('abracar',.9,False,nota='fecha os braços à frente e fica; ponha a outra pessoa 0,28 m à frente, virada para esta')
def abracar(t,c,x):
    P=em_pe(0,c,x); b=onda(t,1.8) if t>.8 else 0; P.update(chaves(t,[(0,{'me':(-16,-30,8),'md':(16,-30,8),'ce':(-1,-.5,-.2),'cd':(1,-.5,-.2),'inc':1.5,'cab':(0,0),'cabi':0}),(.3,{'me':(-17,-12,20),'md':(17,-12,20),'inc':-2}),(.7,{'me':(-3,-14,24),'md':(4,-9,25),'inc':8,'cur':4,'cab':(-1,-1),'cabi':-4},volta),(.9,{'inc':7})])); P['rol']=1.2*b; P.update(he='plana',hd='plana',fe=1,fd=1); return P
@acao('sovar',1.1,True,nota='sova na mesa de 0,75 m (`altura` muda) à frente')
def sovar(t,c,x):
    p=(t/1.1)%1; h=63*x.get('altura',.75)+3.5; P=em_pe(0,c,x); P.update(chaves(p,[(0,{'q':(0,-1,-4),'inc':14,'cur':9,'Me':(-6.5,h+4,16),'Md':(5.5,h+4.5,16),'cab':(0,0)}),(.38,{'q':(0,-3.4,-1),'inc':25,'cur':11,'Me':(-6.5,h,27),'Md':(5,h+.6,27),'cab':(0,-1)},entra),(.52,{'q':(0,-3.4,-1),'inc':25,'Me':(-6.5,h,27.5),'Md':(5,h+.6,27.5)}),(1.,{'q':(0,-1,-4),'inc':14,'cur':9,'Me':(-6.5,h+4,16),'Md':(5.5,h+4.5,16),'cab':(0,0)})])); P.update(we=1.,wd=1.,ce=(-1,-.3,-.5),cd=(1,-.3,-.5),he='punho',hd='punho',fe=1,fd=1,cabv=1,pd=(6.6,0,4),pe=(-7,0,-7)); return P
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
@acao('palmas',.5,True)
def palmas(t,c,x):
    a=abs(cos(2*pi*t)); l=1.5+7*a; return dict(em_pe(0,c,x),me=(-l,-13+a,17),md=(l,-13+a,17),ce=(-1,-.8,-.2),cd=(1,-.8,-.2),he='aberta',hd='aberta',ve=-75 if x['vista']!='lado' else -135,vd=-105 if x['vista']!='lado' else -135,fe=1,fd=1,q=(0,-.8*(a<.4),0),cab=(0,-1 if a<.4 else 0))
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
@acao('desanimar',1.4,False,nota='ombros caem, cabeça baixa, suspiro')
def desanimar(t,c,x):
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'omb':(0,0),'inc':1.5,'cur':0,'cab':(0,0),'cabv':0,'q':(0,0,0)}),(.35,{'omb':(2.5,2.5),'inc':-3,'cab':(0,1),'cabv':-1}),(.95,{'omb':(-3,-3),'inc':5,'cur':13,'cab':(0,-2),'cabv':2,'q':(0,-1.5,-1)}),(1.4,{'cur':14})])); return _obj_livre(P,x)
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
@acao('puxar',.9,False,nota='agachado, arranca algo do chão num puxão (termina em pé de braço alto)')
def puxar(t,c,x):
    a=_agacha(c); H=alto(c); P=dict(em_pe(0,c,x)); P.update(chaves(t,[(0,{**a,'wd':1.,'Md':(8,4,22),'md':(12,-10,22),'cd':(.8,-.5,-.4),'inc':26}),(.25,{'qy':a['qy']-1.5,'Md':(8,4,22)}),(.55,{'qy':H,'q':(0,0,0),'inc':-6,'cur':-2,'wd':0.,'md':(17,12,14) if x['vista']!='lado' else (17,1,24),'je':0.,'jd':0.,'pea':0,'pe':(-8,0,-6),'pd':(8,0,3)},volta),(.9,{'inc':0,'md':(15,-6,17)})])); P.update(hd='segura',fd=1,obj=x.get('objeto')); return P
@acao('telefone_dois',1.6,True,nota='um celular em cada orelha, corpo indo de um para o outro')
def telefone_dois(t,c,x):
    a=telefone(0,c,{**x,'mao':'e','andando':False}); b=telefone(0,c,{**x,'mao':'d','andando':False}); s=onda(t,1.6); a.update({k:v for k,v in b.items() if k[0] in 'mchvf' and k[-1]=='d' and len(k)==2}); a.update(obj='celular_ouvido',obj_L='ed',rol=2.5*s,q=(1.4*s,-.6*abs(s),0),cabi=-5*s if x['vista']!='lado' else 0); return a
@acao('agachado_telefone',3.2,True,nota='escondido, agachado, telefone no ouvido')
def agachado_telefone(t,c,x):
    P=agachado(t,c,{**x,'objeto':None}); T_=telefone(t,c,{**x,'andando':False}); L=T_['obj_L']; P.update({k:T_[k] for k in('m'+L,'c'+L,'h'+L,'v'+L,'f'+L,'cabi','obj','obj_L')}); P['w'+L]=0.; return P
@acao('desviar_pes',1.6,True,nota='levanta um pé, depois o outro, olhando para o chão')
def desviar_pes(t,c,x):
    P=em_pe(0,c,x); p=(t/1.6)%1; k=c.get('alt',1.); L,u,s=('e',p*2,-1) if p<.5 else ('d',p*2-1,1); h=sua(u/.35) if u<.35 else 1. if u<.62 else 1-sua((u-.62)/.38); P.update({'p'+L:(s*(4.5+1.5*h),12*k*h,-1+4*h),'p'+L+'a':14*h}); P.update(q=(-s*2.6*h,-1.2*h,0),rol=-s*4*h,cabv=2,cab=(0,-1),me=(-25-2*h,-17+7*h,5),md=(25+2*h,-17+7*h,5),ce=(-.6,-1,-.5),cd=(.6,-1,-.5),he='aberta',hd='segura' if x.get('objeto') else 'aberta',inc=4,obj=x.get('objeto')); return P
@acao('esconder_mao',.7,False,nota='leva a mão direita para trás das costas e fica')
def esconder_mao(t,c,x):
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'md':(16.5,-36,4),'cd':(.8,-.4,-1),'omb':(0,0),'tor':0}),(.12,{'md':(18,-33,6)}),(.4,{'md':(6,-30,-12),'cd':(1,-.1,-.6),'omb':(1.5,2.5),'tor':-5},volta),(.7,{'omb':(1,1.5)})])); P['fd']=-1 if t>.2 and x['vista']=='frente' else 0; return _vivo(t,P,.6)
@acao('cabeca_na_mesa',1.4,False,nota='desaba de cansaço sobre o balcão de 0,95 m (`altura`), braços esticados')
def cabeca_na_mesa(t,c,x):
    P=em_pe(0,c,x); h=63*x.get('altura',.95)+3; P.update(chaves(t,[(0,{'inc':1.5,'cur':0,'q':(0,0,0),'we':0.,'wd':0.,'Me':(-12,h+6,24),'Md':(12,h+6,26),'cab':(0,0),'pesc':0.,'cabv':0,'omb':(0,0)}),(.3,{'inc':-4,'omb':(2,2),'cabv':-1}),(.85,{'inc':52,'cur':24,'q':(0,-5,-12),'we':1.,'wd':1.,'Me':(-12,h,30),'Md':(12,h,33),'cab':(0,-3),'pesc':6.,'cabv':2,'omb':(-1,-1)},entra),(1.4,{'cur':25})])); P.update(he='plana',hd='plana',fe=1,fd=1,ce=(-1,-.2,-.4),cd=(1,-.2,-.4)); return P
def segundo(P,o):
    """Outro objeto, na mão 'e' (escada no ombro + maleta, por exemplo)."""
    q=SEGURA[o][0](); P.update(me=(-abs(q['md'][0]),*q['md'][1:]),ce=(-abs(q['cd'][0]),*q['cd'][1:]),he='segura',fe=1,obj2=o); return P
NOMES={'coçar_cabeça':'cocar_cabeca','coçar_cabeca':'cocar_cabeca','cruzar_braços':'cruzar_bracos','neutro':'em_pe','abraçar':'abracar','pegar_mesa':'pegar','aplaudir':'palmas','ajoelhar_estender':'ajoelhar','carregar':'andar','desanimado':'desanimar','comemorar_parado':'vibrar'}
