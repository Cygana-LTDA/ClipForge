"""Na mão: papéis, pastas, notebook e placa."""
import numpy as np
from gente_tela import RAMPA
from gente_corpo import _ry
from gente_objetos import _papel,bloco,duas,mao
from gente_poses import SEGURA,dois,um
CORES_PASTA=('red','ambar','azul')
FICHAS=[
 {'id': 'mao_caneta', 'nome': 'caneta na mão', 'resumo': 'caneta, na mão de um personagem', 'canal': 'livre', 'codigo': 'caneta'},
 {'id': 'mao_cartao', 'nome': 'cartão na mão', 'resumo': 'cartão, na mão de um personagem', 'canal': 'livre', 'codigo': 'cartao'},
 {'id': 'mao_convite', 'nome': 'convite na mão', 'resumo': 'convite, na mão de um personagem', 'canal': 'livre', 'codigo': 'convite'},
 {'id': 'mao_folha', 'nome': 'folha de papel na mão', 'resumo': 'folha de papel, na mão de um personagem', 'canal': 'livre', 'codigo': 'folha'},
 {'id': 'mao_notebook', 'nome': 'notebook na mão', 'resumo': 'notebook, na mão de um personagem', 'canal': 'livre', 'codigo': 'notebook'},
 {'id': 'mao_pastas', 'nome': 'pastas na mão', 'resumo': 'pastas, na mão de um personagem', 'canal': 'livre', 'codigo': 'pastas'},
 {'id': 'mao_pilha', 'nome': 'pilha de caixas na mão', 'resumo': 'pilha de caixas, na mão de um personagem', 'canal': 'livre', 'codigo': 'pilha'},
 {'id': 'mao_placa', 'nome': 'placa com aviso na mão', 'resumo': 'placa com aviso, na mão de um personagem', 'canal': 'livre', 'codigo': 'placa'},
 {'id': 'mao_prancheta', 'nome': 'prancheta na mão', 'resumo': 'prancheta, na mão de um personagem', 'canal': 'livre', 'codigo': 'prancheta'},
]

@mao('prancheta')
def _prancheta(T,E,nome,H,s,ex,f,lado,t,P):
    bloco(T,E,H+_ry((-s*6,3,1),E.g),(14,19,1.2),'terra',pitch=-24,det=lambda n,uv:(T.poli([uv(.1,.12),uv(.9,.12),uv(.9,.94),uv(.1,.94)],'creme',-.18),_papel(T,(.35,.5,.65,.8))(n,uv),T.poli([uv(.35,.02),uv(.65,.02),uv(.65,.14),uv(.35,.14)],'metal',-.1)) if n=='tras' or (n=='frente' and E.teta>90) else None)
SEGURA.update(prancheta=(lambda:um('d',7,-20,16),'e'))
@mao('folha','lista','orcamento')
def _folha(T,E,nome,H,s,ex,f,lado,t,P):
    bloco(T,E,H+_ry((-s*4,5,1),E.g),(12.5,16.5,.8),'creme',pitch=-20,det=_papel(T),claro=.12)
SEGURA.update(folha=(lambda:um('d',10,-17,18),'e'))
@mao('cartao','convite')
def _cartao(T,E,nome,H,s,ex,f,lado,t,P):
    w,h=(11,7.5) if nome=='cartao' else (10,13); bloco(T,E,H+_ry((-s*3,4,1),E.g),(w,h,.8),'creme',pitch=-15,det=lambda n,uv:(T.poli([uv(.38,.3),uv(.5,.42),uv(.62,.3),uv(.66,.5),uv(.5,.75),uv(.34,.5)],'coral',-.1) if n in('frente','tras') else None),claro=.14)
SEGURA.update(cartao=(lambda:um('d',7,-13,16),'e'),convite=(lambda:um('d',7,-13,16),'e'))
@mao('pastas','notebook')
def _pastas(T,E,nome,H,s,ex,f,lado,t,P):
    if nome=='notebook': bloco(T,E,H+_ry((s*1.0,2,-1),E.g),(2,15,21),'grey',claro=.1,det=lambda n,uv: T.px([tuple(np.floor(uv(.5,.5)))],RAMPA['red'][3]) if n==('dir' if s>0 else 'esq') else None)
    else:
        for i,r in enumerate(CORES_PASTA): bloco(T,E,H+_ry((s*(-3.2+2.2*i),3+i*.7,-2-i),E.g),(2.,16,22),r,det=lambda n,uv:(T.poli([uv(.25,.25),uv(.75,.25),uv(.75,.5),uv(.25,.5)],'creme',-.1) if n in('dir','esq') else None),sombra=.12)
SEGURA.update(pastas=(lambda:um('d',13.5,-27,10,polo=(.9,-.4,-.9)),'e'),notebook=(lambda:um('d',12.5,-27,11,polo=(.9,-.4,-.9)),'e'))
@mao('caneta')
def _caneta(T,E,nome,H,s,ex,f,lado,t,P):
    T.risca([f(0,6,-1),f(0,-3,4)],RAMPA['red'][3],1 if T.E<1.3 else 2)
SEGURA.update(caneta=(lambda:um('d',12,-17,16),'e'))
@duas('pilha')
def _pilha(T,E,nome,M,m,kk,t,P):
    for i,r in enumerate(CORES_PASTA): bloco(T,E,m(0,1.5+3.2*i,2),(22,3,17),r,yaw=(i-1)*2)
SEGURA.update(pilha=(lambda:dois(8,-24,17),''))
@duas('placa')
def _placa(T,E,nome,M,m,kk,t,P):
    bloco(T,E,m(0,5,2),(27,15,1.6),'creme',det=lambda n,uv: (T.risca([uv(.04,.08),uv(.96,.08),uv(.96,.92),uv(.04,.92),uv(.04,.08)],RAMPA['red'][3],novo=False),T.risca([uv(.2,.4),uv(.8,.4)],RAMPA['shoe'][2],novo=False),T.risca([uv(.3,.62),uv(.7,.62)],RAMPA['shoe'][2],novo=False)) if n in('frente','tras') else None)
SEGURA.update(placa=(lambda:dois(9,-18,17),''))
