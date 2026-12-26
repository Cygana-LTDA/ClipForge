"""Agachar como quem se senta sobre os calcanhares para brincar. from acervo.acoes import agachada_brincar"""
from gente_poses import acao
from acervo.acoes.agachado import agachado
FICHAS=[
 {'id':'agachada_brincar','nome':'agachada para brincar','resumo':'sentada nos calcanhares: joelhos juntos, pés no chão, uma mão em cada joelho','canal':'livre'},
]
@acao('agachada_brincar',3.2,True,nota='sentada nos calcanhares, joelhos juntos; de frente ou de lado')
def agachada_brincar(t,c,x):
    P=agachado(t,c,x); k=c.get('alt',1.); P.update(pe=(-7.5*k,0,-1*k),pd=(7.5*k,0,2*k),pea=10,pda=0,je=.42,jd=.42,abe=16,abd=16); return P
