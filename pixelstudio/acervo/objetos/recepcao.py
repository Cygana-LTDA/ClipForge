"""Objetos de recepcao. O lugar em que eles nasceram está em acervo/lugares/recepcao.py."""
from salas import *
FICHAS=[
 {'id': 'cadeira_espera', 'resumo': 'cadeira de sala de espera', 'canal': 'livre', 'cores': 'recepcao.cores'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'cadeira_espera': {'args': [0, 3]},
}

def cores():
    """Neutros claros, de consultório: casa (parede), casa2 (barrado), piso_casa, tampo e gaveta."""
    rampa('casa','#4B4552','#7B7480','#ABA4A4','#CDC8C1','#DEDACF','#EEEADF'); rampa('casa2','#443E4B','#6F6875','#918C8E','#B0AEA9','#C6C5BC','#DBD8CC')
    rampa('piso_casa','#3A3641','#5E5963','#86818A','#A9A5A4','#C6C2B9','#DEDACE'); rampa('tampo','#4A4550','#7D7680','#ADA6A3','#CDC7BC','#E2DDD0','#F5F1E4'); rampa('gaveta','#3A3641','#5C5660','#837C80','#A8A19D','#C3BDB3','#DBD6C9')
def cadeira_espera(S,x,z,giro=0):
    with S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,.40,0,.46,.05,.42,'tampo',.06); S.caixa(0,.50,.20,.46,.38,.04,'tampo',.04,incl=8)
        S.caixa(0,.34,.04,.06,.06,.30,'metal')
