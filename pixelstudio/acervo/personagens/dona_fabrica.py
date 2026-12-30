"""A dona da fábrica de colchões: uns 55 anos, cabelo curto e armado com uma mecha prateada, blazer verde-água, pérolas e óculos de leitura na ponta do nariz. Pessoa inventada.

    from acervo.personagens import dona_fabrica
    Ator('dona_fabrica', ...); Close('dona_fabrica', oculos='nariz')      oculos: 'nariz' (o padrão) ou 'testa'"""
import numpy as np
from gente_tela import RAMPA,rampa,hexs
from gente_cores import cabelo,PANO,FIO_CLOSE
from gente_elenco import registra
from gente_grades_apoio import J,NUCA,tres_quartos
from gente_veste import corte
from rosto_elenco import _ROUPA_LADO,_lc,_r
from rosto_gente import _braco_dir,_braco_esq
FICHAS=[{'id':'dona_fabrica','nome':'dona da fábrica','resumo':'empresária de uns 55 anos, cabelo armado com mecha prateada, blazer verde-água e pérolas','canal':'lotus','vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'}]
rampa('dona_pele','#35201F','#6E4030','#9C6443','#C48C60','#DEB084')
rampa('dona_blazer','#0B2A2C','#16494A','#23716E','#3B9A90','#74C2B0')
rampa('dona_blusa','#6A5650','#A8927E','#DCC8A6','#F0E2C4','#FBF4E0')
rampa('dona_calca','#10141E','#1C2432','#2C384A','#435266','#64748A')
cabelo('dona_fio','#1A0D10','#371A1A','#5C2C22','#8A4A30','#B87448')
PRATA=hexs('#6E6668','#9A928E','#C4BCB2','#E0DACC','#F6F2E6'); PEROLA=hexs('#8E8074','#C8BCA8','#EFE6D2','#FFFCF0'); ARO=hexs('#5A0E18','#A81C28','#E04848')

# corpo inteiro: a cabeça; m e n = a mecha prateada ------------------------------------------------------------------------------------
CAB={}
CAB['frente']="""
......HyyHHHHh
....HyyHHyyHHHHhh
...HyyHHyyHHHHHHhh
..HyyHmmHHHHyyHHHhh
.HyyHmmnHHHyyHHHHhhh
.HyHmmnHHHyHHHHHHhhh
HyyHmnHHHhhhHHHHHhhhh
HyHmmhhhhSSShhHHHhhhh
HyHmnSSSSSSSSShHHhhhh
HHHmSSSSSSSSSSshHhhhh
HHhSSSSSSSSSSSsshhhhh
HHhbbbSSSSbbbSssdhhhh
HHhSSSSSSSSSSSssdhhhh
HHhSwikSSSwikSsddhhhh
HHhSSSSsSSSSSssddhhh
.HhhSSSrdSSSSssdhhhh
.hHhSSSSSSSSssddhhh
..hhsSSrrrrSssdhhh
...hhSSSrrSSssdhh
.....sSSSSSssd
......sSSSssd
"""
CAB['lado']="""
.......HyyHHHHh
.....HyyHHyyHHHHhh
....HyyHHyyHHHHHHhh
...HyyHHyyHHHyyHHHhh
..HymmHHyHHHyyHHHHhhh
..HmmHHyHHHyHHHHHHhhh
..mmnHyHHHyHHHHHHhhhh
..mnhhHHHyHHHHHHHhhhh
..SSSShHHyHHHyHHHhhhh
..SSSSShHyHHyHHHHhhhh
..SSSSSShHHHyHHHhhhhh
..bbbSSShHHHyHHhhhhhh
..SSSSSShHHHHHHhhhhh
..SikSSShHHHHHHhhhhh
.SSSSSSShhHHHHhhhhh
SSSSrSSSShhHHhhhhhh
.sSSrSSSsShhhhhhhh
..SSSSSSsssdhhhhh
..rrrSSSsssddhhh
..sSSSSsssdd
...SSSssssd
"""
CAB['costas']=J("""
......HyyHHHHh
....HyyHHyyHHHHhh
...HyyHHyyHHHHHHhh
..HyyHHyHHHHyyHHHhh
.HyyHHyHHHHyyHHHHhhh
.HyHHyHHHHyHHHHHHhhh
HyyHHyHHHHyHHHHHHhhhh
HyHHyHHHHyHHHHHHhhhhh
HyHHyHHHHyHHHyHHhhhhh
HHHHyHHHHyHHHyHHhhhhh
HHHyHHHHyHHHyHHHhhhhh
HHHyHHHHyHHHyHHhhhhhh
HHHHHHHyHHHHyHHhhhhhh
HHHHHHHyHHHyHHHhhhhhh
hHHHHHHHHHHHHHhhhhhh
.hHHHHHHHHHHHhhhhhhh
.hhHHHHHHHHHhhhhhhh
..hhhHHHHHhhhhhhhh
...hhhhhhhhhhhhhh""",NUCA)
CAB['3q_costas']=tres_quartos(CAB['costas'],13)

def _tronco(T,E,vista,V):
    """Blazer de ombro marcado, aberto na blusa creme, com colar de pérolas."""
    c=E.c; C=c['top']; R_=RAMPA[C]; an=tuple(np.round(np.array(V(44.5,56))-np.array([44.5,56]))); N=lambda P:[V(*q) for q in P]
    part=lambda p,r,sh=0.,f=(),sombra=0.:T.poli(N(p),r,sh,[N(q) for q in f],0.,anc=an,sombra=sombra)
    fio=lambda p,cor:T.risca(N(p),cor,novo=False)
    if vista=='frente':
        part([(39,38),(50,38),(51,60),(48,76),(41,76),(38,60)],'dona_blusa',.0,[[(42,56),(46,60)]]); part([(40.6,37),(48.6,37),(47.6,41),(44.6,44.6),(41.6,41)],c['skin'],.12)
        part([(39.4,37.6),(33,39.4),(29,43),(29.4,52),(32.6,62),(31,79),(42.4,79),(43.4,62),(41,50)],C,-.05,[[(33,58),(38,62)],[(33,69),(39,71)]]); part([(49.6,37.6),(56,39.4),(60.4,43),(60,52),(56.6,62),(58.6,79),(46.4,79),(45.4,62),(48,50)],C,.12,[[(51,62),(56,59)],[(50,71),(56,69)]])
        part([(39.6,37),(36,40.6),(35.6,47),(38,48),(43.4,62),(42.6,52),(40.8,44)],C,-.24); part([(49.4,37),(53,40.6),(53.6,47),(51.2,48),(45.6,62),(46.4,52),(48.4,44)],C,-.06)
        fio([(33.4,68),(38.6,68)],R_[0]); fio([(50.4,68),(55.6,68)],R_[0]); T.px([tuple(np.floor(V(44.4,63.4)))],PRATA[4]); T.px([tuple(np.floor(V(x,y))) for x,y in ((40.6,41),(42,43),(43.4,44.4),(45,44.8),(46.6,44.2),(48,42.8),(49.2,41))],PEROLA[3])
        T.px([tuple(np.floor(V(x,y))) for x,y in ((53.6,45),(54.6,45),(54,44))],RAMPA['ambar'][4])
    elif vista=='lado':
        part([(39.6,39),(47,37),(53.4,40.6),(55.6,50),(53.6,62),(55,79),(38,79),(38.6,62),(37.4,50)],C,.02,[[(41,60),(47,63)],[(42,71),(48,73)]]); part([(39,39),(41.6,37),(42.4,42),(40.6,58),(38.4,60),(37.6,48)],'dona_blusa',-.02); part([(41,37),(45,38),(43.4,48),(40.2,60),(41,48)],C,-.2)
        T.px([tuple(np.floor(V(x,y))) for x,y in ((39,41.6),(40.4,42.4),(41.8,41.6))],PEROLA[3]); fio([(42,68),(48,68)],R_[0])
    else:
        part([(40,38),(49,38),(56,39.4),(60.4,43),(60,52),(56.8,62),(58.6,79),(31,79),(32.4,62),(29.4,52),(29,43),(33,39.4)],C,.05,[[(35,58),(41,62)],[(50,64),(56,60)]]); fio([(44.5,42),(44.5,78)],R_[1]); part([(38.6,37),(50.4,37),(50.8,40),(44.5,41.8),(38.2,40)],C,-.10,sombra=.14)
def _braco(comum,T,E,L,shade,parte): return comum(T,E,L,shade,parte)
corte('blazer_dona',_tronco,_braco)

# close --------------------------------------------------------------------------------------------------------------------------------
def _mecha(s,p,l,n):      # o estúdio aceita mecha de 3 ou 4 pontos; a de 5 perde o do meio
    s.mecha(p if len(p)<5 else [p[0],p[1],p[3],p[4]],l,n)
def _prata(s,L):
    a,s.pal=s.pal,PRATA
    for p,l,n in L: _mecha(s,p,l,n)
    s.pal=a
def _elipse(x,y,rx,ry,n=24): a=np.linspace(0,2*np.pi,n,False); return [(x+rx*np.cos(q),y+ry*np.sin(q)) for q in a]
def tras(s):
    T=s.T; T.pinta(T.mask([(-30,-22),(-37,-8),(-38,8),(-33,20),(-24,25),(-12,20),(18,20),(30,25),(40,19),(44,6),(42,-10),(36,-24)]),s.pal[1])
    for p,l,n in (([(-32,-14),(-35,2),(-32,16),(-24,22)],7,1),([(38,-14),(41,2),(38,16),(29,22)],7,0)): _mecha(s,p,l,n)
def frente(s):
    T=s.T
    sil=[(-25,-6),(-27,4),(-29,14),(-36,12),(-39.6,-2),(-39,-18),(-34,-34),(-22,-46),(-6,-52),(12,-52),(28,-46.6),(39.6,-35),(44.6,-18),(44.6,-2),(41,11),(34,14),(31.4,4),(30.6,-8),(27,-18),(18,-24),(6,-24.6),(-4,-20),(-14,-22),(-21,-16)]
    T.pinta(T.mask(sil),s.pal[1])
    for p,l,n in (([(8,-49),(25,-44),(37,-30),(40,-10),(37,8)],10,1),([(4,-44),(20,-40),(32,-27),(35.6,-10),(34,8)],8,2),([(0,-38),(14,-36),(25,-27),(31,-12)],8,1),([(-2,-31),(10,-31),(20,-26),(27,-19)],6,2),
                  ([(-2,-49),(-19,-43),(-31,-30),(-35.6,-12),(-33,8)],9,2),([(-3,-42),(-16,-36),(-26,-26),(-31,-10),(-30,8)],7,1),([(-4,-35),(-14,-31),(-22,-23),(-26,-10)],6,2),([(12,-50),(30,-43),(41,-26),(42,-6)],5,2)): _mecha(s,p,l,n)
    _prata(s,[([(-4,-47),(-13,-39),(-20,-29),(-25.6,-14),(-29,0)],5.4,2),([(-3,-41),(-11,-35),(-18,-25),(-23,-14)],2.6,3)])
    # brincos de pérola e óculos de leitura
    for x,y in ((-27.4,8.6),(31.8,9.2)): T.pinta(T.mask(_elipse(x,y,3.1,3.1)),PEROLA[1]); T.pinta(T.mask(_elipse(x-.6,y-.7,2.1,2.1)),PEROLA[2]); T.pinta(T.mask(_elipse(x-1.1,y-1.2,.9,.9)),PEROLA[3])
    if s.x.get('oculos','nariz')=='nariz':
        s.cam(1.1); y=8.2
        for a in (-1,1):
            x=-.4+a*13.; p=[(x-9.6,y-3),(x+9.6,y-3),(x+8.6,y+3),(x+4.6,y+6),(x-4.6,y+6),(x-8.6,y+3)]; T.traco(p+[p[0]],ARO[1],1.9); T.traco([(x-9.2,y-3.4),(x+9.2,y-3.4)],ARO[2],1.); T.traco([(x-5,y+2.6),(x-1.6,y-1)],hexs('#F6F2E6')[0],1.)
        T.traco([(-4.2,y-2),(-.4,y-3.6),(3.4,y-2)],ARO[1],1.9); T.traco([(22,y-3),(29.6,-2)],ARO[1],1.7); T.traco([(-22.6,y-3),(-26.6,-1)],ARO[1],1.7)
def tras_l(s):
    T=s.T; T.pinta(T.mask([(0,-20),(12,-30),(30,-28),(43,-12),(45,6),(38,19),(24,24),(10,20),(4,8)]),s.pal[0])
def frente_l(s):
    T=s.T
    sil=[(-24,-17),(-29,-26),(-26,-39),(-13,-49),(4,-53),(22,-50),(36,-39),(43,-22),(44,-4),(39,12),(28,20),(16,19),(9,10),(6,-2),(2,-11),(-5,-15),(-15,-17)]; T.pinta(T.mask(sil),s.pal[1])
    for p,l,n in (([(-20,-24),(-8,-38),(10,-45),(28,-38),(37,-20),(36,2)],10,1),([(-16,-20),(-4,-32),(10,-38),(24,-31),(31,-14),(30,6)],9,2),([(-8,-18),(2,-26),(13,-29),(22,-20),(25,-4),(23,12)],9,1),([(4,-14),(12,-18),(17,-8),(18,6),(20,15)],7,2),([(-24,-28),(-14,-42),(4,-49),(24,-46),(38,-32)],6,2)): _mecha(s,p,l,n)
    _prata(s,[([(-25,-22),(-17,-35),(-3,-43),(14,-46)],5.,2),([(-23,-20),(-14,-31),(-1,-38)],2.4,3)])
    x,y=11.4,10.; T.pinta(T.mask(_elipse(x,y,3.,3.)),PEROLA[1]); T.pinta(T.mask(_elipse(x-.7,y-.7,2.,2.)),PEROLA[3])
    if s.x.get('oculos','nariz')=='nariz': s.cam(1); p=[(-31,4),(-20,4),(-20.6,9.6),(-24,12),(-28.6,11)]; T.traco(p+[p[0]],ARO[1],1.8); T.traco([(-20,4.6),(-6,1),(4,-3)],ARO[1],1.6)
def _colar(c,pts):
    for x,y in pts: c.T.forma([(x-.95,y-.5),(x,y-1.05),(x+.95,y-.5),(x+.95,y+.5),(x,y+1.05),(x-.95,y+.5)],PEROLA[1],suave=False); c.T.ponto(x-.25,y-.3,PEROLA[3])
def roupa(c,v):
    T=c.T; C='dona_blazer'; P=PANO[C]; _braco_dir(c,C,'longa'); _braco_esq(c,C,'longa'); c.pesco(4.8,47)
    c.pano([(37.4,40),(40,44),(44.6,49.6),(49,44),(51.6,40),(54,46),(51,76),(38,76),(35.4,46)],'dona_blusa',.0); T.traco([(38,40.4),(40.6,44.6),(44.6,49.6),(48.6,44.6),(51,40.4)],PANO['dona_blusa'][1],.4)
    c.pano([(37.4,38.4),(38.2,46),(40.6,55),(43.4,66),(43.2,76),(30.6,76),(30.6,60),(29.4,46),(32.8,40.6)],C,-.02,[[(33,60),(35.6,62.4),(39,63.4)]]); c.pano([(51.6,38.4),(50.8,46),(48.4,55),(45.8,66),(46,76),(59,76),(59.8,60),(61,46),(56.4,40.6)],C,.14,[[(51.6,60),(54,62),(57.4,61)]])
    c.pano([(38.2,37),(34.8,40.4),(34,48),(37,49.2),(36,51.4),(43.2,66),(42,55),(39.8,46),(38.6,41)],C,-.22,suave=False); c.pano([(50.6,37),(54.2,40.4),(55,48),(52.2,49.2),(53,51.4),(46,66),(47.4,55),(49.6,46),(50.4,41)],C,.0,suave=False)
    _colar(c,[(38.6,42.),(39.8,44.),(41.3,45.8),(43.,47.2),(44.8,47.8),(46.5,47.2),(48.2,45.8),(49.6,44.),(50.7,42.)])
    q=PANO['ambar']; T.forma([(55.4,46.6),(57.4,45.4),(58.6,47.2),(57.4,49.2),(55.4,48.8)],q[2],suave=False); T.forma([(56.2,46.8),(57.4,46.4),(57.8,47.6),(56.6,48.2)],q[4],suave=False)
def _lado_extra(c):
    c.pano([(37.8,43),(40.4,40.6),(44,43),(43,54),(41,76),(38,76),(37,56)],'dona_blusa',-.02); c.pano([(43.6,45),(47.4,43.6),(47,50),(43.8,60),(42.4,76),(41,76),(41.6,60),(42.4,51)],'dona_blazer',-.2); _colar(c,[(38.8,44.2),(40.6,45.2),(42.4,45.),(44.2,44.),(45.8,42.4)])
_ROUPA_LADO['dona_fabrica']=_lc('dona_blazer','longa',extra=_lado_extra)
registra('dona_fabrica',cabeca=CAB,
 corpo=dict(skin='dona_pele',hair='dona_fio',iris='#4A2E1E',top='dona_blazer',pants='dona_calca',shoe='shoe',sleeve='long',kind='blazer_dona',larg=.94,ombro=12.8,alt=.95,membro=.92,batom='#B02C3A'),
 medida=dict(y0=14,boca=(17,7,10),bl=18,fio='onda',batom=True,traco=dict(cores={'m':'#D8D0C4','n':'#A09890'})),
 rosto=dict(pele='dona_pele',cabelo='dona_fio',iris='#6A4226',fem=1,sob=2.8,rugas=1,larg=.8,maxilar=.2,queixo=35.,nariz=.2,labio='#B8303C',frente=frente,tras=tras,frente_lado=frente_l,tras_lado=tras_l,roupa=_r('dona_fabrica',roupa),corpo=(.90,1.)))
