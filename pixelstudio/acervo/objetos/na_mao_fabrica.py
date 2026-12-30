"""Tesoura gigante e plugue de rede, na mão de um personagem. Importar já registra."""
from math import cos,sin,pi
import numpy as np
from gente_tela import RAMPA
from gente_poses import SEGURA,dois,um
from gente_objetos import mao,duas
FICHAS=[
 {'id': 'mao_tesourao', 'nome': 'tesoura gigante nas mãos', 'codigo': 'tesourao', 'resumo': 'tesoura gigante que abre e fecha, nas duas mãos; abre=0 a 1', 'canal': 'livre'},
 {'id': 'mao_plugue', 'nome': 'plugue de rede na mão', 'codigo': 'plugue', 'resumo': 'plugue de rede, na mão de um personagem', 'canal': 'livre'},
]
@duas('tesourao')
def _tesourao(T,E,nome,M,m,kk,t,P):
    a=float(P.get('abre',.6)); p=lambda l,y,f:E.tela(m(l,y,f))[0]
    for s in (-1,1):
        b=s*a*9; T.poli([p(0,b*.15-2.2,4),p(0,b*.15+2.2,4),p(0,b+3.2,24),p(0,b*1.25,46),p(0,b-2.4,24)],'metal',-.12*s); T.tubo([np.array(p(0,0,5)),np.array(p(0,-s*(6+4*a),-9))],[(0,2.2),(1,2.6)],'red',.0,sombra=.1)
        c=np.array(p(0,-s*(7.5+4*a),-13)); T.risca([tuple(c+[4.6*cos(q),4.6*sin(q)]) for q in np.linspace(0,2*pi,13)],RAMPA['red'][3],2)
    T.px([tuple(np.floor(p(0,0,6)))],RAMPA['shoe'][0])
SEGURA['tesourao']=(lambda:dois(5,-6,21),'')
@mao('plugue')
def _plugue(T,E,nome,H,s,ex,f,lado,t,P):
    c=np.array(H,float); q=lambda y,z,l=0:E.tela(c+np.array([l,y,z]))[0]
    T.poli([q(-3,2),q(3,2),q(3,13),q(-3,13)],'white',.0,sombra=.1); T.poli([q(-2,13),q(2,13),q(2,17),q(-2,17)],'ambar',.0); T.poli([q(3,5),q(5,6),q(3,11)],'white',-.1)
SEGURA['plugue']=(lambda:um('d',10,-10,20,'punho'),'e')
