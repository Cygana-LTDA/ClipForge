"""De boia: vestir, andar, ficar em pé e abraçar o pato. Importar já registra as ações e a boia: from acervo.acoes import boia.
Quem termina de vestir continua de boia nas ações seguintes com Ator(..., boia=True); boia=False a tira."""
import numpy as np
from math import sin,cos,pi,radians
from gente_poses import _anda,_vivo,acao,alto,chaves,onda,sua,volta
from acervo.acoes.parado import em_pe
from acervo.objetos.vestir import NA_CINTURA,TAM_BOIA
FICHAS=[
 {'id':'vestir_boia','nome':'vestir a boia','resumo':'ergue a boia, passa pela cabeça e solta na cintura','canal':'livre'},
 {'id':'andar_boia','nome':'andar de boia','resumo':'anda com a boia na cintura e as mãos nela','canal':'livre'},
 {'id':'parado_boia','nome':'parado de boia','resumo':'em pé, de boia, com as mãos nela','canal':'livre'},
 {'id':'abracar_pato','nome':'abraçar o pato','resumo':'de boia, agarra o pescoço do pato e encolhe','canal':'livre'},
]
def boia_nas_maos(c,b,qy,q=(0,0,0),pega=.0):
    """As mãos nas laterais da boia, por fora: mundo. pega = graus que elas andam para a frente do aro."""
    l,y,f,tam,sobe,_=b; R=25.*tam+2.6; a=radians(pega); z=R*sin(a); w=R*cos(a); k=radians(sobe); return dict(we=1.,wd=1.,Me=(q[0]+l-w,qy+q[1]+y+z*sin(k)+1.5,q[2]+f+z*cos(k)),Md=(q[0]+l+w,qy+q[1]+y+z*sin(k)+1.5,q[2]+f+z*cos(k)),ce=(-1,-.55,-.5),cd=(1,-.55,-.5),he='segura',hd='segura',fe=2,fd=2,boia=b)
@acao('vestir_boia',1.5,False,nota='segura a boia à frente, ergue, passa pela cabeça e solta na cintura; termina com ela vestida. ini_tam=1: começa do tamanho da do olho; vem_de=-.4: começa curvado, a 0,4 m à esquerda, puxando a boia de quem está ao lado')
def vestir_boia(t,c,x):
    H=alto(c); T0=float(x.get('ini_tam',.9)); P=em_pe(0,c,x); de=63.*float(x.get('vem_de') or 0.); pega=[(0,dict(b=(0.,6.,20.,T0,14.),inc=8.,q=(0,-1.5,-2.),cab=(0,-1))),(.22,dict(b=(0.,3.,20.,T0,10.),inc=11.,q=(0,-4.,-3.)))]
    if de: l=float(np.sign(de))*11.; pega=[(0,dict(b=(l,-14.,19.,1.,10.),inc=34.,q=(0,-13.,-8.),cab=(0,-2))),(.17,dict(b=(l,-16.,19.,1.,8.),inc=37.,q=(0,-15.,-9.))),(.34,dict(b=(l*.4,14.,24.,TAM_BOIA,34.),inc=6.,q=(0,-3.,-3.)),lambda u:u*u)]      # curvado, com a boia na altura do olho
    K=chaves(t,[*pega,(.55,dict(b=(0.,46.,17.,TAM_BOIA,58.),inc=-4.,q=(0,0,0),cab=(0,1)),volta),(.74,dict(b=(0.,51.,3.,TAM_BOIA,6.),inc=0.,cab=(0,0))),(1.08,dict(b=(0.,NA_CINTURA-1.5,1.,TAM_BOIA,0.),q=(0,-1.8,0)),lambda u:u*u),(1.25,dict(b=(0.,NA_CINTURA+1.,1.,TAM_BOIA,0.),q=(0,0,0))),(1.5,dict(b=(0.,NA_CINTURA,1.,TAM_BOIA,0.),inc=0.))]); b=(*K.pop('b'),0.); P.update(K)      # vem_de: ele puxa a boia de quem estava ao lado: começa curvado, a `vem_de` metros do lugar, e volta em dois passos
    if de:
        u,a,d_=sua((t-.20)/.40),sua((t-.14)/.24),sua((t-.38)/.26); P['q']=(P['q'][0]+de*(1-u),*P['q'][1:]); f=lambda k:4.5*sin(pi*k)
        for n,k in ((('pe',a),('pd',d_)) if de>0 else (('pd',a),('pe',d_))): P.setdefault(n,(-7.2,0,0) if n=='pe' else (6.6,0,-1.)); P[n]=(P[n][0]+de*(1-k),P[n][1]+f(k),P[n][2])
    P.update(boia_nas_maos(c,b,H,P['q'],8 if t<.6 else 0)); return P
@acao('andar_boia',10/12,True,passo=.94,nota='vai embora com a boia na cintura, as mãos nela; o pato balança um desenho atrás')
def andar_boia(t,c,x):
    T_=10/12; P=_anda(t,c,x,T_,63*.94*c.get('alt',1.),1.15,.2); a=onda(t-.10,T_/2); b=(0.,NA_CINTURA+1.1*a,1.,TAM_BOIA,3*onda(t-.1,T_),4*onda(t-.06,T_)); q=P['q']; P['inc']=1.; P['cur']=0.; P.update(boia_nas_maos(c,b,alto(c),q)); return P
@acao('parado_boia',3.2,True,nota='em pé, de boia, com as mãos nela')
def parado_boia(t,c,x): P=em_pe(t,c,x); P.update(boia_nas_maos(c,(0.,NA_CINTURA+.6*onda(t,3.2),1.,TAM_BOIA,0.,0.),alto(c),P['q'])); return P
@acao('abracar_pato',.8,False,nota='de boia, agarra o pescoço do pato e encolhe; segura no fim')
def abracar_pato(t,c,x):
    P=em_pe(0,c,x); u=sua(t/.45); H=alto(c); b=(0.,NA_CINTURA+5*u,1.-2*u,TAM_BOIA,8*u,0.); f=25*TAM_BOIA-1.; y=H+NA_CINTURA+5*u+9; g=boia_nas_maos(c,b,H,(0,0,0)); A,B=np.array(g['Me']),np.array(g['Md']); P.update(g); P['Me']=tuple(A+(np.array([4.5,y-1.5,f+4.])-A)*u); P['Md']=tuple(B+(np.array([-3.5,y-5.,f+4.5])-B)*u); P.update(ce=(-1,-.4,-.2),cd=(1,-.4,-.2),pato_na_frente=u>.3,inc=9*u,cur=6*u,cab=(0,-round(u)),omb=(2*u,2*u),he='segura',hd='segura'); return _vivo(t,P,.5) if t>.6 else P
