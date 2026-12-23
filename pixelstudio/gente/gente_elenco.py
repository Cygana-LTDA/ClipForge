"""Quem é quem: cores (nomes de rampa em gente_tela.RAMPA), medidas do corpo e roupa. Pessoas inventadas; nenhum nome real.

larg = largura do tronco, ombro = meia distância entre os ombros (14,7 = aprovado), alt = altura dos ossos, membro = grossura, quadril = largura do quadril.
"""
from gente_tela import rampa
from gente_grades import G,META
from gente_grades_apoio import tres_quartos
from rosto_gente import GENTE
for n,c in {'amarelo':('#3E2A1A','#80581E','#BE8E2C','#E2B646','#F2D578'),'palha':('#3C2A1E','#7A5A34','#B08A4E','#D0AC68','#E8CD90'),
 'capa':('#25343A','#466458','#739A7C','#A2C29A','#C8DCB8'),'oriental':('#3C2630','#7C5042','#B08058','#D6AC82','#E8C8A0'),'petroleo':('#081A20','#0F3138','#1B4E54','#2F7270','#5C9A8E'),
 'dino':('#1A2A1C','#32502C','#55803A','#7DA64C','#A8C66E'),'pelegato':('#3A1C14','#7A4020','#B86E2E','#DC9A4A','#F0C27C'),
 'xadrez':('#1C1210','#3E261C','#694430','#8E6444','#B08A60'),'pijama':('#22263C','#40486A','#66749A','#92A0B8','#BCC4CC'),'claro':('#34343E','#5C5E68','#8A8D90','#B2B3AC','#CFCBBB'),
 'amareloclaro':('#4E4038','#94804E','#CDB86A','#E6D68E','#F2E8B4'),'macacao':('#0A0E1C','#141E38','#22305A','#354A7C','#55709A')}.items(): rampa(n,*c)
ELENCO={}
def registra(quem,corpo,cabeca,medida,rosto=None):
    """Põe uma pessoa no elenco. corpo = cores, medidas e roupa (acima); cabeca = gradinhas {'frente','lado','costas'} e, se quiser, '3q_costas' (sem ela, sai das costas);
    medida = onde ficam a boca e a cabeça (META, em gente_cabeca.py); rosto = o close (rosto_elenco.py tem peças prontas de roupa e cabelo)."""
    if quem in ELENCO: raise ValueError(f'já existe uma pessoa com o id {quem}')
    G[quem]=dict(cabeca); G[quem].setdefault('3q_costas',tres_quartos(cabeca['costas'],11)); META[quem]=medida; ELENCO[quem]=corpo
    if rosto: GENTE[quem]=rosto
    for f in AO_REGISTRAR: f()
AO_REGISTRAR=[]      # gente.py refaz as listas dele quando chega gente nova

# o que já existe pronto; cada arquivo usa o que está acima, por isso entra no fim. A ordem é a do elenco.
from acervo.personagens import casa,padaria,predio,estoque,familia,floricultura
for a,b in dict(cliente_a='estoquista_a',cliente_b='florista',cliente_c='padeira',cliente_d='estoquista_b',cliente_e='mae').items(): GENTE.setdefault(a,GENTE[b])   # ids antigos do COMBINADO
