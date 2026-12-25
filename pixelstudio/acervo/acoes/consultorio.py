"""No consultório: baixar a lupa da testa e abraçar o computador na bancada. Importar já registra: from acervo.acoes import consultorio."""
from gente_poses import acao,chaves,em_pe,onda,volta
FICHAS=[
 {'id':'lupa_mao','nome':'mexer na lupa','resumo':'leva a mão à testa e desce ou sobe a lupa','canal':'shiva'},
 {'id':'abraca_mesa','nome':'abraçar o que está na mesa','resumo':'criança na ponta dos pés abraça o que está na bancada, com balanço','canal':'livre'},
]
@acao('lupa_mao',.8,False,nota='a mão vai à testa e volta; troque a lupa no meio: lupa=[(0,"baixa"),(.36,"alta")]')
def lupa_mao(t,c,x):
    """Leva a mão à testa e desce (ou sobe) a lupa."""
    P=em_pe(0,c,x); P.update(chaves(t,[(0,{'md':(16,-30,8),'cd':(.8,-1,-.2),'cab':(0,0)}),(.28,{'md':(7,17,12),'cab':(0,1)},volta),(.42,{'md':(7,11,13),'cab':(0,0)}),(.8,{'md':(15,-28,9)})])); P.update(hd='segura',fd=2); return P
@acao('abraca_mesa',1.8,True,nota='braços altos e o rosto encostado; a coisa abraçada fica entre os braços')
def abraca_mesa(t,c,x):
    """Criança: abraça o computador que está na bancada (braços altos, rosto encostado)."""
    P=em_pe(0,c,x); b=onda(t,.9); P.update(chaves(t,[(0,{'me':(-12,-14,14),'md':(12,-14,14),'inc':0}),(.25,{'me':(-15,6,17),'md':(15,6,17),'inc':8,'cur':4},volta)])); P.update(ce=(-1,-.5,0),cd=(1,-.5,0),he='plana',hd='plana',fe=1,fd=1,rol=1.5*b,pea=18,pda=18,q=(0,2.5,0)); return P
