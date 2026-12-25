"""Luz, sombra e tremor da imagem inteira."""
import numpy as np, formato
from motor import acaso
from efeitos import C,XX,YY
from efeitos import EFEITOS
FICHAS=[
 {'id': 'feixe', 'resumo': 'facho de luz a partir de um ponto', 'canal': 'livre', 'exemplo': {'kw': {'para': [60, 250]}}},
 {'id': 'clarao', 'nome': 'clarão', 'resumo': 'a tela clareia num instante', 'canal': 'livre'},
 {'id': 'escuro', 'resumo': 'escurece tudo, menos um círculo', 'canal': 'livre'},
 {'id': 'tremor', 'resumo': 'a tela treme', 'canal': 'livre'},
]

def e_feixe(img,t,d,pt,info,para=None,abre=16,cor='#FDEFC6',forca=.22):
    """Facho visível de lanterna, de `em` até para=(col, lin), em dois degraus. A luz no chão é o foco do Plano (focos=)."""
    a=np.arctan2(para[1]-pt[1],para[0]-pt[0]); an=np.degrees(np.abs(np.angle(np.exp(1j*(np.arctan2(YY-pt[1],XX-pt[0])-a))))); r=np.hypot(XX-pt[0],YY-pt[1]); L=np.hypot(para[0]-pt[0],para[1]-pt[1])
    for g,f in ((abre,.5),(abre*.55,.5)): m=(an<g)&(r<L)&(r>2); img[m]=img[m]+(C(cor)-img[m])*forca*f*np.where(r[m]<L*.6,1.,.6)[:,None]
    return img
def e_tremor(img,t,d,pt,info,px=2): k=int(t*12); f=1-t/max(d,.1); return np.roll(img,(int(round((acaso('a',k)*2-1)*px*f)),int(round((acaso('b',k)*2-1)*px*f))),(0,1))
def e_clarao(img,t,d,pt,info,cor='#FFF8E2',forca=1.): v=np.ceil(max(0,1-t/max(d,.05))*4)/4*forca; return img+(C(cor)-img)*v
def e_escuro(img,t,d,pt,info,r=70,cor='#0B0B12'): x,y=(pt[0],pt[1]) if pt else formato.escolhe((90,150),(240,126)); q=np.hypot(XX-x,(YY-y)*.8); o=img; c=C(cor); o[q>r]=o[q>r]*.45+c*.55; o[q>r*1.35]=o[q>r*1.35]*.4+c*.6; return o

EFEITOS.update(feixe=e_feixe,clarao=e_clarao,escuro=e_escuro,tremor=e_tremor)
