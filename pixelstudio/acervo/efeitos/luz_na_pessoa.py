"""Luz que vale para uma pessoa só; importar já registra: from acervo.efeitos import luz_na_pessoa.
Efeito('luz_de_lado', quem='pixel', de=(1, 0)): abajur, janela ou fogo de um lado. Efeito('contraluz', quem='pixel'): a silhueta riscada de luz.
quem= é o nome do ator (sem ele, vale para todos). Para a cor da luz no corpo inteiro use luz= no Ator ou no Close."""
import numpy as np
from motor import H,W
from efeitos import C,EFEITOS,XX,YY
FICHAS=[
 {'id': 'luz_de_lado', 'resumo': 'claro e sombra numa pessoa só, vindos de um lado', 'canal': 'livre', 'exemplo': {'kw': {'de': [1, -0.3], 'borda': '#F8CF72'}}},
 {'id': 'contraluz', 'resumo': 'a silhueta de uma pessoa riscada de luz', 'canal': 'livre'},
]
def _mascara(quem,info):
    """Os pixels da pessoa que estão à vista. No corpo, o que um móvel cobre fica de fora."""
    R=np.zeros((H,W),bool)
    for a in info['atores']:
        if quem is not None and quem!=a['nome'] and quem!=a.get('quem'): continue
        if a.get('close'): x0,y0,m=a['tela']; z=None
        else: X,Y,z=info['cam'].ve(a['p']); m=a['m']; x0,y0=int(round(X-a['ancora'][0])),int(round(Y-a['ancora'][1])); z+=a.get('dz',0.)
        h,w=m.shape; l0,l1,c0,c1=max(y0,0),min(y0+h,H),max(x0,0),min(x0+w,W)
        if l0>=l1 or c0>=c1: continue
        k=m[l0-y0:l1-y0,c0-x0:c1-x0]
        if z is not None and info.get('prof') is not None: k=k&(np.abs(info['prof'][l0:l1,c0:c1]-z)<.02)
        R[l0:l1,c0:c1]|=k
    return R
def _desloca(m,dl,dc): r=np.zeros_like(m); r[max(dl,0):H+min(dl,0),max(dc,0):W+min(dc,0)]=m[max(-dl,0):H+min(-dl,0),max(-dc,0):W+min(-dc,0)]; return r
def e_luz_de_lado(img,t,d,pt,info,quem=None,de=(1.,0.),claro=(1.,1.,1.),escuro=(.50,.43,.64),corte=.1,borda=None,larg=2,forca=.7):
    """de = direção PARA a luz, em pixels da tela (x, y); claro e escuro multiplicam a cor de cada lado; corte = onde passa a divisa (-1 a 1); borda = cor do fio de luz, com larg pixels."""
    m=_mascara(quem,info)
    if not m.any(): return img
    l,c=np.where(m); cx,cy=(c.min()+c.max())/2,l.min()+min(l.max()-l.min(),110)*.42; R=max(12.,(c.max()-c.min())/2); n=max(np.hypot(*de),1e-6); dx,dy=de[0]/n,de[1]/n
    u=((XX-cx)*dx+(YY-cy)*dy)/R+.10*np.sin(YY*.21)+.05*np.sin(YY*.53+1); E,K=np.array(escuro,float),np.array(claro,float); mul=np.where((u>corte+.38)[...,None],K,np.where((u>corte-.22)[...,None],E+(K-E)*.5,E)); img[m]=np.clip(img[m]*mul[m],0,1)
    if borda is not None:
        b=np.zeros_like(m)
        for k in range(1,int(larg)+1): b|=m&~_desloca(m,int(round(-dy*k)),int(round(-dx*k)))
        img[b]=img[b]+(C(borda)-img[b])*forca
    return img
def e_contraluz(img,t,d,pt,info,quem=None,cor='#F8CF72',larg=1,forca=.8):
    """A borda da pessoa acesa, menos embaixo: a luz está atrás dela."""
    m=_mascara(quem,info); g=int(larg); e=m&~(_desloca(m,0,g)&_desloca(m,0,-g)&_desloca(m,g,0)); img[e]=img[e]+(C(cor)-img[e])*forca; return img
EFEITOS.update(luz_de_lado=e_luz_de_lado,contraluz=e_contraluz)
