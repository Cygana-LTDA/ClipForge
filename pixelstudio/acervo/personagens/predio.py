"""Zelador e moradora com gato."""
import numpy as np
from rosto_traco import hexs
from rosto_gente import DOBRAS,PANO,TRONCO,_braco_dir,_braco_esq
from rosto_elenco import _colete,_gola,_lc,_r,camisa
from gente_grades_apoio import J,NUCA,tres_quartos
from rosto_elenco import _ROUPA_LADO
from gente_elenco import registra
FICHAS=[
 {'id': 'zelador', 'resumo': 'zelador de prédio, alto, de uniforme', 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'dona_gato', 'resumo': 'dona de gato, roupa de casa', 'canal': 'livre', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
]

# corpo inteiro: a cabeça
def _tres_quartos_dona(costas):
    """A trança do lado da face sai para o rosto aparecer."""
    return tres_quartos('\n'.join('...'+x[3:] if 6<k else x for k,x in enumerate(costas.strip('\n').split('\n'))),11)
CABECA={}      # as gradinhas do corpo inteiro (letras em gente_grades.py)
CABECA['zelador']={'frente':"""
......yHyHHH
....yHyHHyHHHh
...HyHHyHHHHHHh
..yHHyHHHHyHHHhh
..HHyHHHHHHHHHhh
..HHSSSSSSSHHHhhh
..HSSSSSSSSSSHhhh
..hSSSSSSSSSSshhh
..hSSsssssSSSshhh
..hSSSSSSSSSSsshh
..SbbbSSSSbbbssd
..SwikSSSSwiksdsd
..SssSSsSSssSsdsd
..SSSSSsSSSSSssdd
..SsSSSrdSSsSsdd
...SBBBBBBBSSsd
...BBBBBBBBBssd
...sSSrrrrSSssd
....sSSSSSSsd
....sSSSSSssd
.....sSSSssd
""",'lado':"""
......yHyHHHH
....yHyHHyHHHhh
..HyHHyHHHHHHHhhh
..yHHyHHHHyHHHHhhh
..HHyHHHHHHHHHHhhh
..HSSSHHHHHHHHhhhhh
..SSSSSHHHHHHHhhhhh
..SSSSSSHHHHHHhhhhh
..SssSSSSHHHHhhhhhh
..SSSSSSShHHHhhhhh
..bbbSSSSshHhhhhhh
..SikSSSSssSdhhhh
.SSSSSSSssSsdhhhh
SSSSrSSSssSddhhh
.sSSrSsSSsssddhd
.BBBBBSSSsssdd
.BBBBBSSSssdd
..rrrSSSSssd
..sSSSSSSsd
..SSSSSSsd
...SSSss
""",'costas':J("""......yHyHHH
....yHyHHyHHHh
...HyHHyHHHHHHh
..yHHyHHHHyHHHhh
..HHyHHHHHHHHHhh
..HyHHHyHHHHHHhhh
..HHHyHHHHyHHHhhh
..hHHHHHyHHHHhhhh
..hHyHHHHHHHhhhhh
..hHHHHyHHHHhhhhh
..HhHHHHHHhHhhhh
.SshHhHHHhhhhhhsd
.SshhHhhhhhhhhhsd
.dshhhhhhhhhhhhdd
...Sshhhhhhhhhd
...SSsshhhhhsdd""",NUCA)}
CABECA['dona_gato']={'frente':"""
......HyhHyhHy
...yHhHyhHyhHyhHh
..Hyh.hHyhHyh.hHyh
.Hyh..mmmmmmm..hHhy
.yHh.HyhHyhHyhh.hyHh
.Hy.HyhHyhHyhHhh.hHh
.yhHyhHyhHyhHyhHhhyh
.HyHhSSSSSShHyHhhhHh
.yhSSSSSSSSShHhhhhyh
.HhbbbSSSSbbbshhhhHh
.yhgggSSSSgggssh.hyh
.HhwikgSSgwikgsdhHh
.yhgSgSsSSgSgsdsdhyh
.HhrSSSsSSSrSssddhHh
.y.SSSSrdSSSSsdd.hyh
.h..SSSSSSSSSssd..Hh
....SSrrrrSSssd...y
....SSSrrSSSssd...h
.....SSSSSSSsd
.....SSSSSSssd
......SSSSssd
""",'lado':"""
......HyhHyhHyh
....hHyhHyhHyhHyh
...HyhHyh.hHyhHyhHh
........mmmmmm.hHyhH
....yHyHyhHyhHh.hHyhh
..yhHyhHyhHyhHhh.hHyh
..HhyHhyHhyHhyHhh.hHyh
..hSShHyhHhyHhHhh..hHh
..SSSSShHyHhyHhhhh.yHyh
..bbSSSShHhHhhhhhh.hHyh
..gggSSSshhhhhhhh...yHh
.gSikgggggsSdhhhh...hHyh
.SgggSSSssSsdhhhh....yHh
SSSSrrSSssSddhhh.....hHy
.sSSSSSSsssddhd.......yh
..SSSSSSsssdd.........h
..rrrSSSssdd
..srSSSSssd
..SSSSSSsd
..sSSSSsd
...SSSs
""",'costas':"""
......HyhHyhHy
...yHhHyhHyhHyhHh
..Hyh.hHyhHyh.hHyh
.Hyh..mmmmmmm..hHhy
.yHh.HyhHhyHyhh.hyHh
.Hy.HyhhHyhhHhhh.hHh
.yhHyhhHyhhHhhHhhhyh
.HyHyhhHyhhHhhHhhhHh
.yhyHhhyHhhHhhHhhhyh
.HhHyhhHyhhHhhhhhhHh
.yhyHhhyHhhHhhhhsdyh
.HhhHhhHyhhhhhhhsdHh
.yhshhhhhhhhhhhhddyh
.Hh..sshhhhhhhhsd.Hh
.y....SSshhhhssd..yh
.h..SSsssssddd....Hh
....SSsssssddd....y
....SSsssssddd....h
"""}
CABECA['dona_gato']['3q_costas']=_tres_quartos_dona(CABECA['dona_gato']['costas'])

# close: roupa, cabelo e chapéu
def r_zelador(c,v): camisa(c,'cinzac','longa'); _colete(c,'verde'); _gola(c,'cinzac'); c.T.forma([(50.4,56),(55.4,56),(55.4,58.4),(50.4,58.4)],PANO['creme'][3],suave=False); c.T.traco([(51.4,57.2),(54.4,57.2)],PANO['creme'][1])
def r_dona_gato(c,v):
    T=c.T; cor='amarelo'; c.pano([(33,42),(35.4,36.6),(39,34),(44,33),(50,34),(53.6,36.6),(56,42),(50,46),(39,46)],cor,.36); _braco_dir(c,cor,'longa'); _braco_esq(c,cor,'longa'); c.pesco(4.6,45)
    c.pano(TRONCO,cor,.03,DOBRAS[:4]); T.forma([(40.4,37.6),(48.2,37.6),(47.6,42),(44.4,45.6),(41.2,42)],PANO[cor][0])
    c.pano([(33.4,42),(36,37),(38.4,35.4),(39.4,38.4),(41.6,43),(44.4,47),(44.6,51.4),(40,50),(36,46.4)],cor,-.14,[[(36.4,42),(39,46.4),(42.6,49)]]); c.pano([(55.6,42),(53,37),(50.4,35.4),(49.4,38.4),(47.2,43),(44.4,47),(44.4,51.4),(49,50),(53,46.4)],cor,.05,[[(52.4,42),(50,46.4),(46.4,49)]])
    for x,y1 in((41.4,59),(47.4,57)): T.traco([(x,48.6),(x-.2,53),(x+.1,y1)],hexs('#EDE2C4')[0],.56); T.traco([(x+.3,48.8),(x+.1,53),(x+.4,y1)],hexs('#A98C5A')[0])
def cab_zelador(s):
    sil=s.T.mask([(-28,-2),(-29.4,-10),(-29.6,-20),(-25,-30),(-14,-36.6),(2,-39),(18,-37),(29,-31),(34,-22),(35,-9),(33.6,2),(30,3),(29,-6),(28,-14),(23,-21),(10,-25),(-2,-24),(-14,-24),(-22,-19),(-26,-12),(-26.6,-4)]); s.cachos(sil,4.2,2.8,5)
def _tranca(s,p,l,n):
    T,P=s.T,s.pal; from rosto_traco import curva
    f=T.fita(p,l); T.pinta(f,P[n]); T.pinta(f&~np.roll(f,-1,1),P[n-1]); c=curva(p,False); d=np.r_[0,np.cumsum(np.hypot(*np.diff(c,axis=0).T))]
    for k,t in enumerate(np.arange(1.5,d[-1],3.4)):
        i=min(np.searchsorted(d,t),len(c)-2); v=c[i+1]-c[i]; v/=max(np.hypot(*v),1e-6); q=np.array([-v[1],v[0]])*l*.5; w=v*1.4*(1 if k%2 else -1); T.pinta(T.linha([c[i]-q-w,c[i]+q+w],False),P[n-1],f)
        if k%2: T.ponto(*(c[i]+v*1.4-q*.4),P[min(n+1,4)],f)
def cab_dona(s):
    T=s.T; sil=T.mask([(-28,0),(-30,-10),(-29.6,-22),(-24,-33),(-12,-41),(3,-43),(18,-41),(30,-33),(35.4,-22),(36,-9),(34,3),(30.4,3),(29,-7),(27,-15),(20,-21),(4,-24),(-12,-22),(-22,-17),(-26.6,-9)]); T.pinta(sil,s.pal[1])
    for x0,x1,n in((-27,-8,2),(-21,-6,2),(-15,-4,2),(-8,-2,3),(-1,0,2),(6,2,2),(13,5,1),(20,8,1),(26,10,1),(31,12,1)):
        y0=-10 if abs(x0-2)>24 else -20 if abs(x0-2)>16 else -23; _tranca(s,[(x0,y0),(x0*.86+x1*.1,-30),(x1,-42)],4.4,n)
    T.pinta(T.mask([(-9,-39),(13,-39),(14,-44),(-10,-44)]),hexs('#C2503F')[0]); T.pinta(T.mask([(4,-39),(13,-39),(14,-44),(4,-44)]),hexs('#8A3030')[0])
def tras_dona(s):
    for p,l,n in(([(2,-42),(16,-58),(30,-50),(36,-30),(39,-6),(38,20)],5,1),([(2,-42),(20,-62),(38,-52),(43,-30),(44,-8)],5,1),([(2,-42),(10,-60),(24,-60),(33,-44),(33,-20),(35,8),(33,30)],5,1),([(2,-42),(-12,-58),(-26,-52),(-33,-34),(-35,-14),(-34,10)],5,2),([(2,-42),(-6,-62),(-22,-62),(-34,-48),(-39,-28),(-38,-8)],5,2),([(0,-42),(-10,-52),(-22,-48),(-30,-34),(-32,-6),(-35,26)],5,2),([(4,-42),(2,-58),(10,-65),(18,-58),(12,-42)],5,1),([(0,-42),(-8,-56),(-2,-65),(6,-60),(4,-42)],5,2)): _tranca(s,p,l,n)
def zelador_l(s): s.cachos(s.T.mask([(-22,-24),(-25,-32),(-14,-40.4),(4,-43.4),(20,-40),(30,-28),(32.6,-12),(29,0),(24,8),(17,12),(11.6,11),(9,-5),(3,-9),(-3,-9),(-6,-7),(-8,-13),(-14,-22)]),4.2,2.8,5)
def dona_l(s):
    T=s.T; T.pinta(T.mask([(-22,-22),(-24,-31),(-12,-39),(4,-42),(20,-38),(30,-27),(32,-12),(28,2),(18,12),(11,11),(9,-5),(3,-9),(-3,-7),(-4,2),(-8,2),(-9,-12),(-15,-20)]),s.pal[1])
    for p,n in(([(26,2),(28,-14),(20,-30),(8,-42)],1),([(18,8),(22,-10),(16,-28),(7,-42)],1),([(12,8),(15,-10),(12,-28),(6,-42)],1),([(6,-10),(8,-24),(5,-42)],2),([(-2,-9),(1,-24),(4,-42)],2),([(-8,-6),(-6,-22),(3,-42)],2),([(-14,-20),(-10,-32),(2,-42)],2),([(-22,-24),(-16,-35),(0,-42)],2)): _tranca(s,p,4.4,n)
    T.pinta(T.mask([(-3,-39),(12,-40),(13,-45),(-4,-44)]),hexs('#C2503F')[0])
def tras_dona_l(s):
    for p,l,n in(([(5,-42),(14,-60),(32,-54),(40,-34),(42,-6),(40,22)],5,1),([(5,-42),(22,-62),(42,-48),(47,-24),(46,0)],5,1),([(5,-42),(10,-58),(26,-54),(34,-36),(35,-10),(34,28)],5,1),([(5,-42),(-4,-58),(6,-66),(18,-58),(12,-42)],5,2),([(4,-42),(-10,-52),(-6,-62),(4,-60),(6,-42)],5,2)): _tranca(s,p,l,n)

_ROUPA_LADO.update(
 zelador=_lc('cinzac','longa',gola='cinzac',extra=lambda c:c.pano([(38.6,45),(42,43),(43,52),(42.4,62),(43,76),(36.4,76),(35.4,62),(35,54)],'verde',0)),
 dona_gato=_lc('amarelo','longa',cap=True,extra=lambda c:c.pano([(38.6,41),(41,38.6),(46,41),(51,34),(55.6,37),(56,43),(49,47.4),(42,49),(38,46)],'amarelo',-.12)))
registra('zelador',cabeca=CABECA['zelador'],
 corpo=dict(skin='escura',hair='branco',iris='#1C1010',top='claro',baixo='verde',pants='grey',shoe='shoe',sleeve='long',kind='colete',larg=.88,ombro=13.4,alt=1.03,membro=.86,chaves=True),
 medida=dict(y0=16,boca=(17,6,9),bl=17,fio='cacho'),
 rosto=dict(pele='escura',cabelo='branco',barba='bigode',barba_cor='bigode_branco',iris='#24120E',sob=3.,sob_cor=('#8A858A','#B8B2AE','#D8D2C6'),rugas=1,larg=-2,queixo=38,maxilar=-1,frente=cab_zelador,frente_lado=zelador_l,roupa=_r('zelador',r_zelador),corpo=(.92,1.),nariz=1))
registra('dona_gato',cabeca=CABECA['dona_gato'],
 corpo=dict(skin='browns',hair='escuro',iris='#1C1010',top='amarelo',pants='pijama',shoe='sneak',sleeve='long',kind='moletom',larg=1.0,ombro=13.4,alt=.95,membro=1.0,xadrez='#C2563E',batom='#96403A',oculos='#4E3428',meia=True,sobr=0,bolinha='#C0443A'),
 medida=dict(y0=16,boca=(16,6,9),bl=16,fio='cacho',lentes=True,dx={'lado':1},batom=True),
 rosto=dict(pele='browns',cabelo='trancas',iris='#2A1610',fem=1,sob=2.4,maxilar=-2,queixo=35,labio='#9A3A48',nariz=-.4,oculos='redondo',aro='#2A2022',frente=cab_dona,tras=tras_dona,frente_lado=dona_l,tras_lado=tras_dona_l,roupa=_r('dona_gato',r_dona_gato),corpo=(.94,1.)))
