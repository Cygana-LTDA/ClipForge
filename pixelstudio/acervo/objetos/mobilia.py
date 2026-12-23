"""Mesas, cadeiras, estantes e balcão."""
from motor import *
from moveis import fx
FICHAS=[
 {'id': 'mesa_escritorio', 'nome': 'mesa de escritório', 'resumo': 'mesa de escritório com gaveteiro', 'canal': 'livre'},
 {'id': 'mesa_redonda', 'resumo': 'mesa redonda, com ou sem toalha', 'canal': 'livre'},
 {'id': 'cadeira_giratoria', 'nome': 'cadeira giratória', 'resumo': 'cadeira de escritório', 'canal': 'livre'},
 {'id': 'estante_caixas', 'resumo': 'estante com caixas coloridas', 'canal': 'livre'},
 {'id': 'gaveteiro', 'resumo': 'gaveteiro baixo de várias gavetas', 'canal': 'livre'},
 {'id': 'prateleira', 'resumo': 'prateleira de parede com itens', 'canal': 'livre', 'exemplo': {'args': [0, 1.4, 4.98]}},
 {'id': 'banco', 'resumo': 'banquinho redondo', 'canal': 'livre'},
 {'id': 'poltrona', 'resumo': 'poltrona redonda', 'canal': 'livre'},
 {'id': 'sofa', 'nome': 'sofá', 'resumo': 'sofá de dois lugares', 'canal': 'livre'},
 {'id': 'balcao', 'nome': 'balcão', 'resumo': 'balcão de atendimento', 'canal': 'livre'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'mesa_escritorio': {'args': [0, 3]}, 'mesa_redonda': {'args': [0, 3]}, 'cadeira_giratoria': {'args': [0, 3]}, 'estante_caixas': {'args': [0, 3]},
 'gaveteiro': {'args': [0, 3]}, 'banco': {'args': [0, 3]}, 'poltrona': {'args': [0, 3]}, 'sofa': {'args': [0, 3]}, 'balcao': {'args': [0, 3]},
}

def mesa_escritorio(S,x,z,giro=0,w=1.4,d=.7,h=.74,mat='alvo',gaveta=1):
    """Painéis laterais e gaveteiro (gaveta: 1 à direita, -1 à esquerda, 0 sem). A frente é o lado de quem senta."""
    with S.em(x,z,0,giro):
        S.caixa(0,h-.05,0,w,.05,d,mat,.04)
        for a in (-1,1): S.caixa(a*(w/2-.03),0,0,.05,h-.05,d-.06,mat,.05)
        S.caixa(0,.30,d/2-.06,w-.12,h-.35,.03,mat,-.27)
        def g(q):
            f=q.face=='frente'
            for k in (1,2): q.pinta(f&q.fioh(q.h*k/3),nivel=-1)
            for k in range(3): q.pinta(f&q.ret(q.w*.34,q.h*(k+.62)/3,q.w*.66,q.h*(k+.62)/3+q.fv),cor=('preto',2))
        if gaveta: S.caixa(gaveta*(w/2-.25),.06,-.02,.36,h-.13,d-.14,mat,.07,tex=g)
def mesa_redonda(S,x,z,r=.45,h=.74,mat='madeira',toalha=None):
    if toalha: S.cilindro(x,h*.45,z,r+.03,h*.55,toalha,.02,tex=lambda q:q.pinta((q.face=='lado')&(np.mod(q.u,.16)<q.fu),nivel=-1),r2=r); S.cilindro(x,0,z,.05,h*.5,'preto')
    else: S.cilindro(x,h-.04,z,r,.04,mat,.05); S.cilindro(x,.03,z,.04,h-.07,'metal'); S.cilindro(x,0,z,r*.5,.03,'metal',-.05)
def cadeira_giratoria(S,x,z,giro=0,mat='preto',tom=.10,h=.41):
    """Giro 0: encosto do lado da câmera (quem senta olha para longe). Giro 180: quem senta olha para a câmera."""
    with S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,.08,0,.60,.045,.06,'metal',-.04); S.caixa(0,.08,0,.06,.045,.60,'metal',-.04)
        for a,b in ((-.28,0),(.28,0),(0,-.28),(0,.28)): S.caixa(a,0,b,.06,.075,.05,'preto',-.05)
        S.caixa(0,.12,0,.065,h-.11,.065,'metal'); S.caixa(0,h,.02,.46,.075,.44,mat,tom); S.caixa(0,h+.03,-.225,.07,.14,.03,'metal',.05); S.caixa(0,h+.13,-.23,.42,.27,.055,mat,tom,tex=lambda q:q.pinta((q.face=='frente')&q.ret(.04,.045,q.w-.04,q.h-.045),nivel=-1))
def estante_caixas(S,x,z,giro=0,w=.9,h=1.95,d=.38,niveis=5,mat='alvo',semente=1,cores=('cinza','vermelho','preto','papelao')):
    """Estante já arrumada com caixas e pastas, por sorteio fixo."""
    it=[]
    for i in range(niveis):
        l=[]; a=.02; k=0
        while a<w-.27:
            r=acaso(semente,i,k); m=cores[int(acaso(semente,i,k,'c')*len(cores))]; k+=1
            if r<.45: l.append((.25,.20+.05*acaso(semente,i,k,'h'),m,.05,'caixa')); a+=.25
            elif r<.8: l+=[(.085,.27,m,.05,'pasta')]*3; a+=.255
            else: l.append((.15,.1,'x',0,'vao')); a+=.15
        it.append(l)
    estante(S,x,z,w,h,d,niveis,mat,it,giro)
def gaveteiro(S,x,z,giro=0,w=1.2,h=.98,d=.40,col=4,lin=5,mat='alvo'):
    """Costas em z."""
    def t(q):
        f=q.face=='frente'; a,b=q.w/col,q.h/lin; i,j=np.floor(q.u/a).astype(int),np.floor(q.v/b).astype(int); u,v=q.u-i*a,q.v-j*b
        fx(q,f,mat,3); fx(q,f&(acaso_v(i,j,2)>.6),mat,4); q.pinta(f&(np.abs(u-a/2)<a*.18)&(np.abs(v-b*.55)<np.maximum(q.fv*.6,.006)),cor=('preto',2)); q.pinta(f&((u<q.fu)|(v<q.fv)),cor=('preto',3))
    with S.em(x,z,0,giro): S.caixa(0,0,-d/2,w,h,d,mat,.02,tex=t)
def prateleira(S,x,y,z,giro=0,w=.7,d=.24,mat='alvo',itens=((.17,.22,'preto',.1),(.04,0,'',0),(.12,.28,'metal',-.02),(.12,.20,'vermelho',.05),(.02,0,'',0),(.10,.14,'preto',.15))):
    """Prateleira com as costas em z (a face da parede). itens = (largura, altura, rampa, tom)."""
    with S.em(x,z,y,giro):
        S.caixa(0,0,-d/2,w,.045,d,mat,.05); a=-w/2+.05
        for lw,lh,m,t in itens:
            if m: S.caixa(a+lw/2,.045,-d/2,lw-.01,lh,d*.7,m,t,tex=lambda q:q.pinta((q.face=='frente')&q.ret(q.fu,q.h*.45,q.w-q.fu,q.h*.45+np.maximum(q.fv,.02)),'papel',soma=.05))
            a+=lw
def banco(S,x,z,h=.62,r=.19,mat='preto'): S.cilindro(x,0,z,r*1.02,.035,'metal',-.08,r2=r*.9); S.cilindro(x,.035,z,.028,h-.12,'metal',.05); S.cilindro(x,.20,z,r*.80,.025,'metal',.05,furo=r*.68,sombra=False); S.cilindro(x,h-.065,z,r,.065,mat,.04)
def poltrona(S,x,z,giro=0,r=.42,alt=.76,mat='alvo',almofada='cinza',tom=-.06):
    """Poltrona redonda; com giro 0 a abertura olha para a câmera."""
    A=112; b=.17; e=.075
    with S.em(x,z,0,giro+180):
        S.cilindro(0,0,0,r*.60,.03,'metal',-.1); S.cilindro(0,.03,0,.045,b,'metal',-.1)
        with S.junto(): S.cilindro(0,b,0,r*.62,.08,mat,tom-.1,r2=r*.86); S.cilindro(0,b+.08,0,r*.86,.10,mat,tom,r2=r)
        S.cilindro(0,b+.18,0,r-e-.005,.11,almofada,.04)
        with S.junto():
            S.cilindro(0,b+.18,0,r,alt-b-.18,mat,tom,arco=(-A,A),furo=r-e,aberto=('base',)); S.cilindro(0,b+.18,0,r-e,alt-b-.18,mat,tom-.05,arco=(-A,A),aberto=('topo','base'))
            for s in (-1,1): a=np.radians(s*A); S.cilindro(np.sin(a)*(r-e/2),b+.18,-np.cos(a)*(r-e/2),e/2,alt-b-.18,mat,tom)
def sofa(S,x,z,giro=0,w=1.7,mat='cinza',lugares=2):
    with S.em(x,z,0,giro):
        for a in (-1,1):
            for b in (-1,1): S.caixa(a*(w/2-.1),0,b*.3,.05,.12,.05,'nogueira')
        with S.junto(): S.caixa(0,.12,.05,w,.20,.75,mat,-.04); S.caixa(0,.30,.34,w,.50,.18,mat); [S.caixa(a*(w/2-.08),.30,-.02,.16,.28,.72,mat,.02) for a in (-1,1)]
        c=(w-.32)/lugares; [S.caixa(-w/2+.16+c*(i+.5),.32,-.05,c-.01,.13,.62,mat,.06) for i in range(lugares)]
def balcao(S,x,z,giro=0,w=2.2,h=1.05,d=.6,mat='nogueira',tampo='alvo',faixa='vermelho'):
    with S.em(x,z,0,giro):
        S.caixa(0,.09,0,w,h-.14,d,mat,.02,tex=lambda q:(q.pinta((q.face!='topo')&(np.mod(q.u,.12)<q.fu),nivel=-1),q.pinta((q.face!='topo')&(np.abs(q.v-(h-.24))<np.maximum(q.fv*.6,.012)),cor=(faixa,3)))); S.caixa(0,0,.03,w-.08,.09,d-.06,'preto'); S.caixa(0,h-.05,-.02,w+.08,.05,d+.10,tampo,.05)
