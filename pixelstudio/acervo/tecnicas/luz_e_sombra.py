"""Jeitos de fazer com luz e sombra. Técnica não se importa: é uma opção do estúdio, e a ficha diz qual (`acervo.py exemplo ID` escreve a chamada). A função daqui só desenha a prova que vai para a folha."""
from estudio import Ator,Close,Plano
FICHAS=[
 {'id':'sombra_projetada','nome':'sombra projetada','resumo':'a silhueta de quem está em cena, projetada por uma luz: dobra nos móveis e segue o passo','canal':'livre','onde':'motor/sombra_.py','exemplo':{'chamada':"from acervo.lugares import oficina\nv.plano('oficina', dur=2, atores=Ator('zelador', pos=(-.4, 3.4), sombra=False), sombras=dict(de='zelador', luz=(-.6, 1.2, 1.6), tons=2))"}},
 {'id':'sombra_da_lanterna','nome':'sombra da lanterna','resumo':'a silhueta que tira a luz de uma lanterna de focos=, e só dela','canal':'livre','onde':'motor/sombra_.py','exemplo':{'chamada':"from acervo.lugares import oficina\nv.plano('oficina', dur=2, atores=Ator('zelador', pos=(-.4, 3.4), sombra=False), focos=dict(p=(-.6, 1.2, 1.), alvo=(-.3, 1.2, 5.), ang=24, forca=.5), sombras=dict(de='zelador', foco=0))"}},
 {'id':'luz_no_rosto','nome':'direção da luz no rosto','resumo':'close com a luz vinda de baixo ou da direita, com os planos do rosto redesenhados','canal':'livre','onde':'gente/rosto_luz.py','exemplo':{'chamada':"v.plano(None, dur=2, close=Close('zelador', luz_de='baixo'))"}},
]
LUZ=(-.6,1.2,1.6)
def _sala(**k): return Plano('_acervo',dur=1.5,atores=[Ator('zelador',pos=(-.4,3.4),acao='andar',vista='lado',espelho=True,sombra=False)],camera=dict(z=.4,y=1.35),legenda=False,**k)
def sombra_projetada(): return _sala(sombras=dict(de='zelador',luz=LUZ,tons=2))
def sombra_da_lanterna(): return _sala(focos=dict(p=(-.6,1.2,1.),alvo=(-.3,1.2,5.),ang=24,forca=.5),sombras=dict(de='zelador',foco=0))
def luz_no_rosto(): return Plano('_acervo',dur=1.5,close=[Close('zelador',luz_de='baixo')],legenda=False)
