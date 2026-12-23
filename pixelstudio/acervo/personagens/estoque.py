"""Dois estoquistas."""
import numpy as np
from rosto_traco import hexs
from rosto_gente import PANO
from rosto_elenco import _alcas,_colete,_lados,_lc,_luzpano,_nuca,_r,_x_suspensorio,camisa
from gente_grades_apoio import J,tres_quartos
from rosto_elenco import _ROUPA_LADO
from gente_elenco import registra
FICHAS=[
 {'id': 'estoquista_a', 'nome': 'estoquista A', 'resumo': 'estoquista baixa, colete', 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'estoquista_b', 'nome': 'estoquista B', 'resumo': 'estoquista alto, colete', 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
]

# corpo inteiro: a cabeça
CP=""".........PYYPPP
.......YYPYPPPPQ
......YPYYPPPPPQQ
......YYPYPPPPPPQQ
......PYPPPPPPPPQQ
......XXXXXXXXXXXX
...YYYYPYPYPPPPPPQQQQ
.YYPYYYYYYYPYPPPPPPPQQQ
..XXQQQQXXXXXXXXXXQQXX"""
def _tres_quartos_b(costas):
    """A aba do chapéu fica como está; só o que aparece embaixo dela vira."""
    L=['...'+x[3:] for x in costas.strip('\n').split('\n')]; t=tres_quartos('\n'.join(x[3:] if k>8 else '....' for k,x in enumerate(L)),11).strip('\n').split('\n')
    return '\n'+'\n'.join([x for x in costas.strip('\n').split('\n')[:9]]+['...'+x for x in t[9:]])+'\n'
CABECA={}      # as gradinhas do corpo inteiro (letras em gente_grades.py)
CABECA['estoquista_a']={'frente':"""
......HHyHHH....HHyH
....HyyHHHyHHh.HyHHhH
...HyHHHyHHHHmmHyHhhHh
..HyHHyHHHHHHmmyHHhhHh
..yHHyHHHHHHHhHhhHyHhh
..HHyHHHHHHHhHhh.hhHyh
..HHHSSSSSHHHhhhhHHh
..HSSSSSSSSSHhhhhHyHh
..hSSSSSSSSSShhhhyHHh
..hSSSSSSSSSSshh.HyHh
..SbbbSSSSbbbssh.hHyh
..SwikSSSSwiksdsdhHHh
..SsSrSsSrSsSsdsdhHh
..SrSsSsSsSrSssd.hhh
..SSSSSrdSSSSsdd.hh
...SSSSSSSSSssd
...SSSrrrrSSsd
...sSSSSSSSssd
....sSSSSSSsd
.....sSSSSsd
......sSSsd
""",'lado':"""
......HHyHHH....HHyH
....HyyHHHyHHH.HyHHhH
..HyHHHyHHHHHmmHyHhhHh
..yHHyHHHHHHHmmyHHhhHh
..HHyHHHHHHyHHHhhhHHh
..HHHHHHHHHHHHhhhhyHHh
..HSSSHHHHHHHhhhhh.HyHh
..SSSSSHHHHHhhhhhh.HHyHh
..SSSSSSHHHhhhhhh..HyHHh
..SSSSSSShHhhhhhh..hHyHh
..bbbSSSSshhhhhh...hHHyh
..SikSSSSssSdhhh....hHHh
.SSsrSSSssSsdhh.....hHhh
SSSrSrSSssSddh......hHh
.sSSSSSSsssddd......hh
..SSSSSSssd.........h
..rrrSSSssd
..sSSSSSsd
..SSSSSsd
..sSSSsd
...SSs
""",'costas':"""
......HHyHHHy
....HyyHyHHyHHh
...HyHyHHyHHhHh
..HyHHHmmmmHHHhhh
..yHHyHHhhHHHhHhh
..HHyHHhyHhHhHhhh
..HyHHhyHHHhhHhhh
..HHHHhHyHHhhhhhh
..hHHhHyHHHHhhhhh
..hHHhyHHyHHhhhhh
..HhHhHyHHHHhhhh
.SshHhHHyHHhhhhsd
.SshhhyHHHhhhhhsd
.dshhhHyHHhhhhsdd
...SssHyHhhssd
....SSHHyhhsd
....SSsHHhsdd
....SSshHhsdd
....SSsshssdd
"""}
CABECA['estoquista_b']={'frente':J(CP,""".....sssssssssssshh
.....SkkkSSSSkkkssh
.....SwikSSSSwiksdsd
.....SSSSSsSSSSSsdsd
.....SSsSSsSSSsSssdd
.....sSrSSrdSSrSsdd
......SbbbbbbbSSssd
.....SbbbbbbbbbSssd
.....sbbSrrrSbbSssd
......sSSSSSSSsssd
.......sSSSSSSsssd
.......sSSSSSsssd
.........sssssd"""),'lado':"""
..........YYPPPP
........YYPYPPPPQQ
.......YPYYPPPPPPQQ
.......YYPYPPPPPPPQ
.......PYPPPPPPPPQQ
.......XXXXXXXXXXXXX
.YYYYYYYPYPYPPPPPPQQQQQ
YYPYYYYYYYPYPPPPPPPPQQQQ
.XXXQQQXXXXXXXXXXXXXXXX
......ssSSShhhhhhhhhhh
......kkkSSSSshhhhhhhh
......SikSSSSssSdhhhh
.....SSSSSSSssSsdhhhh
....SSSSrSSSssSddhhh
.....sSSrSSSSsssddhd
.....bbbbbSSSsssdd
.....bbbbbbSSssdd
......rrrbSSSssd
......sSSSSSSsd
......SSSSSSsd
......sSSSSsd
.......ssss
""",'costas':J(CP,""".....hhhhhhhhhhhhh
.....HhHHhHhhhhhhh
....SshHhHhhhhhhhsd
....Sshhhhhhhhhhhsd
....dshhhhhhhhhhhdd
......Sshhhhhhhhd
.......SSsssssddd
.......SSsssssddd
.......SSsssssddd
.......SSsssssddd""")}
CABECA['estoquista_b']['3q_costas']=_tres_quartos_b(CABECA['estoquista_b']['costas'])

# close: roupa, cabelo e chapéu
def r_estoquista_a(c,v):
    camisa(c,'creme',gola=False,botao=False,larg=4.6); _colete(c,'verde')
    for m in([(33.4,45),(38,46.6),(37.8,48),(33,46.6)],[(51,46.6),(56.4,45),(56.6,46.6),(51,48)]): c.T.forma(m,PANO['limao'][3],suave=False)
def r_estoquista_b(c,v): camisa(c,'terra','longa',xadrez=True); _alcas(c,'black')
def palha(s):
    T=s.T; r=hexs('#4A3022','#82592E','#B98A42','#D8B062','#ECD08A'); _lados(s); y=T.tr([(0,-7.6)])[0][1]
    T.pinta(T.mask([(-28,-19),(0,-20),(32,-19),(30,-9),(0,-10),(-26,-9)]),s.S[2],s.cara&(T.yy<y))
    m=T.mask([(-24,-20),(-23.6,-36),(-18,-46),(-6,-49),(2,-46.4),(12,-49),(24,-46),(29,-36),(30,-20)]); _luzpano(s,m,r,3,32); f=T.mask([(-25,-19),(-24.4,-27.4),(3,-24.6),(30,-27.4),(31,-19)])&m; T.pinta(f,PANO['terra'][1]); T.pinta(f&(T.xx<T.tr([(-8,0)])[0][0]),PANO['terra'][2])
    a=T.mask([(-52,-17),(-46,-22.6),(-26,-24),(3,-21),(32,-24),(52,-22.6),(58,-17),(50,-12.6),(30,-13),(3,-14.6),(-24,-13),(-44,-12.6)]); _luzpano(s,a,r,3,60,.04); T.pinta(a&~np.roll(a,-2,0),r[1])
    for p in([(-46,-19),(-26,-20.4),(3,-17.8),(32,-20.4),(52,-19)],[(-48,-15.8),(-26,-16.6),(3,-15.8)]): T.traco(p,r[1],None,a)
    g=np.random.default_rng(3)
    for _ in range(26):
        x,yy=g.uniform(-22,28),g.uniform(-46,-28); T.traco([(x,yy),(x+4,yy+.6)],r[g.integers(1,5)] ,None,m&~f)
    for x,yy,d in((-51,-17,-3),(56,-16,3),(-40,-12.6,-2),(41,-12.8,2.4)): T.traco([(x,yy),(x+d,yy+2)],r[2])
def cab_rabo(s):
    T=s.T; sil=T.mask([(-28,-2),(-30,-12),(-29.6,-23),(-24,-33),(-12,-40),(3,-42),(18,-40),(30,-33),(35,-22),(35.4,-9),(33.4,3),(30.4,3),(29,-7),(27,-15),(18,-23),(2,-27),(-14,-23),(-23,-17),(-26.6,-9)]); T.pinta(sil,s.pal[2])
    for p,l,n in(([(28,-14),(33,-20),(33,-28),(28,-34)],7,1),([(24,-20),(28,-28),(24,-35),(16,-40)],8,1),([(14,-24),(20,-32),(16,-38),(8,-42)],8,2),([(2,-27),(10,-32),(10,-38),(4,-43)],8,2),([(-6,-26),(2,-33),(3,-39),(0,-43)],8,2),([(-16,-23),(-10,-32),(-5,-38),(0,-43)],8,3),([(-24,-18),(-21,-28),(-13,-36),(-4,-42)],8,2),([(-27,-10),(-28,-20),(-24,-29),(-16,-37)],7,2),
      ([(0,-34),(-10,-29),(-20,-22),(-27,-6)],8,2),([(2,-34),(-6,-28),(-14,-22),(-24,-12)],6,3),([(2,-34),(14,-30),(24,-22),(31,-8)],8,1),([(-28,-10),(-31,-2),(-29.6,8),(-31,16)],3.2,2),([(31,-8),(34.4,2),(32,12),(33.6,20)],3.2,1)): s.mecha(p,l,n)
def tras_rabo(s):
    for p,l,n in(([(22,-38),(40,-46),(52,-30),(50,-6)],13,1),([(22,-38),(38,-42),(46,-24),(42,4)],12,2),([(22,-38),(36,-36),(40,-18),(48,8)],9,1)): s.mecha(p,l,n)
    s.T.pinta(s.T.mask([(19,-42),(26,-45),(30,-39),(24,-34)]),PANO['verde'][3])
def palha_l(s):
    T=s.T; r=hexs('#4A3022','#82592E','#B98A42','#D8B062','#ECD08A'); _nuca(s); m=T.mask([(-26,-20),(-24,-38),(-16,-48),(-4,-46),(8,-49),(22,-45),(28,-36),(30,-20)]); _luzpano(s,m,r,2,32); f=T.mask([(-27,-18),(-26,-27),(29,-27),(31,-18)])&m; T.pinta(f,PANO['terra'][1])
    a=T.mask([(-56,-13),(-44,-20),(-20,-22),(4,-20.6),(28,-22),(48,-21),(60,-15),(46,-14),(26,-13.4),(0,-14),(-24,-13.4),(-42,-12)]); _luzpano(s,a,r,2,62); T.pinta(a&~np.roll(a,-2,0),r[1]); T.traco([(-46,-17),(-20,-18.6),(4,-17.6),(28,-18.6),(50,-17.4)],r[1],None,a)
def rabo_l(s):
    T=s.T; T.pinta(T.mask([(-22,-22),(-25,-30),(-14,-39),(4,-42),(20,-38),(30,-28),(32,-13),(27,1),(18,11),(11,11),(9,-5),(3,-9),(-3,-7),(-4,2),(-8,2),(-9,-12),(-15,-20)]),s.pal[2])
    for p,l,n in(([(16,8),(24,-4),(28,-16),(28,-28)],8,1),([(12,2),(20,-10),(24,-22),(28,-30)],8,1),([(6,-10),(14,-20),(22,-26),(28,-31)],8,2),([(-4,-6),(4,-20),(14,-30),(26,-33)],8,2),([(-9,-10),(-4,-24),(8,-34),(24,-36)],8,2),([(-14,-20),(-8,-32),(6,-39),(22,-38)],8,2),([(-22,-23),(-18,-34),(-4,-41),(14,-41)],7,3),([(-7,-6),(-10,3),(-8,12),(-9.6,18)],3,2)): s.mecha(p,l,n)
def tras_rabo_l(s):
    for p,l,n in(([(26,-32),(46,-42),(58,-24),(54,2)],13,1),([(26,-32),(44,-36),(50,-16),(46,14)],12,2),([(26,-32),(40,-30),(43,-8),(52,16)],9,1)): s.mecha(p,l,n)
    s.T.pinta(s.T.mask([(26,-36),(33,-38),(36,-31),(29,-27)]),PANO['verde'][3])

_ROUPA_LADO.update(
 estoquista_a=_lc('creme',extra=lambda c:c.pano([(38.6,45),(42,43),(43,52),(42.4,62),(43,76),(36.4,76),(35.4,62),(35,54)],'verde',0)),
 estoquista_b=_lc('terra','longa',gola='terra',extra=_x_suspensorio))
registra('estoquista_a',cabeca=CABECA['estoquista_a'],
 corpo=dict(skin='rosada',hair='acaju',iris='#4A5A3A',top='creme',baixo='verde',pants='brown',shoe='shoe',sleeve='short',kind='colete',larg=.84,ombro=12.2,alt=.88,membro=.84,batom='#A85048',sobr=0,bolinha='#4E8A62',cinto='leitor',cintura=.13),
 medida=dict(y0=16,boca=(16,6,9),bl=16,fio='onda',batom=True,traco=dict(sardas=True)),
 rosto=dict(pele='rosada',cabelo='acaju',iris='#6A7A4A',fem=1,sardas=1,sob=2.4,maxilar=-2,queixo=35,nariz=-1.4,labio='#A8453E',frente=cab_rabo,tras=tras_rabo,frente_lado=rabo_l,tras_lado=tras_rabo_l,roupa=_r('estoquista_a',r_estoquista_a),corpo=(.84,1.)))
registra('estoquista_b',cabeca=CABECA['estoquista_b'],
 corpo=dict(skin='tan',hair='black',iris='#2A1812',top='xadrez',pants='slate',shoe='brown',sleeve='long',kind='suspensorio',larg=1.0,ombro=15.,alt=1.08,xadrez='#2A1A16',chapeu='palha',cinto='tablet'),
 medida=dict(y0=16,boca=(17,9,11),bl=17,fio='onda',dx={'frente':3,'costas':3,'3q_costas':3,'lado':4},traco=dict(sobr_forte=True)),
 rosto=dict(pele='browns',cabelo='preto',barba='bigode',barba_cor='barba_preta',iris='#2E1A12',sob=4.,rugas=.5,larg=1,maxilar=2,queixo=37,nariz=1,teto=-10.4,frente=palha,frente_lado=palha_l,roupa=_r('estoquista_b',r_estoquista_b)))
