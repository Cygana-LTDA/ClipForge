"""O funcionário da fábrica: grande, barba cheia, touca descartável azul, camiseta clara e macacão mostarda. Pessoa inventada.
    from acervo.personagens import colchoeiro
    Ator('colchoeiro', ...)"""
from gente_tela import rampa
from gente_cores import cabelo
from gente_elenco import registra
from gente_grades_apoio import J,NUCAL,tres_quartos
FICHAS=[{'id':'colchoeiro','nome':'funcionário da fábrica','resumo':'homem grande de barba cheia, touca azul e macacão mostarda','canal':'livre','vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'}]
rampa('col_pele','#22141A','#48281F','#70422E','#965E3F','#BC8259')
rampa('col_macacao','#3A2416','#6E4A1E','#A67A2C','#CFA340','#E8C870')
rampa('col_camisa','#4A4A58','#7C7E8A','#AEB0B4','#D4D4CE','#F0EEE2')
rampa('col_touca','#34587E','#5688B0','#86B6D4','#B4D8E8','#E0F2F6')
rampa('col_bota','#120C0C','#2A1A16','#482C22','#6A4430','#8E6242')
cabelo('col_fio','#07060A','#120E12','#221A1C','#3A2C2A','#54423C')
CAB={}
CAB['frente']="""
......YYPYYPP
...YYPPYPPPPQPP
..YPPPYPPPPPPQPQ
.YPPYPPPPYPPPPPQQ
YPPYPPPPYPPPPPQPQQ
YPPPPPPYPPPPQPPPQQ
YPPPPPPPPPPPPQPPQX
.QXPQXPQXPQXPQXQX
.HSSSSSSSSSSSSssdh
.HSSSSSSSSSSSSssdh
.HSbbbSSSSbbbSssdh
.HSSSSSSSSSSSSssdh
SSSwikSSSSwikSssdsd
SSSSSSSsSSSSSSssdsd
.SSrrSSsSSSrrSssdd
.bbSSSrrdSSSSssbbb
.bBbbbbbbbbbbbbbbb
.bBBbbbbbbbbbbbbbb
..bBBbrrrrrbbbbbb
..bBBBbbbbbbbbbbb
...bBBBbbbbbbbbb
....bBBbbbbbbbb
......bbbbbbb
"""
CAB['lado']="""
.....YYPYYPPP
...YYPPYPPPPQPPP
..YPPPYPPPPPPQPPQQ
.YPPYPPPPYPPPPPQPQQ
.YPYPPPPYPPPPPQPPQQQ
.PPPPPPYPPPPQPPPPQQQ
.YPPPPPPPPPPPQPPPQQX
..QXPQXPQXPQXPQXQXX
..SSSSSSHHHHhhhhhh
..SSSSSSSHHHhhhhh
..bbbSSSSHHSShhhh
..SSSSSSSHSSsdhhh
..SikSSSSSSSsdhh
.SSSSSSSSSSssdhh
SSSSSSSSbbSssdhh
SSSSbSSbbbbdddh
.bbbbbbbbbbbdd
.bBBbbbbbbbbdd
..rrBbbbbbbbd
..bBBbbbbbbb
..bBBbbbbbb
...bbbbbbb
....bbbbb
"""
CAB['costas']=J("""
......YYPYPPP
...YYPPYPPPPQPQ
..YPPPYPPPPPPQPQQ
.YPPYPPPPYPPPPPQQQ
YPPYPPPPYPPPPPQPQQQ
YPPPPPPYPPPPQPPPQQQ
YPPPPPPPPPPPPQPPQQX
.QXPQXPQXPQXPQXQXX
.HHHHHHHHHHHhhhhhh
.HHHHHHHHHHHhhhhhh
.HHHHHHHHHHhhhhhhh
.HHHHHHHHHHhhhhhhh
SSHHHHHHHHhhhhhhsd
SsHHHHHHHHhhhhhhsd
.dSHHHHHHhhhhhhsd
..SSShhhhhhhhssdd
..SSSSSssssssssdd""",NUCAL)
CAB['3q_costas']=tres_quartos(CAB['costas'],12)
registra('colchoeiro',cabeca=CAB,
 corpo=dict(skin='col_pele',hair='col_fio',iris='#2E1C14',top='col_camisa',baixo='col_macacao',pants='col_macacao',shoe='col_bota',sleeve='short',kind='macacao',larg=1.22,ombro=15.2,alt=1.0,membro=1.18,chapeu='col_touca'),
 medida=dict(y0=14,boca=(18,6,10),bl=18,fio='onda'))
