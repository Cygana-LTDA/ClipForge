"""Só a cabeça e um braço para fora: de um monte, da areia, da água. Importar já registra: from acervo.acoes import soterrado.
soterrado.no_monte(x, z, 2, 'vendedor_coco') devolve o Ator na altura certa do monte de acervo/objetos/cocos.py. Em outro lugar: Ator(quem, acao='soterrado', y=altura-ALTO_CABECA, sombra=False)."""
from gente_poses import acao,onda
from acervo.acoes.parado import em_pe
from acervo.objetos.cocos import alto_do_monte
FICHAS=[
 {'id':'soterrado','resumo':'só a cabeça e uma mão que pede ajuda; o resto do corpo não aparece','canal':'livre'},
]
ALTO_CABECA=1.47
@acao('soterrado',2.4,True,nota='só para soterrado(): o braço para cima, com a mão aberta pedindo ajuda')
def soterrado(t,c,x): P=em_pe(0,c,x); a=onda(t,.8); P.update(md=(20+2.5*a,14.,3.),cd=(1.,-.5,-.2),hd='aberta',vd=-88+9*a,fd=1,cabi=3*onda(t,2.4),so_de_cima=-1.); return P
def no_monte(x,z,monte=2,nome='vendedor_coco',**k):
    """A pessoa soterrada: só cabeça e uma das mãos saindo do alto do monte (2 é o que a cobre bem). Devolve o Ator; ponha montanha_cocos(S, x, z-.07, monte) no ambiente."""
    from estudio import Ator
    return Ator(nome,pos=(x,z),acao='soterrado',vista='frente',y=alto_do_monte(monte)-ALTO_CABECA,sombra=False,entra_em_cena=True,**k)
