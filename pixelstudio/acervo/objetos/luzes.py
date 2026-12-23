"""Luminárias que acendem e iluminam a sala."""
from motor import *
from moveis import fx,tudo
from acervo.objetos.rede import cabo
FICHAS=[
 {'id': 'anel_luz', 'resumo': 'anel de luz pendurado', 'canal': 'livre', 'exemplo': {'args': [0, 2.2, 3], 'kw': {'teto': 2.9}}},
 {'id': 'lampada_pendente', 'nome': 'lâmpada pendente', 'resumo': 'lâmpada pendurada por um fio', 'canal': 'livre', 'exemplo': {'kw': {'y': 2.2, 'teto': 2.8}}},
 {'id': 'luminaria_tubo', 'nome': 'luminária de tubo', 'resumo': 'luminária de tubo no teto', 'canal': 'livre', 'exemplo': {'args': [0, 3], 'kw': {'y': 2.6}}},
 {'id': 'luminaria_pe', 'nome': 'luminária de pé', 'resumo': 'abajur de pé', 'canal': 'livre'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'luminaria_pe': {'args': [0, 3]},
}

def anel_luz(S,x,y,z,r=.6,l=.08,h=.06,teto=None):
    teto=teto or S.teto
    with S.junto(): S.cilindro(x,y,z,r,h,'branco',-.1,furo=r-l,sombra=False,tex=lambda q:[q.pinta(q.face=='base',cor=('luz',5)),q.pinta(q.face=='lado',cor=('branco',3))]); S.cilindro(x,y,z,r-l,h,'luz',aberto=('topo','base'),sombra=False,tex=lambda q:q.pinta(q.face=='lado',cor=('luz',3)))
    S.cilindro(x,teto-.05,z,.15,.05,'cinza',.05,sombra=False)
    for a in (75,195,315): cabo(S,[(x+np.sin(np.radians(a))*(r-l/2),y+h,z-np.cos(np.radians(a))*(r-l/2)),(x,teto-.05,z)],.012,'cinza',4)
def lampada_pendente(S,x,z,y=2.4,teto=None,forca=.35,raio=2.4):
    """Bulbo aceso num fio. Com nome, estado={'lamp1': dict(luz=0..1)} apaga e acende: uma fila acende com tempos diferentes."""
    teto=teto or S.teto; S.cilindro(x,y+.16,z,.008,max(.05,teto-y-.16),'preto',sombra=False); S.cilindro(x,y+.10,z,.03,.06,'preto',.1,sombra=False); S.cilindro(x,y,z,.05,.10,'luz',sombra=False,r2=.035,tex=lambda q:q.pinta(tudo(q),cor=('luz',5))); S.lampada(x,y,z,forca,raio)
def luminaria_tubo(S,x,z,y=None,w=1.5,giro=0,forca=.25,raio=3.5):
    """Calha de luz no teto (galpão, corredor). Com nome acende e apaga por estado dict(luz=...)."""
    y=(S.teto-.06) if y is None else y
    with S.em(x,z,y,giro): S.caixa(0,0,0,w,.06,.20,'metal',sombra=False,tex=lambda q:q.pinta(q.face=='base',cor=('luz',5))); S.lampada(0,-.05,0,forca,raio)
def luminaria_pe(S,x,z,h=1.5,mat='creme',forca=.4,raio=2.2):
    """Abajur de pé."""
    S.cilindro(x,0,z,.15,.03,'preto',.1); S.cilindro(x,.03,z,.014,h-.25,'preto',.1); S.cilindro(x,h-.25,z,.20,.27,mat,r2=.12,sombra=False,tex=lambda q:(fx(q,tudo(q),'luz',3),fx(q,q.v<.09,'luz',4))); S.lampada(x,h-.2,z,forca,raio)
