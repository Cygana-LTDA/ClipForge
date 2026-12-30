"""O relojoeiro: senhor baixinho e curvado, careca com tufos brancos, suspensório vinho, gravata-borboleta e lente de relojoeiro. Pessoa inventada.

    from acervo.personagens import relojoeiro
    Ator('relojoeiro', ...); Close('relojoeiro', loupe='baixa')      loupe: 'alta' (na testa, o padrão) ou 'baixa' (no olho)

O que este arquivo acrescenta ao corpo só age em quem tem o campo na ficha: curvo= graus de costas curvadas; suspensorio= e borboleta= cor do pano."""
import numpy as np
import gente_corpo as gc
from gente_cores import FIO_CLOSE
from gente_elenco import registra
from gente_grades_apoio import J,NUCA
from gente_tela import RAMPA,rampa,hexs
from gente_veste import veste,no_close
from rosto_elenco import _ROUPA_LADO,_lc,_r,camisa
from rosto_gente import PANO
FICHAS=[{'id':'relojoeiro','resumo':'senhor de uns 70 anos, baixinho e curvado, tufos brancos, suspensório vinho e lente na testa','canal':'lotus','vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'}]
rampa('relojoeiro_camisa','#4E4348','#8A7A74','#C0B09A','#E2D4B6','#F4EAD0')
rampa('relojoeiro_calca','#141014','#2A2226','#453A38','#62544C','#80705F')
BRANCO=hexs(*FIO_CLOSE['branco']); CLARO=hexs('#8A858A','#BDB7B2','#DAD4C8','#ECE6D8','#F8F4E8')      # de perfil o tufo fica todo na sombra do crânio: um tom acima

# corpo inteiro: a cabeça (letras em gente_grades.py) --------------------------------------------------------------------------------
CABECA={'frente':"""
......SSSSSs
....SSSSSSSSSs
...SSSSSSSSSSSs
..SSSSSSSSSSSSss
..SSSSSSSSSSSSsss
..SSSSSSSSSSSSsss
..SSSSSSSSSSSSsss
..SSSsssssSSSSsss
.yHSSSSSSSSSSSshhh
yHHSSSSSSSSSSSshhhh
yHSbbbSSSSbbbshhhhh
hHSwikSSSSwiksdhsdh
.hSssSSsSSssSsdhsd
..SSSSSsSSSSSssdd
..SsSSSrdSSsSsdd
..SSsSSSSSSsSssd
...SSSSSSSSSssd
...sSSrrrrSSssd
....sSSSSSSsd
....sSSSSSssd
.....sSSSssd
""",'lado':"""
......SSSSSS
....SSSSSSSSSs
..SSSSSSSSSSSSss
..SSSSSSSSSSSSsss
..SSSSSSSSSSSSSsss
..SSSSSSSSSSSSSssss
..SSSSSSSSSSSSsssss
..SSSSSSSSSSyHHhhhh
..SssSSSSSSyHHHHhhhh
..SSSSSSSShHHHHhhhhh
..bbbSSSSshHHHhhhhhh
..SikSSSSssSdHhhhhh
.SSSSSSSssSsdHhhhhh
SSSSrSSSssSddhhhhh
.sSSrSsSSsssddhd
..SSSsSSSsssdd
..SSSSSSSssdd
..rrrSSSSssd
..sSSSSSSsd
..SSSSSSsd
...SSSss
""",'costas':J("""......SSSSSs
....SSSSSSSSSs
...SSSSSSSSSSSs
..SSSSSSSSSSSSss
..SSSSSSSSSSSSsss
..SSSSSSSSSSSSsss
..SSSSSSSSSSSssss
.yHHSSSSSSSSsshhhh
.yHHHyHHHyHHHhhhhh
yHHHyHHHHyHHHHhhhhh
yHHyHHHHyHHHHhhhhhh
hHHHHHyHHHHHhhhhhhh
.ShHHHHHHHHhhhhhsd
.SshhHHHHhhhhhhhsd
.dshhhhhhhhhhhhhdd
...Sshhhhhhhhhd
...SSsshhhhhsdd""",NUCA)}

# corpo inteiro: costas curvadas, suspensório e gravata ------------------------------------------------------------------------------
_init=gc.Esq.__init__
def _curva(s,c,P,*a,**k):
    if c.get('curvo') and not P.get('_curvo'): P['_curvo']=True; P['cur']=P['cur']+c['curvo']; P.setdefault('loupe',None); P['loupe']=P['loupe'] or 'alta'
    _init(s,c,P,*a,**k)
gc.Esq.__init__=_curva
_tronco0=gc.desenha_tronco
def _tronco(T,E,vista,V,*a,**k):
    r=_tronco0(T,E,vista,V,*a,**k); c=E.c; su,bo=c.get('suspensorio'),c.get('borboleta')
    if not su: return r
    an=tuple(np.round(np.array(V(44.5,56))-np.array([44.5,56]))); p=lambda pts,cor,sh=0.:T.poli([V(*q) for q in pts],cor,sh,[],0.,anc=an)
    if vista=='frente':
        p([(35.6,40.4),(38.2,39.4),(39.8,74),(37.,74)],su,-.02); p([(53.4,40.4),(50.8,39.4),(49.4,74),(52.2,74)],su,.10)
        for x in(38.4,50.8): T.risca([V(x-1,70),V(x+1,70)],RAMPA['ambar'][3],novo=False)
        p([(44.2,44.6),(40.,42.),(39.6,48.2),(44.2,46.4)],bo,-.10); p([(44.8,44.6),(49.,42.),(49.4,48.2),(44.8,46.4)],bo,.04); p([(43.4,44),(45.6,44),(45.6,47),(43.4,47)],bo,-.28)
    elif vista=='lado': p([(42.2,40),(44.8,39.6),(41.2,74),(38.6,74)],su,-.02); p([(36.4,42.),(40.2,42.6),(40.8,46.),(37.,47.4)],bo,-.06)
    else: p([(36.,40),(38.8,39.4),(45.8,58),(51.2,74),(48.4,74),(43.4,60)],su,.0); p([(53.,40),(50.2,39.4),(43.2,58),(37.8,74),(40.6,74),(45.6,60)],su,.06)
    return r
gc.desenha_tronco=_tronco
@veste('loupe',ordem=5)
def _loupe_no_corpo(T,i,fase,v,P):
    """A lente: tira escura em volta da cabeça e um canudinho com vidro."""
    if fase!='frente' or not i.get('cabeca') is not None: return
    H=i['cabeca']; E=i['E']; s=E.esp; vista=i.get('vista') or P.get('vista'); q=lambda x,y:np.array([H[0]+s*x,H[1]+y]); g=1 if T.E<1.3 else 2; te=E.teta
    if te<50:
        T.risca([q(-8.4,-13.4),q(-5.,-14.6),q(4.2,-14.6),q(7.6,-13.4)],RAMPA['shoe'][2],1); y=-17.6 if v=='alta' else -9.6
        T.poli([q(.6,y-2.6),q(4.8,y-2.6),q(5.6,y),q(4.8,y+2.6),q(.6,y+2.6),q(-.2,y)],'shoe',.05); T.poli([q(1.4,y-1.4),q(4.,y-1.4),q(4.,y+1.4),q(1.4,y+1.4)],'azulclaro',.06); T.px([tuple(np.floor(q(1.6,y-1.2)))],RAMPA['white'][4])
    elif te<110:
        T.risca([q(-8.4,-14.4),q(8.,-14.8)],RAMPA['shoe'][2],g); a,b=((-5.6,-15.8),(-10.2,-18.4)) if v=='alta' else ((-8.4,-9.6),(-13.4,-9.4)); T.tubo([q(*a),q(*b)],[(0,2.3),(1,2.7)],'shoe',.05); T.risca([q(b[0]-.4,b[1]-1.8),q(b[0]-.4,b[1]+1.8)],RAMPA['azulclaro'][3],g)
    else: T.risca([q(-8,-14.4),q(8,-14.4)],RAMPA['shoe'][2],g)

# close ------------------------------------------------------------------------------------------------------------------------------
@no_close('loupe')
def _nada(s,v): pass      # quem desenha é a frente do cabelo, para a lente existir sem ninguém pedir
PRETO=hexs('#0B0B10','#1B1C24','#30323C','#50525C','#7C7E86'); VIDRO=hexs('#1C2C38','#35505E','#6A92A0','#B4D4D8','#F2FAF4')
def _tufo(s,p,sem):
    pal,s.pal=s.pal,(BRANCO if s.suf=='' else CLARO); s.cachos(s.T.mask(p),4.6,3.2,sem); s.pal=pal
def _fios(s,L):
    for k,p in enumerate(L): s.T.pinta(s.T.fita(p,[2.6,2.2,1.6,.6]),BRANCO[3 if k%2 else 4])
def _aro(T,x,y,rx,ry,cor,n=22): th=np.linspace(0,2*np.pi,n,False); T.pinta(T.mask(np.stack([x+rx*np.cos(th),y+ry*np.sin(th)],1)),cor)
def tras(s): _tufo(s,[(-25,-20),(-32,-23),(-39,-16),(-42,-6),(-40,4),(-34,10),(-27,8)],3); _tufo(s,[(28,-20),(36,-24),(43,-17),(47,-6),(45,5),(39,12),(31,9)],8)
def frente(s):
    T=s.T; e=T.e
    m=T.mask([(-15,-37),(-4,-40.4),(6,-40),(2,-36.6),(-8,-35),(-16,-32.6)]); T.pinta(m,s.S[4],s.cara)      # o brilho da careca
    _tufo(s,[(-25.6,-19),(-31,-20),(-34.6,-13),(-33,-7),(-28.4,-7),(-26.4,-11)],5); _tufo(s,[(29,-19),(35,-20),(40.4,-13),(39,-8),(33,-9),(30,-10)],6)
    _fios(s,[[(-25,-25),(-17,-35),(-3,-41),(14,-40.6)],[(-24,-29),(-14,-39.4),(2,-44),(19,-39.6)],[(-20,-34),(-10,-43),(4,-46.4),(13,-43.6)]])
    v=s.x.get('loupe','alta'); s.cam(1.1); T.traco([(-29.6,-15),(-15,-19.4),(3,-20.8),(20,-19.4),(33.6,-14.4)],PRETO[1],3.); T.traco([(-29,-16.2),(-15,-20.6),(3,-22)],PRETO[3],1.)
    x,y,ry=(13,-28,8.6) if v!='baixa' else (13,.6,9.8)
    if v=='baixa': T.traco([(24,-17.6),(22,-8)],PRETO[3],2.)
    _aro(T,x,y,10.4,ry,PRETO[1]); _aro(T,x-.8,y-.8,9.,ry-1.4,PRETO[2]); _aro(T,x-.2,y-.2,7.2,ry-2.8,PRETO[0]); _aro(T,x,y,6.2,ry-3.7,VIDRO[1]); _aro(T,x-1.2,y-1,4.4,ry-5.4,VIDRO[2])
    T.traco([(x-4,y+1),(x-2.4,y-2),(x+.6,y-3.4)],VIDRO[4],1.4); T.traco([(x-8.4,y-3.4),(x-5,y-ry+2),(x+1,y-ry+.9)],PRETO[4],1.)
def tras_l(s): _tufo(s,[(4,-16),(16,-24),(28,-24),(36,-14),(37,0),(31,11),(21,16),(10,13)],4)
def frente_l(s):
    T=s.T; T.pinta(T.mask([(-14,-36),(-4,-39.6),(8,-39),(2,-35.6),(-10,-33)]),s.S[4],s.cara)
    _tufo(s,[(-5,-12),(1,-17),(12,-21),(23,-21),(31,-12),(31,1),(25,11),(17,15),(11.6,12),(10,-3),(7,-9.6),(1,-10),(-4,-6)],7)
    _fios(s,[[(25,-24),(15,-35),(1,-41.4),(-13,-38.4)],[(22,-29),(11,-39.6),(-3,-43.4),(-15,-37)]])
    v=s.x.get('loupe','alta'); s.cam(1); T.traco([(-28,-15),(-10,-19),(12,-18),(33,-11)],PRETO[1],3.); T.traco([(-27,-16.4),(-10,-20.4),(8,-19.8)],PRETO[3],1.)
    p=[(-17,-37),(-22,-19),(-36,-24),(-32,-41)] if v!='baixa' else [(-25,-8.6),(-25,8.4),(-41,9.6),(-41,-9.8)]; q=[(-37.8,-24.4),(-35.4,-23.6),(-31.2,-41),(-33.8,-41.8)] if v!='baixa' else [(-42.6,-8.8),(-40.4,-9.4),(-40.4,9.2),(-42.6,8.6)]
    m=T.mask(p,False); T.pinta(m,PRETO[2]); T.pinta(m&~np.roll(m,-2,0),PRETO[0]); T.pinta(m&~np.roll(m,1,0),PRETO[4]); T.pinta(T.mask(q,False),VIDRO[3])
def _laco(c,cor):
    """Gravata-borboleta de frente."""
    c.pano([(44,45.2),(41.6,43.2),(38,41.6),(37.2,45.4),(38,49.6),(41.6,48.2),(44,46.8)],cor,-.10,[[(39.6,45.6),(42.4,46)]]); c.pano([(45,45.2),(47.4,43.2),(51,41.6),(51.8,45.4),(51,49.6),(47.4,48.2),(45,46.8)],cor,.08,[[(49.4,45.6),(46.6,46)]]); c.pano([(43,43.8),(46,43.8),(46.2,48.2),(42.8,48.2)],cor,.18)
def roupa(c,v):
    T=c.T; camisa(c,'relojoeiro_camisa',larg=4.6)
    c.pano([(34.4,41.4),(37.4,40),(38.8,54),(38.6,76),(35.4,76),(35.6,54)],'vinho',-.04); c.pano([(51.6,40),(54.6,41.4),(53.6,54),(53.8,76),(50.6,76),(50.4,54)],'vinho',.14); T.traco([(35.6,43),(36.6,54),(36.2,76)],PANO['vinho'][4],.3)
    for x in(37,52.2): T.forma([(x-1.9,62),(x+1.9,62),(x+1.9,64.6),(x-1.9,64.6)],PANO['ambar'][3],suave=False); T.traco([(x-1.6,64.2),(x+1.6,64.2)],PANO['ambar'][1])
    if 'esq' not in c.sem: c.pano([(23.,54.4),(28,56),(33.6,55.6),(33.,59.2),(28,59.8),(22.6,58.2)],'relojoeiro_camisa',-.16)      # a manga dobrada
    if 'dir' not in c.sem: c.pano([(57.2,55.2),(62,55.8),(66.2,54.8),(66.6,58.4),(62,59.6),(57.,59.)],'relojoeiro_camisa',.22)
    _laco(c,'petroleo')
def _lado_extra(c): c.pano([(39.4,42),(42.2,41),(41,52),(39.8,64),(40.2,76),(37.2,76),(37,64),(37.6,52)],'vinho',0); c.pano([(35.6,42.6),(40.4,43.6),(41.6,46),(40.4,48),(36,49.8),(34.8,46)],'petroleo',-.04,[[(37,46),(40,46)]])
_ROUPA_LADO['relojoeiro']=_lc('relojoeiro_camisa',gola='relojoeiro_camisa',extra=_lado_extra)
registra('relojoeiro',cabeca=CABECA,
 corpo=dict(skin='rosada',hair='branco',iris='#3E6076',top='relojoeiro_camisa',pants='relojoeiro_calca',shoe='shoe',sleeve='short',kind='camisa',larg=.92,ombro=12.8,alt=.85,membro=.88,curvo=19.,suspensorio='vinho',borboleta='petroleo'),
 medida=dict(y0=16,boca=(17,6,9),bl=17,fio='cacho',traco=dict(topo_fixo=True,cores={'b':'#A39C98'})),
 rosto=dict(pele='rosada',cabelo='careca',iris='#4E7890',sob=4.7,sob_cor=('#6E686E','#A8A29E','#EFE9DC'),rugas=1,larg=1.6,queixo=34.4,maxilar=1.4,nariz=2.4,frente=frente,tras=tras,frente_lado=frente_l,tras_lado=tras_l,roupa=_r('relojoeiro',roupa),corpo=(.92,1.)))
