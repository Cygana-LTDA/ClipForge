"""Com os óculos escuros. Importar já registra a ação e os óculos: from acervo.acoes import oculos; depois dela, Ator(..., escuros=1.) os deixa na ponta do nariz."""
from gente_poses import acao,chaves
from acervo.acoes.parado import em_pe
from acervo.objetos import vestir      # registra os óculos
FICHAS=[
 {'id':'baixar_oculos','nome':'baixar os óculos','resumo':'a mão desce os óculos escuros até a ponta do nariz','canal':'livre','vistas':['frente','lado']},
]
@acao('baixar_oculos',.9,False,nota='a mão desce os óculos escuros até a ponta do nariz; segura no fim')
def baixar_oculos(t,c,x):
    L='e' if x['vista']=='frente' else 'd'; s=-1 if L=='e' else 1; P=em_pe(0,c,x); K=chaves(t,[(0,{'m':(16.5,-36,4),'e':0.}),(.35,{'m':(7.5,8.2,10.5)}),(.42,{'e':0.}),(.70,{'m':(7.5,5.2,11.),'e':1.}),(.9,{'m':(7.5,5.2,11.)})]); m=K['m']; P.update({'m'+L:(s*m[0],m[1],m[2]),'c'+L:(s*1.,-.8,-.1),'h'+L:'segura' if t>.2 else 'solta','v'+L:None,'f'+L:2 if t>.15 else 0,'escuros':float(K['e']),'cab':(0,-1 if t>.5 else 0)}); return P
