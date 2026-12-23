"""O dedo e o botão: chegar na ponta dos pés, ficar com o dedo no ar, apertar, recolher, e o dedo preso por alguém. Importar já registra: from acervo.acoes import botao.
O alvo fica à frente de quem olha para o lado (vista='lado') e à esquerda da tela de quem está de frente. alvo=(distância, altura), em metros, diz onde ele está: o padrão (0,49 e 0,994)
é o alto do botão no pedestal de acervo/objetos/volume.py. Passando de uma ação para outra com o mesmo alvo, o dedo não pula."""
import numpy as np
from math import sin,cos,pi,radians
from gente_poses import _vivo,acao,lerp,onda,sua
from acervo.acoes.parado import em_pe
FICHAS=[
 {'id':'ponta_dos_pes','nome':'na ponta dos pés','resumo':'passinho na ponta dos pés, com o indicador à frente','canal':'livre','vistas':['lado','frente']},
 {'id':'dedo_congelado','resumo':'pego no flagra: o dedo parado a um palmo do alvo','canal':'livre','vistas':['lado','frente']},
 {'id':'apertar_botao','nome':'apertar o botão','resumo':'desce o dedo, afunda o botão aos 0,17 s e segura','canal':'livre','vistas':['lado','frente']},
 {'id':'recolher_dedo','nome':'recolher o dedo','resumo':'o dedo volta devagar e as mãos se juntam no peito','canal':'livre','vistas':['lado','frente']},
 {'id':'dedo_preso','resumo':'alguém segura o indicador: o dedo fica, o corpo puxa para trás','canal':'livre','vistas':['lado','frente']},
]
ALVO=(.49,62.6/63)
def _aponta(L,ponta,desce,frente):
    """Canais do braço L com a PONTA do indicador em `ponta` (mundo). desce = graus que o dedo aponta para baixo; frente=True: para a frente dele; False: para o lado."""
    s=-1 if L=='e' else 1; a=radians(desce); d=np.array([0,-sin(a),cos(a)]) if frente else np.array([s*cos(a),-sin(a),.12]); M=np.array(ponta,float)-d*8.; return {'M'+L:tuple(M),'w'+L:1.,'h'+L:'aponta','v'+L:180-desce if frente or s<0 else desce,'c'+L:(s*.55,-1.,-.35),'f'+L:1}
def _alvo(x,dy=0.,df=0.):
    d,h=x.get('alvo') or ALVO; _D,_TOPO=d*63,h*63; lado=x['vista']=='lado' or x['vista']=='3q_costas'; return ('d',(3.5,_TOPO+dy,_D-df),True) if lado else ('e',(-_D+df,_TOPO+dy,7.),False)
_livre=lambda L:'e' if L=='d' else 'd'
@acao('dedo_congelado',2.,True,nota='pego no flagra: dedo esticado a um palmo do botão, sem mexer nada além do olho')
def dedo_congelado(t,c,x):
    L,p,fr=_alvo(x,12.,3.); o=_livre(L); so=-1 if o=='e' else 1; P=em_pe(0,c,x); P.update(_aponta(L,p,38,fr)); P.update({'inc':9. if fr else 3.,'cur':2,'q':(0,-.8,-1.) if fr else (-1.5,-.8,0),'tor':0,'rol':0 if fr else 3.,'pe':(-7,0,-7),'pd':(7,0,5),'pea':16.,'m'+o:(so*19,-30,-3),'c'+o:(so*.9,-.3,-.6),'h'+o:'aberta'}); P['olh']=(0,0) if t%2.<1.4 else (-1,0); return P
@acao('recolher_dedo',.9,False,nota='o dedo volta devagar e as duas mãos se juntam no peito; segura no fim')
def recolher_dedo(t,c,x):
    L,p,fr=_alvo(x,12.,3.); s=-1 if L=='e' else 1; o=_livre(L); a=dedo_congelado(0,c,x); P=dict(a); u=sua((t-.12)/.55); P['w'+L]=1-u; P['m'+L]=(s*3.,-15.5,13.); P['c'+L]=(s*.9,-1.,-.2); P['v'+L]=None if u>.35 else a['v'+L]; P['h'+L]='aponta' if u<.5 else 'segura'
    v=sua((t-.2)/.5); P['m'+o]=lerp(a['m'+o],(-s*2.5,-17.,12.5),v); P['c'+o]=lerp(a['c'+o],(-s*.9,-1.,-.2),v); P['h'+o]='aberta' if v<.4 else 'segura'; P['f'+o]=1 if v>.3 else 0; P['inc']=9-9*u if fr else 3-3*u; P['pea']=16*(1-u); P['q']=(0,-.8*(1-u),-1-1.5*u); P['omb']=(1.8*u,1.8*u); P['cab']=(0,-round(u)); P['pe']=(-7,0,-7+3*u); return P
@acao('apertar_botao',1.2,False,nota='desce o dedo e deixa o botão afundado (aos 0,17 s); segura, orgulhoso, com a outra mão na cintura')
def apertar_botao(t,c,x):
    k=1-sua(t/.17); L,p,fr=_alvo(x,-2.4+14*k); o=_livre(L); so=-1 if o=='e' else 1; P=em_pe(0,c,x); P.update(_aponta(L,p,52,fr)); q=sua((t-.2)/.4); P.update({'inc':10. if fr else 3.,'cur':3,'q':(0,-1.2,-.5) if fr else (-2.,-1.,0),'rol':0 if fr else 3.,'pe':(-7,0,-5),'pd':(7,0,4),'m'+o:lerp((so*17,-34,2),(so*13.5,-31.,3),q),'c'+o:(so*1.,.05,-.5),'h'+o:'punho'}); return _vivo(t,P,.5) if t>.7 else P
@acao('ponta_dos_pes',1.,True,passo=26/63,nota='passinho na ponta dos pés, com o indicador à frente na altura do botão')
def ponta_dos_pes(t,c,x):
    p=t%1.; P=em_pe(0,c,x); D=26*c.get('alt',1.)*.62
    for L,s,ph in (('e',-1,p),('d',1,(p+.5)%1)):
        if ph<.62: f=D*(.5-ph/.62); y=0.; a=30.
        else: u=(ph-.62)/.38; f=-D*.5+D*sua(u); y=8.5*sin(pi*u); a=30-14*sin(pi*u)
        P['p'+L]=(s*5.,y,f); P['p'+L+'a']=a
    L,q,fr=_alvo(x,13+1.*onda(p,.5),2.); o=_livre(L); so=-1 if o=='e' else 1; P.update(_aponta(L,q,22,fr)); P.update({'inc':9. if fr else 2.,'cur':5.,'q':(0,-3.2+1.6*abs(sin(2*pi*p)),0),'m'+o:(so*15.,-13.,6.),'c'+o:(so*1.,-.7,-.5),'h'+o:'solta','v'+o:70 if so<0 else 110,'f'+o:0,'omb':(2.5,2.5),'cab':(0,-1 if p%.5<.2 else 0)}); return P
@acao('dedo_preso',1.6,True,nota='alguém segura o indicador dele: o dedo não sai do lugar e o corpo puxa para trás. O dedo fica onde ponta_dos_pes o deixou')
def dedo_preso(t,c,x):
    L,q,fr=_alvo(x,13.,2.); o=_livre(L); so=-1 if o=='e' else 1; k=sua(t/.2); r=.5*(1 if int(t*12)%2 else -1); pu=max(0.,sin(2*pi*t/.8)); P=em_pe(0,c,x); P.update(_aponta(L,q,22,fr)); P.update({'inc':(9-15*k-2*pu) if fr else -1,'cur':-2.,'q':(0,-2.,-2.*k-1.5*pu) if fr else (3*k+1.5*pu,-2.,0),'rol':0 if fr else -5*k,'pe':(-7,0,-10),'pd':(7,0,7),'pea':10.,'m'+o:(so*20.,-14+r,3.),'c'+o:(so*1.,-.5,-.4),'h'+o:'aberta','v'+o:None,'omb':(1.5,1.5),'cab':(-round(k),1)}); return P
