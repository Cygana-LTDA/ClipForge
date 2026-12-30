"""Fim de tarde na loja e o fio enrolado do telefone. Importar já registra: from acervo.efeitos import luz_dourada.
    Efeito('luz_dourada', p=(x, y, z), raio=165)      dourado em volta de p e marrom nas bordas, em degraus; as pessoas não escurecem
    Efeito('fio_do_fone', quem='relojoeiro', base=(x, y, z))      o fio, da mão de quem fala até o aparelho; o padrão é o balcão de 'relojoaria'"""
import numpy as np
from efeitos import EFEITOS
from acervo.efeitos.luz_na_pessoa import _mascara
FICHAS=[
 {'id': 'luz_dourada', 'resumo': 'luz dourada de fim de dia em volta de um ponto', 'canal': 'livre', 'exemplo': {'lugar': 'relojoaria'}},
 {'id': 'fio_do_fone', 'nome': 'fio do telefone', 'resumo': 'fio enrolado de telefone, da mão até o aparelho', 'canal': 'livre', 'exemplo': {'kw': {'quem': 'florista', 'base': [0.8, 0.4, 3.2]}}},
]

def _molas(img,pts,cor=(.07,.05,.07),luz=(.33,.26,.28)):
    """Fio enrolado: voltas de 3 pixels ao longo do caminho."""
    p=np.array(pts,float); s=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(p,axis=0).T))]); n=max(int(s[-1]*2),2); u=np.linspace(0,s[-1],n); x,y=np.interp(u,s,p[:,0]),np.interp(u,s,p[:,1])
    for i in range(n):
        k=int(u[i])%4; a,b=int(x[i])+(0,1,1,0)[k],int(y[i])+(0,0,1,1)[k]
        for d in (0,1):
            if 0<=b<img.shape[0] and 0<=a+d<img.shape[1]: img[b,a+d]=luz if k==1 and not d else cor
    return img
def e_fio_do_fone(img,t,d,pt,info,quem='relojoeiro',base=(-.10,.83,2.08)):
    """O fio, da mão de quem fala até o aparelho."""
    for q in info['atores']:
        if quem not in (q['nome'],q.get('quem')) or q.get('close') or not q.get('maos'): continue
        X,Y,z=info['cam'].ve(q['p']); x0,y0=int(round(X-q['ancora'][0])),int(round(Y-q['ancora'][1])); m=[v for v in q['maos'].values() if v is not None]; a=min(m,key=lambda v:v[1]); e=info['cam'].f/z/63.; A=np.array([x0+a[0],y0+a[1]+5*e]); B=np.array(info['cam'].ve(base)[:2]); L=np.linalg.norm(B-A); u=np.linspace(0,1,24)[:,None]; P=A+(B-A)*u+np.array([0,1.])*4*u*(1-u)*(10+L*.16)+np.array([-1.,0])*4*u*(1-u)*5; img=_molas(img,P)
    return img
def e_luz_dourada(img,t,d,pt,info,p=(.25,1.6,2.9),raio=165,v=1.):
    """A loja no fim do dia: dourado no meio e marrom nas bordas, em degraus. As pessoas não escurecem."""
    x,y,_=info['cam'].ve(p); yy,xx=np.mgrid[0:img.shape[0],0:img.shape[1]]; q=np.clip(np.hypot(xx-x,(yy-y)*.72)/raio,0,1.4); u=np.round(np.clip(q-.35,0,1)*7)/7; f=np.array([1.08,1.02,.90])+(np.array([.62,.46,.44])-np.array([1.08,1.02,.90]))*(u*~_mascara(None,info))[...,None]; return np.clip(img*(1+(f-1)*v),0,1)
EFEITOS.update(luz_dourada=e_luz_dourada,fio_do_fone=e_fio_do_fone)
