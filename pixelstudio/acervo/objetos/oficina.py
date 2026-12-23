"""Objetos de oficina. O lugar em que eles nasceram está em acervo/lugares/oficina.py."""
from salas import *
FICHAS=[
 {'id': 'cano', 'resumo': 'cano com cotovelos e luvas', 'canal': 'livre', 'cores': 'floricultura.cores', 'exemplo': {'args': [[[-0.7, 1.2, 3], [0, 1.2, 3], [0, 0.4, 3], [0.7, 0.4, 3]]]}},
]

def cano(S,pts,larg=.09,mat='cobre'):
    """Cano com cotovelos: três tons, luva clara nas juntas."""
    def t(q):
        for a,b,c in((-9,-.72,1),(-.72,-.35,4),(-.35,-.05,5),(-.05,.45,3),(.45,.78,2),(.78,9,1)): fx(q,(q.u>=a)&(q.u<b),mat,c)
    p=cabo(S,pts,larg,tex=t)
    for x,y,z in pts[1:-1]: S.cilindro(x,y-larg*.62,z-.01,larg*.72,larg*1.24,mat,.16,sombra=False)
    return p
