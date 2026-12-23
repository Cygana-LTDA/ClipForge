"""Na mão: comida, louça e bandeja."""
import numpy as np
from gente_tela import RAMPA
from gente_objetos import bloco,bola,duas,mao
from gente_poses import SEGURA,dois,um
FICHAS=[
 {'id': 'mao_assadeira', 'nome': 'assadeira de pão na mão', 'resumo': 'assadeira de pão, na mão de um personagem', 'canal': 'livre', 'codigo': 'assadeira'},
 {'id': 'mao_bandeja', 'nome': 'bandeja de metal na mão', 'resumo': 'bandeja de metal, na mão de um personagem', 'canal': 'livre', 'codigo': 'bandeja'},
 {'id': 'mao_bolacha', 'nome': 'bolacha na mão', 'resumo': 'bolacha, na mão de um personagem', 'canal': 'livre', 'codigo': 'bolacha'},
 {'id': 'mao_caneca', 'nome': 'caneca na mão', 'resumo': 'caneca, na mão de um personagem', 'canal': 'livre', 'codigo': 'caneca'},
 {'id': 'mao_guardanapo', 'nome': 'guardanapo na mão', 'resumo': 'guardanapo, na mão de um personagem', 'canal': 'livre', 'codigo': 'guardanapo'},
 {'id': 'mao_pao', 'nome': 'pão na mão', 'resumo': 'pão, na mão de um personagem', 'canal': 'livre', 'codigo': 'pao'},
 {'id': 'mao_pao_queijo', 'nome': 'pão de queijo na mão', 'resumo': 'pão de queijo, na mão de um personagem', 'canal': 'livre', 'codigo': 'pao_queijo'},
 {'id': 'mao_rolo_massa', 'nome': 'rolo de massa na mão', 'resumo': 'rolo de massa, na mão de um personagem', 'canal': 'livre', 'codigo': 'rolo_massa'},
]

@mao('rolo_massa')
def _rolo_massa(T,E,nome,H,s,ex,f,lado,t,P):
    a,b=np.array(f(0,-3,1.5)),np.array(f(0,20,-9)); d=(b-a)/max(np.linalg.norm(b-a),1e-6); T.tubo([a,b+d*4],[(0,1.3),(1,1.3)],'terra',.05); T.tubo([a+d*7,b],[(0,3.),(1,3.)],'papelao',-.04,reto=(True,True),sombra=.14)
SEGURA.update(rolo_massa=(lambda:um('d',15,-14,8,polo=(.8,-1,0)),'e'))
@mao('pao','pao_queijo','bolacha')
def _pao(T,E,nome,H,s,ex,f,lado,t,P):
    p=np.array(f(0,8.4 if P.get('na_boca') else 4,2)); r,rx,ry={'pao':('papelao',4.8,3.4),'pao_queijo':('ambar',3.4,3.1),'bolacha':('terra',3.2,3.2)}[nome]; bola(T,p,rx,r,-.12 if nome!='bolacha' else -.05,ry)
    if nome=='pao': T.risca([p+[-2,-1.4],p+[0,.4]],RAMPA['creme'][3]); T.risca([p+[.4,-1.8],p+[2.2,0]],RAMPA['creme'][3])
    if nome=='bolacha': T.px([tuple(np.floor(p+q)) for q in([-1.4,-1],[1,-1.2],[0,1.1])],RAMPA['terra'][0])
    if nome=='pao_queijo': T.px([tuple(np.floor(p+q)) for q in([-1.2,-1.4],[.6,.4])],RAMPA['creme'][3])
    if P.get('mordido'):  # a mordida é um recorte de volta para o rosto/roupa: escurece em meia-lua
        T.risca([p+[-2.2*ex,-2.6],p+[-.8*ex,-1.6],p+[.6*ex,-2.8]],RAMPA[r][1]); T.px([tuple(np.floor(p+[-.8*ex,-2.4]))],RAMPA[r][4])
SEGURA.update(pao=(lambda:um('d',8,-14,16),'e'),pao_queijo=(lambda:um('d',8,-14,16),'e'),bolacha=(lambda:um('d',8,-14,16),'e'))
@mao('caneca')
def _caneca(T,E,nome,H,s,ex,f,lado,t,P):
    p=np.array(f(0,2.6,2.6)); T.poli([p+[-3,-3.4],p+[3,-3.4],p+[2.7,3.4],p+[-2.7,3.4]],'white',-.1,sombra=.12); T.risca([p+[-2.4,-3.2],p+[2.4,-3.2]],RAMPA['brown'][1])
SEGURA.update(caneca=(lambda:um('d',10,-18,15),'e'))
@mao('guardanapo')
def _guardanapo(T,E,nome,H,s,ex,f,lado,t,P):
    p=np.array(f(0,2,1.5)); T.poli([p+[-3.4,-3],p+[2.6,-3.6],p+[3.6,2],p+[1,4.4],p+[-3,3]],'white',-.16,[[p+[-1,-2],p+[.6,2.4]]],sombra=.1)
SEGURA.update(guardanapo=(lambda:um('d',12,-19,15),'e'))
@duas('bandeja','assadeira')
def _bandeja(T,E,nome,M,m,kk,t,P):
    w,d=(24,17) if nome=='bandeja' else (30,21); bloco(T,E,m(0,1,3),(w,2.,d),'metal')
    itens=P.get('itens') or ('pao' if nome=='assadeira' else None)
    if itens=='pao':
        for f in(-6,0,6):
            for l in(-10.5,-3.5,3.5,10.5): bola(T,E.tela(m(l,3.6,3+f))[0],3.1,'papelao',-.14,2.2,sombra=.2)
    elif itens=='shiva':
        for l in(-8,-1.5,4): bola(T,E.tela(m(l,3.4,3))[0],2.7,'terra',-.08,1.8,sombra=.2)
        q=np.floor(E.tela(m(9,3.,3))[0]); 
        for y,s in enumerate(['..NN.','..NkN','..N..','NNNN.','N.N..']):
            for x,ch in enumerate(s):
                if ch!='.': T.px([tuple(q+[(x-2)*E.esp,y-4])],{'N':RAMPA['dino'][3],'k':RAMPA['shoe'][0]}[ch])
SEGURA.update(bandeja=(lambda:dois(9,-22,18),''),assadeira=(lambda:dois(12,-23,18),''))
