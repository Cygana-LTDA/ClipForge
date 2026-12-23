"""Trabalho em pé na mesa."""
from gente_poses import acao,chaves,entra
from acervo.acoes.parado import em_pe
FICHAS=[
 {'id': 'digitar', 'resumo': 'digita em pé', 'canal': 'livre'},
 {'id': 'sovar', 'resumo': 'sova na mesa de 0,75 m (altura muda) à frente', 'canal': 'livre'},
]

@acao('digitar',1.0,True,nota='em pé, balcão ou mesa de 0,75 m a 0,30 m à frente; `altura` muda')
def digitar(t,c,x):
    h=63*x.get('altura',.75)+4.5; p=t%1.; a=1.4 if int(p*12)%4 in(0,1) else 0; b=1.4 if int(p*12+2)%6 in(0,1) else 0
    P=dict(em_pe(0,c,x),inc=9,cur=9,q=(0,-1.2,-3),we=1.,wd=1.,Me=(-5.5,h+a,20),Md=(6.5,h+b,20),ce=(-1,-.6,-.6),cd=(1,-.6,-.6),he='digita',hd='digita',fe=1,fd=1,cabv=1,cab=(0,-1 if p>.6 else 0)); return P
@acao('sovar',1.1,True,nota='sova na mesa de 0,75 m (`altura` muda) à frente')
def sovar(t,c,x):
    p=(t/1.1)%1; h=63*x.get('altura',.75)+3.5; P=em_pe(0,c,x); P.update(chaves(p,[(0,{'q':(0,-1,-4),'inc':14,'cur':9,'Me':(-6.5,h+4,16),'Md':(5.5,h+4.5,16),'cab':(0,0)}),(.38,{'q':(0,-3.4,-1),'inc':25,'cur':11,'Me':(-6.5,h,27),'Md':(5,h+.6,27),'cab':(0,-1)},entra),(.52,{'q':(0,-3.4,-1),'inc':25,'Me':(-6.5,h,27.5),'Md':(5,h+.6,27.5)}),(1.,{'q':(0,-1,-4),'inc':14,'cur':9,'Me':(-6.5,h+4,16),'Md':(5.5,h+4.5,16),'cab':(0,0)})])); P.update(we=1.,wd=1.,ce=(-1,-.3,-.5),cd=(1,-.3,-.5),he='punho',hd='punho',fe=1,fd=1,cabv=1,pd=(6.6,0,4),pe=(-7,0,-7)); return P
