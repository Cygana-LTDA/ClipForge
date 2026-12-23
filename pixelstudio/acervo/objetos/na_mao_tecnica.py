"""Na mão: aparelhos e ferramentas."""
import numpy as np
from math import sin
from math import cos
from math import pi
from gente_tela import RAMPA
from gente_corpo import _ry
from gente_objetos import _cor,bloco,bola,duas,mao
from gente_poses import SEGURA,dois,um
FICHAS=[
 {'id': 'mao_cabo', 'nome': 'rolo de cabo na mão', 'resumo': 'rolo de cabo, na mão de um personagem', 'canal': 'livre', 'codigo': 'cabo'},
 {'id': 'mao_celular', 'nome': 'celular na mão', 'resumo': 'celular, na mão de um personagem', 'canal': 'livre', 'codigo': 'celular'},
 {'id': 'mao_chave_fenda', 'nome': 'chave de fenda na mão', 'resumo': 'chave de fenda, na mão de um personagem', 'canal': 'livre', 'codigo': 'chave_fenda'},
 {'id': 'mao_chave_inglesa', 'nome': 'chave inglesa na mão', 'resumo': 'chave inglesa, na mão de um personagem', 'canal': 'livre', 'codigo': 'chave_inglesa'},
 {'id': 'mao_computador', 'nome': 'computador de mesa na mão', 'resumo': 'computador de mesa, na mão de um personagem', 'canal': 'livre', 'codigo': 'computador'},
 {'id': 'mao_escada', 'nome': 'escada no ombro', 'resumo': 'escada no ombro, na mão de um personagem', 'canal': 'livre', 'codigo': 'escada'},
 {'id': 'mao_fone', 'nome': 'fone de atendimento na mão', 'resumo': 'fone de atendimento, na mão de um personagem', 'canal': 'livre', 'codigo': 'fone'},
 {'id': 'mao_lanterna', 'nome': 'lanterna na mão', 'resumo': 'lanterna, na mão de um personagem', 'canal': 'livre', 'codigo': 'lanterna'},
 {'id': 'mao_leitor', 'nome': 'leitor de código na mão', 'resumo': 'leitor de código, na mão de um personagem', 'canal': 'livre', 'codigo': 'leitor'},
 {'id': 'mao_maleta', 'nome': 'maleta de ferramentas na mão', 'resumo': 'maleta de ferramentas, na mão de um personagem', 'canal': 'livre', 'codigo': 'maleta'},
 {'id': 'mao_medidor', 'nome': 'medidor na mão', 'resumo': 'medidor, na mão de um personagem', 'canal': 'livre', 'codigo': 'medidor'},
 {'id': 'mao_pinca', 'nome': 'pinça na mão', 'resumo': 'pinça, na mão de um personagem', 'canal': 'livre', 'codigo': 'pinca'},
 {'id': 'mao_tablet', 'nome': 'tablet na mão', 'resumo': 'tablet, na mão de um personagem', 'canal': 'livre', 'codigo': 'tablet'},
 {'id': 'mao_trena', 'nome': 'trena na mão', 'resumo': 'trena, na mão de um personagem', 'canal': 'livre', 'codigo': 'trena'},
]

@mao('celular','celular_ouvido')
def _celular(T,E,nome,H,s,ex,f,lado,t,P):
    if nome=='celular_ouvido': bloco(T,E,H+_ry((-s*1.2,4.6,.6),E.g),(1.6,9.5,4.8),'slate',pitch=8,roll=-s*10)
    else: bloco(T,E,H+_ry((0,4.5,1.5),E.g),(5.4,9.4,1.3),'grey',pitch=-24,det=lambda n,uv:(T.poli([uv(.14,.1),uv(.86,.1),uv(.86,.88),uv(.14,.88)],'azulclaro',-.2) if n=='tras' else T.px([tuple(np.floor(uv(.3,.2)))],RAMPA['shoe'][0]) if n=='frente' else None))
SEGURA.update(celular=(lambda:um('d',9,-13,16),'e'))
@mao('tablet')
def _tablet(T,E,nome,H,s,ex,f,lado,t,P):
    bloco(T,E,H+_ry((-s*5,4,1),E.g),(17,12,1.4),'metal',pitch=-24,det=lambda n,uv:(T.poli([uv(.1,.12),uv(.9,.12),uv(.9,.88),uv(.1,.88)],'azulclaro',-.15) if n=='tras' else None))
SEGURA.update(tablet=(lambda:um('d',7,-17,17),'e'))
@mao('leitor')
def _leitor(T,E,nome,H,s,ex,f,lado,t,P):
    bloco(T,E,H+_ry((0,6.2,2.2),E.g),(7,7.5,8),'amarelo',pitch=-10,det=lambda n,uv:(T.poli([uv(.14,.2),uv(.86,.2),uv(.86,.8),uv(.14,.8)],'shoe',.0),T.risca([uv(.25,.5),uv(.8,.5)],_cor('#E0483A'))) if n=='frente' else T.poli([uv(.2,.2),uv(.8,.2),uv(.8,.7),uv(.2,.7)],'azulclaro',-.15) if n=='tras' else None); T.tubo([f(0,3,0),f(0,-3.4,-1.4)],[(0,2.),(1,2.2)],'amarelo',.12)
SEGURA.update(leitor=(lambda:um('d',12,-14,20),'e'))
@mao('medidor')
def _medidor(T,E,nome,H,s,ex,f,lado,t,P):
    bloco(T,E,H+_ry((0,4,2),E.g),(7.5,11,3),'ambar',pitch=-24,det=lambda n,uv:(T.poli([uv(.18,.12),uv(.82,.12),uv(.82,.55),uv(.18,.55)],'verde',-.25) if n in('frente','tras') else None)); T.risca([f(2.4,9,2),f(2.4,16,1)],RAMPA['metal'][3])
SEGURA.update(medidor=(lambda:um('d',6,-17,17),'e'))
@mao('maleta')
def _maleta(T,E,nome,H,s,ex,f,lado,t,P):
    w=12 if E.k>.7 else 9; bloco(T,E,H+_ry((0,-11.5,0),E.g),(9,14,25),'azul',det=lambda n,uv:(T.risca([uv(0,.32),uv(1,.32)],RAMPA['azul'][0],novo=False),T.px([tuple(np.floor(uv(.25,.34))),tuple(np.floor(uv(.72,.34)))],RAMPA['creme'][3])) if n!='cima' else None); T.risca([f(0,-4.4,-5),f(0,-1.2,-3.4),f(0,-1.2,3.4),f(0,-4.4,5)],RAMPA['shoe'][3])
SEGURA.update(maleta=(lambda:um('d',18.5,-37.5,2),'e'))
@mao('lanterna')
def _lanterna(T,E,nome,H,s,ex,f,lado,t,P):
    a,b=f(0,1,-4),f(0,1.4,8); T.tubo([a,b],[(0,1.9),(1,1.9)],'shoe',.0,sombra=.1); T.tubo([b,f(0,1.6,11)],[(0,2.6),(1,3.2)],'metal',.05); q=f(0,1.6,11.6); T.risca([(q[0]-.5,q[1]-2),(q[0]-.5,q[1]+2)],_cor('#F8E9A8')) 
SEGURA.update(lanterna=(lambda:um('d',14,-22,17),'e'))
@mao('chave_fenda')
def _chave_fenda(T,E,nome,H,s,ex,f,lado,t,P):
    up=f(0,17,1); p=np.array(f(0,3,0)); T.risca([p,up],_cor('#C9C4B0'),2 if T.E<1.3 else 3); T.tubo([f(0,-3,0),f(0,6,.4)],[(0,1.7),(1,1.8)],'red',-.1)
SEGURA.update(chave_fenda=(lambda:um('d',16,-13,12,polo=(.8,-1,-.2)),'e'))
@mao('chave_inglesa')
def _chave_inglesa(T,E,nome,H,s,ex,f,lado,t,P):
    a,b=np.array(f(0,-3,0)),np.array(f(0,13,2)); T.tubo([a,b],[(0,1.3),(1,1.3)],'metal',-.08,sombra=.1); bola(T,b+[0,-1.5],3.2,'metal',-.05); T.px([tuple(np.floor(b+[0,-4])),tuple(np.floor(b+[0,-3])),tuple(np.floor(b+[0,-2]))],RAMPA['metal'][0])
SEGURA.update(chave_inglesa=(lambda:um('d',16,-13,12,polo=(.8,-1,-.2)),'e'))
@mao('pinca')
def _pinca(T,E,nome,H,s,ex,f,lado,t,P):
    a=np.array(f(0,2,0)); b=np.array(f(0,-6,8)); T.risca([a+[-1,0],b],RAMPA['metal'][4]); T.risca([a+[1,0],b],RAMPA['metal'][2])
SEGURA.update(pinca=(lambda:um('d',11,-15,16),'e'))
@mao('cabo')
def _cabo(T,E,nome,H,s,ex,f,lado,t,P):
    p=np.array(f(0,-4,1))
    for r in(6,4.4): T.risca([(p[0]+r*cos(a)*.8,p[1]+r*sin(a)) for a in np.linspace(0,2*pi,22)],RAMPA['red'][3 if r>5 else 2])
    T.risca([(p[0]+5.2*cos(a)*.8,p[1]+5.2*sin(a)) for a in np.linspace(0,2*pi,22)],RAMPA['creme'][3])
SEGURA.update(cabo=(lambda:um('d',12,-17,16),'e'))
@mao('trena')
def _trena(T,E,nome,H,s,ex,f,lado,t,P):
    p=np.array(f(0,2.5,2)); T.poli([p+[-3,-3],p+[3,-3],p+[3,3],p+[-3,3]],'ambar',-.1,sombra=.12); T.risca([p+[-3*ex,2],p+[-13*ex,2]],RAMPA['amarelo'][3]); T.px([tuple(np.floor(p))],RAMPA['shoe'][1])
SEGURA.update(trena=(lambda:um('d',10,-18,16),'e'))
@mao('fone')
def _fone(T,E,nome,H,s,ex,f,lado,t,P):
    p=np.array(f(0,1,1)); T.risca([p+[-5,6],p+[-5,1],p+[-2,-3],p+[2,-3],p+[5,1],p+[5,6]],RAMPA['white'][3],2 if T.E>1.3 else 1); bola(T,p+[-5,6],2.2,'red',-.1); bola(T,p+[5,6],2.2,'red',.1)
SEGURA.update(fone=(lambda:um('d',12,-17,16),'e'))
@duas('computador')
def _computador(T,E,nome,M,m,kk,t,P):
    def d(n,uv):
        if n=='frente' or n=='tras': T.risca([uv(.08,.3),uv(.5,.3)],RAMPA['metal'][3]); T.risca([uv(.08,.5),uv(.5,.5)],RAMPA['shoe'][3]); T.px([tuple(np.floor(uv(.85,.5)))],_cor('#7BD67A'))
        if n in('esq','dir'):
            for v in(.35,.5,.65): T.risca([uv(.25,v),uv(.75,v)],RAMPA['shoe'][0],novo=False)
    bloco(T,E,m(0,5,2),(27,13,21),'slate',det=d)
SEGURA.update(computador=(lambda:dois(10.5,-23,16),''))
SEGURA['escada']=(lambda:um('d',14.2,-4,17,polo=(.5,-1,.3)),'e')      # o desenho dela é gente_objetos.escada_ombro
