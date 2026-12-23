"""Mãe e criança."""
import numpy as np
from rosto_traco import hexs
from rosto_gente import DOBRAS,PANO,_braco_dir,_braco_esq
from rosto_elenco import _afro,_lc,_luzpano,_r
from gente_grades_apoio import J
from rosto_elenco import _ROUPA_LADO
from gente_elenco import registra
FICHAS=[
 {'id': 'mae', 'nome': 'mãe', 'resumo': 'mãe com capa de chuva', 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'crianca', 'nome': 'criança', 'resumo': "criança com capuz de dinossauro (capuz='baixo' mostra os cachos)", 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
]

# corpo inteiro: a cabeça
CM=""".......HyHHyHHH
.....HyHHyHHyHHHh
....yHhyHHhHHyHhHh
..HyHHyHhyHHhHHyHhh
.HyHhHHyHHhyHHhHHhhh"""
CABECA={}      # as gradinhas do corpo inteiro (letras em gente_grades.py)
CABECA['mae']={'frente':J(CM,""".HHyHHhSSSSShHyHhHhh
HyHhHSSSSSSSShHHhhhhh
HHyHSSSSSSSSSSHhHhhhh
yHhHSSSSSSSSSSshHhhhh
HHyhSSSSSSSSSSshhHhhh
HhHSbbbSSSSbbbshhhhhh
HyHSwikSSSSwiksshhhhh
HHhSSSSSsSSSSSsdhHhhh
.HHSrSSSsSSSrSssdhhhh
.hHSSSSSrdSSSSsdhhhh
..hhSSSSSSSSSssdhhh
...hSSSrrrrSSssdhh
....sSSSrrSSSssd
.....sSSSSSSssd
.....sSSSSSssd
......sSSSssd"""),'lado':"""
.......HyHHyHHH
.....HyHHyHHyHHHh
...HyHhyHHhHHyHhHHh
..yHHyHhyHHhHHyHhHhh
.HyHhHHyHHhyHHhHHhhhh
.HHhSShHyHHhHHyHhHhhh
..hSSSSShHyHhyHHhhhhhh
...SSSSSShHHyHhHHhhhhh
...SSSSSShyHhHHyHhhhhh
...SSSSSSSHHyHhHhHhhhh
...bbbSSSShHhHHyHhhhhh
...SikSSSSsHyHhHHhhhhh
..SSSSSSSssHHhyHhHhhh
.SSSSrrSSssdHHhHhhhhh
..sSSSSSSssdhHyHhhhh
...SSSSSSsssdhhHhhh
...rrrSSSssdd.hhh
...srSSSSssd
...SSSSSSsd
...sSSSSsd
....SSSs
""",'costas':J(CM,""".HHyHHhyHHhHHyHhHhh
HyHhHyHHhyHHhHHhhhhhh
HHyHHhHHyHhHHyHhHhhhh
yHhHyHHhHHyHHhHHhHhhh
HHyHhHHyHhHHyHhHHhhhh
HhHHyHHhHHyHhHhhHhhhh
HyHhHHyHHhHHyHHhhhhhh
HHhHyHhHHyHhHhHhHhhhh
.HHyHHhHHhHHhHhhhhhh
.hHhHHyHhHHhHhhhhhh
..hhHhHHhHhhHhhhhh
....hhhHhhhhhhhh
.....SSssssddd
.....SSssssddd""")}
CABECA['crianca']={'frente':"""
......n..nN...N
.....nPPnNNPPnNN
...YYffPPPPPffPPN
...YPfDPPPPPfDPQQ.n
..YYPPPPPPPPPPPQQNN
.YYPPQQQQQQQPPPQQQ
.YPPQHyHHyHhQPPPQQ
.YPQHyHHyHHyhQPPQQ
.YPQHHyHSHHhhhQPQQX
.PPQHSSSSSSSShQPQQX
.PPQSSSSSSSSSsQPQQX
.PPQSbbSSSbbSssQPQQ
.PPQSwkkSSwkkSsQPQQX
.PPQSwikSSwikSsQPQQX
.PPQSrSSSrSSrssQPQQ
.QPQSSSSSSSSSssQPQQ
..PQsSSSrrSSSsQPQQ
..QPQsSSSSSSsQPQQX
...QPQsssssdQPQQX
....QQQQQQQQQQQX
""",'lado':"""
........n.nN
......YPnNNNPnN
.....YYffPPPPPNNn
....YYPfDPPPPPPnNN
...YYPPPPPPPPPPPNN.n
...YPQQQQPPPPPPPPnnn
...PQyHHyQPPPPPPPQNNN
...QHyHHyHQPPPPPPQQ
...QHSSHyHhQPPPPPQQnn
...hSSSSHHhQPPPPPQQNNn
...SSSSSShhQPPPPPQQQ
...bbSSSSshQPPPPPQQQ
...SkkSSSssQPPPPQQQnn
...SikSSSssQPPPPQQQNN
..SSSSrrSSsQPPPPQQQ
..sSSSrrSSsQPPPQQQ
...rrSSSSssQPPPQQ
...SSSSSsdQPPQQQ
....SSssdQPPQQQ
......QQQQQQQ
""",'costas':"""
.........nn
......PYnNNPP
....PYYPPNPPPPQ
...YYPPPnnPPPPQQ
..YYPPPnnNNPPPPQQ
.YYPPPPPNNPPPPPQQQ
.YYPPPPPnnPPPPPQQQ
.YPPPPPnnNNPPPPPQQ
.YPPPPPPNNPPPPPQQQX
.YPPPPPPnnPPPPPQQQX
.PPPPPPnnNNPPPPQQQX
.PPPPPPPNNPPPPPQQQX
.PPPPPPPnnPPPPPQQQX
.PPPPPPnnNNPPPPQQQX
.QPPPPPPNNPPPPQQQX
.QPPPPPPnnPPPPQQQX
..PPPPPnnNNPPPQQQ
..QPPPPPNNPPPQQQX
...QPPPPPPPPQQQX
....QQQQQQQQQQX
"""}
CABECA['crianca']['3q_costas']=CABECA['crianca']['costas']      # o capuz fica como está

# close: roupa, cabelo e chapéu
def r_mae(c,v):
    T=c.T; cor='menta'; c.pano([(33.4,42),(36,37),(44,35),(53,37),(55.6,42),(50,46),(39,46)],cor,.36); _braco_dir(c,cor,'longa'); _braco_esq(c,cor,'longa'); c.pesco(4.6,46)
    m=c.pano([(38,40.6),(41,43.4),(44.4,44.6),(47.6,43.4),(51,40.6),(54,46),(53,76),(35,76),(35,46)],'creme',.04); y=T.yy-T.oy
    for n in(3,2,1,4): k=m&(np.abs(T.img-PANO['creme'][n]).sum(2)<1e-3)&((np.floor(y)%9)<3); T.img[k]=PANO['azulesc'][3 if n>2 else 2]
    c.pano([(38,38),(37.4,44),(39.6,52),(40.4,60),(40,76),(31,76),(30.6,60),(30,47),(33.6,41)],cor,-.02,[[(33,60),(35.6,62.4),(39,63.4)],[(33.6,69),(36,70),(39.4,68.6)]]); c.pano([(51,38),(51.6,44),(49.2,52),(48.4,60),(48.8,76),(58.6,76),(59.6,60),(60,47),(55.4,41)],cor,.14,[[(51.6,57),(54,59),(57.4,60)],[(50.6,69),(54,68),(57,66)]])
    c.pano([(38.4,37),(35.4,39),(33.6,42.6),(36.6,47.6),(39.4,49.6),(39.6,45),(38.6,41)],cor,-.2); c.pano([(50.4,37),(53.6,39),(55.2,42.6),(52.6,47.6),(49.8,49.6),(49.4,45),(50.2,41)],cor,.0)
    for y0 in(54,61): T.forma([(38,y0),(39.4,y0),(39.4,y0+1.4),(38,y0+1.4)],PANO[cor][0],suave=False)
def r_crianca(c,v):
    T=c.T; cor='amarelo'; _braco_dir(c,cor,'longa'); _braco_esq(c,cor,'longa'); c.pesco(4.6,46); c.pano([(38,39.4),(41,42.4),(44.4,43.4),(47.8,42.4),(51,39.4),(56,41),(60,47),(59.6,60),(60,76),(29.4,76),(30.4,60),(30,47),(34,41)],cor,.02,DOBRAS)
    c.pano([(36,38),(40,42),(44.6,44.6),(49,42),(53,38),(55,42.4),(51,47),(44.6,49.4),(38,47),(34,42.4)],cor,-.16); T.traco([(44.9,49.4),(45,60),(45,76)],PANO[cor][1],.5)
    for y in(54,62): T.forma([(45.8,y),(48,y),(48,y+2.2),(45.8,y+2.2)],hexs('#2C6A70')[0]); T.ponto(46.4,y+.6,hexs('#58A0A0')[0])
cab_mae=_afro([(-27,4),(-34,8),(-41,2),(-45,-12),(-43,-28),(-34,-42),(-18,-51),(3,-54),(22,-52),(38,-43),(47,-29),(49,-12),(45,3),(38,9),(32,5),(30.4,-3),(28,-12),(20,-18),(6,-21),(-8,-20),(-20,-16),(-25.6,-9)],6.2,4.4,21)
def tras_mae(s): s.cachos(s.T.mask([(-38,0),(-40,14),(-32,24),(-20,20),(20,20),(36,24),(44,14),(43,0)]),6.2,4.4,9)
def cab_crianca(s): s.cachos(s.T.mask([(-28,-2),(-33,-8),(-37,-20),(-34,-33),(-22,-42),(-4,-46),(14,-45),(30,-38),(39,-25),(40,-10),(36,0),(32,2),(30,-4),(27,-12),(20,-17),(6,-20),(-8,-19),(-20,-15),(-26,-9)]),6.,4.2,41)
def tras_dino(s):
    T=s.T; v=hexs('#3C6234','#7DA64C')
    if s.x.get('capuz','posto')!='posto':
        _luzpano(s,T.mask([(-30,48),(-37,36),(-31,25),(-14,20),(4,19),(24,20),(40,25),(46,36),(40,48)]),PANO['amarelo'],4,44,-.1); return
    for x,y,a in((-22,-52,-.5),(-4,-60,-.1),(15,-60,.2),(33,-51,.6),(47,-36,.9)): T.pinta(T.mask([(x-8,y+7),(x+a*8,y-8),(x+8,y+7)],False),v[1 if x<8 else 0])
    _luzpano(s,T.mask([(-22,44),(-38,30),(-46,8),(-47,-14),(-42,-34),(-28,-49),(-8,-57),(14,-57),(35,-48),(48,-32),(52,-12),(50,10),(43,30),(28,44)]),PANO['amarelo'],4,52,-.05)
    T.pinta(T.mask([(-18,42),(-34,26),(-40,8),(-40,-14),(-36,-32),(-22,-44),(4,-49),(28,-44),(42,-32),(45,-12),(44,10),(38,28),(24,42)]),PANO['amarelo'][0])
def frente_dino(s):
    cab_crianca(s); T=s.T
    if s.x.get('capuz','posto')!='posto': return
    m=T.mask([(-18,46),(-37,31),(-45,10),(-47,-12),(-42,-34),(-28,-49),(-8,-57),(14,-57),(35,-48),(48,-32),(52,-12),(50,10),(42,31),(24,46)])&~T.mask([(-8,37),(-24,27),(-34,8),(-36,-12),(-31,-28),(-18,-38),(4,-41),(24,-38),(37,-28),(42,-12),(40,8),(31,26),(14,37)]); _luzpano(s,m,PANO['amarelo'],4,50,.02); k=m&~np.roll(m,1,0)&(T.yy<T.tr([(0,-38)])[0][1]+0)
    T.pinta(m&T.mask([(-9,39),(-26,28.4),(-36,9),(-38,-12),(-33,-29.6),(-19,-40),(4,-43),(25,-40),(39,-29.6),(44,-12),(42,9),(33,28),(15,39)]),PANO['amarelo'][1])
    for x in(-15,23): T.pinta(T.mask([(x-5,-50),(x,-55.4),(x+5,-50),(x,-44.6)]),hexs('#EFE7CB')[0]); T.pinta(T.mask([(x-2.6,-49.6),(x,-52.4),(x+2.6,-49.6),(x,-46.8)]),hexs('#1A1B21')[0]); T.ponto(x-1.4,-51,hexs('#EFE7CB')[0])
mae_l=_afro([(-22,-17),(-32,-24),(-34,-38),(-22,-50),(0,-55),(24,-51),(41,-38),(47,-18),(43,4),(34,18),(20,22),(11,17),(10,6),(9,-5),(3,-10),(-3,-9),(-7,-7),(-9,-12),(-14,-17)],6.2,4.4,21)
crianca_l=_afro([(-22,-16),(-30,-22),(-30,-34),(-18,-43),(2,-47),(20,-43),(33,-32),(37,-16),(33,0),(26,10),(18,14),(12,13),(9,-6),(3,-10),(-3,-8),(-4,1),(-8,0),(-9,-10),(-14,-15)],6.,4.2,41)
def dino_l(s):
    crianca_l(s); T=s.T
    if s.x.get('capuz','posto')!='posto': return
    m=T.mask([(-10,44),(-17,30),(-18,14),(-20,-2),(-26,-20),(-32,-34),(-22,-48),(2,-56),(26,-51),(42,-34),(47,-12),(42,12),(32,30),(24,44)])&~T.mask([(-60,60),(-12,40),(-8,24),(-11,0),(-16,-16),(-24,-30),(-60,-30)]); _luzpano(s,m,PANO['amarelo'],4,46); T.traco([(-24,-31),(-17,-16),(-12,0),(-9,22),(-12,38)],PANO['amarelo'][1],2.4,m); T.pinta(T.mask([(0,-45),(5,-50.4),(10,-45),(5,-39.6)]),hexs('#EFE7CB')[0]); T.pinta(T.mask([(1.6,-45),(4.4,-48),(7,-45),(4.4,-42)]),hexs('#1A1B21')[0])
def tras_dino_l(s):
    T=s.T; v=hexs('#3C6234','#7DA64C')
    if s.x.get('capuz','posto')!='posto': _luzpano(s,T.mask([(0,36),(8,18),(30,10),(48,20),(46,38)]),PANO['amarelo'],20,34); return
    for x,y,dx,dy in((-2,-54,-2,-10),(18,-52,4,-10),(35,-41,9,-7),(45,-22,11,-2),(46,0,11,3)): T.pinta(T.mask([(x-7*abs(dy)/10,y-7*abs(dx)/11+2),(x+dx,y+dy),(x+7*abs(dy)/10,y+7*abs(dx)/11+2)],False),v[1 if T.e*x<14 else 0])

_ROUPA_LADO.update(
 mae=_lc('menta','longa',dentro='creme',cap=True),
 crianca=_lc('amarelo','longa',gola='amarelo'))
registra('mae',cabeca=CABECA['mae'],
 corpo=dict(skin='escura',hair='escuro',iris='#1C1010',top='capa',baixo='white',pants='pants',shoe='sneak',sleeve='long',kind='capa',larg=.96,ombro=13.2,alt=.95,membro=.95,batom='#8E3430',sobr=0,listra='#3A4A6A'),
 medida=dict(y0=16,boca=(16,7,10),bl=16,fio='cacho',dx={k:1 for k in('frente','lado','costas','3q_costas')},batom=True),
 rosto=dict(pele='escura',cabelo='cacheado2',iris='#2A1610',fem=1,sob=2.8,maxilar=-1.5,queixo=35,labio='#9A3A40',nariz=0,frente=cab_mae,tras=tras_mae,frente_lado=mae_l,roupa=_r('mae',r_mae),corpo=(.88,1.)))
registra('crianca',cabeca=CABECA['crianca'],
 corpo=dict(skin='escura',hair='escuro',iris='#1C1010',top='amarelo',pants='slate',shoe='petroleo',sleeve='long',kind='capinha',larg=.70,ombro=8.6,alt=.58,membro=.72,dino='dino',cap='amarelo'),
 medida=dict(y0=17,boca=(16,8,9),bl=16,fio='cacho',olho2=True,dx={'lado':1}),
 rosto=dict(pele='escura',cabelo='cacheado2',iris='#2A1610',crianca=1,sob=2.,sob_y=1.4,maxilar=1.5,queixo=29.5,nariz=-2.6,larg=1,labio='#8E4038',frente=frente_dino,tras=tras_dino,frente_lado=dino_l,tras_lado=tras_dino_l,roupa=_r('crianca',r_crianca),corpo=(.60,.72),olho=1.12))
