"""Quem é quem: cores (nomes da tabela em gente_cores.py), medidas do corpo e roupa. Pessoas inventadas; nenhum nome real.

larg = largura do tronco, ombro = meia distância entre os ombros (14,7 = aprovado), alt = altura dos ossos, membro = grossura, quadril = largura do quadril.
"""
from gente_cores import do_corpo
from gente_grades import G,META
from gente_grades_apoio import tres_quartos
from rosto_gente import GENTE
ELENCO={}
def registra(quem,corpo,cabeca,medida,rosto=None):
    """Põe uma pessoa no elenco. corpo = cores, medidas e roupa (acima); cabeca = gradinhas {'frente','lado','costas'} e, se quiser, '3q_costas' (sem ela, sai das costas);
    medida = onde ficam a boca e a cabeça (META, em gente_cabeca.py); rosto = o close (rosto_elenco.py tem peças prontas de roupa e cabelo);
    pele, cabelo, íris e lábio que ele não disser são os do corpo."""
    if quem in ELENCO: raise ValueError(f'já existe uma pessoa com o id {quem}')
    G[quem]=dict(cabeca); G[quem].setdefault('3q_costas',tres_quartos(cabeca['costas'],11)); META[quem]=medida; ELENCO[quem]=corpo
    if rosto: GENTE[quem]={**do_corpo(corpo),**rosto}
    for f in AO_REGISTRAR: f()
AO_REGISTRAR=[]      # gente.py refaz as listas dele quando chega gente nova

# o que já existe pronto; cada arquivo usa o que está acima, por isso entra no fim. A ordem é a do elenco.
from acervo.personagens import casa,padaria,predio,estoque,familia,floricultura
for a,b in dict(cliente_a='estoquista_a',cliente_b='florista',cliente_c='padeira',cliente_d='estoquista_b',cliente_e='mae').items(): GENTE.setdefault(a,GENTE[b])   # ids antigos do COMBINADO
