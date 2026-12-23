"""Computadores, telefones e o que se liga neles."""
from motor import *
import telas
from moveis import fx
FICHAS=[
 {'id': 'notebook', 'resumo': 'notebook aberto, com telas prontas (telas.py)', 'canal': 'livre'},
 {'id': 'monitor', 'resumo': 'monitor de mesa, com telas prontas', 'canal': 'livre'},
 {'id': 'gabinete', 'resumo': 'computador de mesa, fechado ou aberto', 'canal': 'livre'},
 {'id': 'teclado', 'resumo': 'teclado', 'canal': 'livre'},
 {'id': 'hd', 'nome': 'HD', 'resumo': 'disco rígido de bancada', 'canal': 'livre'},
 {'id': 'telefone_fixo', 'resumo': 'telefone de mesa', 'canal': 'livre'},
 {'id': 'celular', 'resumo': 'celular deitado ou em pé na mesa', 'canal': 'livre'},
 {'id': 'impressora', 'resumo': 'impressora de mesa', 'canal': 'livre'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'notebook': {'args': [0, 3]}, 'monitor': {'args': [0, 3]}, 'gabinete': {'args': [0, 3]}, 'teclado': {'args': [0, 3]}, 'hd': {'args': [0, 3]},
 'telefone_fixo': {'args': [0, 3]}, 'celular': {'args': [0, 3]}, 'impressora': {'args': [0, 3]},
}

def notebook(S,x,z,y=.74,giro=0,w=.38,h=.25,incl=-12,tela='ligada'):
    """Notebook com a TELA virada para a câmera (giro 0). estado={nome: dict(tela='erro', v=0)}; telas em telas.py. Giro 180 mostra a tampa."""
    with S.em(x,z,y,giro):
        S.caixa(0,0,-.12,w,.02,.26,'metal',0,tex=lambda q:(q.pinta((q.face=='topo')&q.ret(.03,.09,q.w-.03,q.h-.03),cor=('preto',2)),q.pinta((q.face=='topo')&q.ret(.03,.09,q.w-.03,q.h-.03)&(np.mod(q.v,.045)<q.fv),cor=('cinza',3))))
        S.caixa(0,.02,.03,w,h,.018,'metal',tex=lambda q:(fx(q,q.face=='frente','preto',1),telas.pinta_tela(q,q.face=='frente',q.est.get('tela',tela),q.est.get('v',0.),.015)),incl=incl)
def monitor(S,x,z,y=.74,giro=0,w=.56,h=.34,tela='ligada'):
    with S.em(x,z,y,giro):
        S.caixa(0,0,.02,.22,.015,.16,'preto',.1); S.caixa(0,.01,.05,.05,.14,.03,'preto',.05); S.caixa(0,.11,0,w,h,.035,'preto',.05,tex=lambda q:(fx(q,q.face=='frente','preto',2),telas.pinta_tela(q,q.face=='frente',q.est.get('tela',tela),q.est.get('v',0.),.02)))
def gabinete(S,x,z,y=0.,giro=0,aberto=False,led='led'):
    """Computador de mesa. aberto=True tira a lateral (face esquerda de quem olha a frente) e mostra placa e ventoinha."""
    def t(q):
        f=q.face=='frente'; q.pinta(f&q.ret(.03,q.h-.12,q.w-.03,q.h-.04),nivel=1); q.pinta(f&q.ret(.03,.05,q.w-.03,.20)&(np.mod(q.v,.03)<q.fv),nivel=-1); fx(q,f&(np.hypot(q.u-q.w/2,q.v-.27)<np.maximum(q.fu,.012)),led,3)
        if aberto: e=q.face=='esq'; m=e&q.ret(.03,.03,q.w-.03,q.h-.03); fx(q,m,'verde',2); d=np.hypot(q.u-.14,q.v-.30); fx(q,m&(d<.085),'preto',1); an=np.arctan2(q.v-.30,q.u-.14)+q.est.get('giro_ventoinha',0.); fx(q,m&(d<.075)&(np.mod(an,1.2566)<.6),'metal',3); fx(q,m&(d<.022),'metal',5); fx(q,m&q.ret(.24,.22,.30,.40),'vermelho',3); fx(q,m&q.ret(.05,.06,q.w-.06,.13),'metal',2)
    with S.em(x,z,y,giro): S.caixa(0,0,0,.19,.44,.42,'preto',.12,tex=t)
def teclado(S,x,z,y=.74,giro=0,mat='preto'):
    with S.em(x,z,y,giro): S.caixa(0,0,0,.40,.02,.14,mat,.1,tex=lambda q:q.pinta((q.face=='topo')&((np.mod(q.u,.04)<q.fu)|(np.mod(q.v,.04)<q.fv)),nivel=-1)); S.caixa(.28,0,0,.06,.025,.09,mat,.14)
def hd(S,x,z,y=.74,giro=0,ok=2):
    """Torre de backup com quatro marcadores; estado: dict(ok=0..4)."""
    def t(q):
        f=q.face=='frente'; fx(q,f&q.ret(.03,.10,q.w-.03,q.h-.03),'preto',0); n=q.est.get('ok',ok); a,b=(.24-.06)/2,(.32-.13)/2
        for i in range(4): u,v=.03+(i%2)*a,.10+(1-i//2)*b; m=f&q.ret(u+.012,v+.012,u+a-.012,v+b-.012); fx(q,m,*(('vermelho',3) if i<n else ('metal',2))); fx(q,m&(np.abs(q.v-v-b*.42-(np.abs(q.u-u-a*.42)-.012))<q.fu*.7),*(('alvo',5) if i<n else ('metal',2)))
    with S.em(x,z,y,giro): S.caixa(0,0,0,.24,.32,.22,'alvo',.10,tex=t)
def telefone_fixo(S,x,z,y=.74,giro=0,mat='preto'):
    """Telefone de mesa; o fone é o grupo 'fone': estado={'fone': dict(visivel=False)} tira do gancho."""
    with S.em(x,z,y,giro):
        S.caixa(0,0,0,.22,.05,.20,mat,.10,tex=lambda q:(fx(q,(q.face=='topo')&q.ret(.10,.02,.20,.12)&(np.mod(q.u,.03)>q.fu)&(np.mod(q.v,.03)>q.fv),'papel',3),fx(q,(q.face=='topo')&q.ret(.10,.14,.20,.18),'vidro',3)))
        with S.nome('fone'): S.caixa(-.07,.05,0,.05,.035,.22,mat,.2)
def celular(S,x,z,y=.74,giro=0,deitado=True,tela='mensagens'):
    """Celular na mesa. estado: dict(aceso=1) acende a tela do deitado. Na mão do personagem, use objeto= do Ator."""
    with S.em(x,z,y,giro):
        if deitado: S.caixa(0,0,0,.08,.012,.16,'preto',tex=lambda q:fx(q,(q.face=='topo')&q.ret(.008,.012,q.w-.008,q.h-.012),*(('vidro',5) if q.est.get('aceso') else ('preto',1))))
        else: S.caixa(0,0,0,.10,.20,.014,'preto',incl=-12,tex=lambda q:telas.pinta_tela(q,q.face=='frente',q.est.get('tela',tela),q.est.get('v',0.),.008))
def impressora(S,x,z,y=.74,giro=0,papel=True,mat='alvo'):
    """Impressora de mesa. Com nome: estado dict(sai=0..1) empurra a folha para fora, dict(aceso=0/1) a luz da tampa."""
    with S.em(x,z,y,giro):
        S.caixa(0,0,0,.48,.24,.40,mat,.02,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.06,.07,q.w-.06,.12),'preto',1),fx(q,(q.face=='frente')&q.ret(q.w-.12,.16,q.w-.05,.20),*(('led',3) if q.est.get('aceso',1) else ('preto',2)))))
        if papel: S.caixa(0,.24,.10,.34,.16,.03,'papel',.02,incl=-14); S.caixa(0,.075,-.24,.30,.01,.20,'papel',.1,tex=None)
