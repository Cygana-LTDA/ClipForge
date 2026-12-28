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
    medida = onde ficam a boca e a cabeça, e fios=número, a semente do cabelo (META, em gente_cabeca.py); rosto = o close (rosto_elenco.py tem peças prontas de roupa e cabelo);
    pele, cabelo, íris e lábio que ele não disser são os do corpo."""
    if quem in ELENCO: raise ValueError(f'já existe uma pessoa com o id {quem}')
    G[quem]=dict(cabeca); G[quem].setdefault('3q_costas',tres_quartos(cabeca['costas'],11)); META[quem]=medida; ELENCO[quem]=corpo
    if rosto: GENTE[quem]={**do_corpo(corpo),**rosto}
    for f in AO_REGISTRAR: f()
PROPRIOS={}
def registra_proprio(quem,corpo,acoes,close=None,passo=None,corre=1.9,passagem=False,escalas=(.6,2.),opcoes=None):
    """Põe em cena quem não tem esqueleto de gente (o gato, a Cygana). O estúdio só pergunta aqui: não há condição por nome fora daqui.
    corpo(vista,acao,t,boca,olhar,piscar,expressao,objeto,escala,espelho,extras) -> dict(img, m, ancora, maos, cabeca) e, se a cabeça não é de gente, caixa=(x0,y0,x1,y1) do que vale por rosto.
    acoes={nome: dict(dur=, repete=)}; close(**argumentos de rosto.busto) -> o mesmo dict de busto (None: o close está em rosto.py); passo={ação: metros por ciclo}; corre = m/s em que andar vira correr;
    passagem=True: aceita de=(ação, segundo) e mix=, e o estúdio pede a troca de ação sem salto; escalas = de quanto a quanto ele se desenha sem ampliar pixel; opcoes = argumentos a mais que lê (None: os da gente)."""
    if quem in ELENCO or quem in PROPRIOS: raise ValueError(f'já existe um personagem com o id {quem}')
    PROPRIOS[quem]=dict(corpo=corpo,acoes=acoes,close=close,passo=passo or {},corre=corre,passagem=passagem,escalas=escalas,opcoes=opcoes)
    for f in AO_REGISTRAR: f()
AO_REGISTRAR=[]      # gente.py refaz as listas dele quando chega gente nova

# o que já existe pronto; cada arquivo usa o que está acima, por isso entra no fim. A ordem é a do elenco.
from acervo.personagens import casa,padaria,predio,estoque,familia,floricultura
DE_CASA=('casa','padaria','predio','estoque','familia','floricultura','gato')      # estes o vídeo não importa; os outros arquivos de personagens/, sim: assim não refazem o cache de quem não os usa
for a,b in dict(cliente_a='estoquista_a',cliente_b='florista',cliente_c='padeira',cliente_d='estoquista_b',cliente_e='mae').items(): GENTE.setdefault(a,GENTE[b])   # ids antigos do COMBINADO
