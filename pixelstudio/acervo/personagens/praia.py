"""Gente de praia: o apressado, de camisa florida, e o vendedor de coco. Pessoas inventadas.
Para andar de boia, de óculos escuros ou de coco na mão: acervo/objetos/vestir.py e na_mao_coco.py; as ações de praia estão em acervo/acoes/boia.py e coco.py."""
from gente_cores import PANO,cabelo
from gente_elenco import registra
from gente_grades_apoio import J,NUCA
from gente_tela import rampa
from gente_veste import estampa,no_rosto
from rosto_elenco import _ROUPA_LADO,_bib,_lados,_lc,_r,_x_avental,camisa
from acervo.personagens.estoque import CP,_tres_quartos_b,palha,palha_l
FICHAS=[
 {'id':'apressado','resumo':'homem de uns 28 anos, magro, topete e camisa florida; prestativo','canal':'livre','vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'vendedor_coco','nome':'vendedor de coco','resumo':'homem de uns 55 anos, chapéu de palha, camiseta amarela e avental','canal':'livre','vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
]
# panos: cinco tons, da sombra à luz -----------------------------------------------------------------------------------------------
MAR=('#0C2A30','#155058','#237F82','#3FAAA2','#7CCFBE')
rampa('petala','#3A3634','#8C8274','#D2C6AA','#F2EAD2','#FFFBEC'); rampa('miolo','#4A2A12','#9A5E1C','#D89A2C','#F4C84C','#FCE48C'); rampa('folha','#07191E','#0C3238','#134C50','#1F6664','#3A8478')
rampa('caqui','#2C2220','#5A4634','#8E7250','#B89A6C','#D8BE8E'); rampa('sol','#4A2E14','#94661C','#D09A2A','#F0C444','#FAE284'); rampa('brim','#0E1420','#1A2536','#2A3A50','#3E526A','#5E748A'); rampa('lona_clara','#4A444E','#8A8286','#C0B8AC','#E4DCCA','#F8F2E2')
cabelo('mel','#1C0F0C','#3A2015','#64381E','#96592C','#C48646')
cabelo('grisalho_claro','#3A3640','#65606A','#968F8E','#C2BBB0','#E4DED0')

# a camisa: flores de hibisco. p = pétala, m = miolo, f = folha
FLOR=('.....p......','....ppp.....','.pp.ppp.pp..','.pppPmPppp..','..ppmmmpp.f.','...pPmPp.fff','..ppp.ppp.f.','..pp...pp...','............')
FLORZINHA=('..p...','.pmp..','..p.f.','....ff','......')
estampa('florida',MAR,(FLORZINHA,7,6),(FLOR,16,11),{'p':'petala','P':'petala','m':'miolo','f':'folha'})
# ---- apressado: cabeça do corpo inteiro (letras em gente_grades.py)
CABECA={}
CABECA['apressado']={'frente':"""
....yyyHyH
..yyHHyHHyHHh
.yHHyHHyHHHyHHh
.HyHHyHHHHHHHHhh
.hHHyHHHHHHHHHhh
..hHHHHHhHHHHHhh
...hhHhsshhHHhhh
..hSSSSSSSSshhhh
..hSSSSSSSSSshhh
..hSSSSSSSSSsshh
..SbbbSSSSbbbssh
..SwikSSSSwiksdsd
..SSSSSsSSSSSsdsd
..SSSSSsSSSSSssdd
..SrSSSrdSSSrsdd
...SSSSSSSSSssd
...sSSrrrrSSsdd
...sSSSSSSSSssd
....sSSSSSSssd
.....sSSSSssd
......sssdd
""",'lado':"""
...yyyHyHH
..yHHyHHyHHHh
.yHHyHHyHHHHHHhh
.HyHHyHHHHHHHHhhh
.hHHHHHHHHHHHHhhh
..hhHHHHHHHHHhhhhh
...SshhHHHHHhhhhhh
..SSSSShHHHHhhhhh
..SSSSSShHHhhhhhh
..SSSSSSShHhhhhh
..bbbSSSSshhhhhh
..SikSSSSssSdhhh
.SSSSSSSSssSsdhh
SSSSSSSSssSddhh
.sSSrSSSsssddh
..SSSSSSSsssd
..rrrSSSSssd
..sSSSSSSsd
...SSSSSSd
...sSSSsd
....sss
""",'costas':J(""".....yHyHyHH
...yHHyHHyHHHh
..yHHyHHHyHHHHhh
..HyHHyHHHHHHHhh
..HHyHHHyHHHHhhh
..HyHHHyHHHHHhhh
..hHHyHHHHHHhhhh
..hHHHHyHHHHhhhh
..hHhHHHHhHhhhhh
..hhHhHHHhHhhhhh
.SshHhHhhHhhhhsd
.SshhhhhhhhhhhsD
.dshhhhhhhhhhhdd
...Sshhhhhhhsd
....SSssssssdd""".replace('D','d'),NUCA)}
# ---- vendedor: o chapéu é o do estoquista B; o rosto parte do fornecedor
CABECA['vendedor_coco']={'frente':J(CP,""".....ssssssssssshhh
.....HsssssssssshHh
.....SbbbSSSSbbbshh
.....SwikSSSSwiksdsd
.....sSSSSsSSSSssdsd
.....SSSSSsSSSSSssdd
.....SrSrSrdSrSrsdd
......SbBBBBBbSssd
......bBbrrrbBbssd
......BbBBBBBbBssd
.......bBBBBBbssd
.......sbBBBbsssd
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
......ssSSShHhHhhhhhhh
......bbbSSSSshHhhhhhh
......SikSSSSssSdhhhh
.....SSSSSSSssSsdhhhh
....SSSSrSSSssSddhhh
.....sSSrSSbssssddhd
.....bBBBbSBBssssd
.....rrbBBBBBBssdd
.....bBBBBBBBsssd
......BBBBBBsssd
......bBBBbssssd
.......bbbsssd
........sss
""",'costas':J(CP,""".....HhHHhHhhhhhhh
.....hHhHHhHhhhhhh
....SshHhHhhhhhhhsd
....Sshhhhhhhhhhhsd
....dshhhhhhhhhhhdd
......Sshhhhhhhhd
.......SSsssssddd
.......SSsssssddd
.......SSsssssddd
.......SSsssssddd""")}
CABECA['vendedor_coco']['3q_costas']=_tres_quartos_b(CABECA['vendedor_coco']['costas'])
# close: cabelo e roupa --------------------------------------------------------------------------------------------------------------
def topete(s):
    """Topete alto, penteado para cima e para o lado: testa à mostra, laterais curtas, massa em mechas grandes."""
    T=s.T; _lados(s); T.pinta(T.mask([(-27.4,-8),(-30.4,-19),(-30,-31),(-31,-44),(-25,-55),(-11,-61),(6,-60.6),(20,-55),(30,-45),(35.4,-32),(35.6,-16),(31.6,-8),(29.4,-18),(25,-26),(14,-29.6),(0,-29),(-12,-27),(-21,-24),(-25.6,-16)]),s.pal[1])
    for p,l,n in(([(31,-10),(34,-20),(32,-32),(27,-40)],6,1),([(28,-20),(32,-30),(28,-42),(17,-51)],8,1),([(22,-26),(27,-36),(22,-47),(9,-55)],9,1),([(13,-28.4),(20,-38),(14,-49),(1,-57)],9,2),([(4,-28.4),(11,-38),(5,-49),(-8,-56)],9,2),([(-5,-27.6),(1,-39),(-5,-51),(-18,-57)],9,2),([(-13,-26),(-9,-38),(-14,-49),(-26,-51)],9,3),([(-20,-23),(-19,-34),(-23,-43),(-30.4,-43)],8,3),([(-26,-14),(-28,-22),(-28,-30),(-30,-34)],5,2)): s.mecha(p,l,n)
    for p in([(-9,-28),(-4,-38),(-9,-47),(-19,-51)],[(8,-30),(15,-39),(9,-50),(-3,-57)]): T.traco(p,s.pal[4],None,T.m)
def topete_l(s):
    T=s.T; T.pinta(T.mask([(-22,-20),(-29,-30),(-30,-41),(-22,-51),(-8,-56),(8,-54),(22,-46),(31,-33),(33,-15),(29,0),(23,9),(16,12),(11,10),(9,-5),(3,-9),(-3,-8),(-5,-2),(-9,-3),(-9,-12),(-14,-19)]),s.pal[1])
    for p,l,n in(([(15,8),(24,-4),(28,-18),(25,-32)],8,1),([(11,0),(19,-12),(22,-24),(18,-36)],8,1),([(4,-10),(14,-18),(20,-30),(14,-42)],8,1),([(-4,-6),(4,-18),(16,-30),(26,-36)],8,1),([(-9,-12),(0,-24),(12,-36),(24,-41)],9,2),([(-14,-19),(-8,-32),(4,-44),(16,-47)],9,2),([(-20,-20),(-20,-34),(-10,-47),(4,-52)],9,3),([(-23,-22),(-28,-34),(-23,-46),(-11,-53)],7,2)): s.mecha(p,l,n)
    T.traco([(-18,-23),(-19,-35),(-10,-47),(3,-51)],s.pal[4],None,T.m)
def r_apressado(c,v):
    camisa(c,'florida',larg=4.8); T=c.T; m=T.m.copy(); no_rosto(T,m,'florida',(T.ox,T.oy),T.z); T.traco([(44.7,47.6),(44.8,56),(44.8,76)],PANO['florida'][0],.3)
def _apressado_l(c):
    _lc('florida',gola='florida')(c); T=c.T; no_rosto(T,T.m.copy(),'florida',(T.ox,T.oy),T.z)
_ROUPA_LADO['apressado']=_apressado_l
def r_vendedor(c,v):
    """Camiseta e avental de amarrar no pescoço: uma tira só, para não virar macacão."""
    camisa(c,'sol',gola=False,botao=False,larg=5.4); T=c.T; P=PANO['lona_clara']
    c.pano([(38.2,40),(39.8,39.4),(39.4,48),(38.8,55),(37.,55),(37.4,48)],'lona_clara',.02); c.pano([(49.6,39.4),(51.4,40),(52,48),(52.4,55),(50.4,55),(50,48)],'lona_clara',.16); _bib(c,'lona_clara',54)
    T.traco([(38.6,63),(44.4,63.6),(50.4,63)],P[1],.45); T.traco([(38.6,63),(38.8,72),(50.2,72),(50.4,63)],P[1])
_ROUPA_LADO['vendedor_coco']=_lc('sol',extra=_x_avental('lona_clara'))
registra('apressado',cabeca=CABECA['apressado'],
 corpo=dict(skin='rosada',hair='mel',iris='#4A3218',top='florida',manga='florida_m',pants='caqui',shoe='sneak',sleeve='short',kind='camisa',larg=.88,ombro=13.2,alt=1.05,membro=.84),
 medida=dict(y0=16,boca=(16,6,9),bl=16,fio='onda'),
 rosto=dict(pele='rosada',cabelo='mel',iris='#6A4A22',sob=3.9,maxilar=-.6,queixo=37.4,nariz=.8,larg=-.8,sombra_barba=1,frente=topete,frente_lado=topete_l,roupa=_r('apressado',r_apressado),corpo=(.88,1.)))
registra('vendedor_coco',cabeca=CABECA['vendedor_coco'],
 corpo=dict(skin='tan',hair='prata',iris='#2A1812',top='sol',baixo='lona_clara',pants='brim',shoe='brown',sleeve='short',kind='avental',larg=1.06,ombro=14.4,alt=.98,membro=1.04,chapeu='palha'),
 medida=dict(y0=16,boca=(17,9,11),bl=16,fio='onda',dx={'frente':3,'costas':3,'3q_costas':3,'lado':4}),
 rosto=dict(pele='tan',cabelo='grisalho_claro',barba='cavanhaque',barba_cor='grisalho_claro',iris='#3A2218',sob=3.6,sob_cor=('#65606A','#968F8E','#C2BBB0'),rugas=.8,larg=1.4,maxilar=2.4,queixo=37,nariz=1.4,teto=-10.4,frente=palha,frente_lado=palha_l,roupa=_r('vendedor_coco',r_vendedor),corpo=(1.02,1.)))
