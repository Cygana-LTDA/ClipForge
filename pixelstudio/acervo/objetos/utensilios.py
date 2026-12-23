"""O que fica em cima, na parede ou no canto: papéis, caixas, quadros, placa da marca."""
from motor import *
import fonte
import logo
from moveis import _nome,fx,letreiro,simbolo_marca
FICHAS=[
 {'id': 'papeis', 'nome': 'papéis', 'resumo': 'pilha de papéis soltos', 'canal': 'livre'},
 {'id': 'folha', 'resumo': 'qualquer desenho seu deitado ou em pé na sala', 'canal': 'livre', 'exemplo': {'folha': True}},
 {'id': 'caixa_papelao', 'nome': 'caixa de papelão', 'resumo': 'caixa de papelão, fechada ou aberta', 'canal': 'livre'},
 {'id': 'bebedouro', 'resumo': 'bebedouro de galão', 'canal': 'livre'},
 {'id': 'lixeira', 'resumo': 'lixeira de escritório', 'canal': 'livre'},
 {'id': 'extintor', 'resumo': 'extintor preso na parede', 'canal': 'livre'},
 {'id': 'ar_condicionado', 'resumo': 'ar-condicionado de parede', 'canal': 'livre', 'exemplo': {'args': [0, 2.3, 4.98]}},
 {'id': 'relogio', 'nome': 'relógio', 'resumo': 'relógio de parede, com a hora que você pedir', 'canal': 'livre', 'exemplo': {'args': [0, 1.8, 4.98]}},
 {'id': 'quadro', 'resumo': 'quadro, cartaz ou lousa, com texto ou desenho', 'canal': 'livre', 'exemplo': {'args': [0, 1.4, 4.98], 'kw': {'texto': 'AVISO'}}},
 {'id': 'placa_marca', 'resumo': 'placa com o logotipo de uma das cinco marcas', 'canal': ['lotus', 'pixel', 'atomx', 'shiva', 'irisac'], 'exemplo': {'args': [0, 1.6, 4.98, 'lotus']}},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'papeis': {'args': [0, 3]}, 'caixa_papelao': {'args': [0, 3]}, 'bebedouro': {'args': [0, 3]}, 'lixeira': {'args': [0, 3]}, 'extintor': {'args': [0, 3]},
}

def papeis(S,x,z,y=.74,giro=8,n=3):
    with S.em(x,z,y):
        for i in range(n): S.caixa(.01*i,.008*i,-.008*i,.21,.008,.29,'papel',.05,giro=giro+i*7,tex=lambda q:q.pinta((q.face=='topo')&q.ret(.03,.03,q.w-.03,q.h-.05)&(np.mod(q.v,.045)<q.fv),nivel=-1))
def folha(S,img,x,z,y=0.,w=.42,h=None,giro=0,em_pe=False,mask=None):
    """Um desenho (h,w,3) como folha: deitada no chão ou na mesa, ou em pé (cartaz, com z = face da parede). Dê nome para mover."""
    a,b=img.shape[:2]; h=h or w*a/b
    with S.em(x,z,y,giro):
        if em_pe: return S.caixa(0,0,-.008,w,h,.012,'papel',tex=lambda q:q.imagem(q.face=='frente',img,mask),sombra=False)
        return S.caixa(0,0,0,w,.008,h,'papel',tex=lambda q:q.imagem(q.face=='topo',img,mask),sombra=False)
def caixa_papelao(S,x,z,giro=0,w=.45,h=.34,d=.36,y=0.,aberta=False,etiqueta=True):
    def t(q):
        f=q.face=='frente'; tp=q.face=='topo'
        if not aberta: q.pinta((np.abs(q.u-q.w/2)<.03)&(tp|(f&(q.v>q.h-.09))),cor=('papelao',5)); q.pinta(tp&(np.abs(q.v-q.h/2)<q.fv*.6),nivel=-1)
        else: fx(q,tp&q.ret(.02,.02,q.w-.02,q.h-.02),'papelao',0)
        if etiqueta: q.pinta(f&q.ret(q.w*.60,q.h*.18,q.w*.88,q.h*.46),cor=('papel',4)); q.pinta(f&q.ret(q.w*.64,q.h*.30,q.w*.84,q.h*.30+q.fv),cor=('preto',2))
    with S.em(x,z,y,giro):
        S.caixa(0,0,0,w,h,d,'papelao',tex=t)
        if aberta:
            for s in (-1,1): S.caixa(s*(w/2+.075),h-.045,0,.17,.012,d,'papelao',.08,tomba=-s*35); S.caixa(0,h-.05,s*(d/2+.07),w,.012,.16,'papelao',.03,incl=s*35)
def bebedouro(S,x,z,giro=0):
    with S.em(x,z,0,giro):
        S.caixa(0,0,0,.32,.95,.32,'alvo',.03,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.05,.60,q.w-.05,.85),'cinza',2),fx(q,(q.face=='frente')&q.ret(.09,.76,.13,.82),'azul',4),fx(q,(q.face=='frente')&q.ret(q.w-.13,.76,q.w-.09,.82),'vermelho',4)))
        S.cilindro(0,.95,0,.06,.05,'vidro',0,r2=.13); S.cilindro(0,1.0,0,.135,.30,'vidro',.12,tex=lambda q:(q.pinta((q.face=='lado')&(np.abs(q.v-.15)<q.fv),nivel=-1),q.pinta((q.face=='lado')&(q.v>.22),nivel=1))); S.cilindro(0,1.30,0,.135,.03,'vidro',.05,r2=.09)
def lixeira(S,x,z,r=.14,h=.32,mat='preto'): S.cilindro(x,0,z,r*.8,h,mat,.08,r2=r,aberto=('topo',)); S.cilindro(x,h*.7,z,r*.9,.01,'papel',-.1)
def extintor(S,x,z,y=.45): S.cilindro(x,y,z,.075,.38,'vermelho',.05,tex=lambda q:q.pinta((q.face=='lado')&(q.v>.12)&(q.v<.24),'papel')); S.cilindro(x,y+.38,z,.03,.07,'preto',.1)
def ar_condicionado(S,x,y,z,giro=0,w=.9):
    with S.em(x,z,y,giro): S.caixa(0,0,-.11,w,.28,.22,'alvo',.04,tex=lambda q:(q.pinta((q.face=='frente')&(np.abs(q.v-.07)<np.maximum(q.fv*.6,.012)),cor=('cinza',2)),q.pinta((q.face=='frente')&q.ret(q.w-.12,.20,q.w-.09,.225),cor=('led',3))))
def relogio(S,x,y,z,giro=0,r=.2,hora=10.2,mat='preto'):
    """Relógio na parede (z = face da parede). hora em horas (17.67 = 17h40); estado: dict(hora=...)"""
    def t(q):
        c=q.face=='topo'; q.pinta(c&(np.hypot(q.u-r,q.v-r)<r*.82),'papel',tom=.9); h=q.est.get('hora',hora)
        for a,l in ((h/12*2*np.pi,.45),((h%1)*2*np.pi,.68)): fx(q,c&q.risco(r,r,r+np.sin(a)*r*l,r+np.cos(a)*r*l),'preto',1)
    with S.em(x,z,y,giro): S.cilindro(0,-.03,-.03,r,.06,mat,.1,incl=-90,tex=t)
def quadro(S,x,y,z,giro=0,w=.8,h=.6,mat='preto',moldura='metal',tex=None,texto=None,cor=('papel',5),alt=.10,sombra=True):
    """Quadro, cartaz ou lousa numa parede qualquer (z = face da parede). texto com | quebra linha.
    Na parede ESQUERDA (giro=-90) use sombra=False: a luz da sala vem de fora dela e a sombra do quadro cairia solta no meio do piso."""
    def t(q):
        f=q.face=='frente'; q.pinta(~f,moldura); q.pinta(f&q.moldura(0,0,q.w,q.h,.03),moldura); tex and tex(q)
        if texto: L=texto.split('|'); [letreiro(q,f,l,cor,alt,y=h/2+((len(L)-1)/2-i)*alt*1.7) for i,l in enumerate(L)]
    with S.em(x,z,y,giro): S.caixa(0,0,-.025,w,h,.05,mat,tex=t,sombra=sombra)
def placa_marca(S,x,y,z,marca,giro=0,larg=1.3,escala_px=None,mat='preto',cor=('papel',5),completo=True,moldura='metal',nome=None,sombra=True):
    """Placa na parede com o logotipo oficial em pixels ou, para quem não tem, `nome` escrito (sombra: ver quadro). escala_px = pixels de largura do desenho;
    por padrão, o da distância z vista da câmera original: chegue com a câmera e ele continua fiel."""
    px=escala_px or int(np.clip(round(larg*.8*S.f/max(z,1)),44,140))
    if logo.tem(marca) and not escala_px and larg*.8*S.f/max(z,1)<43: print(f'AVISO: a placa {marca} a {z:.1f} m com {larg} m de largura fica pequena demais e o símbolo se parte; use larg>={44*z/S.f/.8:.1f} ou chegue a câmera',file=sys.stderr)
    if logo.tem(marca): m=logo.completo(marca,px) if completo else logo.simbolo(marca,px); a=larg*.8*m.shape[0]/m.shape[1]
    else: a=larg*.16; n=_nome(marca,nome)
    def t(q): f=q.face=='frente'; q.pinta(~f,moldura); q.pinta(f&q.moldura(0,0,q.w,q.h,.03),moldura); simbolo_marca(q,f,marca,cor,larg*.8,completo=completo,px=px) if logo.tem(marca) else letreiro(q,f,n,cor,larg*.8/9.5 if n=='LOTUS SQUAD' else min(larg*.17,larg*.8*7/fonte.largura(n)))
    with S.em(x,z,y,giro): S.caixa(0,0,-.03,larg,a+larg*.2,.06,mat,tex=t,sombra=sombra)
