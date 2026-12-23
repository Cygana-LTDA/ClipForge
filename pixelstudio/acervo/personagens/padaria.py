"""Dona da padaria e fornecedor."""
import numpy as np
from rosto_traco import hexs
from rosto_gente import PANO
from rosto_elenco import _bib,_lc,_luzpano,_r,_x_avental,bone,bone_l,camisa
from gente_grades_apoio import BC,BF,BL,J,NUCA
from rosto_elenco import _ROUPA_LADO
from rosto_gente import GENTE
from gente_elenco import registra
FICHAS=[
 {'id': 'padeira', 'resumo': 'dona de padaria, avental e lenço', 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'fornecedor', 'resumo': 'entregador de boné; três cores de roupa (cor=0, 1, 2)', 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
]

# corpo inteiro: a cabeça
CABECA={}      # as gradinhas do corpo inteiro (letras em gente_grades.py)
CABECA['padeira']={'frente':"""
........yHHh
......yHyHHHh
......HHHHhhh
....PYYPPYPPPQ
..YPYYmPYYPmPPQQ
..YmYYPPYmPPPPQQ
.yHPYYPmPPPPmPQhh
.HHyHPPPPPPPHHhhh
.HySSSSSSSSSSHhhh
.HhSSSSSSSSSSshhh
.hSbbbSSSSbbbsshh
.hSwikSSSSwikssdhd
.SSssSSsSSSssSsdsd
.SSSSSSsSSSSSssdd
.SSrrSSrdSSrrsssd
.SSSsSSSSSSsSsssd
..SSSrrrrrSSSssd
..sSSSrrrSSSssdd
...sSSSSSSSsssd
....sSSSSSsssd
......ssssdd
""",'lado':"""
............yHHh
...........yHyHHh
.......PYPPPHHHhh
....PYYPPYmPPPQhh
...YPmYPPYPPPmQQ
..PYPYPPmPPPPPPQQ
..PmYPPYPPPmPPPQQ
..HHySHyHPPPPmPPQQ
..HSSSSSHyHHPPPQQh
..SSSSSSHHHHHhhhhh
..bbSSSSSHhHhhhhhh
..SikSSSSssSdhhhh
.SSSSSSSSsSsdhhhh
SSSSrrSSSssSddhh
.sSSrrSSSsssdddd
..SSSsSSSSsssdd
..rrrSSSSSssdd
..srSSSSSsssd
..SSSSSSsssd
..sSSSSsssd
....ssssdd
""",'costas':"""
.......yHHh
......yHyHHh
......HHHHhhh
....PYYhhhhPPQ
..YPYYmPYYPmPPQQ
..YmYYPPYmPPPPQQ
.YPYPYPmPPPPmPPQQ
.PYmPPYPPmPPPPPQQ
.HyPPPPPPPPPmPQhh
.HHyHPmPPPPPQhhhh
.hHyHHyHPPHHhhhhh
.SshHHHHHyHHHhhsd
.SshhHHHHHHhhhhsd
.dshhhHHhhhhhhhdd
...sshhhhhhhhsd
....SSshhhhssd
....SSsssssddd
....SSsssssddd
"""}
CABECA['fornecedor']={'frente':J(BF,""".XXXXXXXXXXXQhhhh
..hsssssssssshhhh
..SbbbSSSSbbbsshh
..SwikSSSSwiksdsd
..SSSSSsSSSSSsdsd
..SSSSSsSSSSSssdd
..sSrSSrdSSrSsdd
...ssSSSSSsssssd
...sssrrrrsssdd
...ssSSSSSssssd
....ssssssssdd
....ssssssssd
.....sssddd"""),'lado':J(BL,"""...XXXXXsHhhhhhhhhhh
....ssSSShhhhhhhhhh
....bbbSSSshhhhhhhh
....SikSSSssSdhhhhh
...SSSSSSSsSsdhhhh
..SSSSrSSSsSddhhh
...sSSrSSSsssddhd
....sSSSSssssddd
....rrrSsssssdd
....sSsssssssd
....sssssssd
....ssssssd
.....ssss"""),'costas':J(BC,"""..hHHHHhHHHhhhhh
..HhHHhHHhHhhhhh
.SshHhHHHhhhhhhsd
.SshhHhhhhhhhhhsd
.dshhhhhhhhhhhhdd
...Sshhhhhhhhhd
...SSsshhhhhsdd""",NUCA)}

# close: roupa, cabelo e chapéu
def r_padeira(c,v):
    camisa(c,'mostarda',gola=False,botao=False,larg=5.4); c.pano([(35.4,41),(38,40),(38.6,48),(39,54),(36.4,54.6),(35.4,48)],'white',-.05); c.pano([(51,40),(53.6,41),(53.8,48),(52.6,54.6),(50,54),(50.6,48)],'white',.1); _bib(c,'white')
    c.T.traco([(39,62.4),(44.4,63),(49.8,62.4)],PANO['white'][1],.35); c.T.traco([(39,62.4),(39.4,70),(44,71),(49.4,70),(49.8,62.4)],PANO['white'][1])
def r_fornecedor(cor):
    def f(c,v): camisa(c,cor); c.pano([(49.6,51.6),(55.4,51.6),(55.4,57.4),(52.5,58.6),(49.6,57.4)],cor,.18,suave=False); c.T.traco([(49.6,52.9),(55.4,52.9)],PANO[cor][1]); c.T.traco([(52,50),(52,53.4)],PANO['azulesc'][3],.5)
    return f
def lenco(s):
    T=s.T; r=PANO['creme']; _tufos=[([(-6,-24),(-18,-22),(-25,-17),(-28,-8)],6,2),([(2,-24),(12,-22),(22,-18),(28,-9)],6,1),([(30,-18),(34,-12),(33,-4),(31,1)],5,1)]
    m=T.mask([(-28,-4),(-30,-14),(-24,-24),(2,-27),(28,-24),(35,-14),(33,0),(30,1),(29,-9),(20,-17),(8,-20.4),(1,-21.6),(-6,-20.4),(-18,-16.4),(-25.4,-9)]); T.pinta(m,s.pal[2])
    for p,l,n in _tufos: s.mecha(p,l,n)
    m=T.mask([(-31,-13),(-32.6,-24),(-27,-35),(-14,-42.6),(3,-45),(20,-42.6),(32,-35),(38,-23),(37,-10),(32,-16),(20,-22),(2,-25.4),(-14,-22.6),(-26,-17)]); _luzpano(s,m,r,3,42,.06); T.pinta(m&~np.roll(m,-2,0),r[1])
    for j,y in enumerate(range(-43,-10,8)):
        for x in range(-34,42,9):
            q=T.mask([(x+j%2*4.5-1.6,y-1.6),(x+j%2*4.5+1.6,y-1.6),(x+j%2*4.5+1.6,y+1.6),(x+j%2*4.5-1.6,y+1.6)]); b=T.xx>T.tr([(16,0)])[0][0]; T.pinta(q&~b,hexs('#C2503F')[0],m); T.pinta(q&b,hexs('#8A3030')[0],m)
def coque(s):
    T=s.T; m=T.mask([(-10,-42),(-13,-51),(-8,-59),(3,-62),(14,-59),(19,-51),(16,-42)]); T.pinta(m,s.pal[2])
    for p,l,n in(([(16,-46),(15,-56),(5,-60),(-4,-58)],5,1),([(-8,-46),(-8,-55),(0,-58),(8,-55)],5,3),([(-4,-44),(2,-52),(10,-52),(13,-46)],5,2)): s.mecha(p,l,n)
def lenco_l(s):
    T=s.T; r=PANO['creme']; m=T.mask([(-26,-20),(-20,-27),(0,-28),(20,-22),(28,-8),(22,8),(14,12),(10,-6),(3,-10),(-3,-8),(-4,0),(-8,-2),(-11,-12)]); T.pinta(m,s.pal[2])
    for p,l,n in(([(-8,-26),(-18,-24),(-25,-17)],6,3),([(0,-26),(-8,-20),(-9,-10),(-6,-1)],6,2),([(20,-14),(24,-4),(19,8)],8,1)): s.mecha(p,l,n)
    m=T.mask([(-27,-24),(-22,-36),(-8,-44),(8,-45),(24,-38),(33,-24),(33,-8),(27,2),(20,-6),(8,-18),(-8,-26),(-20,-26)]); _luzpano(s,m,r,2,38,.04); T.pinta(m&~np.roll(m,-2,0),r[1])
    for j,y in enumerate(range(-42,0,8)):
        for x in range(-30,36,9): q=T.mask([(x+j%2*4.5-1.6,y-1.6),(x+j%2*4.5+1.6,y-1.6),(x+j%2*4.5+1.6,y+1.6),(x+j%2*4.5-1.6,y+1.6)]); T.pinta(q,hexs('#C2503F' if (T.e*x<10) else '#8A3030')[0],m)
def coque_l(s):
    T=s.T; m=T.mask([(10,-40),(10,-50),(18,-58),(30,-57),(37,-48),(35,-38),(26,-33)]); T.pinta(m,s.pal[2])
    for p,l,n in(([(34,-38),(35,-50),(26,-56),(16,-54)],5,1),([(12,-40),(14,-50),(22,-53),(30,-48)],5,2)): s.mecha(p,l,n)
def _forn(cor):
    f=r_fornecedor(cor); l=_lc(cor,gola=cor)
    return lambda c,v: l(c) if v=='lado' else f(c,v)

_ROUPA_LADO.update(padeira=_lc('mostarda',extra=_x_avental('white')))
registra('padeira',cabeca=CABECA['padeira'],
 corpo=dict(skin='tan',hair='prata',iris='#2A1812',top='mostarda',pants='tan',shoe='brown',sleeve='short',kind='vestido',baixo='white',larg=1.06,ombro=13.6,alt=.88,membro=1.06,quadril=1.1,batom='#A03C34',lenco='creme',bolinha='#B4402E',sobr=0),
 medida=dict(y0=16,boca=(16,6,9),bl=16,fio='onda',batom=True),
 rosto=dict(pele='browns',cabelo='grisalho',iris='#3A2218',sob_cor=('#2E2A34','#4E4852','#6A636A'),sob=2.6,fem=1,maxilar=1.5,larg=1,rugas=1,labio='#A8453E',nariz=0,frente=lenco,tras=coque,frente_lado=lenco_l,tras_lado=coque_l,roupa=_r('padeira',r_padeira),corpo=(.95,1.),riso=1.))
registra('fornecedor',cabeca=CABECA['fornecedor'],
 corpo=dict(skin='rosada',hair='castanho',iris='#2E1C14',top='claro',pants='slate',shoe='brown',sleeve='short',kind='camisa',larg=1.0,ombro=14.4,bone=True,cores=('claro','oliva','creme')),
 medida=dict(y0=16,boca=(16,6,9),bl=16,fio='onda',dx={'lado':1.5}),
 rosto=dict(pele='rosada',cabelo='castanho',iris='#3A2218',sob=3.,sombra_barba=1,cor='cinzac',teto=-10.2,frente=bone('roupa'),frente_lado=bone_l('roupa'),roupa=_forn('cinzac'),larg=.5,nariz=.6))
for v,cor in(('verde','musgo'),('bege','bege')): GENTE['fornecedor_'+v]=dict(GENTE['fornecedor'],cor=cor,roupa=_forn(cor))
