"""Florista, namorada e encanador."""
import numpy as np
from rosto_gente import DOBRAS,PANO,RED,_braco_dir,_braco_esq
from rosto_elenco import RED,_afro,_alcas,_bib,_gola,_lc,_paleto,_r,_x_avental,bone,bone_l,camisa
from gente_grades_apoio import BC,BF,BL,J,NUCA
from rosto_elenco import _ROUPA_LADO
from gente_elenco import registra
FICHAS=[
 {'id': 'florista', 'resumo': "florista de avental; roupa='paleto' para festa", 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'namorada', 'resumo': 'convidada de vestido', 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'encanador', 'resumo': "encanador de macacão; roupa='gravata' para festa", 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
]

# corpo inteiro: a cabeça
CN=""".....HHyHHHh
...HHyyHHHHHhh
..HHyyHHHHHHHHhh
.HHyyHHHHHHHHHhhh
.HyyHHHHHHHHHHHhhh"""
CABECA={}      # as gradinhas do corpo inteiro (letras em gente_grades.py)
CABECA['florista']={'frente':"""
......HyHHyHH
....HyHHyHHyHHh
..HyHHyHHhHHyHmmh
.HyHhHHyHHyHHmymmh
.HHyHHhHHyHHhHmmhhh
.HyHHhHyHHhHHyHhhhh
.HHhHyHHhHyHHhHhhhh
..HhSSShHSShHhhhhh
..hSSSSSSSSSShhhh
..hbbbSSSSbbbshhh
..SgggSSSSgggsshh
..gwikggggwikggsd
..SgggSsSSgggsdsd
..SrSSSsSSSrSssdd
..sSSSSrdSSSSsdd
...SSSSSSSSSssd
...SSSrrrrSSssd
...sSSSSSSSssd
....sSSSSSSsd
....sSSSSSssd
.....sSSSssd
""",'lado':"""
......HyHHyHH
....HyHHyHHyHHhh
..HyHHyHHhHHyHmmhhh
.HyHhHHyHHyHHmymmhhh
.HHyHHhHHyHHhHmmhHhhh
.HyHHhHyHHhHHyHhHhhhh
..HhHyHHhHyHHhHhhhhh
..hSShHyHhHHyHhhhhhh
..SSSSShHyHhHhhhhhh
..bbSSSSHhHhhhhhhh
..gggSSSshhhhhhhhh
.gSikgggggsSdhhhh
.SgggSSSssSsdhhhh
SSSSrSSSssSddhhh
.sSSrSSSsssddhd
..SSSSSSsssdd
..rrrSSSssdd
..sSSSSSSsd
..SSSSSSsd
..sSSSSsd
...SSSs
""",'costas':J(""".....HHyHHyH
...HHyHHyHHyHHh
..mmhHHyHHhHHyHhh
.mymmhHHyHHyHHhHhh
.HmmhHHhHHyHHhHyHhh
.HyHHhHyHHhHHyHhhhh
.HHhHyHHhHyHHhHhhhh
.HyHhHHyHhHHyHhhhhh
..hHyHhHHyHhHhhhhh
..HhHHhHyHhHhhhhh
..hHhHHhHhHhhhhh
.SshHhHhHhhhhhhsd
.SshhHhhhhhhhhhsd
.dshhhhhhhhhhhhdd
...Sshhhhhhhhhd
...SSsshhhhhsdd""",NUCA)}
CABECA['namorada']={'frente':J(CN,""".HyHHHHHHHHHHHhhhh
.HHHHHHHHHHHHHhhhh
.HHhHHhHHHhHHhhhhh
.HhSShSSSShSSshhhh
.HhSSSSSSSSSSshhhh
.HhbbbSSSSbbbshhhh
.HhwikSSSSwiksshhh
.HHSSSSsSSSSSsshhh
.HhSrSSsSSSrSsshhh
.HHSSSSrdSSSSsshhh
.HHsSSSSSSSSssdhhh
.HHhSSrrrrSSsdhhhh
.hHhsSSrrSSssdhhhh
..hhnsSSSSSsdnhhh
....n.sSSssd.n"""),'lado':"""
......HHyHHH
....HHyyHHHHHhh
..HHyyHHHHHHHHhhh
..HyyHHHHHHHHHHhhh
..yyHHHHHHHHHHHHhhh
..yHHHHHHHHHHHHHhhh
..HHHHHHyHHHHHHHhhh
..hHHhHHyHHHHHHHhhhh
..SShSSHHyHHHHHHhhhh
..SSSSSSHyHHHHHHhhhh
..bbbSSSHHyHHHHHhhhh
..SikSSSsHyHHHHHhhhh
.SSSSSSSsHHyHHHHhhhh
SSSSrrSSsHHyHHHHhhh
.sSSSSSSsHHHyHHHhhh
..SSSSSSssHHyHHhhhh
..rrrSSSssHHHHHhhh
..srSSSSssHHHHhhh
..SSSSSSsdnhhhh
...SSSSsd.n
""",'costas':J(CN,""".HyHHHyHHHHHHHhhhh
.HHHHyHHHHHHHHhhhh
.HyHHyHHHHHHHhhhhh
.HHyHHHHHyHHHHhhhh
.HyHHHHHyHHHHhhhhh
.HHyHHHHHHHHHHhhhh
.HyHHHyHHHHHHhhhhh
.HHHHyHHHHyHHHhhhh
.HyHHHHHHHHHHhhhhh
.HHyHHHyHHHHHHhhhh
.HHHHHHHHHHHHhhhhh
.HyHHHHHHyHHHhhhhh
.hHHhHHHHhHHhhhhh
..hhnhhhhhhhhnhh""")}
CABECA['encanador']={'frente':J(BF,""".XXXXXXXXXXXXQhhh
.HsssssssssssHhhh
.SSbbbSSSSbbbsshh
.SSwikSSSSwikssdsd
.SSSSSSrrSSSSssdsd
.SSrSSrrrrSSrsssd
.SSSSSSrrdSSSsssd
.SSBBBBBBBBBBSssd
.SBBBBBBBBBBBBssd
.BBBbbrrrrbbBBBbd
.BbSSSSSSSSSsbbdd
..sSSSSSSSSSsssd
...sSSSSSSSsssd
.....sssssssd"""),'lado':J(BL,"""...XXXXXsHhhhhhhhhhh
....sSSSSHHhhhhhhhhh
....bbSSSSHHhhhhhhhh
....SikSSSssSdhhhhh
...rSSSSSSsSsdhhhh
.rrrrrSSSSsSddhhh
.srrSrSSSSsssddhd
...BBBBBSSSsssddd
..BBBBBBBSSsssdd
..BBbBBbBBSsssdd
...bSSSbBSSsssd
....SSSSSSsssd
....sSSSSsssd
.....ssssss"""),'costas':J(BC,"""..yHHHHhHHHhhhhh
..HyHHyHHhHhhhhh
.SshHhHHHhhhhhhsd
.SshhHhhhhhhhhhsd
.dssshhhhhhhhssdd
..SSssssssssssdd
...SSsssssssddd
...SSssssssssddd
...SSssssssssddd
...SSssssssssddd""")}

# close: roupa, cabelo e chapéu
def r_florista(c,v):
    camisa(c,'creme'); _alcas(c,'oliva'); _bib(c,'oliva',52.4); T=c.T; T.traco([(39.4,61),(44.4,61.6),(49.6,61)],PANO['oliva'][1],.4); T.traco([(39.4,61),(39.6,69),(49.4,69),(49.6,61)],PANO['oliva'][1])
    T.traco([(41.4,57.6),(41.6,62)],PANO['metal2'][3],.5); T.traco([(47.4,58),(47.2,62)],RED[3],.5)
def r_florista_paleto(c,v): r_florista(c,v); _paleto(c); _gola(c,'creme')
def r_encanador(c,v):
    camisa(c,'cinzac','longa'); T=c.T; _bib(c,'azulesc',54); c.pano([(34.6,41),(38,39.6),(39.6,48),(40.6,56),(37.4,56.6),(36,49)],'azulesc',-.05); c.pano([(51,39.6),(54.4,41),(53.4,49),(51.8,56.6),(48.6,56),(49.6,48)],'azulesc',.12)
    for x,s in((38.2,4),(49.6,3)): T.forma([(x,54.4),(x+2,54.4),(x+2,57),(x,57)],PANO['mostarda'][s],suave=False); T.ponto(x+1,55.6,PANO['mostarda'][1])
def r_encanador_gravata(c,v):
    r_encanador(c,v); T=c.T
    T.forma([(44.4,47.4),(40,44.8),(39.2,47.6),(40,50.6)],RED[3]); T.forma([(44.8,47.4),(49.4,44.8),(50.2,47.6),(49.4,50.6)],RED[2]); T.forma([(43.6,46),(45.8,46),(45.8,49),(43.6,49)],RED[4])
def r_namorada(c,v):
    T=c.T; cor='limao'; _braco_dir(c,cor); _braco_esq(c,cor); c.pesco(4.3,48); T.traco([(38,43.4),(41,44.4),(43.4,46)],c.S[2],.3); T.traco([(51,43.4),(48,44.4),(45.6,46)],c.S[1],.3)
    c.pano([(36.4,40.4),(38.6,45),(44.4,48.6),(50.2,45),(52.4,40.4),(56,41.4),(60,47),(59.4,60),(58,76),(31.4,76),(30.8,60),(30,47),(33.6,41.4)],cor,.02,DOBRAS[:4]); T.traco([(36.6,40.6),(38.8,45.2),(44.4,48.7),(50,45.2),(52.2,40.6)],PANO[cor][4],.45)
    T.traco([(33,66),(44,67.4),(56.6,66)],PANO[cor][1],.4)
def cab_florista(s):
    s.cachos(s.T.mask([(-28,0),(-33,-6),(-37,-18),(-35,-31),(-27,-41),(-12,-47),(4,-49),(20,-47),(33,-39),(40,-27),(40,-12),(36,-1),(32,3),(30,-3),(28.6,-11),(24,-14),(14,-17),(4,-13.6),(-4,-17),(-14,-14),(-21,-17),(-26,-10),(-26.6,-3)]),6.4,4.6,31)
def cab_chanel(s):
    T=s.T; sil=T.mask([(-26,24),(-33,24),(-36,10),(-37,-10),(-33,-28),(-22,-39),(-6,-44),(10,-44),(26,-39),(38,-27),(42,-10),(41,10),(38,25),(30,25),(31,10),(30,-6),(27,-18.4),(14,-17.6),(0,-17),(-14,-17.6),(-24,-18.4),(-26.4,-4),(-27,10)]); T.pinta(sil,s.pal[1])
    for p,l,n in(([(28,-32),(37,-20),(39,0),(35,25)],8,1),([(22,-36),(32,-24),(34,-4),(32,24)],7,1),([(-24,-36),(-33,-24),(-34,-4),(-30,24)],8,2),([(-18,-38),(-27,-26),(-30,-8),(-29,20)],5,2)): s.mecha(p,l,n)
    for k,x in enumerate(range(25,-26,-6)): s.mecha([(x*.35+3,-42),(x*.8+1,-32),(x,-25),(x,-16.6)],8,1 if x>12 else 2)
    # faixa de brilho do cabelo liso
    b=T.mask([(-31,-22),(-20,-29),(0,-32),(14,-31),(14,-28),(0,-28.6),(-20,-25.6),(-31,-18)]); x=np.floor(T.xx-T.ox); T.pinta(b&(x%5>1),s.pal[3],sil,False)
def tras_chanel(s): s.T.pinta(s.T.mask([(-32,0),(-33,25),(-20,28),(24,28),(38,26),(40,0)]),s.pal[0])
florista_l=_afro([(-22,-16),(-31,-22),(-32,-35),(-22,-46),(0,-51),(20,-47),(34,-36),(39,-19),(35,-2),(27,10),(18,14),(12,13),(9,-6),(3,-10),(-3,-9),(-7,-8),(-9,-11),(-14,-15)],6.4,4.6,31)
def chanel_l(s):
    T=s.T; T.pinta(T.mask([(-24,-14),(-29,-22),(-25,-34),(-12,-42),(4,-45),(20,-41),(32,-30),(37,-12),(36,8),(32,24),(14,26),(-4,24),(-8,12),(-9,-2),(-12,-14)]),s.pal[1])
    for p,l,n in(([(22,-32),(33,-18),(35,2),(29,25)],10,1),([(14,-34),(25,-20),(27,2),(21,26)],10,1),([(8,-36),(17,-20),(18,2),(12,26)],10,1),([(4,-38),(8,-20),(8,2),(4,25)],10,2),([(0,-40),(-1,-24),(-3,-4),(-4,23)],9,2),([(0,-42),(-10,-34),(-13,-24),(-14,-12)],9,2),([(-4,-42),(-19,-37),(-23,-26),(-23,-13)],9,2)): s.mecha(p,l,n)
    T.pinta(T.mask([(-27,-24),(-12,-30),(8,-30),(8,-26.4),(-12,-26.4),(-27,-20)])&(np.floor(T.xx-T.ox)%5>1),s.pal[3],T.mask([(-26,-14),(-28,-24),(-12,-42),(30,-34),(36,24),(-6,24),(-10,-12)]),False)

_ROUPA_LADO.update(
 florista=_lc('creme',gola='creme',extra=_x_avental('oliva')),
 namorada=_lc('limao'),
 encanador=_lc('cinzac',gola='cinzac',extra=_x_avental('azulesc')))
registra('florista',cabeca=CABECA['florista'],
 corpo=dict(skin='rosada',hair='castanho',iris='#4A5A3A',top='creme',baixo='oliva',pants='slate',shoe='brown',sleeve='short',kind='avental',larg=.92,ombro=13.6,alt=1.0,membro=.9,oculos='#4A3024',flor='#DE5262'),
 medida=dict(y0=16,boca=(16,6,9),bl=16,fio='cacho',lentes=True),
 rosto=dict(pele='rosada',cabelo='castanho',iris='#4A5E3A',sob=2.8,oculos='redondo',aro='#4A2E26',maxilar=-1,frente=cab_florista,frente_lado=florista_l,roupa=_r('florista',r_florista),roupa_paleto=_r('florista',r_florista_paleto),corpo=(.93,1.),extra_fixo='flor'))
registra('namorada',cabeca=CABECA['namorada'],
 corpo=dict(skin='oriental',hair='black',iris='#2A1812',top='amareloclaro',pants='oriental',shoe='red',sleeve='short',kind='vestido',baixo=None,larg=.82,ombro=11.8,alt=.94,membro=.78,quadril=1.0,batom='#B03A3E',brinco='#E8CD90',cintura=.15,sobr=0),
 medida=dict(y0=16,boca=(16,6,9),bl=16,fio='onda',batom=True),
 rosto=dict(pele='oriental',cabelo='negro',iris='#24160F',fem=1,liso=1,sob=2.4,maxilar=-2,queixo=35,nariz=-1.6,labio='#B04A4C',frente=cab_chanel,tras=tras_chanel,frente_lado=chanel_l,roupa=_r('namorada',r_namorada),corpo=(.86,1.),argola=1,teto=-14.6))
registra('encanador',cabeca=CABECA['encanador'],
 corpo=dict(skin='tan',hair='branco',iris='#2A1812',top='claro',baixo='macacao',pants='macacao',shoe='brown',sleeve='short',kind='macacao',larg=1.2,ombro=15.2,alt=.95,membro=1.16,bone=True,boneramp='macacao',chave=True),
 medida=dict(y0=16,boca=(17,6,9),bl=18,fio='onda',dx={'lado':1.5}),
 rosto=dict(pele='tan',cabelo='branco',barba='bigodao',barba_cor='bigode_branco',iris='#3A2218',sob=4.,sob_cor=('#8A858A','#B8B2AE','#D8D2C6'),rugas=1,larg=2.4,maxilar=4,queixo=38,nariz=2,teto=-10.2,frente=bone('azulesc'),frente_lado=bone_l('azulesc'),roupa=_r('encanador',r_encanador),roupa_gravata=_r('encanador',r_encanador_gravata),corpo=(1.06,1.)))
