"""O consultório de computador: carrinho de peças, bandeja de metal com três bolachas e o cartaz de «raio X» de um computador. Chame cores() antes, dentro do ambiente."""
import numpy as np
from moveis import fx
from motor import rampa
from acervo.objetos.computador import cores as _cores_pc
from acervo.objetos.rede import frasco
from acervo.objetos.utensilios import quadro
FICHAS=[
 {'id':'carrinho_pecas','nome':'carrinho de peças','resumo':'carrinho de metal de três andares, com frascos e caixas','canal':'livre','cores':'consultorio.cores'},
 {'id':'bandeja_metal','resumo':'bandeja de metal com três bolachas; bolachas=0 a deixa vazia','canal':'livre','cores':'consultorio.cores'},
 {'id':'cartaz_raio_x','nome':'cartaz de raio X','resumo':'quadro de parede com o «raio X» de um computador','canal':'livre'},
]
EXEMPLOS={
 'carrinho_pecas':{'args':[0,3]},
 'bandeja_metal':{'args':[0,3],'kw':{'y':0.7},'camera':{'y':1.9,'incl':-22}},
 'cartaz_raio_x':{'args':[0,1.4,3]},
}
def cores(): _cores_pc(); rampa('tampo','#4A4550','#7D7680','#ADA6A3','#CDC7BC','#E2DDD0','#F5F1E4'); rampa('gaveta','#3A3641','#5C5660','#837C80','#A8A19D','#C3BDB3','#DBD6C9')      # as da sala shiva
def carrinho_pecas(S,x,z,giro=0,nome='carrinho'):
    with S.nome(nome),S.em(x,z,0,giro):
        for a in(-.22,.22):
            for b in(-.16,.16): S.caixa(a,.0,b,.03,.86,.03,'metal')
        for h in(.18,.50,.82): S.caixa(0,h,0,.50,.03,.38,'tampo',.03)
        frasco(S,-.12,.0,.85,'azul'); frasco(S,.02,.05,.85,'verde','preto'); S.caixa(.15,.53,0,.16,.14,.2,'vermelho'); S.caixa(-.1,.21,0,.24,.16,.24,'gaveta')
def bandeja_metal(S,x,z,y=0.,giro=0,bolachas=3,nome='bandeja_metal'):
    """bolachas = quantas, de 0 a 3."""
    with S.nome(nome),S.em(x,z,y,giro):
        S.caixa(0,0,0,.50,.014,.34,'metal',.10,tex=lambda q:(q.pinta(q.face=='topo',cor=('metal',4)),fx(q,(q.face=='topo')&(np.mod(q.u+q.v*.7,.26)<.035),'metal',5),fx(q,(q.face=='topo')&(np.mod(q.u+q.v*.7-.05,.26)<.010),'metal',5)))
        with S.junto():
            for a in(-1,1): S.caixa(a*.25,0,0,.014,.036,.34,'metal',.14); S.caixa(0,0,a*.17,.514,.036,.014,'metal',.14)
        for i,(a,b) in enumerate(((-.155,-.03),(-.055,.045),(-.045,-.075))[:bolachas]):
            S.cilindro(a,.015,b,.046,.016,'biscoito',.06,tex=lambda q,i=i:([fx(q,(q.face=='topo')&(np.hypot(q.u-.046-.027*np.cos(j*2.4+i),q.v-.046-.027*np.sin(j*2.4+i))<.0065),'biscoito',1) for j in range(6)]))
def _raio(q):
    """Cartaz de «raio X» de um computador, humor de consultório."""
    f=q.face=='frente'; m=f&q.ret(.07,.20,q.w-.07,q.h-.08); fx(q,m,'azul',1); c=q.w/2; fx(q,m&q.ret(c-.13,.30,c+.13,.70),'azul',4); fx(q,m&q.ret(c-.11,.32,c+.11,.68),'azul',2)
    d=np.hypot(q.u-c,q.v-.43); fx(q,m&(np.abs(d-.075)<np.maximum(q.fu*.6,.008)),'papel',4); fx(q,m&(d<.02),'papel',4)
    for k in range(4): fx(q,m&(np.abs(q.v-.56-k*.03)<np.maximum(q.fv*.5,.005))&(np.abs(q.u-c)<.08),'papel',3)
    fx(q,f&q.ret(.09,.09,q.w-.09,.12),'preto',3); fx(q,f&q.ret(.09,.145,q.w-.2,.165),'metal',3)
def cartaz_raio_x(S,x,y,z,giro=0,w=.62,h=.86,mat='papel',moldura='metal'): quadro(S,x,y,z,giro,w=w,h=h,mat=mat,moldura=moldura,tex=_raio)
