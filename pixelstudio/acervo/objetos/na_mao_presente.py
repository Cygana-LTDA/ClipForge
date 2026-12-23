"""Na mão: flores, caixa, brinquedo, cobertor e gato."""
import numpy as np
from math import sin
from math import pi
from gente_tela import RAMPA
from gente_corpo import _ry
from gente_objetos import _cor,bloco,bola,duas,mao
from gente_poses import SEGURA,dois,um
FICHAS=[
 {'id': 'mao_buque_girassois', 'nome': 'buquê de girassóis na mão', 'resumo': 'buquê de girassóis, na mão de um personagem', 'canal': 'livre', 'codigo': 'buque_girassois'},
 {'id': 'mao_buque_rosas', 'nome': 'buquê de rosas na mão', 'resumo': 'buquê de rosas, na mão de um personagem', 'canal': 'livre', 'codigo': 'buque_rosas'},
 {'id': 'mao_caixa', 'nome': 'caixa de papelão na mão', 'resumo': 'caixa de papelão, na mão de um personagem', 'canal': 'livre', 'codigo': 'caixa'},
 {'id': 'mao_caixa_anel', 'nome': 'caixinha de anel na mão', 'resumo': 'caixinha de anel, na mão de um personagem', 'canal': 'livre', 'codigo': 'caixa_anel'},
 {'id': 'mao_cobertor', 'nome': 'trouxa de cobertor na mão', 'resumo': 'trouxa de cobertor, na mão de um personagem', 'canal': 'livre', 'codigo': 'cobertor'},
 {'id': 'mao_dinossauro', 'nome': 'dinossauro de brinquedo na mão', 'resumo': 'dinossauro de brinquedo, na mão de um personagem', 'canal': 'livre', 'codigo': 'dinossauro'},
 {'id': 'mao_gato', 'nome': 'gato no colo', 'resumo': 'gato no colo, na mão de um personagem', 'canal': 'livre', 'codigo': 'gato'},
]

@mao('buque_rosas','buque_girassois')
def _buque_rosas(T,E,nome,H,s,ex,f,lado,t,P):
    g=nome=='buque_rosas'; n=1. if g else .72; p=np.array(f(0,0,0)); q=np.array(f(-1,15*n,3)); T.poli([p+[-1.6,5],p+[1.8,5],q+[8*n,1],q+[-8*n,1]],'creme' if g else 'papelao',.0,sombra=.14)
    pos=[(-6,0),(-2,-3),(3,-2.6),(6.4,.4),(-4,-5.6),(1,-7.2),(5,-6),(0,.6)] if g else [(-3.6,-1),(3.4,-1.6),(0,-5.4)]
    for x,y in pos[:2]: T.px([tuple(np.floor(q+np.array([x*1.2-2,y-2])))],RAMPA['verde'][3])
    bola(T,q+[0,-1],9.4*n,'verde',.12,4.6)
    for i,(x,y) in enumerate(pos):
        z=q+np.array([x,y])
        if g: bola(T,z,2.7,'coral',-.10+.03*x,sombra=.18); T.px([tuple(np.floor(z)),tuple(np.floor(z+[1,.6]))],RAMPA['coral'][1])
        else: bola(T,z,3.5,'amarelo',-.12,sombra=.2); bola(T,z,1.4,'brown',.0,sombra=0)
SEGURA.update(buque_rosas=(lambda:um('d',7,-19,15),'e'),buque_girassois=(lambda:um('d',7,-19,15),'e'))
@mao('caixa_anel')
def _caixa_anel(T,E,nome,H,s,ex,f,lado,t,P):
    ab=P.get('dois'); p0=H if not ab else (np.array(E.br['e'][2])+H)/2; bloco(T,E,p0+_ry((0,2.6,2),E.g),(6.5,4,6),'vinho',claro=.1); bloco(T,E,p0+_ry((0,6.8,-1.6),E.g),(6.5,5,1.6),'vinho',pitch=-18,claro=.02); q=np.floor(E.tela(p0+_ry((0,5.2,2.5),E.g))[0]); T.px([tuple(q),tuple(q+[0,-1])],_cor('#F2CB66')); T.px([tuple(q+[0,-2])],_cor('#FFFFFF'))
SEGURA.update(caixa_anel=(lambda:um('d',6,-15,17),'e'))
@mao('dinossauro')
def _dinossauro(T,E,nome,H,s,ex,f,lado,t,P):
    p=np.floor(np.array(f(0,4,2))); 
    for y,q in enumerate(['..NNN.','..NkNN','..NN..','NNNNn.','NNNNN.','.N.N..']):
        for x,ch in enumerate(q):
            if ch!='.': T.px([tuple(p+[(x-3)*ex,y-5])],{'N':RAMPA['dino'][3],'n':RAMPA['dino'][4],'k':RAMPA['shoe'][0]}[ch])
SEGURA.update(dinossauro=(lambda:um('d',8,-14,16),'e'))
@duas('caixa')
def _caixa(T,E,nome,M,m,kk,t,P):
    bloco(T,E,m(0,5.5,2),(24*kk,18*kk,17*kk),'papelao',det=lambda n,uv: (T.poli([uv(.42,0),uv(.58,0),uv(.58,1),uv(.42,1)],'creme',.06) if n=='cima' else T.poli([uv(.42,0),uv(.58,0),uv(.58,.3),uv(.42,.3)],'creme',.1) if n in('frente','tras') else None))
SEGURA.update(caixa=(lambda:dois(11.5,-27,17),''))
@duas('cobertor')
def _cobertor(T,E,nome,M,m,kk,t,P):
    c0=np.array(E.tela(m(0,5,1))[0]); lado=abs(E.teta-90)<30; rx=13.5 if lado else 15; b=sin(2*pi*t/.62)
    # o fio e a tomada balançam por baixo: é a pista de que não é um bebê
    q=np.array([c0[0]+4*E.esp,c0[1]+8]); s1=q+[1.5*b,12]; s2=q+[4.*sin(2*pi*(t/.62-.12)),26+1.5*abs(b)]; T.risca([q,q+[.6*b,6],s1,s2],RAMPA['shoe'][2],1 if T.E<1.3 else 2); T.poli([s2+[-1.8,-1],s2+[1.8,-1],s2+[1.8,3],s2+[-1.8,3]],'claro',-.1); T.risca([s2+[-1,3],s2+[-1,5]],RAMPA['metal'][4]); T.risca([s2+[1,3],s2+[1,5]],RAMPA['metal'][4])
    pts=[(-1,-.2),(-.86,-.72),(-.4,-.95),(.1,-.9),(.6,-1.02),(.95,-.55),(1.02,.1),(.8,.72),(.3,.9),(-.3,1.),(-.8,.78)]; pts=[tuple(c0+[x*rx*E.esp,y*9.5]) for x,y in pts]
    r=lambda x,y: tuple(c0+[x*rx*E.esp,y*9.5])
    mk,cx=T.poli(pts,'azul',.02,[[r(-.7,-.3),r(-.2,.1),r(.2,.7)],[r(.5,-.8),r(.3,-.1),r(.7,.4)],[r(-.6,.5),r(-.1,.8)]],anc=tuple(np.round(c0-[44,60])),sombra=.16)
    yy=np.arange(cx[0].start,cx[0].stop)[:,None]-int(round((c0[1]+34)*T.E)); xx=np.arange(cx[1].start,cx[1].stop)[None]-int(round((c0[0]+46)*T.E)); p=int(round(6*max(T.E,.8))); d1=mk&((xx+yy)%p==0); d2=mk&((xx-yy)%p==0); T.img[cx][d1]=T.img[cx][d1]*.45+_cor('#C2463C')*.55; T.img[cx][d2]=T.img[cx][d2]*.6+_cor('#E0D7B8')*.4
    T.poli([r(.55,-.98),r(.98,-.6),r(.9,-.25),r(.5,-.55)],'slate',-.1)
SEGURA.update(cobertor=(lambda:dict(dois(8,-22,17),me=(-8,-29,15),md=(9,-17,19)),''))
@duas('gato')
def _gato(T,E,nome,M,m,kk,t,P):
    from gente_gato import gato_no_colo; gato_no_colo(T,E,m,t,P)
SEGURA.update(gato=(lambda:dict(dois(6,-24,15),me=(-6,-28,14),md=(8,-19,15)),''))
